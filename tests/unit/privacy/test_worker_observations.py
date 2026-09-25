from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID

import pytest
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.component_reconciliation import (
    ACK_NAMES,
    PrivacyComponentAckReceipt,
    PrivacyComponentAckRequest,
    PrivacyComponentReconciler,
)
from tuntun_core.services.privacy.post_response_jobs import (
    PrivacyPostResponseComponentRow,
    PrivacyPostResponseEffectReceipt,
    PrivacyPostResponseJobClaim,
    PrivacyPostResponseJobRow,
)
from tuntun_core.workers.privacy_post_response_worker import (
    PrivacyEffectBatchError,
    PrivacyPostResponseWorker,
    PrivacyRecoveryReceiptFactory,
)

NOW = datetime(2026, 9, 21, tzinfo=UTC)


class Clock:
    def now(self):
        return NOW

    def monotonic(self):
        return asyncio.get_running_loop().time()

    async def sleep(self, seconds):
        await asyncio.sleep(seconds)


class Port:
    def __init__(self):
        self.calls = []
        self.entered = asyncio.Event()
        self.release = asyncio.Event()
        self.release.set()
        self.cancelled = False

    async def acknowledge_privacy_component(self, request):
        self.calls.append(request)
        self.entered.set()
        try:
            await self.release.wait()
        except asyncio.CancelledError:
            self.cancelled = True
            raise
        return PrivacyComponentAckReceipt(
            job_id=request.job_id,
            component_code=request.component_code,
            authority_generation=request.authority_generation,
            idempotency_key=request.idempotency_key,
            downstream_receipt_id=UUID(int=900),
            reachy_safety_receipt=(
                SafetyReceipt(
                    turn_id=request.turn_id,
                    playback_stopped=True,
                    motion_stopped=True,
                    buffers_cleared=True,
                )
                if request.component_code == "reachy"
                else None
            ),
        )


class Repository:
    def __init__(self):
        self.pending_entered = asyncio.Event()
        self.pending_release = asyncio.Event()
        self.pending_release.set()
        self.marker_entered = asyncio.Event()
        self.marker_release = asyncio.Event()
        self.marker_release.set()
        self.marked = []
        self.completed = []
        self.fail_marker = False
        self.persisted = False

    async def pending_components(self, claim, now):
        self.pending_entered.set()
        await self.pending_release.wait()
        if self.persisted:
            return ()
        request = request_for(claim)
        return (
            PrivacyPostResponseComponentRow(
                request.job_id,
                request.component_code,
                request.idempotency_key,
                "pending",
                None,
                None,
                None,
            ),
        )

    async def mark_component_once(self, claim, receipt, now):
        self.marker_entered.set()
        await self.marker_release.wait()
        if self.fail_marker:
            raise RuntimeError("marker failed")
        self.marked.append(receipt)

    async def complete(self, claim, now):
        self.completed.append(claim.job.job_id)


class Boundary:
    def __init__(self, authority):
        self.authority = authority

    def require_caller_not_producing(self, task):
        pass

    def issue_scope(self, *, target, observation, deadline):
        return SimpleNamespace(target=target, observation=observation, deadline=deadline)

    def require_current(self, scope):
        if scope.observation != self.authority.state_snapshot():
            raise RuntimeError("stale scope")


class Effect:
    def __init__(self, name):
        self.name = name
        self.fail = False
        self.entered = asyncio.Event()
        self.release = asyncio.Event()
        self.release.set()
        self.calls = 0

    async def reconcile_all_open_once(self, *, authority_generation, idempotency_key, scope):
        return await self.make(authority_generation, idempotency_key)

    async def append_global_privacy_recovery_once(self, receipt, *, idempotency_key):
        return await self.make(receipt.authority_generation, idempotency_key)

    async def make(self, generation, key):
        self.calls += 1
        self.entered.set()
        await self.release.wait()
        if self.fail:
            raise RuntimeError("audit failed")
        return PrivacyPostResponseEffectReceipt(
            UUID(int=901),
            self.name,
            generation,
            key,
            UUID(int=902),
        )


def fixture(*, central=True):
    clock = Clock()
    authority = PrivacyAuthorityStore(UUID(int=100), observation_clock=clock)
    seed = authority.close_and_capture().seed
    store = authority.observations
    assert store is not None
    ports = {code: Port() for code in ACK_NAMES}
    repo = Repository()
    effects = {name: Effect(name) for name in ("transport", "budget", "audit")}
    reconciler = PrivacyComponentReconciler(ports, observations=store if central else None)
    worker = PrivacyPostResponseWorker(
        repository=repo,
        components=reconciler,
        **effects,
        receipt_factory=PrivacyRecoveryReceiptFactory(),
        clock=clock,
        reconciliation_boundary=Boundary(authority),
        authority=authority,
        observation_store=store,
        global_effect_timeout_seconds=0.05,
    )
    job = PrivacyPostResponseJobRow(
        job_id=seed.job_id,
        activation_receipt_id=seed.receipt_id,
        authority_generation=seed.generation,
        activation=PrivacyActivation(source="owner_console", turn_id=UUID(int=200)),
        receipt_state="degraded_local_blocked",
        local_authority_closed=True,
        edge_acknowledged=False,
        missing_ack_codes=("identity_buffers",),
        state="processing",
        lease_owner=UUID(int=300),
        lease_fence=1,
        lease_heartbeat_at=NOW,
        leased_until=NOW,
        attempt_count=1,
        transport_reconciled=True,
        transport_receipt_id=UUID(int=301),
        budget_reconciled=True,
        budget_receipt_id=UUID(int=302),
        audit_appended=True,
        audit_receipt_id=UUID(int=303),
        recovery_state="queued_job",
        created_at=NOW,
        completed_at=None,
        last_error=None,
    )
    claim = PrivacyPostResponseJobClaim(job, UUID(int=300), 1, NOW)
    return SimpleNamespace(
        authority=authority,
        store=store,
        ports=ports,
        repo=repo,
        effects=effects,
        reconciler=reconciler,
        worker=worker,
        claim=claim,
    )


def register(f):
    return f.store.register_operation(
        origin="activation",
        job_id=f.claim.job.job_id,
        turn_id=f.claim.job.activation.turn_id,
        observation=f.authority.state_snapshot(),
    )


def request_for(claim):
    return PrivacyComponentAckRequest.for_job(
        claim.job.job_id,
        "identity_buffers",
        authority_generation=claim.job.authority_generation,
        turn_id=claim.job.activation.turn_id,
    )


def records(f):
    return tuple(x for x in f.store.snapshot().components if x is not None)


@pytest.mark.asyncio
@pytest.mark.parametrize("global_recovery", [False, True])
async def test_replacement_authority_cannot_publish_into_original_store(global_recovery):
    f = fixture()
    assert register(f) is not None
    replacement = PrivacyAuthorityStore(UUID(int=100), observation_clock=Clock())
    replacement.close_and_capture()
    assert replacement is not f.authority
    assert replacement.state_snapshot() == f.authority.state_snapshot()
    worker = PrivacyPostResponseWorker(
        repository=f.repo,
        components=f.reconciler,
        **f.effects,
        receipt_factory=PrivacyRecoveryReceiptFactory(),
        clock=Clock(),
        reconciliation_boundary=Boundary(replacement),
        authority=replacement,
        observation_store=f.store,
    )
    original_snapshot = f.store.snapshot()
    if global_recovery:
        await worker.global_reconcile_once(replacement, "startup_recovery")
        assert worker.global_sweep_count == worker.startup_global_sweep_count == 1
        assert all(len(port.calls) == 1 for port in f.ports.values())
        assert all(effect.calls == 1 for effect in f.effects.values())
    else:
        await worker._run_effects_once(f.claim, asyncio.Event())
        assert f.ports["identity_buffers"].calls == [request_for(f.claim)]
        assert len(f.repo.marked) == len(f.repo.completed) == 1
    assert not records(f)
    assert f.store.snapshot() is original_snapshot


async def drain(f, *tasks):
    f.repo.pending_release.set()
    f.repo.marker_release.set()
    for port in (*f.ports.values(), *f.effects.values()):
        port.release.set()
    owned = set(tasks) | set(f.worker._owned_tasks) | set(f.worker._live_ack_tasks.values())
    if owned:
        await asyncio.wait_for(asyncio.gather(*owned, return_exceptions=True), 2)
    assert all(task.done() for task in owned)


@pytest.mark.asyncio
@pytest.mark.parametrize("registered", [True, False])
async def test_current_retry_requires_existing_registration(registered):
    f = fixture()
    if registered:
        assert register(f) is not None
    revision = f.store.snapshot().revision
    await f.worker._run_effects_once(f.claim, asyncio.Event())
    assert len(f.repo.marked) == len(f.repo.completed) == 1
    assert f.ports["identity_buffers"].calls == [request_for(f.claim)]
    if registered:
        assert records(f)[0].acknowledged_at == NOW
        assert records(f)[0].request == request_for(f.claim)
    else:
        assert not records(f)
        assert f.store.snapshot().revision == revision


@pytest.mark.asyncio
@pytest.mark.parametrize("change_generation", [False, True])
async def test_capture_precedes_pending_components_await(change_generation):
    f = fixture()
    if change_generation:
        assert register(f) is not None
    f.repo.pending_release.clear()
    task = asyncio.create_task(f.worker._run_effects_once(f.claim, asyncio.Event()))
    try:
        await asyncio.wait_for(f.repo.pending_entered.wait(), 1)
        if change_generation:
            f.authority.close_and_capture()
        else:
            assert register(f) is not None
        f.repo.pending_release.set()
        await asyncio.wait_for(task, 1)
        assert f.ports["identity_buffers"].calls == [request_for(f.claim)]
        assert len(f.repo.marked) == len(f.repo.completed) == 1
        assert not records(f)
    finally:
        await drain(f, task)


@pytest.mark.asyncio
async def test_central_ack_precedes_and_survives_failed_marker():
    f = fixture()
    assert register(f) is not None
    f.repo.marker_release.clear()
    f.repo.fail_marker = True
    task = asyncio.create_task(f.worker._run_effects_once(f.claim, asyncio.Event()))
    try:
        await asyncio.wait_for(f.repo.marker_entered.wait(), 1)
        accepted = records(f)
        assert accepted[0].acknowledged_at == NOW
        f.repo.marker_release.set()
        with pytest.raises(PrivacyEffectBatchError):
            await asyncio.wait_for(task, 1)
        assert records(f) == accepted
        assert not f.repo.completed
    finally:
        await drain(f, task)


@pytest.mark.asyncio
async def test_adopted_receipt_marker_does_not_publish():
    f = fixture(central=False)
    assert register(f) is not None
    port = f.ports["identity_buffers"]
    port.release.clear()
    underlying = asyncio.create_task(f.reconciler.reconcile(request_for(f.claim)))
    f.worker.adopt_inflight_nowait(
        f.claim.job.activation_receipt_id,
        {"identity_buffers": underlying},
    )
    task = asyncio.create_task(f.worker._run_effects_once(f.claim, asyncio.Event()))
    try:
        await asyncio.wait_for(port.entered.wait(), 1)
        port.release.set()
        await asyncio.wait_for(task, 1)
        assert len(port.calls) == len(f.repo.marked) == 1
        assert not records(f)
    finally:
        await drain(f, task, underlying)


@pytest.mark.asyncio
async def test_persisted_completed_component_does_not_publish():
    f = fixture()
    assert register(f) is not None
    f.repo.persisted = True
    revision = f.store.snapshot().revision
    await f.worker._run_effects_once(f.claim, asyncio.Event())
    assert not f.ports["identity_buffers"].calls
    assert f.store.snapshot().revision == revision


@pytest.mark.asyncio
async def test_global_partial_retry_retains_exact_attempt_and_winning_pairs():
    f = fixture()
    f.effects["audit"].fail = True
    with pytest.raises(PrivacyEffectBatchError):
        await f.worker.global_reconcile_once(f.authority, "startup_recovery")
    attempt = next(iter(f.worker._global_attempts.values()))
    accepted = records(f)
    assert len(accepted) == 9
    assert all(r.request.job_id == attempt.receipt.receipt_id for r in accepted)
    assert all(r.request.turn_id is None and r.acknowledged_at == NOW for r in accepted)
    assert attempt.observation_operation is not None
    assert f.worker.global_sweep_count == f.worker.startup_global_sweep_count == 0
    f.effects["audit"].fail = False
    receipt = await f.worker.global_reconcile_once(f.authority, "startup_recovery")
    assert receipt is attempt.receipt
    assert records(f) == accepted
    assert f.worker.global_sweep_count == f.worker.startup_global_sweep_count == 1
    assert not f.worker._global_attempts
    assert f.store.request_started(attempt.observation_operation, accepted[0].request) is None


@pytest.mark.asyncio
async def test_global_sources_keep_separate_live_registrations():
    f = fixture()
    activation = register(f)
    assert activation is not None
    f.effects["audit"].fail = True
    for source in ("startup_recovery", "periodic_recovery"):
        with pytest.raises(PrivacyEffectBatchError):
            await f.worker.global_reconcile_once(f.authority, source)
    attempts = tuple(f.worker._global_attempts.values())
    assert len(attempts) == 2
    assert attempts[0].observation_operation is not attempts[1].observation_operation
    assert all(a.observation_operation is not None for a in attempts)
    assert (
        f.store.register_operation(
            origin="startup_recovery",
            job_id=UUID(int=999),
            turn_id=None,
            observation=f.authority.state_snapshot(),
        )
        is None
    )
    f.effects["audit"].fail = False
    for attempt in attempts:
        receipt = await f.worker.global_reconcile_once(f.authority, attempt.receipt.source)
        assert receipt is attempt.receipt
    assert f.worker.global_sweep_count == 2
    assert f.worker.startup_global_sweep_count == 1
    assert (
        f.store.operation_for_activation(
            job_id=f.claim.job.job_id,
            generation=f.claim.job.authority_generation,
            turn_id=f.claim.job.activation.turn_id,
        )
        is activation
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("occupied", [False, True])
async def test_global_immediate_success_and_registration_capacity(occupied):
    f = fixture()
    if occupied:
        assert (
            f.store.register_operation(
                origin="startup_recovery",
                job_id=UUID(int=999),
                turn_id=None,
                observation=f.authority.state_snapshot(),
            )
            is not None
        )
    receipt = await f.worker.global_reconcile_once(f.authority, "startup_recovery")
    assert f.worker.global_sweep_count == f.worker.startup_global_sweep_count == 1
    assert all(len(port.calls) == 1 for port in f.ports.values())
    assert all(effect.calls == 1 for effect in f.effects.values())
    assert not f.worker._global_attempts
    if occupied:
        assert not records(f)
    else:
        assert len(records(f)) == 9
        assert all(r.request.job_id == receipt.receipt_id for r in records(f))


@pytest.mark.asyncio
async def test_retry_records_invocation_before_ack():
    f = fixture()
    assert register(f) is not None
    port = f.ports["identity_buffers"]
    port.release.clear()
    task = asyncio.create_task(f.worker._run_effects_once(f.claim, asyncio.Event()))
    try:
        await asyncio.wait_for(port.entered.wait(), 1)
        pending = records(f)
        assert len(pending) == 1
        assert pending[0].requested_at == NOW
        assert pending[0].acknowledged_at is None
        assert not f.repo.marked
        port.release.set()
        await asyncio.wait_for(task, 1)
        assert records(f)[0].acknowledged_at == NOW
        assert records(f)[0].downstream_receipt_id == UUID(int=900)
    finally:
        await drain(f, task)


@pytest.mark.asyncio
async def test_global_final_scope_validation_prevents_success():
    f = fixture()
    audit = f.effects["audit"]
    audit.release.clear()
    task = asyncio.create_task(f.worker.global_reconcile_once(f.authority, "startup_recovery"))
    try:
        await asyncio.wait_for(audit.entered.wait(), 1)
        attempt = next(iter(f.worker._global_attempts.values()))
        assert attempt.observation_operation is not None
        f.authority.close_and_capture()
        audit.release.set()
        with pytest.raises(PrivacyEffectBatchError, match="scope"):
            await asyncio.wait_for(task, 1)
        assert next(iter(f.worker._global_attempts.values())) is attempt
        assert f.worker.global_sweep_count == 0
        assert not records(f)
    finally:
        await drain(f, task)


@pytest.mark.asyncio
async def test_global_cancelled_caller_preserves_reachy_capture():
    f = fixture()
    reachy = f.ports["reachy"]
    reachy.release.clear()
    task = asyncio.create_task(f.worker.global_reconcile_once(f.authority, "startup_recovery"))
    underlying = None
    try:
        await asyncio.wait_for(reachy.entered.wait(), 1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        attempt = next(iter(f.worker._global_attempts.values()))
        underlying = f.worker._live_ack_tasks[(attempt.receipt.receipt_id, "reachy")]
        assert not reachy.cancelled
        reachy.release.set()
        await asyncio.wait_for(underlying, 1)
        assert records(f)[0].acknowledged_at == NOW
        assert records(f)[0].request.job_id == attempt.receipt.receipt_id
        assert f.worker.global_sweep_count == 0
        assert (
            await f.worker.global_reconcile_once(
                f.authority,
                "startup_recovery",
            )
            is attempt.receipt
        )
        assert len(reachy.calls) == 1
    finally:
        await drain(f, *(t for t in (task, underlying) if t is not None))


@pytest.mark.asyncio
@pytest.mark.parametrize("stale", [False, True])
async def test_global_late_reachy_reuses_capture(stale):
    f = fixture()
    reachy = f.ports["reachy"]
    reachy.release.clear()
    retry = None
    underlying = None
    try:
        with pytest.raises(PrivacyEffectBatchError):
            await f.worker.global_reconcile_once(f.authority, "startup_recovery")
        attempt = next(iter(f.worker._global_attempts.values()))
        underlying = f.worker._live_ack_tasks[(attempt.receipt.receipt_id, "reachy")]
        assert len(records(f)) == 9
        assert records(f)[0].acknowledged_at is None
        with pytest.raises(PrivacyEffectBatchError):
            await f.worker.global_reconcile_once(f.authority, "startup_recovery")
        assert next(iter(f.worker._global_attempts.values())) is attempt
        assert len(reachy.calls) == 1 and not reachy.cancelled
        if stale:
            f.authority.close_and_capture()
            reachy.release.set()
            await asyncio.wait_for(underlying, 1)
            assert not records(f)
        else:
            audit = f.effects["audit"]
            audit.entered.clear()
            audit.release.clear()
            retry = asyncio.create_task(
                f.worker.global_reconcile_once(f.authority, "startup_recovery")
            )
            await asyncio.wait_for(audit.entered.wait(), 1)
            reachy.release.set()
            await asyncio.wait_for(underlying, 1)
            assert records(f)[0].acknowledged_at == NOW
            audit.release.set()
            assert await asyncio.wait_for(retry, 1) is attempt.receipt
            assert f.worker.global_sweep_count == 1
            assert not f.worker._live_ack_tasks
        assert len(reachy.calls) == 1
    finally:
        await drain(f, *(t for t in (retry, underlying) if t is not None))
