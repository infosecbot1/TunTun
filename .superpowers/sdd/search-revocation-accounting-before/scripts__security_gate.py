from __future__ import annotations

import argparse
import asyncio
import re
import sys
import time
from collections.abc import Callable, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from ipaddress import IPv4Address, ip_address, ip_network
from pathlib import Path
from types import MappingProxyType, TracebackType
from typing import TYPE_CHECKING, Final, Protocol, TypeVar, cast
from uuid import UUID

import jsonschema  # type: ignore[import-untyped]
from platformdirs import user_data_path
from tuntun_contracts.actions import (
    ActionReceipt,
    SecurityFindingActionDraft,
    security_finding_resource_id,
)
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.services.actions.claims import ActionExecutionClaim
from tuntun_core.services.actions.parameter_binding import ActionParameterBindingVerifier
from tuntun_core.services.actions.proposals import StagedActionProposal
from tuntun_core.services.actions.providers.external import external_service_action_parameters
from tuntun_core.services.actions.receipts import ActionReceiptValidator
from tuntun_core.services.policy.action_registry import ActionRegistry
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

if TYPE_CHECKING:
    from sqlalchemy import Engine
    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory

if __package__ in {None, ""}:
    from control_files import (  # type: ignore[import-not-found]
        parse_control_json,
        parse_control_yaml,
    )
else:
    from scripts.control_files import parse_control_json, parse_control_yaml

_FINDING_ID: Final = re.compile(r"^[A-Za-z][A-Za-z0-9_.:-]{0,127}$")
_FINGERPRINT: Final = re.compile(r"^[0-9a-f]{64}$")
_CODE: Final = re.compile(r"^[a-z][a-z0-9_]{0,127}$")
_FLOW_ID: Final = re.compile(r"^DF-[A-Z0-9][A-Z0-9._-]{0,63}$")
_CANDIDATE_VERSION: Final = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,127}$")
_CANDIDATE_COMMIT: Final = re.compile(r"^[0-9a-f]{40,64}$")
_UTC_TIMESTAMP: Final = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:[.][0-9]{1,6})?Z$"
)
_ENDPOINT: Final = re.compile(
    r"^(?P<host>(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)(?:\.(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?))*|(?:[0-9]{1,3}\.){3}[0-9]{1,3}):(?P<port>[1-9][0-9]{0,4})$"
)
_SEVERITIES: Final = frozenset({"critical", "high", "medium", "low", "informational"})
_SHA256_HEX: Final = re.compile(r"^[0-9a-f]{64}$")
_CANDIDATE_BINDING_SCHEMA: Final = "tuntun.release-candidate-binding.v1"
_CANDIDATE_BINDING_KEYS: Final = frozenset(
    {
        "schema_version",
        "candidate_version",
        "commit",
        "source_date_epoch",
        "installed_artifact_sha256",
        "config_sha256",
        "verification_monotonic_ns",
    }
)
_DEFAULT_AUTHORITY_DB: Final = (
    Path(user_data_path("Tuntun", appauthor=False)) / "data" / "tuntun.db"
)
_RFC1918: Final = (
    ip_network("10.0.0.0/8"),
    ip_network("172.16.0.0/12"),
    ip_network("192.168.0.0/16"),
)
_ALLOWED_EGRESS: Final = MappingProxyType(
    {
        "startup": frozenset(),
        "provider_turn": frozenset({"api.openai.com:443"}),
        "model_install": frozenset({"alphacephei.com:443"}),
    }
)


def _aware(value: datetime) -> bool:
    return value.tzinfo is not None and value.utcoffset() is not None


@dataclass(frozen=True, slots=True)
class ReleaseCandidateBinding:
    candidate_version: str
    commit: str

    def __post_init__(self) -> None:
        if (
            type(self.candidate_version) is not str
            or _CANDIDATE_VERSION.fullmatch(self.candidate_version) is None
            or type(self.commit) is not str
            or _CANDIDATE_COMMIT.fullmatch(self.commit) is None
        ):
            raise ValueError("invalid release candidate binding")


@dataclass(frozen=True, slots=True)
class FindingSuppression:
    finding_id: str
    finding_fingerprint: str
    receipt_id: UUID | None
    candidate_version: str
    candidate_commit: str
    issued_at: datetime
    expires_at: datetime
    revoked_at: datetime | None

    def __post_init__(self) -> None:
        if (
            type(self.finding_id) is not str
            or _FINDING_ID.fullmatch(self.finding_id) is None
            or type(self.finding_fingerprint) is not str
            or _FINGERPRINT.fullmatch(self.finding_fingerprint) is None
            or (self.receipt_id is not None and type(self.receipt_id) is not UUID)
            or type(self.candidate_version) is not str
            or _CANDIDATE_VERSION.fullmatch(self.candidate_version) is None
            or type(self.candidate_commit) is not str
            or _CANDIDATE_COMMIT.fullmatch(self.candidate_commit) is None
            or type(self.issued_at) is not datetime
            or type(self.expires_at) is not datetime
            or not _aware(self.issued_at)
            or not _aware(self.expires_at)
            or self.expires_at <= self.issued_at
            or (
                self.revoked_at is not None
                and (type(self.revoked_at) is not datetime or not _aware(self.revoked_at))
            )
        ):
            raise ValueError("invalid security finding suppression")


@dataclass(frozen=True, slots=True)
class Finding:
    finding_id: str
    fingerprint: str
    severity: str
    code: str
    suppression: FindingSuppression | None = None

    def __post_init__(self) -> None:
        if (
            type(self.finding_id) is not str
            or _FINDING_ID.fullmatch(self.finding_id) is None
            or type(self.fingerprint) is not str
            or _FINGERPRINT.fullmatch(self.fingerprint) is None
            or type(self.severity) is not str
            or self.severity not in _SEVERITIES
            or type(self.code) is not str
            or _CODE.fullmatch(self.code) is None
            or (self.suppression is not None and type(self.suppression) is not FindingSuppression)
        ):
            raise ValueError("invalid security finding")


@dataclass(frozen=True, slots=True)
class SecurityDecision:
    allowed: bool
    blockers: tuple[str, ...]
    suppressed: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _ListenerObservation:
    flow_id: str
    endpoint: str


@dataclass(frozen=True, slots=True)
class _EgressObservation:
    flow_id: str
    phase: str
    endpoint: str


@dataclass(frozen=True, slots=True)
class _NetworkSurfaceEvidence:
    resolved_interface: str
    lan_console: bool
    listeners: tuple[_ListenerObservation, ...]
    egress: tuple[_EgressObservation, ...]
    observed_egress_phases: tuple[str, ...]
    documented_flow_ids: tuple[str, ...]
    covered_boundaries: tuple[str, ...]


class SuppressionReceiptVerifier(Protocol):
    async def verify(
        self,
        suppression: FindingSuppression,
        finding: Finding,
        policy_version: str,
        now: datetime,
    ) -> AuthContext: ...


class _ActionReceiptRepositoryPort(Protocol):
    async def get_by_proposal(self, proposal_id: UUID) -> ActionReceipt: ...


class _ActionClaimRepositoryPort(Protocol):
    async def get_by_proposal(self, proposal_id: UUID) -> ActionExecutionClaim | None: ...


_ResultT = TypeVar("_ResultT")


class _SuppressionUnitOfWork(Protocol):
    action_receipts: _ActionReceiptRepositoryPort
    action_execution_claims: _ActionClaimRepositoryPort

    async def run_sync(self, operation: Callable[[UnitOfWorkProtocol], _ResultT]) -> _ResultT: ...

    async def rollback(self) -> None: ...


class _SuppressionUnitOfWorkFactory(Protocol):
    def __call__(self) -> AbstractAsyncContextManager[_SuppressionUnitOfWork]: ...


class _ActionProposalReaderPort(Protocol):
    async def reload_validated_in_uow(
        self,
        uow: object,
        proposal_id: UUID,
    ) -> StagedActionProposal: ...


class _ConsumedAuthenticationReaderPort(Protocol):
    async def require_consumed_context_in_uow(
        self,
        uow: object,
        grant_id: UUID,
        binding: object,
    ) -> AuthContext: ...


class _SecretProviderPort(Protocol):
    def get(self, service: str, account: str) -> bytes: ...


class PersistedSuppressionReceiptVerifier:
    """Reopen the complete persisted authority chain for one finding suppression."""

    def __init__(
        self,
        *,
        uow_factory: _SuppressionUnitOfWorkFactory,
        proposals: _ActionProposalReaderPort,
        authentication: _ConsumedAuthenticationReaderPort,
        parameter_verifier: ActionParameterBindingVerifier,
        receipt_validator: ActionReceiptValidator,
        action_policy_version: str,
        current_candidate: ReleaseCandidateBinding | None = None,
    ) -> None:
        if (
            not callable(uow_factory)
            or not callable(getattr(proposals, "reload_validated_in_uow", None))
            or not callable(getattr(authentication, "require_consumed_context_in_uow", None))
            or type(parameter_verifier) is not ActionParameterBindingVerifier
            or type(receipt_validator) is not ActionReceiptValidator
            or type(action_policy_version) is not str
            or action_policy_version != ActionRegistry.default().version
            or (
                current_candidate is not None
                and type(current_candidate) is not ReleaseCandidateBinding
            )
        ):
            raise TypeError("production suppression receipt verifier dependencies required")
        self._uow_factory = uow_factory
        self._proposals = proposals
        self._authentication = authentication
        self._parameters = parameter_verifier
        self._receipts = receipt_validator
        self._action_policy_version = action_policy_version
        self._current_candidate = current_candidate

    async def verify(
        self,
        suppression: FindingSuppression,
        finding: Finding,
        policy_version: str,
        now: datetime,
    ) -> AuthContext:
        try:
            self._require_request(suppression, finding, policy_version, now)
            receipt_id = suppression.receipt_id
            if receipt_id is None:
                raise PermissionError("security_suppression_receipt_invalid")
            async with self._uow_factory() as uow:
                proposal_id = await uow.run_sync(
                    lambda tx: _proposal_id_for_receipt(tx, receipt_id)
                )
                proposal = await self._proposals.reload_validated_in_uow(uow, proposal_id)
                draft = self._require_exact_draft(
                    proposal,
                    suppression=suppression,
                    finding=finding,
                    policy_version=policy_version,
                )
                claim = await uow.action_execution_claims.get_by_proposal(proposal_id)
                receipt = await uow.action_receipts.get_by_proposal(proposal_id)
                exact_receipt = self._receipts.require_exact(
                    receipt,
                    proposal_id=proposal.proposal_id,
                    household_id=proposal.validated.binding.household_id,
                    action_name="security.finding.suppress",
                    resource_scope=proposal.validated.resource_scope,
                    resource_id=security_finding_resource_id(finding.finding_id),
                    idempotency_key=proposal.validated.binding.idempotency_key,
                )
                self._require_execution_chain(
                    proposal,
                    claim,
                    exact_receipt,
                    suppression=suppression,
                    now=now,
                )
                if claim is None:
                    raise PermissionError("security_suppression_receipt_invalid")
                auth = await self._authentication.require_consumed_context_in_uow(
                    uow,
                    claim.grant_id,
                    proposal.validated.binding,
                )
                await self._require_auth_chain(
                    uow,
                    auth,
                    claim=claim,
                    receipt=exact_receipt,
                    suppression=suppression,
                )
                self._parameters.require(
                    proposal.validated.binding,
                    action_name="security.finding.suppress",
                    resource_type="security_finding",
                    resource_id=security_finding_resource_id(finding.finding_id),
                    actor_id=auth.subject_id,
                    parameters=dict(external_service_action_parameters(draft)),
                )
                await uow.rollback()
                return auth
        except PermissionError:
            raise PermissionError("security suppression receipt invalid") from None
        except (AttributeError, KeyError, RuntimeError, TypeError, ValueError):
            raise PermissionError("security suppression receipt invalid") from None

    @staticmethod
    def _require_request(
        suppression: object,
        finding: object,
        policy_version: object,
        now: object,
    ) -> None:
        if (
            type(suppression) is not FindingSuppression
            or type(finding) is not Finding
            or finding.suppression != suppression
            or type(policy_version) is not str
            or policy_version != "1.0"
            or type(now) is not datetime
            or not _aware(now)
            or suppression.revoked_at is not None
            or not suppression.issued_at <= now < suppression.expires_at
        ):
            raise PermissionError("security_suppression_receipt_invalid")

    def _require_exact_draft(
        self,
        proposal: object,
        *,
        suppression: FindingSuppression,
        finding: Finding,
        policy_version: str,
    ) -> SecurityFindingActionDraft:
        if type(proposal) is not StagedActionProposal:
            raise PermissionError("security_suppression_receipt_invalid")
        draft = proposal.validated.draft
        binding = proposal.validated.binding
        if (
            type(draft) is not SecurityFindingActionDraft
            or binding.action_name != "security.finding.suppress"
            or binding.resource_type != "security_finding"
            or binding.resource_id != security_finding_resource_id(finding.finding_id)
            or binding.policy_version != self._action_policy_version
            or draft.finding_id != finding.finding_id
            or draft.finding_fingerprint != finding.fingerprint
            or draft.finding_code != finding.code
            or draft.finding_severity != finding.severity
            or draft.candidate_version != suppression.candidate_version
            or draft.candidate_commit != suppression.candidate_commit
            or (
                self._current_candidate is not None
                and (
                    draft.candidate_version != self._current_candidate.candidate_version
                    or draft.candidate_commit != self._current_candidate.commit
                )
            )
            or draft.security_policy_version != policy_version
            or draft.suppression_issued_at != suppression.issued_at
            or draft.suppression_expires_at != suppression.expires_at
        ):
            raise PermissionError("security_suppression_receipt_invalid")
        return draft

    @staticmethod
    def _require_execution_chain(
        proposal: StagedActionProposal,
        claim: ActionExecutionClaim | None,
        receipt: ActionReceipt,
        *,
        suppression: FindingSuppression,
        now: datetime,
    ) -> None:
        if (
            type(claim) is not ActionExecutionClaim
            or proposal.status != "executed"
            or proposal.execution_receipt_id != suppression.receipt_id
            or claim.proposal_id != proposal.proposal_id
            or claim.state != "succeeded"
            or claim.receipt_id != suppression.receipt_id
            or receipt.receipt_id != suppression.receipt_id
            or receipt.outcome != "executed"
            or claim.sent_at is None
            or claim.finished_at is None
            or not proposal.created_at
            <= suppression.issued_at
            <= claim.sent_at
            <= receipt.occurred_at
            <= claim.finished_at
            <= now
            or receipt.occurred_at > proposal.expires_at
        ):
            raise PermissionError("security_suppression_receipt_invalid")

    @staticmethod
    async def _require_auth_chain(
        uow: _SuppressionUnitOfWork,
        auth: AuthContext,
        *,
        claim: ActionExecutionClaim,
        receipt: ActionReceipt,
        suppression: FindingSuppression,
    ) -> None:
        if (
            type(auth) is not AuthContext
            or auth.grant_id != claim.grant_id
            or auth.assurance is not AssuranceLevel.PASSKEY_VERIFIED
            or auth.assurance_source != "passkey"
            or auth.subject_id is None
            or not suppression.issued_at <= auth.consumed_at <= receipt.occurred_at
        ):
            raise PermissionError("security_suppression_receipt_invalid")
        # The authentication reader validates the grant binding HMAC and current
        # subject generation. This independent query also requires that subject
        # to remain the household's current active owner.
        owner_id = auth.subject_id
        household_id = auth.binding.household_id

        current = await uow.run_sync(lambda tx: _current_owner_matches(tx, household_id, owner_id))
        if not current:
            raise PermissionError("security_suppression_receipt_invalid")


def _proposal_id_for_receipt(tx: UnitOfWorkProtocol, receipt_id: UUID) -> UUID:
    row = tx.exec_driver_sql(
        "SELECT proposal_id FROM action_receipts WHERE id=?",
        (str(receipt_id),),
    ).fetchone()
    mapping = getattr(row, "_mapping", None)
    if mapping is None:
        raise PermissionError("security_suppression_receipt_invalid")
    value = mapping.get("proposal_id")
    if type(value) is not str or len(value) != 36:
        raise PermissionError("security_suppression_receipt_invalid")
    try:
        proposal_id = UUID(value)
    except ValueError:
        raise PermissionError("security_suppression_receipt_invalid") from None
    if str(proposal_id) != value:
        raise PermissionError("security_suppression_receipt_invalid")
    return proposal_id


def _current_owner_matches(
    tx: UnitOfWorkProtocol,
    household_id: UUID,
    subject_id: UUID,
) -> bool:
    row = tx.exec_driver_sql(
        "SELECT s.id FROM subjects AS s "
        "JOIN current_owner_authority AS owner "
        "ON owner.household_id=s.household_id AND owner.subject_id=s.id "
        "WHERE s.household_id=? AND s.id=? AND s.profile_class='owner' "
        "AND s.active=1 AND s.revoked_at IS NULL",
        (str(household_id), str(subject_id)),
    ).fetchone()
    mapping = getattr(row, "_mapping", None)
    return mapping is not None and mapping.get("id") == str(subject_id)


class SecurityPolicy:
    def __init__(self, raw: dict[str, object]) -> None:
        self.schema_version = cast(str, raw["schema_version"])
        self.policy_version = cast(str, raw["policy_version"])
        self.action_policy_version = cast(str, raw["action_policy_version"])
        self.block_severities = frozenset(cast(list[str], raw["block_severities"]))
        self.block_codes = frozenset(cast(list[str], raw["block_codes"]))
        suppression = cast(dict[str, object], raw["suppression"])
        self.suppression_action_name = cast(str, suppression["action_name"])
        self.maximum_suppression_days = cast(int, suppression["maximum_days"])
        self.required_boundaries = tuple(cast(list[str], raw["required_boundaries"]))
        self.documented_flow_ids = tuple(cast(list[str], raw["documented_flow_ids"]))

    @classmethod
    def load(cls, schema_path: Path, policy_path: Path) -> SecurityPolicy:
        schema = parse_control_json(
            schema_path,
            max_bytes=262_144,
            require_canonical=False,
        )
        raw = parse_control_yaml(policy_path, max_bytes=65_536)
        if type(schema) is not dict or type(raw) is not dict:
            raise ValueError("security policy root must be an object")
        try:
            jsonschema.Draft202012Validator.check_schema(schema)
            jsonschema.Draft202012Validator(schema).validate(raw)
        except jsonschema.exceptions.SchemaError as error:
            raise ValueError("invalid security policy schema") from error
        except jsonschema.exceptions.ValidationError as error:
            raise ValueError("invalid security policy") from error
        return cls(cast(dict[str, object], raw))

    async def evaluate(
        self,
        findings: tuple[Finding, ...],
        receipt_verifier: SuppressionReceiptVerifier,
        now: datetime | None = None,
        current_candidate: ReleaseCandidateBinding | None = None,
    ) -> SecurityDecision:
        if type(findings) is not tuple or any(type(item) is not Finding for item in findings):
            raise TypeError("security findings must be an exact tuple")
        if not callable(getattr(receipt_verifier, "verify", None)):
            raise TypeError("suppression receipt verifier unavailable")
        if current_candidate is not None and type(current_candidate) is not ReleaseCandidateBinding:
            raise TypeError("current release candidate binding must be exact")
        current = datetime.now(UTC) if now is None else now
        if type(current) is not datetime or not _aware(current):
            raise ValueError("security evaluation time must be aware")
        ids = [item.finding_id for item in findings]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate security finding id")

        blockers: list[str] = []
        suppressed: list[str] = []
        for finding in findings:
            if (
                finding.severity not in self.block_severities
                and finding.code not in self.block_codes
            ):
                continue
            suppression = finding.suppression
            if not self._suppression_is_structurally_current(
                suppression,
                finding,
                current,
                current_candidate,
            ):
                blockers.append(finding.finding_id)
                continue
            try:
                if suppression is None:
                    blockers.append(finding.finding_id)
                    continue
                auth = await receipt_verifier.verify(
                    suppression,
                    finding,
                    self.policy_version,
                    current,
                )
                self._require_exact_owner_passkey_auth(
                    auth,
                    finding,
                    suppression,
                    current,
                )
            except (PermissionError, RuntimeError, TypeError, ValueError):
                blockers.append(finding.finding_id)
                continue
            suppressed.append(finding.finding_id)
        return SecurityDecision(
            allowed=not blockers,
            blockers=tuple(sorted(blockers)),
            suppressed=tuple(sorted(suppressed)),
        )

    def _suppression_is_structurally_current(
        self,
        suppression: FindingSuppression | None,
        finding: Finding,
        now: datetime,
        current_candidate: ReleaseCandidateBinding | None = None,
    ) -> bool:
        return (
            type(suppression) is FindingSuppression
            and suppression.receipt_id is not None
            and suppression.finding_id == finding.finding_id
            and suppression.finding_fingerprint == finding.fingerprint
            and current_candidate is not None
            and suppression.candidate_version == current_candidate.candidate_version
            and suppression.candidate_commit == current_candidate.commit
            and suppression.revoked_at is None
            and suppression.issued_at <= now < suppression.expires_at
            and suppression.expires_at - suppression.issued_at
            <= timedelta(days=self.maximum_suppression_days)
        )

    def _require_exact_owner_passkey_auth(
        self,
        auth: AuthContext,
        finding: Finding,
        suppression: FindingSuppression,
        now: datetime,
    ) -> None:
        if type(auth) is not AuthContext:
            raise TypeError("suppression authentication context must be exact")
        binding = auth.binding
        if (
            auth.assurance is not AssuranceLevel.PASSKEY_VERIFIED
            or auth.assurance_source != "passkey"
            or auth.grant_id is None
            or auth.subject_id is None
            or binding.subject_id != auth.subject_id
            or not suppression.issued_at <= auth.consumed_at <= now
            or binding.action_name != self.suppression_action_name
            or binding.resource_type != "security_finding"
            or binding.resource_id != security_finding_resource_id(finding.finding_id)
            or binding.policy_version != self.action_policy_version
        ):
            raise PermissionError("owner passkey suppression receipt required")


def _canonical_endpoint(value: str) -> str:
    if type(value) is not str or (match := _ENDPOINT.fullmatch(value)) is None:
        raise ValueError("invalid observed endpoint")
    host = match.group("host")
    port_text = match.group("port")
    port = int(port_text)
    if port > 65_535:
        raise ValueError("invalid observed endpoint")
    try:
        if all(character in "0123456789." for character in host):
            parsed = ip_address(host)
            if type(parsed) is not IPv4Address or str(parsed) != host:
                raise ValueError
    except ValueError:
        raise ValueError("invalid observed endpoint") from None
    return f"{host}:{port_text}"


def reconcile_listeners(
    observed: set[str],
    *,
    resolved_interface: str,
    lan_console: bool,
) -> tuple[str, ...]:
    if type(observed) is not set or any(type(item) is not str for item in observed):
        raise TypeError("observed listeners must be an exact string set")
    if type(resolved_interface) is not str or type(lan_console) is not bool:
        raise TypeError("invalid listener reconciliation input")
    try:
        address = ip_address(resolved_interface)
    except ValueError:
        raise ValueError("resolved interface must be RFC1918 IPv4") from None
    if type(address) is not IPv4Address or not any(address in network for network in _RFC1918):
        raise ValueError("resolved interface must be RFC1918 IPv4")
    canonical = {_canonical_endpoint(item) for item in observed}
    allowed = {"127.0.0.1:8787", f"{resolved_interface}:7443"}
    if lan_console:
        allowed.add(f"{resolved_interface}:8443")
    return tuple(sorted(canonical.symmetric_difference(allowed)))


def reconcile_egress(phase: str, observed: tuple[str, ...]) -> tuple[str, ...]:
    if type(phase) is not str or not phase:
        raise TypeError("egress phase must be an exact nonempty string")
    if phase not in _ALLOWED_EGRESS:
        raise ValueError("unknown egress phase")
    if type(observed) is not tuple or any(type(item) is not str for item in observed):
        raise TypeError("observed egress must be an exact string tuple")
    canonical = tuple(_canonical_endpoint(item) for item in observed)
    if len(canonical) != len(set(canonical)):
        raise ValueError("duplicate observed egress endpoint")
    allowed = _ALLOWED_EGRESS[phase]
    return tuple(sorted(set(canonical) - allowed))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="security_gate.py", allow_abbrev=False)
    parser.add_argument("--policy", required=True, type=Path)
    parser.add_argument("--schema", required=True, type=Path)
    parser.add_argument("--findings", required=True, type=Path)
    parser.add_argument("--flows", required=True, type=Path)
    parser.add_argument("--candidate-binding", type=Path)
    parser.add_argument("--authority-db", type=Path, default=_DEFAULT_AUTHORITY_DB)
    return parser


def _require_object(value: object, *, label: str) -> dict[str, object]:
    if type(value) is not dict:
        raise ValueError(f"{label} must be an object")
    result = cast(dict[object, object], value)
    if any(type(key) is not str for key in result):
        raise ValueError(f"{label} keys must be text")
    return cast(dict[str, object], result)


def _require_exact_keys(
    value: dict[str, object],
    expected: frozenset[str],
    *,
    label: str,
) -> None:
    if frozenset(value) != expected:
        raise ValueError(f"{label} fields invalid")


def _require_list(value: object, *, label: str, maximum: int) -> list[object]:
    if type(value) is not list or len(value) > maximum:
        raise ValueError(f"{label} must be a bounded list")
    return cast(list[object], value)


def _flow_id(value: object) -> str:
    if type(value) is not str or _FLOW_ID.fullmatch(value) is None:
        raise ValueError("invalid network flow id")
    return value


def _canonical_uuid(value: object, *, label: str) -> UUID:
    if type(value) is not str or len(value) != 36:
        raise ValueError(f"{label} must be a canonical UUID")
    try:
        parsed = UUID(value)
    except ValueError:
        raise ValueError(f"{label} must be a canonical UUID") from None
    if str(parsed) != value:
        raise ValueError(f"{label} must be a canonical UUID")
    return parsed


def _candidate_version(value: object, *, label: str) -> str:
    if type(value) is not str or _CANDIDATE_VERSION.fullmatch(value) is None:
        raise ValueError(f"{label} must be a canonical candidate version")
    return value


def _candidate_commit(value: object, *, label: str) -> str:
    if type(value) is not str or _CANDIDATE_COMMIT.fullmatch(value) is None:
        raise ValueError(f"{label} must be a canonical candidate commit")
    return value


def _sha256_hex(value: object, *, label: str) -> str:
    if type(value) is not str or _SHA256_HEX.fullmatch(value) is None:
        raise ValueError(f"{label} must be a canonical SHA-256 hex digest")
    return value


def _load_candidate_binding(path: Path) -> ReleaseCandidateBinding:
    raw = _require_object(
        parse_control_json(path, max_bytes=65_536, require_canonical=True),
        label="release candidate binding",
    )
    _require_exact_keys(raw, _CANDIDATE_BINDING_KEYS, label="release candidate binding")
    if raw["schema_version"] != _CANDIDATE_BINDING_SCHEMA:
        raise ValueError("release candidate binding schema invalid")
    source_date_epoch = raw["source_date_epoch"]
    verification_monotonic_ns = raw["verification_monotonic_ns"]
    if type(source_date_epoch) is not int or source_date_epoch < 0:
        raise ValueError("release candidate source timestamp invalid")
    if type(verification_monotonic_ns) is not int or verification_monotonic_ns < 0:
        raise ValueError("release candidate verification timestamp invalid")
    _sha256_hex(raw["installed_artifact_sha256"], label="release candidate artifact hash")
    _sha256_hex(raw["config_sha256"], label="release candidate config hash")
    return ReleaseCandidateBinding(
        _candidate_version(raw["candidate_version"], label="release candidate version"),
        _candidate_commit(raw["commit"], label="release candidate commit"),
    )


def _utc_timestamp(value: object, *, label: str) -> datetime:
    if type(value) is not str or _UTC_TIMESTAMP.fullmatch(value) is None:
        raise ValueError(f"{label} must be a canonical UTC timestamp")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        raise ValueError(f"{label} must be a canonical UTC timestamp") from None
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
        raise ValueError(f"{label} must be a canonical UTC timestamp")
    return parsed


def _load_suppression(
    value: object,
    finding: dict[str, object],
    current_candidate: ReleaseCandidateBinding,
) -> FindingSuppression:
    record = _require_object(value, label="security finding suppression")
    _require_exact_keys(
        record,
        frozenset(
            {
                "receipt_id",
                "candidate_version",
                "candidate_commit",
                "issued_at",
                "expires_at",
                "revoked_at",
            }
        ),
        label="security finding suppression",
    )
    candidate_version = _candidate_version(
        record["candidate_version"],
        label="security finding suppression candidate version",
    )
    candidate_commit = _candidate_commit(
        record["candidate_commit"],
        label="security finding suppression candidate commit",
    )
    if (
        candidate_version != current_candidate.candidate_version
        or candidate_commit != current_candidate.commit
    ):
        raise ValueError("security finding suppression candidate binding invalid")
    revoked_raw = record["revoked_at"]
    revoked_at = (
        None
        if revoked_raw is None
        else _utc_timestamp(revoked_raw, label="security finding suppression revocation")
    )
    return FindingSuppression(
        finding_id=cast(str, finding["finding_id"]),
        finding_fingerprint=cast(str, finding["fingerprint"]),
        receipt_id=_canonical_uuid(record["receipt_id"], label="suppression receipt id"),
        candidate_version=candidate_version,
        candidate_commit=candidate_commit,
        issued_at=_utc_timestamp(record["issued_at"], label="suppression issue time"),
        expires_at=_utc_timestamp(record["expires_at"], label="suppression expiry time"),
        revoked_at=revoked_at,
    )


def _load_findings(
    path: Path,
    *,
    policy_version: str,
    current_candidate: ReleaseCandidateBinding | None = None,
) -> tuple[Finding, ...]:
    raw = _require_object(
        parse_control_json(path, max_bytes=1_048_576, require_canonical=True),
        label="security findings",
    )
    _require_exact_keys(
        raw,
        frozenset({"schema_version", "policy_version", "findings"}),
        label="security findings",
    )
    if (
        raw["schema_version"] != "tuntun.security-findings.v1"
        or raw["policy_version"] != policy_version
    ):
        raise ValueError("security findings policy binding invalid")
    findings: list[Finding] = []
    for item in _require_list(raw["findings"], label="security findings", maximum=4_096):
        record = _require_object(item, label="security finding")
        base_keys = frozenset({"finding_id", "fingerprint", "severity", "code"})
        if frozenset(record) not in {base_keys, base_keys | {"suppression"}}:
            raise ValueError("security finding fields invalid")
        if "suppression" not in record:
            suppression = None
        else:
            if current_candidate is None:
                raise ValueError("security finding suppression requires candidate binding")
            suppression = _load_suppression(record["suppression"], record, current_candidate)
        findings.append(
            Finding(
                cast(str, record["finding_id"]),
                cast(str, record["fingerprint"]),
                cast(str, record["severity"]),
                cast(str, record["code"]),
                suppression,
            )
        )
    return tuple(findings)


def _load_network_surface(path: Path) -> _NetworkSurfaceEvidence:
    raw = _require_object(
        parse_control_json(path, max_bytes=1_048_576, require_canonical=True),
        label="observed network surface",
    )
    _require_exact_keys(
        raw,
        frozenset(
            {
                "schema_version",
                "resolved_interface",
                "lan_console",
                "listeners",
                "egress",
                "observed_egress_phases",
                "documented_flow_ids",
                "covered_boundaries",
            }
        ),
        label="observed network surface",
    )
    if raw["schema_version"] != "tuntun.observed-network-surface.v1":
        raise ValueError("observed network surface schema invalid")
    resolved_interface = raw["resolved_interface"]
    lan_console = raw["lan_console"]
    if type(resolved_interface) is not str or type(lan_console) is not bool:
        raise ValueError("observed network configuration invalid")

    listeners: list[_ListenerObservation] = []
    for item in _require_list(raw["listeners"], label="listeners", maximum=512):
        record = _require_object(item, label="listener")
        _require_exact_keys(
            record,
            frozenset({"flow_id", "endpoint"}),
            label="listener",
        )
        endpoint = record["endpoint"]
        if type(endpoint) is not str:
            raise ValueError("listener endpoint invalid")
        listeners.append(_ListenerObservation(_flow_id(record["flow_id"]), endpoint))

    egress: list[_EgressObservation] = []
    for item in _require_list(raw["egress"], label="egress", maximum=512):
        record = _require_object(item, label="egress observation")
        _require_exact_keys(
            record,
            frozenset({"flow_id", "phase", "endpoint"}),
            label="egress observation",
        )
        phase = record["phase"]
        endpoint = record["endpoint"]
        if type(phase) is not str or phase not in _ALLOWED_EGRESS or type(endpoint) is not str:
            raise ValueError("egress observation invalid")
        egress.append(_EgressObservation(_flow_id(record["flow_id"]), phase, endpoint))

    observed_egress_phases_values = _require_list(
        raw["observed_egress_phases"],
        label="observed egress phases",
        maximum=16,
    )
    if any(type(item) is not str for item in observed_egress_phases_values):
        raise ValueError("observed egress phase invalid")
    observed_egress_phases = tuple(cast(list[str], observed_egress_phases_values))
    if observed_egress_phases != tuple(sorted(_ALLOWED_EGRESS)):
        raise ValueError("required egress phases were not all observed")

    documented_flow_ids = tuple(
        _flow_id(item)
        for item in _require_list(
            raw["documented_flow_ids"],
            label="documented network flows",
            maximum=1_024,
        )
    )
    covered_boundaries_values = _require_list(
        raw["covered_boundaries"],
        label="covered security boundaries",
        maximum=128,
    )
    if any(
        type(item) is not str or _CODE.fullmatch(item) is None for item in covered_boundaries_values
    ):
        raise ValueError("covered security boundary invalid")
    covered_boundaries = tuple(cast(list[str], covered_boundaries_values))
    observed_ids = (
        *(item.flow_id for item in listeners),
        *(item.flow_id for item in egress),
    )
    listener_endpoints = tuple(_canonical_endpoint(item.endpoint) for item in listeners)
    egress_endpoints = tuple((item.phase, _canonical_endpoint(item.endpoint)) for item in egress)
    if (
        len(observed_ids) != len(set(observed_ids))
        or len(listener_endpoints) != len(set(listener_endpoints))
        or len(egress_endpoints) != len(set(egress_endpoints))
        or len(documented_flow_ids) != len(set(documented_flow_ids))
        or set(observed_ids) != set(documented_flow_ids)
        or len(covered_boundaries) != len(set(covered_boundaries))
    ):
        raise ValueError("observed network flow documentation mismatch")
    return _NetworkSurfaceEvidence(
        resolved_interface=resolved_interface,
        lan_console=lan_console,
        listeners=tuple(listeners),
        egress=tuple(egress),
        observed_egress_phases=observed_egress_phases,
        documented_flow_ids=documented_flow_ids,
        covered_boundaries=covered_boundaries,
    )


def _surface_blockers(
    policy: SecurityPolicy,
    evidence: _NetworkSurfaceEvidence,
) -> tuple[str, ...]:
    blockers: set[str] = set()
    listener_mismatches = reconcile_listeners(
        {item.endpoint for item in evidence.listeners},
        resolved_interface=evidence.resolved_interface,
        lan_console=evidence.lan_console,
    )
    if listener_mismatches:
        blockers.add("listener_surface_mismatch")
    by_phase: dict[str, list[str]] = {phase: [] for phase in evidence.observed_egress_phases}
    for item in evidence.egress:
        by_phase[item.phase].append(item.endpoint)
    if any(reconcile_egress(phase, tuple(values)) for phase, values in by_phase.items()):
        blockers.add("unauthorized_egress")
    if set(evidence.covered_boundaries) != set(policy.required_boundaries):
        blockers.add("security_boundary_mismatch")
    if not set(evidence.documented_flow_ids).issubset(policy.documented_flow_ids):
        blockers.add("undocumented_network_flow")
    return tuple(sorted(blockers))


class _SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)

    def monotonic(self) -> float:
        return time.monotonic()


class _NoSuppressionReceiptVerifier:
    async def verify(
        self,
        suppression: FindingSuppression,
        finding: Finding,
        policy_version: str,
        now: datetime,
    ) -> AuthContext:
        _ = (suppression, finding, policy_version, now)
        raise RuntimeError("unexpected suppression receipt verification")


class _ProductionSuppressionAuthority(
    AbstractAsyncContextManager[PersistedSuppressionReceiptVerifier]
):
    def __init__(
        self,
        *,
        db_path: Path,
        secret_provider: _SecretProviderPort | None,
        current_candidate: ReleaseCandidateBinding,
    ) -> None:
        if not isinstance(db_path, Path):
            raise TypeError("suppression authority database path must be a Path")
        if type(current_candidate) is not ReleaseCandidateBinding:
            raise TypeError("current release candidate binding must be exact")
        self._db_path = db_path
        self._secret_provider = secret_provider
        self._current_candidate = current_candidate
        self._engine: Engine | None = None
        self._uow_factory: AsyncUnitOfWorkFactory | None = None

    async def __aenter__(self) -> PersistedSuppressionReceiptVerifier:
        from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
        from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
        from tuntun_core.bootstrap.action_memory import build_sqlcipher_action_memory_runtime
        from tuntun_core.bootstrap.container import (
            build_task1_identity_container,
            build_task1_sqlcipher_uow_factory,
        )
        from tuntun_core.services.budget.evidence import BudgetEvidenceService
        from tuntun_core.services.identity.runtime import SecretProviderTask1IdentityKeyProvider

        try:
            if self._db_path.is_symlink() or not self._db_path.is_file():
                raise PermissionError("suppression authority database unavailable")
            db_path = self._db_path.resolve(strict=True)
            provider = (
                MacOSKeychainSecretProvider()
                if self._secret_provider is None
                else self._secret_provider
            )
            database_key = provider.get("tuntun.database", "root-v1")
            engine = create_sqlcipher_engine(db_path, database_key)
            self._engine = engine
            clock = _SystemClock()
            keys = SecretProviderTask1IdentityKeyProvider(provider).current_keys()
            uow_factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
            self._uow_factory = uow_factory
            identity = build_task1_identity_container(
                uow_factory,
                clock,
                keys,
                action_authorities_installed=True,
            )
            action_memory = build_sqlcipher_action_memory_runtime(
                uow_factory,
                clock,
                keys,
                identity_services=identity.identity_services,
                budget_evidence=BudgetEvidenceService(
                    keys.receipt.root_key,
                    keys.receipt.key_id,
                    clock,
                ),
            )
            return PersistedSuppressionReceiptVerifier(
                uow_factory=cast(_SuppressionUnitOfWorkFactory, uow_factory),
                proposals=cast(
                    _ActionProposalReaderPort,
                    action_memory.action_proposals,
                ),
                authentication=cast(
                    _ConsumedAuthenticationReaderPort,
                    identity.identity_services.authentication,
                ),
                parameter_verifier=ActionParameterBindingVerifier(
                    keys.action_parameters.root_key,
                    key_id=keys.action_parameters.key_id,
                ),
                receipt_validator=ActionReceiptValidator(),
                action_policy_version=ActionRegistry.default().version,
                current_candidate=self._current_candidate,
            )
        except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
            await self._close()
            raise
        except Exception:
            await self._close()
            raise PermissionError("suppression authority database unavailable") from None

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        _ = (exc_type, exc, traceback)
        await self._close()

    async def _close(self) -> None:
        uow_factory = self._uow_factory
        engine = self._engine
        if uow_factory is not None:
            await uow_factory.aclose()
            self._uow_factory = None
        if engine is not None:
            engine.dispose()
            self._engine = None


def _suppressed_findings_present(findings: tuple[Finding, ...]) -> bool:
    return any(finding.suppression is not None for finding in findings)


async def _run(
    argv: Sequence[str] | None = None,
    *,
    receipt_verifier: SuppressionReceiptVerifier | None = None,
    secret_provider: _SecretProviderPort | None = None,
) -> int:
    arguments = _parser().parse_args(argv)
    policy = SecurityPolicy.load(arguments.schema, arguments.policy)
    current_candidate = (
        None
        if arguments.candidate_binding is None
        else _load_candidate_binding(arguments.candidate_binding)
    )
    findings = _load_findings(
        arguments.findings,
        policy_version=policy.policy_version,
        current_candidate=current_candidate,
    )
    surface = _load_network_surface(arguments.flows)
    if receipt_verifier is not None:
        decision = await policy.evaluate(
            findings,
            receipt_verifier,
            current_candidate=current_candidate,
        )
    elif _suppressed_findings_present(findings):
        if current_candidate is None:
            raise ValueError("suppressed findings require a release candidate binding")
        async with _ProductionSuppressionAuthority(
            db_path=arguments.authority_db,
            secret_provider=secret_provider,
            current_candidate=current_candidate,
        ) as verifier:
            decision = await policy.evaluate(
                findings,
                verifier,
                current_candidate=current_candidate,
            )
    else:
        decision = await policy.evaluate(findings, _NoSuppressionReceiptVerifier())
    surface_blockers = _surface_blockers(policy, surface)
    if not decision.allowed or surface_blockers:
        print(
            "security-gate: BLOCKED "
            f"findings={len(decision.blockers)} surface={len(surface_blockers)}"
        )
        return 1
    print("security-gate: PASS")
    return 0


def main(
    argv: Sequence[str] | None = None,
    *,
    receipt_verifier: SuppressionReceiptVerifier | None = None,
    secret_provider: _SecretProviderPort | None = None,
) -> int:
    try:
        return asyncio.run(
            _run(
                argv,
                receipt_verifier=receipt_verifier,
                secret_provider=secret_provider,
            )
        )
    except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
        print("security-gate: INVALID", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = (
    "Finding",
    "FindingSuppression",
    "PersistedSuppressionReceiptVerifier",
    "ReleaseCandidateBinding",
    "SecurityDecision",
    "SecurityPolicy",
    "SuppressionReceiptVerifier",
    "main",
    "reconcile_egress",
    "reconcile_listeners",
    "security_finding_resource_id",
)
