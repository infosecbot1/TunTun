from __future__ import annotations

import base64
import binascii
import os
import re
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, hmac
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.api.identity_memory_dtos import MemoryFilter
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage

_NONCE_BYTES = 12
_HANDLE_PAYLOAD_BYTES = 41
_HANDLE_TOKEN_BYTES = 69
_HANDLE_ENCODED_CHARACTERS = 111
_HANDLE_PREFIX = "memh_v1_"
_CURSOR_PAYLOAD_BYTES = 44
_CURSOR_TOKEN_BYTES = 72
_CURSOR_TOKEN_CHARACTERS = 96
_VERSION = b"\x01"
_MAX_VERSION = 2**53 - 1
_SOURCE_KEY_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{7,127}$", re.ASCII)
_HANDLE_TOKEN = re.compile(r"^[A-Z2-7]{111}$", re.ASCII)
_CURSOR_TOKEN = re.compile(r"^[A-Za-z0-9_-]{96}$", re.ASCII)
_HKDF_SALT = b"TunTun/owner-memory/key-split/v1"
_HANDLE_HKDF_INFO = b"TunTun/owner-memory-handle-aead"
_CURSOR_HKDF_INFO = b"TunTun/owner-memory-cursor-aead"
_PROFILE_REF_HKDF_INFO = b"TunTun/owner-memory-profile-ref-hmac"
_PARTICIPANT_REF_HKDF_INFO = b"TunTun/owner-memory-participant-ref-hmac"
_HANDLE_PURPOSE = "owner.memory.detail.handle.v1"
_CURSOR_PURPOSE = "owner.memory-list.cursor.v1"
_PROFILE_REF_PURPOSE = "owner.memory.content.profile-ref.v1"
_PARTICIPANT_REF_PURPOSE = "owner.memory.content.participant-ref.v1"
_PROFILE_REF_PREFIX = "profh_v1_"
_PARTICIPANT_REF_PREFIX = "parth_v1_"
_ORDER = "created_at,memory_id:asc:v1"
_FAILURE = "owner_memory_token_invalid"


@dataclass(frozen=True, slots=True)
class MemoryHandleTarget:
    memory_id: UUID
    subject_id: UUID
    version: int

    def __post_init__(self) -> None:
        _validate_target(self)


@dataclass(frozen=True, slots=True)
class MemoryPageBoundary:
    created_at: datetime
    memory_id: UUID

    def __post_init__(self) -> None:
        _validate_boundary(self)


class OwnerMemoryTokenCipher:
    """Session-scoped opaque locators, cursors, and non-resolving references."""

    __slots__ = (
        "_cursor_aead",
        "_handle_aead",
        "_household_id",
        "_participant_ref_key",
        "_profile_ref_key",
        "_source_key_id",
    )

    def __init__(
        self,
        source_root: bytes,
        *,
        source_key_id: str,
        household_id: UUID,
    ) -> None:
        if type(source_root) is not bytes or len(source_root) != 32:
            raise ValueError("owner memory token source root must be exact 32 bytes")
        if type(source_key_id) is not str or _SOURCE_KEY_ID.fullmatch(source_key_id) is None:
            raise ValueError("owner memory token source key id is invalid")
        if type(household_id) is not UUID:
            raise TypeError("owner memory token household id must be an exact UUID")
        self._handle_aead = AESGCM(_derive_key(source_root, _HANDLE_HKDF_INFO))
        self._cursor_aead = AESGCM(_derive_key(source_root, _CURSOR_HKDF_INFO))
        self._profile_ref_key = _derive_key(source_root, _PROFILE_REF_HKDF_INFO)
        self._participant_ref_key = _derive_key(source_root, _PARTICIPANT_REF_HKDF_INFO)
        self._source_key_id = source_key_id
        self._household_id = household_id

    def seal_memory(
        self,
        context: OwnerRequestContext,
        target: MemoryHandleTarget,
    ) -> str:
        principal, lan_origin_generation = self._validated_context(context)
        _validate_target(target)
        plaintext = (
            _VERSION
            + target.memory_id.bytes
            + target.subject_id.bytes
            + target.version.to_bytes(8, "big")
        )
        if len(plaintext) != _HANDLE_PAYLOAD_BYTES:
            raise ValueError("owner memory handle payload length is invalid")
        nonce = os.urandom(_NONCE_BYTES)
        encrypted = self._handle_aead.encrypt(
            nonce,
            plaintext,
            self._common_aad(
                principal,
                lan_origin_generation=lan_origin_generation,
                purpose=_HANDLE_PURPOSE,
            ),
        )
        encoded = base64.b32encode(nonce + encrypted).rstrip(b"=").decode("ascii")
        return _HANDLE_PREFIX + encoded

    def open_memory(
        self,
        context: OwnerRequestContext,
        handle: str,
    ) -> MemoryHandleTarget:
        try:
            principal, lan_origin_generation = self._validated_context(context)
            raw = _decode_handle(handle)
            plaintext = self._handle_aead.decrypt(
                raw[:_NONCE_BYTES],
                raw[_NONCE_BYTES:],
                self._common_aad(
                    principal,
                    lan_origin_generation=lan_origin_generation,
                    purpose=_HANDLE_PURPOSE,
                ),
            )
            if len(plaintext) != _HANDLE_PAYLOAD_BYTES or plaintext[:1] != _VERSION:
                raise ValueError("owner memory handle payload is invalid")
            target = MemoryHandleTarget(
                memory_id=UUID(bytes=plaintext[1:17]),
                subject_id=UUID(bytes=plaintext[17:33]),
                version=int.from_bytes(plaintext[33:41], "big"),
            )
            _validate_target(target)
            return target
        except (InvalidTag, TypeError, ValueError) as exc:
            raise PermissionError(_FAILURE) from exc

    def seal_cursor(
        self,
        context: OwnerRequestContext,
        filters: MemoryFilter,
        boundary: MemoryPageBoundary,
    ) -> str:
        principal, lan_origin_generation = self._validated_context(context)
        validated_filters = _validate_filters(filters)
        _validate_boundary(boundary)
        created_at = utc_storage(boundary.created_at).encode("ascii")
        if len(created_at) != 27:
            raise ValueError("owner memory cursor boundary time length is invalid")
        plaintext = _VERSION + created_at + boundary.memory_id.bytes
        if len(plaintext) != _CURSOR_PAYLOAD_BYTES:
            raise ValueError("owner memory cursor payload length is invalid")
        nonce = os.urandom(_NONCE_BYTES)
        encrypted = self._cursor_aead.encrypt(
            nonce,
            plaintext,
            self._cursor_aad(
                principal,
                lan_origin_generation=lan_origin_generation,
                filters=validated_filters,
            ),
        )
        return base64.urlsafe_b64encode(nonce + encrypted).rstrip(b"=").decode("ascii")

    def open_cursor(
        self,
        context: OwnerRequestContext,
        filters: MemoryFilter,
        cursor: str,
    ) -> MemoryPageBoundary:
        try:
            principal, lan_origin_generation = self._validated_context(context)
            validated_filters = _validate_filters(filters)
            raw = _decode_cursor(cursor)
            plaintext = self._cursor_aead.decrypt(
                raw[:_NONCE_BYTES],
                raw[_NONCE_BYTES:],
                self._cursor_aad(
                    principal,
                    lan_origin_generation=lan_origin_generation,
                    filters=validated_filters,
                ),
            )
            if len(plaintext) != _CURSOR_PAYLOAD_BYTES or plaintext[:1] != _VERSION:
                raise ValueError("owner memory cursor payload is invalid")
            created_text = plaintext[1:28]
            if len(created_text) != 27:
                raise ValueError("owner memory cursor boundary time length is invalid")
            created_at = parse_utc_storage(created_text.decode("ascii"))
            return MemoryPageBoundary(
                created_at=created_at,
                memory_id=UUID(bytes=plaintext[28:44]),
            )
        except (InvalidTag, TypeError, UnicodeDecodeError, ValueError) as exc:
            raise PermissionError(_FAILURE) from exc

    def profile_ref(
        self,
        context: OwnerRequestContext,
        parent: MemoryHandleTarget,
        profile_id: UUID,
    ) -> str:
        return self._reference(
            context,
            parent,
            profile_id,
            key=self._profile_ref_key,
            prefix=_PROFILE_REF_PREFIX,
            purpose=_PROFILE_REF_PURPOSE,
        )

    def participant_ref(
        self,
        context: OwnerRequestContext,
        parent: MemoryHandleTarget,
        participant_id: UUID,
    ) -> str:
        return self._reference(
            context,
            parent,
            participant_id,
            key=self._participant_ref_key,
            prefix=_PARTICIPANT_REF_PREFIX,
            purpose=_PARTICIPANT_REF_PURPOSE,
        )

    def _reference(
        self,
        context: OwnerRequestContext,
        parent: MemoryHandleTarget,
        referenced_id: UUID,
        *,
        key: bytes,
        prefix: str,
        purpose: str,
    ) -> str:
        principal, lan_origin_generation = self._validated_context(context)
        _validate_target(parent)
        if type(referenced_id) is not UUID:
            raise TypeError("owner memory reference id must be an exact UUID")
        payload = canonical_mapping_bytes(
            self._common_scope(
                principal,
                lan_origin_generation=lan_origin_generation,
                purpose=purpose,
            )
            | {
                "memory_id": str(parent.memory_id),
                "memory_subject_id": str(parent.subject_id),
                "memory_version": parent.version,
                "referenced_id": str(referenced_id),
            }
        )
        digest = hmac.HMAC(key, hashes.SHA256())
        digest.update(payload)
        return prefix + digest.finalize().hex()

    def _validated_context(
        self,
        context: OwnerRequestContext,
    ) -> tuple[AdminSessionPrincipal, None]:
        if type(context) is not OwnerRequestContext:
            raise TypeError("owner memory token context must be exact")
        try:
            context_principal = context.principal
            lan_origin_generation = context.lan_origin_generation
        except AttributeError as exc:
            raise TypeError("owner memory token context is invalid") from exc
        if type(context_principal) is not AdminSessionPrincipal:
            raise TypeError("owner memory token principal must be exact")
        principal = AdminSessionPrincipal.model_validate(
            dict(context_principal.__dict__),
            strict=True,
        )
        if principal.access_mode != "loopback" or lan_origin_generation is not None:
            raise ValueError("owner memory token context is invalid")
        if principal.household_id != self._household_id:
            raise ValueError("owner memory token household is invalid")
        return principal, lan_origin_generation

    def _common_scope(
        self,
        principal: AdminSessionPrincipal,
        *,
        lan_origin_generation: None,
        purpose: str,
    ) -> dict[str, object]:
        return {
            "absolute_expires_at": _normalized_time(principal.absolute_expires_at),
            "access_mode": principal.access_mode,
            "admin_session_id": str(principal.admin_session_id),
            "authenticated_at": _normalized_time(principal.authenticated_at),
            "household_id": str(principal.household_id),
            "lan_origin_generation": lan_origin_generation,
            "owner_generation": principal.owner_generation,
            "profile_version": principal.profile_version,
            "purpose": purpose,
            "session_version": principal.session_version,
            "source_key_id": self._source_key_id,
            "subject_id": str(principal.subject_id),
        }

    def _common_aad(
        self,
        principal: AdminSessionPrincipal,
        *,
        lan_origin_generation: None,
        purpose: str,
    ) -> bytes:
        return canonical_mapping_bytes(
            self._common_scope(
                principal,
                lan_origin_generation=lan_origin_generation,
                purpose=purpose,
            )
        )

    def _cursor_aad(
        self,
        principal: AdminSessionPrincipal,
        *,
        lan_origin_generation: None,
        filters: MemoryFilter,
    ) -> bytes:
        return canonical_mapping_bytes(
            self._common_scope(
                principal,
                lan_origin_generation=lan_origin_generation,
                purpose=_CURSOR_PURPOSE,
            )
            | {
                "consent_health": sorted(filters.consent_health),
                "created_after": _optional_normalized_time(filters.created_after),
                "created_before": _optional_normalized_time(filters.created_before),
                "expires_before": _optional_normalized_time(filters.expires_before),
                "kinds": sorted(filters.kinds),
                "limit": filters.limit,
                "order": _ORDER,
                "profile_id": (None if filters.profile_id is None else str(filters.profile_id)),
                "review_before": _optional_normalized_time(filters.review_before),
                "sensitivity_bands": sorted(filters.sensitivity_bands),
                "states": sorted(filters.states),
            }
        )


def _derive_key(source_root: bytes, info: bytes) -> bytes:
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=_HKDF_SALT,
        info=info,
    ).derive(source_root)


def _validate_target(target: MemoryHandleTarget) -> None:
    if type(target) is not MemoryHandleTarget:
        raise TypeError("owner memory handle target must be exact")
    if type(target.memory_id) is not UUID:
        raise TypeError("owner memory handle memory id must be an exact UUID")
    if type(target.subject_id) is not UUID:
        raise TypeError("owner memory handle subject id must be an exact UUID")
    if type(target.version) is not int:
        raise TypeError("owner memory handle version must be an exact integer")
    if not 1 <= target.version <= _MAX_VERSION:
        raise ValueError("owner memory handle version is outside the safe domain")


def _validate_boundary(boundary: MemoryPageBoundary) -> None:
    if type(boundary) is not MemoryPageBoundary:
        raise TypeError("owner memory cursor boundary must be exact")
    if type(boundary.created_at) is not datetime:
        raise TypeError("owner memory cursor boundary time must be exact")
    encoded = utc_storage(boundary.created_at).encode("ascii")
    if len(encoded) != 27 or parse_utc_storage(encoded.decode("ascii")) != boundary.created_at:
        raise ValueError("owner memory cursor boundary time is invalid")
    if type(boundary.memory_id) is not UUID:
        raise TypeError("owner memory cursor boundary memory id must be an exact UUID")


def _validate_filters(filters: MemoryFilter) -> MemoryFilter:
    if type(filters) is not MemoryFilter:
        raise TypeError("owner memory cursor filters must be exact")
    validated = MemoryFilter.model_validate(dict(filters.__dict__), strict=True)
    for value in (
        validated.created_after,
        validated.created_before,
        validated.review_before,
        validated.expires_before,
    ):
        if value is not None:
            _normalized_time(value)
    return validated


def _normalized_time(value: datetime) -> str:
    if type(value) is not datetime:
        raise TypeError("owner memory token timestamp must be an exact datetime")
    encoded = utc_storage(value)
    if len(encoded.encode("ascii")) != 27:
        raise ValueError("owner memory token timestamp length is invalid")
    parse_utc_storage(encoded)
    return encoded


def _optional_normalized_time(value: datetime | None) -> str | None:
    return None if value is None else _normalized_time(value)


def _decode_handle(handle: str) -> bytes:
    if type(handle) is not str or not handle.startswith(_HANDLE_PREFIX):
        raise ValueError("owner memory handle text is invalid")
    encoded = handle[len(_HANDLE_PREFIX) :]
    if len(encoded) != _HANDLE_ENCODED_CHARACTERS or _HANDLE_TOKEN.fullmatch(encoded) is None:
        raise ValueError("owner memory handle text is invalid")
    try:
        raw = base64.b32decode(encoded + "=" * (-len(encoded) % 8))
    except (binascii.Error, ValueError) as exc:
        raise ValueError("owner memory handle encoding is invalid") from exc
    if len(raw) != _HANDLE_TOKEN_BYTES:
        raise ValueError("owner memory handle length is invalid")
    canonical = base64.b32encode(raw).rstrip(b"=").decode("ascii")
    if canonical != encoded:
        raise ValueError("owner memory handle encoding is noncanonical")
    return raw


def _decode_cursor(cursor: str) -> bytes:
    if type(cursor) is not str or _CURSOR_TOKEN.fullmatch(cursor) is None:
        raise ValueError("owner memory cursor text is invalid")
    try:
        raw = base64.b64decode(cursor, altchars=b"-_", validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("owner memory cursor encoding is invalid") from exc
    if len(cursor) != _CURSOR_TOKEN_CHARACTERS or len(raw) != _CURSOR_TOKEN_BYTES:
        raise ValueError("owner memory cursor length is invalid")
    canonical = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    if canonical != cursor:
        raise ValueError("owner memory cursor encoding is noncanonical")
    return raw


__all__ = (
    "MemoryHandleTarget",
    "MemoryPageBoundary",
    "OwnerMemoryTokenCipher",
)
