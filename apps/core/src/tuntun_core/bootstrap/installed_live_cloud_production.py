"""Installed, fail-closed composition for the supervised OpenAI voice POC."""

from __future__ import annotations

import asyncio
import hmac
import os
import stat
import sys
import time
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast
from uuid import UUID

from platformdirs import user_data_path
from sqlalchemy import Engine
from tuntun_contracts.base import Sensitivity
from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
from tuntun_core.adapters.keychain.provider import SECRET_IDS
from tuntun_core.adapters.openai.poc_voice import OpenAILiveVoiceTurnFactory
from tuntun_core.adapters.openai.runtime_identity import (
    OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH,
    _FixedPathKeychainRuntimeProviderIdentityReader,
)
from tuntun_core.adapters.poc.local_guest_disclosure import (
    LocalGuestDisclosureCollector,
    PosixLocalGuestDisclosurePrompt,
)
from tuntun_core.adapters.reachy.production_ptt import (
    ReachyLivePttSafetyAuthority,
    ReachyLiveVoiceTurnFactory,
)
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
    SqlCloudActivationEvidenceStore,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.local_guest_disclosure import (
    SqlLocalGuestDisclosurePresentationWriter,
)
from tuntun_core.bootstrap.container import ProductionContainer
from tuntun_core.bootstrap.installed_live_cloud import (
    InstalledGuestLiveAdmissionEvidence,
    InstalledGuestLiveAdmissionService,
    InstalledGuestLiveContext,
    InstalledGuestLiveContextResolver,
)
from tuntun_core.bootstrap.installed_live_cloud_composer import InstalledLiveCloudComposer
from tuntun_core.bootstrap.lifecycle import CoreProcessLease
from tuntun_core.bootstrap.live_cloud_poc import (
    LiveCloudPocDependencies,
    LiveCloudPocInstalledEvidence,
)
from tuntun_core.bootstrap.live_voice import SqlGuestVoiceSessions
from tuntun_core.bootstrap.managed_live_cloud import LiveCloudAdmission
from tuntun_core.config.secure_paths import absolute_lexical_path, open_owned_directory
from tuntun_core.resources.live_cloud_bundle import (
    LiveCloudPocResourceBundle,
    load_packaged_live_cloud_poc_resource_bundle,
)
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.context_builder import ContextBuilder
from tuntun_core.services.identity.runtime import (
    PrivateCommitmentService,
    SecretProviderTask1IdentityKeyProvider,
    Task1IdentityKeyBundle,
)
from tuntun_core.services.personalized_turn_context import (
    PersonalizedTurnContextProvider,
    SessionLanguageRegistry,
)
from tuntun_core.services.poc.production_live_attempts import LiveVoicePolicySnapshot
from tuntun_core.services.providers.fallback import ProductionReasoningTemplateFactory
from tuntun_core.services.providers.openai_speech_activation_commissioning import (
    CurrentOpenAISpeechActivation,
    OpenAISpeechActivationPolicySnapshot,
    SqlOpenAISpeechActivationPolicyGuard,
    require_current_openai_speech_activation,
)
from tuntun_core.services.providers.redactor import Redactor
from tuntun_core.services.providers.tts_activation import (
    CloudRequestBoundSttEvidence,
    CloudRequestBoundTtsEvidence,
    LocalCloudSttActivationEvidenceProbe,
    LocalCloudTtsActivationEvidenceProbe,
    ProductionCloudSttActivationEvidenceVerifier,
    ProductionCloudTtsActivationEvidenceVerifier,
    SttActivationGate,
    TtsActivationGate,
    parse_cloud_stt_activation_evidence,
    parse_cloud_tts_activation_evidence,
)
from tuntun_core.services.transactions.protocols import TransactionOutcome, UnitOfWorkProtocol

_EVIDENCE_UNAVAILABLE = "installed_live_cloud_evidence_unavailable"
_COMPOSITION_UNAVAILABLE = "installed_live_cloud_composition_unavailable"
_TIMER_CONFLICT = "installed_guest_ptt_timer_conflict"
_TIMER_CHECK_CLEANUP_FAILURE = "additional installed guest PTT timer check cleanup failure"
_TIMER_CHECK_CLEANUP_INCOMPLETE = "installed_guest_ptt_timer_cleanup_incomplete"
_DATABASE_NAME = "tuntun.db"
_STT_EVIDENCE_KEY = "provider.openai.cloud_stt.activation.current"
_TTS_EVIDENCE_KEY = "provider.openai.cloud_tts.activation.current"


@dataclass(frozen=True, repr=False, slots=True)
class _InstalledPaths:
    root: Path
    data: Path
    database: Path
    models: Path

    def __repr__(self) -> str:
        return "_InstalledPaths()"


_CurrentOpenAISpeechActivation = CurrentOpenAISpeechActivation


class _SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)

    def monotonic(self) -> float:
        return time.monotonic()


@dataclass(frozen=True, repr=False, slots=True)
class _InstalledAccess:
    paths: _InstalledPaths
    engine: Engine
    uow_factory: AsyncUnitOfWorkFactory
    clock: _SystemClock
    task1_keys: Task1IdentityKeyBundle
    runtime_identities: _FixedPathKeychainRuntimeProviderIdentityReader
    policy_guard: SqlOpenAISpeechActivationPolicyGuard
    evidence_store: SqlCloudActivationEvidenceStore

    async def close(self) -> None:
        await _close_installed_storage(
            engine=self.engine,
            uow_factory=self.uow_factory,
        )

    def __repr__(self) -> str:
        return "_InstalledAccess()"


def _require_existing_installation_root(root: Path) -> _InstalledPaths:
    """Qualify the installed database without creating a path or opening SQLCipher."""

    try:
        checked_root = absolute_lexical_path(root)
        data = checked_root / "data"
        database = data / _DATABASE_NAME
        with (
            open_owned_directory(checked_root) as root_directory,
            open_owned_directory(data) as data_directory,
        ):
            root_directory.revalidate()
            data_directory.revalidate()
            named = os.stat(
                _DATABASE_NAME,
                dir_fd=data_directory.fd,
                follow_symlinks=False,
            )
            if (
                not stat.S_ISREG(named.st_mode)
                or named.st_uid != os.geteuid()
                or named.st_nlink != 1
                or stat.S_IMODE(named.st_mode) != 0o600
                or named.st_dev != data_directory.device
            ):
                raise PermissionError(_EVIDENCE_UNAVAILABLE)
            root_directory.revalidate()
            data_directory.revalidate()
            current = os.stat(
                _DATABASE_NAME,
                dir_fd=data_directory.fd,
                follow_symlinks=False,
            )
            if (current.st_dev, current.st_ino) != (named.st_dev, named.st_ino):
                raise PermissionError(_EVIDENCE_UNAVAILABLE)
        return _InstalledPaths(
            root=checked_root,
            data=data,
            database=database,
            models=checked_root / "models",
        )
    except PermissionError:
        raise PermissionError(_EVIDENCE_UNAVAILABLE) from None
    except (OSError, TypeError, ValueError):
        raise PermissionError(_EVIDENCE_UNAVAILABLE) from None


def _installed_application_root() -> Path:
    return Path(user_data_path("Tuntun", appauthor=False))


async def _close_installed_storage(
    *,
    engine: Engine | None,
    uow_factory: AsyncUnitOfWorkFactory | None,
) -> None:
    primary: BaseException | None = None
    if uow_factory is not None:
        try:
            await uow_factory.aclose()
        except BaseException as error:
            primary = error
    if engine is not None:
        try:
            engine.dispose()
        except BaseException as cleanup_error:
            if primary is None:
                primary = cleanup_error
            else:
                primary.add_note("additional installed live cloud engine cleanup failure")
    if primary is not None:
        raise primary


async def _build_installed_access(
    *,
    root: Path | None = None,
    clock: _SystemClock | None = None,
) -> _InstalledAccess:
    engine: Engine | None = None
    uow_factory: AsyncUnitOfWorkFactory | None = None
    try:
        selected_clock = _SystemClock() if clock is None else clock
        if type(selected_clock) is not _SystemClock:
            raise TypeError(_EVIDENCE_UNAVAILABLE)
        paths = _require_existing_installation_root(
            _installed_application_root() if root is None else root
        )
        secrets = MacOSKeychainSecretProvider()
        task1_keys = SecretProviderTask1IdentityKeyProvider(secrets).current_keys()
        database_key = secrets.get(*SECRET_IDS["database"])
        engine = create_sqlcipher_engine(paths.database, database_key)
        uow_factory = AsyncUnitOfWorkFactory(engine)
        runtime_identities = _FixedPathKeychainRuntimeProviderIdentityReader(
            paths.data / OPENAI_RUNTIME_IDENTITY_RECEIPT_RELATIVE_PATH,
            secrets,
            now=selected_clock.now,
        )
        stt_verifier = ProductionCloudSttActivationEvidenceVerifier(
            commitment_root=task1_keys.receipt.root_key,
            key_id=task1_keys.receipt.key_id,
        )
        tts_verifier = ProductionCloudTtsActivationEvidenceVerifier(
            commitment_root=task1_keys.receipt.root_key,
            key_id=task1_keys.receipt.key_id,
        )
        evidence_store = SqlCloudActivationEvidenceStore(
            uow_factory,
            stt_verifier=stt_verifier,
            tts_verifier=tts_verifier,
            clock=selected_clock,
        )
        policy_guard = SqlOpenAISpeechActivationPolicyGuard(
            uow_factory,
            runtime_identities,
            selected_clock,
        )
        return _InstalledAccess(
            paths=paths,
            engine=engine,
            uow_factory=uow_factory,
            clock=selected_clock,
            task1_keys=task1_keys,
            runtime_identities=runtime_identities,
            policy_guard=policy_guard,
            evidence_store=evidence_store,
        )
    except BaseException as error:
        try:
            await _close_installed_storage(
                engine=engine,
                uow_factory=uow_factory,
            )
        except BaseException:
            error.add_note("additional installed live cloud access construction cleanup failure")
        if isinstance(error, (PermissionError, OSError, RuntimeError, TypeError, ValueError)):
            raise PermissionError(_EVIDENCE_UNAVAILABLE) from None
        raise


async def _read_current_openai_speech_activation(
    access: _InstalledAccess,
    *,
    expected: _CurrentOpenAISpeechActivation | None = None,
) -> _CurrentOpenAISpeechActivation:
    try:
        if type(access) is not _InstalledAccess:
            raise TypeError(_EVIDENCE_UNAVAILABLE)
        policy_before = await access.policy_guard.require_current()
        pair = await access.evidence_store.read_current_openai_speech_pair()
        if type(pair) is not tuple or len(pair) != 2:
            raise PermissionError(_EVIDENCE_UNAVAILABLE)
        stt = parse_cloud_stt_activation_evidence(pair[0])
        tts = parse_cloud_tts_activation_evidence(pair[1])
        current = _current_openai_speech_activation(
            policy_before,
            stt,
            tts,
            observed_at=access.clock.now(),
        )
        policy_after = await access.policy_guard.require_current()
        if policy_after != policy_before:
            raise PermissionError(_EVIDENCE_UNAVAILABLE)
        if expected is not None and not _same_activation(expected, current):
            raise PermissionError(_EVIDENCE_UNAVAILABLE)
        return current
    except asyncio.CancelledError:
        raise
    except Exception:
        raise PermissionError(_EVIDENCE_UNAVAILABLE) from None


def probe_installed_live_cloud_evidence() -> LiveCloudPocInstalledEvidence:
    async def probe() -> LiveCloudPocInstalledEvidence:
        access = await _build_installed_access()
        primary: BaseException | None = None
        result: LiveCloudPocInstalledEvidence | None = None
        try:
            current = await _read_current_openai_speech_activation(access)
            result = LiveCloudPocInstalledEvidence(
                authority_id=current.authority_id,
                generation=current.generation,
                observed_at=current.observed_at,
            )
        except BaseException as error:
            primary = error
        try:
            await access.close()
        except BaseException as cleanup_error:
            if primary is None:
                primary = cleanup_error
            else:
                primary.add_note("additional installed live cloud evidence cleanup failure")
        if primary is not None:
            raise primary
        if result is None:
            raise PermissionError(_EVIDENCE_UNAVAILABLE)
        return result

    try:
        return _run_without_active_loop(probe)
    except PermissionError:
        raise PermissionError(_EVIDENCE_UNAVAILABLE) from None
    except Exception:
        raise PermissionError(_EVIDENCE_UNAVAILABLE) from None


def _run_without_active_loop[ResultT](
    factory: Callable[[], Coroutine[Any, Any, ResultT]],
) -> ResultT:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(factory())
    raise RuntimeError(_EVIDENCE_UNAVAILABLE)


def _current_openai_speech_activation(
    policy: OpenAISpeechActivationPolicySnapshot,
    stt: CloudRequestBoundSttEvidence,
    tts: CloudRequestBoundTtsEvidence,
    *,
    observed_at: datetime,
) -> _CurrentOpenAISpeechActivation:
    try:
        return require_current_openai_speech_activation(
            policy,
            stt,
            tts,
            observed_at=observed_at,
        )
    except Exception:
        raise PermissionError(_EVIDENCE_UNAVAILABLE) from None


def _same_activation(
    expected: _CurrentOpenAISpeechActivation,
    actual: _CurrentOpenAISpeechActivation,
) -> bool:
    return (
        type(expected) is type(actual) is _CurrentOpenAISpeechActivation
        and hmac.compare_digest(expected.authority_id, actual.authority_id)
        and expected.generation == actual.generation
        and expected.policy == actual.policy
        and expected.stt == actual.stt
        and expected.tts == actual.tts
        and actual.observed_at >= expected.observed_at
    )


class _FixedTask1IdentityKeyProvider:
    def __init__(self, keys: Task1IdentityKeyBundle) -> None:
        if type(keys) is not Task1IdentityKeyBundle:
            raise TypeError(_COMPOSITION_UNAVAILABLE)
        self._keys = keys

    def current_keys(self) -> Task1IdentityKeyBundle:
        return self._keys


class _InstalledTimerPreflight:
    """Retain the native original until its owning runtime finishes cleanup."""

    __slots__ = ("original",)

    def __init__(self) -> None:
        self.original: AsyncUnitOfWork | None = None

    def __repr__(self) -> str:
        return "_InstalledTimerPreflight()"


def _pending_timer_announcements(transaction: UnitOfWorkProtocol) -> bool:
    value = transaction.exec_driver_sql(
        "SELECT EXISTS(SELECT 1 FROM timers WHERE state IN (?, ?))",
        ("scheduled", "announcing"),
    ).scalar_one()
    if type(value) is not int or value not in (0, 1):
        raise PermissionError(_COMPOSITION_UNAVAILABLE)
    return value == 1


async def _require_no_pending_timer_announcements(
    *,
    access: _InstalledAccess,
    container: ProductionContainer,
    preflight: _InstalledTimerPreflight,
) -> None:
    try:
        if (
            type(access) is not _InstalledAccess
            or type(container) is not ProductionContainer
            or type(access.uow_factory) is not AsyncUnitOfWorkFactory
            or type(container.core_process_lease) is not CoreProcessLease
            or container.task1_identity is None
            or container.task1_identity.uow_factory is not access.uow_factory
            or container.timer_runtime is not None
            or container.timer_lifecycle is not None
            or type(preflight) is not _InstalledTimerPreflight
            or preflight.original is not None
        ):
            raise PermissionError(_COMPOSITION_UNAVAILABLE)
        container.core_process_lease.require_held()
        original = access.uow_factory()
        if type(original) is not AsyncUnitOfWork:
            raise TypeError(_COMPOSITION_UNAVAILABLE)
        preflight.original = original
        pending: bool | None = None
        primary: BaseException | None = None
        try:
            async with original:
                pending = await original.run_sync(_pending_timer_announcements)
                await original.rollback()
        except BaseException as error:
            primary = error

        if not original.terminal_release_complete:
            try:
                await original.aclose()
            except BaseException as cleanup_error:
                if primary is None:
                    primary = cleanup_error
                else:
                    primary.add_note(_TIMER_CHECK_CLEANUP_FAILURE)
        if not original.terminal_release_complete:
            if primary is None:
                primary = RuntimeError(_COMPOSITION_UNAVAILABLE)
            primary.add_note("installed guest PTT timer check original release incomplete")
        if primary is not None:
            raise primary

        outcome = original.transaction_outcome
        if (
            type(pending) is not bool
            or type(outcome) is not TransactionOutcome
            or outcome.state != "rolled_back"
            or outcome.exit_complete is not True
            or original.terminal_release_complete is not True
        ):
            raise PermissionError(_COMPOSITION_UNAVAILABLE)
        container.core_process_lease.require_held()
    except asyncio.CancelledError:
        raise
    except Exception as error:
        unavailable = PermissionError(_COMPOSITION_UNAVAILABLE)
        for _note in getattr(error, "__notes__", ()):
            unavailable.add_note(_TIMER_CHECK_CLEANUP_FAILURE)
        raise unavailable from None
    if pending:
        raise PermissionError(_TIMER_CONFLICT)


class _GuestOnlyIdentity:
    async def require_current_for_turn(self, turn_id: UUID) -> object:
        if type(turn_id) is not UUID or turn_id.int == 0:
            raise PermissionError(_COMPOSITION_UNAVAILABLE)
        return None


class _UnavailableOfflineTtsEvidenceProbe:
    async def current_receipt(self) -> object:
        return None


class _ActivationReadiness:
    __slots__ = ("stt_mode", "tts_mode", "withdrawn_reason")

    def __init__(self) -> None:
        self.stt_mode: str | None = None
        self.tts_mode: str | None = None
        self.withdrawn_reason: str | None = None

    def set_stt_mode(self, mode: str) -> None:
        if mode != "cloud_request_response_bound_exact":
            raise PermissionError(_COMPOSITION_UNAVAILABLE)
        self.stt_mode = mode

    def set_tts_mode(self, mode: str) -> None:
        if mode != "cloud_request_bound_exact":
            raise PermissionError(_COMPOSITION_UNAVAILABLE)
        self.tts_mode = mode

    def withdraw(self, reason: str) -> None:
        if type(reason) is not str or not reason:
            raise PermissionError(_COMPOSITION_UNAVAILABLE)
        self.withdrawn_reason = reason


class _PolicyBoundActivationEvidenceSource:
    """Keep every per-turn evidence read pinned to the admitted generation."""

    def __init__(
        self,
        access: _InstalledAccess,
        expected: _CurrentOpenAISpeechActivation,
    ) -> None:
        if (
            type(access) is not _InstalledAccess
            or type(expected) is not _CurrentOpenAISpeechActivation
        ):
            raise TypeError(_COMPOSITION_UNAVAILABLE)
        self._access = access
        self._expected = expected

    async def read_current(self, key: str) -> bytes:
        try:
            policy_before = await self._access.policy_guard.require_current()
            if policy_before != self._expected.policy:
                raise PermissionError(_COMPOSITION_UNAVAILABLE)
            raw = await self._access.evidence_store.read_current(key)
            if key == _STT_EVIDENCE_KEY:
                evidence: object = parse_cloud_stt_activation_evidence(raw)
                expected: object = self._expected.stt
            elif key == _TTS_EVIDENCE_KEY:
                evidence = parse_cloud_tts_activation_evidence(raw)
                expected = self._expected.tts
            else:
                raise PermissionError(_COMPOSITION_UNAVAILABLE)
            policy_after = await self._access.policy_guard.require_current()
            if policy_after != policy_before or evidence != expected:
                raise PermissionError(_COMPOSITION_UNAVAILABLE)
            return raw
        except asyncio.CancelledError:
            raise
        except Exception:
            raise PermissionError(_COMPOSITION_UNAVAILABLE) from None


class _InstalledRuntimeReadiness:
    def __init__(self, runtime: _InstalledProviderFreeRuntime) -> None:
        self._runtime = runtime

    def require_ready(self) -> None:
        self._runtime.require_ready()


class _InstalledProviderFreeRuntime:
    """Own the production container and ensure its local resources always close."""

    __slots__ = (
        "_access",
        "_bundle",
        "_clock",
        "_container",
        "_phase",
        "_ptt_safety_authority",
        "_timer_preflight",
        "readiness_dependencies",
    )

    def __init__(
        self,
        *,
        bundle: LiveCloudPocResourceBundle,
        clock: _SystemClock,
        ptt_safety_authority: ReachyLivePttSafetyAuthority,
    ) -> None:
        if (
            type(bundle) is not LiveCloudPocResourceBundle
            or type(clock) is not _SystemClock
            or type(ptt_safety_authority) is not ReachyLivePttSafetyAuthority
        ):
            raise TypeError(_COMPOSITION_UNAVAILABLE)
        self._access: _InstalledAccess | None = None
        self._bundle = bundle
        self._clock = clock
        self._ptt_safety_authority = ptt_safety_authority
        self._container: ProductionContainer | None = None
        self._phase = "fresh"
        self._timer_preflight = _InstalledTimerPreflight()
        self.readiness_dependencies = (_InstalledRuntimeReadiness(self),)

    @property
    def container(self) -> ProductionContainer:
        if self._phase != "started" or self._container is None:
            raise RuntimeError(_COMPOSITION_UNAVAILABLE)
        return self._container

    @property
    def access(self) -> _InstalledAccess:
        if self._phase != "started" or self._access is None:
            raise RuntimeError(_COMPOSITION_UNAVAILABLE)
        return self._access

    async def start(self) -> None:
        if self._phase != "fresh":
            raise RuntimeError(_COMPOSITION_UNAVAILABLE)
        self._phase = "starting"
        try:
            access = await _build_installed_access(clock=self._clock)
            if type(access) is not _InstalledAccess:
                raise TypeError(_COMPOSITION_UNAVAILABLE)
            self._access = access
            self._bundle.require_current(access.clock.now())
            current_paths = _require_existing_installation_root(access.paths.root)
            if current_paths != access.paths:
                raise PermissionError(_COMPOSITION_UNAVAILABLE)
            container = ProductionContainer.build_guest_ptt(
                reachy=self._ptt_safety_authority,
                sqlcipher_uow_factory=access.uow_factory,
                task1_identity_key_provider=_FixedTask1IdentityKeyProvider(access.task1_keys),
                clock=access.clock,
                price_catalog=self._bundle.price_catalog,
                budget_evidence=BudgetEvidenceService(
                    access.task1_keys.receipt.root_key,
                    access.task1_keys.receipt.key_id,
                    access.clock,
                ),
                provider_defaults_path=self._bundle.provider_defaults_path,
            )
            self._container = container
            await _require_no_pending_timer_announcements(
                access=access,
                container=container,
                preflight=self._timer_preflight,
            )
            await container.start()
            self._phase = "started"
        except BaseException:
            self._phase = "failed"
            raise

    def require_ready(self) -> None:
        access = self.access
        container = self.container
        self._bundle.require_current(access.clock.now())
        if _require_existing_installation_root(access.paths.root) != access.paths:
            raise RuntimeError(_COMPOSITION_UNAVAILABLE)
        if not container.readiness_dependencies:
            raise RuntimeError(_COMPOSITION_UNAVAILABLE)
        for dependency in container.readiness_dependencies:
            dependency.require_ready()

    async def stop(self) -> None:
        if self._phase == "stopped":
            return
        original = self._timer_preflight.original
        if original is not None and original.terminal_release_complete is not True:
            self._phase = "cleanup_incomplete"
            incomplete = RuntimeError(_TIMER_CHECK_CLEANUP_INCOMPLETE)
            incomplete.add_note(_TIMER_CHECK_CLEANUP_INCOMPLETE)
            raise incomplete
        primary: BaseException | None = None
        container = self._container
        if container is not None:
            try:
                await container.stop()
            except BaseException as error:
                primary = error
        access = self._access
        if access is not None:
            try:
                await access.close()
            except BaseException as cleanup_error:
                if primary is None:
                    primary = cleanup_error
                else:
                    primary.add_note("additional installed live cloud storage cleanup failure")
        self._phase = "stopped"
        self._timer_preflight.original = None
        if primary is not None:
            raise primary


class _InstalledLiveCloudAssembly:
    __slots__ = ("_activation", "_admission", "_bundle", "_clock", "_runtime")

    def __init__(
        self,
        *,
        bundle: LiveCloudPocResourceBundle,
        clock: _SystemClock,
    ) -> None:
        if type(bundle) is not LiveCloudPocResourceBundle or type(clock) is not _SystemClock:
            raise TypeError(_COMPOSITION_UNAVAILABLE)
        self._bundle = bundle
        self._clock = clock
        self._runtime: _InstalledProviderFreeRuntime | None = None
        self._admission: LiveCloudAdmission | None = None
        self._activation: _CurrentOpenAISpeechActivation | None = None

    def dependencies(self) -> LiveCloudPocDependencies:
        return InstalledLiveCloudComposer(
            resources=self._bundle,
            clock=self._clock,
            build_provider_free=self._build_provider_free,
            admit_before_provider=self._admit_before_provider,
            compose_after_admission=self._compose_after_admission,
        ).dependencies()

    def _build_provider_free(
        self,
        ptt_safety_authority: ReachyLivePttSafetyAuthority,
    ) -> _InstalledProviderFreeRuntime:
        if self._runtime is not None:
            raise PermissionError(_COMPOSITION_UNAVAILABLE)
        runtime = _InstalledProviderFreeRuntime(
            bundle=self._bundle,
            clock=self._clock,
            ptt_safety_authority=ptt_safety_authority,
        )
        self._runtime = runtime
        return runtime

    async def _admit_before_provider(
        self,
        runtime: object,
    ) -> LiveCloudAdmission:
        try:
            if runtime is not self._runtime or type(runtime) is not _InstalledProviderFreeRuntime:
                raise PermissionError(_COMPOSITION_UNAVAILABLE)
            access = runtime.access
            container = runtime.container
            session_manager = container.session_manager
            identity = container.task1_identity
            action_memory = container.action_memory
            if session_manager is None or identity is None or action_memory is None:
                raise RuntimeError(_COMPOSITION_UNAVAILABLE)
            activation = await _read_current_openai_speech_activation(access)
            context_resolver = InstalledGuestLiveContextResolver(access.uow_factory)

            def session_factory(context: InstalledGuestLiveContext) -> SqlGuestVoiceSessions:
                return SqlGuestVoiceSessions(
                    manager=session_manager,
                    uow_factory=access.uow_factory,
                    clock=access.clock,
                    household_id=context.household_id,
                    device_id=context.device_id,
                    context_session_id=context.context_session_id,
                )

            disclosure = LocalGuestDisclosureCollector(
                PosixLocalGuestDisclosurePrompt(
                    input_fd=sys.stdin.fileno(),
                    output_fd=sys.stdout.fileno(),
                ),
                SqlLocalGuestDisclosurePresentationWriter(
                    access.uow_factory,
                    access.clock,
                    PrivateCommitmentService(access.task1_keys.audit_payload),
                ),
            )
            admission = await InstalledGuestLiveAdmissionService(
                context_resolver=context_resolver,
                session_factory=session_factory,
                disclosure_collector=disclosure,
                guest_cloud_consents=identity.identity_services.guest_cloud_consents,
                clock=access.clock,
            ).admit()
            if type(admission.evidence) is not InstalledGuestLiveAdmissionEvidence:
                raise PermissionError(_COMPOSITION_UNAVAILABLE)
            self._activation = activation
            self._admission = admission
            return admission
        except asyncio.CancelledError:
            raise
        except Exception:
            raise PermissionError(_COMPOSITION_UNAVAILABLE) from None

    async def _compose_after_admission(
        self,
        runtime: object,
        admission: LiveCloudAdmission,
        ptt_safety_authority: ReachyLivePttSafetyAuthority,
    ) -> ReachyLiveVoiceTurnFactory:
        try:
            if (
                runtime is not self._runtime
                or type(runtime) is not _InstalledProviderFreeRuntime
                or admission is not self._admission
                or type(admission.evidence) is not InstalledGuestLiveAdmissionEvidence
                or type(ptt_safety_authority) is not ReachyLivePttSafetyAuthority
                or self._activation is None
            ):
                raise PermissionError(_COMPOSITION_UNAVAILABLE)
            access = runtime.access
            activation = await _read_current_openai_speech_activation(
                access,
                expected=self._activation,
            )
            return self._build_live_factory(
                access,
                runtime.container,
                admission,
                activation,
                ptt_safety_authority,
            )
        except asyncio.CancelledError:
            raise
        except Exception:
            raise PermissionError(_COMPOSITION_UNAVAILABLE) from None

    def _build_live_factory(
        self,
        access: _InstalledAccess,
        container: ProductionContainer,
        admission: LiveCloudAdmission,
        activation: _CurrentOpenAISpeechActivation,
        ptt_safety_authority: ReachyLivePttSafetyAuthority,
    ) -> OpenAILiveVoiceTurnFactory:
        evidence = cast(InstalledGuestLiveAdmissionEvidence, admission.evidence)
        identity = container.task1_identity
        session_manager = container.session_manager
        action_memory = container.action_memory
        resilience = container.resilience
        privacy_receipts = container.core.privacy_route_receipt_repository
        turn_attempts = container.turn_coordinator
        operations = container.core.operations
        if (
            identity is None
            or session_manager is None
            or action_memory is None
            or resilience is None
            or privacy_receipts is None
            or turn_attempts is None
            or operations is None
            or turn_attempts.operations is not operations
        ):
            raise RuntimeError(_COMPOSITION_UNAVAILABLE)
        languages = SessionLanguageRegistry()
        contexts = PersonalizedTurnContextProvider(
            session_manager,
            _GuestOnlyIdentity(),
            identity.identity_services.profiles,
            languages,
            ContextBuilder(self._bundle.persona_builder),
            access.clock,
        )
        source = _PolicyBoundActivationEvidenceSource(access, activation)
        stt_verifier = ProductionCloudSttActivationEvidenceVerifier(
            commitment_root=access.task1_keys.receipt.root_key,
            key_id=access.task1_keys.receipt.key_id,
        )
        tts_verifier = ProductionCloudTtsActivationEvidenceVerifier(
            commitment_root=access.task1_keys.receipt.root_key,
            key_id=access.task1_keys.receipt.key_id,
        )
        activation_readiness = _ActivationReadiness()
        factory = OpenAILiveVoiceTurnFactory(
            household_id=evidence.household_id,
            subject_id=None,
            context_session_id=evidence.context_session_id,
            sessions=admission.sessions,
            client_factory=container.build_openai_live_voice_client,
            gateway=container.core.provider_gateway,
            authority=container.core.route_authorizer,
            budget=container.core.budget_guard,
            turn_attempts=turn_attempts,
            operations=operations,
            wall_clock=access.clock,
            consent=identity.identity_services.consent_evidence,
            contexts=contexts,
            redactor=Redactor(
                access.task1_keys.receipt.root_key,
                access.task1_keys.receipt.key_id,
            ),
            redaction_receipts=container.core.redaction_receipt_repository,
            privacy_receipts=privacy_receipts,
            response_receipts=action_memory.provider_response_receipts,
            proposal_handler=action_memory.proposal_stager,
            templates=ProductionReasoningTemplateFactory(
                commitment_root=access.task1_keys.receipt.root_key,
                key_id=access.task1_keys.receipt.key_id,
            ),
            stt_activation_gate=SttActivationGate(
                LocalCloudSttActivationEvidenceProbe(
                    source,
                    stt_verifier,
                    access.clock,
                ),
                stt_verifier,
                access.clock,
                activation_readiness,
            ),
            tts_activation_gate=TtsActivationGate(
                LocalCloudTtsActivationEvidenceProbe(
                    source,
                    tts_verifier,
                    access.clock,
                ),
                _UnavailableOfflineTtsEvidenceProbe(),
                tts_verifier,
                access.clock,
                activation_readiness,
            ),
            commitment_root=access.task1_keys.receipt.root_key,
            commitment_key_id=access.task1_keys.receipt.key_id,
            policy=LiveVoicePolicySnapshot(
                identity_mode="guest",
                identity_confidence_band="anonymous",
                maximum_sensitivity=Sensitivity.PUBLIC,
                prompt_bundle_sha256=self._bundle.prompt_bundle_sha256,
                policy_version="phase1-live-voice-v1",
                model_manifest_sha256=self._bundle.model_manifest_sha256,
                reasoning_max_input_bytes=65_536,
                reasoning_max_input_units=8_000,
                reasoning_max_output_tokens=1_024,
            ),
            resilience=resilience,
            ptt_safety_authority=ptt_safety_authority,
        )
        session_manager.register_session_ended_handler(contexts.on_session_ended)
        return factory


def build_production_live_cloud_dependencies() -> LiveCloudPocDependencies:
    try:
        bundle = load_packaged_live_cloud_poc_resource_bundle()
        clock = _SystemClock()
        bundle.require_current(clock.now())
        return _InstalledLiveCloudAssembly(bundle=bundle, clock=clock).dependencies()
    except PermissionError:
        raise PermissionError(_COMPOSITION_UNAVAILABLE) from None
    except Exception:
        raise PermissionError(_COMPOSITION_UNAVAILABLE) from None


__all__: tuple[str, ...] = ()
