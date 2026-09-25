from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID

import pytest
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.api.operational_dtos import PRIVACY_EFFECT_IDS
from tuntun_core.api.owner_privacy_projection import project_owner_privacy
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.component_reconciliation import (
    ACK_NAMES,
    PrivacyComponentAckReceipt,
    PrivacyComponentAckRequest,
)
from tuntun_core.services.privacy.observations import (
    PrivacyComponentObservation,
    PrivacyRuntimeObservation,
)


class Clock:
    value = datetime(2026, 9, 21, tzinfo=UTC)

    def now(self):
        return self.value


def test_real_initial_closed_is_degraded_with_seven_truthful_rows():
    authority = PrivacyAuthorityStore(UUID(int=1), observation_clock=Clock())
    view = project_owner_privacy(authority.observations.snapshot())
    assert view.state == "degraded_local_blocked"
    assert view.missing_acknowledgements == ACK_NAMES
    assert tuple(row.effect_id for row in view.privacy_effects) == PRIVACY_EFFECT_IDS
    assert view.privacy_effects[0].state == "unverified"
    assert view.privacy_effects[0].reason_code == "privacy_initial_closed_ack_incomplete"
    assert view.updated_at == authority.observations.snapshot().observed_at


def observed(*, activate=False, missing=(), requests=ACK_NAMES, mixed_jobs=False):
    clock = Clock()
    authority = PrivacyAuthorityStore(UUID(int=1), observation_clock=clock)
    if activate:
        authority.close_and_capture()
    store = authority.observations
    token = authority.state_snapshot()
    for index, name in enumerate(requests):
        job = UUID(int=100 + index) if mixed_jobs else UUID(int=100)
        operation = store.register_operation(
            origin="periodic_recovery", job_id=job, turn_id=None, observation=token
        )
        assert operation is not None
        request = PrivacyComponentAckRequest.for_job(
            job, name, authority_generation=token.generation, turn_id=None
        )
        clock.value += timedelta(seconds=1)
        handle = store.request_started(operation, request)
        assert handle is not None
        if name not in missing:
            clock.value += timedelta(seconds=1)
            receipt = PrivacyComponentAckReceipt(
                job,
                name,
                token.generation,
                request.idempotency_key,
                UUID(int=index + 10),
                SafetyReceipt(
                    turn_id=None, playback_stopped=True, motion_stopped=True, buffers_cleared=True
                )
                if name == "reachy"
                else None,
            )
            store.acknowledgement_received(handle, request, receipt)
        store.finish_operation(operation)
    return authority, store.snapshot()


@pytest.mark.parametrize("activate", [False, True])
@pytest.mark.parametrize("missing", [ACK_NAMES, ("reachy",), ("stt",), ()])
def test_actual_ack_matrix_and_retained_maxima(activate, missing):
    authority, snapshot = observed(activate=activate, missing=missing, mixed_jobs=True)
    view = project_owner_privacy(snapshot)
    assert view.state == ("degraded_local_blocked" if missing else "active")
    assert view.missing_acknowledgements == missing
    assert view.edge_acknowledged is ("reachy" not in missing)
    p1 = view.privacy_effects[0]
    origin = "activation_close" if activate else "initial_closed"
    suffix = "ack_incomplete" if missing else "acknowledged"
    assert p1.reason_code == f"privacy_{origin}_{suffix}"
    assert p1.stop_requested_at == max(c.requested_at for c in snapshot.components)
    assert p1.acknowledged_at == (
        None if missing else max(c.acknowledged_at for c in snapshot.components)
    )
    for row in view.privacy_effects:
        assert row.controller == "core"
        assert row.authority_revoked_at == snapshot.authority_observed_at
        assert row.privacy_generation == snapshot.authority.generation
        assert row.physically_verified_at is row.deadline_at is None
        assert row.state != "physically_verified"
        assert row.reason_code == row.safe_message_id
    expected = (
        "privacy_home_dispatch_not_installed",
        "privacy_camera_outcomes_not_installed",
        "privacy_room_media_not_installed",
        "privacy_private_ai_desktop_robot_not_installed",
        "privacy_remote_plugin_not_installed",
        "privacy_shared_display_not_installed",
    )
    assert tuple(row.reason_code for row in view.privacy_effects[1:]) == expected
    for row in view.privacy_effects[1:]:
        assert row.state == "unverified"
        assert row.stop_requested_at is row.acknowledged_at is None
    assert project_owner_privacy(snapshot) == view
    assert authority.observations.snapshot() is snapshot


def test_missing_request_removes_batch_stop_time_and_verified_reopen_is_empty():
    authority, snapshot = observed(requests=ACK_NAMES[:-1])
    view = project_owner_privacy(snapshot)
    assert view.privacy_effects[0].stop_requested_at is None
    assert view.privacy_effects[0].acknowledged_at is None
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    view = project_owner_privacy(authority.observations.snapshot())
    assert view.state == "inactive"
    assert view.local_authority_closed is view.edge_acknowledged is False
    assert view.privacy_effects == view.missing_acknowledgements == ()


@pytest.mark.parametrize(
    "field,value",
    [
        ("revision", True),
        ("revision", 0),
        ("clock_healthy", False),
        ("clock_healthy", 1),
        ("authority_observed_at", None),
        ("observed_at", None),
        ("observed_at", datetime(2026, 9, 21)),
        ("observed_at", datetime(2026, 9, 21, tzinfo=timezone(timedelta(hours=1)))),
        ("observed_at", datetime(2000, 1, 1, tzinfo=UTC)),
        ("origin", "verified_owner_reopen"),
        ("origin", "owner_activation"),
        ("components", (None,) * 8),
        ("components", [None] * 9),
        ("closed_monotonic_ns", True),
        ("closed_monotonic_ns", -1),
        ("tick_failure_code", "invented"),
    ],
)
def test_malformed_snapshot_is_unavailable(field, value):
    _, snapshot = observed(requests=())
    with pytest.raises((ValueError, TypeError, RuntimeError)):
        project_owner_privacy(replace(snapshot, **{field: value}))


@pytest.mark.parametrize(
    "field,value",
    [
        ("generation", True),
        ("generation", 0),
        ("generation", 9_007_199_254_740_992),
        ("raw_word", True),
        ("raw_word", -1),
        ("raw_word", 0),
        ("closed", 1),
        ("process_epoch", "uuid"),
    ],
)
def test_malformed_native_token_is_unavailable(field, value):
    _, snapshot = observed(requests=())
    with pytest.raises((ValueError, TypeError, RuntimeError)):
        project_owner_privacy(
            replace(snapshot, authority=replace(snapshot.authority, **{field: value}))
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("requested_at", datetime(2000, 1, 1, tzinfo=UTC)),
        ("acknowledged_at", datetime(2000, 1, 1, tzinfo=UTC)),
        ("acknowledged_at", datetime(2100, 1, 1, tzinfo=UTC)),
        ("downstream_receipt_id", "uuid"),
    ],
)
def test_contradictory_component_evidence_is_unavailable(field, value):
    _, snapshot = observed()
    components = list(snapshot.components)
    components[0] = replace(components[0], **{field: value})
    with pytest.raises((ValueError, TypeError, RuntimeError)):
        project_owner_privacy(replace(snapshot, components=tuple(components)))


@pytest.mark.parametrize(
    "field,value",
    [
        ("authority_generation", True),
        ("authority_generation", 2),
        ("component_code", "stt"),
        ("job_id", "uuid"),
        ("idempotency_key", "bad"),
    ],
)
def test_present_request_revalidates_its_own_invariants(field, value):
    _, snapshot = observed()
    object.__setattr__(snapshot.components[0].request, field, value)
    with pytest.raises((ValueError, TypeError, RuntimeError)):
        project_owner_privacy(snapshot)


@pytest.mark.parametrize("field", ["requested_at", "acknowledged_at", "downstream_receipt_id"])
def test_missing_optional_evidence_is_incomplete_not_invented(field):
    _, snapshot = observed()
    components = list(snapshot.components)
    components[0] = replace(components[0], **{field: None})
    view = project_owner_privacy(replace(snapshot, components=tuple(components)))
    assert view.missing_acknowledgements == ("reachy",)
    assert view.privacy_effects[0].acknowledged_at is None


def test_real_native_generation_outside_unchanged_public_range_is_unavailable():
    authority = PrivacyAuthorityStore(UUID(int=1), 9_007_199_254_740_992, observation_clock=Clock())
    with pytest.raises(ValueError):
        project_owner_privacy(authority.observations.snapshot())


@pytest.mark.parametrize("field", ["snapshot", "authority", "component", "request"])
def test_exact_types_reject_subclasses(field):
    from dataclasses import fields

    _, snapshot = observed()
    actual = {
        "snapshot": snapshot,
        "authority": snapshot.authority,
        "component": snapshot.components[0],
        "request": snapshot.components[0].request,
    }[field]
    alternate = type("Alternate", (type(actual),), {})
    bad = alternate(**{entry.name: getattr(actual, entry.name) for entry in fields(actual)})
    if field == "snapshot":
        snapshot = bad
    elif field == "authority":
        snapshot = replace(snapshot, authority=bad)
    else:
        components = list(snapshot.components)
        components[0] = bad if field == "component" else replace(components[0], request=bad)
        snapshot = replace(snapshot, components=tuple(components))
    with pytest.raises((TypeError, ValueError)):
        project_owner_privacy(snapshot)


def test_open_rejects_leftover_component_evidence():
    authority, closed = observed()
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    opened = authority.observations.snapshot()
    assert type(opened) is PrivacyRuntimeObservation
    assert type(closed.components[0]) is PrivacyComponentObservation
    with pytest.raises(TypeError):
        project_owner_privacy(replace(opened, components=closed.components))


def test_unhealthy_real_clock_does_not_project_failed_authority():
    clock = Clock()
    clock.value = datetime(2026, 9, 21)
    authority = PrivacyAuthorityStore(UUID(int=1), observation_clock=clock)
    with pytest.raises(ValueError):
        project_owner_privacy(authority.observations.snapshot())
