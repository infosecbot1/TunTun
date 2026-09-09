from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import UUID

import pytest
from pydantic import ValidationError
from tuntun_contracts.base import canonical_bytes, parse_contract_json
from tuntun_contracts.reachy_disclosure import (
    GuestConsentChallengeRequestV1,
    GuestConsentChallengeResponseV1,
    GuestConsentDecision,
)
from tuntun_contracts.reachy_wire import MAX_CONTROL_PAYLOAD_BYTES
from tuntun_core.adapters.reachy.current_session import (
    CoreDisconnectSafetyFacade,
    CurrentReachySessionChannel,
)
from tuntun_core.adapters.reachy.guest_consent import ReachyGuestConsentResponseCollector
from tuntun_core.domain.profile import GuestDisclosureChallenge
from tuntun_edge.reachy.client import GuestConsentListener, ReachyClient

HOUSEHOLD_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
DEVICE_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
SESSION_ID = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
CHALLENGE_ID = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")
PRESENTATION_ID = UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee")
OTHER_ID = UUID("ffffffff-ffff-4fff-8fff-ffffffffffff")
NOW = datetime(2026, 9, 9, 12, tzinfo=UTC)
EXPIRES = NOW + timedelta(seconds=20)
UNAVAILABLE = "reachy_guest_consent_response_unavailable"


def _challenge() -> GuestDisclosureChallenge:
    return GuestDisclosureChallenge(
        id=CHALLENGE_ID,
        household_id=HOUSEHOLD_ID,
        session_id=SESSION_ID,
        purpose="cloud_stt",
        disclosure_version="phase1-disclosure-v1",
        state="open",
        issued_at=NOW,
        expires_at=EXPIRES,
        consumed_at=None,
        presentation_receipt_id=PRESENTATION_ID,
        commitment_key_id="guest-consent-v1",
        challenge_hmac=b"c" * 32,
    )


def _request() -> GuestConsentChallengeRequestV1:
    return GuestConsentChallengeRequestV1(
        schema_version="tuntun.reachy-guest-consent-challenge-request.v1",
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        session_id=SESSION_ID,
        challenge_id=CHALLENGE_ID,
        presentation_receipt_id=PRESENTATION_ID,
        purpose="cloud_stt",
        disclosure_version="phase1-disclosure-v1",
        issued_at=NOW,
        expires_at=EXPIRES,
    )


def _response(
    decision: GuestConsentDecision = "yes",
) -> GuestConsentChallengeResponseV1:
    request = _request()
    return GuestConsentChallengeResponseV1(
        schema_version="tuntun.reachy-guest-consent-challenge-response.v1",
        household_id=request.household_id,
        device_id=request.device_id,
        session_id=request.session_id,
        challenge_id=request.challenge_id,
        presentation_receipt_id=request.presentation_receipt_id,
        purpose=request.purpose,
        disclosure_version=request.disclosure_version,
        decision=decision,
    )


def test_guest_consent_contracts_are_canonical_and_exactly_bound() -> None:
    request = parse_contract_json(
        GuestConsentChallengeRequestV1,
        canonical_bytes(_request()),
        max_bytes=2_048,
        require_canonical=True,
    )
    response = parse_contract_json(
        GuestConsentChallengeResponseV1,
        canonical_bytes(_response()),
        max_bytes=2_048,
        require_canonical=True,
    )

    assert request == _request()
    assert response == _response()


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("household_id", UUID(int=0)),
        ("device_id", UUID(int=0)),
        ("session_id", UUID(int=0)),
        ("challenge_id", UUID(int=0)),
        ("presentation_receipt_id", UUID(int=0)),
        ("expires_at", NOW),
        ("expires_at", NOW - timedelta(microseconds=1)),
        ("expires_at", NOW + timedelta(minutes=2, microseconds=1)),
    ),
)
def test_guest_consent_request_rejects_invalid_scope_or_window(
    field: str,
    value: object,
) -> None:
    values = _request().model_dump(mode="python")
    values[field] = value

    with pytest.raises(ValidationError):
        GuestConsentChallengeRequestV1(**values)


@pytest.mark.parametrize("decision", ("yes", "no", "silence", "ambiguous"))
def test_guest_consent_response_accepts_only_closed_normalized_decisions(
    decision: GuestConsentDecision,
) -> None:
    assert _response(decision).decision == decision

    values = _response().model_dump(mode="python")
    values["decision"] = "haan"
    with pytest.raises(ValidationError):
        GuestConsentChallengeResponseV1(**values)


async def _unused_cancel(turn_id: UUID, reason: str) -> None:
    del turn_id, reason


async def _channel(session: object) -> CurrentReachySessionChannel:
    channel = CurrentReachySessionChannel(
        safety=CoreDisconnectSafetyFacade(
            active_turn_id=lambda: None,
            cancel_turn=_unused_cancel,
        )
    )
    await channel.publish(DEVICE_ID, session)
    return channel


class _Session:
    def __init__(
        self,
        *,
        decision: GuestConsentDecision = "yes",
        mutation: str | None = None,
        failure: BaseException | None = None,
    ) -> None:
        self.decision = decision
        self.mutation = mutation
        self.failure = failure
        self.requests: list[GuestConsentChallengeRequestV1] = []

    async def exchange_signed(self, *, purpose: str, payload: bytes) -> bytes:
        assert purpose == "reachy.guest_consent.v1"
        request = parse_contract_json(
            GuestConsentChallengeRequestV1,
            payload,
            max_bytes=MAX_CONTROL_PAYLOAD_BYTES,
            require_canonical=True,
        )
        self.requests.append(request)
        if self.failure is not None:
            raise self.failure
        response = _response(self.decision)
        replacements_by_mutation: dict[str, dict[str, object]] = {
            "wrong_household": {"household_id": OTHER_ID},
            "wrong_device": {"device_id": OTHER_ID},
            "wrong_session": {"session_id": OTHER_ID},
            "wrong_challenge": {"challenge_id": OTHER_ID},
            "wrong_presentation": {"presentation_receipt_id": OTHER_ID},
            "wrong_purpose": {"purpose": "cloud_tts"},
            "wrong_version": {"disclosure_version": "other-v1"},
        }
        replacements = replacements_by_mutation.get(self.mutation or "", {})
        response = response.model_copy(update=replacements)
        body = canonical_bytes(response)
        return b" " + body if self.mutation == "noncanonical" else body


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("decision", "expected"),
    (
        ("yes", "yes"),
        ("no", "no"),
        ("silence", "no"),
        ("ambiguous", "no"),
    ),
)
async def test_core_collector_returns_only_normalized_yes_or_no(
    decision: GuestConsentDecision,
    expected: str,
) -> None:
    session = _Session(decision=decision)
    collector = ReachyGuestConsentResponseCollector(await _channel(session))

    result = await collector.collect_response(
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=SESSION_ID,
        challenge=_challenge(),
        disclosure_version="phase1-disclosure-v1",
    )

    assert result == expected
    assert session.requests == [_request()]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mutation",
    (
        "wrong_household",
        "wrong_device",
        "wrong_session",
        "wrong_challenge",
        "wrong_presentation",
        "wrong_purpose",
        "wrong_version",
        "noncanonical",
    ),
)
async def test_core_collector_rejects_mismatched_or_noncanonical_response(
    mutation: str,
) -> None:
    collector = ReachyGuestConsentResponseCollector(await _channel(_Session(mutation=mutation)))

    with pytest.raises(PermissionError, match=f"^{UNAVAILABLE}$") as captured:
        await collector.collect_response(
            household_id=HOUSEHOLD_ID,
            device_id=DEVICE_ID,
            context_session_id=SESSION_ID,
            challenge=_challenge(),
            disclosure_version="phase1-disclosure-v1",
        )

    assert captured.value.__cause__ is None


@pytest.mark.asyncio
async def test_core_collector_rejects_non_open_or_mismatched_challenge_before_transport() -> None:
    for challenge in (
        _challenge().model_copy(update={"state": "accepted"}),
        _challenge().model_copy(update={"household_id": OTHER_ID}),
        _challenge().model_copy(update={"session_id": OTHER_ID}),
        _challenge().model_copy(update={"disclosure_version": "other-v1"}),
    ):
        session = _Session()
        collector = ReachyGuestConsentResponseCollector(await _channel(session))

        with pytest.raises(PermissionError, match=f"^{UNAVAILABLE}$"):
            await collector.collect_response(
                household_id=HOUSEHOLD_ID,
                device_id=DEVICE_ID,
                context_session_id=SESSION_ID,
                challenge=challenge,
                disclosure_version="phase1-disclosure-v1",
            )

        assert session.requests == []


@pytest.mark.asyncio
async def test_core_collector_preserves_cancellation_and_process_control() -> None:
    for failure in (asyncio.CancelledError(), SystemExit(7)):
        collector = ReachyGuestConsentResponseCollector(await _channel(_Session(failure=failure)))

        with pytest.raises(type(failure)):
            await collector.collect_response(
                household_id=HOUSEHOLD_ID,
                device_id=DEVICE_ID,
                context_session_id=SESSION_ID,
                challenge=_challenge(),
                disclosure_version="phase1-disclosure-v1",
            )


class _Listener:
    def __init__(
        self,
        decision: object = "yes",
        *,
        block: bool = False,
    ) -> None:
        self.decision = decision
        self.block = block
        self.started = asyncio.Event()
        self.requests: list[GuestConsentChallengeRequestV1] = []

    async def listen_for_guest_consent(
        self,
        request: GuestConsentChallengeRequestV1,
    ) -> object:
        self.requests.append(request)
        self.started.set()
        if self.block:
            await asyncio.Event().wait()
        return self.decision


class _Daemon:
    def __getattr__(self, name: str) -> Any:
        raise AssertionError(name)


class _Buffers:
    async def clear(self) -> None:
        raise AssertionError("not used")


@dataclass(frozen=True, slots=True)
class _Clock:
    current: datetime = NOW

    def now(self) -> datetime:
        return self.current


class _SequenceClock:
    def __init__(self, *values: datetime) -> None:
        self._values = list(values)

    def now(self) -> datetime:
        if not self._values:
            raise AssertionError("unexpected clock read")
        return self._values.pop(0)


@pytest.mark.asyncio
@pytest.mark.parametrize("decision", ("yes", "no", "silence", "ambiguous"))
async def test_edge_handler_returns_only_bound_normalized_decision(
    decision: GuestConsentDecision,
) -> None:
    listener = _Listener(decision)
    handler = ReachyClient(
        _Daemon(),
        _Buffers(),
        _Clock(),
        guest_consent_listener=cast(GuestConsentListener, listener),
    )

    body = await handler.control("reachy.guest_consent.v1", canonical_bytes(_request()))

    assert parse_contract_json(
        GuestConsentChallengeResponseV1,
        body,
        max_bytes=2_048,
        require_canonical=True,
    ) == _response(decision)
    assert listener.requests == [_request()]


@pytest.mark.asyncio
async def test_edge_handler_rejects_missing_invalid_or_expired_listener_result() -> None:
    cases = (
        (None, _Clock()),
        (cast(GuestConsentListener, _Listener("haan")), _Clock()),
        (cast(GuestConsentListener, _Listener("yes")), _Clock(NOW - timedelta(microseconds=1))),
        (cast(GuestConsentListener, _Listener("yes")), _Clock(EXPIRES)),
    )
    for listener, clock in cases:
        handler = ReachyClient(
            _Daemon(),
            _Buffers(),
            clock,
            guest_consent_listener=listener,
        )

        with pytest.raises(PermissionError):
            await handler.control("reachy.guest_consent.v1", canonical_bytes(_request()))


@pytest.mark.asyncio
async def test_edge_rejects_decision_completed_after_challenge_expiry() -> None:
    listener = _Listener("yes")
    handler = ReachyClient(
        _Daemon(),
        _Buffers(),
        _SequenceClock(NOW, EXPIRES),
        guest_consent_listener=cast(GuestConsentListener, listener),
    )

    with pytest.raises(PermissionError, match="expired"):
        await handler.control("reachy.guest_consent.v1", canonical_bytes(_request()))


@pytest.mark.asyncio
async def test_edge_listener_timeout_and_cancellation_emit_no_response() -> None:
    listener = _Listener(block=True)
    handler = ReachyClient(
        _Daemon(),
        _Buffers(),
        _Clock(),
        guest_consent_listener=cast(GuestConsentListener, listener),
        guest_consent_timeout=0.001,
    )
    with pytest.raises(TimeoutError):
        await handler.control("reachy.guest_consent.v1", canonical_bytes(_request()))

    listener = _Listener(block=True)
    handler = ReachyClient(
        _Daemon(),
        _Buffers(),
        _Clock(),
        guest_consent_listener=cast(GuestConsentListener, listener),
    )
    task = asyncio.create_task(
        handler.control("reachy.guest_consent.v1", canonical_bytes(_request()))
    )
    await listener.started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
