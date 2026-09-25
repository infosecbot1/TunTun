from __future__ import annotations

import base64
import binascii
import os
import re
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.profile_consent_dtos import ProfileFilter
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage

_NONCE_BYTES = 12
_PAYLOAD_BYTES = 44
_TOKEN_BYTES = 72
_TOKEN_CHARACTERS = 96
_VERSION = b"\x01"
_SOURCE_KEY_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{7,127}$", re.ASCII)
_TOKEN = re.compile(r"^[A-Za-z0-9_-]{96}$", re.ASCII)
_HKDF_SALT = b"TunTun/owner-profile-cursor/key-split/v1"
_HKDF_INFO = b"TunTun/owner-profile-cursor-aead"
_PURPOSE = "owner.profile-list.cursor.v1"
_ORDER = "created_at,id:asc:v1"
_FAILURE = "owner_profile_cursor_invalid"


@dataclass(frozen=True, slots=True)
class ProfilePageBoundary:
    created_at: datetime
    subject_id: UUID

    def __post_init__(self) -> None:
        _validate_boundary(self)


class ProfileCursorCipher:
    """Purpose-separated opaque keyset cursor for owner profile lists."""

    __slots__ = ("_aead", "_household_id", "_source_key_id")

    def __init__(
        self,
        source_root: bytes,
        *,
        source_key_id: str,
        household_id: UUID,
    ) -> None:
        if type(source_root) is not bytes or len(source_root) != 32:
            raise ValueError("owner profile cursor source root must be exact 32 bytes")
        if type(source_key_id) is not str or _SOURCE_KEY_ID.fullmatch(source_key_id) is None:
            raise ValueError("owner profile cursor source key id is invalid")
        if type(household_id) is not UUID:
            raise TypeError("owner profile cursor household id must be an exact UUID")
        key = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=_HKDF_SALT,
            info=_HKDF_INFO,
        ).derive(source_root)
        self._aead = AESGCM(key)
        self._source_key_id = source_key_id
        self._household_id = household_id

    def seal(
        self,
        context: OwnerRequestContext,
        filters: ProfileFilter,
        boundary: ProfilePageBoundary,
    ) -> str:
        principal, validated_filters = self._validated_scope(context, filters)
        _validate_boundary(boundary)
        plaintext = (
            _VERSION + utc_storage(boundary.created_at).encode("ascii") + boundary.subject_id.bytes
        )
        if len(plaintext) != _PAYLOAD_BYTES:
            raise ValueError("owner profile cursor payload length is invalid")
        nonce = os.urandom(_NONCE_BYTES)
        encrypted = self._aead.encrypt(
            nonce,
            plaintext,
            self._aad(context, principal, validated_filters),
        )
        return base64.urlsafe_b64encode(nonce + encrypted).rstrip(b"=").decode("ascii")

    def open(
        self,
        context: OwnerRequestContext,
        filters: ProfileFilter,
        cursor: str,
    ) -> ProfilePageBoundary:
        try:
            principal, validated_filters = self._validated_scope(context, filters)
            raw = _decode_cursor(cursor)
            nonce = raw[:_NONCE_BYTES]
            plaintext = self._aead.decrypt(
                nonce,
                raw[_NONCE_BYTES:],
                self._aad(context, principal, validated_filters),
            )
            if len(plaintext) != _PAYLOAD_BYTES or plaintext[:1] != _VERSION:
                raise ValueError("owner profile cursor payload is invalid")
            created_at = parse_utc_storage(plaintext[1:28].decode("ascii"))
            subject_id = UUID(bytes=plaintext[28:])
            return ProfilePageBoundary(created_at=created_at, subject_id=subject_id)
        except (InvalidTag, TypeError, ValueError, UnicodeDecodeError) as exc:
            raise PermissionError(_FAILURE) from exc

    def _validated_scope(
        self,
        context: OwnerRequestContext,
        filters: ProfileFilter,
    ) -> tuple[AdminSessionPrincipal, ProfileFilter]:
        if type(context) is not OwnerRequestContext:
            raise TypeError("owner profile cursor context must be exact")
        if type(context.principal) is not AdminSessionPrincipal:
            raise TypeError("owner profile cursor principal must be exact")
        principal = AdminSessionPrincipal.model_validate(
            dict(context.principal.__dict__),
            strict=True,
        )
        if principal.access_mode != "loopback" or context.lan_origin_generation is not None:
            raise ValueError("owner profile cursor context is invalid")
        if principal.household_id != self._household_id:
            raise ValueError("owner profile cursor household is invalid")
        if type(filters) is not ProfileFilter:
            raise TypeError("owner profile cursor filters must be exact")
        validated_filters = ProfileFilter.model_validate(
            dict(filters.__dict__),
            strict=True,
        )
        return principal, validated_filters

    def _aad(
        self,
        context: OwnerRequestContext,
        principal: AdminSessionPrincipal,
        filters: ProfileFilter,
    ) -> bytes:
        return canonical_mapping_bytes(
            {
                "absolute_expires_at": utc_storage(principal.absolute_expires_at),
                "access_mode": principal.access_mode,
                "active": filters.active,
                "admin_session_id": str(principal.admin_session_id),
                "authenticated_at": utc_storage(principal.authenticated_at),
                "household_id": str(principal.household_id),
                "lan_origin_generation": context.lan_origin_generation,
                "limit": filters.limit,
                "order": _ORDER,
                "owner_generation": principal.owner_generation,
                "profile_class": (
                    None if filters.profile_class is None else filters.profile_class.value
                ),
                "profile_version": principal.profile_version,
                "purpose": _PURPOSE,
                "session_version": principal.session_version,
                "source_key_id": self._source_key_id,
                "subject_id": str(principal.subject_id),
            }
        )


def _validate_boundary(boundary: ProfilePageBoundary) -> None:
    if type(boundary) is not ProfilePageBoundary:
        raise TypeError("owner profile cursor boundary must be exact")
    if type(boundary.created_at) is not datetime:
        raise TypeError("owner profile cursor boundary time must be exact")
    utc_storage(boundary.created_at)
    if type(boundary.subject_id) is not UUID:
        raise TypeError("owner profile cursor boundary subject id must be exact")


def _decode_cursor(cursor: str) -> bytes:
    if type(cursor) is not str or _TOKEN.fullmatch(cursor) is None:
        raise ValueError("owner profile cursor token text is invalid")
    try:
        raw = base64.b64decode(cursor, altchars=b"-_", validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("owner profile cursor token encoding is invalid") from exc
    if len(cursor) != _TOKEN_CHARACTERS or len(raw) != _TOKEN_BYTES:
        raise ValueError("owner profile cursor token length is invalid")
    canonical = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    if canonical != cursor:
        raise ValueError("owner profile cursor token is noncanonical")
    return raw
