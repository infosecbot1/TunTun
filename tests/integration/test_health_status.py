from __future__ import annotations

import asyncio
import gc
import json
from dataclasses import asdict
from datetime import UTC, datetime, timedelta

import pytest
from tuntun_core.services.health import (
    ComponentHealthProbe,
    ComponentHealthSnapshot,
    HealthService,
)
from tuntun_core.services.runtime_status import RuntimeStatusService
from tuntun_core.workers.privacy_post_response_worker import PrivacyPostResponseHealthSnapshot

NOW = datetime(2026, 8, 29, 4, 5, 6, tzinfo=UTC)
SENTINELS = (
    "raw child private text",
    "memory_id_123",
    "hunter2",
    "sk-live-provider-secret",
    "biometric-vector-9",
    "TRANSCRIPT: please remember my address",
)


def _render(value: object) -> str:
    return json.dumps(asdict(value), default=str, sort_keys=True)


class _Clock:
    def __init__(self, now: datetime = NOW) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


class _Probe(ComponentHealthProbe):
    def __init__(
        self,
        *,
        family: str,
        component: str,
        dependency: str,
        status: str,
        version: str = "phase1-v1",
        failure_consequence: str = "capability_degraded",
        evidence_at: datetime = NOW,
        reason_codes: tuple[str, ...] = (),
    ) -> None:
        self._snapshot = ComponentHealthSnapshot(
            family=family,
            component=component,
            dependency=dependency,
            status=status,
            evidence_at=evidence_at,
            version=version,
            failure_consequence=failure_consequence,
            reason_codes=reason_codes,
        )

    async def snapshot(self) -> ComponentHealthSnapshot:
        return self._snapshot


class _LeakyProbe(ComponentHealthProbe):
    async def snapshot(self) -> ComponentHealthSnapshot:
        return ComponentHealthSnapshot(
            family="conversation",
            component="stt_llm_tts_qwen",
            dependency="cloud_reasoning",
            status="healthy",
            evidence_at=NOW,
            version="raw child private text",
            failure_consequence="capability_degraded",
            reason_codes=("memory_id_123",),
        )


class _SafeLookingSecretProbe(ComponentHealthProbe):
    async def snapshot(self) -> ComponentHealthSnapshot:
        return ComponentHealthSnapshot(
            family="conversation",
            component="edge_daemon",
            dependency="reachy_edge_daemon",
            status="healthy",
            evidence_at=NOW,
            version="phase1-v1",
            failure_consequence="voice_turns_unavailable",
            reason_codes=("hunter2",),
        )


class _HangingProbe(ComponentHealthProbe):
    component = "edge_daemon"

    async def snapshot(self) -> ComponentHealthSnapshot:
        await asyncio.sleep(60)
        raise AssertionError("unreachable")


class _CancellationResistantProbe(ComponentHealthProbe):
    component = "edge_daemon"

    def __init__(self) -> None:
        self.calls = 0
        self.cancelled = 0

    async def snapshot(self) -> ComponentHealthSnapshot:
        self.calls += 1
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            self.cancelled += 1
            await asyncio.sleep(0.05)
            return ComponentHealthSnapshot(
                family="conversation",
                component="edge_daemon",
                dependency="reachy_edge_daemon",
                status="healthy",
                evidence_at=NOW,
                version="phase1-v1",
                failure_consequence="voice_turns_unavailable",
                reason_codes=(),
            )
        raise AssertionError("unreachable")


class _LateFailingProbe(ComponentHealthProbe):
    component = "edge_daemon"

    def __init__(self) -> None:
        self.calls = 0

    async def snapshot(self) -> ComponentHealthSnapshot:
        self.calls += 1
        await asyncio.sleep(0.02)
        raise RuntimeError("late_probe_private_token_hunter2")


class _LateSuccessfulProbe(ComponentHealthProbe):
    component = "edge_daemon"

    def __init__(self) -> None:
        self.calls = 0

    async def snapshot(self) -> ComponentHealthSnapshot:
        self.calls += 1
        await asyncio.sleep(0.02)
        return ComponentHealthSnapshot(
            family="conversation",
            component="edge_daemon",
            dependency="reachy_edge_daemon",
            status="healthy",
            evidence_at=NOW,
            version="phase1-v1",
            failure_consequence="voice_turns_unavailable",
            reason_codes=(),
        )


class _CancelledProbe(ComponentHealthProbe):
    async def snapshot(self) -> ComponentHealthSnapshot:
        raise asyncio.CancelledError


class _FailingProbe(ComponentHealthProbe):
    async def snapshot(self) -> ComponentHealthSnapshot:
        raise RuntimeError("raw child private text in upstream stack")


def _component_snapshot(
    *,
    component: object = "edge_daemon",
    status: object = "healthy",
    version: object = "phase1-v1",
    reason_codes: object = (),
) -> ComponentHealthSnapshot:
    return ComponentHealthSnapshot(
        family="conversation",
        component=component,  # type: ignore[arg-type]
        dependency="reachy_edge_daemon",
        status=status,  # type: ignore[arg-type]
        evidence_at=NOW,
        version=version,  # type: ignore[arg-type]
        failure_consequence="voice_turns_unavailable",
        reason_codes=reason_codes,  # type: ignore[arg-type]
    )


class _ExactSnapshotProbe(ComponentHealthProbe):
    def __init__(self, snapshot: ComponentHealthSnapshot) -> None:
        self._snapshot = snapshot

    async def snapshot(self) -> ComponentHealthSnapshot:
        return self._snapshot


async def _never_finishing_snapshot() -> ComponentHealthSnapshot:
    await asyncio.sleep(60)
    raise AssertionError("unreachable")


class _SnapshotRequestProbe(ComponentHealthProbe):
    component = "edge_daemon"

    def __init__(self) -> None:
        self.snapshot_requests = 0

    def snapshot(self) -> object:
        self.snapshot_requests += 1
        return _never_finishing_snapshot()


class _NeverCompletingCreatedTask(asyncio.Future[ComponentHealthSnapshot]):
    def __init__(self) -> None:
        super().__init__()
        self.cancel_calls = 0

    def cancel(self, msg: object | None = None) -> bool:
        self.cancel_calls += 1
        return False

    def get_name(self) -> str:
        return "health-probe"


class _PrivacyHealth:
    def __init__(self, snapshot: PrivacyPostResponseHealthSnapshot) -> None:
        self._snapshot = snapshot

    def health_snapshot(self) -> PrivacyPostResponseHealthSnapshot:
        return self._snapshot


class _BadPrivacyHealth:
    def health_snapshot(self) -> PrivacyPostResponseHealthSnapshot:
        return PrivacyPostResponseHealthSnapshot(  # type: ignore[arg-type]
            backlog_size="2",
            durable_state_known="yes",
            durable_corrupt=False,
            cycle_stalled=False,
        )


class _RuntimeSignal:
    edge_listening = True
    identity_camera_active = False
    provider_egress_active = False
    privacy_state = "authority_closed"


class _BadRuntimeSignal:
    edge_listening = "true"
    identity_camera_active = 1
    provider_egress_active = object()
    privacy_state = "raw child private text"


class _MissingRuntimeSignal:
    pass


class _RaisingRuntimeSignal:
    @property
    def edge_listening(self) -> bool:
        raise RuntimeError("raw child private text")

    @property
    def identity_camera_active(self) -> bool:
        raise RuntimeError("memory_id_123")

    @property
    def provider_egress_active(self) -> bool:
        raise RuntimeError("sk-live-provider-secret")

    @property
    def privacy_state(self) -> str:
        raise RuntimeError("hunter2")


def _required_probes(
    *,
    evidence_at: datetime = NOW,
) -> tuple[_Probe, ...]:
    return (
        _Probe(
            family="conversation",
            component="edge_daemon",
            dependency="reachy_edge_daemon",
            status="healthy",
            evidence_at=evidence_at,
        ),
        _Probe(
            family="security_recovery",
            component="db_keys_migrations_audit",
            dependency="sqlcipher_audit_chain",
            status="healthy",
            evidence_at=evidence_at,
        ),
        _Probe(
            family="policy_identity_memory",
            component="models_wake_identity",
            dependency="wake_identity_models",
            status="healthy",
            evidence_at=evidence_at,
        ),
        _Probe(
            family="conversation",
            component="stt_llm_tts_qwen",
            dependency="cloud_reasoning_gate",
            status="degraded",
            evidence_at=evidence_at,
            reason_codes=("qwen_gate_not_current",),
        ),
        _Probe(
            family="security_recovery",
            component="queues_disk",
            dependency="queue_and_disk_capacity",
            status="healthy",
            evidence_at=evidence_at,
        ),
        _Probe(
            family="security_recovery",
            component="backup",
            dependency="backup_service",
            status="healthy",
            evidence_at=evidence_at,
        ),
        _Probe(
            family="security_recovery",
            component="scheduler",
            dependency="maintenance_scheduler",
            status="healthy",
            evidence_at=evidence_at,
        ),
        _Probe(
            family="security_recovery",
            component="cost_budget",
            dependency="budget_ledger",
            status="healthy",
            evidence_at=evidence_at,
        ),
    )


@pytest.mark.asyncio
async def test_health_view_groups_family_impact_and_required_dependency_evidence() -> None:
    service = HealthService(
        probes=_required_probes(),
        privacy_worker=_PrivacyHealth(
            PrivacyPostResponseHealthSnapshot(
                backlog_size=2,
                durable_state_known=True,
                durable_corrupt=False,
                cycle_stalled=False,
            )
        ),
        clock=_Clock(),
    )

    view = await service.view()

    assert view.schema_version == "tuntun.health-view.v1"
    assert view.status == "degraded"
    assert view.generated_at == NOW
    assert {component.component for component in view.components} == {
        "edge_daemon",
        "db_keys_migrations_audit",
        "models_wake_identity",
        "stt_llm_tts_qwen",
        "queues_disk",
        "privacy",
        "backup",
        "scheduler",
        "cost_budget",
    }
    assert all(component.evidence_at == NOW for component in view.components)
    assert all(component.version for component in view.components)
    assert all(component.failure_consequence for component in view.components)
    assert [impact.family for impact in view.family_impacts] == [
        "conversation",
        "policy_identity_memory",
        "home_control",
        "video_storage",
        "media_displays",
        "ai_workspace",
        "security_recovery",
    ]
    assert {impact.family: impact.status for impact in view.family_impacts}[
        "conversation"
    ] == "degraded"
    assert view.reason_codes == (
        "privacy:privacy_backlog_nonzero",
        "stt_llm_tts_qwen:qwen_gate_not_current",
    )
    rendered = _render(view)
    for sentinel in SENTINELS:
        assert sentinel not in rendered


@pytest.mark.asyncio
async def test_health_component_order_is_deterministic_even_when_probe_order_varies() -> None:
    view = await HealthService(
        probes=tuple(reversed(_required_probes())),
        privacy_worker=_PrivacyHealth(
            PrivacyPostResponseHealthSnapshot(
                backlog_size=0,
                durable_state_known=True,
                durable_corrupt=False,
                cycle_stalled=False,
            )
        ),
        clock=_Clock(),
    ).view()

    assert [component.component for component in view.components] == [
        "edge_daemon",
        "db_keys_migrations_audit",
        "models_wake_identity",
        "stt_llm_tts_qwen",
        "queues_disk",
        "privacy",
        "backup",
        "scheduler",
        "cost_budget",
    ]


@pytest.mark.asyncio
async def test_health_fails_closed_for_probe_errors_and_owned_probe_cancellation() -> None:
    service = HealthService(
        probes=(_FailingProbe(), *_required_probes()),
        privacy_worker=None,
        clock=_Clock(),
    )

    view = await service.view()

    assert view.status == "unhealthy"
    failed = next(component for component in view.components if component.component == "unknown")
    assert failed.status == "unhealthy"
    assert failed.reason_codes == ("probe_failed",)
    assert "raw child private text" not in _render(view)

    cancelled = await HealthService(
        probes=(_CancelledProbe(),),
        privacy_worker=None,
        clock=_Clock(),
    ).view()
    failed_cancelled = next(
        component for component in cancelled.components if component.component == "unknown"
    )
    assert cancelled.status == "unhealthy"
    assert failed_cancelled.reason_codes == ("probe_failed",)


@pytest.mark.asyncio
async def test_health_propagates_caller_cancellation_while_view_is_waiting() -> None:
    service = HealthService(
        probes=(_HangingProbe(), *_required_probes()[1:]),
        privacy_worker=None,
        clock=_Clock(),
        probe_timeout_seconds=5,
    )
    task = asyncio.create_task(service.view(), name="health-view-caller-cancel")
    await asyncio.sleep(0)

    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.asyncio
async def test_health_times_out_hanging_probe_without_hanging_route() -> None:
    view = await HealthService(
        probes=(_HangingProbe(), *_required_probes()[1:]),
        privacy_worker=_PrivacyHealth(
            PrivacyPostResponseHealthSnapshot(
                backlog_size=0,
                durable_state_known=True,
                durable_corrupt=False,
                cycle_stalled=False,
            )
        ),
        clock=_Clock(),
        probe_timeout_seconds=0.01,
    ).view()

    edge = next(component for component in view.components if component.component == "edge_daemon")
    assert view.status == "unhealthy"
    assert edge.status == "unhealthy"
    assert edge.reason_codes == ("probe_timeout",)


@pytest.mark.asyncio
async def test_health_timeout_is_strict_for_cancellation_resistant_probe() -> None:
    probe = _CancellationResistantProbe()
    started = asyncio.get_running_loop().time()

    first = await HealthService(
        probes=(probe, *_required_probes()[1:]),
        privacy_worker=_PrivacyHealth(
            PrivacyPostResponseHealthSnapshot(
                backlog_size=0,
                durable_state_known=True,
                durable_corrupt=False,
                cycle_stalled=False,
            )
        ),
        clock=_Clock(),
        probe_timeout_seconds=0.01,
    ).view()

    elapsed = asyncio.get_running_loop().time() - started
    edge = next(component for component in first.components if component.component == "edge_daemon")
    assert elapsed < 0.04
    assert edge.status == "unhealthy"
    assert edge.reason_codes == ("probe_timeout",)


@pytest.mark.asyncio
async def test_health_reuses_one_pending_task_for_cancellation_resistant_probe() -> None:
    probe = _CancellationResistantProbe()
    service = HealthService(
        probes=(probe, *_required_probes()[1:]),
        privacy_worker=_PrivacyHealth(
            PrivacyPostResponseHealthSnapshot(
                backlog_size=0,
                durable_state_known=True,
                durable_corrupt=False,
                cycle_stalled=False,
            )
        ),
        clock=_Clock(),
        probe_timeout_seconds=0.01,
    )

    first = await service.view()
    second = await service.view()

    assert probe.calls == 1
    assert probe.cancelled == 0
    assert next(
        component for component in first.components if component.component == "edge_daemon"
    ).reason_codes == ("probe_timeout",)
    assert next(
        component for component in second.components if component.component == "edge_daemon"
    ).reason_codes == ("probe_timeout",)


@pytest.mark.asyncio
async def test_health_observes_late_timed_out_probe_exception_without_loop_leak() -> None:
    probe = _LateFailingProbe()
    service = HealthService(
        probes=(probe, *_required_probes()[1:]),
        privacy_worker=_PrivacyHealth(
            PrivacyPostResponseHealthSnapshot(
                backlog_size=0,
                durable_state_known=True,
                durable_corrupt=False,
                cycle_stalled=False,
            )
        ),
        clock=_Clock(),
        probe_timeout_seconds=0.001,
    )
    loop = asyncio.get_running_loop()
    captured_contexts: list[object] = []
    previous_handler = loop.get_exception_handler()

    def capture_loop_exception(loop: asyncio.AbstractEventLoop, context: object) -> None:
        del loop
        captured_contexts.append(context)

    loop.set_exception_handler(capture_loop_exception)
    try:
        first = await service.view()
        edge = next(
            component for component in first.components if component.component == "edge_daemon"
        )
        assert edge.reason_codes == ("probe_timeout",)

        await asyncio.sleep(0.05)
        del service
        gc.collect()
        await asyncio.sleep(0)

        assert probe.calls == 1
        assert len(captured_contexts) == 0
    finally:
        loop.set_exception_handler(previous_handler)


@pytest.mark.asyncio
async def test_health_reuses_late_completed_probe_result_without_duplicate_probe() -> None:
    probe = _LateSuccessfulProbe()
    service = HealthService(
        probes=(probe, *_required_probes()[1:]),
        privacy_worker=_PrivacyHealth(
            PrivacyPostResponseHealthSnapshot(
                backlog_size=0,
                durable_state_known=True,
                durable_corrupt=False,
                cycle_stalled=False,
            )
        ),
        clock=_Clock(),
        probe_timeout_seconds=0.001,
    )

    first = await service.view()
    await asyncio.sleep(0.05)
    second = await service.view()

    assert probe.calls == 1
    assert next(
        component for component in first.components if component.component == "edge_daemon"
    ).reason_codes == ("probe_timeout",)
    edge = next(
        component for component in second.components if component.component == "edge_daemon"
    )
    assert edge.status == "healthy"
    assert edge.reason_codes == ()


@pytest.mark.asyncio
async def test_health_cleans_up_created_tasks_when_task_creation_fails(
    monkeypatch: pytest.MonkeyPatch,
    recwarn: pytest.WarningsRecorder,
) -> None:
    real_create_task = asyncio.create_task
    created = 0

    def fail_after_first_create(
        coro: object,
        *,
        name: str | None = None,
        context: object | None = None,
    ) -> asyncio.Task[object]:
        nonlocal created
        created += 1
        if created == 2:
            raise RuntimeError("create_task_failed")
        if context is None:
            return real_create_task(coro, name=name)  # type: ignore[arg-type]
        return real_create_task(coro, name=name, context=context)  # type: ignore[arg-type]

    monkeypatch.setattr(asyncio, "create_task", fail_after_first_create)
    before = asyncio.all_tasks()

    with pytest.raises(RuntimeError, match="create_task_failed"):
        await HealthService(
            probes=(_HangingProbe(), _HangingProbe()),
            privacy_worker=None,
            clock=_Clock(),
        ).view()

    await asyncio.sleep(0)
    gc.collect()
    await asyncio.sleep(0)
    leaked = [
        task
        for task in asyncio.all_tasks() - before
        if task.get_name() == "health-probe" and not task.done()
    ]
    unawaited = [
        warning
        for warning in recwarn
        if issubclass(warning.category, RuntimeWarning)
        and "was never awaited" in str(warning.message)
    ]
    assert leaked == []
    assert unawaited == []


@pytest.mark.asyncio
async def test_health_create_task_failure_cleanup_is_bounded_for_started_resistant_task(
    monkeypatch: pytest.MonkeyPatch,
    recwarn: pytest.WarningsRecorder,
) -> None:
    real_create_task = asyncio.create_task
    first_probe = _SnapshotRequestProbe()
    second_probe = _SnapshotRequestProbe()
    resistant = _NeverCompletingCreatedTask()
    created = 0

    def fail_after_first_create(
        coro: object,
        *,
        name: str | None = None,
        context: object | None = None,
    ) -> object:
        del name, context
        nonlocal created
        created += 1
        close = getattr(coro, "close", None)
        if created == 1:
            if close is not None:
                close()
            return resistant
        raise RuntimeError("create_task_failed")

    monkeypatch.setattr(asyncio, "create_task", fail_after_first_create)
    service = HealthService(
        probes=(first_probe, second_probe),
        privacy_worker=None,
        clock=_Clock(),
    )
    loop = asyncio.get_running_loop()
    started = loop.time()
    view_task = real_create_task(service.view(), name="health-view-under-test")

    try:
        done, _ = await asyncio.wait({view_task}, timeout=0.03)
        elapsed = loop.time() - started
        assert view_task in done
        with pytest.raises(RuntimeError, match="create_task_failed"):
            view_task.result()
        assert elapsed < 0.02
    finally:
        if not view_task.done():
            resistant.set_result(
                ComponentHealthSnapshot(
                    family="conversation",
                    component="edge_daemon",
                    dependency="reachy_edge_daemon",
                    status="healthy",
                    evidence_at=NOW,
                    version="phase1-v1",
                    failure_consequence="voice_turns_unavailable",
                    reason_codes=(),
                )
            )
            with pytest.raises(RuntimeError, match="create_task_failed"):
                await view_task

    assert resistant.cancel_calls == 1
    assert first_probe.snapshot_requests == 1
    assert second_probe.snapshot_requests == 1

    with pytest.raises(RuntimeError, match="create_task_failed"):
        await service.view()

    gc.collect()
    await asyncio.sleep(0)

    assert first_probe.snapshot_requests == 1
    assert second_probe.snapshot_requests == 2
    assert created == 3
    unawaited = [
        warning
        for warning in recwarn
        if issubclass(warning.category, RuntimeWarning)
        and "was never awaited" in str(warning.message)
    ]
    assert unawaited == []


@pytest.mark.asyncio
async def test_health_reuses_internally_cancelled_create_failure_survivor_as_probe_failed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_create_task = asyncio.create_task
    first_probe = _SnapshotRequestProbe()
    second_probe = _required_probes()[1]
    created = 0

    def fail_after_first_create(
        coro: object,
        *,
        name: str | None = None,
        context: object | None = None,
    ) -> asyncio.Task[object]:
        nonlocal created
        created += 1
        if created == 2:
            raise RuntimeError("create_task_failed")
        if context is None:
            return real_create_task(coro, name=name)  # type: ignore[arg-type]
        return real_create_task(coro, name=name, context=context)  # type: ignore[arg-type]

    monkeypatch.setattr(asyncio, "create_task", fail_after_first_create)
    service = HealthService(
        probes=(first_probe, second_probe),
        privacy_worker=None,
        clock=_Clock(),
        probe_timeout_seconds=0.001,
    )

    with pytest.raises(RuntimeError, match="create_task_failed"):
        await service.view()
    await asyncio.sleep(0)
    monkeypatch.setattr(asyncio, "create_task", real_create_task)

    view = await service.view()

    failed = next(component for component in view.components if component.component == "unknown")
    assert view.status == "unhealthy"
    assert failed.reason_codes == ("probe_failed",)
    assert first_probe.snapshot_requests == 1


@pytest.mark.asyncio
async def test_health_degrades_when_required_task25_components_are_missing_or_duplicate() -> None:
    probes = _required_probes()[:-1]
    service = HealthService(
        probes=probes,
        privacy_worker=_PrivacyHealth(
            PrivacyPostResponseHealthSnapshot(
                backlog_size=0,
                durable_state_known=True,
                durable_corrupt=False,
                cycle_stalled=False,
            )
        ),
        clock=_Clock(),
    )

    missing = await service.view()

    assert missing.status == "degraded"
    missing_cost = next(
        component for component in missing.components if component.component == "cost_budget"
    )
    assert missing_cost.status == "degraded"
    assert missing_cost.reason_codes == ("component_missing",)

    collapsed = await HealthService(
        probes=(
            *_required_probes(),
            _Probe(
                family="security_recovery",
                component="queues_disk_privacy_backup_scheduler_cost",
                dependency="ops_backlog",
                status="healthy",
            ),
        ),
        privacy_worker=_PrivacyHealth(
            PrivacyPostResponseHealthSnapshot(
                backlog_size=0,
                durable_state_known=True,
                durable_corrupt=False,
                cycle_stalled=False,
            )
        ),
        clock=_Clock(),
    ).view()
    assert collapsed.status == "unhealthy"
    assert "unknown:invalid_probe_label" in collapsed.reason_codes

    duplicate_service = HealthService(
        probes=(*_required_probes(), _required_probes()[0]),
        privacy_worker=None,
        clock=_Clock(),
    )
    duplicate = await duplicate_service.view()

    assert duplicate.status == "unhealthy"
    assert "edge_daemon:duplicate_component" in duplicate.reason_codes


@pytest.mark.asyncio
async def test_health_treats_privacy_as_mandatory_and_detects_duplicate_privacy() -> None:
    missing_privacy = await HealthService(
        probes=_required_probes(),
        privacy_worker=None,
        clock=_Clock(),
    ).view()

    privacy = next(
        component for component in missing_privacy.components if component.component == "privacy"
    )
    assert missing_privacy.status == "unhealthy"
    assert privacy.reason_codes == ("privacy_port_missing",)

    duplicate_privacy = await HealthService(
        probes=(
            *_required_probes(),
            _Probe(
                family="security_recovery",
                component="privacy",
                dependency="privacy_post_response_worker",
                status="healthy",
                failure_consequence="privacy_barrier_unresolved",
            ),
        ),
        privacy_worker=_PrivacyHealth(
            PrivacyPostResponseHealthSnapshot(
                backlog_size=0,
                durable_state_known=True,
                durable_corrupt=False,
                cycle_stalled=False,
            )
        ),
        clock=_Clock(),
    ).view()

    assert duplicate_privacy.status == "unhealthy"
    assert "privacy:duplicate_component" in duplicate_privacy.reason_codes


@pytest.mark.asyncio
async def test_health_rejects_sensitive_labels_stale_future_and_bad_times() -> None:
    leaky = await HealthService(
        probes=(_LeakyProbe(), *_required_probes()),
        privacy_worker=None,
        clock=_Clock(),
    ).view()
    assert leaky.status == "unhealthy"
    stt = next(
        component for component in leaky.components if component.component == "stt_llm_tts_qwen"
    )
    assert stt.reason_codes == ("invalid_probe_label",)
    assert "raw child private text" not in _render(leaky)
    assert "memory_id_123" not in _render(leaky)

    stale = await HealthService(
        probes=_required_probes(evidence_at=NOW - timedelta(minutes=6)),
        privacy_worker=_PrivacyHealth(
            PrivacyPostResponseHealthSnapshot(
                backlog_size=0,
                durable_state_known=True,
                durable_corrupt=False,
                cycle_stalled=False,
            )
        ),
        clock=_Clock(),
    ).view()
    assert stale.status == "degraded"
    assert all(
        component.reason_codes == ("evidence_stale",)
        for component in stale.components
        if component.component != "privacy"
    )

    future = await HealthService(
        probes=_required_probes(evidence_at=NOW + timedelta(seconds=1)),
        privacy_worker=_PrivacyHealth(
            PrivacyPostResponseHealthSnapshot(
                backlog_size=0,
                durable_state_known=True,
                durable_corrupt=False,
                cycle_stalled=False,
            )
        ),
        clock=_Clock(),
    ).view()
    assert future.status == "unhealthy"
    assert all(
        component.reason_codes == ("evidence_future",)
        for component in future.components
        if component.component != "privacy"
    )

    naive = await HealthService(
        probes=_required_probes(evidence_at=datetime(2026, 8, 29, 4, 5, 6)),
        privacy_worker=_PrivacyHealth(
            PrivacyPostResponseHealthSnapshot(
                backlog_size=0,
                durable_state_known=True,
                durable_corrupt=False,
                cycle_stalled=False,
            )
        ),
        clock=_Clock(),
    ).view()
    assert naive.status == "unhealthy"
    assert all(
        component.reason_codes == ("invalid_probe_evidence",)
        for component in naive.components
        if component.component != "privacy"
    )


@pytest.mark.asyncio
async def test_health_rejects_safe_looking_unregistered_content_tokens() -> None:
    view = await HealthService(
        probes=(_SafeLookingSecretProbe(), *_required_probes()[1:]),
        privacy_worker=_PrivacyHealth(
            PrivacyPostResponseHealthSnapshot(
                backlog_size=0,
                durable_state_known=True,
                durable_corrupt=False,
                cycle_stalled=False,
            )
        ),
        clock=_Clock(),
    ).view()

    edge = next(component for component in view.components if component.component == "edge_daemon")
    assert view.status == "unhealthy"
    assert edge.reason_codes == ("invalid_probe_label",)
    assert "hunter2" not in _render(view)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "snapshot",
    (
        _component_snapshot(component=["hunter2"]),
        _component_snapshot(status=["hunter2"]),
        _component_snapshot(version=["hunter2"]),
        _component_snapshot(reason_codes=["probe_failed"]),
        _component_snapshot(reason_codes=(["hunter2"],)),
        _component_snapshot(reason_codes=("probe_failed", ["hunter2"])),
        _component_snapshot(reason_codes=(("probe_failed",),)),
    ),
)
async def test_health_degrades_on_malformed_exact_component_snapshot_labels(
    snapshot: ComponentHealthSnapshot,
) -> None:
    view = await HealthService(
        probes=(_ExactSnapshotProbe(snapshot), *_required_probes()[1:]),
        privacy_worker=_PrivacyHealth(
            PrivacyPostResponseHealthSnapshot(
                backlog_size=0,
                durable_state_known=True,
                durable_corrupt=False,
                cycle_stalled=False,
            )
        ),
        clock=_Clock(),
    ).view()

    invalid = [
        component
        for component in view.components
        if component.reason_codes == ("invalid_probe_label",)
    ]
    assert view.status == "unhealthy"
    assert invalid
    rendered = _render(view)
    for sentinel in SENTINELS:
        assert sentinel not in rendered


@pytest.mark.asyncio
async def test_health_degrades_on_invalid_privacy_numeric_and_bool_types() -> None:
    view = await HealthService(
        probes=_required_probes(),
        privacy_worker=_BadPrivacyHealth(),
        clock=_Clock(),
    ).view()

    assert view.status == "unhealthy"
    privacy = next(component for component in view.components if component.component == "privacy")
    assert privacy.reason_codes == ("privacy_state_invalid",)


@pytest.mark.asyncio
async def test_runtime_status_uses_health_and_rejects_invalid_signal_scalars() -> None:
    health = HealthService(
        probes=_required_probes(),
        privacy_worker=_PrivacyHealth(
            PrivacyPostResponseHealthSnapshot(
                backlog_size=0,
                durable_state_known=True,
                durable_corrupt=False,
                cycle_stalled=False,
            )
        ),
        clock=_Clock(),
    )
    service = RuntimeStatusService(
        health=health,
        runtime_signal=_RuntimeSignal(),
        clock=_Clock(),
    )

    view = await service.view()

    assert view.schema_version == "tuntun.runtime-status-view.v1"
    assert view.status == "degraded"
    assert view.privacy == "authority_closed"
    assert view.microphone == "listening"
    assert view.cloud_transmission == "idle"
    assert view.component_reason_codes == ("stt_llm_tts_qwen:qwen_gate_not_current",)
    assert set(asdict(view)) == {
        "schema_version",
        "generated_at",
        "status",
        "microphone",
        "camera_processing",
        "cloud_transmission",
        "privacy",
        "component_reason_codes",
    }
    assert "raw child private text" not in _render(view)

    bad = await RuntimeStatusService(
        health=health,
        runtime_signal=_BadRuntimeSignal(),
        clock=_Clock(),
    ).view()
    assert bad.microphone == "unknown"
    assert bad.camera_processing == "unknown"
    assert bad.cloud_transmission == "unknown"
    assert bad.privacy == "authority_unknown"

    missing = await RuntimeStatusService(
        health=health,
        runtime_signal=_MissingRuntimeSignal(),
        clock=_Clock(),
    ).view()
    assert missing.microphone == "unknown"
    assert missing.camera_processing == "unknown"
    assert missing.cloud_transmission == "unknown"
    assert missing.privacy == "authority_unknown"

    raising = await RuntimeStatusService(
        health=health,
        runtime_signal=_RaisingRuntimeSignal(),
        clock=_Clock(),
    ).view()
    assert raising.microphone == "unknown"
    assert raising.camera_processing == "unknown"
    assert raising.cloud_transmission == "unknown"
    assert raising.privacy == "authority_unknown"
    assert "raw child private text" not in _render(raising)

    with pytest.raises(TypeError, match="runtime status clock"):
        await RuntimeStatusService(
            health=health,
            runtime_signal=_RuntimeSignal(),
            clock=_Clock(datetime(2026, 8, 29, 4, 5, 6)),
        ).view()
