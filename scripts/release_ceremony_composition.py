from __future__ import annotations

import asyncio
import base64
import os
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import RLock
from typing import TYPE_CHECKING, Any, Protocol, cast
from uuid import UUID, uuid4

import rfc8785
import sqlalchemy as sa
from sqlalchemy.engine import Engine
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    FamilyStageReviewActionDraft,
    LatencyDeviationActionDraft,
    ReleaseP1R0ActionDraft,
)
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
from tuntun_core.bootstrap.action_memory import ActionEvidenceRuntime
from tuntun_core.bootstrap.container import build_task1_sqlcipher_uow_factory
from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.services.actions.receipts import ActionReceiptValidator
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.identity.consent import ConsentReadService
from tuntun_core.services.identity.runtime import (
    HmacReceiptSigner,
    SecretProviderTask1IdentityKeyProvider,
    Task1IdentityKeyBundle,
)
from tuntun_core.services.policy.action_registry import ActionRegistry
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory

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
from scripts.release_async import drain

if TYPE_CHECKING:
    from scripts.approve_family_review import (
        FamilyReviewApprovalRequest,
        FamilyReviewBindingContext,
        PersistedFamilyReviewApprovalService,
    )
    from scripts.approve_latency_deviation import PersistedLatencyDeviationReceiptVerifier
    from scripts.approve_p1r0 import P1R0ApprovalRequest, PersistedP1R0ApprovalService
    from scripts.release_action_approval import PersistedReleaseActionReceiptVerifier
    from scripts.release_evidence_async import AsyncEvidenceVerification
    from scripts.release_evidence_gate import VerificationDependencies
    from scripts.run_acceptance import (
        AcceptanceArtifactRoots,
        AcceptanceEvidenceBinding,
        CandidateBinding,
        EvidenceSigner,
        ProductionAcceptanceMeasurements,
    )
    from scripts.verify_p1r0 import P1R0BindingContext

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


class _SystemUtcClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class _FamilyConsentLookup(Protocol):
    async def require_current(
        self,
        subject_id: UUID,
        purpose: ConsentPurpose,
        at: datetime,
    ) -> ConsentReceipt: ...


class _FamilyConsentRuntime(Protocol):
    @property
    def consents(self) -> _FamilyConsentLookup: ...

    async def aclose(self) -> None: ...


@dataclass(frozen=True, slots=True)
class _OwnerActionContext:
    household_id: UUID
    subject_id: UUID
    session_id: UUID

    def __post_init__(self) -> None:
        if any(
            type(value) is not UUID or value.int == 0
            for value in (self.household_id, self.subject_id, self.session_id)
        ):
            raise ValueError("release owner action context rejected")


@dataclass(frozen=True, slots=True)
class _ProductionAcceptanceArtifacts:
    candidate: CandidateBinding
    measurements: ProductionAcceptanceMeasurements
    evidence_binding: AcceptanceEvidenceBinding
    production_paths: Mapping[str, Path]
    production_hashes: Mapping[str, str]
    roots: AcceptanceArtifactRoots
    qualification_sha256: str
    signer_service: str


@dataclass(slots=True)
class _PartialReleaseRuntime:
    """Retain acquired resources until construction or owned cleanup completes."""

    engine: Engine
    factory: AsyncUnitOfWorkFactory | None = None
    construction_error: BaseException | None = None
    closed: bool = False

    async def aclose(self) -> None:
        if self.closed:
            return
        try:
            if self.factory is not None:
                if not self.factory._closed:
                    await self.factory.aclose()
                if not self.factory._closed:
                    raise RuntimeError("release runtime factory shutdown incomplete")
            self.engine.dispose()
        except BaseException as error:
            if self.construction_error is not None:
                self.construction_error.add_note(
                    f"partial release runtime cleanup failed: {type(error).__name__}: {error}"
                )
            raise
        self.closed = True


@dataclass(slots=True)
class _ReleaseRuntime:
    engine: Engine
    factory: AsyncUnitOfWorkFactory
    authentication: LocalAuthenticationService
    action_memory: ActionEvidenceRuntime
    consents: ConsentReadService
    keys: Task1IdentityKeyBundle
    clock: _MutableClock
    closed: bool = False

    async def aclose(self) -> None:
        if self.closed:
            return
        if not self.factory._closed:
            await self.factory.aclose()
        if not self.factory._closed:
            raise RuntimeError("release runtime factory shutdown incomplete")
        self.engine.dispose()
        self.closed = True


class _PersistedFamilyConsentReceiptVerifier:
    """Reopen the same current guardian receipt at stage start and verification time."""

    def __init__(self, runtime: _FamilyConsentRuntime, clock: Clock) -> None:
        consents = getattr(runtime, "consents", None)
        if (
            not callable(getattr(runtime, "aclose", None))
            or not callable(getattr(consents, "require_current", None))
            or not callable(getattr(clock, "now", None))
        ):
            raise TypeError("production family consent verifier dependencies required")
        self._runtime = runtime
        self._consents: _FamilyConsentLookup = runtime.consents
        self._clock = clock
        self._runner: asyncio.Runner | None = None
        self._closed = False

    def verify(
        self,
        receipt_id: UUID,
        child_subject_id: UUID,
        guardian_subject_id: UUID,
        purpose: str,
        at: datetime,
    ) -> None:
        if self._closed:
            raise PermissionError("family consent receipt rejected")
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass
        else:
            raise PermissionError("family consent receipt rejected")
        if (
            type(receipt_id) is not UUID
            or receipt_id.int == 0
            or type(child_subject_id) is not UUID
            or child_subject_id.int == 0
            or type(guardian_subject_id) is not UUID
            or guardian_subject_id.int == 0
            or child_subject_id == guardian_subject_id
            or purpose != ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL.value
            or type(at) is not datetime
            or at.tzinfo is None
        ):
            raise PermissionError("family consent receipt rejected")
        stage_start = at.astimezone(UTC)
        now = self._clock.now()
        if type(now) is not datetime or now.tzinfo is None or now.astimezone(UTC) < stage_start:
            raise PermissionError("family consent receipt rejected")
        runner = self._require_runner()
        try:
            at_start = runner.run(
                self._consents.require_current(
                    child_subject_id,
                    ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
                    stage_start,
                )
            )
            current = runner.run(
                self._consents.require_current(
                    child_subject_id,
                    ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
                    now.astimezone(UTC),
                )
            )
        except (KeyError, PermissionError, RuntimeError, TypeError, ValueError):
            raise PermissionError("family consent receipt rejected") from None
        if (
            type(at_start) is not ConsentReceipt
            or type(current) is not ConsentReceipt
            or at_start != current
            or current.id != receipt_id
            or current.subject_id != child_subject_id
            or current.actor_id != guardian_subject_id
            or current.guardian_id != guardian_subject_id
            or type(current.guardian_generation) is not int
            or current.guardian_generation < 1
            or current.purpose is not ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL
            or current.granted is not True
            or current.policy_version != ActionRegistry.default().version
            or current.created_at.astimezone(UTC) > stage_start
            or (
                current.expires_at is not None
                and current.expires_at.astimezone(UTC) <= now.astimezone(UTC)
            )
        ):
            raise PermissionError("family consent receipt rejected")

    def close(self) -> None:
        if self._closed:
            return
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass
        else:
            raise RuntimeError("family consent verifier close requires a synchronous context")
        runner = self._require_runner()
        shutdown_failed = False
        try:
            runner.run(self._runtime.aclose())
        except BaseException:
            shutdown_failed = True
            raise
        finally:
            self._closed = True
            if self._runner is runner:
                self._runner = None
            if shutdown_failed:
                with suppress(BaseException):
                    runner.close()
            else:
                runner.close()

    def _require_runner(self) -> asyncio.Runner:
        if self._closed:
            raise PermissionError("family consent receipt rejected")
        runner = self._runner
        if runner is None:
            runner = asyncio.Runner()
            self._runner = runner
        return runner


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
        self._runtimes: list[_ReleaseRuntime | _PartialReleaseRuntime] = []
        self._verifiers: list[object] = []
        self._async_evidence_verifications: list[object] = []
        self._close_lock = RLock()
        self._async_close_task: asyncio.Task[None] | None = None
        self._sync_close_started = False
        self._sync_close_complete = False
        self._sync_close_error: BaseException | None = None
        self._registration_sealed = False

    @property
    def raw(self) -> Mapping[str, Any]:
        return self._raw

    def close(self) -> None:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass
        else:
            raise RuntimeError("release ceremony composition close requires a synchronous context")
        with self._close_lock:
            async_close = self._async_close_task
            if async_close is not None:
                if not async_close.done():
                    raise RuntimeError("release ceremony asynchronous close is in progress")
                async_close.result()
                return
            if self._sync_close_complete:
                if self._sync_close_error is not None:
                    raise self._sync_close_error
                return
            if self._sync_close_started:
                raise RuntimeError("release ceremony synchronous close is in progress")
            self._sync_close_started = True
            self._registration_sealed = True
        failures: list[BaseException] = []
        for verification in reversed(tuple(self._async_evidence_verifications)):
            try:
                cast(Any, verification).close()
            except BaseException as error:
                failures.append(error)
            else:
                self._remove_owned(self._async_evidence_verifications, verification)
        for verifier in reversed(tuple(self._verifiers)):
            close = getattr(verifier, "close", None)
            try:
                if callable(close):
                    close()
            except BaseException as error:
                failures.append(error)
            else:
                self._remove_owned(self._verifiers, verifier)

        async def _close_all() -> None:
            for runtime in reversed(tuple(self._runtimes)):
                try:
                    await runtime.aclose()
                except BaseException as error:
                    failures.append(error)
                else:
                    self._remove_owned(self._runtimes, runtime)

        try:
            asyncio.run(_close_all())
            self._raise_cleanup_failures(failures)
        except BaseException as error:
            with self._close_lock:
                self._sync_close_error = error
                self._sync_close_complete = True
            raise
        else:
            with self._close_lock:
                self._sync_close_complete = True

    async def aclose(self) -> None:
        loop = asyncio.get_running_loop()
        with self._close_lock:
            if self._sync_close_started:
                if not self._sync_close_complete:
                    raise RuntimeError("release ceremony synchronous close is in progress")
                if self._sync_close_error is not None:
                    raise self._sync_close_error
                return
            close_task = self._async_close_task
            if close_task is None:
                self._registration_sealed = True
                close_task = loop.create_task(self._aclose_owned())
                self._async_close_task = close_task
            elif close_task.get_loop() is not loop:
                if not close_task.done():
                    raise RuntimeError("release ceremony close belongs to another event loop")
                close_task.result()
                return
        await drain(close_task)

    async def _aclose_owned(self) -> None:
        failures: list[BaseException] = []
        for verification in reversed(tuple(self._async_evidence_verifications)):
            try:
                await drain(cast(Any, verification).aclose())
            except BaseException as error:
                failures.append(error)
            else:
                self._remove_owned(self._async_evidence_verifications, verification)
        for verifier in reversed(tuple(self._verifiers)):
            async_close = getattr(verifier, "aclose", None)
            close = getattr(verifier, "close", None)
            try:
                if callable(async_close):
                    await drain(async_close())
                elif callable(close):
                    await drain(asyncio.to_thread(close))
            except BaseException as error:
                failures.append(error)
            else:
                self._remove_owned(self._verifiers, verifier)
        for runtime in reversed(tuple(self._runtimes)):
            try:
                await drain(runtime.aclose())
            except BaseException as error:
                failures.append(error)
            else:
                self._remove_owned(self._runtimes, runtime)
        self._raise_cleanup_failures(failures)

    @staticmethod
    def _remove_owned(resources: list[Any], resource: object) -> None:
        for index, candidate in enumerate(resources):
            if candidate is resource:
                resources.pop(index)
                return

    @staticmethod
    def _raise_cleanup_failures(failures: list[BaseException]) -> None:
        if not failures:
            return
        cancellation = next(
            (error for error in failures if isinstance(error, asyncio.CancelledError)),
            None,
        )
        primary = failures[0] if cancellation is None else cancellation
        additional = [error for error in failures if error is not primary]
        for error in additional:
            primary.add_note(
                f"additional release ceremony cleanup failure: {type(error).__name__}: {error}"
            )
        raise primary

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

    def require_signer_registry_paths(self, registry_path: Path, schema_path: Path) -> None:
        registry_matches = self._same_regular_file(registry_path, self._registry_path)
        schema_matches = self._same_regular_file(schema_path, self._registry_schema)
        if not registry_matches or not schema_matches:
            raise PermissionError("release signer registry path mismatch")
        self.signer_registry()

    def require_release_schema_paths(self, supplied: Mapping[str, Path]) -> None:
        from scripts.evidence_schema_paths import EVIDENCE_SCHEMA_ROLES

        if not isinstance(supplied, Mapping) or set(supplied) != EVIDENCE_SCHEMA_ROLES:
            raise PermissionError("release evidence schema path mismatch")
        configured = self._mapping(self._raw, "evidence_schemas")
        if set(configured) != EVIDENCE_SCHEMA_ROLES:
            raise PermissionError("release evidence schema path mismatch")
        for role in sorted(EVIDENCE_SCHEMA_ROLES):
            raw_path = configured.get(role)
            candidate = supplied.get(role)
            if type(raw_path) is not str or not isinstance(candidate, Path):
                raise PermissionError("release evidence schema path mismatch")
            if not self._same_regular_file(candidate, self._path(raw_path)):
                raise PermissionError("release evidence schema path mismatch")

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

    def family_observation_path(self, stage_kind: str) -> Path:
        measurements = self._mapping(self._raw, "family_stage_measurements")
        if measurements.get("kind") != "file_observations":
            raise PermissionError("trusted family-stage measurement adapter is not configured")
        paths = measurements.get("paths_by_kind")
        if not isinstance(paths, Mapping):
            raise PermissionError("trusted family-stage measurement adapter is not configured")
        value = paths.get(stage_kind)
        if type(value) is not str:
            raise PermissionError("trusted family-stage measurement adapter is not configured")
        return self._path(value)

    def evidence_schema_path(self, role: str) -> Path:
        schemas = self._mapping(self._raw, "evidence_schemas")
        value = schemas.get(role)
        if type(value) is not str:
            raise PermissionError("release evidence schema is not configured")
        return self._path(value)

    def latency_receipt_verifier(
        self,
        *,
        current_candidate: tuple[str, str],
    ) -> PersistedLatencyDeviationReceiptVerifier:
        from scripts.approve_latency_deviation import PersistedLatencyDeviationReceiptVerifier

        runtime = self._release_runtime("latency_approval")
        verifier = PersistedLatencyDeviationReceiptVerifier(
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
        self._register_verifier(verifier)
        return verifier

    def latency_approval_service(
        self,
        *,
        current_candidate: tuple[str, str],
    ) -> object:
        from scripts.approve_latency_deviation import (
            PersistedLatencyDeviationApprovalService,
            PersistedLatencyDeviationReceiptVerifier,
        )

        flow_runtime = self._release_runtime("latency_approval")
        verifier_runtime = self._release_runtime("latency_approval")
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
        self._register_verifier(verifier)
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

    def family_review_receipt_verifier(
        self,
        *,
        current_candidate: tuple[str, str],
    ) -> PersistedReleaseActionReceiptVerifier:
        return self._release_receipt_verifier(
            section="family_review_approval",
            action_name="release.family_stage.review",
            draft_type=FamilyStageReviewActionDraft,
            commitment_purposes=frozenset({"release.family_stage.review"}),
            current_candidate=current_candidate,
        )

    def family_consent_receipt_verifier(self) -> _PersistedFamilyConsentReceiptVerifier:
        runtime = self._release_runtime("family_review_approval")
        verifier = _PersistedFamilyConsentReceiptVerifier(runtime, _SystemUtcClock())
        self._register_verifier(verifier)
        return verifier

    def family_review_approval_service(
        self,
        *,
        current_candidate: tuple[str, str],
    ) -> PersistedFamilyReviewApprovalService:
        from scripts.approve_family_review import PersistedFamilyReviewApprovalService

        flow_runtime = self._release_runtime("family_review_approval")
        flow = _ProductionReleaseActionFlow(
            runtime=flow_runtime,
            owner=self._owner_action_context("family_review_approval"),
            passkey_response_path=self._approval_passkey_path("family_review_approval"),
        )
        return PersistedFamilyReviewApprovalService(
            action_flow=flow,
            receipt_verifier=self.family_review_receipt_verifier(
                current_candidate=current_candidate
            ),
        )

    def family_review_binding_context(self) -> FamilyReviewBindingContext:
        from scripts.approve_family_review import FamilyReviewBindingContext

        owner = self._owner_action_context("family_review_approval")
        return FamilyReviewBindingContext(
            household_id=owner.household_id,
            policy_version=ActionRegistry.default().version,
            owner_session_id=owner.session_id,
            owner_subject_id=owner.subject_id,
        )

    def family_review_expires_at(self, approved_at: datetime) -> datetime:
        return self._approval_expires_at(
            "family_review_approval",
            approved_at,
            maximum_seconds=604_800,
        )

    def p1r0_approval_service(
        self,
        *,
        current_candidate: tuple[str, str],
    ) -> PersistedP1R0ApprovalService:
        from scripts.approve_p1r0 import PersistedP1R0ApprovalService

        flow_runtime = self._release_runtime("p1r0_approval")
        verifier = self._release_receipt_verifier(
            section="p1r0_approval",
            action_name="release.p1r0",
            draft_type=ReleaseP1R0ActionDraft,
            commitment_purposes=frozenset({"release.p1r0", "release.p1r0.evidence"}),
            current_candidate=current_candidate,
        )
        flow = _ProductionReleaseActionFlow(
            runtime=flow_runtime,
            owner=self._owner_action_context("p1r0_approval"),
            passkey_response_path=self._approval_passkey_path("p1r0_approval"),
        )
        return PersistedP1R0ApprovalService(action_flow=flow, receipt_verifier=verifier)

    def p1r0_receipt_verifier(
        self,
        *,
        current_candidate: tuple[str, str],
    ) -> PersistedReleaseActionReceiptVerifier:
        """Build only the persisted P1R0 reader, without approval credentials."""

        with self._close_lock:
            self._require_registration_open()
            return self._release_receipt_verifier(
                section="p1r0_approval",
                action_name="release.p1r0",
                draft_type=ReleaseP1R0ActionDraft,
                commitment_purposes=frozenset({"release.p1r0", "release.p1r0.evidence"}),
                current_candidate=current_candidate,
            )

    def p1r0_binding_context(self) -> P1R0BindingContext:
        from scripts.verify_p1r0 import P1R0BindingContext

        owner = self._owner_action_context("p1r0_approval")
        return P1R0BindingContext(
            household_id=owner.household_id,
            policy_version=ActionRegistry.default().version,
            owner_session_id=owner.session_id,
            owner_subject_id=owner.subject_id,
        )

    def p1r0_expires_at(self, approved_at: datetime) -> datetime:
        return self._approval_expires_at(
            "p1r0_approval",
            approved_at,
            maximum_seconds=300,
        )

    def acceptance_signer(
        self,
        service: str,
        purpose: str,
        now: datetime,
    ) -> EvidenceSigner:
        from scripts.acceptance_evidence_signing import KeychainAcceptanceEvidenceSigner

        return KeychainAcceptanceEvidenceSigner(
            provider=self._secret_provider,
            registry=self.signer_registry(),
            service=service,
            purpose=purpose,
            now=now,
        )

    def release_verification_dependencies(
        self,
        *,
        current_candidate: tuple[str, str],
        now: datetime,
    ) -> VerificationDependencies:
        from scripts.acceptance_evidence_signing import AcceptanceEvidenceVerifier
        from scripts.release_evidence_gate import VerificationDependencies

        artifacts = self._production_acceptance_artifacts(
            current_candidate=current_candidate,
            now=now,
        )
        return VerificationDependencies(
            acceptance_verifier=AcceptanceEvidenceVerifier(self.signer_registry(), now),
            expected_candidate_binding=artifacts.candidate.binding_hashes,
            expected_acceptance_evidence_hashes=artifacts.evidence_binding.expected_hashes(),
            acceptance_production_evidence_paths=artifacts.production_paths,
            acceptance_artifact_roots=artifacts.roots,
            expected_acceptance_measurements_sha256=(artifacts.measurements.measurements_sha256),
            latency_receipt_verifier=self.latency_receipt_verifier(
                current_candidate=current_candidate
            ),
            family_review_receipt_verifier=self.family_review_receipt_verifier(
                current_candidate=current_candidate
            ),
            family_consent_receipt_verifier=self.family_consent_receipt_verifier(),
            expected_qualification_manifest_sha256=artifacts.qualification_sha256,
        )

    def async_release_verification_dependencies(
        self,
        *,
        current_candidate: tuple[str, str],
        now: datetime,
    ) -> AsyncEvidenceVerification:
        """Register a lazy worker-owned child graph for asynchronous callers."""

        from scripts.release_evidence_async import AsyncEvidenceVerification

        child: dict[str, ReleaseCeremonyComposition] = {}

        def build_dependencies() -> VerificationDependencies:
            subgroup = ReleaseCeremonyComposition(self._config_path, self._raw)
            child["composition"] = subgroup
            return subgroup.release_verification_dependencies(
                current_candidate=current_candidate,
                now=now,
            )

        def close_subgroup() -> None:
            subgroup = child.get("composition")
            if subgroup is not None:
                subgroup.close()
                if child.get("composition") is subgroup:
                    child.pop("composition")

        verification = AsyncEvidenceVerification(build_dependencies, close_subgroup)
        with self._close_lock:
            self._require_registration_open()
            self._async_evidence_verifications.append(verification)
        return verification

    def production_acceptance_inputs(
        self,
        *,
        current_candidate: tuple[str, str],
        now: datetime,
        signer_service: str,
    ) -> object:
        """Compose the only production report inputs from the closed ceremony config."""

        from scripts.acceptance_evidence_signing import AcceptanceEvidenceVerifier
        from scripts.run_acceptance import (
            PRODUCTION_SIGNER_PURPOSE,
            ProductionAcceptanceInputs,
        )

        artifacts = self._production_acceptance_artifacts(
            current_candidate=current_candidate,
            now=now,
        )
        if type(signer_service) is not str or signer_service != artifacts.signer_service:
            raise PermissionError("production acceptance signer service mismatch")
        return ProductionAcceptanceInputs(
            candidate=artifacts.candidate,
            measurements=artifacts.measurements,
            signer=self.acceptance_signer(
                signer_service,
                PRODUCTION_SIGNER_PURPOSE,
                now,
            ),
            verifier=AcceptanceEvidenceVerifier(self.signer_registry(), now),
            evidence_binding=artifacts.evidence_binding,
            production_evidence_paths=artifacts.production_paths,
            production_evidence_hashes=artifacts.production_hashes,
            artifact_roots=artifacts.roots,
        )

    def _production_acceptance_artifacts(
        self,
        *,
        current_candidate: tuple[str, str],
        now: datetime,
    ) -> _ProductionAcceptanceArtifacts:
        from scripts.run_acceptance import (
            PRODUCTION_EVIDENCE_KEYS,
            AcceptanceArtifactRoots,
            AcceptanceEvidenceBinding,
            acceptance_artifact_sha256,
            load_acceptance_candidate_binding,
            load_production_acceptance_measurements,
        )

        if (
            type(current_candidate) is not tuple
            or len(current_candidate) != 2
            or any(type(value) is not str for value in current_candidate)
            or type(now) is not datetime
            or now.tzinfo is None
        ):
            raise TypeError("production acceptance verification context required")
        configured = self._mapping(self._raw, "acceptance_verification")
        required = {
            "kind",
            "candidate_binding",
            "qualification_manifest",
            "measurements",
            "signer_service",
            "artifact_roots",
            "output_roots",
            "production_evidence",
        }
        if set(configured) != required or configured.get("kind") != "bound_artifacts":
            raise PermissionError("production acceptance verification config is not closed")
        roots = AcceptanceArtifactRoots(
            evidence_roots=self._configured_root_paths(configured, "artifact_roots"),
            output_roots=self._configured_root_paths(configured, "output_roots"),
        )
        candidate = load_acceptance_candidate_binding(
            self._path(self._str(configured, "candidate_binding")),
            roots=roots,
        )
        if (candidate.version, candidate.commit) != current_candidate:
            raise PermissionError("production acceptance candidate binding mismatch")
        raw_paths = configured.get("production_evidence")
        if not isinstance(raw_paths, Mapping) or set(raw_paths) != set(PRODUCTION_EVIDENCE_KEYS):
            raise PermissionError("production acceptance evidence paths are not closed")
        production_paths: dict[str, Path] = {}
        production_hashes: dict[str, str] = {}
        for role in PRODUCTION_EVIDENCE_KEYS:
            raw_path = raw_paths.get(role)
            if type(raw_path) is not str or not raw_path or self._looks_like_sha256(raw_path):
                raise PermissionError("production acceptance evidence path rejected")
            path = self._path(raw_path)
            production_paths[role] = path
            production_hashes[role] = acceptance_artifact_sha256(
                path,
                roots=roots.evidence_roots,
            )
        evidence = AcceptanceEvidenceBinding.from_artifacts(
            candidate,
            bilingual_persona_score_sha256=production_hashes["bilingual_persona_score_sha256"],
            private_data_scan_sha256=production_hashes["private_data_scan_sha256"],
        )
        measurements_config = configured.get("measurements")
        if (
            not isinstance(measurements_config, Mapping)
            or set(measurements_config) != {"kind", "path"}
            or measurements_config.get("kind") != "content_free_acceptance_measurements_v1"
        ):
            raise PermissionError("production acceptance measurements are not configured")
        measurement_path = measurements_config.get("path")
        if type(measurement_path) is not str or not measurement_path:
            raise PermissionError("production acceptance measurements are not configured")
        measurements = load_production_acceptance_measurements(
            self._path(measurement_path),
            roots=roots,
            now=now,
        )
        if measurements.candidate != candidate:
            raise PermissionError("production acceptance measurement candidate mismatch")
        qualification_sha256 = acceptance_artifact_sha256(
            self._path(self._str(configured, "qualification_manifest")),
            roots=roots.evidence_roots,
        )
        signer_service = self._str(configured, "signer_service")
        return _ProductionAcceptanceArtifacts(
            candidate=candidate,
            measurements=measurements,
            evidence_binding=evidence,
            production_paths=production_paths,
            production_hashes=production_hashes,
            roots=roots,
            qualification_sha256=qualification_sha256,
            signer_service=signer_service,
        )

    @staticmethod
    def _looks_like_sha256(value: str) -> bool:
        return len(value) == 64 and all(character in "0123456789abcdef" for character in value)

    def _configured_root_paths(
        self,
        configured: Mapping[str, Any],
        key: str,
    ) -> tuple[Path, ...]:
        value = configured.get(key)
        if type(value) is not list or not 1 <= len(value) <= 16:
            raise PermissionError("production acceptance artifact roots are not configured")
        roots: list[Path] = []
        seen: set[Path] = set()
        for raw in value:
            if type(raw) is not str or not raw:
                raise PermissionError("production acceptance artifact root rejected")
            path = self._path(raw)
            if path in seen:
                raise PermissionError("production acceptance artifact root rejected")
            seen.add(path)
            roots.append(path)
        return tuple(roots)

    def _release_receipt_verifier(
        self,
        *,
        section: str,
        action_name: str,
        draft_type: type[FamilyStageReviewActionDraft] | type[ReleaseP1R0ActionDraft],
        commitment_purposes: frozenset[str],
        current_candidate: tuple[str, str],
    ) -> PersistedReleaseActionReceiptVerifier:
        from scripts.release_action_approval import PersistedReleaseActionReceiptVerifier

        runtime = self._release_runtime(section)
        verifier = PersistedReleaseActionReceiptVerifier(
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
            commitment_purposes=commitment_purposes,
            action_name=action_name,
            draft_type=draft_type,
            current_candidate=current_candidate,
        )
        self._register_verifier(verifier)
        return verifier

    def _owner_action_context(self, section: str) -> _OwnerActionContext:
        approval = self._mapping(self._raw, section)
        try:
            owner = _OwnerActionContext(
                household_id=UUID(self._str(approval, "household_id")),
                subject_id=UUID(self._str(approval, "subject_id")),
                session_id=UUID(self._str(approval, "session_id")),
            )
        except ValueError:
            raise PermissionError("production release owner context is not configured") from None
        return owner

    def _approval_passkey_path(self, section: str) -> Path:
        approval = self._mapping(self._raw, section)
        path = self._path(self._str(approval, "passkey_response_file"))
        if path.is_symlink() or not path.is_file():
            raise PermissionError("production release passkey response is not configured")
        return path

    def _approval_expires_at(
        self,
        section: str,
        approved_at: datetime,
        *,
        maximum_seconds: int,
    ) -> datetime:
        if type(approved_at) is not datetime or approved_at.tzinfo is None:
            raise ValueError("release approval timestamp must be timezone-aware")
        approval = self._mapping(self._raw, section)
        seconds = approval.get("expires_seconds")
        if type(seconds) is not int or not 1 <= seconds <= maximum_seconds:
            raise PermissionError("production release approval flow is not configured")
        return approved_at.astimezone(UTC) + timedelta(seconds=seconds)

    def _release_runtime(self, section: str) -> _ReleaseRuntime:
        with self._close_lock:
            self._require_registration_open()
            runtime = self._build_release_runtime(section)
            self._runtimes.append(runtime)
            return runtime

    def _build_release_runtime(self, section: str) -> _ReleaseRuntime:
        from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
        from tuntun_core.bootstrap.action_memory import (
            build_sqlcipher_action_evidence_authentication,
            build_sqlcipher_action_evidence_runtime,
        )

        approval = self._mapping(self._raw, section)
        if approval.get("kind") != "local_passkey_sqlite":
            raise PermissionError("production release approval flow is not configured")
        database = self._mapping(approval, "database")
        db_path = self._path(self._str(database, "path"))
        if db_path.is_symlink() or not db_path.is_file():
            raise PermissionError("production release approval database is not configured")
        kind = database.get("kind")
        if kind == "sqlite":
            engine = sa.create_engine(f"sqlite+pysqlite:///{db_path}", future=True)
        elif kind == "sqlcipher":
            key_service = database.get("key_service", "tuntun.database")
            key_account = database.get("key_account", "root-v1")
            if type(key_service) is not str or type(key_account) is not str:
                raise PermissionError("production release approval database is not configured")
            engine = create_sqlcipher_engine(
                db_path,
                self._secret_provider.get(key_service, key_account),
            )
        else:
            raise PermissionError("production release approval database is not configured")
        partial = _PartialReleaseRuntime(engine)
        self._runtimes.append(partial)
        try:
            clock = _MutableClock()
            keys = SecretProviderTask1IdentityKeyProvider(self._secret_provider).current_keys()
            factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
            partial.factory = factory
            authentication = build_sqlcipher_action_evidence_authentication(
                factory,
                clock,
                keys,
            )
            consents = ConsentReadService(
                cast(IdentityUnitOfWorkFactory, factory),
                HmacReceiptSigner(keys.receipt.root_key, key_id=keys.receipt.key_id),
            )
            action_memory = build_sqlcipher_action_evidence_runtime(
                factory,
                clock,
                keys,
                authentication=authentication,
                budget_evidence=BudgetEvidenceService(
                    keys.receipt.root_key,
                    keys.receipt.key_id,
                    clock,
                ),
            )
            runtime = _ReleaseRuntime(
                engine=engine,
                factory=factory,
                authentication=authentication,
                action_memory=action_memory,
                consents=consents,
                keys=keys,
                clock=clock,
            )
        except BaseException as error:
            # The synchronous builder may run inside an active caller loop. Its
            # composition finalizer owns async cleanup on that loop (or worker).
            partial.construction_error = error
            raise
        self._remove_owned(self._runtimes, partial)
        return runtime

    def _register_verifier(self, verifier: object) -> None:
        with self._close_lock:
            self._require_registration_open()
            self._verifiers.append(verifier)

    def _require_registration_open(self) -> None:
        if self._registration_sealed:
            raise RuntimeError("release ceremony composition is closing")

    def _path(self, value: str) -> Path:
        if type(value) is not str or not value:
            raise PermissionError("release ceremony production config is invalid")
        path = Path(value)
        if not path.is_absolute():
            path = self._config_path.parent / path
        return path

    @staticmethod
    def _same_regular_file(first: Path, second: Path) -> bool:
        if not isinstance(first, Path) or not isinstance(second, Path):
            return False
        try:
            unsafe = (
                first.is_symlink()
                or second.is_symlink()
                or not first.is_file()
                or not second.is_file()
            )
            if unsafe:
                return False
            first_stat = first.stat(follow_symlinks=False)
            second_stat = second.stat(follow_symlinks=False)
        except OSError:
            return False
        return (first_stat.st_dev, first_stat.st_ino) == (second_stat.st_dev, second_stat.st_ino)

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
        runtime: _ReleaseRuntime,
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
            return self._runner.run(self._execute_and_close(request))
        finally:
            self._runner.close()

    async def _execute_and_close(self, request: Any) -> UUID:
        try:
            result = await self._execute(request)
        except BaseException as primary:
            try:
                await drain(self._runtime.aclose())
            except BaseException as cleanup_error:
                primary.add_note(
                    "additional latency flow cleanup failure: "
                    f"{type(cleanup_error).__name__}: {cleanup_error}"
                )
            raise
        await drain(self._runtime.aclose())
        return result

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


class _ProductionReleaseActionFlow:
    def __init__(
        self,
        *,
        runtime: _ReleaseRuntime,
        owner: _OwnerActionContext,
        passkey_response_path: Path,
    ) -> None:
        self._runtime = runtime
        self._owner = owner
        self._passkey_response_path = passkey_response_path
        self._executed = False

    def execute_family_review(
        self,
        request: object,
        expected_binding: ActionBinding,
    ) -> object:
        from scripts.approve_family_review import FamilyReviewApprovalRequest

        if type(request) is not FamilyReviewApprovalRequest:
            raise TypeError("family review approval request required")
        with asyncio.Runner() as runner:
            return runner.run(self._execute_and_close(request, expected_binding))

    async def execute_p1r0(
        self,
        request: object,
        expected_binding: ActionBinding,
    ) -> object:
        from scripts.approve_p1r0 import P1R0ApprovalRequest

        if type(request) is not P1R0ApprovalRequest:
            raise TypeError("P1R0 approval request required")
        return await self._execute_and_close(request, expected_binding)

    async def _execute_and_close(
        self,
        request: FamilyReviewApprovalRequest | P1R0ApprovalRequest,
        expected_binding: ActionBinding,
    ) -> object:
        try:
            result = await self._execute(request, expected_binding)
        except BaseException as primary:
            try:
                await drain(self._runtime.aclose())
            except BaseException as cleanup_error:
                primary.add_note(
                    "additional release action flow cleanup failure: "
                    f"{type(cleanup_error).__name__}: {cleanup_error}"
                )
            raise
        await drain(self._runtime.aclose())
        return result

    async def _execute(
        self,
        request: FamilyReviewApprovalRequest | P1R0ApprovalRequest,
        expected_binding: ActionBinding,
    ) -> object:
        from scripts.release_action_approval import ReleaseActionExecution

        if self._executed:
            raise PermissionError("release approval flow already consumed")
        self._require_binding_context(expected_binding)
        self._executed = True
        runtime = self._runtime
        started_at = datetime.now(UTC)
        runtime.clock.set(started_at)
        draft = self._draft_for_request(request, expected_binding)
        context = ProposalContext(
            household_id=self._owner.household_id,
            subject_id=self._owner.subject_id,
            actor_subject_id=self._owner.subject_id,
            session_id=self._owner.session_id,
            turn_id=expected_binding.turn_id,
        )
        async with runtime.factory() as uow:
            source_receipt_id = await runtime.action_memory.local_action_sources.issue_in_uow(
                uow,
                context,
                origin="local",
            )
            await uow.commit()
        runtime.action_memory.action_provenance.attach_local(
            draft,
            context,
            source_receipt_id=source_receipt_id,
            origin="local",
        )
        proposal = await runtime.action_memory.action_proposals.stage(draft, context)
        ActionBindingVerifier().require_exact(proposal.validated.binding, expected_binding)
        if proposal.status != "pending" or proposal.execution_receipt_id is not None:
            raise PermissionError("release approval proposal is not pending")

        challenge_at = datetime.now(UTC)
        runtime.clock.set(challenge_at)
        challenge = await runtime.authentication.start(
            AuthenticationRequest(
                subject_id=self._owner.subject_id,
                binding=expected_binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        response = read_stable_bytes(self._passkey_response_path, max_bytes=4096).decode(
            "utf-8",
            errors="strict",
        )
        approved_at = datetime.now(UTC)
        runtime.clock.set(approved_at)
        grant = await runtime.authentication.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=response.rstrip("\r\n"),
                occurred_at=approved_at,
            )
        )
        receipt_id = uuid4()
        async with runtime.factory() as uow:
            runtime.clock.set(approved_at)
            auth = await runtime.authentication.consume_in_uow(
                cast(Any, uow),
                grant.grant_id,
                expected_binding,
            )
            if (
                auth.assurance is not AssuranceLevel.PASSKEY_VERIFIED
                or auth.assurance_source != "passkey"
                or auth.subject_id != self._owner.subject_id
                or auth.consumed_at != approved_at
            ):
                raise PermissionError("release approval authentication rejected")
            claims = cast(Any, uow).action_execution_claims
            receipts = cast(Any, uow).action_receipts
            proposals = cast(Any, uow).action_proposals
            claim, created = await claims.claim(
                proposal_id=proposal.proposal_id,
                grant_id=grant.grant_id,
                provider_name="phase1_external_services",
                now=approved_at,
            )
            if created is not True:
                raise PermissionError("release approval claim rejected")
            sent_at = max(approved_at, datetime.now(UTC))
            claim = await claims.mark_sent(claim.claim_id, sent_at)
            receipt_at = max(sent_at, datetime.now(UTC))
            receipt = ActionReceipt(
                receipt_id=receipt_id,
                proposal_id=proposal.proposal_id,
                household_id=expected_binding.household_id,
                action_name=expected_binding.action_name,
                resource_scope=proposal.validated.resource_scope,
                resource_id=expected_binding.resource_id,
                idempotency_key=expected_binding.idempotency_key,
                outcome="executed",
                reason_code=self._reason_code(expected_binding.action_name),
                occurred_at=receipt_at,
            )
            stored_receipt, inserted = await receipts.add_or_get_exact(receipt)
            if inserted is not True or stored_receipt.receipt_id != receipt_id:
                raise PermissionError("release approval receipt rejected")
            finished_at = max(receipt_at, datetime.now(UTC))
            await claims.mark_succeeded(claim.claim_id, receipt_id, finished_at)
            await proposals.mark_executed(proposal.proposal_id, receipt_id)
            await uow.commit()
        return ReleaseActionExecution(receipt_id=receipt_id, approved_at=approved_at)

    def _draft_for_request(
        self,
        request: FamilyReviewApprovalRequest | P1R0ApprovalRequest,
        expected_binding: ActionBinding,
    ) -> FamilyStageReviewActionDraft | ReleaseP1R0ActionDraft:
        from scripts.approve_family_review import FamilyReviewApprovalRequest
        from scripts.approve_p1r0 import P1R0ApprovalRequest

        common: dict[str, Any] = {
            "proposal_id": expected_binding.proposal_id,
            "schema_version": "1.0",
            "resource_type": expected_binding.resource_type,
            "resource_id": expected_binding.resource_id,
            "parameters_commitment": expected_binding.parameter_commitment,
            "uncertainty_micros": 0,
            "expires_at": request.expires_at,
            "idempotency_key": expected_binding.idempotency_key,
            "candidate_version": request.candidate_version,
            "candidate_commit": request.candidate_commit,
        }
        if type(request) is FamilyReviewApprovalRequest:
            return FamilyStageReviewActionDraft(
                **common,
                action_name="release.family_stage.review",
                reviewed_stage_sha256=request.reviewed_stage_sha256,
                decision=request.decision,
            )
        if type(request) is P1R0ApprovalRequest:
            evidence_commitment = (
                self._runtime.action_memory.action_parameter_commitments.commit_private(
                    "action.parameters",
                    rfc8785.dumps(dict(request.evidence_hashes)),
                )
            )
            return ReleaseP1R0ActionDraft(
                **common,
                action_name="release.p1r0",
                evidence_commitment=evidence_commitment,
            )
        raise TypeError("release approval request required")

    def _require_binding_context(self, binding: object) -> None:
        if (
            type(binding) is not ActionBinding
            or binding.household_id != self._owner.household_id
            or binding.subject_id != self._owner.subject_id
            or binding.session_id != self._owner.session_id
            or binding.policy_version != ActionRegistry.default().version
        ):
            raise PermissionError("release approval binding context rejected")

    @staticmethod
    def _reason_code(action_name: str) -> str:
        if action_name == "release.family_stage.review":
            return "release.family_stage.review.executed"
        if action_name == "release.p1r0":
            return "release.p1r0.executed"
        raise PermissionError("release approval action rejected")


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
