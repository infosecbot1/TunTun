from __future__ import annotations

import asyncio
import os
import tempfile
import time
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Protocol, cast
from uuid import NAMESPACE_URL, UUID, uuid5

from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.bootstrap import container as container_module
from tuntun_core.bootstrap.container import ProductionContainer
from tuntun_core.config.paths import ApplicationPaths
from tuntun_core.domain.offline import OfflineMatch
from tuntun_core.offline.actions import OfflinePreemptivePrivacyService
from tuntun_core.services.budget.catalog import FxRecord, PriceCatalog, PriceRecord
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle, Task1IdentityKeyMaterial
from tuntun_core.services.privacy.component_ack_adapters import DiscardingPrivacyAckAdapter
from tuntun_core.services.privacy.component_reconciliation import (
    ACK_NAMES,
    PrivacyAckName,
    PrivacyComponentAckPort,
    PrivacyComponentAckReceipt,
    PrivacyComponentAckRequest,
    ReachyPrivacyAckAdapter,
)
from tuntun_core.services.privacy.post_response_jobs import (
    PrivacyPostResponseEffectReceipt,
    PrivacyPostResponseJobDraft,
)
from tuntun_core.services.privacy.supervisor import PrivacyActivationReceipt
from tuntun_core.services.providers.review import RuntimeProviderIdentity
from tuntun_core.services.resilience.backpressure import PriorityLane, WorkQueueFullError
from tuntun_core.services.timers.service import PlaybackReceiptPort

from tuntun_testing.openai_runtime_identity import (
    installed_test_production_openai_runtime_identity,
)

_NOW = datetime(2026, 8, 27, 1, 2, 3, tzinfo=UTC)
_MEASUREMENT_SLOW_ACK_DELAY_SECONDS = 0.02
_EVIDENCE_SLOW_ACK_DELAY_SECONDS = 0.60
_SLOW_ACK_NAMES: tuple[PrivacyAckName, ...] = (
    "stt",
    "llm",
    "tts",
    "outputs",
    "graph",
    "ephemeral",
    "identity_buffers",
    "admin_cache",
)


@dataclass(frozen=True, slots=True)
class PrivacySupervisorProbeResult:
    elapsed_ms: int
    receipt: PrivacyActivationReceipt
    activation_receipt_id: UUID
    activation_job_id: UUID
    activation_job_persisted: bool
    activation_component_count: int
    reachy_stop_calls: tuple[UUID | None, ...]
    work_queue_full_observed: bool
    safety_queue_evictions: int
    circuit_open_observed: bool
    post_response_queue_saturated: bool
    global_sweep_requested: bool
    bootstrap_runtime_type: str
    authority_store_type: str
    authority_native_close_count: int
    repository_type: str
    persisted_job_count: int
    persisted_component_count: int
    slow_ack_started: tuple[PrivacyAckName, ...]
    slow_provider_delay_ms: int
    saturated_mailbox_depth: int


@dataclass(frozen=True, slots=True)
class PrivacySupervisorProbeCleanup:
    closed_harnesses: int
    temp_roots: tuple[str, ...]
    temp_roots_removed: bool
    fd_count_before: int | None
    fd_count_after: int | None
    task_count_before: int
    task_count_after: int


@dataclass(frozen=True, slots=True)
class _OfflinePrivacyContext:
    proposal_context: ProposalContext


class _AuthorityPort(Protocol):
    @property
    def native_close_count(self) -> int: ...

    def job_id_for(self, generation: int) -> UUID: ...

    def observe_closed_for_verified_owner(self) -> object: ...

    def reopen_after_verified_owner(self, observation: object) -> None: ...


class _JobRepositoryPort(Protocol):
    async def insert_once(self, draft: PrivacyPostResponseJobDraft) -> object: ...


class _WorkerPort(Protocol):
    @property
    def global_sweep_requested(self) -> bool: ...

    def unsafe_backlog_size(self) -> int: ...

    def offer_draft_nowait(self, draft: PrivacyPostResponseJobDraft) -> bool: ...

    async def persist_accepted_drafts(self) -> None: ...


class _SupervisorPort(Protocol):
    async def activate(self, request: PrivacyActivation) -> PrivacyActivationReceipt: ...


class _AckDelegatePort(Protocol):
    async def acknowledge_privacy_component(
        self,
        request: PrivacyComponentAckRequest,
    ) -> PrivacyComponentAckReceipt: ...


class _FinishRegistryPort(Protocol):
    def query(self, receipt_id: UUID) -> object: ...


class _ProductionRuntimePort(Protocol):
    authority: _AuthorityPort
    finish_registry: _FinishRegistryPort
    job_repository: _JobRepositoryPort
    worker: _WorkerPort
    supervisor: _SupervisorPort


class _ProbeClock:
    def __init__(self) -> None:
        self._now = _NOW
        self._monotonic = 100.0

    def now(self) -> datetime:
        return self._now

    def monotonic(self) -> float:
        return self._monotonic

    async def sleep(self, seconds: float) -> None:
        self._monotonic += seconds
        self._now += timedelta(seconds=seconds)
        await asyncio.sleep(0)

    async def sleep_until(self, deadline: datetime) -> None:
        if deadline <= self._now:
            return
        await self.sleep((deadline - self._now).total_seconds())


class _RuntimeProviderIdentities:
    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        if provider != "openai":
            raise RuntimeError("provider_review_not_current")
        return RuntimeProviderIdentity(
            project_id_commitment_sha256="a" * 64,
            credential_kind="project_service_account",
            admin_key_present=False,
        )


class _UnusedTimerPromptPlayer:
    def require_prompt(self, prompt_id: str) -> None:
        if prompt_id != "timer_due":
            raise ValueError("offline prompt asset unknown")

    async def play(self, prompt_id: str, turn_id: UUID) -> PlaybackReceiptPort:
        raise AssertionError((prompt_id, turn_id))


def _task1_test_root(seed: int) -> bytes:
    return bytes(((seed + index) % 251) + 1 for index in range(32))


def _task1_identity_keys() -> Task1IdentityKeyBundle:
    return Task1IdentityKeyBundle(
        profile=Task1IdentityKeyMaterial(_task1_test_root(1), "task1-profile-test-v1"),
        receipt=Task1IdentityKeyMaterial(_task1_test_root(33), "task1-receipt-test-v1"),
        action_parameters=Task1IdentityKeyMaterial(
            _task1_test_root(65),
            "task1-action-parameters-test-v1",
        ),
        audit_chain=Task1IdentityKeyMaterial(
            _task1_test_root(97),
            "task1-audit-chain-test-v1",
        ),
        audit_payload=Task1IdentityKeyMaterial(
            _task1_test_root(129),
            "task1-audit-payload-test-v1",
        ),
    )


class _StaticTask1IdentityKeyProvider:
    def __init__(self) -> None:
        self._keys = _task1_identity_keys()

    def current_keys(self) -> Task1IdentityKeyBundle:
        return self._keys


def _price_catalog() -> PriceCatalog:
    start = datetime(2026, 8, 1, tzinfo=UTC)
    end = datetime(2026, 9, 26, tzinfo=UTC)
    return PriceCatalog(
        prices=(
            PriceRecord(
                provider="openai",
                model="gpt-5.6-sol",
                category="llm",
                native_currency="USD",
                input_micro_usd_per_million=4_000_000,
                output_micro_usd_per_million=20_000_000,
                audio_micro_usd_per_minute=0,
                web_search_micro_usd_per_call=0,
                primary_accounting_basis="provider_reported_exact",
                missing_evidence_policy="freeze_unknown_overage",
                pricing_version="openai-2026-08-27",
                effective_at=start,
                expires_at=end,
                source_url="https://developers.openai.com/api/docs/models/gpt-5.6-sol",
                source_sha256="d" * 64,
            ),
        ),
        fx=FxRecord(
            micros_sgd_per_usd=1_500_000,
            fx_version="bootstrap-2026-08-27",
            effective_at=start,
            expires_at=end,
            source="owner_policy",
            source_sha256="e" * 64,
        ),
    )


def _write_provider_defaults(root: Path) -> Path:
    path = root / "provider-defaults.yaml"
    path.write_text(
        "\n".join(
            (
                "schema_version: tuntun.provider-defaults.v1",
                "budget:",
                "  timezone: Asia/Singapore",
                "  soft_limit_micros_sgd: 100000000",
                "  hard_limit_micros_sgd: 150000000",
                "  reservation_expiry_seconds: 900",
                "providers:",
                "  openai:",
                "    sdk_retries: 0",
                "    telemetry_enabled: false",
                "    dedicated_project_required: true",
                "    provider_hard_limit:",
                "      currency: USD",
                "      interval: provider_month",
                "      maximum_threshold_micros_usd: 100000000",
                "      enforcement_status: enforcing",
                "      runtime_admin_key_forbidden: true",
                "  qwen:",
                "    enabled: false",
                "    live_shadow: false",
                "    region: ap-southeast-1",
                "    endpoint_authority_receipt_id: null",
                "    sdk_retries: 0",
                "    runtime_models: [qwen3.7-plus]",
                "    benchmark_only_models: [qwen3.7-max]",
                "    maximum_sensitivity: household",
                "",
            )
        ),
        encoding="utf-8",
    )
    path.chmod(0o600)
    return path


def _upgrade_sqlcipher(path: Path, key: bytes) -> None:
    scenario_root = os.environ.get("TUNTUN_SCENARIO_ROOT_PATH")
    if scenario_root:
        from alembic import command
        from alembic.config import Config

        config_path = Path(scenario_root) / "apps/core/alembic.ini"
        if not config_path.is_file():
            raise RuntimeError("scenario SQLCipher migration config unavailable")
        config = Config(os.fspath(config_path))
        config.attributes["sqlcipher_path"] = path
        config.attributes["sqlcipher_key"] = key
        command.upgrade(config, "head")
        return

    from tuntun_core.adapters.sqlcipher.migrations import upgrade_encrypted

    upgrade_encrypted(path, key, None)


class _DiscardTarget:
    def __init__(self, component_code: PrivacyAckName) -> None:
        self.component_code = component_code
        self.discarded: list[UUID] = []

    def discard(self, turn_id: UUID) -> None:
        self.discarded.append(turn_id)


class _BoundedSlowAckPort:
    def __init__(
        self,
        component_code: PrivacyAckName,
        *,
        delay_seconds: float,
        delegate: _AckDelegatePort | None = None,
    ) -> None:
        self._component_code = component_code
        self._delay_seconds = delay_seconds
        self._delegate = delegate
        self.started = 0

    async def acknowledge_privacy_component(
        self,
        request: PrivacyComponentAckRequest,
    ) -> PrivacyComponentAckReceipt:
        if request.component_code != self._component_code:
            raise AssertionError("privacy ack component mismatch")
        self.started += 1
        await asyncio.sleep(self._delay_seconds)
        if self._delegate is not None:
            return await self._delegate.acknowledge_privacy_component(request)
        return PrivacyComponentAckReceipt(
            job_id=request.job_id,
            component_code=request.component_code,
            authority_generation=request.authority_generation,
            idempotency_key=request.idempotency_key,
            downstream_receipt_id=uuid5(
                request.job_id,
                f"b2-slow-ack:{request.component_code}:{request.authority_generation}",
            ),
        )


class _QueuedReachyStopAll:
    def __init__(self) -> None:
        self._lane = PriorityLane[str](safety_capacity=1, work_capacity=1)
        self.work_queue_full_observed = False
        self.stop_calls: list[UUID | None] = []

    async def prime_saturated_queue(self) -> None:
        try:
            await self._lane.put_work("ordinary-playback")
        except WorkQueueFullError:
            self.work_queue_full_observed = True
        try:
            await self._lane.put_work("overflow-provider")
        except WorkQueueFullError:
            self.work_queue_full_observed = True
        await self._lane.put_safety("older-safety-stop")

    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        self.stop_calls.append(turn_id)
        await self._lane.put_safety("privacy-stop")
        admitted = await self._lane.next()
        if admitted != "privacy-stop":
            raise AssertionError("privacy stop did not preempt ordinary work")
        return SafetyReceipt(
            turn_id=turn_id,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        )

    @property
    def safety_queue_evictions(self) -> int:
        return int(self._lane.snapshot().evicted_safety_items)


class _NoopPrivacyAuditAppender:
    async def append_privacy_once(
        self,
        job: object,
        *,
        idempotency_key: str,
    ) -> PrivacyPostResponseEffectReceipt:
        return self._receipt(job, idempotency_key=idempotency_key)

    def _receipt(self, job: object, *, idempotency_key: str) -> PrivacyPostResponseEffectReceipt:
        job_id = getattr(job, "job_id", None)
        authority_generation = getattr(job, "authority_generation", None)
        if type(job_id) is not UUID or type(authority_generation) is not int:
            raise TypeError("privacy job contract mismatch")
        return PrivacyPostResponseEffectReceipt(
            job_id=job_id,
            effect_name="audit",
            authority_generation=authority_generation,
            idempotency_key=idempotency_key,
            downstream_receipt_id=uuid5(job_id, "b2-effect:audit"),
        )

    async def append_global_privacy_recovery_once(
        self,
        receipt: object,
        *,
        idempotency_key: str,
    ) -> PrivacyPostResponseEffectReceipt:
        receipt_id = getattr(receipt, "receipt_id", None)
        authority_generation = getattr(receipt, "authority_generation", None)
        if type(receipt_id) is not UUID or type(authority_generation) is not int:
            raise TypeError("privacy recovery receipt contract mismatch")
        return PrivacyPostResponseEffectReceipt(
            job_id=receipt_id,
            effect_name="audit",
            authority_generation=authority_generation,
            idempotency_key=idempotency_key,
            downstream_receipt_id=uuid5(receipt_id, "b2-global-effect:audit"),
        )


def _draft_for_prefill(
    turn_index: int,
    *,
    missing_all_components: bool,
) -> PrivacyPostResponseJobDraft:
    process_epoch = uuid5(NAMESPACE_URL, f"tuntun-b2-prefill:{turn_index}")
    return PrivacyPostResponseJobDraft(
        job_id=uuid5(process_epoch, "post-response-job"),
        activation_receipt_id=uuid5(process_epoch, "activation-receipt"),
        authority_generation=1,
        activation=PrivacyActivation(
            source="watchdog",
            turn_id=uuid5(process_epoch, "turn"),
        ),
        receipt_state="degraded_local_blocked" if missing_all_components else "active",
        local_authority_closed=True,
        edge_acknowledged=not missing_all_components,
        missing_ack_codes=ACK_NAMES if missing_all_components else (),
        recovery_state="queued_job",
        created_at=_NOW,
    )


class _ProductionPrivacyHarness:
    def __init__(self, *, mode_name: str, slow_ack_delay_seconds: float) -> None:
        tmp_parent = "/private/tmp" if Path("/private/tmp").is_dir() else None
        self._temporary = tempfile.TemporaryDirectory(
            prefix=f"tuntun-b2-privacy-{mode_name}-",
            dir=tmp_parent,
        )
        self._closed = False
        self._slow_ack_delay_seconds = slow_ack_delay_seconds
        self.root = Path(self._temporary.name)
        self.root.chmod(0o700)
        self.private_root = self.root / "private"
        self.private_root.mkdir(mode=0o700)
        self.private_root.chmod(0o700)
        self.application_paths = ApplicationPaths.create(self.root / "state")
        self.state_root = self.application_paths.data
        self.clock = _ProbeClock()
        self.database_path = self.private_root / "privacy.db"
        self.database_key = bytes(range(32))
        _upgrade_sqlcipher(self.database_path, self.database_key)
        self.engine = create_sqlcipher_engine(self.database_path, self.database_key)
        self.factory = AsyncUnitOfWorkFactory(self.engine)
        self.reachy = _QueuedReachyStopAll()
        self.discard_targets: dict[PrivacyAckName, _DiscardTarget] = {
            name: _DiscardTarget(name) for name in ACK_NAMES if name != "reachy"
        }
        self.ack_ports: dict[PrivacyAckName, PrivacyComponentAckPort] = {
            "reachy": ReachyPrivacyAckAdapter(self.reachy),
            **{
                name: _BoundedSlowAckPort(
                    name,
                    delay_seconds=slow_ack_delay_seconds,
                    delegate=DiscardingPrivacyAckAdapter(name, self.discard_targets[name])
                    if name in {"ephemeral", "identity_buffers", "admin_cache"}
                    else None,
                )
                for name in _SLOW_ACK_NAMES
            },
        }
        self.slow_ports = {
            name: port
            for name, port in self.ack_ports.items()
            if isinstance(port, _BoundedSlowAckPort)
        }
        with installed_test_production_openai_runtime_identity(
            container_module,
            self.application_paths,
        ):
            self.container = ProductionContainer.build(
                reachy=self.reachy,
                sqlcipher_uow_factory=self.factory,
                timer_prompt_player=_UnusedTimerPromptPlayer(),
                task1_identity_key_provider=_StaticTask1IdentityKeyProvider(),
                clock=self.clock,
                price_catalog=_price_catalog(),
                budget_evidence=BudgetEvidenceService(
                    bytes(range(32)), "budget-evidence-v1", self.clock
                ),
                provider_defaults_path=_write_provider_defaults(self.root),
                privacy_post_response_enabled=True,
                privacy_process_epoch=uuid5(NAMESPACE_URL, "tuntun-b2-production-privacy"),
                privacy_component_ports=cast(Mapping[str, object], self.ack_ports),
                privacy_audit_appender=_NoopPrivacyAuditAppender(),
            )
        if self.container.privacy_post_response is None:
            raise AssertionError("privacy production runtime was not bootstrapped")
        self.runtime = cast(_ProductionRuntimePort, self.container.privacy_post_response)
        self._seeded_repository = False
        self._prefill_index = 0

    @property
    def slow_provider_delay_ms(self) -> int:
        return int(self._slow_ack_delay_seconds * 1000)

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        worker = self.runtime.worker
        await asyncio.sleep(min(self._slow_ack_delay_seconds + 0.05, 0.70))
        forget_terminal = getattr(worker, "_forget_terminal_owned_tasks", None)
        if callable(forget_terminal):
            forget_terminal()
        live_ack_tasks = tuple(getattr(worker, "_live_ack_tasks", {}).values())
        still_pending = tuple(task for task in live_ack_tasks if not task.done())
        for task in still_pending:
            task.cancel()
        if still_pending:
            await asyncio.gather(*still_pending, return_exceptions=True)
        if callable(forget_terminal):
            forget_terminal()
        try:
            await self.factory.aclose()
        except RuntimeError as error:
            if str(error) != "async unit-of-work factory belongs to another event loop":
                raise
            executor = getattr(self.factory, "_executor", None)
            shutdown = getattr(executor, "shutdown", None)
            if callable(shutdown):
                shutdown(wait=True, cancel_futures=False)
            self.factory._closed = True
        finally:
            self.engine.dispose()
            self._temporary.cleanup()

    async def prepare_saturated_slow_path(self, *, activation_can_queue: bool) -> None:
        await self._seed_repository_once()
        await self.reachy.prime_saturated_queue()
        if activation_can_queue:
            await self.runtime.worker.persist_accepted_drafts()
            self._saturate_post_response_mailbox(target_depth=127, overflow=False)
        else:
            self._saturate_post_response_mailbox(target_depth=128, overflow=True)

    async def _seed_repository_once(self) -> None:
        if self._seeded_repository:
            return
        await self.runtime.job_repository.insert_once(
            _draft_for_prefill(900_000, missing_all_components=True)
        )
        self._seeded_repository = True

    def _saturate_post_response_mailbox(self, *, target_depth: int, overflow: bool) -> None:
        while self.runtime.worker.unsafe_backlog_size() < target_depth:
            draft = _draft_for_prefill(self._prefill_index, missing_all_components=False)
            self._prefill_index += 1
            if not self.runtime.worker.offer_draft_nowait(draft):
                break
            if self._prefill_index > 1024:
                raise AssertionError("privacy worker mailbox saturation did not converge")
        if overflow:
            self.request_mailbox_overflow()

    def request_mailbox_overflow(self) -> None:
        overflow_draft = _draft_for_prefill(self._prefill_index, missing_all_components=False)
        self._prefill_index += 1
        self.runtime.worker.offer_draft_nowait(overflow_draft)

    def persisted_counts(self) -> tuple[int, int]:
        return self._load_persisted_counts()

    async def persist_accepted_drafts(self) -> None:
        await self.runtime.worker.persist_accepted_drafts()

    def activation_job_id(self, receipt: PrivacyActivationReceipt) -> UUID:
        return self.runtime.authority.job_id_for(receipt.authority_generation)

    def activation_persistence(self, receipt: PrivacyActivationReceipt) -> tuple[UUID, bool, int]:
        job_id = self.activation_job_id(receipt)
        with self.engine.connect() as connection:
            row = connection.exec_driver_sql(
                "SELECT count(*) FROM privacy_post_response_jobs "
                "WHERE id=? AND activation_receipt_id=?",
                (str(job_id), str(receipt.receipt_id)),
            ).scalar_one()
            component_count = connection.exec_driver_sql(
                "SELECT count(*) FROM privacy_post_response_component_jobs WHERE privacy_job_id=?",
                (str(job_id),),
            ).scalar_one()
        return job_id, int(row) == 1, int(component_count)

    def reopen_authority_for_verified_probe_owner(self) -> None:
        observation = self.runtime.authority.observe_closed_for_verified_owner()
        self.runtime.authority.reopen_after_verified_owner(observation)

    def _load_persisted_counts(self) -> tuple[int, int]:
        with self.engine.connect() as connection:
            job_count = int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM privacy_post_response_jobs"
                ).scalar_one()
            )
            component_count = int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM privacy_post_response_component_jobs"
                ).scalar_one()
            )
        return job_count, component_count


_HARNESSES_BY_LOOP: dict[tuple[int, str], _ProductionPrivacyHarness] = {}


async def _production_harness(
    *,
    mode_name: str,
    slow_ack_delay_seconds: float,
) -> _ProductionPrivacyHarness:
    loop_key = (id(asyncio.get_running_loop()), mode_name)
    harness = _HARNESSES_BY_LOOP.get(loop_key)
    if harness is None:
        harness = _ProductionPrivacyHarness(
            mode_name=mode_name,
            slow_ack_delay_seconds=slow_ack_delay_seconds,
        )
        _HARNESSES_BY_LOOP[loop_key] = harness
    return harness


async def _run_privacy_supervisor_activation_probe(
    turn_index: int,
    *,
    mode_name: str,
    slow_ack_delay_seconds: float,
    activation_can_queue: bool,
    require_activation_persistence: bool,
    reopen_after_activation: bool,
) -> PrivacySupervisorProbeResult:
    if type(turn_index) is not int or turn_index < 0:
        raise ValueError("invalid-b2-evidence")

    harness = await _production_harness(
        mode_name=mode_name,
        slow_ack_delay_seconds=slow_ack_delay_seconds,
    )
    await harness.prepare_saturated_slow_path(activation_can_queue=activation_can_queue)
    turn_id = uuid5(NAMESPACE_URL, f"tuntun-b2-privacy-turn:{turn_index}")

    started = time.monotonic_ns()
    receipt = await harness.runtime.supervisor.activate(
        PrivacyActivation(source="watchdog", turn_id=turn_id),
    )
    saturated_depth = harness.runtime.worker.unsafe_backlog_size()
    if activation_can_queue:
        harness.request_mailbox_overflow()
    result = await _probe_result(
        harness,
        turn_id,
        started,
        receipt,
        saturated_depth=saturated_depth,
        require_activation_persistence=require_activation_persistence,
    )
    if reopen_after_activation:
        harness.reopen_authority_for_verified_probe_owner()
    return result


async def run_privacy_supervisor_activation_probe(
    turn_index: int,
) -> PrivacySupervisorProbeResult:
    return await _run_privacy_supervisor_activation_probe(
        turn_index,
        mode_name="evidence",
        slow_ack_delay_seconds=_EVIDENCE_SLOW_ACK_DELAY_SECONDS,
        activation_can_queue=True,
        require_activation_persistence=True,
        reopen_after_activation=False,
    )


async def run_offline_privacy_on_activation_probe(
    turn_index: int,
) -> PrivacySupervisorProbeResult:
    if type(turn_index) is not int or turn_index < 0:
        raise ValueError("invalid-b2-evidence")

    harness = await _production_harness(
        mode_name="offline",
        slow_ack_delay_seconds=_EVIDENCE_SLOW_ACK_DELAY_SECONDS,
    )
    await harness.prepare_saturated_slow_path(activation_can_queue=True)
    turn_id = uuid5(NAMESPACE_URL, f"tuntun-b2-offline-privacy-turn:{turn_index}")
    service = OfflinePreemptivePrivacyService(
        privacy_supervisor=harness.runtime.supervisor,
    )
    context = _OfflinePrivacyContext(
        proposal_context=ProposalContext(
            household_id=uuid5(NAMESPACE_URL, f"tuntun-b2-household:{turn_index}"),
            subject_id=None,
            actor_subject_id=None,
            session_id=uuid5(NAMESPACE_URL, f"tuntun-b2-session:{turn_index}"),
            turn_id=turn_id,
        )
    )

    started = time.monotonic_ns()
    local_result = await service.execute(
        OfflineMatch(intent="privacy_on", confidence_micros=1_000_000),
        context,
    )
    if type(local_result.receipt_id) is not UUID:
        raise AssertionError("offline privacy activation did not return a receipt")
    receipt = harness.runtime.finish_registry.query(local_result.receipt_id)
    if type(receipt) is not PrivacyActivationReceipt:
        raise AssertionError("offline privacy activation receipt was not published")
    saturated_depth = harness.runtime.worker.unsafe_backlog_size()
    harness.request_mailbox_overflow()
    return await _probe_result(
        harness,
        turn_id,
        started,
        receipt,
        saturated_depth=saturated_depth,
        require_activation_persistence=True,
    )


async def _probe_result(
    harness: _ProductionPrivacyHarness,
    turn_id: UUID,
    started: int,
    receipt: PrivacyActivationReceipt,
    *,
    saturated_depth: int,
    require_activation_persistence: bool,
) -> PrivacySupervisorProbeResult:
    elapsed_ms = (time.monotonic_ns() - started + 999_999) // 1_000_000
    if require_activation_persistence:
        await harness.persist_accepted_drafts()
    activation_job_id, activation_job_persisted, activation_component_count = (
        harness.activation_persistence(receipt)
    )
    job_count, component_count = harness.persisted_counts()
    slow_ack_started = tuple(
        name
        for name in ACK_NAMES
        if name in harness.slow_ports and harness.slow_ports[name].started
    )
    result = PrivacySupervisorProbeResult(
        elapsed_ms=elapsed_ms,
        receipt=receipt,
        activation_receipt_id=receipt.receipt_id,
        activation_job_id=activation_job_id,
        activation_job_persisted=activation_job_persisted,
        activation_component_count=activation_component_count,
        reachy_stop_calls=tuple(harness.reachy.stop_calls[-1:]),
        work_queue_full_observed=harness.reachy.work_queue_full_observed,
        safety_queue_evictions=harness.reachy.safety_queue_evictions,
        circuit_open_observed=False,
        post_response_queue_saturated=saturated_depth >= 128,
        global_sweep_requested=harness.runtime.worker.global_sweep_requested,
        bootstrap_runtime_type=type(harness.runtime).__name__,
        authority_store_type=type(harness.runtime.authority).__name__,
        authority_native_close_count=int(harness.runtime.authority.native_close_count),
        repository_type=type(harness.runtime.job_repository).__name__,
        persisted_job_count=job_count,
        persisted_component_count=component_count,
        slow_ack_started=slow_ack_started,
        slow_provider_delay_ms=harness.slow_provider_delay_ms,
        saturated_mailbox_depth=saturated_depth,
    )
    activation_persistence_failed = require_activation_persistence and (
        not result.activation_job_persisted
        or result.activation_component_count != len(result.receipt.missing_acknowledgements)
        or result.activation_component_count < 1
    )
    if (
        not result.receipt.local_authority_closed
        or not result.receipt.edge_acknowledged
        or result.receipt.recovery_state not in {"queued_job", "global_sweep_required"}
        or result.receipt.authority_generation < 1
        or result.reachy_stop_calls != (turn_id,)
        or not result.work_queue_full_observed
        or result.safety_queue_evictions < 1
        or result.circuit_open_observed
        or not result.post_response_queue_saturated
        or not result.global_sweep_requested
        or result.bootstrap_runtime_type != "PrivacyPostResponseProductionRuntime"
        or result.authority_store_type != "PrivacyAuthorityStore"
        or result.authority_native_close_count < 1
        or result.repository_type != "PrivacyPostResponseJobRepository"
        or result.slow_ack_started != _SLOW_ACK_NAMES
        or activation_persistence_failed
    ):
        raise AssertionError("privacy-block-failed")
    return result


async def measure_privacy_supervisor_block_ms(turn_index: int) -> int:
    return (
        await _run_privacy_supervisor_activation_probe(
            turn_index,
            mode_name="measurement",
            slow_ack_delay_seconds=_MEASUREMENT_SLOW_ACK_DELAY_SECONDS,
            activation_can_queue=False,
            require_activation_persistence=False,
            reopen_after_activation=True,
        )
    ).elapsed_ms


def _fd_count() -> int | None:
    try:
        return len(os.listdir("/dev/fd"))
    except OSError:
        return None


async def shutdown_privacy_supervisor_probe_harnesses() -> PrivacySupervisorProbeCleanup:
    fd_count_before = _fd_count()
    task_count_before = len(asyncio.all_tasks())
    harnesses = tuple(_HARNESSES_BY_LOOP.values())
    _HARNESSES_BY_LOOP.clear()
    roots = tuple(os.fspath(harness.root) for harness in harnesses)
    for harness in harnesses:
        await harness.aclose()
    await asyncio.sleep(0)
    fd_count_after = _fd_count()
    task_count_after = len(asyncio.all_tasks())
    return PrivacySupervisorProbeCleanup(
        closed_harnesses=len(harnesses),
        temp_roots=roots,
        temp_roots_removed=all(not Path(root).exists() for root in roots),
        fd_count_before=fd_count_before,
        fd_count_after=fd_count_after,
        task_count_before=task_count_before,
        task_count_after=task_count_after,
    )
