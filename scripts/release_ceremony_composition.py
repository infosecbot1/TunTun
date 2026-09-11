from __future__ import annotations

import asyncio
import base64
import os
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast
from uuid import UUID, uuid4

import rfc8785
import sqlalchemy as sa
from sqlalchemy.engine import Engine
from tuntun_contracts.actions import ActionReceipt, LatencyDeviationActionDraft
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthenticationRequest,
    AuthenticationResponse,
)
from tuntun_core.adapters.keychain.provider import (
    InMemorySecretProvider,
    SecretProvider,
    validate_secret_identifier,
    validate_secret_value,
)
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.bootstrap.action_memory import ActionMemoryRuntime
from tuntun_core.bootstrap.container import (
    build_task1_identity_container,
    build_task1_sqlcipher_uow_factory,
)
from tuntun_core.services.actions.parameter_binding import ActionParameterBindingVerifier
from tuntun_core.services.actions.receipts import ActionReceiptValidator
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.identity.runtime import (
    SecretProviderTask1IdentityKeyProvider,
    Task1IdentityKeyBundle,
)
from tuntun_core.services.policy.action_registry import ActionRegistry

from scripts.evidence import (
    Clock,
    EvidenceSigningService,
    KeychainEvidenceSigner,
    SignerRegistry,
    parse_control_json,
    read_stable_bytes,
    release_evidence_key_spec_for_service,
    verify_keychain_signer_registry_binding,
)

COMPOSITION_CONFIG_ENV = "TUNTUN_RELEASE_CEREMONY_CONFIG"


class _MutableClock:
    def __init__(self) -> None:
        self._now = datetime.now(UTC)

    def now(self) -> datetime:
        return self._now

    def monotonic(self) -> float:
        return self._now.timestamp()

    def set(self, value: datetime) -> None:
        if type(value) is not datetime or value.tzinfo is None:
            raise ValueError("release ceremony clock must be timezone-aware")
        self._now = value.astimezone(UTC)


@dataclass(slots=True)
class _LatencyRuntime:
    engine: Engine
    factory: AsyncUnitOfWorkFactory
    authentication: LocalAuthenticationService
    action_memory: ActionMemoryRuntime
    keys: Task1IdentityKeyBundle
    clock: _MutableClock
    closed: bool = False

    async def aclose(self) -> None:
        if self.closed:
            return
        try:
            try:
                await self.factory.aclose()
            except RuntimeError as error:
                if "belongs to another event loop" not in str(error):
                    raise
        finally:
            self.engine.dispose()
            self.closed = True


class _StaticFileSecretProvider:
    def __init__(self, path: Path) -> None:
        raw = parse_control_json(path, max_bytes=262_144, require_canonical=True)
        if (
            not isinstance(raw, Mapping)
            or raw.get("schema_version") != "tuntun.release-secret-provider.v1"
            or not isinstance(raw.get("secrets"), list)
        ):
            raise PermissionError("release ceremony secret provider invalid")
        provider = InMemorySecretProvider()
        seen: set[tuple[str, str]] = set()
        for item in raw["secrets"]:
            if not isinstance(item, Mapping):
                raise PermissionError("release ceremony secret provider invalid")
            service = item.get("service")
            account = item.get("account")
            value_b64 = item.get("value_b64")
            if type(service) is not str or type(account) is not str or type(value_b64) is not str:
                raise PermissionError("release ceremony secret provider invalid")
            service, account = validate_secret_identifier(service, account)
            if (service, account) in seen:
                raise PermissionError("release ceremony secret provider invalid")
            seen.add((service, account))
            try:
                value = base64.b64decode(value_b64, validate=True)
            except Exception:
                raise PermissionError("release ceremony secret provider invalid") from None
            provider.set(service, account, validate_secret_value(value))
        self._provider = provider

    def get(self, service: str, account: str) -> bytes:
        return self._provider.get(service, account)

    def exists(self, service: str, account: str) -> bool:
        return self._provider.exists(service, account)

    def set(self, service: str, account: str, value: bytes) -> None:
        self._provider.set(service, account, value)

    def create_if_absent(self, service: str, account: str, value: bytes) -> bool:
        return self._provider.create_if_absent(service, account, value)

    def replace_if_current(
        self,
        service: str,
        account: str,
        expected: bytes,
        value: bytes,
    ) -> bool:
        return self._provider.replace_if_current(service, account, expected, value)

    def delete(self, service: str, account: str) -> None:
        self._provider.delete(service, account)


class ReleaseCeremonyComposition:
    def __init__(self, config_path: Path, raw: Mapping[str, Any]) -> None:
        self._config_path = config_path
        self._raw = dict(raw)
        self._secret_provider = _load_secret_provider(
            self._mapping(raw, "secret_provider"),
            self._config_path.parent,
        )
        self._registry_schema = self._path(self._str(raw, "signer_registry_schema"))
        self._registry_path = self._path(self._str(raw, "signer_registry"))
        self._registry: SignerRegistry | None = None
        self._runtimes: list[_LatencyRuntime] = []

    @property
    def raw(self) -> Mapping[str, Any]:
        return self._raw

    def close(self) -> None:
        async def _close_all() -> None:
            while self._runtimes:
                runtime = self._runtimes.pop()
                await runtime.aclose()

        asyncio.run(_close_all())

    def signer(
        self,
        service: str,
        purpose: str,
        clock: Clock,
    ) -> EvidenceSigningService:
        spec = release_evidence_key_spec_for_service(service, purpose)
        registry = self.signer_registry()
        verify_keychain_signer_registry_binding(self._secret_provider, registry, (spec,))
        record = registry.records.get(spec.key_id)
        if (
            record is None
            or record.keychain_service != spec.service
            or record.keychain_account != spec.account
            or record.key_role != spec.key_role
            or record.purposes != {str(spec.purpose)}
        ):
            raise PermissionError("trusted release signing service is not configured")
        return KeychainEvidenceSigner(
            key_id=record.key_id,
            purpose=purpose,
            provider=self._secret_provider,
            service=record.keychain_service,
            account=record.keychain_account,
            clock=clock,
        )

    def signer_registry(self) -> SignerRegistry:
        if self._registry is None:
            self._registry = SignerRegistry.load(self._registry_schema, self._registry_path)
        return self._registry

    def observation_path(self, kind: str) -> Path:
        measurements = self._mapping(self._raw, "soak_measurements")
        if measurements.get("kind") != "file_observations":
            raise PermissionError("trusted soak measurement adapter is not configured")
        paths = measurements.get("paths_by_kind")
        if not isinstance(paths, Mapping):
            raise PermissionError("trusted soak measurement adapter is not configured")
        value = paths.get(kind)
        if type(value) is not str:
            raise PermissionError("trusted soak measurement adapter is not configured")
        return self._path(value)

    def installed_state_path(self) -> Path:
        installed = self._mapping(self._raw, "installed_state")
        if installed.get("kind") != "file":
            raise PermissionError("trusted installed-state adapter is not configured")
        return self._path(self._str(installed, "path"))

    def latency_receipt_verifier(
        self,
        *,
        current_candidate: tuple[str, str],
    ) -> object:
        from scripts.approve_latency_deviation import PersistedLatencyDeviationReceiptVerifier

        runtime = self._latency_runtime()
        self._runtimes.append(runtime)
        return PersistedLatencyDeviationReceiptVerifier(
            uow_factory=runtime.factory,
            proposals=cast(Any, runtime.action_memory.action_proposals),
            authentication=cast(Any, runtime.authentication),
            parameter_verifier=ActionParameterBindingVerifier(
                runtime.keys.action_parameters.root_key,
                key_id=runtime.keys.action_parameters.key_id,
            ),
            receipt_validator=ActionReceiptValidator(),
            parameter_commitment_root=runtime.keys.action_parameters.root_key,
            parameter_commitment_key_id=runtime.keys.action_parameters.key_id,
            action_policy_version=ActionRegistry.default().version,
            current_candidate=current_candidate,
        )

    def latency_approval_service(
        self,
        *,
        current_candidate: tuple[str, str],
    ) -> object:
        from scripts.approve_latency_deviation import (
            PersistedLatencyDeviationApprovalService,
            PersistedLatencyDeviationReceiptVerifier,
        )

        flow_runtime = self._latency_runtime()
        verifier_runtime = self._latency_runtime()
        self._runtimes.extend((flow_runtime, verifier_runtime))
        approval = self._mapping(self._raw, "latency_approval")
        context = ProposalContext(
            household_id=UUID(self._str(approval, "household_id")),
            subject_id=UUID(self._str(approval, "subject_id")),
            actor_subject_id=UUID(self._str(approval, "subject_id")),
            session_id=UUID(self._str(approval, "session_id")),
            turn_id=uuid4(),
        )
        verifier = PersistedLatencyDeviationReceiptVerifier(
            uow_factory=verifier_runtime.factory,
            proposals=cast(Any, verifier_runtime.action_memory.action_proposals),
            authentication=cast(Any, verifier_runtime.authentication),
            parameter_verifier=ActionParameterBindingVerifier(
                verifier_runtime.keys.action_parameters.root_key,
                key_id=verifier_runtime.keys.action_parameters.key_id,
            ),
            receipt_validator=ActionReceiptValidator(),
            parameter_commitment_root=verifier_runtime.keys.action_parameters.root_key,
            parameter_commitment_key_id=verifier_runtime.keys.action_parameters.key_id,
            action_policy_version=ActionRegistry.default().version,
            current_candidate=current_candidate,
        )
        flow = _ProductionLatencyActionFlow(
            runtime=flow_runtime,
            context=context,
            passkey_response_path=self._path(self._str(approval, "passkey_response_file")),
        )
        return PersistedLatencyDeviationApprovalService(
            action_flow=flow,
            receipt_verifier=verifier,
        )

    def latency_expires_at(self, approved_at: datetime) -> datetime:
        approval = self._mapping(self._raw, "latency_approval")
        seconds = approval.get("expires_seconds")
        if type(seconds) is not int or seconds <= 0 or seconds > 31_536_000:
            raise PermissionError("production latency approval flow is not configured")
        return approved_at.astimezone(UTC) + timedelta(seconds=seconds)

    def _latency_runtime(self) -> _LatencyRuntime:
        from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
        from tuntun_core.bootstrap.action_memory import build_sqlcipher_action_memory_runtime

        approval = self._mapping(self._raw, "latency_approval")
        if approval.get("kind") != "local_passkey_sqlite":
            raise PermissionError("production latency approval flow is not configured")
        database = self._mapping(approval, "database")
        db_path = self._path(self._str(database, "path"))
        if db_path.is_symlink() or not db_path.is_file():
            raise PermissionError("production latency approval database is not configured")
        kind = database.get("kind")
        if kind == "sqlite":
            engine = sa.create_engine(f"sqlite+pysqlite:///{db_path}", future=True)
        elif kind == "sqlcipher":
            key_service = database.get("key_service", "tuntun.database")
            key_account = database.get("key_account", "root-v1")
            if type(key_service) is not str or type(key_account) is not str:
                raise PermissionError("production latency approval database is not configured")
            engine = create_sqlcipher_engine(
                db_path,
                self._secret_provider.get(key_service, key_account),
            )
        else:
            raise PermissionError("production latency approval database is not configured")
        try:
            clock = _MutableClock()
            keys = SecretProviderTask1IdentityKeyProvider(self._secret_provider).current_keys()
            factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
            identity = build_task1_identity_container(
                factory,
                clock,
                keys,
                action_authorities_installed=True,
            )
            action_memory = build_sqlcipher_action_memory_runtime(
                factory,
                clock,
                keys,
                identity_services=identity.identity_services,
                budget_evidence=BudgetEvidenceService(
                    keys.receipt.root_key,
                    keys.receipt.key_id,
                    clock,
                ),
            )
            return _LatencyRuntime(
                engine=engine,
                factory=factory,
                authentication=cast(
                    LocalAuthenticationService, identity.identity_services.authentication
                ),
                action_memory=action_memory,
                keys=keys,
                clock=clock,
            )
        except Exception:
            engine.dispose()
            raise

    def _path(self, value: str) -> Path:
        if type(value) is not str or not value:
            raise PermissionError("release ceremony production config is invalid")
        path = Path(value)
        if not path.is_absolute():
            path = self._config_path.parent / path
        return path

    @staticmethod
    def _mapping(raw: Mapping[str, Any], key: str) -> Mapping[str, Any]:
        value = raw.get(key)
        if not isinstance(value, Mapping):
            raise PermissionError("release ceremony production config is invalid")
        return cast(Mapping[str, Any], value)

    @staticmethod
    def _str(raw: Mapping[str, Any], key: str) -> str:
        value = raw.get(key)
        if type(value) is not str or not value:
            raise PermissionError("release ceremony production config is invalid")
        return value


class _ProductionLatencyActionFlow:
    def __init__(
        self,
        *,
        runtime: _LatencyRuntime,
        context: ProposalContext,
        passkey_response_path: Path,
    ) -> None:
        self._runtime = runtime
        self._context = context
        self._passkey_response_path = passkey_response_path
        self._runner = asyncio.Runner()

    def execute_latency_deviation(self, request: object) -> UUID:
        from scripts.approve_latency_deviation import LatencyDeviationApprovalRequest

        if type(request) is not LatencyDeviationApprovalRequest:
            raise TypeError("latency deviation approval request required")
        try:
            return self._runner.run(self._execute(request))
        finally:
            self._runner.run(self._runtime.aclose())
            self._runner.close()

    async def _execute(self, request: Any) -> UUID:
        runtime = self._runtime
        approved_at = request.approved_at.astimezone(UTC)
        runtime.clock.set(approved_at - timedelta(seconds=4))
        draft = self._draft_for_request(request)
        async with runtime.factory() as uow:
            source_receipt_id = await runtime.action_memory.local_action_sources.issue_in_uow(
                uow,
                self._context,
                origin="local",
            )
            await uow.commit()
        runtime.action_memory.action_provenance.attach_local(
            draft,
            self._context,
            source_receipt_id=source_receipt_id,
            origin="local",
        )
        proposal = await runtime.action_memory.action_proposals.stage(draft, self._context)
        runtime.clock.set(approved_at - timedelta(seconds=3))
        challenge = await runtime.authentication.start(
            AuthenticationRequest(
                subject_id=cast(UUID, self._context.subject_id),
                binding=proposal.validated.binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        response = read_stable_bytes(self._passkey_response_path, max_bytes=4096).decode("utf-8")
        runtime.clock.set(approved_at - timedelta(seconds=2))
        grant = await runtime.authentication.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=response.rstrip("\n"),
                occurred_at=approved_at - timedelta(seconds=2),
            )
        )
        receipt = ActionReceipt(
            receipt_id=uuid4(),
            proposal_id=proposal.proposal_id,
            household_id=proposal.validated.binding.household_id,
            action_name=proposal.validated.draft.action_name,
            resource_scope=proposal.validated.resource_scope,
            resource_id=proposal.validated.binding.resource_id,
            idempotency_key=proposal.validated.binding.idempotency_key,
            outcome="executed",
            reason_code="release.latency.accept.executed",
            occurred_at=approved_at - timedelta(seconds=1),
        )
        async with runtime.factory() as uow:
            runtime.clock.set(approved_at - timedelta(seconds=2))
            auth = await runtime.authentication.consume_in_uow(
                cast(Any, uow),
                grant.grant_id,
                proposal.validated.binding,
            )
            if auth.assurance is not AssuranceLevel.PASSKEY_VERIFIED:
                raise PermissionError("latency deviation receipt invalid")
            claims = cast(Any, uow).action_execution_claims
            receipts = cast(Any, uow).action_receipts
            proposals = cast(Any, uow).action_proposals
            claim, created = await claims.claim(
                proposal_id=proposal.proposal_id,
                grant_id=grant.grant_id,
                provider_name="phase1_external_services",
                now=approved_at - timedelta(seconds=2),
            )
            if created is not True:
                raise PermissionError("latency deviation receipt invalid")
            claim = await claims.mark_sent(
                claim.claim_id,
                approved_at - timedelta(seconds=1),
            )
            stored_receipt, inserted = await receipts.add_or_get_exact(receipt)
            if inserted is not True:
                raise PermissionError("latency deviation receipt invalid")
            await claims.mark_succeeded(
                claim.claim_id,
                stored_receipt.receipt_id,
                approved_at,
            )
            await proposals.mark_executed(
                proposal.proposal_id,
                stored_receipt.receipt_id,
            )
            await uow.commit()
        return receipt.receipt_id

    def _draft_for_request(self, request: Any) -> LatencyDeviationActionDraft:
        commitment = self._runtime.action_memory.action_parameter_commitments.commit_private(
            "action.parameters",
            rfc8785.dumps(request.action_parameters()),
        )
        return LatencyDeviationActionDraft(
            proposal_id=uuid4(),
            schema_version="1.0",
            action_name="release.latency.accept",
            resource_type="soak_run",
            resource_id=request.run_id,
            parameters_commitment=commitment,
            uncertainty_micros=0,
            expires_at=request.expires_at,
            idempotency_key=uuid4(),
            candidate_version=request.candidate_version,
            candidate_commit=request.candidate_commit,
            run_id=request.run_id,
            metric="first_audio_p95_ms",
            observed_ms=request.observed_ms,
            limit_ms=request.limit_ms,
            release_notes_sha256=request.release_notes_sha256,
        )


def _load_secret_provider(config: Mapping[str, Any], base_path: Path) -> SecretProvider:
    kind = config.get("kind")
    if kind == "static_file":
        raw_path = config.get("path")
        if type(raw_path) is not str or not raw_path:
            raise PermissionError("release ceremony secret provider is not configured")
        path = Path(raw_path)
        if not path.is_absolute():
            path = base_path / path
        return cast(SecretProvider, _StaticFileSecretProvider(path))
    if kind == "macos_keychain":
        from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider

        return MacOSKeychainSecretProvider()
    raise PermissionError("release ceremony secret provider is not configured")


def load_release_ceremony_composition(
    path: Path | None = None,
) -> ReleaseCeremonyComposition:
    config_path = path
    if config_path is None:
        raw_env = os.environ.get(COMPOSITION_CONFIG_ENV)
        if not raw_env:
            raise PermissionError("release ceremony production config is not configured")
        config_path = Path(raw_env)
    raw = parse_control_json(config_path, max_bytes=524_288, require_canonical=True)
    if (
        not isinstance(raw, Mapping)
        or raw.get("schema_version") != "tuntun.release-ceremony-composition.v1"
    ):
        raise PermissionError("release ceremony production config is invalid")
    return ReleaseCeremonyComposition(config_path, cast(Mapping[str, Any], raw))
