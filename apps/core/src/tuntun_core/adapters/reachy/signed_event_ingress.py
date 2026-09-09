from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from tuntun_contracts.base import JCS_MAX_SAFE_INTEGER, parse_contract_json
from tuntun_contracts.events import (
    EventEnvelope,
    GuestDisclosurePresentedPayload,
    SignedEventEnvelope,
    StopRequestedPayload,
)
from tuntun_contracts.reachy_control import verify_envelope
from tuntun_contracts.reachy_wire import MAX_CONTROL_PAYLOAD_BYTES
from tuntun_core.adapters.reachy.sequence_store import PersistentSequenceStore
from tuntun_core.adapters.reachy.stop_input import ReachySignedStopInputPort


class ProductionReachySignedEventIngress:
    """Persist verified Reachy events and publish accepted stop input."""

    def __init__(
        self,
        sequence_store: PersistentSequenceStore,
        *,
        stop_input: ReachySignedStopInputPort | None = None,
    ) -> None:
        if type(sequence_store) is not PersistentSequenceStore:
            raise TypeError("production reachy sequence store required")
        if stop_input is not None and type(stop_input) is not ReachySignedStopInputPort:
            raise TypeError("production reachy stop input required")
        self._sequence_store = sequence_store
        self._stop_input = stop_input

    async def accept(
        self,
        payload: bytes,
        *,
        household_id: UUID,
        device_id: UUID,
        tls_peer_sha256: str,
        public_key: Any,
        signing_key_id: str,
        hmac_root: bytes,
        hmac_key_id: str,
        outer_sequence: int,
        outer_correlation_id: UUID,
        now: datetime,
    ) -> None:
        _require_exact_uuid(household_id, "household_id")
        _require_exact_uuid(device_id, "device_id")
        _require_exact_uuid(outer_correlation_id, "outer_correlation_id")
        _require_tls_peer(tls_peer_sha256)
        _require_key_id(signing_key_id, "signing_key_id")
        _require_key_id(hmac_key_id, "hmac_key_id")
        _require_hmac_root(hmac_root)
        _require_outer_sequence(outer_sequence)
        if not isinstance(public_key, Ed25519PublicKey):
            raise TypeError("reachy signed event public key required")
        signed = parse_contract_json(
            SignedEventEnvelope,
            payload,
            max_bytes=MAX_CONTROL_PAYLOAD_BYTES,
            require_canonical=True,
        )
        if signed.signing_key_id != signing_key_id:
            raise ValueError("signed event signing key mismatch")
        if signed.envelope.payload_commitment.key_id != hmac_key_id:
            raise ValueError("signed event HMAC key mismatch")
        event = verify_envelope(
            public_key,
            signing_key_id,
            {hmac_key_id: hmac_root},
            signed,
            household_id,
            device_id,
            now,
        )
        _require_outer_binding(
            event,
            outer_sequence=outer_sequence,
            outer_correlation_id=outer_correlation_id,
        )
        _require_nonzero_event_ids(event)
        payload_type = type(event.payload)
        if payload_type is GuestDisclosurePresentedPayload:
            await self._sequence_store.accept(event)
            return
        if payload_type is StopRequestedPayload and self._stop_input is not None:
            await self._sequence_store.accept(event)
            publish_verified_stop = self._stop_input.publish_verified_stop
            publish_verified_stop(event)
            return
        raise PermissionError("unsupported_verified_reachy_event")


def _require_outer_binding(
    event: EventEnvelope,
    *,
    outer_sequence: int,
    outer_correlation_id: UUID,
) -> None:
    if event.device_sequence != outer_sequence or event.correlation_id != outer_correlation_id:
        raise ValueError("signed event frame binding mismatch")


def _require_exact_uuid(value: UUID, label: str) -> None:
    if type(value) is not UUID:
        raise TypeError(f"{label} must be an exact UUID")
    if value.int == 0:
        raise ValueError(f"{label} must be nonzero")


def _require_tls_peer(value: str) -> None:
    if (
        type(value) is not str
        or len(value) != 64
        or any(character not in "0123456789abcdef" for character in value)
    ):
        raise ValueError("reachy signed event TLS peer invalid")


def _require_key_id(value: str, label: str) -> None:
    if type(value) is not str or not 8 <= len(value) <= 128:
        raise ValueError(f"reachy signed event {label} invalid")


def _require_hmac_root(value: bytes) -> None:
    if type(value) is not bytes or len(value) != 32:
        raise ValueError("reachy signed event HMAC root invalid")


def _require_outer_sequence(value: int) -> None:
    if type(value) is not int or not 1 <= value <= JCS_MAX_SAFE_INTEGER:
        raise ValueError("reachy signed event outer sequence invalid")


def _require_nonzero_event_ids(event: EventEnvelope) -> None:
    _require_exact_uuid(event.event_id, "event_id")
    _require_exact_uuid(event.household_id, "household_id")
    _require_exact_uuid(event.device_id, "device_id")
    _require_exact_uuid(event.correlation_id, "correlation_id")
    if event.session_id is not None:
        _require_exact_uuid(event.session_id, "session_id")
    if event.causation_id is not None:
        _require_exact_uuid(event.causation_id, "causation_id")
