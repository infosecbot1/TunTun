from __future__ import annotations

from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime, timedelta, timezone, tzinfo
from typing import get_args
from uuid import UUID, uuid4

import pytest
from tuntun_core.adapters.sqlcipher.search_status_repository import (
    LegacySearchRouteKey as RepositoryLegacySearchRouteKey,
)
from tuntun_core.adapters.sqlcipher.search_status_repository import (
    SearchStatusTransitionEvent as RepositorySearchStatusTransitionEvent,
)
from tuntun_core.services.search.status_lifecycle import (
    LegacySearchRouteKey,
    SearchOperationKey,
    SearchOperationObservation,
    SearchStatusLifecycle,
    SearchStatusTransitionEvent,
    _SearchOperationPublication,
    citation_from_evidence,
    legacy_display_key,
)

NIL_UUID = UUID(int=0)


class _UnknownOffsetTimezone(tzinfo):
    def utcoffset(self, dt: datetime | None) -> None:
        return None


class _DatetimeSubclass(datetime):
    pass


class _UUIDSubclass(UUID):
    pass


class _IntSubclass(int):
    pass


class _StrSubclass(str):
    pass


class _SearchOperationKeySubclass(SearchOperationKey):
    pass


def _key() -> SearchOperationKey:
    return SearchOperationKey(uuid4(), uuid4(), 1)


@pytest.mark.parametrize(
    ("receipt_outcome", "validation_entered", "expected"),
    [
        (None, None, "unavailable"),
        (None, False, "not_started"),
        (None, True, "partial"),
        ("answered_with_citations", True, "validated"),
        ("no_accepted_public_sources", True, "rejected"),
    ],
)
def test_citation_from_evidence_covers_required_cases(
    receipt_outcome: str | None,
    validation_entered: bool | None,
    expected: str,
) -> None:
    assert (
        citation_from_evidence(
            receipt_outcome=receipt_outcome,
            validation_entered=validation_entered,
        )
        == expected
    )


@pytest.mark.parametrize(
    ("receipt_outcome", "expected"),
    [
        ("answered_with_citations", "validated"),
        ("no_accepted_public_sources", "rejected"),
    ],
)
@pytest.mark.parametrize("validation_entered", [None, False, True])
def test_receipt_outcome_takes_precedence_over_legacy_flag(
    receipt_outcome: str,
    validation_entered: bool | None,
    expected: str,
) -> None:
    assert (
        citation_from_evidence(
            receipt_outcome=receipt_outcome,
            validation_entered=validation_entered,
        )
        == expected
    )


def test_citation_from_evidence_rejects_open_receipt_value() -> None:
    with pytest.raises(ValueError):
        citation_from_evidence(
            receipt_outcome="unknown",  # type: ignore[arg-type]
            validation_entered=True,
        )


@pytest.mark.parametrize(
    "receipt_outcome",
    [False, 1, b"answered_with_citations", _StrSubclass("answered_with_citations")],
)
def test_citation_from_evidence_rejects_wrong_receipt_primitive(
    receipt_outcome: object,
) -> None:
    with pytest.raises(TypeError):
        citation_from_evidence(
            receipt_outcome=receipt_outcome,  # type: ignore[arg-type]
            validation_entered=False,
        )


@pytest.mark.parametrize("validation_entered", [0, 1, "true"])
def test_citation_from_evidence_rejects_non_boolean_legacy_flag(
    validation_entered: object,
) -> None:
    with pytest.raises(TypeError):
        citation_from_evidence(
            receipt_outcome=None,
            validation_entered=validation_entered,  # type: ignore[arg-type]
        )


def test_repository_legacy_exports_preserve_service_type_identity() -> None:
    assert RepositoryLegacySearchRouteKey is LegacySearchRouteKey
    assert RepositorySearchStatusTransitionEvent is SearchStatusTransitionEvent
    assert tuple(field.name for field in fields(LegacySearchRouteKey)) == (
        "household_id",
        "route_authorization_id",
    )
    assert LegacySearchRouteKey.__dataclass_params__.frozen
    assert LegacySearchRouteKey.__slots__ == ("household_id", "route_authorization_id")
    assert "__post_init__" not in vars(LegacySearchRouteKey)

    key = LegacySearchRouteKey(uuid4(), uuid4())
    with pytest.raises(FrozenInstanceError):
        key.household_id = uuid4()  # type: ignore[misc]

    assert get_args(SearchStatusTransitionEvent) == (
        "decision_entered",
        "first_pass_entered",
        "validation_entered",
        "active_phase_refresh",
        "close_requested",
        "no_web_decided",
        "failure_finalized",
        "interruption_finalized",
    )


def test_public_values_have_only_the_prescribed_frozen_fields() -> None:
    assert [field.name for field in fields(SearchOperationKey)] == [
        "household_id",
        "operation_id",
        "admission_sequence",
    ]
    assert [field.name for field in fields(SearchOperationObservation)] == [
        "process_epoch",
        "revision",
        "key",
        "phase",
    ]

    key = _key()
    observation = SearchOperationObservation(uuid4(), 0, key, "starting")

    with pytest.raises(FrozenInstanceError):
        key.admission_sequence = 2  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        observation.phase = "closing"  # type: ignore[misc]


@pytest.mark.parametrize("field_name", ["household_id", "operation_id"])
@pytest.mark.parametrize("value", [NIL_UUID, "not-a-uuid", 1, _UUIDSubclass(int=1)])
def test_search_operation_key_rejects_invalid_uuid_fields(
    field_name: str,
    value: object,
) -> None:
    values: dict[str, object] = {
        "household_id": uuid4(),
        "operation_id": uuid4(),
        "admission_sequence": 1,
    }
    values[field_name] = value

    exception = ValueError if value == NIL_UUID else TypeError
    with pytest.raises(exception):
        SearchOperationKey(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("admission_sequence", "exception"),
    [
        (0, ValueError),
        (-1, ValueError),
        (True, TypeError),
        (1.0, TypeError),
        (_IntSubclass(1), TypeError),
    ],
)
def test_search_operation_key_rejects_invalid_admission_sequence(
    admission_sequence: object,
    exception: type[Exception],
) -> None:
    with pytest.raises(exception):
        SearchOperationKey(uuid4(), uuid4(), admission_sequence)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("process_epoch", "exception"),
    [
        (NIL_UUID, ValueError),
        ("epoch", TypeError),
        (1, TypeError),
        (_UUIDSubclass(int=1), TypeError),
    ],
)
def test_observation_rejects_invalid_process_epoch(
    process_epoch: object,
    exception: type[Exception],
) -> None:
    with pytest.raises(exception):
        SearchOperationObservation(process_epoch, 0, None, None)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("revision", "exception"),
    [
        (-1, ValueError),
        (True, TypeError),
        (0.0, TypeError),
        (_IntSubclass(0), TypeError),
    ],
)
def test_observation_rejects_invalid_revision(
    revision: object,
    exception: type[Exception],
) -> None:
    with pytest.raises(exception):
        SearchOperationObservation(uuid4(), revision, None, None)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("key", "phase", "exception"),
    [
        (object(), "starting", TypeError),
        (_SearchOperationKeySubclass(uuid4(), uuid4(), 1), "starting", TypeError),
        (None, 1, TypeError),
        (None, _StrSubclass("starting"), TypeError),
        (None, "open", ValueError),
        (None, "deciding", ValueError),
        (None, "reserved", ValueError),
        (None, "first_pass", ValueError),
        (None, "validating", ValueError),
        (None, "answered", ValueError),
        (None, "rejected", ValueError),
        (None, "no_web", ValueError),
        (_key(), None, ValueError),
    ],
)
def test_observation_rejects_invalid_key_phase_shapes(
    key: object,
    phase: object,
    exception: type[Exception],
) -> None:
    with pytest.raises(exception):
        SearchOperationObservation(uuid4(), 0, key, phase)  # type: ignore[arg-type]


@pytest.mark.parametrize("phase", ["starting", "closing", "interrupted", "failed"])
def test_observation_accepts_prescribed_keyless_active_phases(phase: str) -> None:
    observation = SearchOperationObservation(uuid4(), 0, None, phase)  # type: ignore[arg-type]

    assert observation.key is None
    assert observation.phase == phase


@pytest.mark.parametrize(
    "phase",
    [
        "starting",
        "deciding",
        "reserved",
        "first_pass",
        "validating",
        "answered",
        "rejected",
        "no_web",
        "closing",
        "interrupted",
        "failed",
    ],
)
def test_observation_accepts_every_closed_phase_with_a_key(phase: str) -> None:
    observation = SearchOperationObservation(uuid4(), 0, _key(), phase)  # type: ignore[arg-type]

    assert observation.phase == phase


@pytest.mark.parametrize(
    ("process_epoch", "exception"),
    [
        (NIL_UUID, ValueError),
        ("epoch", TypeError),
        (1, TypeError),
        (_UUIDSubclass(int=1), TypeError),
    ],
)
def test_lifecycle_rejects_invalid_process_epoch(
    process_epoch: object,
    exception: type[Exception],
) -> None:
    with pytest.raises(exception):
        SearchStatusLifecycle(process_epoch)  # type: ignore[arg-type]


def test_publication_handle_cannot_be_constructed_by_a_caller() -> None:
    with pytest.raises(TypeError, match="search_status_publication_opaque"):
        _SearchOperationPublication()


def test_initial_observation_is_idle_at_revision_zero() -> None:
    epoch = uuid4()
    lifecycle = SearchStatusLifecycle(epoch)

    observation = lifecycle.observe()

    assert observation == SearchOperationObservation(epoch, 0, None, None)
    assert lifecycle.observe() is observation


def test_begin_is_keyless_starting_and_attach_adds_exact_committed_key() -> None:
    lifecycle = SearchStatusLifecycle(uuid4())
    initial = lifecycle.observe()
    household_id = uuid4()
    operation_id = uuid4()

    publication, starting = lifecycle.begin(
        initial,
        household_id=household_id,
        operation_id=operation_id,
    )
    committed_key = SearchOperationKey(household_id, operation_id, 7)
    attached = lifecycle.attach_committed_key(publication, starting, committed_key)

    assert starting == SearchOperationObservation(
        initial.process_epoch,
        1,
        None,
        "starting",
    )
    assert attached == SearchOperationObservation(
        initial.process_epoch,
        2,
        committed_key,
        "starting",
    )


def test_every_accepted_publication_strictly_advances_revision() -> None:
    lifecycle = SearchStatusLifecycle(uuid4())
    initial = lifecycle.observe()
    household_id = uuid4()
    operation_id = uuid4()
    publication, starting = lifecycle.begin(
        initial,
        household_id=household_id,
        operation_id=operation_id,
    )
    key = SearchOperationKey(household_id, operation_id, 1)
    attached = lifecycle.attach_committed_key(publication, starting, key)
    deciding = lifecycle.publish_phase(
        publication,
        attached,
        key=key,
        phase="deciding",
    )
    closing = lifecycle.publish_phase(
        publication,
        deciding,
        key=key,
        phase="closing",
    )
    reset = lifecycle.reset(publication, closing, key=key)

    assert [
        initial.revision,
        starting.revision,
        attached.revision,
        deciding.revision,
        closing.revision,
        reset.revision,
    ] == [0, 1, 2, 3, 4, 5]
    assert reset.key is None
    assert reset.phase is None


def test_equal_phase_publication_advances_revision_and_replaces_snapshot() -> None:
    lifecycle, publication, attached, key = _attached_lifecycle()

    repeated = lifecycle.publish_phase(
        publication,
        attached,
        key=key,
        phase="starting",
    )

    assert repeated is not attached
    assert repeated.key == attached.key
    assert repeated.phase == attached.phase
    assert repeated.revision == attached.revision + 1


def test_old_snapshot_remains_stable_after_later_publication() -> None:
    lifecycle, publication, attached, key = _attached_lifecycle()
    old_snapshot = attached

    current = lifecycle.publish_phase(
        publication,
        attached,
        key=key,
        phase="validating",
    )

    assert old_snapshot.phase == "starting"
    assert old_snapshot.revision + 1 == current.revision
    assert lifecycle.observe() is current


def test_begin_rejects_non_exact_or_non_idle_expected_without_state_change() -> None:
    lifecycle = SearchStatusLifecycle(uuid4())
    initial = lifecycle.observe()

    with pytest.raises(TypeError):
        lifecycle.begin(  # type: ignore[arg-type]
            object(),
            household_id=uuid4(),
            operation_id=uuid4(),
        )
    assert lifecycle.observe() is initial

    stale_idle = SearchOperationObservation(initial.process_epoch, 1, None, None)
    with pytest.raises(PermissionError, match="search_status_publication_rejected"):
        lifecycle.begin(stale_idle, household_id=uuid4(), operation_id=uuid4())
    assert lifecycle.observe() is initial

    publication, starting = lifecycle.begin(
        initial,
        household_id=uuid4(),
        operation_id=uuid4(),
    )
    with pytest.raises(PermissionError, match="search_status_publication_rejected"):
        lifecycle.begin(starting, household_id=uuid4(), operation_id=uuid4())
    assert lifecycle.observe() is starting
    assert (
        lifecycle.publish_phase(
            publication,
            starting,
            key=None,
            phase="failed",
        ).revision
        == starting.revision + 1
    )


@pytest.mark.parametrize(
    ("household_id", "operation_id", "exception"),
    [
        (NIL_UUID, uuid4(), ValueError),
        (uuid4(), NIL_UUID, ValueError),
        ("household", uuid4(), TypeError),
        (uuid4(), "operation", TypeError),
    ],
)
def test_begin_rejects_malformed_identity_without_state_change(
    household_id: object,
    operation_id: object,
    exception: type[Exception],
) -> None:
    lifecycle = SearchStatusLifecycle(uuid4())
    before = lifecycle.observe()

    with pytest.raises(exception):
        lifecycle.begin(
            before,
            household_id=household_id,  # type: ignore[arg-type]
            operation_id=operation_id,  # type: ignore[arg-type]
        )

    assert lifecycle.observe() is before


def test_attach_rejects_foreign_handle_without_changing_active_writer() -> None:
    lifecycle, publication, starting, key = _starting_lifecycle()
    foreign, foreign_publication, foreign_starting, _ = _starting_lifecycle()
    before = lifecycle.observe()

    with pytest.raises(PermissionError, match="search_status_publication_rejected"):
        lifecycle.attach_committed_key(foreign_publication, starting, key)

    assert lifecycle.observe() is before
    attached = lifecycle.attach_committed_key(publication, starting, key)
    assert attached.revision == before.revision + 1
    assert foreign.observe() is foreign_starting


def test_attach_rejects_foreign_epoch_observation_without_changing_active_writer() -> None:
    lifecycle, publication, starting, key = _starting_lifecycle()
    foreign_expected = SearchOperationObservation(uuid4(), starting.revision, None, "starting")
    before = lifecycle.observe()

    with pytest.raises(PermissionError, match="search_status_publication_rejected"):
        lifecycle.attach_committed_key(publication, foreign_expected, key)

    assert lifecycle.observe() is before
    attached = lifecycle.attach_committed_key(publication, starting, key)
    assert attached.revision == before.revision + 1


def test_attach_rejects_stale_observation_without_changing_active_writer() -> None:
    lifecycle, publication, starting, key = _starting_lifecycle()
    stale = SearchOperationObservation(starting.process_epoch, 0, None, None)
    before = lifecycle.observe()

    with pytest.raises(PermissionError, match="search_status_publication_rejected"):
        lifecycle.attach_committed_key(publication, stale, key)

    assert lifecycle.observe() is before
    attached = lifecycle.attach_committed_key(publication, starting, key)
    assert attached.revision == before.revision + 1


@pytest.mark.parametrize("identity_field", ["household", "operation"])
def test_attach_rejects_key_outside_handle_binding_without_changing_active_writer(
    identity_field: str,
) -> None:
    lifecycle, publication, starting, key = _starting_lifecycle()
    wrong_key = SearchOperationKey(
        uuid4() if identity_field == "household" else key.household_id,
        uuid4() if identity_field == "operation" else key.operation_id,
        key.admission_sequence,
    )
    before = lifecycle.observe()

    with pytest.raises(PermissionError, match="search_status_publication_rejected"):
        lifecycle.attach_committed_key(publication, starting, wrong_key)

    assert lifecycle.observe() is before
    attached = lifecycle.attach_committed_key(publication, starting, key)
    assert attached.revision == before.revision + 1


def test_attach_requires_exact_key_and_keyless_starting_shape() -> None:
    lifecycle, publication, starting, key = _starting_lifecycle()
    before = lifecycle.observe()

    with pytest.raises(TypeError):
        lifecycle.attach_committed_key(publication, starting, object())  # type: ignore[arg-type]
    assert lifecycle.observe() is before

    attached = lifecycle.attach_committed_key(publication, starting, key)
    with pytest.raises(PermissionError, match="search_status_publication_rejected"):
        lifecycle.attach_committed_key(publication, attached, key)
    assert lifecycle.observe() is attached
    assert (
        lifecycle.publish_phase(
            publication,
            attached,
            key=key,
            phase="deciding",
        ).revision
        == attached.revision + 1
    )


def test_attach_rejects_non_exact_handle_and_expected_without_state_change() -> None:
    lifecycle, publication, starting, key = _starting_lifecycle()
    before = lifecycle.observe()

    with pytest.raises(TypeError):
        lifecycle.attach_committed_key(object(), starting, key)  # type: ignore[arg-type]
    assert lifecycle.observe() is before

    with pytest.raises(TypeError):
        lifecycle.attach_committed_key(publication, object(), key)  # type: ignore[arg-type]
    assert lifecycle.observe() is before
    attached = lifecycle.attach_committed_key(publication, starting, key)
    assert attached.revision == before.revision + 1


@pytest.mark.parametrize("difference", ["household", "operation", "sequence"])
def test_publish_rejects_wrong_full_key_without_changing_active_writer(
    difference: str,
) -> None:
    lifecycle, publication, attached, key = _attached_lifecycle()
    wrong_key = SearchOperationKey(
        uuid4() if difference == "household" else key.household_id,
        uuid4() if difference == "operation" else key.operation_id,
        key.admission_sequence + 1 if difference == "sequence" else key.admission_sequence,
    )
    before = lifecycle.observe()

    with pytest.raises(PermissionError, match="search_status_publication_rejected"):
        lifecycle.publish_phase(
            publication,
            attached,
            key=wrong_key,
            phase="deciding",
        )

    assert lifecycle.observe() is before
    assert (
        lifecycle.publish_phase(
            publication,
            attached,
            key=key,
            phase="deciding",
        ).revision
        == before.revision + 1
    )


def test_publish_rejects_stale_phase_snapshot_without_changing_active_writer() -> None:
    lifecycle, publication, attached, key = _attached_lifecycle()
    deciding = lifecycle.publish_phase(
        publication,
        attached,
        key=key,
        phase="deciding",
    )
    before = lifecycle.observe()

    with pytest.raises(PermissionError) as rejected:
        lifecycle.publish_phase(
            publication,
            attached,
            key=key,
            phase="reserved",
        )

    assert rejected.value.args == ("search_status_publication_rejected",)
    assert lifecycle.observe() is before
    assert (
        lifecycle.publish_phase(
            publication,
            deciding,
            key=key,
            phase="reserved",
        ).revision
        == before.revision + 1
    )


def test_publish_rejects_non_exact_handle_and_expected_without_state_change() -> None:
    lifecycle, publication, attached, key = _attached_lifecycle()
    before = lifecycle.observe()

    with pytest.raises(TypeError):
        lifecycle.publish_phase(  # type: ignore[arg-type]
            object(),
            attached,
            key=key,
            phase="deciding",
        )
    assert lifecycle.observe() is before

    with pytest.raises(TypeError):
        lifecycle.publish_phase(  # type: ignore[arg-type]
            publication,
            object(),
            key=key,
            phase="deciding",
        )
    assert lifecycle.observe() is before
    assert (
        lifecycle.publish_phase(
            publication,
            attached,
            key=key,
            phase="deciding",
        ).revision
        == before.revision + 1
    )


def test_publish_rejects_null_phase_from_keyless_state_without_changing_writer() -> None:
    lifecycle, publication, starting, _ = _starting_lifecycle()
    before = lifecycle.observe()

    with pytest.raises(TypeError):
        lifecycle.publish_phase(
            publication,
            starting,
            key=None,
            phase=None,  # type: ignore[arg-type]
        )

    assert lifecycle.observe() is before
    failed = lifecycle.publish_phase(
        publication,
        starting,
        key=None,
        phase="failed",
    )
    assert failed.revision == before.revision + 1


def test_publish_rejects_null_phase_from_attached_state_without_changing_writer() -> None:
    lifecycle, publication, attached, key = _attached_lifecycle()
    before = lifecycle.observe()

    with pytest.raises(TypeError):
        lifecycle.publish_phase(
            publication,
            attached,
            key=key,
            phase=None,  # type: ignore[arg-type]
        )

    assert lifecycle.observe() is before
    deciding = lifecycle.publish_phase(
        publication,
        attached,
        key=key,
        phase="deciding",
    )
    assert deciding.revision == before.revision + 1


@pytest.mark.parametrize(
    ("key", "phase", "exception"),
    [
        (object(), "deciding", TypeError),
        (None, "deciding", ValueError),
        (None, "open", ValueError),
        (None, 1, TypeError),
    ],
)
def test_publish_rejects_malformed_shape_without_changing_active_writer(
    key: object,
    phase: object,
    exception: type[Exception],
) -> None:
    lifecycle, publication, starting, committed_key = _starting_lifecycle()
    before = lifecycle.observe()

    with pytest.raises(exception):
        lifecycle.publish_phase(
            publication,
            starting,
            key=key,  # type: ignore[arg-type]
            phase=phase,  # type: ignore[arg-type]
        )

    assert lifecycle.observe() is before
    assert (
        lifecycle.attach_committed_key(
            publication,
            starting,
            committed_key,
        ).revision
        == before.revision + 1
    )


def test_reset_rejects_wrong_key_without_changing_active_writer() -> None:
    lifecycle, publication, attached, key = _attached_lifecycle()
    wrong_key = SearchOperationKey(key.household_id, key.operation_id, key.admission_sequence + 1)
    before = lifecycle.observe()

    with pytest.raises(PermissionError, match="search_status_publication_rejected"):
        lifecycle.reset(publication, attached, key=wrong_key)

    assert lifecycle.observe() is before
    assert lifecycle.reset(publication, attached, key=key).revision == before.revision + 1


def test_reset_rejects_malformed_arguments_without_changing_active_writer() -> None:
    lifecycle, publication, attached, key = _attached_lifecycle()
    before = lifecycle.observe()

    with pytest.raises(TypeError):
        lifecycle.reset(object(), attached, key=key)  # type: ignore[arg-type]
    assert lifecycle.observe() is before

    with pytest.raises(TypeError):
        lifecycle.reset(publication, object(), key=key)  # type: ignore[arg-type]
    assert lifecycle.observe() is before

    with pytest.raises(TypeError):
        lifecycle.reset(publication, attached, key=object())  # type: ignore[arg-type]
    assert lifecycle.observe() is before
    assert lifecycle.reset(publication, attached, key=key).revision == before.revision + 1


def test_keyless_failure_can_reset_without_fabricating_a_key() -> None:
    lifecycle, publication, starting, _ = _starting_lifecycle()

    failed = lifecycle.publish_phase(
        publication,
        starting,
        key=None,
        phase="failed",
    )
    reset = lifecycle.reset(publication, failed, key=None)

    assert failed.key is None
    assert failed.phase == "failed"
    assert reset == SearchOperationObservation(
        starting.process_epoch,
        failed.revision + 1,
        None,
        None,
    )


def test_publication_after_reset_is_rejected_without_changing_state() -> None:
    lifecycle, publication, attached, key = _attached_lifecycle()
    reset = lifecycle.reset(publication, attached, key=key)
    before = lifecycle.observe()

    with pytest.raises(PermissionError, match="search_status_publication_rejected"):
        lifecycle.publish_phase(
            publication,
            reset,
            key=None,
            phase="failed",
        )

    assert lifecycle.observe() is before
    new_publication, new_starting = lifecycle.begin(
        reset,
        household_id=uuid4(),
        operation_id=uuid4(),
    )
    assert (
        lifecycle.publish_phase(
            new_publication,
            new_starting,
            key=None,
            phase="failed",
        ).revision
        == new_starting.revision + 1
    )


def test_operation_a_handle_cannot_publish_over_b_with_b_fresh_snapshot() -> None:
    lifecycle, publication_a, attached_a, key_a = _attached_lifecycle()
    failed_a = lifecycle.publish_phase(
        publication_a,
        attached_a,
        key=key_a,
        phase="failed",
    )
    idle = lifecycle.reset(publication_a, failed_a, key=key_a)
    publication_b, starting_b = lifecycle.begin(
        idle,
        household_id=uuid4(),
        operation_id=uuid4(),
    )
    before = lifecycle.observe()

    with pytest.raises(PermissionError, match="search_status_publication_rejected"):
        lifecycle.publish_phase(
            publication_a,
            starting_b,
            key=None,
            phase="interrupted",
        )

    assert lifecycle.observe() is before
    assert (
        lifecycle.publish_phase(
            publication_b,
            starting_b,
            key=None,
            phase="failed",
        ).revision
        == before.revision + 1
    )


def test_old_keyed_close_cannot_replace_b_keyless_or_keyed_state() -> None:
    lifecycle, publication_a, attached_a, key_a = _attached_lifecycle()
    closing_a = lifecycle.publish_phase(
        publication_a,
        attached_a,
        key=key_a,
        phase="closing",
    )
    idle = lifecycle.reset(publication_a, closing_a, key=key_a)
    household_b = uuid4()
    operation_b = uuid4()
    publication_b, starting_b = lifecycle.begin(
        idle,
        household_id=household_b,
        operation_id=operation_b,
    )

    with pytest.raises(PermissionError, match="search_status_publication_rejected"):
        lifecycle.publish_phase(
            publication_a,
            starting_b,
            key=key_a,
            phase="closing",
        )
    assert lifecycle.observe() is starting_b

    key_b = SearchOperationKey(household_b, operation_b, 12)
    attached_b = lifecycle.attach_committed_key(publication_b, starting_b, key_b)
    before_keyed_attempt = lifecycle.observe()
    with pytest.raises(PermissionError, match="search_status_publication_rejected"):
        lifecycle.publish_phase(
            publication_a,
            attached_b,
            key=key_a,
            phase="closing",
        )
    assert lifecycle.observe() is before_keyed_attempt
    assert (
        lifecycle.publish_phase(
            publication_b,
            attached_b,
            key=key_b,
            phase="deciding",
        ).revision
        == before_keyed_attempt.revision + 1
    )


def test_legacy_display_key_normalizes_aware_offset_to_utc() -> None:
    issued_at = datetime(2026, 9, 22, 16, 45, tzinfo=timezone(timedelta(hours=8)))
    route_id = uuid4()

    display_key = legacy_display_key(issued_at, route_id)

    assert display_key == (datetime(2026, 9, 22, 8, 45, tzinfo=UTC), route_id.bytes)


def test_legacy_display_keys_order_by_instant_then_canonical_uuid_bytes() -> None:
    earlier = datetime(2026, 9, 22, 8, 0, tzinfo=UTC)
    later_same_instant = datetime(
        2026,
        9,
        22,
        17,
        0,
        tzinfo=timezone(timedelta(hours=8)),
    )
    lower_uuid = UUID("00000000-0000-0000-0000-000000000001")
    higher_uuid = UUID("ffffffff-ffff-ffff-ffff-ffffffffffff")
    unsorted = [
        legacy_display_key(later_same_instant, higher_uuid),
        legacy_display_key(earlier, higher_uuid),
        legacy_display_key(later_same_instant, lower_uuid),
    ]

    assert sorted(unsorted) == [
        (earlier, higher_uuid.bytes),
        (datetime(2026, 9, 22, 9, 0, tzinfo=UTC), lower_uuid.bytes),
        (datetime(2026, 9, 22, 9, 0, tzinfo=UTC), higher_uuid.bytes),
    ]


@pytest.mark.parametrize(
    ("issued_at", "route_id", "exception"),
    [
        ("2026-09-22", uuid4(), TypeError),
        (datetime(2026, 9, 22, 8, 0), uuid4(), ValueError),
        (datetime(2026, 9, 22, 8, 0, tzinfo=UTC), NIL_UUID, ValueError),
        (datetime(2026, 9, 22, 8, 0, tzinfo=UTC), "route", TypeError),
    ],
)
def test_legacy_display_key_rejects_malformed_inputs(
    issued_at: object,
    route_id: object,
    exception: type[Exception],
) -> None:
    with pytest.raises(exception):
        legacy_display_key(issued_at, route_id)  # type: ignore[arg-type]


def test_legacy_display_key_rejects_non_exact_values_and_unknown_offset() -> None:
    exact_datetime = datetime(2026, 9, 22, 8, 0, tzinfo=UTC)
    exact_uuid = uuid4()

    with pytest.raises(TypeError):
        legacy_display_key(
            _DatetimeSubclass(2026, 9, 22, 8, 0, tzinfo=UTC),
            exact_uuid,
        )
    with pytest.raises(TypeError):
        legacy_display_key(exact_datetime, _UUIDSubclass(int=1))
    with pytest.raises(ValueError):
        legacy_display_key(
            datetime(2026, 9, 22, 8, 0, tzinfo=_UnknownOffsetTimezone()),
            exact_uuid,
        )


def _starting_lifecycle() -> tuple[
    SearchStatusLifecycle,
    _SearchOperationPublication,
    SearchOperationObservation,
    SearchOperationKey,
]:
    lifecycle = SearchStatusLifecycle(uuid4())
    household_id = uuid4()
    operation_id = uuid4()
    publication, starting = lifecycle.begin(
        lifecycle.observe(),
        household_id=household_id,
        operation_id=operation_id,
    )
    return (
        lifecycle,
        publication,
        starting,
        SearchOperationKey(household_id, operation_id, 1),
    )


def _attached_lifecycle() -> tuple[
    SearchStatusLifecycle,
    _SearchOperationPublication,
    SearchOperationObservation,
    SearchOperationKey,
]:
    lifecycle, publication, starting, key = _starting_lifecycle()
    attached = lifecycle.attach_committed_key(publication, starting, key)
    return lifecycle, publication, attached, key
