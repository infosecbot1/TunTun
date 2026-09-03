from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError
from tuntun_core.domain.timer import TimerCreate, TimerView, new_timer


def _request() -> TimerCreate:
    return TimerCreate(
        timer_id=uuid4(),
        household_id=uuid4(),
        session_id=uuid4(),
        subject_id=uuid4(),
        duration_seconds=90,
        label="tea",
        idempotency_key=uuid4(),
    )


def test_new_timer_is_scheduled_from_an_aware_utc_instant() -> None:
    request = _request()
    now = datetime(2026, 9, 4, 1, 2, 3, tzinfo=UTC)

    timer = new_timer(request, now)

    assert timer == TimerView(
        timer_id=request.timer_id,
        household_id=request.household_id,
        session_id=request.session_id,
        subject_id=request.subject_id,
        created_at=now,
        due_at=now + timedelta(seconds=90),
        duration_seconds=90,
        state="scheduled",
        version=1,
    )


def test_new_timer_rejects_naive_clock_values() -> None:
    with pytest.raises(ValueError, match="timer clock must be timezone-aware"):
        new_timer(_request(), datetime(2026, 9, 4, 1, 2, 3))


@pytest.mark.parametrize(
    "mutation",
    (
        {"state": "scheduled", "claim_id": uuid4()},
        {"state": "announcing", "claim_id": None},
        {"state": "announced", "claim_id": uuid4(), "announcement_receipt_id": None},
        {"state": "missed", "claim_id": None},
        {"state": "cancelled", "claim_id": uuid4()},
    ),
)
def test_timer_view_rejects_impossible_state_shapes(mutation: dict[str, object]) -> None:
    timer = new_timer(_request(), datetime(2026, 9, 4, tzinfo=UTC))

    with pytest.raises(ValidationError, match="timer state shape mismatch"):
        TimerView.model_validate(timer.model_dump(mode="python") | mutation)
