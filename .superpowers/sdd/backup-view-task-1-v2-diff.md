# Incremental owner-backup task 1-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty paths compared with captured turn baseline, clean paths with HEAD, new paths with empty.


## apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py
index e69de29..b8c15ca 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py
@@ -0,0 +1,252 @@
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
+from cryptography.hazmat.primitives import hashes
+from cryptography.hazmat.primitives.ciphers.aead import AESGCM
+from cryptography.hazmat.primitives.kdf.hkdf import HKDF
+from tuntun_contracts.base import canonical_mapping_bytes
+from tuntun_contracts.policy import AdminSessionPrincipal
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
+
+_NONCE_BYTES = 12
+_CURSOR_PAYLOAD_BYTES = 44
+_CURSOR_TOKEN_BYTES = 72
+_CURSOR_TOKEN_CHARACTERS = 116
+_HANDLE_PAYLOAD_BYTES = 17
+_HANDLE_TOKEN_BYTES = 45
+_HANDLE_TOKEN_CHARACTERS = 72
+_VERSION = b"\x01"
+_CURSOR_PREFIX = "curh_v1_"
+_HANDLE_PREFIX = "backh_v1_"
+_SOURCE_KEY_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{7,127}$", re.ASCII)
+_CURSOR_TOKEN = re.compile(r"^[A-Z2-7]{116}$", re.ASCII)
+_HANDLE_TOKEN = re.compile(r"^[A-Z2-7]{72}$", re.ASCII)
+_HKDF_SALT = b"TunTun/owner-backup-token/key-split/v1"
+_CURSOR_HKDF_INFO = b"TunTun/owner-backup-cursor-aead"
+_HANDLE_HKDF_INFO = b"TunTun/owner-backup-handle-aead"
+_CURSOR_PURPOSE = "owner.backup-list.cursor.v1"
+_HANDLE_PURPOSE = "owner.backup-list.handle.v1"
+_ORDER = "created_at,backup_id:desc:v1"
+_PAGE_SIZE = 100
+_FAILURE = "owner_backup_token_invalid"
+
+
+@dataclass(frozen=True, slots=True)
+class BackupPageBoundary:
+    created_at: datetime
+    backup_id: UUID
+
+    def __post_init__(self) -> None:
+        _validate_boundary(self)
+
+
+class BackupTokenCipher:
+    """Purpose-separated opaque cursor and handle codec for owner backup lists."""
+
+    __slots__ = ("_cursor_aead", "_handle_aead", "_household_id", "_source_key_id")
+
+    def __init__(
+        self,
+        source_root: bytes,
+        *,
+        source_key_id: str,
+        household_id: UUID,
+    ) -> None:
+        if type(source_root) is not bytes or len(source_root) != 32:
+            raise ValueError("owner backup token source root must be exact 32 bytes")
+        if type(source_key_id) is not str or _SOURCE_KEY_ID.fullmatch(source_key_id) is None:
+            raise ValueError("owner backup token source key id is invalid")
+        if type(household_id) is not UUID:
+            raise TypeError("owner backup token household id must be an exact UUID")
+        self._cursor_aead = AESGCM(_derive_key(source_root, _CURSOR_HKDF_INFO))
+        self._handle_aead = AESGCM(_derive_key(source_root, _HANDLE_HKDF_INFO))
+        self._source_key_id = source_key_id
+        self._household_id = household_id
+
+    def seal_cursor(
+        self,
+        context: OwnerRequestContext,
+        boundary: BackupPageBoundary,
+    ) -> str:
+        principal = self._validated_scope(context)
+        _validate_boundary(boundary)
+        plaintext = (
+            _VERSION + utc_storage(boundary.created_at).encode("ascii") + boundary.backup_id.bytes
+        )
+        if len(plaintext) != _CURSOR_PAYLOAD_BYTES:
+            raise ValueError("owner backup cursor payload length is invalid")
+        return _seal(
+            self._cursor_aead,
+            plaintext,
+            self._aad(context, principal, _CURSOR_PURPOSE),
+            _CURSOR_PREFIX,
+        )
+
+    def open_cursor(
+        self,
+        context: OwnerRequestContext,
+        cursor: str,
+    ) -> BackupPageBoundary:
+        try:
+            principal = self._validated_scope(context)
+            raw = _decode_token(
+                cursor,
+                prefix=_CURSOR_PREFIX,
+                pattern=_CURSOR_TOKEN,
+                encoded_characters=_CURSOR_TOKEN_CHARACTERS,
+                token_bytes=_CURSOR_TOKEN_BYTES,
+            )
+            nonce = raw[:_NONCE_BYTES]
+            plaintext = self._cursor_aead.decrypt(
+                nonce,
+                raw[_NONCE_BYTES:],
+                self._aad(context, principal, _CURSOR_PURPOSE),
+            )
+            if len(plaintext) != _CURSOR_PAYLOAD_BYTES or plaintext[:1] != _VERSION:
+                raise ValueError("owner backup cursor payload is invalid")
+            created_at = parse_utc_storage(plaintext[1:28].decode("ascii"))
+            backup_id = UUID(bytes=plaintext[28:])
+            return BackupPageBoundary(created_at=created_at, backup_id=backup_id)
+        except (InvalidTag, TypeError, ValueError, UnicodeDecodeError) as exc:
+            raise PermissionError(_FAILURE) from exc
+
+    def seal_handle(self, context: OwnerRequestContext, backup_id: UUID) -> str:
+        principal = self._validated_scope(context)
+        if type(backup_id) is not UUID:
+            raise TypeError("owner backup handle id must be an exact UUID")
+        plaintext = _VERSION + backup_id.bytes
+        if len(plaintext) != _HANDLE_PAYLOAD_BYTES:
+            raise ValueError("owner backup handle payload length is invalid")
+        return _seal(
+            self._handle_aead,
+            plaintext,
+            self._aad(context, principal, _HANDLE_PURPOSE),
+            _HANDLE_PREFIX,
+        )
+
+    def open_handle(self, context: OwnerRequestContext, handle: str) -> UUID:
+        try:
+            principal = self._validated_scope(context)
+            raw = _decode_token(
+                handle,
+                prefix=_HANDLE_PREFIX,
+                pattern=_HANDLE_TOKEN,
+                encoded_characters=_HANDLE_TOKEN_CHARACTERS,
+                token_bytes=_HANDLE_TOKEN_BYTES,
+            )
+            nonce = raw[:_NONCE_BYTES]
+            plaintext = self._handle_aead.decrypt(
+                nonce,
+                raw[_NONCE_BYTES:],
+                self._aad(context, principal, _HANDLE_PURPOSE),
+            )
+            if len(plaintext) != _HANDLE_PAYLOAD_BYTES or plaintext[:1] != _VERSION:
+                raise ValueError("owner backup handle payload is invalid")
+            return UUID(bytes=plaintext[1:])
+        except (InvalidTag, TypeError, ValueError) as exc:
+            raise PermissionError(_FAILURE) from exc
+
+    def _validated_scope(self, context: OwnerRequestContext) -> AdminSessionPrincipal:
+        if type(context) is not OwnerRequestContext:
+            raise TypeError("owner backup token context must be exact")
+        try:
+            context_principal = context.principal
+            lan_origin_generation = context.lan_origin_generation
+        except AttributeError as exc:
+            raise TypeError("owner backup token context is invalid") from exc
+        if type(context_principal) is not AdminSessionPrincipal:
+            raise TypeError("owner backup token principal must be exact")
+        principal = AdminSessionPrincipal.model_validate(
+            dict(context_principal.__dict__),
+            strict=True,
+        )
+        if principal.access_mode != "loopback" or lan_origin_generation is not None:
+            raise ValueError("owner backup token context is invalid")
+        if principal.household_id != self._household_id:
+            raise ValueError("owner backup token household is invalid")
+        return principal
+
+    def _aad(
+        self,
+        context: OwnerRequestContext,
+        principal: AdminSessionPrincipal,
+        purpose: str,
+    ) -> bytes:
+        return canonical_mapping_bytes(
+            {
+                "absolute_expires_at": utc_storage(principal.absolute_expires_at),
+                "access_mode": principal.access_mode,
+                "admin_session_id": str(principal.admin_session_id),
+                "authenticated_at": utc_storage(principal.authenticated_at),
+                "household_id": str(principal.household_id),
+                "lan_origin_generation": context.lan_origin_generation,
+                "limit": _PAGE_SIZE,
+                "order": _ORDER,
+                "owner_generation": principal.owner_generation,
+                "profile_version": principal.profile_version,
+                "purpose": purpose,
+                "session_version": principal.session_version,
+                "source_key_id": self._source_key_id,
+                "subject_id": str(principal.subject_id),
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
+def _seal(aead: AESGCM, plaintext: bytes, aad: bytes, prefix: str) -> str:
+    nonce = os.urandom(_NONCE_BYTES)
+    encrypted = aead.encrypt(nonce, plaintext, aad)
+    encoded = base64.b32encode(nonce + encrypted).rstrip(b"=").decode("ascii")
+    return prefix + encoded
+
+
+def _validate_boundary(boundary: BackupPageBoundary) -> None:
+    if type(boundary) is not BackupPageBoundary:
+        raise TypeError("owner backup cursor boundary must be exact")
+    if type(boundary.created_at) is not datetime:
+        raise TypeError("owner backup cursor boundary time must be exact")
+    utc_storage(boundary.created_at)
+    if type(boundary.backup_id) is not UUID:
+        raise TypeError("owner backup cursor boundary backup id must be exact")
+
+
+def _decode_token(
+    token: str,
+    *,
+    prefix: str,
+    pattern: re.Pattern[str],
+    encoded_characters: int,
+    token_bytes: int,
+) -> bytes:
+    if type(token) is not str or not token.startswith(prefix):
+        raise ValueError("owner backup token text is invalid")
+    encoded = token[len(prefix) :]
+    if len(encoded) != encoded_characters or pattern.fullmatch(encoded) is None:
+        raise ValueError("owner backup token text is invalid")
+    try:
+        raw = base64.b32decode(encoded + "=" * (-len(encoded) % 8))
+    except (binascii.Error, ValueError) as exc:
+        raise ValueError("owner backup token encoding is invalid") from exc
+    if len(raw) != token_bytes:
+        raise ValueError("owner backup token length is invalid")
+    canonical = base64.b32encode(raw).rstrip(b"=").decode("ascii")
+    if canonical != encoded:
+        raise ValueError("owner backup token encoding is noncanonical")
+    return raw

## tests/unit/api/test_owner_backup_tokens.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/api/test_owner_backup_tokens.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_backup_tokens.py
index e69de29..8a697f3 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/api/test_owner_backup_tokens.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_backup_tokens.py
@@ -0,0 +1,493 @@
+from __future__ import annotations
+
+import base64
+import importlib
+import importlib.util
+import re
+from dataclasses import replace
+from datetime import UTC, datetime, timedelta
+from types import ModuleType
+from typing import Any, Literal, cast
+from uuid import UUID
+
+import pytest
+from cryptography.hazmat.primitives import hashes
+from cryptography.hazmat.primitives.ciphers.aead import AESGCM
+from cryptography.hazmat.primitives.kdf.hkdf import HKDF
+from tuntun_contracts.base import canonical_mapping_bytes
+from tuntun_contracts.policy import AdminSessionPrincipal
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.services.storage_time import utc_storage
+
+MODULE_NAME = "tuntun_core.adapters.sqlcipher.owner_backup_tokens"
+HOUSEHOLD_ID = UUID(int=1)
+ADMIN_SESSION_ID = UUID(int=2)
+OWNER_SUBJECT_ID = UUID(int=3)
+BACKUP_ID = UUID(int=4)
+SOURCE_ROOT = bytes(range(32))
+SOURCE_KEY_ID = "owner-profile-source-v1"
+NOW = datetime(2026, 9, 20, 12, 0, tzinfo=UTC)
+HKDF_SALT = b"TunTun/owner-backup-token/key-split/v1"
+CURSOR_HKDF_INFO = b"TunTun/owner-backup-cursor-aead"
+HANDLE_HKDF_INFO = b"TunTun/owner-backup-handle-aead"
+CURSOR_PURPOSE = "owner.backup-list.cursor.v1"
+HANDLE_PURPOSE = "owner.backup-list.handle.v1"
+ORDER = "created_at,backup_id:desc:v1"
+PAGE_SIZE = 100
+
+
+def _module() -> ModuleType:
+    module_spec = importlib.util.find_spec(MODULE_NAME)
+    assert module_spec is not None, "owner backup token implementation is required"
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
+def _boundary() -> Any:
+    module = _module()
+    return module.BackupPageBoundary(created_at=NOW, backup_id=BACKUP_ID)
+
+
+def _cipher(
+    *,
+    root: bytes = SOURCE_ROOT,
+    source_key_id: str = SOURCE_KEY_ID,
+    household_id: UUID = HOUSEHOLD_ID,
+) -> Any:
+    return _module().BackupTokenCipher(
+        root,
+        source_key_id=source_key_id,
+        household_id=household_id,
+    )
+
+
+def _decode(token: str, prefix: str) -> bytes:
+    encoded = token.removeprefix(prefix)
+    return base64.b32decode(encoded + "=" * (-len(encoded) % 8))
+
+
+def _aad(
+    context: OwnerRequestContext,
+    purpose: str,
+    *,
+    source_key_id: str = SOURCE_KEY_ID,
+) -> bytes:
+    principal = context.principal
+    return canonical_mapping_bytes(
+        {
+            "absolute_expires_at": utc_storage(principal.absolute_expires_at),
+            "access_mode": principal.access_mode,
+            "admin_session_id": str(principal.admin_session_id),
+            "authenticated_at": utc_storage(principal.authenticated_at),
+            "household_id": str(principal.household_id),
+            "lan_origin_generation": context.lan_origin_generation,
+            "limit": PAGE_SIZE,
+            "order": ORDER,
+            "owner_generation": principal.owner_generation,
+            "profile_version": principal.profile_version,
+            "purpose": purpose,
+            "session_version": principal.session_version,
+            "source_key_id": source_key_id,
+            "subject_id": str(principal.subject_id),
+        }
+    )
+
+
+def _controlled_token(
+    plaintext: bytes,
+    *,
+    kind: Literal["cursor", "handle"],
+    key_kind: Literal["cursor", "handle"] | None = None,
+    context: OwnerRequestContext | None = None,
+    purpose: str | None = None,
+) -> str:
+    selected_key_kind = kind if key_kind is None else key_kind
+    info = CURSOR_HKDF_INFO if selected_key_kind == "cursor" else HANDLE_HKDF_INFO
+    key = HKDF(
+        algorithm=hashes.SHA256(),
+        length=32,
+        salt=HKDF_SALT,
+        info=info,
+    ).derive(SOURCE_ROOT)
+    expected_purpose = CURSOR_PURPOSE if kind == "cursor" else HANDLE_PURPOSE
+    nonce = bytes(range(12))
+    encrypted = AESGCM(key).encrypt(
+        nonce,
+        plaintext,
+        _aad(context or _context(), purpose or expected_purpose),
+    )
+    prefix = "curh_v1_" if kind == "cursor" else "backh_v1_"
+    return prefix + base64.b32encode(nonce + encrypted).rstrip(b"=").decode("ascii")
+
+
+def _assert_invalid_cursor(token: object, *, context: Any | None = None) -> None:
+    with pytest.raises(PermissionError) as caught:
+        _cipher().open_cursor(context or _context(), token)
+    assert caught.value.args == ("owner_backup_token_invalid",)
+
+
+def _assert_invalid_handle(token: object, *, context: Any | None = None) -> None:
+    with pytest.raises(PermissionError) as caught:
+        _cipher().open_handle(context or _context(), token)
+    assert caught.value.args == ("owner_backup_token_invalid",)
+
+
+def test_cursor_and_handle_use_real_aead_and_roundtrip() -> None:
+    codec = _cipher()
+    context = _context()
+    boundary = _boundary()
+
+    cursor = codec.seal_cursor(context, boundary)
+    handle = codec.seal_handle(context, boundary.backup_id)
+
+    assert codec.open_cursor(context, cursor) == boundary
+    assert codec.open_handle(context, handle) == boundary.backup_id
+
+
+def test_tokens_have_exact_canonical_shapes_random_nonces_and_no_plaintext_uuid() -> None:
+    codec = _cipher()
+    boundary = _boundary()
+
+    cursors = [codec.seal_cursor(_context(), boundary) for _ in range(2)]
+    handles = [codec.seal_handle(_context(), boundary.backup_id) for _ in range(2)]
+
+    assert all(re.fullmatch(r"curh_v1_[A-Z2-7]{116}", token) for token in cursors)
+    assert all(re.fullmatch(r"backh_v1_[A-Z2-7]{72}", token) for token in handles)
+    assert cursors[0] != cursors[1]
+    assert handles[0] != handles[1]
+    assert _decode(cursors[0], "curh_v1_")[:12] != _decode(cursors[1], "curh_v1_")[:12]
+    assert _decode(handles[0], "backh_v1_")[:12] != _decode(handles[1], "backh_v1_")[:12]
+    assert boundary.backup_id.bytes not in _decode(cursors[0], "curh_v1_")
+    assert boundary.backup_id.bytes not in _decode(handles[0], "backh_v1_")
+    assert utc_storage(boundary.created_at).encode("ascii") not in _decode(cursors[0], "curh_v1_")
+
+
+def test_tokens_reconstruct_across_instances_with_same_key_identity() -> None:
+    cursor = _cipher().seal_cursor(_context(), _boundary())
+    handle = _cipher().seal_handle(_context(), BACKUP_ID)
+
+    assert _cipher().open_cursor(_context(), cursor) == _boundary()
+    assert _cipher().open_handle(_context(), handle) == BACKUP_ID
+
+
+@pytest.mark.parametrize(
+    ("kind", "offset"),
+    (("cursor", 0), ("cursor", 12), ("cursor", 71), ("handle", 0), ("handle", 12), ("handle", 44)),
+)
+def test_tokens_reject_modified_nonce_ciphertext_and_tag(
+    kind: Literal["cursor", "handle"], offset: int
+) -> None:
+    codec = _cipher()
+    prefix = "curh_v1_" if kind == "cursor" else "backh_v1_"
+    token = (
+        codec.seal_cursor(_context(), _boundary())
+        if kind == "cursor"
+        else codec.seal_handle(_context(), BACKUP_ID)
+    )
+    raw = bytearray(_decode(token, prefix))
+    raw[offset] ^= 1
+    changed = prefix + base64.b32encode(raw).rstrip(b"=").decode("ascii")
+
+    if kind == "cursor":
+        _assert_invalid_cursor(changed)
+    else:
+        _assert_invalid_handle(changed)
+
+
+def test_tokens_reject_cross_purpose_prefix_key_and_aad_use() -> None:
+    codec = _cipher()
+    cursor_plaintext = b"\x01" + utc_storage(NOW).encode("ascii") + BACKUP_ID.bytes
+    handle_plaintext = b"\x01" + BACKUP_ID.bytes
+
+    _assert_invalid_cursor(codec.seal_handle(_context(), BACKUP_ID))
+    _assert_invalid_handle(codec.seal_cursor(_context(), _boundary()))
+    _assert_invalid_cursor(_controlled_token(cursor_plaintext, kind="cursor", key_kind="handle"))
+    _assert_invalid_cursor(
+        _controlled_token(cursor_plaintext, kind="cursor", purpose=HANDLE_PURPOSE)
+    )
+    _assert_invalid_handle(_controlled_token(handle_plaintext, kind="handle", key_kind="cursor"))
+    _assert_invalid_handle(
+        _controlled_token(handle_plaintext, kind="handle", purpose=CURSOR_PURPOSE)
+    )
+
+
+@pytest.mark.parametrize(
+    ("kind", "token"),
+    (
+        ("cursor", "curh_v1_" + "A" * 115),
+        ("cursor", "curh_v1_" + "A" * 117),
+        ("cursor", "curh_v1_" + "A" * 115 + "="),
+        ("cursor", "curh_v1_" + "A" * 115 + "0"),
+        ("cursor", "curh_v1_" + "a" * 116),
+        ("cursor", b"curh_v1_" + b"A" * 116),
+        ("handle", "backh_v1_" + "A" * 71),
+        ("handle", "backh_v1_" + "A" * 73),
+        ("handle", "backh_v1_" + "A" * 71 + "="),
+        ("handle", "backh_v1_" + "A" * 71 + "0"),
+        ("handle", "backh_v1_" + "a" * 72),
+        ("handle", b"backh_v1_" + b"A" * 72),
+    ),
+)
+def test_tokens_reject_wrong_size_padding_alphabet_case_and_nontext(
+    kind: Literal["cursor", "handle"], token: object
+) -> None:
+    if kind == "cursor":
+        _assert_invalid_cursor(token)
+    else:
+        _assert_invalid_handle(token)
+
+
+def test_cursor_rejects_noncanonical_unused_base32_bits() -> None:
+    token = _cipher().seal_cursor(_context(), _boundary())
+    replacement = "B" if token[-1] == "A" else "R"
+    changed = token[:-1] + replacement
+
+    assert _decode(changed, "curh_v1_") == _decode(token, "curh_v1_")
+    _assert_invalid_cursor(changed)
+
+
+@pytest.mark.parametrize(
+    ("kind", "plaintext"),
+    (
+        ("cursor", b"\x02" + utc_storage(NOW).encode("ascii") + BACKUP_ID.bytes),
+        ("cursor", b"\x01" + b"2026-09-20T12:00:00.00000XZ" + BACKUP_ID.bytes),
+        ("cursor", b"\x01" + utc_storage(NOW).encode("ascii") + BACKUP_ID.bytes[:-1]),
+        ("cursor", b"\x01" + utc_storage(NOW).encode("ascii") + BACKUP_ID.bytes + b"x"),
+        ("handle", b"\x02" + BACKUP_ID.bytes),
+        ("handle", b"\x01" + BACKUP_ID.bytes[:-1]),
+        ("handle", b"\x01" + BACKUP_ID.bytes + b"x"),
+    ),
+)
+def test_tokens_reject_authenticated_wrong_version_time_and_payload_size(
+    kind: Literal["cursor", "handle"], plaintext: bytes
+) -> None:
+    token = _controlled_token(plaintext, kind=kind)
+
+    if kind == "cursor":
+        _assert_invalid_cursor(token)
+    else:
+        _assert_invalid_handle(token)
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
+def test_tokens_bind_every_stable_principal_field(
+    principal_changes: dict[str, object],
+) -> None:
+    codec = _cipher()
+    cursor = codec.seal_cursor(_context(), _boundary())
+    handle = codec.seal_handle(_context(), BACKUP_ID)
+    changed_context = _context(**principal_changes)
+
+    _assert_invalid_cursor(cursor, context=changed_context)
+    _assert_invalid_handle(handle, context=changed_context)
+
+
+@pytest.mark.parametrize(
+    ("access_mode", "lan_origin_generation"),
+    (("lan_https", None), ("loopback", 2)),
+)
+def test_tokens_reject_changed_access_mode_and_lan_origin_generation(
+    access_mode: str, lan_origin_generation: int | None
+) -> None:
+    codec = _cipher()
+    cursor = codec.seal_cursor(_context(), _boundary())
+    handle = codec.seal_handle(_context(), BACKUP_ID)
+    invalid_context = object.__new__(OwnerRequestContext)
+    object.__setattr__(invalid_context, "principal", _principal(access_mode=access_mode))
+    object.__setattr__(invalid_context, "lan_origin_generation", lan_origin_generation)
+
+    _assert_invalid_cursor(cursor, context=invalid_context)
+    _assert_invalid_handle(handle, context=invalid_context)
+
+
+@pytest.mark.parametrize(
+    "codec_changes",
+    (
+        {"household_id": UUID(int=30)},
+        {"source_key_id": "owner-profile-source-v2"},
+        {"root": bytes(reversed(range(32)))},
+    ),
+)
+def test_tokens_bind_installed_household_key_identity_and_root(
+    codec_changes: dict[str, object],
+) -> None:
+    codec = _cipher()
+    cursor = codec.seal_cursor(_context(), _boundary())
+    handle = codec.seal_handle(_context(), BACKUP_ID)
+    changed_codec = _cipher(**cast(Any, codec_changes))
+
+    with pytest.raises(PermissionError):
+        changed_codec.open_cursor(_context(), cursor)
+    with pytest.raises(PermissionError):
+        changed_codec.open_handle(_context(), handle)
+
+
+def test_tokens_remain_valid_across_mutable_idle_expiry_refresh() -> None:
+    codec = _cipher()
+    cursor = codec.seal_cursor(_context(), _boundary())
+    handle = codec.seal_handle(_context(), BACKUP_ID)
+    refreshed = _context(idle_expires_at=NOW + timedelta(minutes=30))
+
+    assert codec.open_cursor(refreshed, cursor) == _boundary()
+    assert codec.open_handle(refreshed, handle) == BACKUP_ID
+
+
+@pytest.mark.parametrize(
+    ("root", "source_key_id", "household_id"),
+    (
+        (b"short", SOURCE_KEY_ID, HOUSEHOLD_ID),
+        (bytearray(SOURCE_ROOT), SOURCE_KEY_ID, HOUSEHOLD_ID),
+        (SOURCE_ROOT, "short", HOUSEHOLD_ID),
+        (SOURCE_ROOT, "bad key identity", HOUSEHOLD_ID),
+        (SOURCE_ROOT, type("DerivedKeyId", (str,), {})(SOURCE_KEY_ID), HOUSEHOLD_ID),
+        (SOURCE_ROOT, SOURCE_KEY_ID, "not-a-uuid"),
+    ),
+)
+def test_cipher_rejects_invalid_exact_construction_inputs(
+    root: object, source_key_id: object, household_id: object
+) -> None:
+    with pytest.raises((TypeError, ValueError)):
+        _module().BackupTokenCipher(
+            cast(Any, root),
+            source_key_id=cast(Any, source_key_id),
+            household_id=cast(Any, household_id),
+        )
+
+
+@pytest.mark.parametrize(
+    ("created_at", "backup_id"),
+    (
+        ("2026-09-20T12:00:00.000000Z", BACKUP_ID),
+        (NOW.replace(tzinfo=None), BACKUP_ID),
+        (NOW, str(BACKUP_ID)),
+        (type("DerivedDateTime", (datetime,), {})(2026, 9, 20, tzinfo=UTC), BACKUP_ID),
+    ),
+)
+def test_boundary_rejects_nonexact_or_noncanonical_time_and_uuid_fields(
+    created_at: object, backup_id: object
+) -> None:
+    with pytest.raises((TypeError, ValueError)):
+        _module().BackupPageBoundary(
+            created_at=cast(Any, created_at),
+            backup_id=cast(Any, backup_id),
+        )
+
+
+def test_seals_reject_nonexact_or_unvalidated_inputs() -> None:
+    codec = _cipher()
+    invalid_principal = AdminSessionPrincipal.model_construct(
+        **(_principal().model_dump(mode="python") | {"owner_generation": "7"})
+    )
+    invalid_context = object.__new__(OwnerRequestContext)
+    object.__setattr__(invalid_context, "principal", invalid_principal)
+    object.__setattr__(invalid_context, "lan_origin_generation", None)
+    mutated_boundary = _boundary()
+    object.__setattr__(mutated_boundary, "backup_id", str(BACKUP_ID))
+
+    with pytest.raises((TypeError, ValueError)):
+        codec.seal_cursor(cast(Any, object()), _boundary())
+    with pytest.raises((TypeError, ValueError)):
+        codec.seal_cursor(invalid_context, _boundary())
+    with pytest.raises((TypeError, ValueError)):
+        codec.seal_cursor(_context(), cast(Any, object()))
+    with pytest.raises((TypeError, ValueError)):
+        codec.seal_cursor(_context(), mutated_boundary)
+    with pytest.raises((TypeError, ValueError)):
+        codec.seal_handle(cast(Any, object()), BACKUP_ID)
+    with pytest.raises((TypeError, ValueError)):
+        codec.seal_handle(invalid_context, BACKUP_ID)
+    with pytest.raises((TypeError, ValueError)):
+        codec.seal_handle(_context(), cast(Any, str(BACKUP_ID)))
+
+
+def test_opens_collapse_invalid_context_principal_and_payload_details() -> None:
+    codec = _cipher()
+    cursor = codec.seal_cursor(_context(), _boundary())
+    handle = codec.seal_handle(_context(), BACKUP_ID)
+    invalid_principal = AdminSessionPrincipal.model_construct(
+        **(_principal().model_dump(mode="python") | {"session_version": "9"})
+    )
+    invalid_context = object.__new__(OwnerRequestContext)
+    object.__setattr__(invalid_context, "principal", invalid_principal)
+    object.__setattr__(invalid_context, "lan_origin_generation", None)
+
+    _assert_invalid_cursor(cursor, context=object())
+    _assert_invalid_cursor(cursor, context=invalid_context)
+    _assert_invalid_cursor(_controlled_token(b"x" * 44, kind="cursor"))
+    _assert_invalid_handle(handle, context=object())
+    _assert_invalid_handle(handle, context=invalid_context)
+    _assert_invalid_handle(_controlled_token(b"x" * 17, kind="handle"))
+
+
+@pytest.mark.parametrize("kind", ("cursor", "handle"))
+@pytest.mark.parametrize("missing_slot", ("principal", "lan_origin_generation"))
+def test_opens_collapse_missing_exact_context_slots(
+    kind: Literal["cursor", "handle"], missing_slot: str
+) -> None:
+    context = object.__new__(OwnerRequestContext)
+    if missing_slot == "lan_origin_generation":
+        object.__setattr__(context, "principal", _principal())
+    codec = _cipher()
+    token = (
+        codec.seal_cursor(_context(), _boundary())
+        if kind == "cursor"
+        else codec.seal_handle(_context(), BACKUP_ID)
+    )
+
+    with pytest.raises(PermissionError) as caught:
+        if kind == "cursor":
+            codec.open_cursor(context, token)
+        else:
+            codec.open_handle(context, token)
+    assert caught.value.args == ("owner_backup_token_invalid",)
+
+
+def test_boundary_preserves_arbitrary_exact_uuid_bytes() -> None:
+    boundary = _module().BackupPageBoundary(
+        created_at=NOW,
+        backup_id=UUID(bytes=b"\xff" * 16),
+    )
+    token = _cipher().seal_cursor(_context(), boundary)
+
+    assert _cipher().open_cursor(_context(), token) == boundary
+
+
+def test_boundary_is_frozen_and_slotted() -> None:
+    boundary = _boundary()
+
+    with pytest.raises((AttributeError, TypeError)):
+        replace(boundary, backup_id=cast(Any, "not-a-uuid"))
+    with pytest.raises((AttributeError, TypeError)):
+        boundary.extra = True
