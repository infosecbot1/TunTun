"""Frozen pre-extension search evidence and genuine real-service replay fixture.

The mapper, authority inputs, provider effect, and repositories in this module are
synthetic and test-only. Cryptographic opening, provenance, validation, proposal
staging/reloading, prepared display encryption, stored grant HMAC reopening and
consumption, accepted approval history, receipt authentication, and durable
acceptance use production services.
"""

from __future__ import annotations

import base64
import copy
import hashlib
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass, fields, replace
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import UUID

import rfc8785
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    SearchActionDraft,
    TimerCreateActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Commitment, canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import (
    AdminSessionPrincipal,
    AssuranceLevel,
    AuthContext,
    PolicyDecision,
    PolicyEffect,
)
from tuntun_core.adapters.sqlcipher.action_proposal_crypto import ActionProposalCrypto
from tuntun_core.adapters.sqlcipher.prepared_display_crypto import (
    PreparedMutationDisplayCipher,
)
from tuntun_core.api.mutations import MappedOwnerMutation, MutationCoordinator
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.services.actions.approval_evidence import (
    ApprovalDecisionEvidence,
    ApprovalEvidenceCommitments,
    ApprovalRequestEvidence,
    ApprovalRequestKey,
    SealedApprovalEvidence,
)
from tuntun_core.services.actions.approval_history import AcceptedActionApprovalHistory
from tuntun_core.services.actions.executor import ActionExecutor, ActionMutationCoordinator
from tuntun_core.services.actions.local_execution import LocalActionExecution
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
    ActionResourceScopeBuilder,
)
from tuntun_core.services.actions.policy_requests import ActionPolicyRequestFactory
from tuntun_core.services.actions.proposals import (
    ActionProposalService,
    PersistedActionProposal,
    StagedActionProposal,
)
from tuntun_core.services.actions.provenance import (
    ActionProposalProvenance,
    ActionProvenanceAttestation,
)
from tuntun_core.services.actions.provider_registry import ActionProviderRegistry
from tuntun_core.services.actions.receipts import (
    ActionReceiptAuthenticator,
    ActionReceiptValidator,
    PersistedActionReceipt,
)
from tuntun_core.services.actions.validator import ActionValidator
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.auth.persistence import (
    PreparedMutationRecord,
)
from tuntun_core.services.identity.runtime import (
    PrivateCommitmentService,
    Task1IdentityKeyMaterial,
)
from tuntun_core.services.policy.action_registry import ActionRegistry
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.search_canonical_compatibility_codec import (
    APPROVED_ORACLE_SHA256,
    ORACLE_FORMAT,
    ORACLE_FORMAT_VERSION,
    ORACLE_PATH,
    PRE_EXTENSION_SOURCE_SHA256,
    canonical_transport_bytes,
    decode_lossless,
    encode_lossless,
    require_pre_extension_sources,
)

_APPROVED_ORACLE_SHA256 = APPROVED_ORACLE_SHA256
_FORMAT = ORACLE_FORMAT
_FORMAT_VERSION = ORACLE_FORMAT_VERSION
_decode_lossless = decode_lossless
_encode_lossless = encode_lossless
_json_bytes = canonical_transport_bytes

_NOW = datetime(2026, 9, 22, 12, 0, tzinfo=UTC)
_PARAMETER_ROOT = bytes(range(1, 33))
_PARAMETER_KEY_ID = "synthetic-search-parameters-v1"
_INTENT_ROOT = bytes(range(33, 65))
_INTENT_KEY_ID = "synthetic-search-intent-v1"
_PROPOSAL_ROOT = bytes(range(65, 97))
_PROPOSAL_KEY_ID = "synthetic-search-proposal-v1"
_PROVENANCE_ROOT = bytes(range(97, 129))
_PROVENANCE_KEY_ID = "synthetic-search-provenance-v1"
_DISPLAY_ROOT = bytes(range(129, 161))
_DISPLAY_KEY_ID = "synthetic-search-display-v1"
_RECEIPT_ROOT = bytes(range(161, 193))
_RECEIPT_KEY_ID = "synthetic-search-receipt-v1"
_APPROVAL_ROOT = bytes(range(193, 225))
_APPROVAL_KEY_ID = "synthetic-search-approval-v1"
_AUTH_SECRET_ROOT = bytes(range(17, 49))
_AUTH_SECRET_KEY_ID = "synthetic-search-auth-secret-v1"
_AUTH_BINDING_ROOT = bytes(range(49, 81))
_AUTH_BINDING_KEY_ID = "synthetic-search-auth-binding-v1"


def _uuid(value: int) -> UUID:
    return UUID(f"00000000-0000-0000-0000-{value:012d}")


_HOUSEHOLD_ID = _uuid(1)
_SUBJECT_ID = _uuid(2)
_ADMIN_SESSION_ID = _uuid(3)


@dataclass(frozen=True, slots=True)
class FrozenOracleVerification:
    case_names: tuple[str, ...]
    real_crypto_opens: int
    real_provenance_checks: int
    real_consumed_grant_reopens: int
    real_restage_checks: int
    prepared_redisplays: int
    executed_receipt_replays: int
    provider_dispatches_before_replay: int
    provider_dispatches_after_replay: int
    persisted_writes_before_replay: int
    persisted_writes_after_replay: int
    null_claim_acceptance_checks: int
    stray_claim_denials: int


def _b64(value: bytes) -> str:
    return base64.b64encode(value).decode("ascii")


class _RowsResult:
    def __init__(self, row: Mapping[str, object] | None = None, *, rowcount: int = 0) -> None:
        self._row = row
        self.rowcount = rowcount

    def mappings(self) -> _RowsResult:
        return self

    def one_or_none(self) -> Mapping[str, object] | None:
        return self._row


class _GrantTransaction:
    """Exact bounded SQL surface used by LocalAuthenticationService grant consume."""

    def __init__(self, state: _State) -> None:
        self._state = state

    def exec_driver_sql(
        self,
        statement: str,
        parameters: tuple[object, ...] = (),
    ) -> _RowsResult:
        normalized = " ".join(statement.split())
        if (
            normalized.startswith(
                "SELECT id,household_id,subject_id,binding_json,binding_hmac_key_id,"
            )
            and "FROM authentication_grants WHERE id=?" in normalized
        ):
            grant_id = parameters[0]
            row = self._state.grant_rows.get(str(grant_id))
            return _RowsResult(None if row is None else dict(row))
        if normalized.startswith("SELECT active,revoked_at,authority_generation FROM subjects "):
            household_id, subject_id = parameters
            if str(household_id) != str(_HOUSEHOLD_ID) or str(subject_id) != str(_SUBJECT_ID):
                return _RowsResult(None)
            return _RowsResult(
                {
                    "active": 1 if self._state.profile_active else 0,
                    "revoked_at": None if self._state.profile_active else utc_storage(_NOW),
                    "authority_generation": self._state.authority_generation,
                }
            )
        if normalized.startswith("UPDATE authentication_grants SET consumed_at=?"):
            consumed_at, grant_id, generation = parameters
            row = self._state.grant_rows.get(str(grant_id))
            if (
                row is None
                or row["consumed_at"] is not None
                or row["subject_authority_generation"] != generation
                or row["revoked_at"] is not None
            ):
                return _RowsResult(rowcount=0)
            row["consumed_at"] = consumed_at
            self._state.write_count += 1
            return _RowsResult(rowcount=1)
        raise AssertionError(f"unexpected synthetic grant SQL: {normalized}")


@dataclass(slots=True)
class _Profile:
    active: bool
    authority_generation: int
    revoked_at: datetime | None


class _Profiles:
    def __init__(self, state: _State) -> None:
        self._state = state

    async def get_scoped(self, household_id: UUID, subject_id: UUID) -> _Profile:
        if household_id != _HOUSEHOLD_ID or subject_id != _SUBJECT_ID:
            raise KeyError(subject_id)
        return _Profile(
            active=self._state.profile_active,
            authority_generation=self._state.authority_generation,
            revoked_at=None if self._state.profile_active else _NOW,
        )


class _ProposalRepository:
    def __init__(self, state: _State) -> None:
        self._state = state

    async def find_scope_locked(
        self, scope: tuple[UUID, str, str, UUID]
    ) -> PersistedActionProposal | None:
        for proposal in self._state.proposals.values():
            if proposal.idempotency_scope == scope:
                return proposal
        return None

    async def insert(self, proposal: PersistedActionProposal, *, now: datetime) -> None:
        if proposal.proposal_id in self._state.proposals:
            raise ValueError("synthetic proposal already exists")
        self._state.proposals[proposal.proposal_id] = proposal
        self._state.write_count += 1

    async def lock(self, proposal_id: UUID) -> PersistedActionProposal:
        try:
            return self._state.proposals[proposal_id]
        except KeyError:
            raise KeyError(proposal_id) from None

    async def mark_executed(self, proposal_id: UUID, receipt_id: UUID) -> None:
        row = await self.lock(proposal_id)
        self._state.proposals[proposal_id] = replace(
            row,
            status="executed",
            execution_receipt_id=receipt_id,
        )
        self._state.write_count += 1


class _PreparedRepository:
    def __init__(self, state: _State) -> None:
        self._state = state

    async def insert_once_in_uow(
        self, record: PreparedMutationRecord, *, now: datetime
    ) -> PreparedMutationRecord:
        del now
        key = (record.admin_session_id, record.idempotency_key)
        if key in self._state.prepared:
            raise ValueError("synthetic prepared mutation already exists")
        self._state.prepared[key] = record
        self._state.write_count += 1
        return record

    async def lock_by_scope(
        self,
        admin_session_id: UUID,
        idempotency_key: UUID,
        *,
        now: datetime,
    ) -> PreparedMutationRecord:
        del now
        try:
            return self._state.prepared[(admin_session_id, idempotency_key)]
        except KeyError:
            raise KeyError(idempotency_key) from None

    async def lock_for_execution_by_scope(
        self,
        admin_session_id: UUID,
        idempotency_key: UUID,
        *,
        now: datetime,
    ) -> PreparedMutationRecord:
        record = await self.lock_by_scope(admin_session_id, idempotency_key, now=now)
        if record.state == "open" and record.expires_at <= now:
            raise PermissionError("prepared_mutation_expired")
        return record

    async def mark_executed_in_uow(
        self,
        prepared_mutation_id: UUID,
        grant_id: UUID,
        receipt_id: UUID,
        executed_at: datetime,
        *,
        now: datetime,
    ) -> PreparedMutationRecord:
        del now
        for key, record in self._state.prepared.items():
            if record.id == prepared_mutation_id:
                updated = replace(
                    record,
                    state="executed",
                    grant_id=grant_id,
                    receipt_id=receipt_id,
                    executed_at=executed_at,
                )
                self._state.prepared[key] = updated
                self._state.write_count += 1
                return updated
        raise KeyError(prepared_mutation_id)


class _ReceiptRepository:
    def __init__(self, state: _State, authenticator: ActionReceiptAuthenticator) -> None:
        self._state = state
        self._authenticator = authenticator

    async def add_or_get_exact(self, receipt: ActionReceipt) -> tuple[ActionReceipt, bool]:
        existing = self._state.receipts.get(receipt.proposal_id)
        if existing is not None:
            opened = self._authenticator.require_valid(existing)
            if opened != receipt:
                raise PermissionError("action_receipt_state_conflict")
            return opened, False
        sealed = self._authenticator.seal(receipt)
        self._state.receipts[receipt.proposal_id] = sealed
        self._state.write_count += 1
        return self._authenticator.require_valid(sealed), True

    async def get_optional_by_proposal(self, proposal_id: UUID) -> ActionReceipt | None:
        sealed = self._state.receipts.get(proposal_id)
        return None if sealed is None else self._authenticator.require_valid(sealed)

    async def get_by_proposal(self, proposal_id: UUID) -> ActionReceipt:
        receipt = await self.get_optional_by_proposal(proposal_id)
        if receipt is None:
            raise KeyError(proposal_id)
        return receipt


class _ClaimsRepository:
    def __init__(self, state: _State) -> None:
        self._state = state
        self.lookup_count = 0

    async def get_by_proposal(self, proposal_id: UUID) -> object | None:
        self.lookup_count += 1
        return self._state.stray_claims.get(proposal_id)


class _ApprovalEvidenceStore:
    def __init__(
        self,
        state: _State,
        commitments: ApprovalEvidenceCommitments,
    ) -> None:
        self._state = state
        self._commitments = commitments

    @staticmethod
    def _locator(key: ApprovalRequestKey, household_id: UUID) -> tuple[UUID, UUID]:
        if key.namespace != "action" or key.version != 1:
            raise PermissionError("approval evidence locator mismatch")
        return household_id, key.request_id

    async def put_request_in_uow(self, _uow: object, value: ApprovalRequestEvidence) -> None:
        locator = self._locator(value.key, value.household_id)
        sealed = self._commitments.seal_request(value)
        existing = self._state.approval_requests.get(locator)
        if existing is not None and existing != sealed:
            raise ValueError("approval request evidence conflict")
        if existing is None:
            self._state.approval_requests[locator] = sealed
            self._state.write_count += 1

    async def require_existing_request_in_uow(
        self,
        _uow: object,
        *,
        key: ApprovalRequestKey,
        household_id: UUID,
    ) -> ApprovalRequestEvidence | None:
        sealed = self._state.approval_requests.get(self._locator(key, household_id))
        return None if sealed is None else self._commitments.open_request(sealed)

    async def require_initial_request_in_uow(
        self,
        uow: object,
        *,
        key: ApprovalRequestKey,
        household_id: UUID,
    ) -> ApprovalRequestEvidence | None:
        return await self.require_existing_request_in_uow(uow, key=key, household_id=household_id)

    async def put_decision_in_uow(
        self,
        _uow: object,
        value: ApprovalDecisionEvidence,
    ) -> None:
        locator = self._locator(value.key, value.household_id)
        if locator not in self._state.approval_requests:
            raise PermissionError("approval_original_decision_mismatch")
        sealed = self._commitments.seal_decision(value)
        existing = self._state.approval_decisions.get(locator)
        if existing is not None and existing != sealed:
            raise ValueError("approval decision evidence conflict")
        if existing is None:
            self._state.approval_decisions[locator] = sealed
            self._state.write_count += 1

    async def require_existing_decision_in_uow(
        self,
        _uow: object,
        *,
        key: ApprovalRequestKey,
        household_id: UUID,
    ) -> tuple[ApprovalRequestEvidence, ApprovalDecisionEvidence] | None:
        locator = self._locator(key, household_id)
        request = self._state.approval_requests.get(locator)
        decision = self._state.approval_decisions.get(locator)
        if request is None and decision is None:
            return None
        if request is None or decision is None:
            raise PermissionError("approval_original_decision_mismatch")
        return (
            self._commitments.open_request(request),
            self._commitments.open_decision(decision),
        )


@dataclass(slots=True)
class _State:
    proposals: dict[UUID, PersistedActionProposal]
    prepared: dict[tuple[UUID, UUID], PreparedMutationRecord]
    receipts: dict[UUID, PersistedActionReceipt]
    approval_requests: dict[tuple[UUID, UUID], SealedApprovalEvidence]
    approval_decisions: dict[tuple[UUID, UUID], SealedApprovalEvidence]
    grant_rows: dict[str, dict[str, object]]
    stray_claims: dict[UUID, object]
    owner_active: bool = True
    owner_generation: int = 11
    profile_active: bool = True
    authority_generation: int = 7
    write_count: int = 0
    commit_count: int = 0
    provider_dispatches: int = 0

    @classmethod
    def empty(cls) -> _State:
        return cls({}, {}, {}, {}, {}, {}, {})

    def restore(self, snapshot: _State) -> None:
        for field in fields(self):
            if field.name == "provider_dispatches":
                continue
            setattr(self, field.name, copy.deepcopy(getattr(snapshot, field.name)))


class _Uow:
    def __init__(
        self,
        state: _State,
        receipt_authenticator: ActionReceiptAuthenticator,
        approvals: ApprovalEvidenceCommitments,
    ) -> None:
        self._state = state
        self._rollback_snapshot: _State | None = None
        self.profiles = _Profiles(state)
        self.action_proposals = _ProposalRepository(state)
        self.prepared_mutations = _PreparedRepository(state)
        self.action_receipts = _ReceiptRepository(state, receipt_authenticator)
        self.action_execution_claims = _ClaimsRepository(state)
        self.approval_evidence = _ApprovalEvidenceStore(state, approvals)
        self.tx = _GrantTransaction(state)

    def begin(self) -> None:
        if self._rollback_snapshot is not None:
            raise RuntimeError("synthetic unit of work is already open")
        self._rollback_snapshot = copy.deepcopy(self._state)

    async def run_sync(self, operation: Callable[[object], object]) -> object:
        return operation(self.tx)

    async def commit(self) -> None:
        self._state.commit_count += 1
        self._rollback_snapshot = None

    async def rollback(self) -> None:
        if self._rollback_snapshot is not None:
            self._state.restore(self._rollback_snapshot)
            self._rollback_snapshot = None


class _UowFactory:
    def __init__(self, uow: _Uow) -> None:
        self._uow = uow

    @asynccontextmanager
    async def open(self) -> AsyncIterator[_Uow]:
        self._uow.begin()
        try:
            yield self._uow
        except BaseException:
            await self._uow.rollback()
            raise
        finally:
            await self._uow.rollback()

    @asynccontextmanager
    async def __call__(self) -> AsyncIterator[_Uow]:
        async with self.open() as uow:
            yield uow


class _Clock:
    def now(self) -> datetime:
        return _NOW


async def verify_synthetic_uow_rollback_observation() -> None:
    state = _State.empty()
    harness = _Harness(state, _case_ids(900))
    try:
        async with harness.uow_factory.open():
            state.grant_rows["rollback-marker"] = {"present": True}
            state.write_count += 1
            state.provider_dispatches += 1
            raise RuntimeError("synthetic rollback sentinel")
    except RuntimeError as exc:
        if str(exc) != "synthetic rollback sentinel":
            raise
    else:
        raise AssertionError("synthetic rollback sentinel was swallowed")
    if (
        "rollback-marker" in state.grant_rows
        or state.write_count != 0
        or state.provider_dispatches != 1
    ):
        raise AssertionError("synthetic rollback observation boundary changed")


class _Ids:
    def __init__(self, prepared_id: UUID) -> None:
        self._prepared_id = prepared_id

    def uuid4(self) -> UUID:
        return self._prepared_id


class _OwnerAuthority:
    def __init__(self, state: _State) -> None:
        self._state = state

    async def require_current_in_uow(
        self,
        _uow: object,
        context: OwnerRequestContext,
        now: datetime,
    ) -> OwnerRequestContext:
        principal = context.principal
        if (
            context != _owner_context()
            or not self._state.owner_active
            or self._state.owner_generation != principal.owner_generation
            or not principal.authenticated_at
            <= now
            < min(principal.idle_expires_at, principal.absolute_expires_at)
        ):
            raise PermissionError("owner_session_not_current")
        return context


class _SourceEvidence:
    def __init__(self, allowed: set[tuple[UUID, UUID, UUID]]) -> None:
        self._allowed = {
            (
                source_receipt_id,
                _HOUSEHOLD_ID,
                _SUBJECT_ID,
                _SUBJECT_ID,
                session_id,
                turn_id,
                "admin",
            )
            for source_receipt_id, session_id, turn_id in allowed
        }

    async def require_exact_source_in_uow(
        self,
        _uow: object,
        attestation: ActionProvenanceAttestation,
        context: ProposalContext,
    ) -> None:
        key = (
            attestation.source_receipt_id,
            attestation.household_id,
            attestation.subject_id,
            attestation.actor_subject_id,
            attestation.session_id,
            attestation.turn_id,
            attestation.origin,
        )
        if (
            key not in self._allowed
            or attestation.household_id != context.household_id
            or attestation.subject_id != context.subject_id
            or attestation.actor_subject_id != context.actor_subject_id
            or attestation.session_id != context.session_id
            or attestation.turn_id != context.turn_id
        ):
            raise PermissionError("synthetic_source_evidence_mismatch")


class _Audit:
    async def append(self, _uow: object, _draft: object) -> None:
        return None


class _AuditMapper:
    def staged(self, proposal: StagedActionProposal) -> object:
        return ("staged", proposal.proposal_id)

    def to_audit_draft(self, receipt: ActionReceipt, auth: AuthContext) -> object:
        return ("receipt", receipt.receipt_id, auth.grant_id)

    def prepared(self, *values: object) -> object:
        return ("claim-prepared", values)

    def sent(self, *values: object) -> object:
        return ("claim-sent", values)

    def ambiguous(self, *values: object) -> object:
        return ("claim-ambiguous", values)


class _AllowPolicy:
    async def decide_in_uow(self, _uow: object, request: object) -> PolicyDecision:
        action = getattr(request, "action", None)
        binding_version = "phase1-v1"
        if getattr(action, "schema_version", None) != "1.0":
            raise PermissionError("invalid_policy_request")
        return PolicyDecision(
            effect=PolicyEffect.ALLOW,
            reason_code="synthetic_allow",
            policy_version=binding_version,
            required_assurance=None,
            expires_at=_NOW + timedelta(minutes=1),
        )


def _search_parameters(intent: Mapping[str, object]) -> dict[str, object]:
    expected = {
        "expected_profile_version",
        "expected_web_consent_receipt_id",
        "mode",
        "subject_id",
    }
    if set(intent) != expected:
        raise ValueError("synthetic search intent fields are not exact")
    return {
        "expected_profile_version": intent["expected_profile_version"],
        "expected_web_consent_receipt_id": intent["expected_web_consent_receipt_id"],
        "mode": intent["mode"],
        "subject_id": intent["subject_id"],
    }


def _parameter_commitment(parameters: Mapping[str, object]) -> Commitment:
    return commit_private(
        _PARAMETER_ROOT,
        _PARAMETER_KEY_ID,
        "action.parameters",
        rfc8785.dumps(cast(Any, parameters)),
    )


def _intent_commitment(
    context: OwnerRequestContext,
    idempotency_key: UUID,
    intent: Mapping[str, object],
) -> Commitment:
    payload = canonical_mapping_bytes(
        {
            "admin_session_id": context.principal.admin_session_id,
            "household_id": context.principal.household_id,
            "idempotency_key": idempotency_key,
            "intent": dict(intent),
            "owner_generation": context.principal.owner_generation,
            "profile_version": context.principal.profile_version,
            "session_version": context.principal.session_version,
            "subject_id": context.principal.subject_id,
        }
    )
    return commit_private(
        _INTENT_ROOT,
        _INTENT_KEY_ID,
        "synthetic.search.intent.v1",
        payload,
    )


class _SearchMapper:
    def __init__(
        self,
        *,
        provenance: ActionProposalProvenance,
        proposal_id: UUID,
        turn_id: UUID,
        source_receipt_id: UUID,
    ) -> None:
        self._provenance = provenance
        self._proposal_id = proposal_id
        self._turn_id = turn_id
        self._source_receipt_id = source_receipt_id

    def intent_commitment(
        self,
        context: OwnerRequestContext,
        idempotency_key: UUID,
        intent: object,
    ) -> Commitment:
        if type(intent) is not dict:
            raise TypeError("synthetic search intent must be exact dict")
        return _intent_commitment(context, idempotency_key, intent)

    async def map_in_uow(
        self,
        _uow: object,
        context: OwnerRequestContext,
        intent: object,
        idempotency_key: UUID,
    ) -> MappedOwnerMutation:
        if type(intent) is not dict:
            raise TypeError("synthetic search intent must be exact dict")
        parameters = _search_parameters(intent)
        subject_id = UUID(cast(str, parameters["subject_id"]))
        consent = parameters["expected_web_consent_receipt_id"]
        draft = SearchActionDraft(
            proposal_id=self._proposal_id,
            schema_version="1.0",
            action_name="search.profile_mode.change",
            resource_type="search",
            resource_id=subject_id,
            parameters_commitment=_parameter_commitment(parameters),
            uncertainty_micros=0,
            expires_at=_NOW + timedelta(minutes=4),
            idempotency_key=idempotency_key,
            subject_id=subject_id,
            expected_profile_version=cast(int, parameters["expected_profile_version"]),
            mode=cast(str, parameters["mode"]),
            expected_web_consent_receipt_id=(None if consent is None else UUID(cast(str, consent))),
        )
        proposal_context = ProposalContext(
            household_id=context.principal.household_id,
            subject_id=context.principal.subject_id,
            actor_subject_id=context.principal.subject_id,
            session_id=context.principal.admin_session_id,
            turn_id=self._turn_id,
        )
        self._provenance.attach_local(
            draft,
            proposal_context,
            source_receipt_id=self._source_receipt_id,
            origin="admin",
        )
        display = (
            "Set profile search mode to controlled"
            if parameters["mode"] == "controlled"
            else "Set profile search mode to no web"
        )
        return MappedOwnerMutation(
            draft=draft,
            context=proposal_context,
            resource_scope=f"search:{subject_id}",
            intent_commitment=_intent_commitment(context, idempotency_key, intent),
            display_text=display,
        )

    async def review_in_uow(self, *values: object) -> None:
        del values
        return None


class _SearchProvider:
    provider_name = "synthetic_search_local"
    action_names = frozenset({"search.profile_mode.change"})

    def __init__(
        self,
        state: _State,
        parameters: ActionParameterBindingVerifier,
        receipt_id: UUID,
    ) -> None:
        self._state = state
        self._parameters = parameters
        self._receipt_id = receipt_id

    async def execute_in_uow(
        self,
        _uow: object,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> LocalActionExecution:
        draft = proposal.draft
        if (
            type(draft) is not SearchActionDraft
            or draft.action_name != "search.profile_mode.change"
        ):
            raise PermissionError("synthetic_search_action_mismatch")
        parameters = {
            "expected_profile_version": draft.expected_profile_version,
            "expected_web_consent_receipt_id": (
                None
                if draft.expected_web_consent_receipt_id is None
                else str(draft.expected_web_consent_receipt_id)
            ),
            "mode": draft.mode,
            "subject_id": str(draft.subject_id),
        }
        self._parameters.require(
            proposal.binding,
            action_name=draft.action_name,
            resource_type=draft.resource_type,
            resource_id=draft.resource_id,
            actor_id=auth.subject_id,
            parameters=parameters,
        )
        self._state.provider_dispatches += 1
        return LocalActionExecution(
            ActionReceipt(
                receipt_id=self._receipt_id,
                proposal_id=draft.proposal_id,
                household_id=proposal.binding.household_id,
                action_name=draft.action_name,
                resource_scope=proposal.resource_scope,
                resource_id=draft.resource_id,
                idempotency_key=draft.idempotency_key,
                outcome="executed",
                reason_code="synthetic_search_updated",
                occurred_at=_NOW,
            ),
            None,
        )


def _approval_commitments() -> ApprovalEvidenceCommitments:
    return ApprovalEvidenceCommitments(
        PrivateCommitmentService(
            Task1IdentityKeyMaterial(
                root_key=_APPROVAL_ROOT,
                key_id=_APPROVAL_KEY_ID,
            )
        )
    )


def _owner_context() -> OwnerRequestContext:
    return OwnerRequestContext(
        principal=AdminSessionPrincipal(
            admin_session_id=_ADMIN_SESSION_ID,
            household_id=_HOUSEHOLD_ID,
            subject_id=_SUBJECT_ID,
            owner_generation=11,
            profile_version=13,
            session_version=17,
            access_mode="loopback",
            authenticated_at=_NOW - timedelta(minutes=1),
            idle_expires_at=_NOW + timedelta(minutes=10),
            absolute_expires_at=_NOW + timedelta(hours=1),
        )
    )


async def verify_synthetic_authority_boundary_denials() -> None:
    state = _State.empty()
    authority = _OwnerAuthority(state)
    fixed = _owner_context()
    principal_variants = (
        {"household_id": _uuid(910)},
        {"subject_id": _uuid(911)},
        {"admin_session_id": _uuid(912)},
        {"owner_generation": 12},
        {"profile_version": 14},
        {"session_version": 18},
        {"access_mode": "lan"},
    )
    for update in principal_variants:
        if update == {"access_mode": "lan"}:
            changed = copy.deepcopy(fixed)
            object.__setattr__(changed.principal, "access_mode", "lan")
        else:
            changed = replace(fixed, principal=fixed.principal.model_copy(update=update))
        try:
            await authority.require_current_in_uow(object(), changed, _NOW)
        except PermissionError as exc:
            if str(exc) != "owner_session_not_current":
                raise
        else:
            raise AssertionError("synthetic owner authority accepted mismatched context")
    state.owner_active = False
    try:
        await authority.require_current_in_uow(object(), fixed, _NOW)
    except PermissionError as exc:
        if str(exc) != "owner_session_not_current":
            raise
    else:
        raise AssertionError("synthetic owner authority accepted inactive owner")
    state.owner_active = True
    state.owner_generation += 1
    try:
        await authority.require_current_in_uow(object(), fixed, _NOW)
    except PermissionError as exc:
        if str(exc) != "owner_session_not_current":
            raise
    else:
        raise AssertionError("synthetic owner authority accepted changed authority")


async def verify_synthetic_source_context_mismatch_denial() -> None:
    ids = _case_ids(920)
    evidence = _SourceEvidence({(ids.source_receipt_id, _ADMIN_SESSION_ID, ids.turn_id)})
    changed_context = ProposalContext(
        household_id=_uuid(930),
        subject_id=_uuid(931),
        actor_subject_id=_uuid(931),
        session_id=_ADMIN_SESSION_ID,
        turn_id=ids.turn_id,
    )
    changed_attestation = ActionProvenanceAttestation(
        origin="admin",
        source_receipt_id=ids.source_receipt_id,
        household_id=changed_context.household_id,
        subject_id=changed_context.subject_id,
        actor_subject_id=changed_context.actor_subject_id,
        session_id=changed_context.session_id,
        turn_id=changed_context.turn_id,
        commitment=_parameter_commitment({"boundary": "mismatch"}),
    )
    try:
        await evidence.require_exact_source_in_uow(object(), changed_attestation, changed_context)
    except PermissionError as exc:
        if str(exc) != "synthetic_source_evidence_mismatch":
            raise
    else:
        raise AssertionError("synthetic source evidence accepted changed context")


@dataclass(frozen=True, slots=True)
class _CaseIds:
    proposal_id: UUID
    turn_id: UUID
    idempotency_key: UUID
    source_receipt_id: UUID
    prepared_id: UUID
    grant_id: UUID
    receipt_id: UUID


def _case_ids(offset: int) -> _CaseIds:
    return _CaseIds(*(_uuid(offset + index) for index in range(7)))


def _encode_case_ids(value: _CaseIds) -> dict[str, object]:
    return {field.name: _encode_lossless(getattr(value, field.name)) for field in fields(value)}


def _decode_case_ids(value: object) -> _CaseIds:
    if type(value) is not dict or set(value) != {field.name for field in fields(_CaseIds)}:
        raise ValueError("legacy oracle case ids are not exact")
    decoded = {key: _decode_lossless(item) for key, item in cast(dict[str, object], value).items()}
    if any(type(item) is not UUID for item in decoded.values()):
        raise ValueError("legacy oracle case ids are invalid")
    return _CaseIds(**decoded)


class _Harness:
    def __init__(self, state: _State, ids: _CaseIds) -> None:
        self.state = state
        self.ids = ids
        self.clock = _Clock()
        self.registry = ActionRegistry.default()
        self.bindings = ActionBindingVerifier()
        self.parameter_verifier = ActionParameterBindingVerifier(
            _PARAMETER_ROOT,
            key_id=_PARAMETER_KEY_ID,
        )
        self.crypto = ActionProposalCrypto(
            _PROPOSAL_ROOT,
            source_key_id=_PROPOSAL_KEY_ID,
        )
        self.provenance = ActionProposalProvenance(
            _PROVENANCE_ROOT,
            key_id=_PROVENANCE_KEY_ID,
        )
        self.receipt_authenticator = ActionReceiptAuthenticator(
            _RECEIPT_ROOT,
            key_id=_RECEIPT_KEY_ID,
        )
        self.approval_commitments = _approval_commitments()
        self.uow = _Uow(
            state,
            self.receipt_authenticator,
            self.approval_commitments,
        )
        self.uow_factory = _UowFactory(self.uow)
        self.mapper = _SearchMapper(
            provenance=self.provenance,
            proposal_id=ids.proposal_id,
            turn_id=ids.turn_id,
            source_receipt_id=ids.source_receipt_id,
        )
        self.proposals = ActionProposalService(
            validator=ActionValidator(
                self.registry,
                ActionResourceScopeBuilder(),
                self.clock,
            ),
            provenance=self.provenance,
            source_evidence=_SourceEvidence(
                {(ids.source_receipt_id, _ADMIN_SESSION_ID, ids.turn_id)}
            ),
            crypto=self.crypto,
            binding_verifier=self.bindings,
            uow_factory=self.uow_factory,
            audit=_Audit(),
            audit_mapper=_AuditMapper(),
            clock=self.clock,
            approval_evidence=self.uow.approval_evidence,
            approval_commitments=self.approval_commitments,
        )
        self.auth = LocalAuthenticationService(
            cast(Any, self.uow_factory),
            self.clock,
            self.bindings,
            self.parameter_verifier,
            secret_root=_AUTH_SECRET_ROOT,
            secret_key_id=_AUTH_SECRET_KEY_ID,
            binding_root=_AUTH_BINDING_ROOT,
            binding_key_id=_AUTH_BINDING_KEY_ID,
        )
        providers = ActionProviderRegistry()
        providers.register_local(_SearchProvider(state, self.parameter_verifier, ids.receipt_id))
        executor = ActionExecutor(
            policy=_AllowPolicy(),
            policy_requests=ActionPolicyRequestFactory(self.registry, self.bindings),
            providers=providers,
            receipt_validator=ActionReceiptValidator(),
            clock=self.clock,
        )
        history = AcceptedActionApprovalHistory(
            evidence=self.uow.approval_evidence,
            commitments=self.approval_commitments,
        )
        self.actions = ActionMutationCoordinator(
            proposals=self.proposals,
            authentication=self.auth,
            executor=executor,
            receipt_audits=_AuditMapper(),
            claim_audits=_AuditMapper(),
            audit=_Audit(),
            history=history,
        )
        self.owner = MutationCoordinator(
            proposals=self.proposals,
            prepared_display=PreparedMutationDisplayCipher(
                _DISPLAY_ROOT,
                source_key_id=_DISPLAY_KEY_ID,
                household_id=_HOUSEHOLD_ID,
            ),
            mapper=self.mapper,
            authority=_OwnerAuthority(state),
            clock=self.clock,
            ids=_Ids(ids.prepared_id),
            uow_factory=self.uow_factory,
            actions=self.actions,
        )

    def seed_grant(self, binding: ActionBinding, *, consumed_at: datetime | None = None) -> None:
        key_id, binding_hmac = self.auth.binding_hmac_material(binding)
        self.state.grant_rows[str(self.ids.grant_id)] = {
            "id": str(self.ids.grant_id),
            "household_id": str(binding.household_id),
            "subject_id": str(cast(UUID, binding.subject_id)),
            "binding_json": canonical_bytes(binding),
            "binding_hmac_key_id": key_id,
            "binding_hmac": binding_hmac,
            "assurance": AssuranceLevel.PASSKEY_VERIFIED.value,
            "assurance_source": "passkey",
            "subject_authority_generation": self.state.authority_generation,
            "issued_at": utc_storage(_NOW - timedelta(seconds=1)),
            "expires_at": utc_storage(_NOW + timedelta(seconds=119)),
            "consumed_at": None if consumed_at is None else utc_storage(consumed_at),
            "revoked_at": None,
        }


def _profile_intent(mode: str, consent_id: UUID | None) -> dict[str, object]:
    return {
        "subject_id": str(_SUBJECT_ID),
        "expected_profile_version": 13,
        "mode": mode,
        "expected_web_consent_receipt_id": None if consent_id is None else str(consent_id),
    }


def _snapshot_profile_case(
    *,
    name: str,
    harness: _Harness,
    intent: dict[str, object],
    staged_row: PersistedActionProposal,
    prepared_open: PreparedMutationRecord,
) -> dict[str, object]:
    executed_row = harness.state.proposals[harness.ids.proposal_id]
    prepared_executed = harness.state.prepared[(_ADMIN_SESSION_ID, harness.ids.idempotency_key)]
    request_locator = (_HOUSEHOLD_ID, harness.ids.proposal_id)
    historical = harness.crypto.open(
        staged_row.encrypted_draft,
        household_id=staged_row.household_id,
        proposal_id=staged_row.proposal_id,
    )
    return {
        "name": name,
        "kind": "profile",
        "ids": _encode_case_ids(harness.ids),
        "context": _encode_lossless(_owner_context()),
        "replay_intent": copy.deepcopy(intent),
        "draft_canonical_b64": _b64(canonical_bytes(historical.draft)),
        "proposal_canonical_b64": _b64(canonical_bytes(historical)),
        "staged_row": _encode_lossless(staged_row),
        "executed_row": _encode_lossless(executed_row),
        "prepared_open": _encode_lossless(prepared_open),
        "prepared_executed": _encode_lossless(prepared_executed),
        "grant_row": _encode_lossless(harness.state.grant_rows[str(harness.ids.grant_id)]),
        "sealed_receipt": _encode_lossless(harness.state.receipts[harness.ids.proposal_id]),
        "approval_request": _encode_lossless(harness.state.approval_requests[request_locator]),
        "approval_decision": _encode_lossless(harness.state.approval_decisions[request_locator]),
        "action_state": "executed",
        "profile_active": True,
        "provider_dispatches": harness.state.provider_dispatches,
        "write_count": harness.state.write_count,
    }


async def _capture_profile_case(
    *,
    name: str,
    ids: _CaseIds,
    mode: str,
    consent_id: UUID | None,
) -> dict[str, object]:
    state = _State.empty()
    harness = _Harness(state, ids)
    intent = _profile_intent(mode, consent_id)
    context = _owner_context()
    await harness.owner.prepare(context, intent, ids.idempotency_key)
    staged_row = state.proposals[ids.proposal_id]
    prepared_open = state.prepared[(_ADMIN_SESSION_ID, ids.idempotency_key)]
    reopened = await harness.proposals.reload_validated_in_uow(harness.uow, ids.proposal_id)
    harness.seed_grant(reopened.validated.binding)
    receipt = await harness.owner.execute(
        context,
        intent,
        ids.idempotency_key,
        ids.grant_id,
    )
    if receipt.receipt_id != ids.receipt_id:
        raise AssertionError("synthetic receipt id changed")
    executed = await harness.proposals.reload_validated_in_uow(harness.uow, ids.proposal_id)
    await harness.actions.require_durable_acceptance_in_uow(
        harness.uow,
        proposal_id=ids.proposal_id,
        grant_id=ids.grant_id,
        claim_id=None,
        provider_name=None,
        receipt=receipt,
    )
    if executed.status != "executed" or executed.execution_receipt_id != ids.receipt_id:
        raise AssertionError("synthetic execution did not persist")
    return _snapshot_profile_case(
        name=name,
        harness=harness,
        intent=intent,
        staged_row=staged_row,
        prepared_open=prepared_open,
    )


async def _capture_evidence_only_case(
    *,
    name: str,
    ids: _CaseIds,
    draft: SearchActionDraft | TimerCreateActionDraft,
) -> dict[str, object]:
    state = _State.empty()
    harness = _Harness(state, ids)
    context = ProposalContext(
        household_id=_HOUSEHOLD_ID,
        subject_id=_SUBJECT_ID,
        actor_subject_id=_SUBJECT_ID,
        session_id=_ADMIN_SESSION_ID,
        turn_id=ids.turn_id,
    )
    harness.provenance.attach_local(
        draft,
        context,
        source_receipt_id=ids.source_receipt_id,
        origin="admin",
    )
    staged = await harness.proposals.stage_in_uow(harness.uow, draft, context)
    row = state.proposals[ids.proposal_id]
    reopened = await harness.proposals.reload_validated_in_uow(harness.uow, ids.proposal_id)
    if reopened != staged:
        raise AssertionError("synthetic evidence-only reopen mismatch")
    return {
        "name": name,
        "kind": "evidence_only",
        "ids": _encode_case_ids(ids),
        "context": _encode_lossless(context),
        "draft_canonical_b64": _b64(canonical_bytes(draft)),
        "proposal_canonical_b64": _b64(canonical_bytes(staged.validated)),
        "staged_row": _encode_lossless(row),
        "profile_active": True,
        "write_count": state.write_count,
    }


def _experimental_draft(ids: _CaseIds) -> SearchActionDraft:
    consent_id = _uuid(390)
    parameters = {
        "expected_profile_version": 13,
        "expected_web_consent_receipt_id": str(consent_id),
        "feature_generation": 23,
        "privacy_generation": 19,
        "pricing_version": 17,
        "provider_review_version": 15,
        "subject_id": str(_SUBJECT_ID),
    }
    return SearchActionDraft(
        proposal_id=ids.proposal_id,
        schema_version="1.0",
        action_name="search.experimental.activate",
        resource_type="search",
        resource_id=_SUBJECT_ID,
        parameters_commitment=_parameter_commitment(parameters),
        uncertainty_micros=0,
        expires_at=_NOW + timedelta(minutes=4),
        idempotency_key=ids.idempotency_key,
        subject_id=_SUBJECT_ID,
        expected_profile_version=13,
        mode=None,
        expected_web_consent_receipt_id=consent_id,
        provider_review_version=15,
        pricing_version=17,
        privacy_generation=19,
        feature_generation=23,
        activation_issued_at=_NOW,
        activation_expires_at=_NOW + timedelta(minutes=20),
        max_passes=4,
        max_sources=20,
        max_duration_seconds=1800,
        no_memory=True,
        no_authenticated_sites=True,
        no_files=True,
        no_tools=True,
    )


def _timer_draft(ids: _CaseIds) -> TimerCreateActionDraft:
    timer_id = _uuid(490)
    parameters = {"duration_seconds": 90, "label": "legacy-control"}
    return TimerCreateActionDraft(
        proposal_id=ids.proposal_id,
        schema_version="1.0",
        action_name="timer.create",
        resource_type="timer",
        resource_id=timer_id,
        parameters_commitment=_parameter_commitment(parameters),
        uncertainty_micros=0,
        expires_at=_NOW + timedelta(minutes=4),
        idempotency_key=ids.idempotency_key,
        duration_seconds=90,
        label="legacy-control",
    )


async def capture_pre_extension_oracle() -> dict[str, object]:
    require_pre_extension_sources()
    if ORACLE_PATH.exists() or ORACLE_PATH.is_symlink():
        raise RuntimeError("frozen legacy search oracle target already exists")
    cases = {
        "profile_no_web": await _capture_profile_case(
            name="profile_no_web",
            ids=_case_ids(100),
            mode="no_web",
            consent_id=None,
        ),
        "profile_controlled": await _capture_profile_case(
            name="profile_controlled",
            ids=_case_ids(200),
            mode="controlled",
            consent_id=_uuid(290),
        ),
        "experimental_evidence_only": await _capture_evidence_only_case(
            name="experimental_evidence_only",
            ids=_case_ids(300),
            draft=_experimental_draft(_case_ids(300)),
        ),
        "timer_control": await _capture_evidence_only_case(
            name="timer_control",
            ids=_case_ids(400),
            draft=_timer_draft(_case_ids(400)),
        ),
    }
    return {
        "format": _FORMAT,
        "format_version": _FORMAT_VERSION,
        "producer": {
            "classification": "synthetic_test_fixture_producer",
            "historical_installed_mapper_claim": False,
            "fixture_clock_at": "2026-09-22T12:00:00Z",
            "source_manifest": dict(PRE_EXTENSION_SOURCE_SHA256),
            "synthetic_keys": _encode_lossless(
                {
                    "action_parameters": _PARAMETER_ROOT,
                    "approval": _APPROVAL_ROOT,
                    "auth_binding": _AUTH_BINDING_ROOT,
                    "auth_secret": _AUTH_SECRET_ROOT,
                    "display": _DISPLAY_ROOT,
                    "intent": _INTENT_ROOT,
                    "proposal": _PROPOSAL_ROOT,
                    "provenance": _PROVENANCE_ROOT,
                    "receipt": _RECEIPT_ROOT,
                }
            ),
        },
        "cases": cases,
    }


def _require_exact_keys(value: object, expected: set[str], label: str) -> dict[str, object]:
    if type(value) is not dict or set(value) != expected:
        raise ValueError(f"legacy oracle {label} fields are not exact")
    return cast(dict[str, object], value)


def _decode_exact(value: object, expected_type: type[Any], label: str) -> Any:
    decoded = _decode_lossless(value)
    if type(decoded) is not expected_type:
        raise ValueError(f"legacy oracle {label} type is invalid")
    return decoded


_PROFILE_CASE_FIELDS = {
    "name",
    "kind",
    "ids",
    "context",
    "replay_intent",
    "draft_canonical_b64",
    "proposal_canonical_b64",
    "staged_row",
    "executed_row",
    "prepared_open",
    "prepared_executed",
    "grant_row",
    "sealed_receipt",
    "approval_request",
    "approval_decision",
    "action_state",
    "profile_active",
    "provider_dispatches",
    "write_count",
}
_EVIDENCE_CASE_FIELDS = {
    "name",
    "kind",
    "ids",
    "context",
    "draft_canonical_b64",
    "proposal_canonical_b64",
    "staged_row",
    "profile_active",
    "write_count",
}

_HISTORICAL_GRANT_FIELDS = {
    "id",
    "household_id",
    "subject_id",
    "binding_json",
    "binding_hmac_key_id",
    "binding_hmac",
    "assurance",
    "assurance_source",
    "subject_authority_generation",
    "issued_at",
    "expires_at",
    "consumed_at",
}


def _load_profile_case_state(
    case: dict[str, object],
) -> tuple[_Harness, _CaseIds, dict[str, object], bool]:
    ids = _decode_case_ids(case["ids"])
    active = case["profile_active"]
    if type(active) is not bool:
        raise ValueError("legacy oracle profile_active must be exact bool")
    action_state = case["action_state"]
    if type(action_state) is not str or action_state not in {"executed", "pending"}:
        raise ValueError("legacy oracle action_state is invalid")
    executed = action_state == "executed"
    state = _State.empty()
    staged_row = _decode_exact(case["staged_row"], PersistedActionProposal, "staged row")
    executed_row = _decode_exact(case["executed_row"], PersistedActionProposal, "executed row")
    prepared_open = _decode_exact(case["prepared_open"], PreparedMutationRecord, "prepared open")
    prepared_executed = _decode_exact(
        case["prepared_executed"], PreparedMutationRecord, "prepared executed"
    )
    state.proposals[ids.proposal_id] = executed_row if executed else staged_row
    state.prepared[(_ADMIN_SESSION_ID, ids.idempotency_key)] = (
        prepared_executed if executed else prepared_open
    )
    state.receipts[ids.proposal_id] = _decode_exact(
        case["sealed_receipt"], PersistedActionReceipt, "sealed receipt"
    )
    request = _decode_exact(case["approval_request"], SealedApprovalEvidence, "approval request")
    state.approval_requests[(_HOUSEHOLD_ID, ids.proposal_id)] = request
    decision_value = case["approval_decision"]
    if decision_value is not None and executed:
        state.approval_decisions[(_HOUSEHOLD_ID, ids.proposal_id)] = _decode_exact(
            decision_value,
            SealedApprovalEvidence,
            "approval decision",
        )
    grant_row = _decode_lossless(case["grant_row"])
    if type(grant_row) is not dict or any(type(key) is not str for key in grant_row):
        raise ValueError("legacy oracle grant row is invalid")
    if set(grant_row) == _HISTORICAL_GRANT_FIELDS:
        grant_row = {**grant_row, "revoked_at": None}
    elif set(grant_row) != _HISTORICAL_GRANT_FIELDS | {"revoked_at"}:
        raise ValueError("legacy oracle grant row fields are not exact")
    state.grant_rows[str(ids.grant_id)] = dict(cast(dict[str, object], grant_row))
    if not executed:
        state.grant_rows[str(ids.grant_id)]["consumed_at"] = None
        state.receipts.clear()
        state.approval_decisions.clear()
    dispatches = case["provider_dispatches"]
    writes = case["write_count"]
    if type(dispatches) is not int or type(writes) is not int:
        raise ValueError("legacy oracle counters are invalid")
    state.provider_dispatches = dispatches
    state.write_count = writes
    state.profile_active = active
    intent = case["replay_intent"]
    if type(intent) is not dict or any(type(key) is not str for key in intent):
        raise ValueError("legacy oracle replay intent is invalid")
    return _Harness(state, ids), ids, cast(dict[str, object], intent), executed


async def _verify_profile_case(case: dict[str, object]) -> dict[str, int]:
    harness, ids, intent, executed = _load_profile_case_state(case)
    row_before = harness.state.proposals[ids.proposal_id]
    prepared_before = harness.state.prepared[(_ADMIN_SESSION_ID, ids.idempotency_key)]
    writes_before = harness.state.write_count
    dispatches_before = harness.state.provider_dispatches
    staged = await harness.proposals.reload_validated_in_uow(harness.uow, ids.proposal_id)
    if _b64(canonical_bytes(staged.validated.draft)) != case["draft_canonical_b64"]:
        raise AssertionError("legacy draft canonical bytes changed")
    if _b64(canonical_bytes(staged.validated)) != case["proposal_canonical_b64"]:
        raise AssertionError("legacy proposal canonical bytes changed")
    row_before.encrypted_draft.__post_init__()
    harness.provenance.require_persisted_attestation(
        row_before.provenance,
        staged.validated.draft,
        row_before.context_projection(),
    )
    if not executed:
        await harness.owner.execute(
            _decode_exact(case["context"], OwnerRequestContext, "owner context"),
            intent,
            ids.idempotency_key,
            ids.grant_id,
        )
        raise AssertionError("pending synthetic action was accepted unexpectedly")

    writes_before_grant_reopen = harness.state.write_count
    reopened_auth = await harness.auth.require_consumed_context_in_uow(
        harness.uow,
        ids.grant_id,
        staged.validated.binding,
    )
    if (
        reopened_auth.grant_id != ids.grant_id
        or reopened_auth.subject_id != _SUBJECT_ID
        or reopened_auth.binding != staged.validated.binding
        or reopened_auth.assurance is not AssuranceLevel.PASSKEY_VERIFIED
        or reopened_auth.assurance_source != "passkey"
        or reopened_auth.consumed_at != _NOW
        or harness.state.write_count != writes_before_grant_reopen
    ):
        raise AssertionError("legacy consumed grant reopen changed")

    context = _decode_exact(case["context"], OwnerRequestContext, "owner context")
    harness.provenance.attach_local(
        staged.validated.draft,
        row_before.context_projection(),
        source_receipt_id=row_before.provenance.source_receipt_id,
        origin="admin",
    )
    restaged = await harness.proposals.stage_in_uow(
        harness.uow,
        staged.validated.draft,
        row_before.context_projection(),
    )
    if restaged.validated != staged.validated:
        raise AssertionError("legacy idempotent restage changed proposal")
    prepared = await harness.owner.prepare(context, intent, ids.idempotency_key)
    if prepared.id != prepared_before.id or prepared.proposal != staged.validated:
        raise AssertionError("legacy prepared redisplay changed identity")
    receipt = await harness.owner.execute(
        context,
        intent,
        ids.idempotency_key,
        ids.grant_id,
    )
    sealed = harness.state.receipts[ids.proposal_id]
    if harness.receipt_authenticator.require_valid(sealed) != receipt:
        raise AssertionError("legacy receipt authentication changed")
    if harness.state.proposals[ids.proposal_id] != row_before:
        raise AssertionError("legacy replay replaced persisted proposal")
    if harness.state.prepared[(_ADMIN_SESSION_ID, ids.idempotency_key)] != prepared_before:
        raise AssertionError("legacy replay replaced prepared mutation")
    if harness.state.write_count != writes_before:
        raise AssertionError("legacy replay performed a persistent write")
    lookup_count = harness.uow.action_execution_claims.lookup_count
    if lookup_count < 1:
        raise AssertionError("legacy replay skipped local claim absence lookup")
    harness.state.stray_claims[ids.proposal_id] = object()
    stray_denials = 0
    try:
        await harness.actions.require_durable_acceptance_in_uow(
            harness.uow,
            proposal_id=ids.proposal_id,
            grant_id=ids.grant_id,
            claim_id=None,
            provider_name=None,
            receipt=receipt,
        )
    except PermissionError as exc:
        if str(exc) != "action_execution_claim_receipt_mismatch":
            raise
        stray_denials = 1
    else:
        raise AssertionError("stray claim was accepted for local receipt")
    finally:
        harness.state.stray_claims.clear()
    return {
        "crypto": 1,
        "provenance": 1,
        "grant_reopen": 1,
        "restage": 1,
        "redisplay": 1,
        "replay": 1,
        "dispatch_before": dispatches_before,
        "dispatch_after": harness.state.provider_dispatches,
        "writes_before": writes_before,
        "writes_after": harness.state.write_count,
        "claim_absence": 1,
        "stray_denial": stray_denials,
    }


async def _verify_evidence_case(case: dict[str, object]) -> dict[str, int]:
    ids = _decode_case_ids(case["ids"])
    state = _State.empty()
    row = _decode_exact(case["staged_row"], PersistedActionProposal, "staged row")
    state.proposals[ids.proposal_id] = row
    harness = _Harness(state, ids)
    staged = await harness.proposals.reload_validated_in_uow(harness.uow, ids.proposal_id)
    if _b64(canonical_bytes(staged.validated.draft)) != case["draft_canonical_b64"]:
        raise AssertionError("legacy control draft canonical bytes changed")
    if _b64(canonical_bytes(staged.validated)) != case["proposal_canonical_b64"]:
        raise AssertionError("legacy control proposal canonical bytes changed")
    harness.provenance.require_persisted_attestation(
        row.provenance,
        staged.validated.draft,
        row.context_projection(),
    )
    return {"crypto": 1, "provenance": 1}


async def verify_frozen_oracle(
    oracle: Mapping[str, object],
    *,
    require_approved_digest: bool | None = None,
) -> FrozenOracleVerification:
    document = _require_exact_keys(
        oracle,
        {"format", "format_version", "producer", "cases"},
        "top-level",
    )
    if document["format"] != _FORMAT or document["format_version"] != _FORMAT_VERSION:
        raise ValueError("legacy oracle format is invalid")
    if require_approved_digest is None:
        require_approved_digest = _APPROVED_ORACLE_SHA256 is not None
    if require_approved_digest:
        if _APPROVED_ORACLE_SHA256 is None:
            raise RuntimeError("frozen legacy search oracle digest is not approved")
        if hashlib.sha256(_json_bytes(document)).hexdigest() != _APPROVED_ORACLE_SHA256:
            raise RuntimeError("frozen legacy search oracle digest mismatch")
    producer = _require_exact_keys(
        document["producer"],
        {
            "classification",
            "historical_installed_mapper_claim",
            "fixture_clock_at",
            "source_manifest",
            "synthetic_keys",
        },
        "producer",
    )
    if (
        producer["classification"] != "synthetic_test_fixture_producer"
        or producer["historical_installed_mapper_claim"] is not False
        or producer["source_manifest"] != dict(PRE_EXTENSION_SOURCE_SHA256)
    ):
        raise ValueError("legacy oracle producer identity is invalid")
    keys = _decode_lossless(producer["synthetic_keys"])
    if keys != {
        "action_parameters": _PARAMETER_ROOT,
        "approval": _APPROVAL_ROOT,
        "auth_binding": _AUTH_BINDING_ROOT,
        "auth_secret": _AUTH_SECRET_ROOT,
        "display": _DISPLAY_ROOT,
        "intent": _INTENT_ROOT,
        "proposal": _PROPOSAL_ROOT,
        "provenance": _PROVENANCE_ROOT,
        "receipt": _RECEIPT_ROOT,
    }:
        raise ValueError("legacy oracle synthetic keys changed")
    cases = _require_exact_keys(
        document["cases"],
        {
            "profile_no_web",
            "profile_controlled",
            "experimental_evidence_only",
            "timer_control",
        },
        "cases",
    )
    totals = {
        key: 0
        for key in (
            "crypto",
            "provenance",
            "grant_reopen",
            "restage",
            "redisplay",
            "replay",
            "dispatch_before",
            "dispatch_after",
            "writes_before",
            "writes_after",
            "claim_absence",
            "stray_denial",
        )
    }
    for name in ("profile_no_web", "profile_controlled"):
        case = _require_exact_keys(cases[name], _PROFILE_CASE_FIELDS, f"{name} case")
        if case["name"] != name or case["kind"] != "profile":
            raise ValueError("legacy oracle profile case identity is invalid")
        for key, count in (await _verify_profile_case(case)).items():
            totals[key] += count
    for name in ("experimental_evidence_only", "timer_control"):
        case = _require_exact_keys(cases[name], _EVIDENCE_CASE_FIELDS, f"{name} case")
        if case["name"] != name or case["kind"] != "evidence_only":
            raise ValueError("legacy oracle evidence case identity is invalid")
        for key, count in (await _verify_evidence_case(case)).items():
            totals[key] += count
    return FrozenOracleVerification(
        case_names=(
            "profile_no_web",
            "profile_controlled",
            "experimental_evidence_only",
            "timer_control",
        ),
        real_crypto_opens=totals["crypto"],
        real_provenance_checks=totals["provenance"],
        real_consumed_grant_reopens=totals["grant_reopen"],
        real_restage_checks=totals["restage"],
        prepared_redisplays=totals["redisplay"],
        executed_receipt_replays=totals["replay"],
        provider_dispatches_before_replay=totals["dispatch_before"],
        provider_dispatches_after_replay=totals["dispatch_after"],
        persisted_writes_before_replay=totals["writes_before"],
        persisted_writes_after_replay=totals["writes_after"],
        null_claim_acceptance_checks=totals["claim_absence"],
        stray_claim_denials=totals["stray_denial"],
    )
