from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pydantic import ValidationError
from tuntun_contracts.base import (
    ContractParseError,
    Sensitivity,
    canonical_bytes,
    parse_contract_json,
)
from tuntun_contracts.events import (
    GuestDisclosurePresentedPayload,
    SignedEventEnvelope,
)
from tuntun_contracts.reachy_control import verify_envelope
from tuntun_contracts.reachy_disclosure import (
    GuestConsentChallengeRequestV1,
    GuestConsentChallengeResponseV1,
    GuestConsentDecision,
    GuestDisclosurePresentationReceiptV1,
    GuestDisclosurePresentationRequestV1,
)
from tuntun_contracts.reachy_wire import (
    FramePurpose,
    SignedControlFrameV1,
    authenticate_control_frame,
    decode_control_payload,
    sign_control_frame,
)
from tuntun_edge.reachy.client import (
    GuestDisclosurePresenter,
    ReachyClient,
)
from tuntun_edge.transport.websocket import EdgeReachyConnection

HOUSEHOLD_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
DEVICE_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
SESSION_ID = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
RECEIPT_ID = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")
REQUEST_ID = UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee")
NOW = datetime(2026, 9, 9, 12, tzinfo=UTC)
NONCE = bytes(range(32))
HMAC_ROOT = bytes(range(32, 64))
EDGE_SIGNING_KEY_ID = "ed25519:reachy-edge:v1"
CORE_SIGNING_KEY_ID = "ed25519:reachy-core:v1"
HMAC_KEY_ID = "reachy-frame-hmac:v1"
TLS_PEER_SHA256 = "a" * 64


def _request() -> GuestDisclosurePresentationRequestV1:
    return GuestDisclosurePresentationRequestV1(
        schema_version="tuntun.reachy-guest-disclosure-presentation-request.v1",
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        session_id=SESSION_ID,
        purpose="cloud_stt",
        disclosure_version="phase1-disclosure-v1",
    )


def _consent_request() -> GuestConsentChallengeRequestV1:
    return GuestConsentChallengeRequestV1(
        schema_version="tuntun.reachy-guest-consent-challenge-request.v1",
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        session_id=SESSION_ID,
        challenge_id=RECEIPT_ID,
        presentation_receipt_id=REQUEST_ID,
        purpose="cloud_stt",
        disclosure_version="phase1-disclosure-v1",
        issued_at=NOW,
        expires_at=NOW + timedelta(seconds=20),
    )


def test_guest_disclosure_request_and_receipt_have_canonical_exact_scope() -> None:
    request = _request()
    decoded = parse_contract_json(
        GuestDisclosurePresentationRequestV1,
        canonical_bytes(request),
        max_bytes=2_048,
        require_canonical=True,
    )
    receipt = GuestDisclosurePresentationReceiptV1(
        schema_version="tuntun.reachy-guest-disclosure-presentation-receipt.v1",
        presentation_receipt_id=RECEIPT_ID,
        household_id=decoded.household_id,
        device_id=decoded.device_id,
        session_id=decoded.session_id,
        purpose=decoded.purpose,
        disclosure_version=decoded.disclosure_version,
    )

    assert (
        parse_contract_json(
            GuestDisclosurePresentationReceiptV1,
            canonical_bytes(receipt),
            max_bytes=2_048,
            require_canonical=True,
        )
        == receipt
    )


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("household_id", UUID(int=0)),
        ("device_id", UUID(int=0)),
        ("session_id", UUID(int=0)),
    ),
)
def test_guest_disclosure_request_rejects_zero_scope_identifiers(
    field: str,
    value: object,
) -> None:
    values = _request().model_dump(mode="python")
    values[field] = value

    with pytest.raises(ValidationError):
        GuestDisclosurePresentationRequestV1(**values)


def test_guest_disclosure_receipt_rejects_zero_edge_generated_identifier() -> None:
    with pytest.raises(ValidationError):
        GuestDisclosurePresentationReceiptV1(
            schema_version="tuntun.reachy-guest-disclosure-presentation-receipt.v1",
            presentation_receipt_id=UUID(int=0),
            household_id=HOUSEHOLD_ID,
            device_id=DEVICE_ID,
            session_id=SESSION_ID,
            purpose="cloud_stt",
            disclosure_version="phase1-disclosure-v1",
        )


@dataclass(frozen=True, slots=True)
class _Keys:
    signer: Ed25519PrivateKey
    signing_key_id: str
    hmac_root: bytes = HMAC_ROOT
    hmac_key_id: str = HMAC_KEY_ID

    @property
    def public_key(self) -> Any:
        return self.signer.public_key()


class _InboundKeys:
    def __init__(self, keys: _Keys) -> None:
        self.keys = keys

    async def resolve_frame(self, *_args: object, **_kwargs: object) -> _Keys:
        return self.keys

    async def current_outbound(self, *_args: object, **_kwargs: object) -> _Keys:
        return self.keys


class _State:
    def __init__(self) -> None:
        self.events: list[tuple[object, ...]] = []

    async def accept_inbound(self, *args: object) -> None:
        self.events.append(("accept", *args))

    async def reserve_event_envelope_sequence(
        self,
        correlation_id: UUID,
        purpose: str = "reachy.event.v1",
    ) -> int:
        self.events.append(("reserve_event", correlation_id, purpose))
        return 1

    async def reserve_outbound(
        self,
        correlation_id: UUID,
        purpose: str,
        kind: str,
    ) -> int:
        self.events.append(("reserve", correlation_id, purpose, kind))
        return 2

    async def accept_response(self, *_args: object) -> None:
        raise AssertionError("not a response")

    async def complete(self, correlation_id: UUID) -> None:
        self.events.append(("complete", correlation_id))

    async def abandon_connection(self, *_args: object) -> None:
        return None


class _Socket:
    def __init__(self, messages: tuple[str | bytes, ...]) -> None:
        self.messages = list(messages)
        self.sent: list[str | bytes] = []

    @property
    def subprotocol(self) -> str | None:
        return "tuntun.reachy.v1"

    @property
    def transport(self) -> Any:
        return None

    async def recv(self) -> str | bytes:
        return await self.__anext__()

    async def send(self, message: str | bytes) -> None:
        self.sent.append(message)

    async def close(self, *, code: int = 1000, reason: str = "") -> None:
        del code, reason

    def ping(self, payload: bytes) -> asyncio.Future[None]:
        del payload
        future: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        future.set_result(None)
        return future

    def __aiter__(self) -> _Socket:
        return self

    async def __anext__(self) -> str | bytes:
        if not self.messages:
            raise StopAsyncIteration
        return self.messages.pop(0)


class _Presenter:
    def __init__(self) -> None:
        self.requests: list[GuestDisclosurePresentationRequestV1] = []

    async def present_disclosure(
        self,
        request: GuestDisclosurePresentationRequestV1,
    ) -> bool:
        self.requests.append(request)
        return True


class _DecliningPresenter:
    async def present_disclosure(
        self,
        request: GuestDisclosurePresentationRequestV1,
    ) -> bool:
        del request
        return False


class _HangingPresenter:
    def __init__(self) -> None:
        self.started = asyncio.Event()

    async def present_disclosure(
        self,
        request: GuestDisclosurePresentationRequestV1,
    ) -> bool:
        del request
        self.started.set()
        await asyncio.Event().wait()
        return True


class _ConsentListener:
    def __init__(self, decision: GuestConsentDecision) -> None:
        self._decision = decision
        self.requests: list[GuestConsentChallengeRequestV1] = []

    async def listen_for_guest_consent(
        self,
        request: GuestConsentChallengeRequestV1,
    ) -> GuestConsentDecision:
        self.requests.append(request)
        return self._decision


class _Daemon:
    def __getattr__(self, name: str) -> Any:
        raise AssertionError(name)


class _Buffers:
    async def clear(self) -> None:
        raise AssertionError("not used")


@dataclass(frozen=True, slots=True)
class _Clock:
    def now(self) -> datetime:
        return NOW


@dataclass(frozen=True, slots=True)
class _NaiveClock:
    def now(self) -> datetime:
        return NOW.replace(tzinfo=None)


class _Handler:
    def __init__(self, response: bytes) -> None:
        self.response = response

    async def control(self, purpose: str, payload: bytes) -> bytes:
        del purpose, payload
        return self.response

    async def media(self, frame: bytes) -> None:
        del frame


class _FailingSendSocket(_Socket):
    async def send(self, message: str | bytes) -> None:
        del message
        raise OSError("send failed")


def _outer_request(
    core_keys: _Keys,
    *,
    purpose: FramePurpose = "reachy.guest_disclosure.v1",
    payload: bytes | None = None,
) -> SignedControlFrameV1:
    return sign_control_frame(
        core_keys.signer,
        core_keys.hmac_root,
        signing_key_id=core_keys.signing_key_id,
        hmac_key_id=core_keys.hmac_key_id,
        direction="core_to_edge",
        kind="request",
        connection_nonce=NONCE,
        sequence=1,
        correlation_id=REQUEST_ID,
        purpose=purpose,
        payload=canonical_bytes(_request()) if payload is None else payload,
    )


def _connection(
    *,
    socket: _Socket,
    state: _State,
    handler: Any,
    core_keys: _Keys,
    edge_keys: _Keys,
    clock: Any = None,
) -> EdgeReachyConnection:
    return EdgeReachyConnection(
        socket=socket,
        connection_nonce=NONCE,
        outbound_keys=edge_keys,
        inbound_key_resolver=_InboundKeys(core_keys),
        state=state,
        handler=handler,
        negotiated_tls_version="TLSv1.3",
        peer_leaf_sha256=TLS_PEER_SHA256,
        client_certificate_sha256="b" * 64,
        clock=_Clock() if clock is None else clock,
        heartbeat_interval=1,
        heartbeat_timeout=0.9,
        socket_close_timeout=1,
    )


@pytest.mark.asyncio
async def test_edge_sends_signed_presentation_event_before_bound_receipt_response() -> None:
    core_keys = _Keys(Ed25519PrivateKey.generate(), CORE_SIGNING_KEY_ID)
    edge_keys = _Keys(Ed25519PrivateKey.generate(), EDGE_SIGNING_KEY_ID)
    presenter = _Presenter()
    handler = ReachyClient(
        _Daemon(),
        _Buffers(),
        _Clock(),
        guest_disclosure_presenter=presenter,
    )
    socket = _Socket((canonical_bytes(_outer_request(core_keys)).decode("utf-8"),))
    state = _State()
    connection = EdgeReachyConnection(
        socket=socket,
        connection_nonce=NONCE,
        outbound_keys=edge_keys,
        inbound_key_resolver=_InboundKeys(core_keys),
        state=state,
        handler=handler,
        negotiated_tls_version="TLSv1.3",
        peer_leaf_sha256=TLS_PEER_SHA256,
        client_certificate_sha256="b" * 64,
        clock=_Clock(),
        heartbeat_interval=1,
        heartbeat_timeout=0.9,
        socket_close_timeout=1,
    )

    with pytest.raises(ConnectionError, match="reachy websocket closed"):
        await connection._receive_loop()

    assert presenter.requests == [_request()]
    assert len(socket.sent) == 2
    event_frame = parse_contract_json(
        SignedControlFrameV1,
        str(socket.sent[0]).encode("utf-8"),
        max_bytes=196_608,
        require_canonical=True,
    )
    response_frame = parse_contract_json(
        SignedControlFrameV1,
        str(socket.sent[1]).encode("utf-8"),
        max_bytes=196_608,
        require_canonical=True,
    )
    for frame in (event_frame, response_frame):
        authenticate_control_frame(
            edge_keys.public_key,
            edge_keys.hmac_root,
            frame,
            expected_signing_key_id=edge_keys.signing_key_id,
            expected_hmac_key_id=edge_keys.hmac_key_id,
            expected_direction="edge_to_core",
            expected_nonce=NONCE,
        )
    assert (event_frame.kind, event_frame.purpose, event_frame.sequence) == (
        "event",
        "reachy.event.v1",
        1,
    )
    assert event_frame.correlation_id == SESSION_ID
    signed_event = parse_contract_json(
        SignedEventEnvelope,
        decode_control_payload(event_frame),
        max_bytes=131_072,
        require_canonical=True,
    )
    event = verify_envelope(
        edge_keys.public_key,
        edge_keys.signing_key_id,
        {edge_keys.hmac_key_id: edge_keys.hmac_root},
        signed_event,
        HOUSEHOLD_ID,
        DEVICE_ID,
        NOW,
    )
    assert event.event_id.int != 0
    assert event.session_id == SESSION_ID
    assert event.correlation_id == SESSION_ID
    assert event.device_sequence == 1
    assert event.sensitivity is Sensitivity.HOUSEHOLD
    assert type(event.payload) is GuestDisclosurePresentedPayload
    assert event.payload.purpose == "cloud_stt"
    assert event.payload.disclosure_version == "phase1-disclosure-v1"

    assert (response_frame.kind, response_frame.purpose, response_frame.sequence) == (
        "response",
        "reachy.guest_disclosure.v1",
        2,
    )
    assert response_frame.correlation_id == REQUEST_ID
    receipt = parse_contract_json(
        GuestDisclosurePresentationReceiptV1,
        decode_control_payload(response_frame),
        max_bytes=2_048,
        require_canonical=True,
    )
    assert receipt.presentation_receipt_id == event.event_id
    assert receipt.household_id == HOUSEHOLD_ID
    assert receipt.device_id == DEVICE_ID
    assert receipt.session_id == SESSION_ID
    assert receipt.purpose == "cloud_stt"
    assert state.events == [
        ("accept", 1, REQUEST_ID, "reachy.guest_disclosure.v1", "request"),
        ("reserve_event", SESSION_ID, "reachy.event.v1"),
        ("reserve", REQUEST_ID, "reachy.guest_disclosure.v1", "response"),
        ("complete", REQUEST_ID),
    ]


@pytest.mark.asyncio
async def test_edge_returns_signed_challenge_bound_guest_consent_response() -> None:
    core_keys = _Keys(Ed25519PrivateKey.generate(), CORE_SIGNING_KEY_ID)
    edge_keys = _Keys(Ed25519PrivateKey.generate(), EDGE_SIGNING_KEY_ID)
    listener = _ConsentListener("yes")
    handler = ReachyClient(
        _Daemon(),
        _Buffers(),
        _Clock(),
        guest_consent_listener=listener,
    )
    request = _outer_request(
        core_keys,
        purpose="reachy.guest_consent.v1",
        payload=canonical_bytes(_consent_request()),
    )
    socket = _Socket((canonical_bytes(request).decode("utf-8"),))
    state = _State()

    with pytest.raises(ConnectionError, match="reachy websocket closed"):
        await _connection(
            socket=socket,
            state=state,
            handler=handler,
            core_keys=core_keys,
            edge_keys=edge_keys,
        )._receive_loop()

    assert listener.requests == [_consent_request()]
    assert len(socket.sent) == 1
    response_frame = parse_contract_json(
        SignedControlFrameV1,
        str(socket.sent[0]).encode("utf-8"),
        max_bytes=196_608,
        require_canonical=True,
    )
    authenticate_control_frame(
        edge_keys.public_key,
        edge_keys.hmac_root,
        response_frame,
        expected_signing_key_id=edge_keys.signing_key_id,
        expected_hmac_key_id=edge_keys.hmac_key_id,
        expected_direction="edge_to_core",
        expected_nonce=NONCE,
    )
    assert (
        response_frame.kind,
        response_frame.purpose,
        response_frame.sequence,
        response_frame.correlation_id,
    ) == ("response", "reachy.guest_consent.v1", 2, REQUEST_ID)
    assert parse_contract_json(
        GuestConsentChallengeResponseV1,
        decode_control_payload(response_frame),
        max_bytes=2_048,
        require_canonical=True,
    ) == GuestConsentChallengeResponseV1(
        schema_version="tuntun.reachy-guest-consent-challenge-response.v1",
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        session_id=SESSION_ID,
        challenge_id=RECEIPT_ID,
        presentation_receipt_id=REQUEST_ID,
        purpose="cloud_stt",
        disclosure_version="phase1-disclosure-v1",
        decision="yes",
    )
    assert state.events == [
        ("accept", 1, REQUEST_ID, "reachy.guest_consent.v1", "request"),
        ("reserve", REQUEST_ID, "reachy.guest_consent.v1", "response"),
        ("complete", REQUEST_ID),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("presenter", (None, _DecliningPresenter()))
async def test_guest_disclosure_fails_closed_without_exact_local_presentation(
    presenter: GuestDisclosurePresenter | None,
) -> None:
    core_keys = _Keys(Ed25519PrivateKey.generate(), CORE_SIGNING_KEY_ID)
    edge_keys = _Keys(Ed25519PrivateKey.generate(), EDGE_SIGNING_KEY_ID)
    handler = ReachyClient(
        _Daemon(),
        _Buffers(),
        _Clock(),
        guest_disclosure_presenter=presenter,
    )
    socket = _Socket((canonical_bytes(_outer_request(core_keys)).decode("utf-8"),))
    state = _State()

    with pytest.raises(PermissionError):
        await _connection(
            socket=socket,
            state=state,
            handler=handler,
            core_keys=core_keys,
            edge_keys=edge_keys,
        )._receive_loop()

    assert socket.sent == []
    assert state.events == [("accept", 1, REQUEST_ID, "reachy.guest_disclosure.v1", "request")]


@pytest.mark.asyncio
async def test_guest_disclosure_timeout_and_cancellation_emit_no_evidence() -> None:
    hanging = _HangingPresenter()
    handler = ReachyClient(
        _Daemon(),
        _Buffers(),
        _Clock(),
        guest_disclosure_presenter=hanging,
        guest_disclosure_timeout=0.001,
    )

    with pytest.raises(TimeoutError):
        await handler.control("reachy.guest_disclosure.v1", canonical_bytes(_request()))

    hanging = _HangingPresenter()
    handler = ReachyClient(
        _Daemon(),
        _Buffers(),
        _Clock(),
        guest_disclosure_presenter=hanging,
    )
    task = asyncio.create_task(
        handler.control("reachy.guest_disclosure.v1", canonical_bytes(_request()))
    )
    await hanging.started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.asyncio
async def test_transport_rejects_untrusted_handler_status_without_event_or_receipt() -> None:
    core_keys = _Keys(Ed25519PrivateKey.generate(), CORE_SIGNING_KEY_ID)
    edge_keys = _Keys(Ed25519PrivateKey.generate(), EDGE_SIGNING_KEY_ID)
    socket = _Socket((canonical_bytes(_outer_request(core_keys)).decode("utf-8"),))
    state = _State()
    handler = _Handler(
        b'{"presented":false,"schema_version":'
        b'"tuntun.reachy-guest-disclosure-presentation-status.v1"}'
    )

    with pytest.raises(ContractParseError):
        await _connection(
            socket=socket,
            state=state,
            handler=handler,
            core_keys=core_keys,
            edge_keys=edge_keys,
        )._receive_loop()

    assert socket.sent == []
    assert state.events == [("accept", 1, REQUEST_ID, "reachy.guest_disclosure.v1", "request")]


@pytest.mark.asyncio
async def test_event_send_failure_cannot_emit_a_presentation_receipt() -> None:
    core_keys = _Keys(Ed25519PrivateKey.generate(), CORE_SIGNING_KEY_ID)
    edge_keys = _Keys(Ed25519PrivateKey.generate(), EDGE_SIGNING_KEY_ID)
    socket = _FailingSendSocket((canonical_bytes(_outer_request(core_keys)).decode("utf-8"),))
    state = _State()
    handler = ReachyClient(
        _Daemon(),
        _Buffers(),
        _Clock(),
        guest_disclosure_presenter=_Presenter(),
    )

    with pytest.raises(OSError, match="send failed"):
        await _connection(
            socket=socket,
            state=state,
            handler=handler,
            core_keys=core_keys,
            edge_keys=edge_keys,
        )._receive_loop()

    assert socket.sent == []
    assert state.events == [
        ("accept", 1, REQUEST_ID, "reachy.guest_disclosure.v1", "request"),
        ("reserve_event", SESSION_ID, "reachy.event.v1"),
    ]


@pytest.mark.asyncio
async def test_invalid_clock_does_not_consume_an_event_sequence_or_emit_evidence() -> None:
    core_keys = _Keys(Ed25519PrivateKey.generate(), CORE_SIGNING_KEY_ID)
    edge_keys = _Keys(Ed25519PrivateKey.generate(), EDGE_SIGNING_KEY_ID)
    socket = _Socket((canonical_bytes(_outer_request(core_keys)).decode("utf-8"),))
    state = _State()
    handler = ReachyClient(
        _Daemon(),
        _Buffers(),
        _Clock(),
        guest_disclosure_presenter=_Presenter(),
    )

    with pytest.raises(TypeError, match="aware datetime"):
        await _connection(
            socket=socket,
            state=state,
            handler=handler,
            core_keys=core_keys,
            edge_keys=edge_keys,
            clock=_NaiveClock(),
        )._receive_loop()

    assert socket.sent == []
    assert state.events == [("accept", 1, REQUEST_ID, "reachy.guest_disclosure.v1", "request")]


@pytest.mark.asyncio
async def test_generic_media_control_response_is_not_misclassified_as_disclosure() -> None:
    core_keys = _Keys(Ed25519PrivateKey.generate(), CORE_SIGNING_KEY_ID)
    edge_keys = _Keys(Ed25519PrivateKey.generate(), EDGE_SIGNING_KEY_ID)
    request = _outer_request(
        core_keys,
        purpose="reachy.media_control.v1",
        payload=b'{"operation":"pause"}',
    )
    socket = _Socket((canonical_bytes(request).decode("utf-8"),))
    state = _State()

    with pytest.raises(ConnectionError, match="reachy websocket closed"):
        await _connection(
            socket=socket,
            state=state,
            handler=_Handler(b'{"paused":true}'),
            core_keys=core_keys,
            edge_keys=edge_keys,
        )._receive_loop()

    assert len(socket.sent) == 1
    response = parse_contract_json(
        SignedControlFrameV1,
        str(socket.sent[0]).encode("utf-8"),
        max_bytes=196_608,
        require_canonical=True,
    )
    authenticate_control_frame(
        edge_keys.public_key,
        edge_keys.hmac_root,
        response,
        expected_signing_key_id=edge_keys.signing_key_id,
        expected_hmac_key_id=edge_keys.hmac_key_id,
        expected_direction="edge_to_core",
        expected_nonce=NONCE,
    )
    assert response.purpose == "reachy.media_control.v1"
    assert decode_control_payload(response) == b'{"paused":true}'
    assert state.events == [
        ("accept", 1, REQUEST_ID, "reachy.media_control.v1", "request"),
        ("reserve", REQUEST_ID, "reachy.media_control.v1", "response"),
        ("complete", REQUEST_ID),
    ]
