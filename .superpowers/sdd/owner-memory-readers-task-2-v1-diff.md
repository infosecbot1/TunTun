# owner-memory-readers incremental review task-2-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py
index e69de29..20ec369 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py
@@ -0,0 +1,466 @@
+from __future__ import annotations
+
+import base64
+import binascii
+import os
+import re
+from dataclasses import dataclass
+from datetime import datetime
+from uuid import UUID
+
+from cryptography.exceptions import InvalidTag
+from cryptography.hazmat.primitives import hashes, hmac
+from cryptography.hazmat.primitives.ciphers.aead import AESGCM
+from cryptography.hazmat.primitives.kdf.hkdf import HKDF
+from tuntun_contracts.base import canonical_mapping_bytes
+from tuntun_contracts.policy import AdminSessionPrincipal
+from tuntun_core.api.identity_memory_dtos import MemoryFilter
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
+
+_NONCE_BYTES = 12
+_HANDLE_PAYLOAD_BYTES = 41
+_HANDLE_TOKEN_BYTES = 69
+_HANDLE_ENCODED_CHARACTERS = 111
+_HANDLE_PREFIX = "memh_v1_"
+_CURSOR_PAYLOAD_BYTES = 44
+_CURSOR_TOKEN_BYTES = 72
+_CURSOR_TOKEN_CHARACTERS = 96
+_VERSION = b"\x01"
+_MAX_VERSION = 2**53 - 1
+_SOURCE_KEY_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{7,127}$", re.ASCII)
+_HANDLE_TOKEN = re.compile(r"^[A-Z2-7]{111}$", re.ASCII)
+_CURSOR_TOKEN = re.compile(r"^[A-Za-z0-9_-]{96}$", re.ASCII)
+_HKDF_SALT = b"TunTun/owner-memory/key-split/v1"
+_HANDLE_HKDF_INFO = b"TunTun/owner-memory-handle-aead"
+_CURSOR_HKDF_INFO = b"TunTun/owner-memory-cursor-aead"
+_PROFILE_REF_HKDF_INFO = b"TunTun/owner-memory-profile-ref-hmac"
+_PARTICIPANT_REF_HKDF_INFO = b"TunTun/owner-memory-participant-ref-hmac"
+_HANDLE_PURPOSE = "owner.memory.detail.handle.v1"
+_CURSOR_PURPOSE = "owner.memory-list.cursor.v1"
+_PROFILE_REF_PURPOSE = "owner.memory.content.profile-ref.v1"
+_PARTICIPANT_REF_PURPOSE = "owner.memory.content.participant-ref.v1"
+_PROFILE_REF_PREFIX = "profh_v1_"
+_PARTICIPANT_REF_PREFIX = "parth_v1_"
+_ORDER = "created_at,memory_id:asc:v1"
+_FAILURE = "owner_memory_token_invalid"
+
+
+@dataclass(frozen=True, slots=True)
+class MemoryHandleTarget:
+    memory_id: UUID
+    subject_id: UUID
+    version: int
+
+    def __post_init__(self) -> None:
+        _validate_target(self)
+
+
+@dataclass(frozen=True, slots=True)
+class MemoryPageBoundary:
+    created_at: datetime
+    memory_id: UUID
+
+    def __post_init__(self) -> None:
+        _validate_boundary(self)
+
+
+class OwnerMemoryTokenCipher:
+    """Session-scoped opaque locators, cursors, and non-resolving references."""
+
+    __slots__ = (
+        "_cursor_aead",
+        "_handle_aead",
+        "_household_id",
+        "_participant_ref_key",
+        "_profile_ref_key",
+        "_source_key_id",
+    )
+
+    def __init__(
+        self,
+        source_root: bytes,
+        *,
+        source_key_id: str,
+        household_id: UUID,
+    ) -> None:
+        if type(source_root) is not bytes or len(source_root) != 32:
+            raise ValueError("owner memory token source root must be exact 32 bytes")
+        if type(source_key_id) is not str or _SOURCE_KEY_ID.fullmatch(source_key_id) is None:
+            raise ValueError("owner memory token source key id is invalid")
+        if type(household_id) is not UUID:
+            raise TypeError("owner memory token household id must be an exact UUID")
+        self._handle_aead = AESGCM(_derive_key(source_root, _HANDLE_HKDF_INFO))
+        self._cursor_aead = AESGCM(_derive_key(source_root, _CURSOR_HKDF_INFO))
+        self._profile_ref_key = _derive_key(source_root, _PROFILE_REF_HKDF_INFO)
+        self._participant_ref_key = _derive_key(source_root, _PARTICIPANT_REF_HKDF_INFO)
+        self._source_key_id = source_key_id
+        self._household_id = household_id
+
+    def seal_memory(
+        self,
+        context: OwnerRequestContext,
+        target: MemoryHandleTarget,
+    ) -> str:
+        principal, lan_origin_generation = self._validated_context(context)
+        _validate_target(target)
+        plaintext = (
+            _VERSION
+            + target.memory_id.bytes
+            + target.subject_id.bytes
+            + target.version.to_bytes(8, "big")
+        )
+        if len(plaintext) != _HANDLE_PAYLOAD_BYTES:
+            raise ValueError("owner memory handle payload length is invalid")
+        nonce = os.urandom(_NONCE_BYTES)
+        encrypted = self._handle_aead.encrypt(
+            nonce,
+            plaintext,
+            self._common_aad(
+                principal,
+                lan_origin_generation=lan_origin_generation,
+                purpose=_HANDLE_PURPOSE,
+            ),
+        )
+        encoded = base64.b32encode(nonce + encrypted).rstrip(b"=").decode("ascii")
+        return _HANDLE_PREFIX + encoded
+
+    def open_memory(
+        self,
+        context: OwnerRequestContext,
+        handle: str,
+    ) -> MemoryHandleTarget:
+        try:
+            principal, lan_origin_generation = self._validated_context(context)
+            raw = _decode_handle(handle)
+            plaintext = self._handle_aead.decrypt(
+                raw[:_NONCE_BYTES],
+                raw[_NONCE_BYTES:],
+                self._common_aad(
+                    principal,
+                    lan_origin_generation=lan_origin_generation,
+                    purpose=_HANDLE_PURPOSE,
+                ),
+            )
+            if len(plaintext) != _HANDLE_PAYLOAD_BYTES or plaintext[:1] != _VERSION:
+                raise ValueError("owner memory handle payload is invalid")
+            target = MemoryHandleTarget(
+                memory_id=UUID(bytes=plaintext[1:17]),
+                subject_id=UUID(bytes=plaintext[17:33]),
+                version=int.from_bytes(plaintext[33:41], "big"),
+            )
+            _validate_target(target)
+            return target
+        except (InvalidTag, TypeError, ValueError) as exc:
+            raise PermissionError(_FAILURE) from exc
+
+    def seal_cursor(
+        self,
+        context: OwnerRequestContext,
+        filters: MemoryFilter,
+        boundary: MemoryPageBoundary,
+    ) -> str:
+        principal, lan_origin_generation = self._validated_context(context)
+        validated_filters = _validate_filters(filters)
+        _validate_boundary(boundary)
+        created_at = utc_storage(boundary.created_at).encode("ascii")
+        if len(created_at) != 27:
+            raise ValueError("owner memory cursor boundary time length is invalid")
+        plaintext = _VERSION + created_at + boundary.memory_id.bytes
+        if len(plaintext) != _CURSOR_PAYLOAD_BYTES:
+            raise ValueError("owner memory cursor payload length is invalid")
+        nonce = os.urandom(_NONCE_BYTES)
+        encrypted = self._cursor_aead.encrypt(
+            nonce,
+            plaintext,
+            self._cursor_aad(
+                principal,
+                lan_origin_generation=lan_origin_generation,
+                filters=validated_filters,
+            ),
+        )
+        return base64.urlsafe_b64encode(nonce + encrypted).rstrip(b"=").decode("ascii")
+
+    def open_cursor(
+        self,
+        context: OwnerRequestContext,
+        filters: MemoryFilter,
+        cursor: str,
+    ) -> MemoryPageBoundary:
+        try:
+            principal, lan_origin_generation = self._validated_context(context)
+            validated_filters = _validate_filters(filters)
+            raw = _decode_cursor(cursor)
+            plaintext = self._cursor_aead.decrypt(
+                raw[:_NONCE_BYTES],
+                raw[_NONCE_BYTES:],
+                self._cursor_aad(
+                    principal,
+                    lan_origin_generation=lan_origin_generation,
+                    filters=validated_filters,
+                ),
+            )
+            if len(plaintext) != _CURSOR_PAYLOAD_BYTES or plaintext[:1] != _VERSION:
+                raise ValueError("owner memory cursor payload is invalid")
+            created_text = plaintext[1:28]
+            if len(created_text) != 27:
+                raise ValueError("owner memory cursor boundary time length is invalid")
+            created_at = parse_utc_storage(created_text.decode("ascii"))
+            return MemoryPageBoundary(
+                created_at=created_at,
+                memory_id=UUID(bytes=plaintext[28:44]),
+            )
+        except (InvalidTag, TypeError, UnicodeDecodeError, ValueError) as exc:
+            raise PermissionError(_FAILURE) from exc
+
+    def profile_ref(
+        self,
+        context: OwnerRequestContext,
+        parent: MemoryHandleTarget,
+        profile_id: UUID,
+    ) -> str:
+        return self._reference(
+            context,
+            parent,
+            profile_id,
+            key=self._profile_ref_key,
+            prefix=_PROFILE_REF_PREFIX,
+            purpose=_PROFILE_REF_PURPOSE,
+        )
+
+    def participant_ref(
+        self,
+        context: OwnerRequestContext,
+        parent: MemoryHandleTarget,
+        participant_id: UUID,
+    ) -> str:
+        return self._reference(
+            context,
+            parent,
+            participant_id,
+            key=self._participant_ref_key,
+            prefix=_PARTICIPANT_REF_PREFIX,
+            purpose=_PARTICIPANT_REF_PURPOSE,
+        )
+
+    def _reference(
+        self,
+        context: OwnerRequestContext,
+        parent: MemoryHandleTarget,
+        referenced_id: UUID,
+        *,
+        key: bytes,
+        prefix: str,
+        purpose: str,
+    ) -> str:
+        principal, lan_origin_generation = self._validated_context(context)
+        _validate_target(parent)
+        if type(referenced_id) is not UUID:
+            raise TypeError("owner memory reference id must be an exact UUID")
+        payload = canonical_mapping_bytes(
+            self._common_scope(
+                principal,
+                lan_origin_generation=lan_origin_generation,
+                purpose=purpose,
+            )
+            | {
+                "memory_id": str(parent.memory_id),
+                "memory_subject_id": str(parent.subject_id),
+                "memory_version": parent.version,
+                "referenced_id": str(referenced_id),
+            }
+        )
+        digest = hmac.HMAC(key, hashes.SHA256())
+        digest.update(payload)
+        return prefix + digest.finalize().hex()
+
+    def _validated_context(
+        self,
+        context: OwnerRequestContext,
+    ) -> tuple[AdminSessionPrincipal, None]:
+        if type(context) is not OwnerRequestContext:
+            raise TypeError("owner memory token context must be exact")
+        try:
+            context_principal = context.principal
+            lan_origin_generation = context.lan_origin_generation
+        except AttributeError as exc:
+            raise TypeError("owner memory token context is invalid") from exc
+        if type(context_principal) is not AdminSessionPrincipal:
+            raise TypeError("owner memory token principal must be exact")
+        principal = AdminSessionPrincipal.model_validate(
+            dict(context_principal.__dict__),
+            strict=True,
+        )
+        if principal.access_mode != "loopback" or lan_origin_generation is not None:
+            raise ValueError("owner memory token context is invalid")
+        if principal.household_id != self._household_id:
+            raise ValueError("owner memory token household is invalid")
+        return principal, lan_origin_generation
+
+    def _common_scope(
+        self,
+        principal: AdminSessionPrincipal,
+        *,
+        lan_origin_generation: None,
+        purpose: str,
+    ) -> dict[str, object]:
+        return {
+            "absolute_expires_at": _normalized_time(principal.absolute_expires_at),
+            "access_mode": principal.access_mode,
+            "admin_session_id": str(principal.admin_session_id),
+            "authenticated_at": _normalized_time(principal.authenticated_at),
+            "household_id": str(principal.household_id),
+            "lan_origin_generation": lan_origin_generation,
+            "owner_generation": principal.owner_generation,
+            "profile_version": principal.profile_version,
+            "purpose": purpose,
+            "session_version": principal.session_version,
+            "source_key_id": self._source_key_id,
+            "subject_id": str(principal.subject_id),
+        }
+
+    def _common_aad(
+        self,
+        principal: AdminSessionPrincipal,
+        *,
+        lan_origin_generation: None,
+        purpose: str,
+    ) -> bytes:
+        return canonical_mapping_bytes(
+            self._common_scope(
+                principal,
+                lan_origin_generation=lan_origin_generation,
+                purpose=purpose,
+            )
+        )
+
+    def _cursor_aad(
+        self,
+        principal: AdminSessionPrincipal,
+        *,
+        lan_origin_generation: None,
+        filters: MemoryFilter,
+    ) -> bytes:
+        return canonical_mapping_bytes(
+            self._common_scope(
+                principal,
+                lan_origin_generation=lan_origin_generation,
+                purpose=_CURSOR_PURPOSE,
+            )
+            | {
+                "consent_health": sorted(filters.consent_health),
+                "created_after": _optional_normalized_time(filters.created_after),
+                "created_before": _optional_normalized_time(filters.created_before),
+                "expires_before": _optional_normalized_time(filters.expires_before),
+                "kinds": sorted(filters.kinds),
+                "limit": filters.limit,
+                "order": _ORDER,
+                "profile_id": (None if filters.profile_id is None else str(filters.profile_id)),
+                "review_before": _optional_normalized_time(filters.review_before),
+                "sensitivity_bands": sorted(filters.sensitivity_bands),
+                "states": sorted(filters.states),
+            }
+        )
+
+
+def _derive_key(source_root: bytes, info: bytes) -> bytes:
+    return HKDF(
+        algorithm=hashes.SHA256(),
+        length=32,
+        salt=_HKDF_SALT,
+        info=info,
+    ).derive(source_root)
+
+
+def _validate_target(target: MemoryHandleTarget) -> None:
+    if type(target) is not MemoryHandleTarget:
+        raise TypeError("owner memory handle target must be exact")
+    if type(target.memory_id) is not UUID:
+        raise TypeError("owner memory handle memory id must be an exact UUID")
+    if type(target.subject_id) is not UUID:
+        raise TypeError("owner memory handle subject id must be an exact UUID")
+    if type(target.version) is not int:
+        raise TypeError("owner memory handle version must be an exact integer")
+    if not 1 <= target.version <= _MAX_VERSION:
+        raise ValueError("owner memory handle version is outside the safe domain")
+
+
+def _validate_boundary(boundary: MemoryPageBoundary) -> None:
+    if type(boundary) is not MemoryPageBoundary:
+        raise TypeError("owner memory cursor boundary must be exact")
+    if type(boundary.created_at) is not datetime:
+        raise TypeError("owner memory cursor boundary time must be exact")
+    encoded = utc_storage(boundary.created_at).encode("ascii")
+    if len(encoded) != 27 or parse_utc_storage(encoded.decode("ascii")) != boundary.created_at:
+        raise ValueError("owner memory cursor boundary time is invalid")
+    if type(boundary.memory_id) is not UUID:
+        raise TypeError("owner memory cursor boundary memory id must be an exact UUID")
+
+
+def _validate_filters(filters: MemoryFilter) -> MemoryFilter:
+    if type(filters) is not MemoryFilter:
+        raise TypeError("owner memory cursor filters must be exact")
+    validated = MemoryFilter.model_validate(dict(filters.__dict__), strict=True)
+    for value in (
+        validated.created_after,
+        validated.created_before,
+        validated.review_before,
+        validated.expires_before,
+    ):
+        if value is not None:
+            _normalized_time(value)
+    return validated
+
+
+def _normalized_time(value: datetime) -> str:
+    if type(value) is not datetime:
+        raise TypeError("owner memory token timestamp must be an exact datetime")
+    encoded = utc_storage(value)
+    if len(encoded.encode("ascii")) != 27:
+        raise ValueError("owner memory token timestamp length is invalid")
+    parse_utc_storage(encoded)
+    return encoded
+
+
+def _optional_normalized_time(value: datetime | None) -> str | None:
+    return None if value is None else _normalized_time(value)
+
+
+def _decode_handle(handle: str) -> bytes:
+    if type(handle) is not str or not handle.startswith(_HANDLE_PREFIX):
+        raise ValueError("owner memory handle text is invalid")
+    encoded = handle[len(_HANDLE_PREFIX) :]
+    if len(encoded) != _HANDLE_ENCODED_CHARACTERS or _HANDLE_TOKEN.fullmatch(encoded) is None:
+        raise ValueError("owner memory handle text is invalid")
+    try:
+        raw = base64.b32decode(encoded + "=" * (-len(encoded) % 8))
+    except (binascii.Error, ValueError) as exc:
+        raise ValueError("owner memory handle encoding is invalid") from exc
+    if len(raw) != _HANDLE_TOKEN_BYTES:
+        raise ValueError("owner memory handle length is invalid")
+    canonical = base64.b32encode(raw).rstrip(b"=").decode("ascii")
+    if canonical != encoded:
+        raise ValueError("owner memory handle encoding is noncanonical")
+    return raw
+
+
+def _decode_cursor(cursor: str) -> bytes:
+    if type(cursor) is not str or _CURSOR_TOKEN.fullmatch(cursor) is None:
+        raise ValueError("owner memory cursor text is invalid")
+    try:
+        raw = base64.b64decode(cursor, altchars=b"-_", validate=True)
+    except (binascii.Error, ValueError) as exc:
+        raise ValueError("owner memory cursor encoding is invalid") from exc
+    if len(cursor) != _CURSOR_TOKEN_CHARACTERS or len(raw) != _CURSOR_TOKEN_BYTES:
+        raise ValueError("owner memory cursor length is invalid")
+    canonical = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
+    if canonical != cursor:
+        raise ValueError("owner memory cursor encoding is noncanonical")
+    return raw
+
+
+__all__ = (
+    "MemoryHandleTarget",
+    "MemoryPageBoundary",
+    "OwnerMemoryTokenCipher",
+)

## tests/unit/api/test_owner_memory_tokens.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/unit/api/test_owner_memory_tokens.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_memory_tokens.py
index e69de29..9dd958c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/unit/api/test_owner_memory_tokens.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_memory_tokens.py
@@ -0,0 +1,728 @@
+from __future__ import annotations
+
+import base64
+import importlib
+import importlib.util
+import re
+from dataclasses import replace
+from datetime import UTC, datetime, timedelta, timezone
+from types import ModuleType
+from typing import Any, cast
+from uuid import UUID
+
+import pytest
+from cryptography.hazmat.primitives import hashes, hmac
+from cryptography.hazmat.primitives.ciphers.aead import AESGCM
+from cryptography.hazmat.primitives.kdf.hkdf import HKDF
+from pydantic import TypeAdapter
+from tuntun_contracts.base import canonical_mapping_bytes
+from tuntun_contracts.policy import AdminSessionPrincipal
+from tuntun_core.api.identity_memory_dtos import (
+    MemoryFilter,
+    OpaqueMemoryHandle,
+    OpaqueParticipantHandle,
+    OpaqueProfileHandle,
+    OwnerApiCursor,
+)
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.services.storage_time import utc_storage
+
+MODULE_NAME = "tuntun_core.adapters.sqlcipher.owner_memory_tokens"
+HOUSEHOLD_ID = UUID(int=1)
+ADMIN_SESSION_ID = UUID(int=2)
+OWNER_SUBJECT_ID = UUID(int=3)
+MEMORY_ID = UUID(int=4)
+MEMORY_SUBJECT_ID = UUID(int=5)
+PROFILE_ID = UUID(int=6)
+PARTICIPANT_ID = UUID(int=7)
+SOURCE_ROOT = bytes(range(32))
+SOURCE_KEY_ID = "owner-memory-source-v1"
+NOW = datetime(2026, 9, 20, 12, 0, tzinfo=UTC)
+HKDF_SALT = b"TunTun/owner-memory/key-split/v1"
+HANDLE_INFO = b"TunTun/owner-memory-handle-aead"
+CURSOR_INFO = b"TunTun/owner-memory-cursor-aead"
+PROFILE_REF_INFO = b"TunTun/owner-memory-profile-ref-hmac"
+PARTICIPANT_REF_INFO = b"TunTun/owner-memory-participant-ref-hmac"
+HANDLE_PURPOSE = "owner.memory.detail.handle.v1"
+CURSOR_PURPOSE = "owner.memory-list.cursor.v1"
+PROFILE_REF_PURPOSE = "owner.memory.content.profile-ref.v1"
+PARTICIPANT_REF_PURPOSE = "owner.memory.content.participant-ref.v1"
+ORDER = "created_at,memory_id:asc:v1"
+
+
+def _module() -> ModuleType:
+    module_spec = importlib.util.find_spec(MODULE_NAME)
+    assert module_spec is not None, "owner memory token implementation is required"
+    return importlib.import_module(MODULE_NAME)
+
+
+def _principal(**changes: object) -> AdminSessionPrincipal:
+    values: dict[str, object] = {
+        "admin_session_id": ADMIN_SESSION_ID,
+        "household_id": HOUSEHOLD_ID,
+        "subject_id": OWNER_SUBJECT_ID,
+        "owner_generation": 7,
+        "profile_version": 8,
+        "session_version": 9,
+        "access_mode": "loopback",
+        "authenticated_at": NOW - timedelta(minutes=5),
+        "idle_expires_at": NOW + timedelta(minutes=15),
+        "absolute_expires_at": NOW + timedelta(hours=1),
+    }
+    values.update(changes)
+    return AdminSessionPrincipal.model_validate(values)
+
+
+def _context(**principal_changes: object) -> OwnerRequestContext:
+    return OwnerRequestContext(principal=_principal(**principal_changes))
+
+
+def _filters(**changes: object) -> MemoryFilter:
+    values: dict[str, object] = {
+        "profile_id": PROFILE_ID,
+        "kinds": ("semantic", "episodic"),
+        "states": ("active", "expired"),
+        "sensitivity_bands": ("personal", "high"),
+        "consent_health": ("current", "blocked"),
+        "created_after": NOW - timedelta(days=30),
+        "created_before": NOW + timedelta(days=30),
+        "review_before": NOW + timedelta(days=40),
+        "expires_before": NOW + timedelta(days=50),
+        "limit": 25,
+        "cursor": None,
+    }
+    values.update(changes)
+    return MemoryFilter.model_validate(values)
+
+
+def _target(**changes: object) -> Any:
+    module = _module()
+    values: dict[str, object] = {
+        "memory_id": MEMORY_ID,
+        "subject_id": MEMORY_SUBJECT_ID,
+        "version": 11,
+    }
+    values.update(changes)
+    return module.MemoryHandleTarget(**values)
+
+
+def _boundary(**changes: object) -> Any:
+    module = _module()
+    values: dict[str, object] = {"created_at": NOW, "memory_id": MEMORY_ID}
+    values.update(changes)
+    return module.MemoryPageBoundary(**values)
+
+
+def _cipher(
+    *,
+    root: bytes = SOURCE_ROOT,
+    source_key_id: str = SOURCE_KEY_ID,
+    household_id: UUID = HOUSEHOLD_ID,
+) -> Any:
+    module = _module()
+    return module.OwnerMemoryTokenCipher(
+        root,
+        source_key_id=source_key_id,
+        household_id=household_id,
+    )
+
+
+def _derive(info: bytes, *, root: bytes = SOURCE_ROOT) -> bytes:
+    return HKDF(
+        algorithm=hashes.SHA256(),
+        length=32,
+        salt=HKDF_SALT,
+        info=info,
+    ).derive(root)
+
+
+def _common_aad(
+    context: OwnerRequestContext,
+    purpose: str,
+    *,
+    source_key_id: str = SOURCE_KEY_ID,
+) -> dict[str, object]:
+    principal = context.principal
+    return {
+        "absolute_expires_at": utc_storage(principal.absolute_expires_at),
+        "access_mode": principal.access_mode,
+        "admin_session_id": str(principal.admin_session_id),
+        "authenticated_at": utc_storage(principal.authenticated_at),
+        "household_id": str(principal.household_id),
+        "lan_origin_generation": context.lan_origin_generation,
+        "owner_generation": principal.owner_generation,
+        "profile_version": principal.profile_version,
+        "purpose": purpose,
+        "session_version": principal.session_version,
+        "source_key_id": source_key_id,
+        "subject_id": str(principal.subject_id),
+    }
+
+
+def _cursor_aad(
+    context: OwnerRequestContext,
+    filters: MemoryFilter,
+    *,
+    purpose: str = CURSOR_PURPOSE,
+) -> bytes:
+    return canonical_mapping_bytes(
+        _common_aad(context, purpose)
+        | {
+            "consent_health": sorted(filters.consent_health),
+            "created_after": (
+                None if filters.created_after is None else utc_storage(filters.created_after)
+            ),
+            "created_before": (
+                None if filters.created_before is None else utc_storage(filters.created_before)
+            ),
+            "expires_before": (
+                None if filters.expires_before is None else utc_storage(filters.expires_before)
+            ),
+            "kinds": sorted(filters.kinds),
+            "limit": filters.limit,
+            "order": ORDER,
+            "profile_id": None if filters.profile_id is None else str(filters.profile_id),
+            "review_before": (
+                None if filters.review_before is None else utc_storage(filters.review_before)
+            ),
+            "sensitivity_bands": sorted(filters.sensitivity_bands),
+            "states": sorted(filters.states),
+        }
+    )
+
+
+def _decode_handle(handle: str) -> bytes:
+    encoded = handle.removeprefix("memh_v1_")
+    return base64.b32decode(encoded + "=" * (-len(encoded) % 8))
+
+
+def _decode_cursor(cursor: str) -> bytes:
+    return base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4))
+
+
+def _controlled_handle(plaintext: bytes, *, purpose: str = HANDLE_PURPOSE) -> str:
+    nonce = bytes(range(12))
+    encrypted = AESGCM(_derive(HANDLE_INFO)).encrypt(
+        nonce,
+        plaintext,
+        canonical_mapping_bytes(_common_aad(_context(), purpose)),
+    )
+    return "memh_v1_" + base64.b32encode(nonce + encrypted).rstrip(b"=").decode("ascii")
+
+
+def _controlled_cursor(plaintext: bytes, *, purpose: str = CURSOR_PURPOSE) -> str:
+    nonce = bytes(range(12))
+    encrypted = AESGCM(_derive(CURSOR_INFO)).encrypt(
+        nonce,
+        plaintext,
+        _cursor_aad(_context(), _filters(), purpose=purpose),
+    )
+    return base64.urlsafe_b64encode(nonce + encrypted).rstrip(b"=").decode("ascii")
+
+
+def _assert_memory_invalid(
+    cipher: Any,
+    handle: object,
+    *,
+    context: Any | None = None,
+) -> None:
+    with pytest.raises(PermissionError) as caught:
+        cipher.open_memory(context or _context(), handle)
+    assert caught.value.args == ("owner_memory_token_invalid",)
+
+
+def _assert_cursor_invalid(
+    cipher: Any,
+    cursor: object,
+    *,
+    context: Any | None = None,
+    filters: Any | None = None,
+) -> None:
+    with pytest.raises(PermissionError) as caught:
+        cipher.open_cursor(context or _context(), filters or _filters(), cursor)
+    assert caught.value.args == ("owner_memory_token_invalid",)
+
+
+def test_real_aead_roundtrips_have_exact_shapes_random_nonces_and_dto_compatibility() -> None:
+    cipher = _cipher()
+    context = _context()
+    target = _target()
+    filters = _filters()
+    boundary = _boundary()
+
+    handle = cipher.seal_memory(context, target)
+    second_handle = cipher.seal_memory(context, target)
+    cursor = cipher.seal_cursor(context, filters, boundary)
+    second_cursor = cipher.seal_cursor(context, filters, boundary)
+    profile_ref = cipher.profile_ref(context, target, PROFILE_ID)
+    participant_ref = cipher.participant_ref(context, target, PARTICIPANT_ID)
+
+    assert len(handle) == 119
+    assert re.fullmatch(r"memh_v1_[A-Z2-7]{111}", handle)
+    assert len(_decode_handle(handle)) == 69
+    assert cipher.open_memory(context, handle) == target
+    assert handle != second_handle
+    assert _decode_handle(handle)[:12] != _decode_handle(second_handle)[:12]
+    assert len(cursor) == 96
+    assert re.fullmatch(r"[A-Za-z0-9_-]{96}", cursor)
+    assert len(_decode_cursor(cursor)) == 72
+    assert cipher.open_cursor(context, filters, cursor) == boundary
+    assert cursor != second_cursor
+    assert _decode_cursor(cursor)[:12] != _decode_cursor(second_cursor)[:12]
+    assert re.fullmatch(r"profh_v1_[0-9a-f]{64}", profile_ref)
+    assert re.fullmatch(r"parth_v1_[0-9a-f]{64}", participant_ref)
+    assert len(profile_ref) == len(participant_ref) == 73
+    assert TypeAdapter(OpaqueMemoryHandle).validate_python(handle, strict=True) == handle
+    assert TypeAdapter(OwnerApiCursor).validate_python(cursor, strict=True) == cursor
+    assert TypeAdapter(OpaqueProfileHandle).validate_python(profile_ref, strict=True) == profile_ref
+    assert (
+        TypeAdapter(OpaqueParticipantHandle).validate_python(participant_ref, strict=True)
+        == participant_ref
+    )
+
+
+def test_handle_and_cursor_encrypt_the_exact_canonical_plaintext_and_aad() -> None:
+    context = _context()
+    target = _target()
+    filters = _filters()
+    boundary = _boundary()
+    cipher = _cipher()
+
+    handle_raw = _decode_handle(cipher.seal_memory(context, target))
+    handle_plaintext = AESGCM(_derive(HANDLE_INFO)).decrypt(
+        handle_raw[:12],
+        handle_raw[12:],
+        canonical_mapping_bytes(_common_aad(context, HANDLE_PURPOSE)),
+    )
+    cursor_raw = _decode_cursor(cipher.seal_cursor(context, filters, boundary))
+    cursor_plaintext = AESGCM(_derive(CURSOR_INFO)).decrypt(
+        cursor_raw[:12],
+        cursor_raw[12:],
+        _cursor_aad(context, filters),
+    )
+
+    assert handle_plaintext == (
+        b"\x01" + target.memory_id.bytes + target.subject_id.bytes + (11).to_bytes(8, "big")
+    )
+    assert cursor_plaintext == b"\x01" + utc_storage(NOW).encode("ascii") + MEMORY_ID.bytes
+
+
+def test_references_are_exact_deterministic_purpose_separated_hmacs() -> None:
+    cipher = _cipher()
+    context = _context()
+    target = _target()
+    common_parent = {
+        "memory_id": str(target.memory_id),
+        "memory_subject_id": str(target.subject_id),
+        "memory_version": target.version,
+    }
+
+    profile_mac = hmac.HMAC(_derive(PROFILE_REF_INFO), hashes.SHA256())
+    profile_mac.update(
+        canonical_mapping_bytes(
+            _common_aad(context, PROFILE_REF_PURPOSE)
+            | common_parent
+            | {"referenced_id": str(PROFILE_ID)}
+        )
+    )
+    participant_mac = hmac.HMAC(_derive(PARTICIPANT_REF_INFO), hashes.SHA256())
+    participant_mac.update(
+        canonical_mapping_bytes(
+            _common_aad(context, PARTICIPANT_REF_PURPOSE)
+            | common_parent
+            | {"referenced_id": str(PARTICIPANT_ID)}
+        )
+    )
+
+    assert cipher.profile_ref(context, target, PROFILE_ID) == (
+        "profh_v1_" + profile_mac.finalize().hex()
+    )
+    assert cipher.participant_ref(context, target, PARTICIPANT_ID) == (
+        "parth_v1_" + participant_mac.finalize().hex()
+    )
+    assert cipher.profile_ref(context, target, PROFILE_ID) == cipher.profile_ref(
+        context, target, PROFILE_ID
+    )
+    assert cipher.profile_ref(context, target, PROFILE_ID) != cipher.participant_ref(
+        context, target, PROFILE_ID
+    )
+    assert cipher.profile_ref(context, target, PROFILE_ID) != cipher.profile_ref(
+        context, _target(memory_id=UUID(int=99)), PROFILE_ID
+    )
+    assert cipher.profile_ref(context, target, PROFILE_ID) != cipher.profile_ref(
+        _context(admin_session_id=UUID(int=100)), target, PROFILE_ID
+    )
+
+
+@pytest.mark.parametrize("offset", (0, 12, 68))
+def test_handle_rejects_modified_nonce_ciphertext_and_tag(offset: int) -> None:
+    cipher = _cipher()
+    raw = bytearray(_decode_handle(cipher.seal_memory(_context(), _target())))
+    raw[offset] ^= 1
+    changed = "memh_v1_" + base64.b32encode(raw).rstrip(b"=").decode("ascii")
+
+    _assert_memory_invalid(cipher, changed)
+
+
+@pytest.mark.parametrize("offset", (0, 12, 71))
+def test_cursor_rejects_modified_nonce_ciphertext_and_tag(offset: int) -> None:
+    cipher = _cipher()
+    raw = bytearray(_decode_cursor(cipher.seal_cursor(_context(), _filters(), _boundary())))
+    raw[offset] ^= 1
+    changed = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
+
+    _assert_cursor_invalid(cipher, changed)
+
+
+def test_handle_rejects_noncanonical_base32_tail_bits() -> None:
+    cipher = _cipher()
+    handle = cipher.seal_memory(_context(), _target())
+    encoded = handle[8:]
+    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"
+    original_index = alphabet.index(encoded[-1])
+    changed_index = original_index ^ 1
+    changed = handle[:-1] + alphabet[changed_index]
+
+    assert _decode_handle(changed) == _decode_handle(handle)
+    _assert_memory_invalid(cipher, changed)
+
+
+@pytest.mark.parametrize(
+    "handle",
+    (
+        "memh_v1_" + "A" * 110,
+        "memh_v1_" + "A" * 112,
+        "memh_v1_" + "A" * 110 + "=",
+        "memh_v1_" + "A" * 110 + "0",
+        "memh_v1_" + "a" * 111,
+        "wrong_v1_" + "A" * 111,
+        type("DerivedHandle", (str,), {})("memh_v1_" + "A" * 111),
+        b"memh_v1_" + b"A" * 111,
+    ),
+)
+def test_handle_rejects_wrong_size_padding_alphabet_prefix_and_nonexact_text(
+    handle: object,
+) -> None:
+    _assert_memory_invalid(_cipher(), handle)
+
+
+@pytest.mark.parametrize(
+    "cursor",
+    (
+        "A" * 95,
+        "A" * 97,
+        "A" * 95 + "=",
+        "A" * 95 + "+",
+        "A" * 95 + "/",
+        "A" * 95 + "é",
+        type("DerivedCursor", (str,), {})("A" * 96),
+        b"A" * 96,
+    ),
+)
+def test_cursor_rejects_wrong_size_padding_alphabet_and_nonexact_text(cursor: object) -> None:
+    _assert_cursor_invalid(_cipher(), cursor)
+
+
+@pytest.mark.parametrize(
+    "plaintext",
+    (
+        b"\x02" + MEMORY_ID.bytes + MEMORY_SUBJECT_ID.bytes + (11).to_bytes(8, "big"),
+        b"\x01" + MEMORY_ID.bytes + MEMORY_SUBJECT_ID.bytes + (0).to_bytes(8, "big"),
+        b"\x01" + MEMORY_ID.bytes + MEMORY_SUBJECT_ID.bytes + (2**53).to_bytes(8, "big"),
+        b"x" * 40,
+        b"x" * 42,
+    ),
+)
+def test_handle_rejects_authenticated_wrong_version_domain_and_payload_size(
+    plaintext: bytes,
+) -> None:
+    _assert_memory_invalid(_cipher(), _controlled_handle(plaintext))
+
+
+@pytest.mark.parametrize(
+    "plaintext",
+    (
+        b"\x02" + utc_storage(NOW).encode("ascii") + MEMORY_ID.bytes,
+        b"\x01" + b"2026-09-20T12:00:00.00000XZ" + MEMORY_ID.bytes,
+        b"\x01" + utc_storage(NOW).encode("ascii") + MEMORY_ID.bytes[:-1],
+        b"\x01" + utc_storage(NOW).encode("ascii") + MEMORY_ID.bytes + b"x",
+    ),
+)
+def test_cursor_rejects_authenticated_wrong_version_time_and_payload_size(
+    plaintext: bytes,
+) -> None:
+    _assert_cursor_invalid(_cipher(), _controlled_cursor(plaintext))
+
+
+def test_tokens_reject_authenticated_wrong_purpose() -> None:
+    handle_plaintext = b"\x01" + MEMORY_ID.bytes + MEMORY_SUBJECT_ID.bytes + (11).to_bytes(8, "big")
+    cursor_plaintext = b"\x01" + utc_storage(NOW).encode("ascii") + MEMORY_ID.bytes
+
+    _assert_memory_invalid(
+        _cipher(),
+        _controlled_handle(handle_plaintext, purpose=CURSOR_PURPOSE),
+    )
+    _assert_cursor_invalid(
+        _cipher(),
+        _controlled_cursor(cursor_plaintext, purpose=HANDLE_PURPOSE),
+    )
+
+
+@pytest.mark.parametrize(
+    "principal_changes",
+    (
+        {"household_id": UUID(int=20)},
+        {"admin_session_id": UUID(int=21)},
+        {"subject_id": UUID(int=22)},
+        {"owner_generation": 70},
+        {"profile_version": 80},
+        {"session_version": 90},
+        {"authenticated_at": NOW - timedelta(minutes=10)},
+        {"absolute_expires_at": NOW + timedelta(hours=2)},
+    ),
+)
+def test_handle_binds_every_stable_principal_field(
+    principal_changes: dict[str, object],
+) -> None:
+    handle = _cipher().seal_memory(_context(), _target())
+
+    _assert_memory_invalid(_cipher(), handle, context=_context(**principal_changes))
+
+
+@pytest.mark.parametrize(
+    ("codec_changes", "principal_changes"),
+    (
+        ({"root": bytes(reversed(range(32)))}, {}),
+        ({"source_key_id": "owner-memory-source-v2"}, {}),
+        ({"household_id": UUID(int=30)}, {"household_id": UUID(int=30)}),
+    ),
+)
+def test_handle_binds_root_source_key_identity_and_configured_household(
+    codec_changes: dict[str, object],
+    principal_changes: dict[str, object],
+) -> None:
+    handle = _cipher().seal_memory(_context(), _target())
+
+    _assert_memory_invalid(
+        _cipher(**cast(Any, codec_changes)),
+        handle,
+        context=_context(**principal_changes),
+    )
+
+
+@pytest.mark.parametrize(
+    "filter_changes",
+    (
+        {"profile_id": UUID(int=40)},
+        {"kinds": ("working",)},
+        {"states": ("pending_delete",)},
+        {"sensitivity_bands": ("low",)},
+        {"consent_health": ("unavailable",)},
+        {"created_after": NOW - timedelta(days=31)},
+        {"created_before": NOW + timedelta(days=31)},
+        {"review_before": NOW + timedelta(days=41)},
+        {"expires_before": NOW + timedelta(days=51)},
+        {"limit": 26},
+    ),
+)
+def test_cursor_binds_each_actual_non_cursor_filter_field(
+    filter_changes: dict[str, object],
+) -> None:
+    cursor = _cipher().seal_cursor(_context(), _filters(), _boundary())
+
+    _assert_cursor_invalid(_cipher(), cursor, filters=_filters(**filter_changes))
+
+
+def test_cursor_accepts_reordered_set_like_filters_equivalent_timezones_and_new_cursor() -> None:
+    cipher = _cipher()
+    original = _filters()
+    cursor = cipher.seal_cursor(_context(), original, _boundary())
+    plus_eight = timezone(timedelta(hours=8))
+    equivalent = _filters(
+        kinds=tuple(reversed(original.kinds)),
+        states=tuple(reversed(original.states)),
+        sensitivity_bands=tuple(reversed(original.sensitivity_bands)),
+        consent_health=tuple(reversed(original.consent_health)),
+        created_after=cast(datetime, original.created_after).astimezone(plus_eight),
+        created_before=cast(datetime, original.created_before).astimezone(plus_eight),
+        review_before=cast(datetime, original.review_before).astimezone(plus_eight),
+        expires_before=cast(datetime, original.expires_before).astimezone(plus_eight),
+        cursor="previous-page-token",
+    )
+    equivalent_context = _context(
+        authenticated_at=_principal().authenticated_at.astimezone(plus_eight),
+        absolute_expires_at=_principal().absolute_expires_at.astimezone(plus_eight),
+        idle_expires_at=_principal().idle_expires_at.astimezone(plus_eight),
+    )
+
+    assert cipher.open_cursor(equivalent_context, equivalent, cursor) == _boundary()
+
+
+def test_tokens_exclude_only_moving_idle_expiry_from_context_scope() -> None:
+    cipher = _cipher()
+    context = _context()
+    handle = cipher.seal_memory(context, _target())
+    cursor = cipher.seal_cursor(context, _filters(), _boundary())
+    changed_context = _context(idle_expires_at=NOW + timedelta(minutes=30))
+
+    assert cipher.open_memory(changed_context, handle) == _target()
+    assert cipher.open_cursor(changed_context, _filters(), cursor) == _boundary()
+
+
+@pytest.mark.parametrize(
+    ("root", "source_key_id", "household_id"),
+    (
+        (b"short", SOURCE_KEY_ID, HOUSEHOLD_ID),
+        (bytearray(SOURCE_ROOT), SOURCE_KEY_ID, HOUSEHOLD_ID),
+        (SOURCE_ROOT, "short", HOUSEHOLD_ID),
+        (SOURCE_ROOT, "bad key identity", HOUSEHOLD_ID),
+        (SOURCE_ROOT, "a" * 129, HOUSEHOLD_ID),
+        (SOURCE_ROOT, type("DerivedKeyId", (str,), {})(SOURCE_KEY_ID), HOUSEHOLD_ID),
+        (SOURCE_ROOT, SOURCE_KEY_ID, "not-a-uuid"),
+    ),
+)
+def test_cipher_rejects_invalid_construction_inputs(
+    root: object,
+    source_key_id: object,
+    household_id: object,
+) -> None:
+    module = _module()
+    with pytest.raises((TypeError, ValueError)):
+        module.OwnerMemoryTokenCipher(
+            cast(Any, root),
+            source_key_id=cast(Any, source_key_id),
+            household_id=cast(Any, household_id),
+        )
+
+
+@pytest.mark.parametrize("version", (True, False, 0, -1, 2**53, "11"))
+def test_target_rejects_bool_nonpositive_overflow_and_noninteger_versions(version: object) -> None:
+    with pytest.raises((TypeError, ValueError)):
+        _target(version=version)
+
+
+@pytest.mark.parametrize(
+    ("memory_id", "subject_id"),
+    ((str(MEMORY_ID), MEMORY_SUBJECT_ID), (MEMORY_ID, str(MEMORY_SUBJECT_ID))),
+)
+def test_target_rejects_nonexact_uuid_fields(memory_id: object, subject_id: object) -> None:
+    with pytest.raises(TypeError):
+        _target(memory_id=memory_id, subject_id=subject_id)
+
+
+@pytest.mark.parametrize(
+    ("created_at", "memory_id"),
+    (
+        ("2026-09-20T12:00:00.000000Z", MEMORY_ID),
+        (NOW.replace(tzinfo=None), MEMORY_ID),
+        (NOW, str(MEMORY_ID)),
+    ),
+)
+def test_boundary_rejects_nonexact_naive_time_and_uuid_fields(
+    created_at: object,
+    memory_id: object,
+) -> None:
+    with pytest.raises((TypeError, ValueError)):
+        _boundary(created_at=created_at, memory_id=memory_id)
+
+
+def test_boundary_types_are_frozen_slotted_and_preserve_arbitrary_uuid_bytes() -> None:
+    target = _target(memory_id=UUID(bytes=b"\xff" * 16), subject_id=UUID(bytes=b"\xfe" * 16))
+    boundary = _boundary(memory_id=UUID(bytes=b"\xfd" * 16))
+    cipher = _cipher()
+
+    assert cipher.open_memory(_context(), cipher.seal_memory(_context(), target)) == target
+    assert (
+        cipher.open_cursor(
+            _context(), _filters(), cipher.seal_cursor(_context(), _filters(), boundary)
+        )
+        == boundary
+    )
+    with pytest.raises((AttributeError, TypeError)):
+        replace(target, version=cast(Any, True))
+    with pytest.raises((AttributeError, TypeError)):
+        replace(boundary, created_at=cast(Any, NOW.replace(tzinfo=None)))
+    with pytest.raises((AttributeError, TypeError)):
+        target.extra = True
+    with pytest.raises((AttributeError, TypeError)):
+        boundary.extra = True
+
+
+def test_seal_and_refs_revalidate_mutated_target_boundary_and_reference_ids() -> None:
+    cipher = _cipher()
+    target = _target()
+    boundary = _boundary()
+    object.__setattr__(target, "version", True)
+    object.__setattr__(boundary, "created_at", NOW.replace(tzinfo=None))
+
+    with pytest.raises((TypeError, ValueError)):
+        cipher.seal_memory(_context(), target)
+    with pytest.raises((TypeError, ValueError)):
+        cipher.seal_cursor(_context(), _filters(), boundary)
+    with pytest.raises((TypeError, ValueError)):
+        cipher.profile_ref(_context(), target, PROFILE_ID)
+    with pytest.raises(TypeError):
+        cipher.profile_ref(_context(), _target(), cast(Any, str(PROFILE_ID)))
+    with pytest.raises(TypeError):
+        cipher.participant_ref(_context(), _target(), cast(Any, str(PARTICIPANT_ID)))
+
+
+def test_seal_rejects_invalid_constructed_context_filter_and_naive_filter_time() -> None:
+    cipher = _cipher()
+    invalid_principal = AdminSessionPrincipal.model_construct(
+        **(_principal().model_dump(mode="python") | {"owner_generation": "7"})
+    )
+    invalid_context = object.__new__(OwnerRequestContext)
+    object.__setattr__(invalid_context, "principal", invalid_principal)
+    object.__setattr__(invalid_context, "lan_origin_generation", None)
+    duplicate_filter = MemoryFilter.model_construct(
+        **(_filters().__dict__ | {"kinds": ("semantic", "semantic")})
+    )
+    naive_filter = MemoryFilter.model_construct(
+        **(_filters().__dict__ | {"created_after": NOW.replace(tzinfo=None)})
+    )
+
+    with pytest.raises((TypeError, ValueError)):
+        cipher.seal_memory(invalid_context, _target())
+    with pytest.raises((TypeError, ValueError)):
+        cipher.seal_cursor(_context(), duplicate_filter, _boundary())
+    with pytest.raises((TypeError, ValueError)):
+        cipher.seal_cursor(_context(), naive_filter, _boundary())
+
+
+@pytest.mark.parametrize(
+    ("access_mode", "lan_origin_generation"),
+    (("lan_https", None), ("loopback", 2)),
+)
+def test_all_operations_reject_lan_context(
+    access_mode: str,
+    lan_origin_generation: int | None,
+) -> None:
+    principal = _principal(access_mode=access_mode)
+    context = object.__new__(OwnerRequestContext)
+    object.__setattr__(context, "principal", principal)
+    object.__setattr__(context, "lan_origin_generation", lan_origin_generation)
+    cipher = _cipher()
+
+    with pytest.raises((TypeError, ValueError)):
+        cipher.seal_memory(context, _target())
+    with pytest.raises((TypeError, ValueError)):
+        cipher.seal_cursor(context, _filters(), _boundary())
+    with pytest.raises((TypeError, ValueError)):
+        cipher.profile_ref(context, _target(), PROFILE_ID)
+    with pytest.raises((TypeError, ValueError)):
+        cipher.participant_ref(context, _target(), PARTICIPANT_ID)
+
+
+def test_open_collapses_invalid_context_filter_and_authenticated_payload_detail() -> None:
+    cipher = _cipher()
+    handle = cipher.seal_memory(_context(), _target())
+    cursor = cipher.seal_cursor(_context(), _filters(), _boundary())
+    invalid_filter = MemoryFilter.model_construct(**(_filters().__dict__ | {"limit": "25"}))
+    invalid_context = object.__new__(OwnerRequestContext)
+    object.__setattr__(invalid_context, "principal", _principal())
+
+    _assert_memory_invalid(cipher, handle, context=invalid_context)
+    _assert_cursor_invalid(cipher, cursor, filters=invalid_filter)
+    _assert_memory_invalid(cipher, _controlled_handle(b"x" * 41))
+    _assert_cursor_invalid(cipher, _controlled_cursor(b"x" * 44))
