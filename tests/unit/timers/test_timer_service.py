from __future__ import annotations

from datetime import UTC, datetime
from typing import cast
from uuid import uuid4

import pytest
import rfc8785
from rfc8785._impl import _Value as Rfc8785Value
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.domain.timer import TimerCreate
from tuntun_core.services.actions.parameter_binding import (
    ActionParameterBindingVerifier,
    timer_create_parameters,
)
from tuntun_core.services.timers.service import TimerService
from tuntun_testing.fake_clock import FakeClock

ACTION_KEY = bytes(range(1, 33))
ACTION_KEY_ID = "timer-action-test-v1"
NOW = datetime(2026, 9, 4, tzinfo=UTC)


class _NeverFactory:
    def __call__(self):
        raise AssertionError("unit-of-work factory must not be opened")


class _NeverCommitter:
    def commit_private(self, purpose: str, payload: bytes):
        raise AssertionError("commitment must not be created before binding validation")


class _NeverAudit:
    async def append(self, uow, draft):
        raise AssertionError("audit must not run before binding validation")


class _NeverRepository:
    pass


class _SpyUnitOfWork:
    def __init__(self) -> None:
        self.reads = 0

    async def run_sync(self, operation):
        self.reads += 1
        raise AssertionError("timer storage must not be touched")


def _request() -> TimerCreate:
    return TimerCreate(
        timer_id=uuid4(),
        household_id=uuid4(),
        session_id=uuid4(),
        subject_id=uuid4(),
        duration_seconds=60,
        label="tea",
        idempotency_key=uuid4(),
    )


def _binding(request: TimerCreate) -> ActionBinding:
    parameters = timer_create_parameters(request)
    return ActionBinding(
        household_id=request.household_id,
        proposal_id=uuid4(),
        turn_id=uuid4(),
        idempotency_key=request.idempotency_key,
        action_name="timer.create",
        resource_type="timer",
        resource_id=request.timer_id,
        parameter_commitment=commit_private(
            ACTION_KEY,
            ACTION_KEY_ID,
            "action.parameters",
            rfc8785.dumps(cast(Rfc8785Value, parameters)),
        ),
        policy_version="phase1-test-v1",
        session_id=request.session_id,
        subject_id=request.subject_id,
    )


def _auth(request: TimerCreate) -> AuthContext:
    return AuthContext(
        grant_id=uuid4(),
        subject_id=request.subject_id,
        binding=_binding(request),
        assurance=AssuranceLevel.CONFIRMED,
        assurance_source="explicit_confirmation",
        consumed_at=NOW,
    )


def _service() -> TimerService:
    return TimerService(
        _NeverFactory(),  # type: ignore[arg-type]
        FakeClock(NOW),
        ActionParameterBindingVerifier(ACTION_KEY, key_id=ACTION_KEY_ID),
        _NeverCommitter(),
        _NeverCommitter(),
        _NeverAudit(),
        _NeverRepository(),  # type: ignore[arg-type]
    )


@pytest.mark.asyncio
async def test_standalone_timer_create_cannot_bypass_action_executor() -> None:
    with pytest.raises(
        PermissionError,
        match="timer mutation requires ActionExecutor transaction",
    ):
        await _service().create(_request())


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mutation",
    (
        {"duration_seconds": 61},
        {"label": "coffee"},
    ),
)
async def test_timer_payload_substitution_denies_before_storage(
    mutation: dict[str, object],
) -> None:
    original = _request()
    substituted = original.model_copy(update=mutation)
    uow = _SpyUnitOfWork()

    with pytest.raises(PermissionError, match="action_parameter_commitment_mismatch"):
        await _service().create_in_uow(  # type: ignore[arg-type]
            uow,
            substituted,
            _auth(original),
        )

    assert uow.reads == 0


@pytest.mark.asyncio
async def test_timer_resource_substitution_denies_before_storage() -> None:
    original = _request()
    substituted = original.model_copy(update={"timer_id": uuid4()})
    uow = _SpyUnitOfWork()

    with pytest.raises(PermissionError, match="action_binding_scope_mismatch"):
        await _service().create_in_uow(  # type: ignore[arg-type]
            uow,
            substituted,
            _auth(original),
        )

    assert uow.reads == 0


@pytest.mark.asyncio
async def test_identified_only_timer_create_requires_explicit_confirmation() -> None:
    request = _request()
    uow = _SpyUnitOfWork()
    auth = AuthContext(
        grant_id=None,
        subject_id=request.subject_id,
        binding=_binding(request),
        assurance=AssuranceLevel.IDENTIFIED,
        assurance_source="identity",
        consumed_at=NOW,
    )

    with pytest.raises(PermissionError, match="timer_confirmation_required"):
        await _service().create_in_uow(uow, request, auth)  # type: ignore[arg-type]

    assert uow.reads == 0
