"""Session-scoped approval metadata tokens, not mutation authorization."""

from __future__ import annotations

import base64
import os
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from pydantic import BaseModel
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.api.owner_admin_dtos import ApprovalFilter
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.services.actions.approval_evidence import ApprovalRequestKey
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage

_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
_SALT = b"TunTun/owner-approval/key-split/v1"
_REQUEST_PURPOSE = "owner.approval.request.handle.v1"
_CURSOR_PURPOSE = "owner.approval-list.cursor.v1"
_ORDER = "created_at,namespace,request_id,request_version:asc:v1"
_FAILURE = "owner_approval_token_invalid"


def _require(condition: bool) -> None:
    if not condition:
        raise ValueError(_FAILURE)


def _utc(value: datetime) -> None:
    _require(
        type(value) is datetime and value.tzinfo is not None and value.utcoffset() == timedelta(0)
    )
    _require(len(utc_storage(value)) == 27)


def _expiry_integer(value: datetime) -> int:
    _utc(value)
    delta = value - _EPOCH
    micros = (delta.days * 86400 + delta.seconds) * 1000000 + delta.microseconds
    _require(0 <= micros < 2**64)
    return micros


def _key(value: ApprovalRequestKey) -> None:
    _require(type(value) is ApprovalRequestKey)
    value.__post_init__()


@dataclass(frozen=True, slots=True)
class ApprovalHandleTarget:
    key: ApprovalRequestKey
    target_id: UUID | None
    pending_at_issuance: bool
    expires_at: datetime

    def __post_init__(self) -> None:
        _key(self.key)
        _require(self.target_id is None or type(self.target_id) is UUID)
        _require(type(self.pending_at_issuance) is bool)
        _expiry_integer(self.expires_at)


@dataclass(frozen=True, slots=True)
class ApprovalCursorTarget:
    created_at: datetime
    key: ApprovalRequestKey
    expires_at: datetime

    def __post_init__(self) -> None:
        _utc(self.created_at)
        _key(self.key)
        _expiry_integer(self.expires_at)


def _model[M: BaseModel](value: M, cls: type[M]) -> M:
    """These two flat models must not silently normalize copied scalar values."""
    _require(type(value) is cls)
    _require(set(value.__dict__) == set(cls.model_fields) and not value.__pydantic_extra__)
    rebuilt = cls.model_validate(dict(value.__dict__), strict=True)
    for name in cls.model_fields:
        left, right = getattr(value, name), getattr(rebuilt, name)
        _require(type(left) in (type(None), str, int, UUID, datetime))
        _require(type(left) is type(right) and left == right)
    return rebuilt


def _decode(token: str, prefix: str, size: int) -> bytes:
    _require(
        type(token) is str
        and len(token) <= 512
        and len(token) == size + 8
        and token.startswith(prefix)
    )
    encoded = token[8:]
    _require(re.fullmatch(r"[A-Za-z0-9_-]+", encoded, flags=re.ASCII) is not None)
    result = base64.b64decode(encoded + "=" * (-len(encoded) % 4), altchars=b"-_", validate=True)
    _require(base64.urlsafe_b64encode(result).rstrip(b"=").decode("ascii") == encoded)
    return result


def _request_key(namespace: int, request_id: bytes, version: bytes) -> ApprovalRequestKey:
    _require(namespace in (0, 1))
    name: Literal["action", "memory"] = "action" if namespace == 0 else "memory"
    return ApprovalRequestKey(name, UUID(bytes=request_id), int.from_bytes(version, "big"))


class OwnerApprovalTokenCipher:
    __slots__ = ("_request_aead", "_cursor_aead", "_household_id", "_source_key_id")

    def __init__(self, source_root: bytes, *, source_key_id: str, household_id: UUID) -> None:
        _require(type(source_root) is bytes and len(source_root) == 32)
        _require(
            type(source_key_id) is str
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{7,127}", source_key_id, flags=re.ASCII)
            is not None
        )
        _require(type(household_id) is UUID)
        self._household_id = household_id
        self._source_key_id = source_key_id
        self._request_aead = AESGCM(
            HKDF(
                algorithm=hashes.SHA256(),
                length=32,
                salt=_SALT,
                info=b"TunTun/owner-approval-request-aead",
            ).derive(source_root)
        )
        self._cursor_aead = AESGCM(
            HKDF(
                algorithm=hashes.SHA256(),
                length=32,
                salt=_SALT,
                info=b"TunTun/owner-approval-cursor-aead",
            ).derive(source_root)
        )

    def _context(self, context: OwnerRequestContext) -> AdminSessionPrincipal:
        _require(type(context) is OwnerRequestContext)
        _require(context.lan_origin_generation is None)
        principal = _model(context.principal, AdminSessionPrincipal)
        _require(
            principal.access_mode == "loopback" and principal.household_id == self._household_id
        )
        return principal

    def _aad(self, principal: AdminSessionPrincipal, filters: ApprovalFilter | None) -> bytes:
        data: dict[str, object] = dict(
            household_id=str(principal.household_id),
            subject_id=str(principal.subject_id),
            admin_session_id=str(principal.admin_session_id),
            owner_generation=principal.owner_generation,
            profile_version=principal.profile_version,
            session_version=principal.session_version,
            access_mode=principal.access_mode,
            lan_origin_generation=None,
            authenticated_at=utc_storage(principal.authenticated_at),
            absolute_expires_at=utc_storage(principal.absolute_expires_at),
            source_key_id=self._source_key_id,
            purpose=_REQUEST_PURPOSE if filters is None else _CURSOR_PURPOSE,
        )
        if filters is not None:
            data.update(
                state=filters.state,
                kind=filters.kind,
                risk=filters.risk,
                limit=filters.limit,
                order=_ORDER,
            )
        return canonical_mapping_bytes(data)

    @staticmethod
    def _time_bounds(
        principal: AdminSessionPrincipal, expiry: datetime, now: datetime | None = None
    ) -> None:
        _expiry_integer(expiry)
        _require(
            principal.authenticated_at < expiry <= principal.idle_expires_at
            and expiry <= principal.absolute_expires_at
        )
        if now is not None:
            _utc(now)
            _require(
                principal.authenticated_at <= now < expiry
                and now < principal.idle_expires_at
                and now < principal.absolute_expires_at
            )

    def seal_request(self, context: OwnerRequestContext, target: ApprovalHandleTarget) -> str:
        principal = self._context(context)
        _require(type(target) is ApprovalHandleTarget)
        target.__post_init__()
        self._time_bounds(principal, target.expires_at)
        flags = int(target.target_id is not None) | (int(target.pending_at_issuance) << 1)
        plaintext = (
            bytes((1, int(target.key.namespace == "memory"), flags))
            + target.key.request_id.bytes
            + (bytes(16) if target.target_id is None else target.target_id.bytes)
            + target.key.version.to_bytes(8, "big")
            + _expiry_integer(target.expires_at).to_bytes(8, "big")
        )
        nonce = os.urandom(12)
        encrypted = self._request_aead.encrypt(nonce, plaintext, self._aad(principal, None))
        return "appr_r1_" + base64.urlsafe_b64encode(nonce + encrypted).rstrip(b"=").decode("ascii")

    def open_request(
        self, context: OwnerRequestContext, token: str, *, now: datetime
    ) -> ApprovalHandleTarget:
        try:
            principal = self._context(context)
            _utc(now)
            raw = _decode(token, "appr_r1_", 106)
            plaintext = self._request_aead.decrypt(raw[:12], raw[12:], self._aad(principal, None))
            _require(len(plaintext) == 51 and plaintext[0] == 1)
            flags = plaintext[2]
            _require(flags & ~3 == 0)
            _require(flags & 1 != 0 or plaintext[19:35] == bytes(16))
            result = ApprovalHandleTarget(
                _request_key(plaintext[1], plaintext[3:19], plaintext[35:43]),
                UUID(bytes=plaintext[19:35]) if flags & 1 else None,
                bool(flags & 2),
                _EPOCH + timedelta(microseconds=int.from_bytes(plaintext[43:51], "big")),
            )
            self._time_bounds(principal, result.expires_at, now)
            return result
        except Exception:
            raise PermissionError(_FAILURE) from None

    def seal_cursor(
        self, context: OwnerRequestContext, filters: ApprovalFilter, target: ApprovalCursorTarget
    ) -> str:
        principal = self._context(context)
        filters = _model(filters, ApprovalFilter)
        _require(type(target) is ApprovalCursorTarget)
        target.__post_init__()
        self._time_bounds(principal, target.expires_at)
        plaintext = (
            bytes((1, int(target.key.namespace == "memory")))
            + utc_storage(target.created_at).encode("ascii")
            + target.key.request_id.bytes
            + target.key.version.to_bytes(8, "big")
            + _expiry_integer(target.expires_at).to_bytes(8, "big")
        )
        nonce = os.urandom(12)
        encrypted = self._cursor_aead.encrypt(nonce, plaintext, self._aad(principal, filters))
        return "aprc_r1_" + base64.urlsafe_b64encode(nonce + encrypted).rstrip(b"=").decode("ascii")

    def open_cursor(
        self, context: OwnerRequestContext, filters: ApprovalFilter, token: str, *, now: datetime
    ) -> ApprovalCursorTarget:
        try:
            principal = self._context(context)
            filters = _model(filters, ApprovalFilter)
            _utc(now)
            raw = _decode(token, "aprc_r1_", 119)
            plaintext = self._cursor_aead.decrypt(raw[:12], raw[12:], self._aad(principal, filters))
            _require(len(plaintext) == 61 and plaintext[0] == 1)
            result = ApprovalCursorTarget(
                parse_utc_storage(plaintext[2:29].decode("ascii")),
                _request_key(plaintext[1], plaintext[29:45], plaintext[45:53]),
                _EPOCH + timedelta(microseconds=int.from_bytes(plaintext[53:61], "big")),
            )
            self._time_bounds(principal, result.expires_at, now)
            return result
        except Exception:
            raise PermissionError(_FAILURE) from None
