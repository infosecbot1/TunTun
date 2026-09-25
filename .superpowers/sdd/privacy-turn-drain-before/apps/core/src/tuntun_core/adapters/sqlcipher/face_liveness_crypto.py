from __future__ import annotations

import base64
import binascii
import hmac
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal, cast
from uuid import UUID

from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage

FACE_LIVENESS_OPERATION = "identity.face_liveness"
FACE_LIVENESS_KIND = "face_liveness_v1"
FACE_LIVENESS_SCOPE_PREFIX = f"{FACE_LIVENESS_KIND}:"
FACE_LIVENESS_SECONDS = 10

_BINDING_PURPOSE = "identity.face-liveness.binding-scope.v1"
_STEPS_PURPOSE = "identity.face-liveness.steps.v1"
_SNAPSHOT_PURPOSE = "identity.face-liveness.snapshot.v1"
_ROW_PURPOSE = "identity.face-liveness.row-envelope.v1"
_KEY_ID_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:-")
_LOWER_HEX = frozenset("0123456789abcdef")
_STEPS: tuple[tuple[str, str], ...] = (
    ("blink", "left"),
    ("blink", "right"),
    ("left", "blink"),
    ("left", "right"),
    ("right", "blink"),
    ("right", "left"),
)
FaceChallengeState = Literal["open", "succeeded", "failed"]


@dataclass(frozen=True, slots=True)
class FaceLivenessDescriptor:
    challenge_id: UUID
    operation: str
    scope: str
    key_id: str
    issued_at: datetime
    expires_at: datetime

    def __post_init__(self) -> None:
        if (
            type(self.challenge_id) is not UUID
            or self.operation != FACE_LIVENESS_OPERATION
            or not _valid_scope(self.scope)
        ):
            raise ValueError("face_challenge_invalid")
        _require_key_id(self.key_id)
        _validate_window(self.issued_at, self.expires_at)


@dataclass(frozen=True, slots=True)
class FaceLivenessRow:
    id: str
    operation: str
    scope: str
    idempotency_key: str
    state: str
    result_hmac_key_id: str
    result_hmac_b64: str
    first_seen_at: str
    last_seen_at: str
    expires_at: str


@dataclass(frozen=True, slots=True)
class AuthenticatedFaceLivenessRow:
    challenge_id: UUID
    operation: str
    scope: str
    idempotency_key: UUID
    state: FaceChallengeState
    key_id: str
    row_hmac_b64: str
    issued_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    steps: tuple[str, str]
    snapshot_commitment: bytes


class FaceLivenessCrypto:
    def __init__(self, root_key: bytes, *, key_id: str) -> None:
        if type(root_key) is not bytes or len(root_key) != 32:
            raise ValueError("face challenge root must be exact 32 bytes")
        self._root_key = root_key
        self.key_id = _require_key_id(key_id)

    def binding_scope(self, binding: ActionBinding) -> str:
        if type(binding) is not ActionBinding:
            raise TypeError("face challenge binding must be exact")
        digest = self._commit_bytes(_BINDING_PURPOSE, canonical_bytes(binding))
        return f"{FACE_LIVENESS_SCOPE_PREFIX}{digest.hex()}"

    def descriptor(
        self,
        challenge_id: UUID,
        scope: str,
        issued_at: datetime,
        expires_at: datetime,
    ) -> FaceLivenessDescriptor:
        return FaceLivenessDescriptor(
            challenge_id=challenge_id,
            operation=FACE_LIVENESS_OPERATION,
            scope=scope,
            key_id=self.key_id,
            issued_at=issued_at,
            expires_at=expires_at,
        )

    def derive_steps(self, descriptor: FaceLivenessDescriptor) -> tuple[str, str]:
        digest = self._commit_bytes(_STEPS_PURPOSE, _descriptor_bytes(descriptor))
        for candidate in digest:
            if candidate < 252:
                return _STEPS[candidate % len(_STEPS)]
        raise ValueError("face_challenge_step_derivation_failed")

    def snapshot_commitment(
        self,
        descriptor: FaceLivenessDescriptor,
        steps: tuple[str, str],
    ) -> bytes:
        _require_steps(steps)
        return self._commit_bytes(
            _SNAPSHOT_PURPOSE,
            canonical_mapping_bytes(
                {
                    "descriptor": _descriptor_mapping(descriptor),
                    "steps": steps,
                }
            ),
        )

    def seal_row(
        self,
        *,
        challenge_id: UUID,
        scope: str,
        state: FaceChallengeState,
        issued_at: datetime,
        last_seen_at: datetime,
        expires_at: datetime,
    ) -> FaceLivenessRow:
        descriptor = self.descriptor(challenge_id, scope, issued_at, expires_at)
        steps = self.derive_steps(descriptor)
        _validate_state_times(state, issued_at, last_seen_at, expires_at)
        challenge_id_text = str(challenge_id)
        issued_at_text = utc_storage(issued_at)
        last_seen_at_text = utc_storage(last_seen_at)
        expires_at_text = utc_storage(expires_at)
        persisted = {
            "id": challenge_id_text,
            "operation": FACE_LIVENESS_OPERATION,
            "scope": scope,
            "idempotency_key": challenge_id_text,
            "state": state,
            "result_hmac_key_id": self.key_id,
            "first_seen_at": issued_at_text,
            "last_seen_at": last_seen_at_text,
            "expires_at": expires_at_text,
            "steps": steps,
        }
        row_mac = self._commit_bytes(_ROW_PURPOSE, canonical_mapping_bytes(persisted))
        return FaceLivenessRow(
            id=challenge_id_text,
            operation=FACE_LIVENESS_OPERATION,
            scope=scope,
            idempotency_key=challenge_id_text,
            state=state,
            result_hmac_key_id=self.key_id,
            result_hmac_b64=base64.b64encode(row_mac).decode("ascii"),
            first_seen_at=issued_at_text,
            last_seen_at=last_seen_at_text,
            expires_at=expires_at_text,
        )

    def authenticate_row(self, row: FaceLivenessRow) -> AuthenticatedFaceLivenessRow:
        if type(row) is not FaceLivenessRow:
            raise TypeError("face challenge row must be owned scalar data")
        try:
            challenge_id = _canonical_uuid(row.id)
            idempotency_key = _canonical_uuid(row.idempotency_key)
            if challenge_id != idempotency_key:
                raise ValueError("face_challenge_invalid")
            if row.operation != FACE_LIVENESS_OPERATION or not _valid_scope(row.scope):
                raise ValueError("face_challenge_invalid")
            if row.result_hmac_key_id != self.key_id:
                raise PermissionError("face_challenge_invalid")
            _require_key_id(row.result_hmac_key_id)
            state = _require_state(row.state)
            issued_at = parse_utc_storage(row.first_seen_at)
            last_seen_at = parse_utc_storage(row.last_seen_at)
            expires_at = parse_utc_storage(row.expires_at)
            _validate_window(issued_at, expires_at)
            _validate_state_times(state, issued_at, last_seen_at, expires_at)
            supplied_mac = _canonical_hmac(row.result_hmac_b64)
            descriptor = self.descriptor(challenge_id, row.scope, issued_at, expires_at)
            steps = self.derive_steps(descriptor)
            expected = self.seal_row(
                challenge_id=challenge_id,
                scope=row.scope,
                state=state,
                issued_at=issued_at,
                last_seen_at=last_seen_at,
                expires_at=expires_at,
            )
            expected_mac = _canonical_hmac(expected.result_hmac_b64)
            if not hmac.compare_digest(supplied_mac, expected_mac):
                raise PermissionError("face_challenge_invalid")
            snapshot = self.snapshot_commitment(descriptor, steps)
        except PermissionError:
            raise
        except (TypeError, ValueError, binascii.Error) as error:
            raise PermissionError("face_challenge_invalid") from error
        return AuthenticatedFaceLivenessRow(
            challenge_id=challenge_id,
            operation=row.operation,
            scope=row.scope,
            idempotency_key=idempotency_key,
            state=state,
            key_id=row.result_hmac_key_id,
            row_hmac_b64=row.result_hmac_b64,
            issued_at=issued_at,
            last_seen_at=last_seen_at,
            expires_at=expires_at,
            steps=steps,
            snapshot_commitment=snapshot,
        )

    def scope_matches(self, authenticated_scope: str, binding: ActionBinding) -> bool:
        supplied = self.binding_scope(binding)
        return hmac.compare_digest(authenticated_scope.encode("ascii"), supplied.encode("ascii"))

    def _commit_bytes(self, purpose: str, body: bytes) -> bytes:
        commitment = commit_private(self._root_key, self.key_id, purpose, body)
        return base64.b64decode(commitment.value_b64, validate=True)


def _descriptor_mapping(descriptor: FaceLivenessDescriptor) -> dict[str, object]:
    if type(descriptor) is not FaceLivenessDescriptor:
        raise TypeError("face challenge descriptor must be exact")
    return {
        "challenge_id": descriptor.challenge_id,
        "operation": descriptor.operation,
        "scope": descriptor.scope,
        "key_id": descriptor.key_id,
        "issued_at": descriptor.issued_at,
        "expires_at": descriptor.expires_at,
    }


def _descriptor_bytes(descriptor: FaceLivenessDescriptor) -> bytes:
    return canonical_mapping_bytes(_descriptor_mapping(descriptor))


def _require_key_id(value: object) -> str:
    if (
        type(value) is not str
        or not 8 <= len(value) <= 128
        or any(character not in _KEY_ID_CHARS for character in value)
    ):
        raise ValueError("face challenge key id must be bounded canonical ASCII")
    return value


def _canonical_uuid(value: object) -> UUID:
    if type(value) is not str:
        raise ValueError("face_challenge_invalid")
    parsed = UUID(value)
    if str(parsed) != value:
        raise ValueError("face_challenge_invalid")
    return parsed


def _canonical_hmac(value: object) -> bytes:
    if type(value) is not str:
        raise ValueError("face_challenge_invalid")
    decoded = base64.b64decode(value, validate=True)
    if len(decoded) != 32 or base64.b64encode(decoded).decode("ascii") != value:
        raise ValueError("face_challenge_invalid")
    return decoded


def _valid_scope(value: object) -> bool:
    return (
        type(value) is str
        and len(value) == len(FACE_LIVENESS_SCOPE_PREFIX) + 64
        and value.startswith(FACE_LIVENESS_SCOPE_PREFIX)
        and all(character in _LOWER_HEX for character in value[len(FACE_LIVENESS_SCOPE_PREFIX) :])
    )


def _require_state(value: object) -> FaceChallengeState:
    if type(value) is not str or value not in {"open", "succeeded", "failed"}:
        raise ValueError("face_challenge_invalid")
    return cast(FaceChallengeState, value)


def _require_steps(value: tuple[str, str]) -> None:
    if type(value) is not tuple or len(value) != 2 or value not in _STEPS:
        raise ValueError("face_challenge_invalid")


def _validate_window(issued_at: datetime, expires_at: datetime) -> None:
    if (
        type(issued_at) is not datetime
        or issued_at.tzinfo is None
        or issued_at.utcoffset() is None
        or type(expires_at) is not datetime
        or expires_at.tzinfo is None
        or expires_at.utcoffset() is None
        or not issued_at < expires_at <= issued_at + timedelta(seconds=FACE_LIVENESS_SECONDS)
    ):
        raise ValueError("face_challenge_invalid")


def _validate_state_times(
    state: FaceChallengeState,
    issued_at: datetime,
    last_seen_at: datetime,
    expires_at: datetime,
) -> None:
    if (
        type(last_seen_at) is not datetime
        or last_seen_at.tzinfo is None
        or last_seen_at.utcoffset() is None
        or last_seen_at < issued_at
        or (state == "open" and last_seen_at != issued_at)
        or (state == "succeeded" and last_seen_at >= expires_at)
    ):
        raise ValueError("face_challenge_invalid")
