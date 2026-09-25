from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from itertools import product
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError
from tuntun_core.api.operational_dtos import PrivacyEffectStatusView

NOW = datetime(2026, 9, 21, tzinfo=UTC)
TRANSITION_FIELDS = (
    "stop_requested_at",
    "acknowledged_at",
    "physically_verified_at",
)
POSITIVE_EVIDENCE = {
    "authority_revoked": (False, False, False),
    "stop_requested": (True, False, False),
    "acknowledged": (True, True, False),
    "physically_verified": (True, True, True),
}


def _payload(
    *,
    state: str = "authority_revoked",
    presence: tuple[bool, bool, bool] = (False, False, False),
    **overrides: object,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "effect_id": "p1.conversation_capture",
        "privacy_generation": 1,
        "state": state,
        "authority_revoked_at": NOW,
        "controller": "core",
        "reason_code": "privacy_shield",
        "safe_message_id": "privacy.effect.conversation_capture",
    }
    for offset, (field, present) in enumerate(zip(TRANSITION_FIELDS, presence, strict=True), 1):
        if present:
            payload[field] = NOW + timedelta(microseconds=offset)
    payload.update(overrides)
    return payload


EVIDENCE_CASES = tuple(
    (state, presence, state == "unverified" or POSITIVE_EVIDENCE[state] == presence)
    for state in (*POSITIVE_EVIDENCE, "unverified")
    for presence in product((False, True), repeat=3)
)


@pytest.mark.parametrize(
    ("state", "presence", "is_valid"),
    EVIDENCE_CASES,
    ids=(
        f"{state}-{'-'.join('present' if value else 'absent' for value in presence)}"
        for state, presence, _ in EVIDENCE_CASES
    ),
)
def test_state_requires_exact_evidence_presence(
    state: str,
    presence: tuple[bool, bool, bool],
    is_valid: bool,
) -> None:
    payload = _payload(state=state, presence=presence)

    if is_valid:
        effect = PrivacyEffectStatusView(**payload)  # type: ignore[arg-type]
        assert tuple(getattr(effect, field) is not None for field in TRANSITION_FIELDS) == presence
    else:
        with pytest.raises(ValidationError, match="privacy effect state and evidence must agree"):
            PrivacyEffectStatusView(**payload)  # type: ignore[arg-type]


def test_acknowledgement_cannot_precede_request() -> None:
    with pytest.raises(ValidationError, match="privacy effect timestamps must be chronological"):
        PrivacyEffectStatusView(
            effect_id="p1.conversation_capture",
            privacy_generation=1,
            state="acknowledged",
            authority_revoked_at=NOW,
            stop_requested_at=NOW + timedelta(microseconds=1),
            acknowledged_at=NOW,
            controller="core",
            reason_code="privacy_shield",
            safe_message_id="privacy.effect.conversation_capture",
        )


@pytest.mark.parametrize(
    "overrides",
    (
        {"stop_requested_at": NOW - timedelta(microseconds=1)},
        {
            "stop_requested_at": NOW + timedelta(microseconds=2),
            "acknowledged_at": NOW + timedelta(microseconds=1),
        },
        {
            "stop_requested_at": NOW + timedelta(microseconds=1),
            "acknowledged_at": NOW + timedelta(microseconds=3),
            "physically_verified_at": NOW + timedelta(microseconds=2),
        },
        {
            "acknowledged_at": NOW + timedelta(microseconds=2),
            "physically_verified_at": NOW + timedelta(microseconds=1),
        },
        {"acknowledged_at": NOW - timedelta(microseconds=1)},
        {"physically_verified_at": NOW - timedelta(microseconds=1)},
        {
            "stop_requested_at": NOW + timedelta(microseconds=2),
            "physically_verified_at": NOW + timedelta(microseconds=1),
        },
    ),
    ids=(
        "request-before-revocation",
        "ack-before-request",
        "proof-before-ack",
        "sparse-proof-before-ack",
        "sparse-ack-before-revocation",
        "sparse-proof-before-revocation",
        "sparse-proof-before-request",
    ),
)
def test_present_transition_times_cannot_be_reversed(overrides: dict[str, object]) -> None:
    payload = _payload(state="unverified", **overrides)

    with pytest.raises(ValidationError, match="privacy effect timestamps must be chronological"):
        PrivacyEffectStatusView(**payload)  # type: ignore[arg-type]


def test_equal_transition_instants_with_different_aware_offsets_are_valid() -> None:
    offset = timezone(timedelta(hours=5, minutes=30))
    same_instant = datetime(2026, 9, 21, 5, 30, tzinfo=offset)

    effect = PrivacyEffectStatusView(
        **_payload(
            state="physically_verified",
            authority_revoked_at=NOW,
            stop_requested_at=same_instant,
            acknowledged_at=NOW,
            physically_verified_at=same_instant,
            deadline_at=same_instant,
        )  # type: ignore[arg-type]
    )

    assert effect.deadline_at == effect.authority_revoked_at


@pytest.mark.parametrize(
    ("deadline", "is_valid"),
    (
        (None, True),
        (NOW, True),
        (NOW + timedelta(microseconds=1), True),
        (NOW - timedelta(microseconds=1), False),
    ),
    ids=("absent", "equal", "after", "before"),
)
def test_deadline_cannot_precede_revocation(deadline: datetime | None, is_valid: bool) -> None:
    payload = _payload(deadline_at=deadline)

    if is_valid:
        assert PrivacyEffectStatusView(**payload).deadline_at == deadline  # type: ignore[arg-type]
    else:
        with pytest.raises(ValidationError, match="deadline cannot precede revocation"):
            PrivacyEffectStatusView(**payload)  # type: ignore[arg-type]


def test_deadline_does_not_cap_a_late_acknowledgement() -> None:
    effect = PrivacyEffectStatusView(
        **_payload(
            state="acknowledged",
            stop_requested_at=NOW,
            deadline_at=NOW + timedelta(microseconds=1),
            acknowledged_at=NOW + timedelta(microseconds=2),
        )  # type: ignore[arg-type]
    )

    assert effect.acknowledged_at > effect.deadline_at  # type: ignore[operator]


def test_transition_order_uses_absolute_instants_across_dst_fold() -> None:
    new_york = ZoneInfo("America/New_York")
    later_revocation = datetime(2026, 11, 1, 1, 30, tzinfo=new_york, fold=1)
    earlier_request = datetime(2026, 11, 1, 1, 45, tzinfo=new_york, fold=0)

    with pytest.raises(ValidationError, match="privacy effect timestamps must be chronological"):
        PrivacyEffectStatusView(
            **_payload(
                state="stop_requested",
                authority_revoked_at=later_revocation,
                stop_requested_at=earlier_request,
            )  # type: ignore[arg-type]
        )


def test_deadline_order_uses_absolute_instants_across_dst_fold() -> None:
    new_york = ZoneInfo("America/New_York")
    later_revocation = datetime(2026, 11, 1, 1, 30, tzinfo=new_york, fold=1)
    earlier_deadline = datetime(2026, 11, 1, 1, 45, tzinfo=new_york, fold=0)

    with pytest.raises(ValidationError, match="deadline cannot precede revocation"):
        PrivacyEffectStatusView(
            **_payload(
                authority_revoked_at=later_revocation,
                deadline_at=earlier_deadline,
            )  # type: ignore[arg-type]
        )


def test_forward_absolute_transition_allows_wall_clock_fall_back() -> None:
    new_york = ZoneInfo("America/New_York")
    earlier_revocation = datetime(2026, 11, 1, 1, 45, tzinfo=new_york, fold=0)
    later_request = datetime(2026, 11, 1, 1, 30, tzinfo=new_york, fold=1)

    effect = PrivacyEffectStatusView(
        **_payload(
            state="stop_requested",
            authority_revoked_at=earlier_revocation,
            stop_requested_at=later_request,
        )  # type: ignore[arg-type]
    )

    assert effect.stop_requested_at is later_request


@pytest.mark.parametrize(
    ("authority_revoked_at", "stop_requested_at", "deadline_at"),
    (
        (
            datetime(1, 1, 1, tzinfo=timezone(timedelta(hours=1))),
            datetime(1, 1, 1, 0, 0, 1, tzinfo=timezone(timedelta(hours=1))),
            datetime(1, 1, 1, 0, 0, 2, tzinfo=timezone(timedelta(hours=1))),
        ),
        (
            datetime(9999, 12, 31, 23, 59, 57, tzinfo=timezone(-timedelta(hours=1))),
            datetime(9999, 12, 31, 23, 59, 58, tzinfo=timezone(-timedelta(hours=1))),
            datetime(9999, 12, 31, 23, 59, 59, tzinfo=timezone(-timedelta(hours=1))),
        ),
    ),
    ids=("earliest-aware", "latest-aware"),
)
def test_aware_datetime_boundaries_remain_valid(
    authority_revoked_at: datetime,
    stop_requested_at: datetime,
    deadline_at: datetime,
) -> None:
    effect = PrivacyEffectStatusView(
        **_payload(
            state="stop_requested",
            authority_revoked_at=authority_revoked_at,
            stop_requested_at=stop_requested_at,
            deadline_at=deadline_at,
        )  # type: ignore[arg-type]
    )

    assert effect.authority_revoked_at is authority_revoked_at
    assert effect.stop_requested_at is stop_requested_at
    assert effect.deadline_at is deadline_at


@pytest.mark.parametrize(
    ("authority_revoked_at", "stop_requested_at"),
    (
        (
            datetime(1, 1, 1, tzinfo=UTC),
            datetime(1, 1, 1, 0, 30, tzinfo=timezone(timedelta(hours=1))),
        ),
        (
            datetime(9999, 12, 31, 23, tzinfo=timezone(-timedelta(hours=1))),
            datetime(9999, 12, 31, 23, 30, tzinfo=UTC),
        ),
    ),
    ids=("earliest-aware", "latest-aware"),
)
def test_transition_reversal_is_rejected_at_aware_datetime_boundaries(
    authority_revoked_at: datetime,
    stop_requested_at: datetime,
) -> None:
    with pytest.raises(ValidationError, match="privacy effect timestamps must be chronological"):
        PrivacyEffectStatusView(
            **_payload(
                state="stop_requested",
                authority_revoked_at=authority_revoked_at,
                stop_requested_at=stop_requested_at,
            )  # type: ignore[arg-type]
        )


@pytest.mark.parametrize(
    ("authority_revoked_at", "deadline_at"),
    (
        (
            datetime(1, 1, 1, tzinfo=UTC),
            datetime(1, 1, 1, 0, 30, tzinfo=timezone(timedelta(hours=1))),
        ),
        (
            datetime(9999, 12, 31, 23, tzinfo=timezone(-timedelta(hours=1))),
            datetime(9999, 12, 31, 23, 30, tzinfo=UTC),
        ),
    ),
    ids=("earliest-aware", "latest-aware"),
)
def test_deadline_reversal_is_rejected_at_aware_datetime_boundaries(
    authority_revoked_at: datetime,
    deadline_at: datetime,
) -> None:
    with pytest.raises(ValidationError, match="deadline cannot precede revocation"):
        PrivacyEffectStatusView(
            **_payload(
                authority_revoked_at=authority_revoked_at,
                deadline_at=deadline_at,
            )  # type: ignore[arg-type]
        )
