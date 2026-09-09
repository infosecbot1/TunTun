from __future__ import annotations

import asyncio
from typing import Any
from uuid import UUID

import pytest
from tuntun_contracts.base import canonical_bytes, parse_contract_json
from tuntun_contracts.reachy_disclosure import (
    GuestDisclosurePresentationReceiptV1,
    GuestDisclosurePresentationRequestV1,
)
from tuntun_contracts.reachy_wire import MAX_CONTROL_PAYLOAD_BYTES
from tuntun_core.adapters.reachy.current_session import (
    CoreDisconnectSafetyFacade,
    CurrentReachySessionChannel,
)
from tuntun_core.adapters.reachy.guest_disclosure import (
    ReachyGuestDisclosureCollector,
    ReachyGuestDisclosurePresentations,
)

HOUSEHOLD_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
DEVICE_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
SESSION_ID = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
OTHER_SESSION_ID = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")
RECEIPT_IDS = (
    UUID("10000000-0000-4000-8000-000000000001"),
    UUID("10000000-0000-4000-8000-000000000002"),
    UUID("10000000-0000-4000-8000-000000000003"),
)
PURPOSES = ("cloud_stt", "cloud_reasoning", "cloud_tts")
DISCLOSURE_VERSION = "phase1-disclosure-v1"
UNAVAILABLE = "reachy_guest_disclosure_collection_unavailable"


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
    def __init__(self, *, mode: str = "valid") -> None:
        self.mode = mode
        self.requests: list[GuestDisclosurePresentationRequestV1] = []

    async def exchange_signed(self, *, purpose: str, payload: bytes) -> bytes:
        assert purpose == "reachy.guest_disclosure.v1"
        request = parse_contract_json(
            GuestDisclosurePresentationRequestV1,
            payload,
            max_bytes=MAX_CONTROL_PAYLOAD_BYTES,
            require_canonical=True,
        )
        self.requests.append(request)
        index = PURPOSES.index(request.purpose)
        receipt = GuestDisclosurePresentationReceiptV1(
            schema_version="tuntun.reachy-guest-disclosure-presentation-receipt.v1",
            presentation_receipt_id=(
                RECEIPT_IDS[0] if self.mode == "duplicate" else RECEIPT_IDS[index]
            ),
            household_id=HOUSEHOLD_ID,
            device_id=DEVICE_ID,
            session_id=request.session_id,
            purpose=request.purpose,
            disclosure_version=DISCLOSURE_VERSION,
        )
        if self.mode == "wrong_household":
            receipt = receipt.model_copy(update={"household_id": OTHER_SESSION_ID})
        elif self.mode == "wrong_device":
            receipt = receipt.model_copy(update={"device_id": OTHER_SESSION_ID})
        elif self.mode == "wrong_session":
            receipt = receipt.model_copy(update={"session_id": OTHER_SESSION_ID})
        elif self.mode == "wrong_purpose":
            receipt = receipt.model_copy(update={"purpose": "cloud_tts"})
        elif self.mode == "wrong_version":
            receipt = receipt.model_copy(update={"disclosure_version": "other-v1"})
        elif self.mode == "zero_receipt":
            receipt = receipt.model_copy(update={"presentation_receipt_id": UUID(int=0)})
        elif self.mode == "system_exit":
            raise SystemExit("process control")
        body = canonical_bytes(receipt)
        return b" " + body if self.mode == "noncanonical" else body


class _SerializingSession(_Session):
    def __init__(self) -> None:
        super().__init__()
        self.first_entered = asyncio.Event()
        self.release_first = asyncio.Event()
        self._blocked_once = False

    async def exchange_signed(self, *, purpose: str, payload: bytes) -> bytes:
        if not self._blocked_once:
            self._blocked_once = True
            request = parse_contract_json(
                GuestDisclosurePresentationRequestV1,
                payload,
                max_bytes=MAX_CONTROL_PAYLOAD_BYTES,
                require_canonical=True,
            )
            self.requests.append(request)
            self.first_entered.set()
            await self.release_first.wait()
            receipt = GuestDisclosurePresentationReceiptV1(
                schema_version="tuntun.reachy-guest-disclosure-presentation-receipt.v1",
                presentation_receipt_id=RECEIPT_IDS[0],
                household_id=HOUSEHOLD_ID,
                device_id=DEVICE_ID,
                session_id=request.session_id,
                purpose=request.purpose,
                disclosure_version=DISCLOSURE_VERSION,
            )
            return canonical_bytes(receipt)
        return await super().exchange_signed(purpose=purpose, payload=payload)


async def _collect(
    collector: ReachyGuestDisclosureCollector,
    *,
    session_id: UUID = SESSION_ID,
) -> ReachyGuestDisclosurePresentations:
    return await collector.collect_presentations(
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=session_id,
        disclosure_version=DISCLOSURE_VERSION,
    )


@pytest.mark.asyncio
async def test_collector_can_collect_one_exact_purpose_for_interleaved_consent() -> None:
    session = _Session()
    collector = ReachyGuestDisclosureCollector(await _channel(session))

    result = await collector.collect_presentation(
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=SESSION_ID,
        purpose="cloud_reasoning",
        disclosure_version=DISCLOSURE_VERSION,
    )

    assert result == ("cloud_reasoning", RECEIPT_IDS[1])
    assert [request.purpose for request in session.requests] == ["cloud_reasoning"]


@pytest.mark.asyncio
async def test_single_presentation_rejects_unknown_purpose_before_transport() -> None:
    session = _Session()
    collector = ReachyGuestDisclosureCollector(await _channel(session))

    with pytest.raises(PermissionError, match=f"^{UNAVAILABLE}$"):
        await collector.collect_presentation(
            household_id=HOUSEHOLD_ID,
            device_id=DEVICE_ID,
            context_session_id=SESSION_ID,
            purpose="web_search",  # type: ignore[arg-type]
            disclosure_version=DISCLOSURE_VERSION,
        )

    assert session.requests == []


def test_collector_requires_the_production_current_session_channel() -> None:
    with pytest.raises(TypeError, match="current Reachy session channel required"):
        ReachyGuestDisclosureCollector(object())  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_collector_requests_exact_order_and_returns_bound_unique_receipts() -> None:
    session = _Session()
    collector = ReachyGuestDisclosureCollector(await _channel(session))

    result = await _collect(collector)

    assert type(result) is ReachyGuestDisclosurePresentations
    assert result.presentations == tuple(zip(PURPOSES, RECEIPT_IDS, strict=True))
    assert tuple(request.purpose for request in session.requests) == PURPOSES
    assert all(request.household_id == HOUSEHOLD_ID for request in session.requests)
    assert all(request.device_id == DEVICE_ID for request in session.requests)
    assert all(request.session_id == SESSION_ID for request in session.requests)
    assert all(request.disclosure_version == DISCLOSURE_VERSION for request in session.requests)
    assert repr(result) == "ReachyGuestDisclosurePresentations()"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mode",
    (
        "wrong_household",
        "wrong_device",
        "wrong_session",
        "wrong_purpose",
        "wrong_version",
        "zero_receipt",
        "duplicate",
        "noncanonical",
    ),
)
async def test_collector_rejects_unbound_replayed_or_noncanonical_receipts(mode: str) -> None:
    session = _Session(mode=mode)
    collector = ReachyGuestDisclosureCollector(await _channel(session))

    with pytest.raises(PermissionError) as caught:
        await _collect(collector)

    assert str(caught.value) == UNAVAILABLE
    assert caught.value.__cause__ is None
    if mode == "duplicate":
        assert len(session.requests) == 2


@pytest.mark.asyncio
async def test_collector_fails_closed_when_authenticated_session_is_unavailable() -> None:
    channel = await _channel(_Session())
    await channel.withdraw_authority()
    collector = ReachyGuestDisclosureCollector(channel)

    with pytest.raises(PermissionError) as caught:
        await _collect(collector)

    assert str(caught.value) == UNAVAILABLE


@pytest.mark.asyncio
async def test_collector_serializes_whole_three_purpose_ceremonies() -> None:
    session = _SerializingSession()
    collector = ReachyGuestDisclosureCollector(await _channel(session))
    first = asyncio.create_task(_collect(collector, session_id=SESSION_ID))
    await session.first_entered.wait()
    second = asyncio.create_task(_collect(collector, session_id=OTHER_SESSION_ID))
    await asyncio.sleep(0)
    await asyncio.sleep(0)

    assert [request.session_id for request in session.requests] == [SESSION_ID]

    session.release_first.set()
    await asyncio.gather(first, second)
    assert [request.session_id for request in session.requests] == [
        SESSION_ID,
        SESSION_ID,
        SESSION_ID,
        OTHER_SESSION_ID,
        OTHER_SESSION_ID,
        OTHER_SESSION_ID,
    ]


@pytest.mark.asyncio
async def test_collector_preserves_cancellation_and_releases_serialization_lock() -> None:
    session = _SerializingSession()
    collector = ReachyGuestDisclosureCollector(await _channel(session))
    cancelled = asyncio.create_task(_collect(collector))
    await session.first_entered.wait()
    cancelled.cancel()
    with pytest.raises(asyncio.CancelledError):
        await cancelled

    session.release_first.set()
    result = await _collect(collector, session_id=OTHER_SESSION_ID)
    assert type(result) is ReachyGuestDisclosurePresentations


@pytest.mark.asyncio
async def test_collector_preserves_process_control_exceptions() -> None:
    collector = ReachyGuestDisclosureCollector(await _channel(_Session(mode="system_exit")))

    with pytest.raises(SystemExit, match="process control"):
        await _collect(collector)


@pytest.mark.parametrize(
    "overrides",
    (
        {"household_id": UUID(int=0)},
        {"device_id": UUID(int=0)},
        {"context_session_id": UUID(int=0)},
        {"disclosure_version": " bad"},
    ),
)
@pytest.mark.asyncio
async def test_collector_rejects_invalid_scope_before_transport(
    overrides: dict[str, Any],
) -> None:
    session = _Session()
    collector = ReachyGuestDisclosureCollector(await _channel(session))
    arguments: dict[str, Any] = {
        "household_id": HOUSEHOLD_ID,
        "device_id": DEVICE_ID,
        "context_session_id": SESSION_ID,
        "disclosure_version": DISCLOSURE_VERSION,
    }
    arguments.update(overrides)

    with pytest.raises(PermissionError, match=UNAVAILABLE):
        await collector.collect_presentations(**arguments)

    assert session.requests == []
