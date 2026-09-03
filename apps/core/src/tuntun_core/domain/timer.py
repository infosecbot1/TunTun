from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator
from tuntun_contracts.base import ContractModel

TimerState = Literal["scheduled", "announcing", "announced", "missed", "cancelled"]


class TimerCreate(ContractModel):
    timer_id: UUID
    household_id: UUID
    session_id: UUID
    subject_id: UUID | None
    duration_seconds: Annotated[int, Field(ge=1, le=86_400)]
    label: Annotated[str, Field(min_length=1, max_length=64)]
    idempotency_key: UUID


class TimerCancel(ContractModel):
    timer_id: UUID
    household_id: UUID
    session_id: UUID
    subject_id: UUID | None
    idempotency_key: UUID


class TimerView(ContractModel):
    timer_id: UUID
    household_id: UUID
    session_id: UUID
    subject_id: UUID | None
    created_at: AwareDatetime
    due_at: AwareDatetime
    duration_seconds: Annotated[int, Field(ge=1, le=86_400)]
    state: TimerState
    version: Annotated[int, Field(ge=1)]
    claim_id: UUID | None = None
    claimed_at: AwareDatetime | None = None
    announcement_receipt_id: UUID | None = None
    terminal_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def exact_state_shape(self) -> Self:
        if self.due_at <= self.created_at or self.due_at - self.created_at != timedelta(
            seconds=self.duration_seconds
        ):
            raise ValueError("timer due time mismatch")
        transition_shape = (
            self.claim_id is not None,
            self.claimed_at is not None,
            self.announcement_receipt_id is not None,
            self.terminal_at is not None,
        )
        expected = {
            "scheduled": (False, False, False, False),
            "announcing": (True, True, False, False),
            "announced": (True, True, True, True),
            "missed": (True, True, False, True),
            "cancelled": (False, False, False, True),
        }[self.state]
        if transition_shape != expected:
            raise ValueError("timer state shape mismatch")
        return self


def new_timer(request: TimerCreate, now: datetime) -> TimerView:
    if type(request) is not TimerCreate:
        raise TypeError("timer request must be an exact TimerCreate")
    if type(now) is not datetime or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("timer clock must be timezone-aware")
    created_at = now.astimezone(UTC)
    return TimerView(
        timer_id=request.timer_id,
        household_id=request.household_id,
        session_id=request.session_id,
        subject_id=request.subject_id,
        created_at=created_at,
        due_at=created_at + timedelta(seconds=request.duration_seconds),
        duration_seconds=request.duration_seconds,
        state="scheduled",
        version=1,
    )
