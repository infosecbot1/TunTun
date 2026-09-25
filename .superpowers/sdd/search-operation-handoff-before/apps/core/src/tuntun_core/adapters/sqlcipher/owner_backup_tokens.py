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
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage

_NONCE_BYTES = 12
_CURSOR_PAYLOAD_BYTES = 44
_CURSOR_TOKEN_BYTES = 72
_CURSOR_TOKEN_CHARACTERS = 116
_HANDLE_PAYLOAD_BYTES = 17
_HANDLE_TOKEN_BYTES = 45
_HANDLE_TOKEN_CHARACTERS = 72
_VERSION = b"\x01"
_CURSOR_PREFIX = "curh_v1_"
_HANDLE_PREFIX = "backh_v1_"
_SOURCE_KEY_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{7,127}$", re.ASCII)
_CURSOR_TOKEN = re.compile(r"^[A-Z2-7]{116}$", re.ASCII)
_HANDLE_TOKEN = re.compile(r"^[A-Z2-7]{72}$", re.ASCII)
_HKDF_SALT = b"TunTun/owner-backup-token/key-split/v1"
_CURSOR_HKDF_INFO = b"TunTun/owner-backup-cursor-aead"
_HANDLE_HKDF_INFO = b"TunTun/owner-backup-handle-aead"
_CURSOR_PURPOSE = "owner.backup-list.cursor.v1"
_HANDLE_PURPOSE = "owner.backup-list.handle.v1"
_ORDER = "created_at,backup_id:desc:v1"
_PAGE_SIZE = 100
_FAILURE = "owner_backup_token_invalid"


@dataclass(frozen=True, slots=True)
class BackupPageBoundary:
    created_at: datetime
    backup_id: UUID

    def __post_init__(self) -> None:
        _validate_boundary(self)


class BackupTokenCipher:
    """Purpose-separated opaque cursor and handle codec for owner backup lists."""

    __slots__ = ("_cursor_aead", "_handle_aead", "_household_id", "_source_key_id")

    def __init__(
        self,
        source_root: bytes,
        *,
        source_key_id: str,
        household_id: UUID,
    ) -> None:
        if type(source_root) is not bytes or len(source_root) != 32:
            raise ValueError("owner backup token source root must be exact 32 bytes")
        if type(source_key_id) is not str or _SOURCE_KEY_ID.fullmatch(source_key_id) is None:
            raise ValueError("owner backup token source key id is invalid")
        if type(household_id) is not UUID:
            raise TypeError("owner backup token household id must be an exact UUID")
        self._cursor_aead = AESGCM(_derive_key(source_root, _CURSOR_HKDF_INFO))
        self._handle_aead = AESGCM(_derive_key(source_root, _HANDLE_HKDF_INFO))
        self._source_key_id = source_key_id
        self._household_id = household_id

    def seal_cursor(
        self,
        context: OwnerRequestContext,
        boundary: BackupPageBoundary,
    ) -> str:
        principal = self._validated_scope(context)
        _validate_boundary(boundary)
        plaintext = (
            _VERSION + utc_storage(boundary.created_at).encode("ascii") + boundary.backup_id.bytes
        )
        if len(plaintext) != _CURSOR_PAYLOAD_BYTES:
            raise ValueError("owner backup cursor payload length is invalid")
        return _seal(
            self._cursor_aead,
            plaintext,
            self._aad(context, principal, _CURSOR_PURPOSE),
            _CURSOR_PREFIX,
        )

    def open_cursor(
        self,
        context: OwnerRequestContext,
        cursor: str,
    ) -> BackupPageBoundary:
        try:
            principal = self._validated_scope(context)
            raw = _decode_token(
                cursor,
                prefix=_CURSOR_PREFIX,
                pattern=_CURSOR_TOKEN,
                encoded_characters=_CURSOR_TOKEN_CHARACTERS,
                token_bytes=_CURSOR_TOKEN_BYTES,
            )
            nonce = raw[:_NONCE_BYTES]
            plaintext = self._cursor_aead.decrypt(
                nonce,
                raw[_NONCE_BYTES:],
                self._aad(context, principal, _CURSOR_PURPOSE),
            )
            if len(plaintext) != _CURSOR_PAYLOAD_BYTES or plaintext[:1] != _VERSION:
                raise ValueError("owner backup cursor payload is invalid")
            created_at = parse_utc_storage(plaintext[1:28].decode("ascii"))
            backup_id = UUID(bytes=plaintext[28:])
            return BackupPageBoundary(created_at=created_at, backup_id=backup_id)
        except (InvalidTag, TypeError, ValueError, UnicodeDecodeError) as exc:
            raise PermissionError(_FAILURE) from exc

    def seal_handle(self, context: OwnerRequestContext, backup_id: UUID) -> str:
        principal = self._validated_scope(context)
        if type(backup_id) is not UUID:
            raise TypeError("owner backup handle id must be an exact UUID")
        plaintext = _VERSION + backup_id.bytes
        if len(plaintext) != _HANDLE_PAYLOAD_BYTES:
            raise ValueError("owner backup handle payload length is invalid")
        return _seal(
            self._handle_aead,
            plaintext,
            self._aad(context, principal, _HANDLE_PURPOSE),
            _HANDLE_PREFIX,
        )

    def open_handle(self, context: OwnerRequestContext, handle: str) -> UUID:
        try:
            principal = self._validated_scope(context)
            raw = _decode_token(
                handle,
                prefix=_HANDLE_PREFIX,
                pattern=_HANDLE_TOKEN,
                encoded_characters=_HANDLE_TOKEN_CHARACTERS,
                token_bytes=_HANDLE_TOKEN_BYTES,
            )
            nonce = raw[:_NONCE_BYTES]
            plaintext = self._handle_aead.decrypt(
                nonce,
                raw[_NONCE_BYTES:],
                self._aad(context, principal, _HANDLE_PURPOSE),
            )
            if len(plaintext) != _HANDLE_PAYLOAD_BYTES or plaintext[:1] != _VERSION:
                raise ValueError("owner backup handle payload is invalid")
            return UUID(bytes=plaintext[1:])
        except (InvalidTag, TypeError, ValueError) as exc:
            raise PermissionError(_FAILURE) from exc

    def _validated_scope(self, context: OwnerRequestContext) -> AdminSessionPrincipal:
        if type(context) is not OwnerRequestContext:
            raise TypeError("owner backup token context must be exact")
        try:
            context_principal = context.principal
            lan_origin_generation = context.lan_origin_generation
        except AttributeError as exc:
            raise TypeError("owner backup token context is invalid") from exc
        if type(context_principal) is not AdminSessionPrincipal:
            raise TypeError("owner backup token principal must be exact")
        principal = AdminSessionPrincipal.model_validate(
            dict(context_principal.__dict__),
            strict=True,
        )
        if principal.access_mode != "loopback" or lan_origin_generation is not None:
            raise ValueError("owner backup token context is invalid")
        if principal.household_id != self._household_id:
            raise ValueError("owner backup token household is invalid")
        return principal

    def _aad(
        self,
        context: OwnerRequestContext,
        principal: AdminSessionPrincipal,
        purpose: str,
    ) -> bytes:
        return canonical_mapping_bytes(
            {
                "absolute_expires_at": utc_storage(principal.absolute_expires_at),
                "access_mode": principal.access_mode,
                "admin_session_id": str(principal.admin_session_id),
                "authenticated_at": utc_storage(principal.authenticated_at),
                "household_id": str(principal.household_id),
                "lan_origin_generation": context.lan_origin_generation,
                "limit": _PAGE_SIZE,
                "order": _ORDER,
                "owner_generation": principal.owner_generation,
                "profile_version": principal.profile_version,
                "purpose": purpose,
                "session_version": principal.session_version,
                "source_key_id": self._source_key_id,
                "subject_id": str(principal.subject_id),
            }
        )


def _derive_key(source_root: bytes, info: bytes) -> bytes:
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=_HKDF_SALT,
        info=info,
    ).derive(source_root)


def _seal(aead: AESGCM, plaintext: bytes, aad: bytes, prefix: str) -> str:
    nonce = os.urandom(_NONCE_BYTES)
    encrypted = aead.encrypt(nonce, plaintext, aad)
    encoded = base64.b32encode(nonce + encrypted).rstrip(b"=").decode("ascii")
    return prefix + encoded


def _validate_boundary(boundary: BackupPageBoundary) -> None:
    if type(boundary) is not BackupPageBoundary:
        raise TypeError("owner backup cursor boundary must be exact")
    if type(boundary.created_at) is not datetime:
        raise TypeError("owner backup cursor boundary time must be exact")
    utc_storage(boundary.created_at)
    if type(boundary.backup_id) is not UUID:
        raise TypeError("owner backup cursor boundary backup id must be exact")


def _decode_token(
    token: str,
    *,
    prefix: str,
    pattern: re.Pattern[str],
    encoded_characters: int,
    token_bytes: int,
) -> bytes:
    if type(token) is not str or not token.startswith(prefix):
        raise ValueError("owner backup token text is invalid")
    encoded = token[len(prefix) :]
    if len(encoded) != encoded_characters or pattern.fullmatch(encoded) is None:
        raise ValueError("owner backup token text is invalid")
    try:
        raw = base64.b32decode(encoded + "=" * (-len(encoded) % 8))
    except (binascii.Error, ValueError) as exc:
        raise ValueError("owner backup token encoding is invalid") from exc
    if len(raw) != token_bytes:
        raise ValueError("owner backup token length is invalid")
    canonical = base64.b32encode(raw).rstrip(b"=").decode("ascii")
    if canonical != encoded:
        raise ValueError("owner backup token encoding is noncanonical")
    return raw
