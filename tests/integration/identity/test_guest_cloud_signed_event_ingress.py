from __future__ import annotations

import asyncio
import base64
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tuntun_contracts.base import Commitment, Sensitivity, canonical_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.events import (
    EventEnvelope,
    EventType,
    SignedEventEnvelope,
    StopRequestedPayload,
    WakeDetectedPayload,
)
from tuntun_contracts.reachy import StopSignal
from tuntun_contracts.reachy_control import sign_envelope
from tuntun_contracts.reachy_wire import MAX_CONTROL_PAYLOAD_BYTES, FrameKind, sign_control_frame
from tuntun_core.adapters.reachy.sequence_store import PersistentSequenceStore
from tuntun_core.adapters.reachy.session import CoreReachySession
from tuntun_core.adapters.reachy.signed_event_ingress import ProductionReachySignedEventIngress
from tuntun_core.services.identity.consent import ConsentDenied
from tuntun_core.services.storage_time import utc_storage

from tests.integration.identity.test_profile_consent_migration import (
    _REACHY_HMAC_KEY_ID,
    _REACHY_HMAC_ROOT,
    _REACHY_SIGNING_KEY_ID,
    _ChallengeResponder,
    _guest_disclosure_event_type,
    _insert_active_session,
    _insert_guest_device_context,
    _make_guest_disclosure_presented_event,
    _PresentationSource,
)
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)

TLS_PEER_SHA256 = "2" * 64
CONNECTION_NONCE = bytes(range(32, 64))
CORE_SIGNING_KEY_ID = "ed25519:reachy-core:v1"


@dataclass(frozen=True, slots=True)
class _Clock:
    observed: datetime

    def now(self) -> datetime:
        return self.observed


class _MutableClock:
    def __init__(self, observed: datetime) -> None:
        self.observed = observed

    def now(self) -> datetime:
        return self.observed

    def advance(self, amount: timedelta) -> None:
        self.observed = self.observed + amount


@dataclass(frozen=True, slots=True)
class _KeyBundle:
    signer: Ed25519PrivateKey
    hmac_root: bytes
    signing_key_id: str
    hmac_key_id: str

    @property
    def public_key(self) -> Any:
        return self.signer.public_key()


class _InboundKeyResolver:
    def __init__(self, keys: _KeyBundle, *, device_id: UUID) -> None:
        self._keys = keys
        self._device_id = device_id

    async def resolve_inbound(
        self,
        *,
        device_id: UUID,
        tls_peer_sha256: str,
        signing_key_id: str,
        hmac_key_id: str,
        now: datetime,
    ) -> _KeyBundle:
        del now
        if (
            device_id != self._device_id
            or tls_peer_sha256 != TLS_PEER_SHA256
            or signing_key_id != self._keys.signing_key_id
            or hmac_key_id != self._keys.hmac_key_id
        ):
            raise PermissionError("pairing_key_binding")
        return self._keys


class _AdvancingInboundKeyResolver(_InboundKeyResolver):
    def __init__(
        self,
        keys: _KeyBundle,
        *,
        device_id: UUID,
        clock: _MutableClock,
        advance: timedelta,
    ) -> None:
        super().__init__(keys, device_id=device_id)
        self._clock = clock
        self._advance = advance

    async def resolve_inbound(
        self,
        *,
        device_id: UUID,
        tls_peer_sha256: str,
        signing_key_id: str,
        hmac_key_id: str,
        now: datetime,
    ) -> _KeyBundle:
        keys = await super().resolve_inbound(
            device_id=device_id,
            tls_peer_sha256=tls_peer_sha256,
            signing_key_id=signing_key_id,
            hmac_key_id=hmac_key_id,
            now=now,
        )
        await asyncio.sleep(0)
        self._clock.advance(self._advance)
        return keys


class _NoGenericDuplexState:
    async def reserve_outbound(self, *_args: object, **_kwargs: object) -> int:
        raise AssertionError("event ingress tests must not reserve generic control state")

    async def accept_inbound(self, *_args: object, **_kwargs: object) -> None:
        raise AssertionError("event frames must not use generic duplex acceptance")

    async def accept_response(self, *_args: object, **_kwargs: object) -> None:
        raise AssertionError("event ingress tests must not accept responses")

    async def complete(self, *_args: object, **_kwargs: object) -> None:
        raise AssertionError("event frames must not complete generic correlations")

    async def abandon_correlation(self, *_args: object, **_kwargs: object) -> None:
        raise AssertionError("event ingress tests must not abandon correlations")

    async def abandon_connection(self, *_args: object, **_kwargs: object) -> None:
        raise AssertionError("event ingress tests must not tombstone connections")


class _NoGenericHandler:
    def __init__(self) -> None:
        self.control_calls = 0

    async def control(self, purpose: str, payload: bytes) -> bytes:
        self.control_calls += 1
        raise AssertionError((purpose, payload))

    async def media(self, frame: bytes) -> None:
        raise AssertionError(frame)


class _ScriptedSocket:
    def __init__(self, messages: tuple[str | bytes, ...]) -> None:
        self._messages = list(messages)
        self.sent: list[str | bytes] = []

    async def send(self, message: str | bytes) -> None:
        self.sent.append(message)

    async def close(self, *, code: int = 1000, reason: str = "") -> None:
        self.sent.append(f"closed:{code}:{reason}")

    def ping(self, payload: bytes) -> object:
        return object()

    def __aiter__(self) -> _ScriptedSocket:
        return self

    async def __anext__(self) -> str | bytes:
        if not self._messages:
            raise StopAsyncIteration
        return self._messages.pop(0)


class _AdvancingChallengeResponder:
    def __init__(self, clock: Any, delays_seconds: tuple[int, ...]) -> None:
        self._clock = clock
        self._delays_seconds = delays_seconds
        self.challenges: list[Any] = []

    async def respond_to_challenge(self, challenge: Any) -> str:
        self.challenges.append(challenge)
        index = len(self.challenges) - 1
        if index < len(self._delays_seconds):
            self._clock.advance(seconds=self._delays_seconds[index])
        return "haan"


def _signed_event_payload(
    *,
    signing_key: Ed25519PrivateKey,
    event: EventEnvelope,
    signing_key_id: str = _REACHY_SIGNING_KEY_ID,
) -> bytes:
    return canonical_bytes(
        sign_envelope(
            signing_key,
            signing_key_id,
            _REACHY_HMAC_ROOT,
            event,
        )
    )


def _signed_event_with_invalid_payload_hmac(
    signing_key: Ed25519PrivateKey,
    event: EventEnvelope,
) -> bytes:
    tampered_envelope = event.model_copy(
        update={
            "payload_commitment": Commitment(
                algorithm="HMAC-SHA-256",
                key_id=_REACHY_HMAC_KEY_ID,
                value_b64=base64.b64encode(b"\xff" * 32).decode("ascii"),
            )
        }
    )
    signature_b64 = base64.b64encode(signing_key.sign(canonical_bytes(tampered_envelope))).decode(
        "ascii"
    )
    return canonical_bytes(
        SignedEventEnvelope(
            envelope=tampered_envelope,
            signing_key_id=_REACHY_SIGNING_KEY_ID,
            signature_b64=signature_b64,
        )
    )


def _noncanonical_signed_event_payload(
    *,
    signing_key: Ed25519PrivateKey,
    event: EventEnvelope,
) -> bytes:
    signed = sign_envelope(
        signing_key,
        _REACHY_SIGNING_KEY_ID,
        _REACHY_HMAC_ROOT,
        event,
    )
    return json.dumps(
        signed.model_dump(mode="json"),
        allow_nan=False,
        indent=2,
        sort_keys=False,
    ).encode("utf-8")


def _outer_event_frame(
    *,
    signing_key: Ed25519PrivateKey,
    sequence: int,
    correlation_id: UUID,
    payload: bytes,
    kind: FrameKind = "event",
) -> str:
    frame = sign_control_frame(
        signing_key,
        _REACHY_HMAC_ROOT,
        signing_key_id=_REACHY_SIGNING_KEY_ID,
        hmac_key_id=_REACHY_HMAC_KEY_ID,
        direction="edge_to_core",
        kind=kind,
        connection_nonce=CONNECTION_NONCE,
        sequence=sequence,
        correlation_id=correlation_id,
        purpose="reachy.event.v1",
        payload=payload,
    )
    return canonical_bytes(frame).decode("utf-8")


def _malformed_oversize_event_frame() -> str:
    return json.dumps(
        {
            "schema_version": "tuntun.reachy-control-frame.v1",
            "direction": "edge_to_core",
            "kind": "event",
            "connection_nonce_b64": base64.b64encode(CONNECTION_NONCE).decode("ascii"),
            "sequence": 1,
            "correlation_id": str(uuid4()),
            "purpose": "reachy.event.v1",
            "payload_b64": base64.b64encode(b"x" * (MAX_CONTROL_PAYLOAD_BYTES + 1)).decode("ascii"),
            "payload_commitment": {
                "algorithm": "HMAC-SHA-256",
                "key_id": _REACHY_HMAC_KEY_ID,
                "value_b64": base64.b64encode(b"\x00" * 32).decode("ascii"),
            },
            "signing_key_id": _REACHY_SIGNING_KEY_ID,
            "signature_b64": base64.b64encode(b"\x00" * 64).decode("ascii"),
        },
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    )


async def _receive_signed_event_frame(
    *,
    uow_factory: object,
    household_id: UUID,
    device_id: UUID,
    signing_key: Ed25519PrivateKey,
    now: datetime,
    raw_frame: str,
    clock: object | None = None,
    inbound_key_resolver: object | None = None,
    stop_input: object | None = None,
    expect_closed: bool = True,
) -> _NoGenericHandler:
    handler = _NoGenericHandler()
    inbound_keys = _KeyBundle(
        signer=signing_key,
        hmac_root=_REACHY_HMAC_ROOT,
        signing_key_id=_REACHY_SIGNING_KEY_ID,
        hmac_key_id=_REACHY_HMAC_KEY_ID,
    )
    session = CoreReachySession(
        socket=_ScriptedSocket((raw_frame,)),
        connection_nonce=CONNECTION_NONCE,
        outbound_keys=_KeyBundle(
            signer=Ed25519PrivateKey.generate(),
            hmac_root=_REACHY_HMAC_ROOT,
            signing_key_id=CORE_SIGNING_KEY_ID,
            hmac_key_id=_REACHY_HMAC_KEY_ID,
        ),
        inbound_key_resolver=inbound_key_resolver
        or _InboundKeyResolver(inbound_keys, device_id=device_id),
        tls_peer_sha256=TLS_PEER_SHA256,
        household_id=household_id,
        device_id=device_id,
        event_ingress=ProductionReachySignedEventIngress(
            PersistentSequenceStore(cast(Any, uow_factory)),
            stop_input=stop_input,
        ),
        state=_NoGenericDuplexState(),
        handler=handler,
        safety=cast(Any, object()),
        readiness=cast(Any, object()),
        clock=clock or _Clock(now),
    )
    if not expect_closed:
        await session._receive_loop()
        raise AssertionError("receive loop unexpectedly completed")
    with pytest.raises(ConnectionError, match="reachy websocket closed"):
        await session._receive_loop()
    return handler


async def _persist_verified_event_via_core_session(
    *,
    uow_factory: object,
    household_id: UUID,
    device_id: UUID,
    signing_key: Ed25519PrivateKey,
    event: EventEnvelope,
    now: datetime,
    stop_input: object | None = None,
    expect_closed: bool = True,
) -> _NoGenericHandler:
    return await _receive_signed_event_frame(
        uow_factory=uow_factory,
        household_id=household_id,
        device_id=device_id,
        signing_key=signing_key,
        now=now,
        raw_frame=_outer_event_frame(
            signing_key=signing_key,
            sequence=event.device_sequence,
            correlation_id=event.correlation_id,
            payload=_signed_event_payload(signing_key=signing_key, event=event),
        ),
        stop_input=stop_input,
        expect_closed=expect_closed,
    )


async def _persist_presentation_via_core_session(
    *,
    uow_factory: object,
    household_id: UUID,
    device_id: UUID,
    session_id: UUID,
    signing_key: Ed25519PrivateKey,
    presentation_receipt_id: UUID,
    purpose: str,
    disclosure_version: str,
    device_sequence: int,
    now: datetime,
    event: EventEnvelope | None = None,
    payload: bytes | None = None,
    outer_sequence: int | None = None,
    outer_correlation_id: UUID | None = None,
    expect_closed: bool = True,
) -> _NoGenericHandler:
    typed_purpose = cast(Any, purpose)
    event = event or _make_guest_disclosure_presented_event(
        household_id=household_id,
        device_id=device_id,
        session_id=session_id,
        presentation_receipt_id=presentation_receipt_id,
        purpose=typed_purpose,
        disclosure_version=disclosure_version,
        device_sequence=device_sequence,
        occurred_at=now,
    )
    payload = payload or _signed_event_payload(signing_key=signing_key, event=event)
    return await _receive_signed_event_frame(
        uow_factory=uow_factory,
        household_id=household_id,
        device_id=device_id,
        signing_key=signing_key,
        now=now,
        raw_frame=_outer_event_frame(
            signing_key=signing_key,
            sequence=outer_sequence or device_sequence,
            correlation_id=outer_correlation_id or session_id,
            payload=payload,
        ),
        expect_closed=expect_closed,
    )


async def _persist_all_presentations_via_core_session(
    *,
    uow_factory: object,
    household_id: UUID,
    device_id: UUID,
    session_id: UUID,
    signing_key: Ed25519PrivateKey,
    presentation_receipt_ids: tuple[UUID, UUID, UUID],
    disclosure_version: str,
    now: datetime,
) -> None:
    for device_sequence, purpose, presentation_receipt_id in zip(
        (1, 2, 3),
        ("cloud_stt", "cloud_reasoning", "cloud_tts"),
        presentation_receipt_ids,
        strict=True,
    ):
        await _persist_presentation_via_core_session(
            uow_factory=uow_factory,
            household_id=household_id,
            device_id=device_id,
            session_id=session_id,
            signing_key=signing_key,
            presentation_receipt_id=presentation_receipt_id,
            purpose=purpose,
            disclosure_version=disclosure_version,
            device_sequence=device_sequence,
            now=now,
        )


def _receipt_counts(connection) -> tuple[int, int, int]:
    return (
        connection.exec_driver_sql("SELECT count(*) FROM event_receipts").scalar_one(),
        connection.exec_driver_sql("SELECT count(*) FROM guest_disclosure_challenges").scalar_one(),
        connection.exec_driver_sql(
            "SELECT count(*) FROM guest_session_consent_receipts"
        ).scalar_one(),
    )


def _event_envelope(
    *,
    household_id: UUID,
    device_id: UUID,
    event_type: EventType,
    payload: WakeDetectedPayload | StopRequestedPayload,
    event_id: UUID,
    correlation_id: UUID,
    device_sequence: int,
    occurred_at: datetime,
) -> EventEnvelope:
    return EventEnvelope(
        schema_version="1.0",
        event_id=event_id,
        event_type=event_type,
        household_id=household_id,
        device_id=device_id,
        session_id=None,
        correlation_id=correlation_id,
        causation_id=None,
        device_sequence=device_sequence,
        occurred_at=occurred_at,
        sensitivity=Sensitivity.HOUSEHOLD,
        payload_commitment=commit_private(
            _REACHY_HMAC_ROOT,
            _REACHY_HMAC_KEY_ID,
            event_type.value,
            canonical_bytes(payload),
        ),
        payload=payload,
    )


def _wake_event(
    *,
    household_id: UUID,
    device_id: UUID,
    turn_id: UUID,
    device_sequence: int,
    occurred_at: datetime,
) -> EventEnvelope:
    return _event_envelope(
        household_id=household_id,
        device_id=device_id,
        event_type=EventType.WAKE_DETECTED,
        payload=WakeDetectedPayload(
            kind=EventType.WAKE_DETECTED.value,
            turn_id=turn_id,
            score_micros=500_000,
        ),
        event_id=uuid4(),
        correlation_id=turn_id,
        device_sequence=device_sequence,
        occurred_at=occurred_at,
    )


def _stop_event(
    *,
    household_id: UUID,
    device_id: UUID,
    turn_id: UUID,
    device_sequence: int,
    occurred_at: datetime,
) -> EventEnvelope:
    return _event_envelope(
        household_id=household_id,
        device_id=device_id,
        event_type=EventType.STOP_REQUESTED,
        payload=StopRequestedPayload(
            kind=EventType.STOP_REQUESTED.value,
            turn_id=turn_id,
            source="physical_input",
        ),
        event_id=uuid4(),
        correlation_id=turn_id,
        device_sequence=device_sequence,
        occurred_at=occurred_at,
    )


def _new_reachy_stop_input() -> Any:
    try:
        from tuntun_core.adapters.reachy.stop_input import ReachySignedStopInputPort
    except ModuleNotFoundError:
        pytest.fail("ReachySignedStopInputPort is missing")
    return ReachySignedStopInputPort()


async def _receive_stop_signal(stop_input: Any) -> StopSignal:
    signal = await asyncio.wait_for(stop_input.receive(), timeout=1)
    assert type(signal) is StopSignal
    return signal


def _pending_stop_signal_count(stop_input: Any) -> int:
    count = stop_input.pending_count
    assert type(count) is int
    return count


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_core_session_signed_reachy_presentation_persists_and_enables_one_challenge(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    container = case.identity
    assert container.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_id = uuid4()
    purpose = "cloud_stt"
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()

    async def exercise() -> None:
        def insert_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )
            _insert_active_session(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                now=now,
            )

        await _canonical_sql(uow_factory, insert_context, commit=True)

        handler = await _persist_presentation_via_core_session(
            uow_factory=uow_factory,
            household_id=household_id,
            device_id=device_id,
            session_id=session_id,
            signing_key=signing_key,
            presentation_receipt_id=presentation_receipt_id,
            purpose=purpose,
            disclosure_version=disclosure_version,
            device_sequence=1,
            now=now,
        )
        guest_cloud_consents = container.identity_services.guest_cloud_consents
        challenge = await guest_cloud_consents.issue_presented_challenge(
            household_id,
            session_id,
            cast(Any, purpose),
            disclosure_version,
            presentation_receipt_id,
            now,
        )

        def read_state(connection):
            row = dict(
                connection.exec_driver_sql(
                    "SELECT event_type,correlation_id,device_sequence,payload_hmac_key_id,"
                    "decision FROM event_receipts WHERE id=?",
                    (str(presentation_receipt_id),),
                )
                .one()
                ._mapping
            )
            device_last_sequence = connection.exec_driver_sql(
                "SELECT last_sequence FROM devices WHERE id=?",
                (str(device_id),),
            ).scalar_one()
            subject_count = connection.exec_driver_sql("SELECT count(*) FROM subjects").scalar_one()
            return row, device_last_sequence, subject_count

        row, device_last_sequence, subject_count = await _canonical_sql(uow_factory, read_state)

        assert row == {
            "event_type": _guest_disclosure_event_type(cast(Any, purpose), disclosure_version),
            "correlation_id": str(session_id),
            "device_sequence": 1,
            "payload_hmac_key_id": _REACHY_HMAC_KEY_ID,
            "decision": "accepted",
        }
        assert challenge.presentation_receipt_id == presentation_receipt_id
        assert device_last_sequence == 1
        assert subject_count == 0
        assert handler.control_calls == 0

    await _canonical_await(uow_factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_core_session_rechecks_signed_event_freshness_after_key_resolution_delay(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    container = case.identity
    assert container.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_id = uuid4()
    purpose = "cloud_stt"
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()

    async def exercise() -> None:
        def insert_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )
            _insert_active_session(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                now=now,
            )

        await _canonical_sql(uow_factory, insert_context, commit=True)

        event = _make_guest_disclosure_presented_event(
            household_id=household_id,
            device_id=device_id,
            session_id=session_id,
            presentation_receipt_id=presentation_receipt_id,
            purpose=cast(Any, purpose),
            disclosure_version=disclosure_version,
            device_sequence=1,
            occurred_at=now,
        )
        resolver_clock = _MutableClock(now)
        inbound_keys = _KeyBundle(
            signer=signing_key,
            hmac_root=_REACHY_HMAC_ROOT,
            signing_key_id=_REACHY_SIGNING_KEY_ID,
            hmac_key_id=_REACHY_HMAC_KEY_ID,
        )

        with pytest.raises(ValueError, match="stale event timestamp"):
            await _receive_signed_event_frame(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                signing_key=signing_key,
                now=now,
                raw_frame=_outer_event_frame(
                    signing_key=signing_key,
                    sequence=event.device_sequence,
                    correlation_id=event.correlation_id,
                    payload=_signed_event_payload(signing_key=signing_key, event=event),
                ),
                clock=resolver_clock,
                inbound_key_resolver=_AdvancingInboundKeyResolver(
                    inbound_keys,
                    device_id=device_id,
                    clock=resolver_clock,
                    advance=timedelta(seconds=31),
                ),
                expect_closed=False,
            )

        def assert_state(connection):
            assert _receipt_counts(connection) == (0, 0, 0)
            assert (
                connection.exec_driver_sql(
                    "SELECT last_sequence FROM devices WHERE id=?",
                    (str(device_id),),
                ).scalar_one()
                == 0
            )

        await _canonical_sql(uow_factory, assert_state)

    await _canonical_await(uow_factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_core_session_signed_presentation_rejects_forward_sequence_gap(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    container = case.identity
    assert container.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_id = uuid4()
    purpose = "cloud_stt"
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()

    async def exercise() -> None:
        def insert_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )
            _insert_active_session(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                now=now,
            )

        await _canonical_sql(uow_factory, insert_context, commit=True)

        with pytest.raises(ValueError, match="replayed device sequence"):
            await _persist_presentation_via_core_session(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                signing_key=signing_key,
                presentation_receipt_id=presentation_receipt_id,
                purpose=purpose,
                disclosure_version=disclosure_version,
                device_sequence=2,
                now=now,
                expect_closed=False,
            )

        def assert_state(connection):
            assert _receipt_counts(connection) == (0, 0, 0)
            assert (
                connection.exec_driver_sql(
                    "SELECT last_sequence FROM devices WHERE id=?",
                    (str(device_id),),
                ).scalar_one()
                == 0
            )

        await _canonical_sql(uow_factory, assert_state)

    await _canonical_await(uow_factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_core_session_signed_wake_and_stop_events_fail_closed_without_receipt_or_raw_handler(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    assert case.identity.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    turn_id = uuid4()
    now = case.clock.now()

    async def exercise() -> None:
        def seed_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )

        await _canonical_sql(uow_factory, seed_context, commit=True)
        wake = _wake_event(
            household_id=household_id,
            device_id=device_id,
            turn_id=turn_id,
            device_sequence=1,
            occurred_at=now,
        )
        stop = _stop_event(
            household_id=household_id,
            device_id=device_id,
            turn_id=turn_id,
            device_sequence=2,
            occurred_at=now,
        )
        for event in (wake, stop):
            with pytest.raises(PermissionError, match="unsupported_verified_reachy_event"):
                await _persist_verified_event_via_core_session(
                    uow_factory=uow_factory,
                    household_id=household_id,
                    device_id=device_id,
                    signing_key=signing_key,
                    event=event,
                    now=now,
                    expect_closed=False,
                )

        def read_state(connection):
            receipt_count = connection.exec_driver_sql(
                "SELECT count(*) FROM event_receipts"
            ).scalar_one()
            last_sequence = connection.exec_driver_sql(
                "SELECT last_sequence FROM devices WHERE id=?",
                (str(device_id),),
            ).scalar_one()
            return receipt_count, last_sequence

        receipt_count, last_sequence = await _canonical_sql(uow_factory, read_state)
        assert receipt_count == 0
        assert last_sequence == 0

    await _canonical_await(uow_factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_core_session_signed_wake_with_stop_sink_fails_closed_without_signal_or_sequence(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    assert case.identity.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    turn_id = uuid4()
    now = case.clock.now()
    stop_input = _new_reachy_stop_input()

    async def exercise() -> None:
        def seed_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )

        await _canonical_sql(uow_factory, seed_context, commit=True)
        wake = _wake_event(
            household_id=household_id,
            device_id=device_id,
            turn_id=turn_id,
            device_sequence=1,
            occurred_at=now,
        )

        with pytest.raises(PermissionError, match="unsupported_verified_reachy_event"):
            await _persist_verified_event_via_core_session(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                signing_key=signing_key,
                event=wake,
                now=now,
                stop_input=stop_input,
                expect_closed=False,
            )

        assert _pending_stop_signal_count(stop_input) == 0

        def read_state(connection):
            receipt_count = connection.exec_driver_sql(
                "SELECT count(*) FROM event_receipts"
            ).scalar_one()
            last_sequence = connection.exec_driver_sql(
                "SELECT last_sequence FROM devices WHERE id=?",
                (str(device_id),),
            ).scalar_one()
            return receipt_count, last_sequence

        receipt_count, last_sequence = await _canonical_sql(uow_factory, read_state)
        assert receipt_count == 0
        assert last_sequence == 0

    await _canonical_await(uow_factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_core_session_signed_stop_event_persists_and_emits_stop_signal(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    assert case.identity.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    turn_id = uuid4()
    now = case.clock.now()
    stop_input = _new_reachy_stop_input()

    async def exercise() -> None:
        def seed_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )

        await _canonical_sql(uow_factory, seed_context, commit=True)
        event = _stop_event(
            household_id=household_id,
            device_id=device_id,
            turn_id=turn_id,
            device_sequence=1,
            occurred_at=now,
        )

        handler = await _persist_verified_event_via_core_session(
            uow_factory=uow_factory,
            household_id=household_id,
            device_id=device_id,
            signing_key=signing_key,
            event=event,
            now=now,
            stop_input=stop_input,
        )

        signal = await _receive_stop_signal(stop_input)
        assert signal == StopSignal(
            signal_id=event.event_id,
            source="physical_input",
            occurred_at=now,
        )
        assert handler.control_calls == 0

        def read_state(connection):
            last_sequence = connection.exec_driver_sql(
                "SELECT last_sequence FROM devices WHERE id=?",
                (str(device_id),),
            ).scalar_one()
            event_type = connection.exec_driver_sql(
                "SELECT event_type FROM event_receipts WHERE id=?",
                (str(event.event_id),),
            ).scalar_one()
            return last_sequence, event_type

        last_sequence, event_type = await _canonical_sql(uow_factory, read_state)
        assert last_sequence == 1
        assert event_type == EventType.STOP_REQUESTED.value

    await _canonical_await(uow_factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_core_session_signed_stop_replay_does_not_emit_duplicate_signal(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    assert case.identity.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    turn_id = uuid4()
    now = case.clock.now()
    stop_input = _new_reachy_stop_input()

    async def exercise() -> None:
        def seed_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )

        await _canonical_sql(uow_factory, seed_context, commit=True)
        event = _stop_event(
            household_id=household_id,
            device_id=device_id,
            turn_id=turn_id,
            device_sequence=1,
            occurred_at=now,
        )
        await _persist_verified_event_via_core_session(
            uow_factory=uow_factory,
            household_id=household_id,
            device_id=device_id,
            signing_key=signing_key,
            event=event,
            now=now,
            stop_input=stop_input,
        )
        await _receive_stop_signal(stop_input)

        with pytest.raises(ValueError, match="replayed device sequence"):
            await _persist_verified_event_via_core_session(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                signing_key=signing_key,
                event=event,
                now=now,
                stop_input=stop_input,
                expect_closed=False,
            )

        assert _pending_stop_signal_count(stop_input) == 0

        def read_state(connection):
            last_sequence = connection.exec_driver_sql(
                "SELECT last_sequence FROM devices WHERE id=?",
                (str(device_id),),
            ).scalar_one()
            receipt_count = connection.exec_driver_sql(
                "SELECT count(*) FROM event_receipts"
            ).scalar_one()
            return last_sequence, receipt_count

        last_sequence, receipt_count = await _canonical_sql(uow_factory, read_state)
        assert last_sequence == 1
        assert receipt_count == 1

    await _canonical_await(uow_factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
@pytest.mark.parametrize("mutation", ("malformed", "bad_signature", "wrong_inner_device"))
async def test_core_session_signed_stop_invalid_input_preserves_sequence_before_retry(
    lockout_case: SimpleNamespace,
    mutation: str,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    assert case.identity.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    turn_id = uuid4()
    now = case.clock.now()
    stop_input = _new_reachy_stop_input()

    async def exercise() -> None:
        def seed_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )

        await _canonical_sql(uow_factory, seed_context, commit=True)
        event = _stop_event(
            household_id=household_id,
            device_id=device_id if mutation != "wrong_inner_device" else uuid4(),
            turn_id=turn_id,
            device_sequence=1,
            occurred_at=now,
        )
        if mutation == "malformed":
            payload = b'{"not":"a signed event"}'
        else:
            signed = sign_envelope(
                signing_key,
                _REACHY_SIGNING_KEY_ID,
                _REACHY_HMAC_ROOT,
                event,
            )
            if mutation == "bad_signature":
                signed = signed.model_copy(
                    update={"signature_b64": base64.b64encode(b"\x00" * 64).decode("ascii")}
                )
            payload = canonical_bytes(signed)

        with pytest.raises((PermissionError, ValueError)):
            await _receive_signed_event_frame(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                signing_key=signing_key,
                now=now,
                raw_frame=_outer_event_frame(
                    signing_key=signing_key,
                    sequence=1,
                    correlation_id=event.correlation_id,
                    payload=payload,
                ),
                stop_input=stop_input,
                expect_closed=False,
            )

        assert _pending_stop_signal_count(stop_input) == 0

        def read_state(connection):
            last_sequence = connection.exec_driver_sql(
                "SELECT last_sequence FROM devices WHERE id=?",
                (str(device_id),),
            ).scalar_one()
            receipt_count = connection.exec_driver_sql(
                "SELECT count(*) FROM event_receipts"
            ).scalar_one()
            return last_sequence, receipt_count

        last_sequence, receipt_count = await _canonical_sql(uow_factory, read_state)
        assert last_sequence == 0
        assert receipt_count == 0

        retry = _stop_event(
            household_id=household_id,
            device_id=device_id,
            turn_id=turn_id,
            device_sequence=1,
            occurred_at=now,
        )
        await _persist_verified_event_via_core_session(
            uow_factory=uow_factory,
            household_id=household_id,
            device_id=device_id,
            signing_key=signing_key,
            event=retry,
            now=now,
            stop_input=stop_input,
        )
        signal = await _receive_stop_signal(stop_input)
        assert signal.signal_id == retry.event_id

    await _canonical_await(uow_factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_core_session_signed_presentations_are_decided_per_live_purpose_challenge(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    container = case.identity
    assert container.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_ids = (uuid4(), uuid4(), uuid4())
    purposes = ("cloud_stt", "cloud_reasoning", "cloud_tts")
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()

    async def exercise() -> None:
        def insert_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )
            _insert_active_session(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                now=now,
            )

        await _canonical_sql(uow_factory, insert_context, commit=True)

        for device_sequence, purpose, presentation_receipt_id in zip(
            (1, 2, 3),
            purposes,
            presentation_receipt_ids,
            strict=True,
        ):
            await _persist_presentation_via_core_session(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                signing_key=signing_key,
                presentation_receipt_id=presentation_receipt_id,
                purpose=purpose,
                disclosure_version=disclosure_version,
                device_sequence=device_sequence,
                now=now,
            )

        ceremony_events: list[str] = []
        responder = _ChallengeResponder("haan", events=ceremony_events)
        result = await container.identity_services.guest_cloud_consents.accept_session_cloud(
            household_id,
            session_id,
            disclosure_version=disclosure_version,
            presenter=_PresentationSource(
                presentation_receipt_ids,
                events=ceremony_events,
            ),
            responder=responder,
            now=now,
        )

        assert ceremony_events == [
            "present:cloud_stt",
            "respond:cloud_stt",
            "present:cloud_reasoning",
            "respond:cloud_reasoning",
            "present:cloud_tts",
            "respond:cloud_tts",
        ]
        assert tuple(item.purpose for item in responder.challenges) == purposes
        assert tuple(item.purpose for item in result.challenges) == purposes
        assert tuple(item.purpose for item in result.receipts) == purposes
        assert tuple(item.presentation_receipt_id for item in result.receipts) == (
            presentation_receipt_ids
        )

        def read_state(connection):
            event_types = tuple(
                row[0]
                for row in connection.exec_driver_sql(
                    "SELECT event_type FROM event_receipts ORDER BY device_sequence"
                ).all()
            )
            return event_types

        event_types = await _canonical_sql(uow_factory, read_state)

        assert event_types == tuple(
            _guest_disclosure_event_type(cast(Any, purpose), disclosure_version)
            for purpose in purposes
        )

    await _canonical_await(uow_factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_guest_cloud_ceremony_rechecks_clock_after_delayed_response(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    assert case.custody["factory"] is case.factory
    assert case.identity.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_ids = (uuid4(), uuid4(), uuid4())
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()
    responder_clock = SimpleNamespace(
        now=case.clock.now,
        advance=lambda *, seconds: case.clock.advance(seconds),
    )

    async def exercise():
        def seed_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )
            _insert_active_session(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                now=now,
            )

        await _canonical_sql(case.factory, seed_context, commit=True)
        await _persist_all_presentations_via_core_session(
            uow_factory=case.factory,
            household_id=household_id,
            device_id=device_id,
            session_id=session_id,
            signing_key=signing_key,
            presentation_receipt_ids=presentation_receipt_ids,
            disclosure_version=disclosure_version,
            now=now,
        )

        responder = _AdvancingChallengeResponder(responder_clock, (121,))
        with pytest.raises(ConsentDenied, match="active_guest_disclosure_challenge_required"):
            await case.services.guest_cloud_consents.accept_session_cloud(
                household_id,
                session_id,
                disclosure_version=disclosure_version,
                presenter=_PresentationSource(presentation_receipt_ids),
                responder=responder,
                now=now,
            )

        assert [challenge.purpose for challenge in responder.challenges] == ["cloud_stt"]

        def read_state(connection):
            challenges = [
                dict(row._mapping)
                for row in connection.exec_driver_sql(
                    "SELECT purpose,state,issued_at FROM guest_disclosure_challenges"
                ).all()
            ]
            receipts = connection.exec_driver_sql(
                "SELECT count(*) FROM guest_session_consent_receipts"
            ).scalar_one()
            return challenges, receipts

        challenges, receipts = await _canonical_sql(case.factory, read_state)
        assert challenges == [
            {
                "purpose": "cloud_stt",
                "state": "open",
                "issued_at": utc_storage(now),
            }
        ]
        assert receipts == 0

    await _canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_guest_cloud_ceremony_resamples_clock_before_each_next_challenge(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    assert case.custody["factory"] is case.factory
    assert case.identity.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_ids = (uuid4(), uuid4(), uuid4())
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()
    responder_clock = SimpleNamespace(
        now=case.clock.now,
        advance=lambda *, seconds: case.clock.advance(seconds),
    )

    async def exercise():
        def seed_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )
            _insert_active_session(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                now=now,
            )

        await _canonical_sql(case.factory, seed_context, commit=True)
        await _persist_all_presentations_via_core_session(
            uow_factory=case.factory,
            household_id=household_id,
            device_id=device_id,
            session_id=session_id,
            signing_key=signing_key,
            presentation_receipt_ids=presentation_receipt_ids,
            disclosure_version=disclosure_version,
            now=now,
        )

        result = await case.services.guest_cloud_consents.accept_session_cloud(
            household_id,
            session_id,
            disclosure_version=disclosure_version,
            presenter=_PresentationSource(presentation_receipt_ids),
            responder=_AdvancingChallengeResponder(responder_clock, (31, 29, 0)),
            now=now,
        )

        assert tuple(challenge.issued_at for challenge in result.challenges) == (
            now,
            now + timedelta(seconds=31),
            now + timedelta(seconds=60),
        )
        assert tuple(receipt.issued_at for receipt in result.receipts) == (
            now + timedelta(seconds=31),
            now + timedelta(seconds=60),
            now + timedelta(seconds=60),
        )

    await _canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
@pytest.mark.parametrize(
    "mutation",
    (
        "forged_signature",
        "forged_hmac",
        "wrong_inner_device",
        "wrong_inner_signing_key",
        "stale_timestamp",
        "malformed",
        "noncanonical",
        "oversize",
        "outer_sequence_mismatch",
        "outer_correlation_mismatch",
    ),
)
async def test_core_session_signed_presentation_rejects_forged_or_unbound_evidence_without_receipts(
    lockout_case: SimpleNamespace,
    mutation: str,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    container = case.identity
    assert container.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_id = uuid4()
    purpose = "cloud_stt"
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()

    async def exercise() -> None:
        def insert_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )
            _insert_active_session(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                now=now,
            )

        await _canonical_sql(uow_factory, insert_context, commit=True)

        event = _make_guest_disclosure_presented_event(
            household_id=household_id,
            device_id=device_id if mutation != "wrong_inner_device" else uuid4(),
            session_id=session_id,
            presentation_receipt_id=presentation_receipt_id,
            purpose=cast(Any, purpose),
            disclosure_version=disclosure_version,
            device_sequence=1,
            occurred_at=now if mutation != "stale_timestamp" else now - timedelta(minutes=5),
        )
        payload = _signed_event_payload(signing_key=signing_key, event=event)
        outer_sequence = 1
        outer_correlation_id = session_id
        if mutation == "forged_signature":
            signed = sign_envelope(signing_key, _REACHY_SIGNING_KEY_ID, _REACHY_HMAC_ROOT, event)
            payload = canonical_bytes(
                signed.model_copy(
                    update={"signature_b64": base64.b64encode(b"\x00" * 64).decode("ascii")}
                )
            )
        elif mutation == "forged_hmac":
            payload = _signed_event_with_invalid_payload_hmac(signing_key, event)
        elif mutation == "wrong_inner_signing_key":
            payload = _signed_event_payload(
                signing_key=signing_key,
                event=event,
                signing_key_id="ed25519:reachy-edge:v2",
            )
        elif mutation == "malformed":
            payload = b'{"not":"a signed event"}'
        elif mutation == "noncanonical":
            payload = _noncanonical_signed_event_payload(signing_key=signing_key, event=event)
        elif mutation == "oversize":
            raw_frame = _malformed_oversize_event_frame()
            with pytest.raises(ValueError):
                await _receive_signed_event_frame(
                    uow_factory=uow_factory,
                    household_id=household_id,
                    device_id=device_id,
                    signing_key=signing_key,
                    now=now,
                    raw_frame=raw_frame,
                )

            def assert_oversize_state(connection):
                assert _receipt_counts(connection) == (0, 0, 0)

            await _canonical_sql(uow_factory, assert_oversize_state)
            return
        elif mutation == "outer_sequence_mismatch":
            outer_sequence = 2
        elif mutation == "outer_correlation_mismatch":
            outer_correlation_id = uuid4()

        with pytest.raises((ValueError, PermissionError)):
            await _persist_presentation_via_core_session(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                signing_key=signing_key,
                presentation_receipt_id=presentation_receipt_id,
                purpose=purpose,
                disclosure_version=disclosure_version,
                device_sequence=1,
                now=now,
                event=event,
                payload=payload,
                outer_sequence=outer_sequence,
                outer_correlation_id=outer_correlation_id,
            )

        with pytest.raises(ConsentDenied, match="guest_disclosure_presentation_mismatch"):
            await container.identity_services.guest_cloud_consents.issue_presented_challenge(
                household_id,
                session_id,
                cast(Any, purpose),
                disclosure_version,
                presentation_receipt_id,
                now,
            )

        def assert_state(connection):
            assert _receipt_counts(connection) == (0, 0, 0)

        await _canonical_sql(uow_factory, assert_state)

    await _canonical_await(uow_factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
@pytest.mark.parametrize("device_state", ("revoked", "missing"))
async def test_core_session_signed_presentation_rejects_missing_or_revoked_db_device(
    lockout_case: SimpleNamespace,
    device_state: str,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    assert case.identity.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    now = case.clock.now()

    async def exercise() -> None:
        def insert_context(connection):
            if device_state == "revoked":
                _insert_guest_device_context(
                    connection,
                    household_id=household_id,
                    device_id=device_id,
                    now=now,
                    last_sequence=0,
                )
                connection.exec_driver_sql(
                    "UPDATE devices SET revoked_at=? WHERE id=?",
                    (utc_storage(now), str(device_id)),
                )
            else:
                connection.exec_driver_sql(
                    "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                    "VALUES (?,?,?,?)",
                    (str(household_id), b"label", "Asia/Singapore", utc_storage(now)),
                )
            if device_state == "revoked":
                _insert_active_session(
                    connection,
                    household_id=household_id,
                    device_id=device_id,
                    session_id=session_id,
                    now=now,
                )
            # No valid session can reference a missing device. The real sequence
            # store rejects that device before it can persist the signed event.

        await _canonical_sql(uow_factory, insert_context, commit=True)

        def read_preconditions(connection):
            foreign_keys = connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one()
            device_count = connection.exec_driver_sql(
                "SELECT count(*) FROM devices WHERE id=?", (str(device_id),)
            ).scalar_one()
            session_count = connection.exec_driver_sql(
                "SELECT count(*) FROM sessions WHERE id=?", (str(session_id),)
            ).scalar_one()
            return foreign_keys, device_count, session_count

        foreign_keys, device_count, session_count = await _canonical_sql(
            uow_factory, read_preconditions
        )
        assert foreign_keys == 1
        assert (device_count, session_count) == ((1, 1) if device_state == "revoked" else (0, 0))

        with pytest.raises(ValueError, match="replayed device sequence"):
            await _persist_presentation_via_core_session(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                signing_key=signing_key,
                presentation_receipt_id=uuid4(),
                purpose="cloud_stt",
                disclosure_version="phase1-disclosure-v1",
                device_sequence=1,
                now=now,
            )
        counts = await _canonical_sql(uow_factory, _receipt_counts)
        assert counts == (0, 0, 0)

    await _canonical_await(uow_factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_core_session_signed_presentation_replay_rejects_outer_or_device_sequence_duplicates(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    container = case.identity
    assert container.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_id = uuid4()
    now = case.clock.now()

    async def exercise() -> None:
        def insert_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )
            _insert_active_session(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                now=now,
            )

        await _canonical_sql(uow_factory, insert_context, commit=True)

        await _persist_presentation_via_core_session(
            uow_factory=uow_factory,
            household_id=household_id,
            device_id=device_id,
            session_id=session_id,
            signing_key=signing_key,
            presentation_receipt_id=presentation_receipt_id,
            purpose="cloud_stt",
            disclosure_version="phase1-disclosure-v1",
            device_sequence=1,
            now=now,
        )

        with pytest.raises(ValueError, match="replayed device sequence|duplicate event receipt"):
            await _persist_presentation_via_core_session(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                signing_key=signing_key,
                presentation_receipt_id=presentation_receipt_id,
                purpose="cloud_stt",
                disclosure_version="phase1-disclosure-v1",
                device_sequence=1,
                now=now,
            )
        with pytest.raises(ValueError, match="replayed device sequence"):
            await _persist_presentation_via_core_session(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                signing_key=signing_key,
                presentation_receipt_id=uuid4(),
                purpose="cloud_reasoning",
                disclosure_version="phase1-disclosure-v1",
                device_sequence=1,
                now=now,
            )

        def assert_state(connection):
            receipt_count = connection.exec_driver_sql(
                "SELECT count(*) FROM event_receipts"
            ).scalar_one()
            assert receipt_count == 1

        await _canonical_sql(uow_factory, assert_state)

    await _canonical_await(uow_factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_signed_mid_sequence_failure_preserves_only_earlier_committed_purpose(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    container = case.identity
    assert container.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_ids = (uuid4(), uuid4(), uuid4())
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()

    async def exercise() -> None:
        def insert_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )
            _insert_active_session(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                now=now,
            )

        await _canonical_sql(uow_factory, insert_context, commit=True)

        await _persist_presentation_via_core_session(
            uow_factory=uow_factory,
            household_id=household_id,
            device_id=device_id,
            session_id=session_id,
            signing_key=signing_key,
            presentation_receipt_id=presentation_receipt_ids[0],
            purpose="cloud_stt",
            disclosure_version=disclosure_version,
            device_sequence=1,
            now=now,
        )

        with pytest.raises(ConsentDenied, match="guest_disclosure_presentation_mismatch"):
            await container.identity_services.guest_cloud_consents.accept_session_cloud(
                household_id,
                session_id,
                disclosure_version=disclosure_version,
                presenter=_PresentationSource(presentation_receipt_ids),
                responder=_ChallengeResponder("yes"),
                now=now,
            )

        def read_state(connection):
            challenges = [
                dict(row._mapping)
                for row in connection.exec_driver_sql(
                    "SELECT purpose,state FROM guest_disclosure_challenges ORDER BY issued_at,id"
                ).all()
            ]
            receipts = [
                dict(row._mapping)
                for row in connection.exec_driver_sql(
                    "SELECT purpose,presentation_receipt_id,granted "
                    "FROM guest_session_consent_receipts ORDER BY issued_at,id"
                ).all()
            ]
            return challenges, receipts

        challenges, receipts = await _canonical_sql(uow_factory, read_state)

        assert challenges == [{"purpose": "cloud_stt", "state": "accepted"}]
        assert receipts == [
            {
                "purpose": "cloud_stt",
                "presentation_receipt_id": str(presentation_receipt_ids[0]),
                "granted": 1,
            }
        ]

    await _canonical_await(uow_factory, exercise())
