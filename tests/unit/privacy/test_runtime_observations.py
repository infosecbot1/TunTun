from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore


def test_authority_exposes_optional_observation_source():
    authority = PrivacyAuthorityStore(UUID(int=1))
    assert hasattr(authority, "observations")
    assert authority.observations is None


class Clock:
    value = datetime(2026, 9, 21, tzinfo=UTC)

    def now(self):
        return self.value


def test_real_authority_lifecycle_and_snapshot_invalidation():
    clock = Clock()
    authority = PrivacyAuthorityStore(UUID(int=1), observation_clock=clock)
    source = authority.observations
    initial = source.snapshot()
    assert initial.origin == "initial_closed"
    assert initial.authority_observed_at == clock.value
    assert len(initial.components) == 9
    assert authority.native_close_count == 0
    clock.value += timedelta(seconds=1)
    close = authority.close_and_capture()
    closed = source.snapshot()
    assert closed.origin == "activation_close"
    assert closed.closed_monotonic_ns == close.closed_monotonic_ns
    with pytest.raises(RuntimeError):
        source.revalidate(initial)
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    assert source.snapshot().origin == "verified_owner_reopen"
    assert not source.snapshot().authority.closed


def test_paired_ack_first_winner_stale_handles_and_scope():
    from tuntun_core.services.privacy.component_reconciliation import (
        PrivacyComponentAckReceipt,
        PrivacyComponentAckRequest,
    )

    clock = Clock()
    authority = PrivacyAuthorityStore(UUID(int=1), observation_clock=clock)
    authority.close_and_capture()
    source = authority.observations
    observation = authority.state_snapshot()
    job = authority.job_id_for(observation.generation)
    operation = source.register_operation(
        origin="activation", job_id=job, turn_id=None, observation=observation
    )
    assert operation is not None
    assert (
        source.operation_for_activation(job_id=job, generation=observation.generation, turn_id=None)
        is operation
    )
    request = PrivacyComponentAckRequest.for_job(
        job, "stt", authority_generation=observation.generation, turn_id=None
    )
    first = source.request_started(operation, request)
    clock.value += timedelta(seconds=1)
    second = source.request_started(operation, request)
    winning_start = clock.value
    clock.value += timedelta(seconds=1)
    receipt = PrivacyComponentAckReceipt(
        job, "stt", observation.generation, request.idempotency_key, UUID(int=99)
    )
    source.acknowledgement_received(second, request, receipt)
    winning = source.snapshot()
    assert winning.components[1].requested_at == winning_start
    assert winning.components[1].acknowledged_at == clock.value
    source.acknowledgement_received(first, request, receipt)
    assert source.snapshot().components[1] == winning.components[1]
    source.finish_operation(operation)
    assert (
        source.operation_for_activation(job_id=job, generation=observation.generation, turn_id=None)
        is None
    )
    authority.close_and_capture()
    source.acknowledgement_received(second, request, receipt)
    assert source.snapshot().components == (None,) * 9


def test_clock_rollback_is_sticky_and_resets_on_new_token():
    clock = Clock()
    authority = PrivacyAuthorityStore(UUID(int=1), observation_clock=clock)
    source = authority.observations
    authority.close_and_capture()
    observation = authority.state_snapshot()
    operation = source.register_operation(
        origin="activation",
        job_id=authority.job_id_for(observation.generation),
        turn_id=None,
        observation=observation,
    )
    from tuntun_core.services.privacy.component_reconciliation import PrivacyComponentAckRequest

    request = PrivacyComponentAckRequest.for_job(
        authority.job_id_for(observation.generation),
        "tts",
        authority_generation=observation.generation,
        turn_id=None,
    )
    clock.value -= timedelta(seconds=1)
    source.request_started(operation, request)
    assert not source.snapshot().clock_healthy
    assert source.snapshot().components[3].requested_at is None
    clock.value += timedelta(seconds=10)
    source.request_started(operation, request)
    assert not source.snapshot().clock_healthy
    authority.close_and_capture()
    assert source.snapshot().clock_healthy


def test_exhausted_token_preserves_authority_and_activation_family():
    from tuntun_privacy_atomic import GENERATION_MAX

    clock = Clock()
    authority = PrivacyAuthorityStore(UUID(int=1), GENERATION_MAX - 1, observation_clock=clock)
    authority.close_and_capture()
    source = authority.observations
    first = source.snapshot()
    job = authority.job_id_for(GENERATION_MAX)
    operation = source.register_operation(
        origin="activation", job_id=job, turn_id=UUID(int=3), observation=first.authority
    )
    source.finish_operation(operation)
    clock.value += timedelta(seconds=1)
    authority.close_and_capture()
    assert source.snapshot().authority_observed_at == first.authority_observed_at
    assert source.snapshot().closed_monotonic_ns == first.closed_monotonic_ns
    assert (
        source.register_operation(
            origin="activation", job_id=job, turn_id=UUID(int=4), observation=first.authority
        )
        is None
    )


def test_repeated_exhausted_close_retains_clock_watermark_and_sticky_fault():
    from tuntun_core.services.privacy.component_reconciliation import PrivacyComponentAckRequest
    from tuntun_privacy_atomic import GENERATION_MAX

    clock = Clock()
    start = clock.value
    authority = PrivacyAuthorityStore(UUID(int=1), GENERATION_MAX - 1, observation_clock=clock)
    authority.close_and_capture()
    source = authority.observations
    job = authority.job_id_for(GENERATION_MAX)
    operation = source.register_operation(
        origin="activation",
        job_id=job,
        turn_id=UUID(int=3),
        observation=authority.state_snapshot(),
    )
    request = PrivacyComponentAckRequest.for_job(
        job, "stt", authority_generation=GENERATION_MAX, turn_id=UUID(int=3)
    )
    assert source.request_started(operation, request) is not None
    first = source.snapshot()
    clock.value = start + timedelta(seconds=10)
    authority.close_and_capture()
    later = source.snapshot()
    assert later.observed_at == clock.value
    assert later.clock_healthy
    clock.value = start + timedelta(seconds=5)
    authority.close_and_capture()
    rolled_back = source.snapshot()
    assert not rolled_back.clock_healthy
    assert rolled_back.observed_at == later.observed_at
    clock.value = start + timedelta(seconds=20)
    authority.close_and_capture()
    sticky = source.snapshot()
    assert not sticky.clock_healthy
    assert sticky.observed_at == later.observed_at
    assert first.revision < later.revision < rolled_back.revision < sticky.revision
    for snapshot in (later, rolled_back, sticky):
        assert snapshot.authority == first.authority
        assert snapshot.origin == first.origin
        assert snapshot.authority_observed_at == first.authority_observed_at
        assert snapshot.closed_monotonic_ns == first.closed_monotonic_ns
        assert snapshot.tick_failure_code == first.tick_failure_code
        assert snapshot.components == first.components
    assert (
        source.operation_for_activation(job_id=job, generation=GENERATION_MAX, turn_id=UUID(int=3))
        is operation
    )
    assert (
        source.register_operation(
            origin="activation",
            job_id=job,
            turn_id=UUID(int=4),
            observation=authority.state_snapshot(),
        )
        is None
    )


@pytest.mark.parametrize(
    "method,code",
    [
        ("fail_next_monotonic_capture_for_test", "privacy_close_tick_unavailable"),
        ("fail_next_return_for_test", "privacy_close_return_unavailable"),
    ],
)
def test_actual_native_post_cas_fault_recorded(method, code):
    authority = PrivacyAuthorityStore(UUID(int=1), observation_clock=Clock())
    getattr(authority._word, method)()
    result = authority.close_and_capture()
    observed = authority.observations.snapshot()
    assert result.seed.generation == observed.authority.generation == 2
    assert observed.tick_failure_code == result.tick_failure_code == code
    assert observed.closed_monotonic_ns is None


def test_bounded_registrations_owner_and_copied_handles_rejected():
    from copy import copy

    from tuntun_core.services.privacy.component_reconciliation import (
        PrivacyComponentAckReceipt,
        PrivacyComponentAckRequest,
    )

    clock = Clock()
    authority = PrivacyAuthorityStore(UUID(int=1), observation_clock=clock)
    source = authority.observations
    replacement = PrivacyAuthorityStore(UUID(int=1), observation_clock=clock)
    with pytest.raises(ValueError):
        source.require_authority(replacement)
    operations = []
    for i, origin in enumerate(("activation", "startup_recovery", "periodic_recovery")):
        job = authority.job_id_for(1) if i == 0 else UUID(int=10 + i)
        operation = source.register_operation(
            origin=origin, job_id=job, turn_id=None, observation=authority.state_snapshot()
        )
        assert operation is not None
        operations.append(operation)
        assert (
            source.register_operation(
                origin=origin, job_id=job, turn_id=None, observation=authority.state_snapshot()
            )
            is operation
        )
        assert (
            source.register_operation(
                origin=origin,
                job_id=UUID(int=100),
                turn_id=None,
                observation=authority.state_snapshot(),
            )
            is None
        )
    request = PrivacyComponentAckRequest.for_job(
        authority.job_id_for(1), "stt", authority_generation=1, turn_id=None
    )
    assert source.request_started(copy(operations[0]), request) is None
    assert replacement.observations.request_started(operations[0], request) is None
    handle = source.request_started(operations[0], request)
    receipt = PrivacyComponentAckReceipt(
        request.job_id, "stt", 1, request.idempotency_key, UUID(int=9)
    )
    source.acknowledgement_received(copy(handle), request, receipt)
    assert source.snapshot().components[1].acknowledged_at is None
    source.acknowledgement_received(handle, request, receipt)
    assert source.snapshot().components[1].downstream_receipt_id == UUID(int=9)


@pytest.mark.parametrize("bad_value", [None, datetime(2026, 9, 21), "not-a-time"])
def test_invalid_clock_keeps_native_policy_and_unknown_times(bad_value):
    clock = Clock()
    clock.value = bad_value
    authority = PrivacyAuthorityStore(UUID(int=1), observation_clock=clock)
    initial = authority.observations.snapshot()
    assert not initial.clock_healthy
    assert initial.authority_observed_at is None
    assert authority.close_and_capture().seed.generation == 2
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    assert not authority.is_closed
    assert not authority.observations.snapshot().clock_healthy


def test_raising_clock_and_hook_failures_do_not_change_native_outcomes(monkeypatch):
    class RaisingClock:
        def now(self):
            raise KeyboardInterrupt

    authority = PrivacyAuthorityStore(UUID(int=1), observation_clock=RaisingClock())
    assert not authority.observations.snapshot().clock_healthy

    def fail(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(authority.observations, "record_authority", fail)
    assert authority.close_and_capture().seed.generation == 2
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    assert not authority.is_closed


def test_gated_clock_allows_new_token_and_stale_publisher_cannot_replace_it():
    from threading import Event, Thread

    entered, release = Event(), Event()

    class GatedClock(Clock):
        gate = False

        def now(self):
            if self.gate:
                self.gate = False
                entered.set()
                assert release.wait(3)
            return self.value

    clock = GatedClock()
    authority = PrivacyAuthorityStore(UUID(int=1), observation_clock=clock)
    clock.gate = True
    thread = Thread(target=authority.close_and_capture)
    thread.start()
    try:
        assert entered.wait(3)
        assert authority.current_generation == 2
        latest = authority.close_and_capture()
        snapshot = authority.observations.snapshot()
        assert snapshot.authority.generation == latest.seed.generation == 3
    finally:
        release.set()
        thread.join(3)
    assert not thread.is_alive()
    assert authority.observations.snapshot() is snapshot


def test_publication_contention_drops_writes_and_reads_are_unavailable():
    from threading import Event, Thread

    authority = PrivacyAuthorityStore(UUID(int=1), observation_clock=Clock())
    source = authority.observations
    held, release = Event(), Event()

    def hold():
        with source._lock:
            held.set()
            assert release.wait(3)

    thread = Thread(target=hold)
    thread.start()
    try:
        assert held.wait(3)
        with pytest.raises(RuntimeError, match="privacy_observation_unavailable"):
            source.snapshot()
        assert (
            source.register_operation(
                origin="activation",
                job_id=authority.job_id_for(1),
                turn_id=None,
                observation=authority.state_snapshot(),
            )
            is None
        )
        assert authority.close_and_capture().seed.generation == 2
    finally:
        release.set()
        thread.join(3)
    with pytest.raises(RuntimeError, match="privacy_observation_unavailable"):
        source.snapshot()
    assert authority.close_and_capture().seed.generation == 3
    assert source.snapshot().authority.generation == 3


@pytest.mark.parametrize("bad_receipt", ["generic", "wrong-generation", "incomplete-reachy"])
def test_invalid_receipts_never_publish(bad_receipt):
    from tuntun_core.services.privacy.component_reconciliation import (
        PrivacyComponentAckReceipt,
        PrivacyComponentAckRequest,
    )

    authority = PrivacyAuthorityStore(UUID(int=1), observation_clock=Clock())
    source = authority.observations
    job = authority.job_id_for(1)
    operation = source.register_operation(
        origin="activation", job_id=job, turn_id=None, observation=authority.state_snapshot()
    )
    component = "reachy" if bad_receipt == "incomplete-reachy" else "stt"
    request = PrivacyComponentAckRequest.for_job(
        job, component, authority_generation=1, turn_id=None
    )
    handle = source.request_started(operation, request)
    before = source.snapshot()
    receipt = (
        object()
        if bad_receipt == "generic"
        else PrivacyComponentAckReceipt(
            job,
            component,
            2 if bad_receipt == "wrong-generation" else 1,
            request.idempotency_key,
            UUID(int=3),
        )
    )
    source.acknowledgement_received(handle, request, receipt)
    assert source.snapshot() is before


def test_handles_cannot_be_mutated_or_constructed():
    from tuntun_core.services.privacy.component_reconciliation import PrivacyComponentAckRequest
    from tuntun_core.services.privacy.observations import (
        PrivacyObservationOperation,
        PrivacyObservationRequestHandle,
    )

    authority = PrivacyAuthorityStore(UUID(int=1), observation_clock=Clock())
    source = authority.observations
    operation = source.register_operation(
        origin="activation",
        job_id=authority.job_id_for(1),
        turn_id=None,
        observation=authority.state_snapshot(),
    )
    request = PrivacyComponentAckRequest.for_job(
        authority.job_id_for(1), "stt", authority_generation=1, turn_id=None
    )
    handle = source.request_started(operation, request)
    with pytest.raises(AttributeError):
        operation._turn = UUID(int=123)
    with pytest.raises(AttributeError):
        handle._stamp = datetime(2000, 1, 1, tzinfo=UTC)
    for handle_type in (PrivacyObservationOperation, PrivacyObservationRequestHandle):
        with pytest.raises(TypeError):
            handle_type()


def test_registration_requires_exact_native_observation_and_lookup_types():
    authority = PrivacyAuthorityStore(UUID(int=1), observation_clock=Clock())
    source = authority.observations

    class PretendObservation:
        generation = 1
        closed = True

        def __eq__(self, other):
            return True

    assert (
        source.register_operation(
            origin="activation",
            job_id=authority.job_id_for(1),
            turn_id=None,
            observation=PretendObservation(),
        )
        is None
    )
    operation = source.register_operation(
        origin="activation",
        job_id=authority.job_id_for(1),
        turn_id=None,
        observation=authority.state_snapshot(),
    )
    assert operation is not None
    assert (
        source.operation_for_activation(
            job_id=authority.job_id_for(1), generation=True, turn_id=None
        )
        is None
    )
