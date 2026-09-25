# Incremental owner-backup task final-v2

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

## apps/core/src/tuntun_core/api/lifecycle_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/api/lifecycle_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/lifecycle_dtos.py
index 587913e..78b0bef 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/api/lifecycle_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/lifecycle_dtos.py
@@ -40,21 +40,24 @@ type BackupLifecycleState = Literal[
     "failed",
     "expired",
 ]
 type BackupIntegrityState = Literal["not_verified", "verified", "failed", "unavailable"]
 type BackupCreateScope = Literal["owner_private_data"]
 type BackupConfirmationLabel = Annotated[
     str,
     Field(
         min_length=8,
         max_length=128,
-        pattern=r"^backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}$",
+        pattern=(
+            r"^(?:backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}"
+            r"|post-deletion-[0-9a-f]{12}-[0-9a-f]{12})$"
+        ),
     ),
 ]
 type LifecycleCountBand = Literal["none", "single", "few", "many"]
 type LifecycleSizeBand = Literal["empty", "small", "medium", "large"]
 type SafeLifecycleCode = Annotated[
     str,
     Field(min_length=1, max_length=128, pattern=_NO_CONTROL_CHARS_PATTERN),
 ]
 type IntegrityHashHex = Annotated[
     str,
@@ -182,34 +185,51 @@ class AuditVerificationView(LifecycleOwnerApiModel):
             raise ValueError("unavailable audit verification must not expose chain details")
         return self
 
 
 class AuditExportRequest(LifecycleBoundMutationRequest):
     format: AuditExportFormat
     start_audit_handle: OpaqueAuditHandle | None = None
     end_audit_handle: OpaqueAuditHandle | None = None
 
 
+class BackupFilter(LifecycleOwnerApiModel):
+    cursor: OpaqueLifecycleCursor | None = None
+
+
 class BackupSummaryView(LifecycleOwnerApiModel):
     backup_handle: OpaqueBackupHandle
-    confirmation_label: BackupConfirmationLabel
+    confirmation_label: BackupConfirmationLabel | None
     state: BackupLifecycleState
     created_at: AwareDatetime
     completed_at: AwareDatetime | None
     expires_at: AwareDatetime | None
-    size_band: LifecycleSizeBand
-    chunk_count_band: LifecycleCountBand
+    size_band: LifecycleSizeBand | None
+    chunk_count_band: LifecycleCountBand | None
     integrity_state: BackupIntegrityState
     manifest_hash_hex: IntegrityHashHex | None
 
     @model_validator(mode="after")
     def backup_lifecycle_summary_is_consistent(self) -> Self:
+        public_metadata = (
+            self.confirmation_label,
+            self.size_band,
+            self.chunk_count_band,
+        )
+        if any(value is None for value in public_metadata):
+            if not all(value is None for value in public_metadata):
+                raise ValueError("backup public metadata must be wholly present or unavailable")
+            allowed_incomplete_state = (
+                self.state == "creating" and self.integrity_state == "unavailable"
+            ) or (self.state == "failed" and self.integrity_state == "failed")
+            if not allowed_incomplete_state or self.manifest_hash_hex is not None:
+                raise ValueError("unavailable backup metadata requires an incomplete backup state")
         if self.completed_at is not None and self.completed_at < self.created_at:
             raise ValueError("backup completion must not precede creation")
         if self.expires_at is not None and self.expires_at <= self.created_at:
             raise ValueError("backup expiry must be after creation")
         if (
             self.completed_at is not None
             and self.expires_at is not None
             and self.expires_at <= self.completed_at
         ):
             raise ValueError("backup expiry must be after completion")
@@ -228,42 +248,50 @@ class BackupSummaryView(LifecycleOwnerApiModel):
         }
         if self.state in active_states and self.completed_at is not None:
             raise ValueError("in-progress backup must not carry a completion time")
         if self.state in terminal_or_available_states and self.completed_at is None:
             raise ValueError("available or terminal backup state requires completion time")
         if self.integrity_state == "verified" and self.manifest_hash_hex is None:
             raise ValueError("verified backup integrity requires a manifest hash summary")
         if self.integrity_state != "verified" and self.manifest_hash_hex is not None:
             raise ValueError("unverified backup integrity must not expose manifest hash")
         if (
-            self.state in {"verified", "restore_pending", "restore_running", "restored"}
+            self.state in {"verified", "restore_pending", "restored"}
             and self.integrity_state != "verified"
         ):
             raise ValueError("verified or restoring backup requires verified integrity")
         return self
 
 
 class BackupListView(LifecycleOwnerApiModel):
     items: Annotated[tuple[BackupSummaryView, ...], Field(min_length=0, max_length=100)]
     next_cursor: OpaqueLifecycleCursor | None
 
 
 class BackupCreateRequest(LifecycleBoundMutationRequest):
     scope: BackupCreateScope
 
 
 class BackupView(BackupSummaryView):
+    confirmation_label: BackupConfirmationLabel
+    size_band: LifecycleSizeBand
+    chunk_count_band: LifecycleCountBand
     verified_at: AwareDatetime | None
     restore_available: bool
 
     @model_validator(mode="after")
     def backup_detail_summary_is_consistent(self) -> Self:
+        if (
+            self.state in {"verified", "restore_pending", "restore_running", "restored"}
+            and self.integrity_state != "verified"
+        ):
+            raise ValueError("verified or restoring backup requires verified integrity")
         if self.verified_at is not None and self.verified_at < self.created_at:
             raise ValueError("backup verification must not precede creation")
         if (
             self.verified_at is not None
             and self.completed_at is not None
             and self.verified_at < self.completed_at
         ):
             raise ValueError("backup verification must not precede completion")
         if (
             self.verified_at is not None
@@ -321,20 +349,21 @@ LIFECYCLE_DOMAIN_MUTATION_REQUEST_MODELS: Final[tuple[type[LifecycleBoundMutatio
     AuditExportRequest,
     BackupCreateRequest,
     BackupVerifyRequest,
     BackupRestoreRequest,
 )
 
 LIFECYCLE_ROUTE_REQUEST_MODELS: Final[tuple[type[LifecycleOwnerApiModel], ...]] = (
     AuditFilter,
     AuditVerifyRequest,
     AuditExportRequest,
+    BackupFilter,
     BackupCreateRequest,
     BackupVerifyRequest,
     BackupRestoreRequest,
 )
 
 LIFECYCLE_ROUTE_RESPONSE_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
     AuditListView,
     AuditVerificationView,
     OneTimeDownloadView,
     BackupListView,
@@ -343,20 +372,21 @@ LIFECYCLE_ROUTE_RESPONSE_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
     AcceptedOperationView,
 )
 
 LIFECYCLE_PUBLIC_DTO_MODELS: Final[tuple[type[LifecycleOwnerApiModel], ...]] = (
     AuditFilter,
     AuditEventSummaryView,
     AuditListView,
     AuditVerifyRequest,
     AuditVerificationView,
     AuditExportRequest,
+    BackupFilter,
     BackupSummaryView,
     BackupListView,
     BackupCreateRequest,
     BackupView,
     BackupVerifyRequest,
     BackupVerificationView,
     BackupRestoreRequest,
 )
 
 __all__ = (
@@ -367,20 +397,21 @@ __all__ = (
     "AuditExportRequest",
     "AuditFilter",
     "AuditIntegrityState",
     "AuditListView",
     "AuditOutcome",
     "AuditVerificationView",
     "AuditVerifyRequest",
     "BackupCreateRequest",
     "BackupCreateScope",
     "BackupConfirmationLabel",
+    "BackupFilter",
     "BackupIntegrityState",
     "BackupLifecycleState",
     "BackupListView",
     "BackupRestoreRequest",
     "BackupSummaryView",
     "BackupVerificationView",
     "BackupVerifyRequest",
     "BackupView",
     "BoundMutationRequest",
     "IntegrityHashHex",

## apps/core/src/tuntun_core/api/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/api/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
index f59a58b..7ea5719 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/api/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
@@ -13,21 +13,26 @@ from pydantic import BeforeValidator, Field
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.dtos import OwnerApiModel
 from tuntun_core.api.identity_memory_dtos import (
     EnrollmentView,
     MemoryBodyView,
     MemoryFilter,
     MemoryListView,
     MemoryView,
     OpaqueAdminMemoryView,
 )
-from tuntun_core.api.lifecycle_dtos import AuditFilter, AuditListView, BackupListView
+from tuntun_core.api.lifecycle_dtos import (
+    AuditFilter,
+    AuditListView,
+    BackupFilter,
+    BackupListView,
+)
 from tuntun_core.api.operational_dtos import (
     AccessConfigView,
     OfflineCapabilityView,
     PrivacyView,
     ReachyView,
 )
 from tuntun_core.api.owner_admin_dtos import (
     ApprovalFilter,
     ApprovalListView,
     BudgetView,
@@ -75,21 +80,21 @@ type ProviderListReader = Callable[[OwnerRequestContext], Awaitable[ProviderList
 type BudgetReader = Callable[[OwnerRequestContext], Awaitable[BudgetView]]
 type ReachyReader = Callable[[OwnerRequestContext], Awaitable[ReachyView]]
 type OfflineCapabilityReader = Callable[[OwnerRequestContext], Awaitable[OfflineCapabilityView]]
 type PrivacyReader = Callable[[OwnerRequestContext], Awaitable[PrivacyView]]
 type AccessConfigReader = Callable[[OwnerRequestContext], Awaitable[AccessConfigView]]
 type PasskeyListReader = Callable[[OwnerRequestContext], Awaitable[PasskeyListView]]
 type ProfileReader = Callable[[OwnerRequestContext, UUID], Awaitable[ProfileView]]
 type ConsentListReader = Callable[[OwnerRequestContext, UUID], Awaitable[ConsentListView]]
 type EnrollmentReader = Callable[[OwnerRequestContext, UUID], Awaitable[EnrollmentView]]
 type MemoryReader = Callable[[OwnerRequestContext, str], Awaitable[MemoryView]]
-type BackupListReader = Callable[[OwnerRequestContext], Awaitable[BackupListView]]
+type BackupListReader = Callable[[OwnerRequestContext, BackupFilter], Awaitable[BackupListView]]
 type ProfileListReader = Callable[[OwnerRequestContext, ProfileFilter], Awaitable[ProfileListView]]
 type MemoryListReader = Callable[[OwnerRequestContext, MemoryFilter], Awaitable[MemoryListView]]
 type ApprovalListReader = Callable[
     [OwnerRequestContext, ApprovalFilter], Awaitable[ApprovalListView]
 ]
 type OwnerSearchReader = Callable[
     [OwnerRequestContext, OwnerSearchFilter], Awaitable[OwnerSearchView]
 ]
 type SearchStatusReader = Callable[[OwnerRequestContext], Awaitable[SearchStatusV1]]
 type AuditListReader = Callable[[OwnerRequestContext, AuditFilter], Awaitable[AuditListView]]
@@ -157,22 +162,26 @@ class OwnerReadPorts:
     async def enrollment(
         self,
         context: OwnerRequestContext,
         enrollment_id: UUID,
     ) -> EnrollmentView:
         return await self.enrollment_reader(context, enrollment_id)
 
     async def memory(self, context: OwnerRequestContext, memory_handle: str) -> MemoryView:
         return await self.memory_reader(context, memory_handle)
 
-    async def backups(self, context: OwnerRequestContext) -> BackupListView:
-        return await self.backup_list_reader(context)
+    async def backups(
+        self,
+        context: OwnerRequestContext,
+        filters: BackupFilter,
+    ) -> BackupListView:
+        return await self.backup_list_reader(context, filters)
 
     async def profiles(
         self,
         context: OwnerRequestContext,
         filters: ProfileFilter,
     ) -> ProfileListView:
         return await self.profile_list_reader(context, filters)
 
     async def memories(
         self,

## apps/core/src/tuntun_core/api/route_contract.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/api/route_contract.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/route_contract.py
index 1fccbe1..933950a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/api/route_contract.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/route_contract.py
@@ -202,21 +202,21 @@ OWNER_API_V1_ROUTES: Final[tuple[OwnerApiRoute, ...]] = (
         "AcceptedOperationView",
     ),
     _route("GET", "/privacy", "Empty", "PrivacyView"),
     _route("POST", "/privacy/activate", "PrivacyActivateRequest", "PrivacyView"),
     _route("POST", "/privacy/deactivate", "PrivacyDeactivateRequest", "PrivacyView"),
     _route("GET", "/access", "Empty", "AccessConfigView"),
     _route("PATCH", "/access", "AccessConfigPatchRequest", "AccessConfigView"),
     _route("GET", "/audit", "AuditFilter", "AuditListView"),
     _route("POST", "/audit/verify", "AuditVerifyRequest", "AuditVerificationView"),
     _route("POST", "/audit/exports", "AuditExportRequest", "OneTimeDownloadView"),
-    _route("GET", "/backups", "Empty", "BackupListView"),
+    _route("GET", "/backups", "BackupFilter", "BackupListView"),
     _route("POST", "/backups", "BackupCreateRequest", "BackupView"),
     _route(
         "POST",
         "/backups/{backup_id}/verify",
         "BackupVerifyRequest",
         "BackupVerificationView",
     ),
     _route(
         "POST",
         "/backups/{backup_id}/restore",

## apps/core/src/tuntun_core/api/routes/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
index e15c711..18786e1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
@@ -10,21 +10,23 @@ from tuntun_core.api.identity_memory_dtos import (
     MemoryBodyView,
     MemoryFilter,
     MemoryListView,
     MemoryView,
     OpaqueAdminMemoryView,
 )
 from tuntun_core.api.lifecycle_dtos import (
     AuditEventSummaryView,
     AuditFilter,
     AuditListView,
+    BackupFilter,
     BackupListView,
+    BackupSummaryView,
 )
 from tuntun_core.api.operational_dtos import (
     AccessConfigView,
     OfflineCapabilityView,
     PrivacyView,
     ReachyView,
 )
 from tuntun_core.api.owner_admin_dtos import (
     ApprovalFilter,
     ApprovalListView,
@@ -77,25 +79,30 @@ class _ApprovalFilterQuery(ApprovalFilter):
 
 
 class _OwnerSearchFilterQuery(OwnerSearchFilter):
     model_config = ConfigDict(strict=False)
 
 
 class _AuditFilterQuery(AuditFilter):
     model_config = ConfigDict(strict=False)
 
 
+class _BackupFilterQuery(BackupFilter):
+    model_config = ConfigDict(strict=False)
+
+
 type _ProfileFilterQueryParameter = Annotated[_ProfileFilterQuery, Query()]
 type _MemoryFilterQueryParameter = Annotated[_MemoryFilterQuery, Query()]
 type _ApprovalFilterQueryParameter = Annotated[_ApprovalFilterQuery, Query()]
 type _OwnerSearchFilterQueryParameter = Annotated[_OwnerSearchFilterQuery, Query()]
 type _AuditFilterQueryParameter = Annotated[_AuditFilterQuery, Query()]
+type _BackupFilterQueryParameter = Annotated[_BackupFilterQuery, Query()]
 
 _COMPOSED_READ_PATHS = (
     "/api/v1/access",
     "/api/v1/approvals",
     "/api/v1/audit",
     "/api/v1/backups",
     "/api/v1/budget",
     "/api/v1/capabilities",
     "/api/v1/credentials/passkeys",
     "/api/v1/identity/enrollments/{enrollment_id}",
@@ -268,29 +275,33 @@ def register_owner_read_routes(app: FastAPI) -> None:
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_memory_read(
             request,
             ports.memory,
             context,
             memory_id,
         )
 
     async def backups(
         request: Request,
+        query: _BackupFilterQueryParameter,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> BackupListView:
-        await reject_owner_read_request_authority(request)
+        filters = await require_exact_owner_filter_query(request, query, BackupFilter)
         ports = owner_read_ports_from_request(request)
-        return await require_exact_owner_read_model(
+        return await require_exact_owner_filtered_read_model(
             request,
             ports.backups,
             context,
+            filters,
             BackupListView,
+            lambda result: result.items,
+            (BackupSummaryView,),
         )
 
     async def profiles(
         request: Request,
         query: _ProfileFilterQueryParameter,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> ProfileListView:
         filters = await require_exact_owner_filter_query(request, query, ProfileFilter)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_filtered_read_model(

## tests/contract/test_owner_api_contract.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/contract/test_owner_api_contract.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_contract.py
index 57e6c3c..46cf12b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/contract/test_owner_api_contract.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_contract.py
@@ -178,21 +178,21 @@ EXPECTED_OWNER_API_V1_ROUTES: tuple[tuple[str, str, str, str], ...] = (
         "AcceptedOperationView",
     ),
     ("GET", "/api/v1/privacy", "Empty", "PrivacyView"),
     ("POST", "/api/v1/privacy/activate", "PrivacyActivateRequest", "PrivacyView"),
     ("POST", "/api/v1/privacy/deactivate", "PrivacyDeactivateRequest", "PrivacyView"),
     ("GET", "/api/v1/access", "Empty", "AccessConfigView"),
     ("PATCH", "/api/v1/access", "AccessConfigPatchRequest", "AccessConfigView"),
     ("GET", "/api/v1/audit", "AuditFilter", "AuditListView"),
     ("POST", "/api/v1/audit/verify", "AuditVerifyRequest", "AuditVerificationView"),
     ("POST", "/api/v1/audit/exports", "AuditExportRequest", "OneTimeDownloadView"),
-    ("GET", "/api/v1/backups", "Empty", "BackupListView"),
+    ("GET", "/api/v1/backups", "BackupFilter", "BackupListView"),
     ("POST", "/api/v1/backups", "BackupCreateRequest", "BackupView"),
     (
         "POST",
         "/api/v1/backups/{backup_id}/verify",
         "BackupVerifyRequest",
         "BackupVerificationView",
     ),
     (
         "POST",
         "/api/v1/backups/{backup_id}/restore",

## tests/contract/test_owner_api_lifecycle_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/contract/test_owner_api_lifecycle_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_lifecycle_dtos.py
index c31640e..970d1ba 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/contract/test_owner_api_lifecycle_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_lifecycle_dtos.py
@@ -8,21 +8,21 @@ from uuid import UUID
 import pytest
 from pydantic import ValidationError
 from tuntun_contracts.base import ContractModel
 
 from tests.contract.test_owner_api_contract import FORBIDDEN_CLIENT_AUTHORITY_FIELDS
 
 LIFECYCLE_ROUTE_ROWS: tuple[tuple[str, str, str, str], ...] = (
     ("GET", "/api/v1/audit", "AuditFilter", "AuditListView"),
     ("POST", "/api/v1/audit/verify", "AuditVerifyRequest", "AuditVerificationView"),
     ("POST", "/api/v1/audit/exports", "AuditExportRequest", "OneTimeDownloadView"),
-    ("GET", "/api/v1/backups", "Empty", "BackupListView"),
+    ("GET", "/api/v1/backups", "BackupFilter", "BackupListView"),
     ("POST", "/api/v1/backups", "BackupCreateRequest", "BackupView"),
     (
         "POST",
         "/api/v1/backups/{backup_id}/verify",
         "BackupVerifyRequest",
         "BackupVerificationView",
     ),
     (
         "POST",
         "/api/v1/backups/{backup_id}/restore",
@@ -37,20 +37,21 @@ LIFECYCLE_ROUTE_ROWS: tuple[tuple[str, str, str, str], ...] = (
     ),
 )
 
 EXPECTED_PUBLIC_MODEL_NAMES: tuple[str, ...] = (
     "AuditFilter",
     "AuditEventSummaryView",
     "AuditListView",
     "AuditVerifyRequest",
     "AuditVerificationView",
     "AuditExportRequest",
+    "BackupFilter",
     "BackupSummaryView",
     "BackupListView",
     "BackupCreateRequest",
     "BackupView",
     "BackupVerifyRequest",
     "BackupVerificationView",
     "BackupRestoreRequest",
 )
 
 EXPECTED_DOMAIN_MUTATION_MODEL_NAMES: tuple[str, ...] = (
@@ -58,20 +59,21 @@ EXPECTED_DOMAIN_MUTATION_MODEL_NAMES: tuple[str, ...] = (
     "AuditExportRequest",
     "BackupCreateRequest",
     "BackupVerifyRequest",
     "BackupRestoreRequest",
 )
 
 EXPECTED_ROUTE_REQUEST_MODEL_NAMES: tuple[str, ...] = (
     "AuditFilter",
     "AuditVerifyRequest",
     "AuditExportRequest",
+    "BackupFilter",
     "BackupCreateRequest",
     "BackupVerifyRequest",
     "BackupRestoreRequest",
 )
 
 EXPECTED_ROUTE_RESPONSE_MODEL_NAMES: tuple[str, ...] = (
     "AuditListView",
     "AuditVerificationView",
     "OneTimeDownloadView",
     "BackupListView",
@@ -209,20 +211,23 @@ def _valid_payloads() -> dict[str, dict[str, object]]:
             "first_audit_handle": "audh_v1_0123456789abcdea",
             "last_audit_handle": "audh_v1_0123456789abcdef",
             "root_hash_hex": "c" * 64,
         },
         "AuditExportRequest": {
             **_mutation_base(),
             "format": "json",
             "start_audit_handle": "audh_v1_0123456789abcdea",
             "end_audit_handle": "audh_v1_0123456789abcdef",
         },
+        "BackupFilter": {
+            "cursor": None,
+        },
         "BackupSummaryView": backup_summary,
         "BackupListView": {
             "items": (backup_summary,),
             "next_cursor": "curh_v1_0123456789abcdef",
         },
         "BackupCreateRequest": {
             **_mutation_base(),
             "scope": "owner_private_data",
         },
         "BackupView": {

## tests/contract/test_owner_api_openapi.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/contract/test_owner_api_openapi.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_openapi.py
index 786ed1a..cbde9c9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/contract/test_owner_api_openapi.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_openapi.py
@@ -203,20 +203,56 @@ def test_owner_openapi_pins_array_query_serialization() -> None:
         parameters = {
             item["name"]: item for item in operation.get("parameters", []) if item["in"] == "query"
         }
         for name in names:
             parameter = parameters[name]
             assert parameter["schema"]["type"] == "array"
             assert parameter["style"] == "form"
             assert parameter["explode"] is True
 
 
+def test_owner_backup_list_openapi_exposes_only_optional_cursor_query() -> None:
+    document = _document()
+    operation = document["paths"]["/api/v1/backups"]["get"]
+
+    assert "requestBody" not in operation
+    parameters = operation["parameters"]
+    assert len(parameters) == 1
+    assert parameters[0]["name"] == "cursor"
+    assert parameters[0]["in"] == "query"
+    assert parameters[0]["required"] is False
+    cursor_schema = parameters[0]["schema"]
+    assert cursor_schema["default"] is None
+    assert cursor_schema["anyOf"][1] == {"type": "null"}
+    assert _resolve(document, cursor_schema["anyOf"][0]["$ref"]) == {
+        "maxLength": 512,
+        "minLength": 16,
+        "pattern": "^curh_v1_[A-Za-z0-9_]+$",
+        "type": "string",
+    }
+
+    list_schema = document["components"]["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]
+    summary = list_schema["$defs"]["BackupSummaryView"]
+    assert {"confirmation_label", "size_band", "chunk_count_band"}.issubset(summary["required"])
+    for field_name in ("confirmation_label", "size_band", "chunk_count_band"):
+        assert summary["properties"][field_name]["anyOf"][1] == {"type": "null"}
+
+    detail = document["components"]["schemas"]["tuntun_core.api.lifecycle_dtos.BackupView"]
+    for field_name in ("confirmation_label", "size_band", "chunk_count_band"):
+        assert "anyOf" not in detail["properties"][field_name]
+
+    generated = (_ROOT / "apps/admin/src/api/generated/admin-v1.ts").read_text(encoding="utf-8")
+    assert "owner_get_backups: {\n        parameters: {\n            query?: {" in generated
+    assert "confirmation_label:" in generated
+    assert 'BackupConfirmationLabel"] | null;' in generated
+
+
 def test_profile_mutation_openapi_keeps_exact_schemas_header_and_step_up() -> None:
     document = _document()
     expected_requests = {
         ("delete", "/api/v1/profiles/{profile_id}"): "ProfileDeleteRequest",
         ("post", "/api/v1/profiles/{profile_id}/exports"): "ProfileExportRequest",
     }
 
     for (method, path), request_name in expected_requests.items():
         operation = document["paths"][path][method]
         request_schema = operation["requestBody"]["content"]["application/json"]["schema"]

## tests/integration/api/test_owner_app_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/api/test_owner_app_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
index 4eb7bc5..bc87a66 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/api/test_owner_app_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
@@ -22,20 +22,21 @@ from tuntun_core.api.identity_memory_dtos import (
     MemoryCountImpactView,
     MemoryFilter,
     MemoryListView,
     MemoryStorageImpactView,
     OpaqueAdminMemoryView,
 )
 from tuntun_core.api.lifecycle_dtos import (
     AuditEventSummaryView,
     AuditFilter,
     AuditListView,
+    BackupFilter,
     BackupListView,
 )
 from tuntun_core.api.middleware import OwnerApiBoundaryConfig
 from tuntun_core.api.operational_dtos import (
     OFFLINE_PROMPT_TEST_REGISTRY,
     REACHY_GESTURE_TEST_REGISTRY,
     AccessConfigView,
     OfflineCapabilityView,
     PrivacyView,
     ReachyView,
@@ -125,27 +126,27 @@ _ENTITY_READ_ROUTE_CASES = (
     (
         "enrollment",
         f"/api/v1/identity/enrollments/{_ENROLLMENT_ID}",
         "/api/v1/identity/enrollments/{enrollment_id}",
     ),
     (
         "memory",
         f"/api/v1/memories/{_MEMORY_HANDLE}",
         "/api/v1/memories/{memory_id}",
     ),
-    ("backups", "/api/v1/backups", "/api/v1/backups"),
 )
 _FILTERED_READ_ROUTE_CASES = (
     ("profiles", "/api/v1/profiles"),
     ("memories", "/api/v1/memories"),
     ("approvals", "/api/v1/approvals"),
     ("audit", "/api/v1/audit"),
+    ("backups", "/api/v1/backups"),
 )
 
 
 def _b64(raw: bytes) -> str:
     return base64.b64encode(raw).decode("ascii")
 
 
 class _Login:
     def __init__(self) -> None:
         self.option_calls = 0
@@ -387,22 +388,27 @@ class _Reads:
             count_impact=MemoryCountImpactView(
                 related_count_band="single",
                 pending_lifecycle_actions=0,
             ),
             consent_health=MemoryConsentHealthView(
                 state="current",
                 next_review_at=_NOW + timedelta(days=30),
             ),
         )
 
-    async def backups(self, context: OwnerRequestContext) -> BackupListView:
+    async def backups(
+        self,
+        context: OwnerRequestContext,
+        filters: BackupFilter,
+    ) -> BackupListView:
         self._record("backups", context)
+        self.arguments["backups"] = filters
         return BackupListView(items=(), next_cursor=None)
 
     async def profiles(
         self,
         context: OwnerRequestContext,
         filters: ProfileFilter,
     ) -> ProfileListView:
         self._record("profiles", context)
         self.arguments["profiles"] = filters
         return ProfileListView(profiles=(), next_cursor=None)
@@ -747,20 +753,21 @@ async def test_owner_filtered_read_routes_delegate_default_filter(
     assert response.status_code == 200
     assert response.headers["cache-control"] == "no-store"
     assert response.headers["dpop-nonce"] == _NEXT_NONCE
     assert name in reads.contexts
     filters = reads.arguments[name]
     expected_types = {
         "profiles": ProfileFilter,
         "memories": MemoryFilter,
         "approvals": ApprovalFilter,
         "audit": AuditFilter,
+        "backups": BackupFilter,
     }
     assert type(filters) is expected_types[name]
 
 
 @pytest.mark.asyncio
 @pytest.mark.parametrize(
     ("name", "path", "expected"),
     (
         (
             "profiles",
@@ -1152,20 +1159,21 @@ def test_owner_filtered_read_openapi_has_exact_query_authority() -> None:
         },
         "/api/v1/approvals": {"state", "kind", "risk", "limit", "cursor"},
         "/api/v1/audit": {
             "categories",
             "outcomes",
             "occurred_after",
             "occurred_before",
             "limit",
             "cursor",
         },
+        "/api/v1/backups": {"cursor"},
     }
 
     schema = app.openapi()
 
     for path, names in expected_names.items():
         operation = schema["paths"][path]["get"]
         assert "requestBody" not in operation
         parameters = operation["parameters"]
         assert {parameter["name"] for parameter in parameters} == names
         assert {parameter["in"] for parameter in parameters} == {"query"}

## packages/contracts/openapi/admin-v1.yaml

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/packages/contracts/openapi/admin-v1.yaml b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
index 691c892..df4e378 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/packages/contracts/openapi/admin-v1.yaml
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
@@ -1835,25 +1835,34 @@ paths:
                 $ref: '#/components/schemas/tuntun_core.api.dtos.OneTimeDownloadView'
         '428':
           description: Exact action-bound step-up is required
           content:
             application/json:
               schema:
                 $ref: '#/components/schemas/tuntun_core.api.dtos.StepUpRequiredView'
   /api/v1/backups:
     get:
       operationId: owner_get_backups
-      x-tuntun-request-dto: Empty
+      x-tuntun-request-dto: BackupFilter
       x-tuntun-response-dto: BackupListView
       security:
       - TuntunAuthorization: []
         TuntunDPoP: []
+      parameters:
+      - name: cursor
+        in: query
+        required: false
+        schema:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupFilter/$defs/OpaqueLifecycleCursor'
+          - type: 'null'
+          default: null
       responses:
         '200':
           description: BackupListView
           content:
             application/json:
               schema:
                 $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView'
     post:
       operationId: owner_post_backups
       x-tuntun-request-dto: BackupCreateRequest
@@ -21980,26 +21989,42 @@ components:
           - type: 'null'
           title: Step Up Grant Id
         scope:
           $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupCreateRequest/$defs/BackupCreateScope'
       required:
       - idempotency_key
       - step_up_grant_id
       - scope
       title: BackupCreateRequest
       type: object
+    tuntun_core.api.lifecycle_dtos.BackupFilter:
+      $defs:
+        OpaqueLifecycleCursor:
+          maxLength: 512
+          minLength: 16
+          pattern: ^curh_v1_[A-Za-z0-9_]+$
+          type: string
+      additionalProperties: false
+      properties:
+        cursor:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupFilter/$defs/OpaqueLifecycleCursor'
+          - type: 'null'
+          default: null
+      title: BackupFilter
+      type: object
     tuntun_core.api.lifecycle_dtos.BackupListView:
       $defs:
         BackupConfirmationLabel:
           maxLength: 128
           minLength: 8
-          pattern: ^backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}$
+          pattern: ^(?:backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}|post-deletion-[0-9a-f]{12}-[0-9a-f]{12})$
           type: string
         BackupIntegrityState:
           enum:
           - not_verified
           - verified
           - failed
           - unavailable
           type: string
         BackupLifecycleState:
           enum:
@@ -22012,43 +22037,49 @@ components:
           - restored
           - failed
           - expired
           type: string
         BackupSummaryView:
           additionalProperties: false
           properties:
             backup_handle:
               $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/OpaqueBackupHandle'
             confirmation_label:
-              $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/BackupConfirmationLabel'
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/BackupConfirmationLabel'
+              - type: 'null'
             state:
               $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/BackupLifecycleState'
             created_at:
               format: date-time
               title: Created At
               type: string
             completed_at:
               anyOf:
               - format: date-time
                 type: string
               - type: 'null'
               title: Completed At
             expires_at:
               anyOf:
               - format: date-time
                 type: string
               - type: 'null'
               title: Expires At
             size_band:
-              $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/LifecycleSizeBand'
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/LifecycleSizeBand'
+              - type: 'null'
             chunk_count_band:
-              $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/LifecycleCountBand'
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/LifecycleCountBand'
+              - type: 'null'
             integrity_state:
               $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/BackupIntegrityState'
             manifest_hash_hex:
               anyOf:
               - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/IntegrityHashHex'
               - type: 'null'
           required:
           - backup_handle
           - confirmation_label
           - state
@@ -22106,21 +22137,21 @@ components:
       required:
       - items
       - next_cursor
       title: BackupListView
       type: object
     tuntun_core.api.lifecycle_dtos.BackupRestoreRequest:
       $defs:
         BackupConfirmationLabel:
           maxLength: 128
           minLength: 8
-          pattern: ^backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}$
+          pattern: ^(?:backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}|post-deletion-[0-9a-f]{12}-[0-9a-f]{12})$
           type: string
       additionalProperties: false
       properties:
         idempotency_key:
           format: uuid
           title: Idempotency Key
           type: string
         step_up_grant_id:
           anyOf:
           - format: uuid
@@ -22133,21 +22164,21 @@ components:
       - idempotency_key
       - step_up_grant_id
       - exact_label
       title: BackupRestoreRequest
       type: object
     tuntun_core.api.lifecycle_dtos.BackupSummaryView:
       $defs:
         BackupConfirmationLabel:
           maxLength: 128
           minLength: 8
-          pattern: ^backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}$
+          pattern: ^(?:backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}|post-deletion-[0-9a-f]{12}-[0-9a-f]{12})$
           type: string
         BackupIntegrityState:
           enum:
           - not_verified
           - verified
           - failed
           - unavailable
           type: string
         BackupLifecycleState:
           enum:
@@ -22183,43 +22214,49 @@ components:
         OpaqueBackupHandle:
           maxLength: 128
           minLength: 16
           pattern: ^backh_v1_[A-Za-z0-9_]+$
           type: string
       additionalProperties: false
       properties:
         backup_handle:
           $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/OpaqueBackupHandle'
         confirmation_label:
-          $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/BackupConfirmationLabel'
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/BackupConfirmationLabel'
+          - type: 'null'
         state:
           $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/BackupLifecycleState'
         created_at:
           format: date-time
           title: Created At
           type: string
         completed_at:
           anyOf:
           - format: date-time
             type: string
           - type: 'null'
           title: Completed At
         expires_at:
           anyOf:
           - format: date-time
             type: string
           - type: 'null'
           title: Expires At
         size_band:
-          $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/LifecycleSizeBand'
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/LifecycleSizeBand'
+          - type: 'null'
         chunk_count_band:
-          $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/LifecycleCountBand'
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/LifecycleCountBand'
+          - type: 'null'
         integrity_state:
           $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/BackupIntegrityState'
         manifest_hash_hex:
           anyOf:
           - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/IntegrityHashHex'
           - type: 'null'
       required:
       - backup_handle
       - confirmation_label
       - state
@@ -22308,21 +22345,21 @@ components:
       required:
       - idempotency_key
       - step_up_grant_id
       title: BackupVerifyRequest
       type: object
     tuntun_core.api.lifecycle_dtos.BackupView:
       $defs:
         BackupConfirmationLabel:
           maxLength: 128
           minLength: 8
-          pattern: ^backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}$
+          pattern: ^(?:backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}|post-deletion-[0-9a-f]{12}-[0-9a-f]{12})$
           type: string
         BackupIntegrityState:
           enum:
           - not_verified
           - verified
           - failed
           - unavailable
           type: string
         BackupLifecycleState:
           enum:

## apps/admin/src/api/generated/admin-v1.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/api/generated/admin-v1.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
index b4a50ae..9bc1701 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/api/generated/admin-v1.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
@@ -12058,47 +12058,55 @@ export interface components {
              */
             idempotency_key: string;
             /** Step Up Grant Id */
             step_up_grant_id: string | null;
             scope: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupCreateRequest"]["$defs"]["BackupCreateScope"];
             $defs: {
                 /** @constant */
                 BackupCreateScope: "owner_private_data";
             };
         };
+        /** BackupFilter */
+        "tuntun_core.api.lifecycle_dtos.BackupFilter": {
+            /** @default null */
+            cursor: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupFilter"]["$defs"]["OpaqueLifecycleCursor"] | null;
+            $defs: {
+                OpaqueLifecycleCursor: string;
+            };
+        };
         /** BackupListView */
         "tuntun_core.api.lifecycle_dtos.BackupListView": {
             /** Items */
             items: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["BackupSummaryView"][];
             next_cursor: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["OpaqueLifecycleCursor"] | null;
             $defs: {
                 BackupConfirmationLabel: string;
                 /** @enum {string} */
                 BackupIntegrityState: "not_verified" | "verified" | "failed" | "unavailable";
                 /** @enum {string} */
                 BackupLifecycleState: "available" | "creating" | "verifying" | "verified" | "restore_pending" | "restore_running" | "restored" | "failed" | "expired";
                 /** BackupSummaryView */
                 BackupSummaryView: {
                     backup_handle: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["OpaqueBackupHandle"];
-                    confirmation_label: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["BackupConfirmationLabel"];
+                    confirmation_label: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["BackupConfirmationLabel"] | null;
                     state: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["BackupLifecycleState"];
                     /**
                      * Created At
                      * Format: date-time
                      */
                     created_at: string;
                     /** Completed At */
                     completed_at: string | null;
                     /** Expires At */
                     expires_at: string | null;
-                    size_band: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["LifecycleSizeBand"];
-                    chunk_count_band: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["LifecycleCountBand"];
+                    size_band: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["LifecycleSizeBand"] | null;
+                    chunk_count_band: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["LifecycleCountBand"] | null;
                     integrity_state: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["BackupIntegrityState"];
                     manifest_hash_hex: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["IntegrityHashHex"] | null;
                 };
                 IntegrityHashHex: string;
                 /** @enum {string} */
                 LifecycleCountBand: "none" | "single" | "few" | "many";
                 /** @enum {string} */
                 LifecycleSizeBand: "empty" | "small" | "medium" | "large";
                 OpaqueBackupHandle: string;
                 OpaqueLifecycleCursor: string;
@@ -12114,33 +12122,33 @@ export interface components {
             /** Step Up Grant Id */
             step_up_grant_id: string | null;
             exact_label: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupRestoreRequest"]["$defs"]["BackupConfirmationLabel"];
             $defs: {
                 BackupConfirmationLabel: string;
             };
         };
         /** BackupSummaryView */
         "tuntun_core.api.lifecycle_dtos.BackupSummaryView": {
             backup_handle: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["OpaqueBackupHandle"];
-            confirmation_label: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["BackupConfirmationLabel"];
+            confirmation_label: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["BackupConfirmationLabel"] | null;
             state: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["BackupLifecycleState"];
             /**
              * Created At
              * Format: date-time
              */
             created_at: string;
             /** Completed At */
             completed_at: string | null;
             /** Expires At */
             expires_at: string | null;
-            size_band: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["LifecycleSizeBand"];
-            chunk_count_band: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["LifecycleCountBand"];
+            size_band: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["LifecycleSizeBand"] | null;
+            chunk_count_band: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["LifecycleCountBand"] | null;
             integrity_state: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["BackupIntegrityState"];
             manifest_hash_hex: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["IntegrityHashHex"] | null;
             $defs: {
                 BackupConfirmationLabel: string;
                 /** @enum {string} */
                 BackupIntegrityState: "not_verified" | "verified" | "failed" | "unavailable";
                 /** @enum {string} */
                 BackupLifecycleState: "available" | "creating" | "verifying" | "verified" | "restore_pending" | "restore_running" | "restored" | "failed" | "expired";
                 IntegrityHashHex: string;
                 /** @enum {string} */
@@ -18315,21 +18323,23 @@ export interface operations {
                     [name: string]: unknown;
                 };
                 content: {
                     "application/json": components["schemas"]["tuntun_core.api.dtos.StepUpRequiredView"];
                 };
             };
         };
     };
     owner_get_backups: {
         parameters: {
-            query?: never;
+            query?: {
+                cursor?: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupFilter"]["$defs"]["OpaqueLifecycleCursor"] | null;
+            };
             header?: never;
             path?: never;
             cookie?: never;
         };
         requestBody?: never;
         responses: {
             /** @description BackupListView */
             200: {
                 headers: {
                     [name: string]: unknown;

## tests/contract/test_owner_backup_list_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/contract/test_owner_backup_list_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_backup_list_dtos.py
index e69de29..dcac080 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/contract/test_owner_backup_list_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_backup_list_dtos.py
@@ -0,0 +1,197 @@
+from __future__ import annotations
+
+import json
+from datetime import UTC, datetime, timedelta
+from uuid import UUID
+
+import pytest
+from pydantic import ValidationError
+from tuntun_core.api import lifecycle_dtos as dtos
+
+_NOW = datetime(2026, 9, 20, 8, 0, tzinfo=UTC)
+
+
+def _complete_summary(**overrides: object) -> dict[str, object]:
+    payload: dict[str, object] = {
+        "backup_handle": "backh_v1_0123456789abcdef",
+        "confirmation_label": "backup-Cafe_2026.09.20",
+        "state": "available",
+        "created_at": _NOW.isoformat().replace("+00:00", "Z"),
+        "completed_at": (_NOW + timedelta(minutes=1)).isoformat().replace("+00:00", "Z"),
+        "expires_at": None,
+        "size_band": "small",
+        "chunk_count_band": "few",
+        "integrity_state": "not_verified",
+        "manifest_hash_hex": None,
+    }
+    payload.update(overrides)
+    return payload
+
+
+def _incomplete_creating() -> dict[str, object]:
+    return _complete_summary(
+        confirmation_label=None,
+        state="creating",
+        completed_at=None,
+        size_band=None,
+        chunk_count_band=None,
+        integrity_state="unavailable",
+    )
+
+
+def _incomplete_failed() -> dict[str, object]:
+    return _complete_summary(
+        confirmation_label=None,
+        state="failed",
+        size_band=None,
+        chunk_count_band=None,
+        integrity_state="failed",
+    )
+
+
+def test_backup_filter_is_cursor_only_strict_and_defaultable() -> None:
+    backup_filter = dtos.BackupFilter
+
+    assert backup_filter() == backup_filter(cursor=None)
+    assert backup_filter(cursor="curh_v1_abcdefghijkl") == backup_filter.model_validate_json(
+        '{"cursor":"curh_v1_abcdefghijkl"}'
+    )
+    with pytest.raises(ValidationError):
+        backup_filter.model_validate({"limit": 100})
+
+
+@pytest.mark.parametrize("payload", (_incomplete_creating(), _incomplete_failed()))
+def test_backup_summary_accepts_explicit_all_null_incomplete_metadata(
+    payload: dict[str, object],
+) -> None:
+    summary = dtos.BackupSummaryView.model_validate_json(json.dumps(payload))
+
+    assert summary.confirmation_label is None
+    assert summary.size_band is None
+    assert summary.chunk_count_band is None
+    assert summary.manifest_hash_hex is None
+
+
+@pytest.mark.parametrize("field", ("confirmation_label", "size_band", "chunk_count_band"))
+def test_backup_summary_requires_nullable_metadata_keys(field: str) -> None:
+    payload = _incomplete_failed()
+    payload.pop(field)
+
+    with pytest.raises(ValidationError):
+        dtos.BackupSummaryView.model_validate_json(json.dumps(payload))
+
+
+@pytest.mark.parametrize("field", ("confirmation_label", "size_band", "chunk_count_band"))
+def test_backup_summary_rejects_mixed_null_metadata(field: str) -> None:
+    payload = _complete_summary(**{field: None})
+
+    with pytest.raises(ValidationError):
+        dtos.BackupSummaryView.model_validate_json(json.dumps(payload))
+
+
+@pytest.mark.parametrize(
+    "overrides",
+    (
+        {"state": "available", "integrity_state": "unavailable"},
+        {"state": "creating", "integrity_state": "not_verified"},
+        {"state": "failed", "integrity_state": "unavailable"},
+        {"state": "failed", "integrity_state": "failed", "manifest_hash_hex": "a" * 64},
+    ),
+)
+def test_backup_summary_rejects_null_metadata_outside_exact_incomplete_states(
+    overrides: dict[str, object],
+) -> None:
+    payload = {**_incomplete_failed(), **overrides}
+    if payload["state"] == "creating":
+        payload["completed_at"] = None
+
+    with pytest.raises(ValidationError):
+        dtos.BackupSummaryView.model_validate_json(json.dumps(payload))
+
+
+def test_backup_summary_keeps_complete_creating_compatibility() -> None:
+    payload = _complete_summary(state="creating", completed_at=None)
+
+    summary = dtos.BackupSummaryView.model_validate_json(json.dumps(payload))
+    detail = dtos.BackupView.model_validate_json(
+        json.dumps({**payload, "verified_at": None, "restore_available": False})
+    )
+
+    assert summary.confirmation_label == "backup-Cafe_2026.09.20"
+    assert detail.confirmation_label == summary.confirmation_label
+
+
+def test_backup_summary_allows_real_restore_running_without_verified_integrity() -> None:
+    summary = dtos.BackupSummaryView.model_validate_json(
+        json.dumps(_complete_summary(state="restore_running"))
+    )
+
+    assert summary.state == "restore_running"
+    assert summary.integrity_state == "not_verified"
+
+
+def test_backup_detail_keeps_nonnull_fields_and_original_restore_predicate() -> None:
+    incomplete_failed = _incomplete_failed()
+    with pytest.raises(ValidationError):
+        dtos.BackupView.model_validate_json(
+            json.dumps({**incomplete_failed, "verified_at": None, "restore_available": False})
+        )
+
+    with pytest.raises(ValidationError):
+        dtos.BackupView.model_validate_json(
+            json.dumps(
+                {
+                    **_complete_summary(state="restore_running"),
+                    "verified_at": None,
+                    "restore_available": True,
+                }
+            )
+        )
+
+    verified_running = _complete_summary(
+        state="restore_running",
+        integrity_state="verified",
+        manifest_hash_hex="a" * 64,
+    )
+    detail = dtos.BackupView.model_validate_json(
+        json.dumps(
+            {
+                **verified_running,
+                "verified_at": (_NOW + timedelta(minutes=2)).isoformat().replace("+00:00", "Z"),
+                "restore_available": True,
+            }
+        )
+    )
+    assert detail.restore_available is True
+
+
+def test_backup_labels_accept_exact_post_deletion_grammar_without_normalization() -> None:
+    post_deletion = "post-deletion-0123456789ab-cdef01234567"
+    summary = dtos.BackupSummaryView.model_validate_json(
+        json.dumps(_complete_summary(confirmation_label=post_deletion))
+    )
+    restore = dtos.BackupRestoreRequest.model_validate(
+        {
+            "idempotency_key": UUID(int=1),
+            "step_up_grant_id": None,
+            "exact_label": post_deletion,
+        }
+    )
+
+    assert summary.confirmation_label == post_deletion
+    assert restore.exact_label == post_deletion
+    assert (
+        dtos.BackupSummaryView.model_validate_json(
+            json.dumps(_complete_summary(confirmation_label="backup-Cafe_2026.09.20"))
+        ).confirmation_label
+        == "backup-Cafe_2026.09.20"
+    )
+    for invalid in (
+        "post-deletion-0123456789AB-cdef01234567",
+        "post-deletion-0123456789ab-cdef0123456",
+        "post-deletion-0123456789ab-cdef012345678",
+    ):
+        with pytest.raises(ValidationError):
+            dtos.BackupSummaryView.model_validate_json(
+                json.dumps(_complete_summary(confirmation_label=invalid))
+            )

## tests/integration/api/test_owner_backup_list_routes.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/api/test_owner_backup_list_routes.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_backup_list_routes.py
index e69de29..318b4a4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/api/test_owner_backup_list_routes.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_backup_list_routes.py
@@ -0,0 +1,136 @@
+from __future__ import annotations
+
+from dataclasses import replace
+from typing import cast
+
+import pytest
+from tuntun_core.api.lifecycle_dtos import BackupFilter, BackupListView, BackupSummaryView
+from tuntun_core.api.owner_app import create_owner_app
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.api.owner_reads import BackupListReader
+
+from tests.integration.api.test_owner_app_composition import (
+    _NOW,
+    _app_with_read_ports,
+    _dependencies,
+    _Login,
+    _owner_headers,
+    _read_ports,
+    _Reads,
+    _request,
+    _Sessions,
+)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "path",
+    (
+        "/api/v1/backups?unknown=private-query-sentinel",
+        "/api/v1/backups?limit=100",
+        "/api/v1/backups?cursor=curh_v1_abcdefghijkl&cursor=curh_v1_qrstuvwxyzab",
+    ),
+)
+async def test_backup_list_rejects_noncontract_queries_before_reader(path: str) -> None:
+    reads = _Reads()
+    app = _app_with_read_ports(_read_ports(reads))
+
+    response = await _request(app, "GET", path, headers=_owner_headers())
+
+    assert response.status_code == 422
+    assert response.headers["cache-control"] == "no-store"
+    assert "private-query-sentinel" not in response.text
+    assert "backups" not in reads.contexts
+
+
+@pytest.mark.asyncio
+async def test_backup_list_passes_exact_cursor_filter_to_reader() -> None:
+    reads = _Reads()
+    app = _app_with_read_ports(_read_ports(reads))
+    cursor = "curh_v1_abcdefghijkl"
+
+    response = await _request(
+        app,
+        "GET",
+        f"/api/v1/backups?cursor={cursor}",
+        headers=_owner_headers(),
+    )
+
+    assert response.status_code == 200
+    assert type(reads.arguments["backups"]) is BackupFilter
+    assert reads.arguments["backups"] == BackupFilter(cursor=cursor)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("failure_kind", ("result_subclass", "invalid_row", "row_subclass"))
+async def test_backup_list_rejects_nonexact_reader_results(failure_kind: str) -> None:
+    reads = _Reads()
+
+    class _BackupListSubclass(BackupListView):
+        pass
+
+    class _BackupSummarySubclass(BackupSummaryView):
+        pass
+
+    async def wrong_backups(
+        context: OwnerRequestContext,
+        filters: object,
+    ) -> BackupListView:
+        reads._record("backups", context)
+        reads.arguments["backups"] = filters
+        if failure_kind == "result_subclass":
+            return _BackupListSubclass(items=(), next_cursor=None)
+        if failure_kind == "invalid_row":
+            return BackupListView.model_construct(
+                items=({"private": "backup-row-sentinel"},),
+                next_cursor=None,
+            )
+        row = _BackupSummarySubclass(
+            backup_handle="backh_v1_0123456789abcdef",
+            confirmation_label="backup-2026-09-20",
+            state="available",
+            created_at=_NOW,
+            completed_at=_NOW,
+            expires_at=None,
+            size_band="small",
+            chunk_count_band="few",
+            integrity_state="not_verified",
+            manifest_hash_hex=None,
+        )
+        return BackupListView(items=(row,), next_cursor=None)
+
+    ports = replace(
+        _read_ports(reads),
+        backup_list_reader=cast(BackupListReader, wrong_backups),
+    )
+    response = await _request(
+        _app_with_read_ports(ports),
+        "GET",
+        "/api/v1/backups",
+        headers=_owner_headers(),
+    )
+
+    assert response.status_code == 503
+    assert response.headers["cache-control"] == "no-store"
+    assert "backup-row-sentinel" not in response.text
+
+
+@pytest.mark.asyncio
+async def test_backup_list_revalidates_authority_after_reader_await() -> None:
+    login = _Login()
+    sessions = _Sessions()
+    sessions.reject_current_principal_after = 2
+    reads = _Reads()
+    app = create_owner_app(_dependencies(login=login, sessions=sessions, reads=_read_ports(reads)))
+
+    response = await _request(
+        app,
+        "GET",
+        "/api/v1/backups",
+        headers=_owner_headers(),
+    )
+
+    assert "backups" in reads.contexts
+    assert sessions.current_principal_calls == 2
+    assert response.status_code == 401
+    assert response.headers["cache-control"] == "no-store"

## apps/core/migrations/versions/0018_owner_backup_page_index.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/migrations/versions/0018_owner_backup_page_index.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/migrations/versions/0018_owner_backup_page_index.py
index e69de29..9b2db5c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/migrations/versions/0018_owner_backup_page_index.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/migrations/versions/0018_owner_backup_page_index.py
@@ -0,0 +1,22 @@
+from __future__ import annotations
+
+from alembic import op
+
+revision = "0018_owner_backup_page_index"
+down_revision = "0017_failed_backup_creation"
+branch_labels = None
+depends_on = None
+
+
+def upgrade() -> None:
+    op.execute(
+        "CREATE INDEX managed_backups_household_created_id "
+        "ON managed_backups (household_id, created_at DESC, backup_id DESC)"
+    )
+
+
+def downgrade() -> None:
+    op.drop_index(
+        "managed_backups_household_created_id",
+        table_name="managed_backups",
+    )

## tests/integration/storage/test_owner_backup_page_index.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_owner_backup_page_index.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_backup_page_index.py
index e69de29..1b4190c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_owner_backup_page_index.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_backup_page_index.py
@@ -0,0 +1,253 @@
+from __future__ import annotations
+
+import os
+from pathlib import Path
+
+from alembic import command
+from alembic.config import Config
+from sqlcipher3 import dbapi2 as sqlcipher3  # type: ignore[import-untyped]
+from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
+
+KEY = bytes(range(32))
+OLD_REVISION = "0017_failed_backup_creation"
+NEW_REVISION = "0018_owner_backup_page_index"
+INDEX_NAME = "managed_backups_household_created_id"
+HOUSEHOLD_ID = "00000000-0000-0000-0000-000000000101"
+
+_INSERT_BACKUP = """INSERT INTO managed_backups
+    (backup_id,household_id,proposal_id,create_idempotency_key,recipient_key_id,path,
+     confirmation_label,manifest_json,manifest_sha256,archive_id,state,integrity_state,
+     created_at,completed_at,verified_at,content_indexed_at,restore_run_id,
+     restore_started_at,restored_at,last_error)
+    VALUES
+    (:backup_id,:household_id,:proposal_id,:create_idempotency_key,:recipient_key_id,:path,
+     :confirmation_label,:manifest_json,:manifest_sha256,:archive_id,:state,:integrity_state,
+     :created_at,:completed_at,:verified_at,:content_indexed_at,:restore_run_id,
+     :restore_started_at,:restored_at,:last_error)"""
+
+_FIRST_PAGE_QUERY = """SELECT backup_id, confirmation_label, state, integrity_state,
+    created_at, completed_at, manifest_json, manifest_sha256, archive_id
+    FROM managed_backups
+    WHERE household_id=?
+    ORDER BY created_at DESC, backup_id DESC
+    LIMIT 101"""
+
+_CURSOR_PAGE_QUERY = """SELECT backup_id, confirmation_label, state, integrity_state,
+    created_at, completed_at, manifest_json, manifest_sha256, archive_id
+    FROM managed_backups
+    WHERE household_id=? AND (created_at, backup_id) < (?, ?)
+    ORDER BY created_at DESC, backup_id DESC
+    LIMIT 101"""
+
+
+def _private_path(tmp_path: Path, name: str) -> Path:
+    root = Path(os.path.realpath(tmp_path)) / "private"
+    root.mkdir(mode=0o700, exist_ok=True)
+    root.chmod(0o700)
+    return root / name
+
+
+def _config(path: Path) -> Config:
+    config = Config("apps/core/alembic.ini")
+    config.attributes["sqlcipher_path"] = path
+    config.attributes["sqlcipher_key"] = KEY
+    return config
+
+
+def _backup_row(number: int, **overrides: object) -> dict[str, object]:
+    suffix = f"{number:012d}"
+    row: dict[str, object] = {
+        "backup_id": f"00000000-0000-0000-0000-{suffix}",
+        "household_id": HOUSEHOLD_ID,
+        "proposal_id": f"10000000-0000-0000-0000-{suffix}",
+        "create_idempotency_key": f"20000000-0000-0000-0000-{suffix}",
+        "recipient_key_id": "synthetic-recipient-v1",
+        "path": f"/synthetic/backup-{number}.tuntun",
+        "confirmation_label": "synthetic-complete",
+        "manifest_json": "{}",
+        "manifest_sha256": "a" * 64,
+        "archive_id": f"{number:032x}",
+        "state": "available",
+        "integrity_state": "not_verified",
+        "created_at": f"2026-09-20T01:02:{number:02d}.000004Z",
+        "completed_at": "2026-09-20T02:02:03.000004Z",
+        "verified_at": None,
+        "content_indexed_at": None,
+        "restore_run_id": None,
+        "restore_started_at": None,
+        "restored_at": None,
+        "last_error": None,
+    }
+    row.update(overrides)
+    return row
+
+
+def _incomplete_failed_row(number: int) -> dict[str, object]:
+    return _backup_row(
+        number,
+        confirmation_label=None,
+        manifest_json=None,
+        manifest_sha256=None,
+        archive_id=None,
+        state="failed",
+        integrity_state="failed",
+        completed_at="2026-09-20T02:02:03.000004Z",
+        last_error="synthetic creation failure",
+    )
+
+
+def _table_schema(db: sqlcipher3.Connection, table: str) -> str:
+    value = db.execute(
+        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)
+    ).fetchone()[0]
+    assert isinstance(value, str)
+    return value
+
+
+def _foreign_keys(db: sqlcipher3.Connection, table: str) -> list[tuple[object, ...]]:
+    return db.execute(f"PRAGMA foreign_key_list('{table}')").fetchall()
+
+
+def _index_sql(db: sqlcipher3.Connection) -> str | None:
+    row = db.execute(
+        "SELECT sql FROM sqlite_master WHERE type='index' AND name=?", (INDEX_NAME,)
+    ).fetchone()
+    return None if row is None else str(row[0])
+
+
+def _assert_page_plan_uses_composite_index(
+    db: sqlcipher3.Connection,
+    query: str,
+    parameters: tuple[str, ...],
+) -> None:
+    plan = db.execute("EXPLAIN QUERY PLAN " + query, parameters).fetchall()
+    plan_details = [str(row[3]) for row in plan]
+    assert any(
+        detail.startswith(f"SEARCH managed_backups USING INDEX {INDEX_NAME} ")
+        for detail in plan_details
+    )
+    assert not any("TEMP B-TREE" in detail for detail in plan_details)
+
+
+def _assert_integrity(db: sqlcipher3.Connection) -> None:
+    assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
+    assert db.execute("PRAGMA foreign_key_check").fetchall() == []
+
+
+def test_upgrade_adds_composite_index_without_changing_rows_schema_or_foreign_keys(
+    tmp_path: Path,
+) -> None:
+    path = _private_path(tmp_path, "owner-backup-page-index-upgrade.db")
+    config = _config(path)
+    command.upgrade(config, OLD_REVISION)
+    available = _backup_row(1)
+    incomplete_failed = _incomplete_failed_row(2)
+    db = open_sqlcipher(path, KEY)
+    try:
+        db.execute(_INSERT_BACKUP, available)
+        db.execute(_INSERT_BACKUP, incomplete_failed)
+        db.execute(
+            "INSERT INTO managed_backup_profile_index "
+            "(backup_id,profile_id,evidence_sha256,indexed_at) VALUES(?,?,?,?)",
+            (
+                available["backup_id"],
+                "30000000-0000-0000-0000-000000000001",
+                "b" * 64,
+                "2026-09-20T03:02:03.000004Z",
+            ),
+        )
+        db.commit()
+        rows_before = db.execute("SELECT * FROM managed_backups ORDER BY backup_id").fetchall()
+        children_before = db.execute(
+            "SELECT * FROM managed_backup_profile_index ORDER BY backup_id,profile_id"
+        ).fetchall()
+        schemas_before = {
+            table: _table_schema(db, table)
+            for table in ("managed_backups", "managed_backup_profile_index")
+        }
+        foreign_keys_before = _foreign_keys(db, "managed_backup_profile_index")
+        assert _index_sql(db) is None
+    finally:
+        db.close()
+
+    command.upgrade(config, NEW_REVISION)
+    db = open_sqlcipher(path, KEY)
+    try:
+        assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [(NEW_REVISION,)]
+        assert db.execute("SELECT * FROM managed_backups ORDER BY backup_id").fetchall() == (
+            rows_before
+        )
+        assert (
+            db.execute(
+                "SELECT * FROM managed_backup_profile_index ORDER BY backup_id,profile_id"
+            ).fetchall()
+            == children_before
+        )
+        assert {
+            table: _table_schema(db, table)
+            for table in ("managed_backups", "managed_backup_profile_index")
+        } == schemas_before
+        assert _foreign_keys(db, "managed_backup_profile_index") == foreign_keys_before
+        assert _index_sql(db) == (
+            "CREATE INDEX managed_backups_household_created_id "
+            "ON managed_backups (household_id, created_at DESC, backup_id DESC)"
+        )
+        _assert_page_plan_uses_composite_index(db, _FIRST_PAGE_QUERY, (HOUSEHOLD_ID,))
+        _assert_page_plan_uses_composite_index(
+            db,
+            _CURSOR_PAGE_QUERY,
+            (
+                HOUSEHOLD_ID,
+                str(available["created_at"]),
+                str(available["backup_id"]),
+            ),
+        )
+        _assert_integrity(db)
+    finally:
+        db.close()
+
+
+def test_downgrade_and_reupgrade_only_remove_and_restore_page_index(
+    tmp_path: Path,
+) -> None:
+    path = _private_path(tmp_path, "owner-backup-page-index-roundtrip.db")
+    config = _config(path)
+    command.upgrade(config, NEW_REVISION)
+    db = open_sqlcipher(path, KEY)
+    try:
+        db.execute(_INSERT_BACKUP, _backup_row(3))
+        db.execute(_INSERT_BACKUP, _incomplete_failed_row(4))
+        db.commit()
+        rows_before = db.execute("SELECT * FROM managed_backups ORDER BY backup_id").fetchall()
+        schema_before = _table_schema(db, "managed_backups")
+        foreign_keys_before = _foreign_keys(db, "managed_backup_profile_index")
+        assert _index_sql(db) is not None
+    finally:
+        db.close()
+
+    command.downgrade(config, OLD_REVISION)
+    db = open_sqlcipher(path, KEY)
+    try:
+        assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [(OLD_REVISION,)]
+        assert _index_sql(db) is None
+        assert db.execute("SELECT * FROM managed_backups ORDER BY backup_id").fetchall() == (
+            rows_before
+        )
+        assert _table_schema(db, "managed_backups") == schema_before
+        assert _foreign_keys(db, "managed_backup_profile_index") == foreign_keys_before
+        _assert_integrity(db)
+    finally:
+        db.close()
+
+    command.upgrade(config, NEW_REVISION)
+    db = open_sqlcipher(path, KEY)
+    try:
+        assert _index_sql(db) is not None
+        assert db.execute("SELECT * FROM managed_backups ORDER BY backup_id").fetchall() == (
+            rows_before
+        )
+        assert _table_schema(db, "managed_backups") == schema_before
+        assert _foreign_keys(db, "managed_backup_profile_index") == foreign_keys_before
+        _assert_integrity(db)
+    finally:
+        db.close()

## apps/core/pyproject.toml

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/pyproject.toml b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/pyproject.toml
index 1785124..f9f2751 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/pyproject.toml
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/pyproject.toml
@@ -65,13 +65,14 @@ path = "hatch_build.py"
 "migrations/versions/0008_prepared_mutations.py" = "tuntun_core/_migration_assets/migrations/versions/0008_prepared_mutations.py"
 "migrations/versions/0009_lifecycle_action_results.py" = "tuntun_core/_migration_assets/migrations/versions/0009_lifecycle_action_results.py"
 "migrations/versions/0010_production_webauthn.py" = "tuntun_core/_migration_assets/migrations/versions/0010_production_webauthn.py"
 "migrations/versions/0011_local_presence_recovery.py" = "tuntun_core/_migration_assets/migrations/versions/0011_local_presence_recovery.py"
 "migrations/versions/0012_managed_backups.py" = "tuntun_core/_migration_assets/migrations/versions/0012_managed_backups.py"
 "migrations/versions/0013_restore_webauthn_challenge_compat.py" = "tuntun_core/_migration_assets/migrations/versions/0013_restore_webauthn_challenge_compat.py"
 "migrations/versions/0014_argon2id_human_credentials.py" = "tuntun_core/_migration_assets/migrations/versions/0014_argon2id_human_credentials.py"
 "migrations/versions/0015_owner_action_sessions.py" = "tuntun_core/_migration_assets/migrations/versions/0015_owner_action_sessions.py"
 "migrations/versions/0016_private_beta_child_trial_consent.py" = "tuntun_core/_migration_assets/migrations/versions/0016_private_beta_child_trial_consent.py"
 "migrations/versions/0017_failed_backup_creation.py" = "tuntun_core/_migration_assets/migrations/versions/0017_failed_backup_creation.py"
+"migrations/versions/0018_owner_backup_page_index.py" = "tuntun_core/_migration_assets/migrations/versions/0018_owner_backup_page_index.py"
 "src/tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c" = "tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c"
 "src/tuntun_core/_preflight_artifacts/native/preflight-spawn/preflight_spawn.c" = "tuntun_core/_preflight_artifacts/native/preflight-spawn/preflight_spawn.c"
 "src/tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json" = "tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json"

## Makefile

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/Makefile b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/Makefile
index f230b37..d869bb4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/Makefile
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/Makefile
@@ -90,14 +90,14 @@ core-wheel-smoke:
 	export UV_CACHE_DIR="$$smoke/uv-cache"; \
 	uv build --package tuntun-contracts --wheel --out-dir "$$smoke/dist"; \
 	uv build --package tuntun-privacy-atomic --wheel --out-dir "$$smoke/dist"; \
 	uv build --package tuntun-core --out-dir "$$smoke/dist"; \
 	set -- "$$smoke"/dist/tuntun_core-*.whl; \
 	[ "$$#" -eq 1 ] && [ -f "$$1" ]; \
 	core_wheel="$$1"; \
 	uv venv --python 3.12 "$$smoke/venv"; \
 	uv pip install --resolution highest --find-links "$$smoke/dist" --python "$$smoke/venv/bin/python" "$$core_wheel"; \
 	mkdir -m 700 "$$smoke/private-db"; \
-	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import importlib.util as u, json, os; from importlib.metadata import requires, version; from pathlib import Path; from uuid import UUID; assert u.find_spec("tuntun_testing") is None; from typer.testing import CliRunner; from tuntun_core.cli.main import app; import tuntun_core.cli.commands.simulate; from tuntun_core.adapters.sqlcipher import migrations as migration_module; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; from tuntun_core.adapters.sqlcipher.crypto import RecordCipher, RecordContext; assert "tuntun-contracts==0.1.0-beta.1" in (requires("tuntun-core") or []); assert version("tuntun-contracts") == "0.1.0b1"; config_path = migration_module._migration_config_path(); assert "_migration_assets" in config_path.parts; assert (config_path.parent / "migrations" / "versions" / "0003_biometric_template_enrollment_binding.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0004_authentication.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0005_memory.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0006_timers.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0007_privacy_post_response_jobs.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0008_prepared_mutations.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0009_lifecycle_action_results.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0010_production_webauthn.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0011_local_presence_recovery.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0012_managed_backups.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0013_restore_webauthn_challenge_compat.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0014_argon2id_human_credentials.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0015_owner_action_sessions.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0016_private_beta_child_trial_consent.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0017_failed_backup_creation.py").is_file(); key = bytes(range(32)); db_path = Path(os.environ["TUNTUN_CORE_WHEEL_DB"]); migration_module.upgrade_encrypted(db_path, key, None); db = open_sqlcipher(db_path, key); assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("0017_failed_backup_creation",)]; consent_schema = db.execute("SELECT sql FROM sqlite_master WHERE type=? AND name=?", ("table", "consent_receipts")).fetchone()[0]; assert "private_beta_child_trial" in consent_schema; assert "guardian_generation IS NOT NULL" in consent_schema; enrollment_columns = {row[1] for row in db.execute("PRAGMA table_info(enrollment_sessions)")}; template_columns = {row[1] for row in db.execute("PRAGMA table_info(biometric_templates)")}; memory_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_records)")}; proposal_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_proposals)")}; timer_columns = {row[1] for row in db.execute("PRAGMA table_info(timers)")}; privacy_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "privacy_post_response_%"))}; prepared_columns = {row[1] for row in db.execute("PRAGMA table_info(prepared_mutations)")}; lan_session_fk = {(row[2], row[3], row[4]) for row in db.execute("PRAGMA foreign_key_list(lan_admin_sessions)")}; lifecycle_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=?", ("table",))}; managed_backup_columns = {row[1] for row in db.execute("PRAGMA table_info(managed_backups)")}; assert "synthetic_template_id" in enrollment_columns; assert "enrollment_session_id" in template_columns; assert "content_json" in memory_columns; assert "confidence_micros" in proposal_columns; assert {"state", "claim_id", "announcement_receipt_id"} <= timer_columns; assert {"privacy_post_response_jobs", "privacy_post_response_component_jobs"} <= privacy_tables; assert {"admin_session_id", "owner_generation", "intent_commitment_hmac"} <= prepared_columns; assert ("admin_sessions", "admin_session_id", "id") in lan_session_fk; assert "lifecycle_action_results" in lifecycle_tables; assert "webauthn_credentials" in lifecycle_tables; assert "local_presence_receipts" in lifecycle_tables; assert "managed_backups" in lifecycle_tables; assert "managed_backup_profile_index" in lifecycle_tables; assert "backup_recovery_recipients" in lifecycle_tables; assert "content_indexed_at" in managed_backup_columns; db.close(); context = RecordContext(household_id=UUID(int=1), table="biometric_templates", row_id=UUID(int=2), purpose="voice-template", schema_version="1.0"); cipher = RecordCipher(bytes(range(32))); encrypted = cipher.encrypt(b"isolated-wheel-record-sentinel", context); assert cipher.decrypt(encrypted, context) == b"isolated-wheel-record-sentinel"; result = CliRunner().invoke(app, ["version"]); assert result.exit_code == 0 and result.stdout == "0.1.0-beta.1\n"; missing = CliRunner().invoke(app, ["simulate", "--scenario", "missing.yaml"]); assert missing.exit_code == 2 and missing.stdout == "" and missing.stderr == "simulation-extra-required\n"; models = CliRunner().invoke(app, ["models", "list"]); assert models.exit_code == 0; model_payload = json.loads(models.stdout); assert [entry["id"] for entry in model_payload] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
+	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import importlib.util as u, json, os; from importlib.metadata import requires, version; from pathlib import Path; from uuid import UUID; assert u.find_spec("tuntun_testing") is None; from typer.testing import CliRunner; from tuntun_core.cli.main import app; import tuntun_core.cli.commands.simulate; from tuntun_core.adapters.sqlcipher import migrations as migration_module; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; from tuntun_core.adapters.sqlcipher.crypto import RecordCipher, RecordContext; assert "tuntun-contracts==0.1.0-beta.1" in (requires("tuntun-core") or []); assert version("tuntun-contracts") == "0.1.0b1"; config_path = migration_module._migration_config_path(); assert "_migration_assets" in config_path.parts; assert (config_path.parent / "migrations" / "versions" / "0003_biometric_template_enrollment_binding.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0004_authentication.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0005_memory.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0006_timers.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0007_privacy_post_response_jobs.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0008_prepared_mutations.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0009_lifecycle_action_results.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0010_production_webauthn.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0011_local_presence_recovery.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0012_managed_backups.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0013_restore_webauthn_challenge_compat.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0014_argon2id_human_credentials.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0015_owner_action_sessions.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0016_private_beta_child_trial_consent.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0017_failed_backup_creation.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0018_owner_backup_page_index.py").is_file(); key = bytes(range(32)); db_path = Path(os.environ["TUNTUN_CORE_WHEEL_DB"]); migration_module.upgrade_encrypted(db_path, key, None); db = open_sqlcipher(db_path, key); assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("0018_owner_backup_page_index",)]; consent_schema = db.execute("SELECT sql FROM sqlite_master WHERE type=? AND name=?", ("table", "consent_receipts")).fetchone()[0]; assert "private_beta_child_trial" in consent_schema; assert "guardian_generation IS NOT NULL" in consent_schema; enrollment_columns = {row[1] for row in db.execute("PRAGMA table_info(enrollment_sessions)")}; template_columns = {row[1] for row in db.execute("PRAGMA table_info(biometric_templates)")}; memory_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_records)")}; proposal_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_proposals)")}; timer_columns = {row[1] for row in db.execute("PRAGMA table_info(timers)")}; privacy_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "privacy_post_response_%"))}; prepared_columns = {row[1] for row in db.execute("PRAGMA table_info(prepared_mutations)")}; lan_session_fk = {(row[2], row[3], row[4]) for row in db.execute("PRAGMA foreign_key_list(lan_admin_sessions)")}; lifecycle_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=?", ("table",))}; managed_backup_columns = {row[1] for row in db.execute("PRAGMA table_info(managed_backups)")}; assert "synthetic_template_id" in enrollment_columns; assert "enrollment_session_id" in template_columns; assert "content_json" in memory_columns; assert "confidence_micros" in proposal_columns; assert {"state", "claim_id", "announcement_receipt_id"} <= timer_columns; assert {"privacy_post_response_jobs", "privacy_post_response_component_jobs"} <= privacy_tables; assert {"admin_session_id", "owner_generation", "intent_commitment_hmac"} <= prepared_columns; assert ("admin_sessions", "admin_session_id", "id") in lan_session_fk; assert "lifecycle_action_results" in lifecycle_tables; assert "webauthn_credentials" in lifecycle_tables; assert "local_presence_receipts" in lifecycle_tables; assert "managed_backups" in lifecycle_tables; assert "managed_backup_profile_index" in lifecycle_tables; assert "backup_recovery_recipients" in lifecycle_tables; assert "content_indexed_at" in managed_backup_columns; db.close(); context = RecordContext(household_id=UUID(int=1), table="biometric_templates", row_id=UUID(int=2), purpose="voice-template", schema_version="1.0"); cipher = RecordCipher(bytes(range(32))); encrypted = cipher.encrypt(b"isolated-wheel-record-sentinel", context); assert cipher.decrypt(encrypted, context) == b"isolated-wheel-record-sentinel"; result = CliRunner().invoke(app, ["version"]); assert result.exit_code == 0 and result.stdout == "0.1.0-beta.1\n"; missing = CliRunner().invoke(app, ["simulate", "--scenario", "missing.yaml"]); assert missing.exit_code == 2 and missing.stdout == "" and missing.stderr == "simulation-extra-required\n"; models = CliRunner().invoke(app, ["models", "list"]); assert models.exit_code == 0; model_payload = json.loads(models.stdout); assert [entry["id"] for entry in model_payload] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
 	env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'from datetime import UTC, datetime; from importlib.resources import files as resource_files; from tuntun_core.resources.live_cloud_bundle import load_packaged_live_cloud_poc_resource_bundle; from tuntun_core.services.policy.action_registry import ActionRegistry; policy = resource_files("tuntun_core").joinpath("_policy_assets/default.yaml"); assert policy.is_file(); assert ActionRegistry.default().version == "phase1-v1"; bundle = load_packaged_live_cloud_poc_resource_bundle(); bundle.require_current(datetime(2026, 9, 9, tzinfo=UTC)); assert bundle.resource_sha256("provider-defaults") != "0" * 64; assert bundle.provider_defaults_path.is_file(); assert bundle.resource_sha256("offline-prompt-timer-due") != "0" * 64; assert bundle.offline_prompt_manifest.ids == ("confirm", "unavailable", "timer_due"); assert bundle.offline_prompt_manifest_path.is_file(); assert [row.model for row in bundle.price_catalog.prices] == ["gpt-5.6-sol", "gpt-transcribe", "tts-1"]; assert [entry.model_id for entry in bundle.model_registry.models] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
 	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import os; from pathlib import Path; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; key = bytes(range(32)); db = open_sqlcipher(Path(os.environ["TUNTUN_CORE_WHEEL_DB"]), key); tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "action_%"))}; assert {"action_proposals", "action_execution_claims", "action_receipts"} <= tables; db.close()'
 check: lint typecheck test test-security test-contract web-test web-build verify-private-data scenario-typecheck scenario-check privacy-atomic-wheel-smoke core-wheel-smoke

## tests/unit/test_package_smoke.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/test_package_smoke.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/test_package_smoke.py
index aab6025..f09bae1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/test_package_smoke.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/test_package_smoke.py
@@ -51,23 +51,31 @@ def test_core_wheel_smoke_assertions_track_packaged_migration_head() -> None:
         '"0016_private_beta_child_trial_consent.py").is_file()'
     ) in makefile
     assert (
         force_include["migrations/versions/0017_failed_backup_creation.py"]
         == "tuntun_core/_migration_assets/migrations/versions/0017_failed_backup_creation.py"
     )
     assert (
         'assert (config_path.parent / "migrations" / "versions" / '
         '"0017_failed_backup_creation.py").is_file()'
     ) in makefile
+    assert (
+        force_include["migrations/versions/0018_owner_backup_page_index.py"]
+        == "tuntun_core/_migration_assets/migrations/versions/0018_owner_backup_page_index.py"
+    )
+    assert (
+        'assert (config_path.parent / "migrations" / "versions" / '
+        '"0018_owner_backup_page_index.py").is_file()'
+    ) in makefile
     assert (
         'assert db.execute("SELECT version_num FROM alembic_version").fetchall() '
-        '== [("0017_failed_backup_creation",)]'
+        '== [("0018_owner_backup_page_index",)]'
     ) in makefile
     assert "private_beta_child_trial" in makefile
     assert "guardian_generation IS NOT NULL" in makefile
     assert '"webauthn_credentials" in lifecycle_tables' in makefile
 
 
 def test_core_wheel_smoke_assertions_track_live_cloud_resource_bundle() -> None:
     makefile = (_ROOT / "Makefile").read_text()
 
     assert "load_packaged_live_cloud_poc_resource_bundle" in makefile

## tests/integration/storage/test_migrations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_migrations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_migrations.py
index 928b637..3e902be 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_migrations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_migrations.py
@@ -263,27 +263,30 @@ def _private_path(tmp_path: Path, name: str) -> Path:
     return root / name
 
 
 def _config(path: Path, key: bytes = KEY) -> Config:
     config = Config("apps/core/alembic.ini")
     config.attributes["sqlcipher_path"] = path
     config.attributes["sqlcipher_key"] = key
     return config
 
 
-def test_release_migration_graph_has_single_failed_backup_creation_head(
+def test_release_migration_graph_has_single_owner_backup_page_index_head(
     tmp_path: Path,
 ) -> None:
     config = _config(_private_path(tmp_path, "single-head.db"))
     script = ScriptDirectory.from_config(config)
 
-    assert script.get_heads() == ["0017_failed_backup_creation"]
+    assert script.get_heads() == ["0018_owner_backup_page_index"]
+    assert script.get_revision("0018_owner_backup_page_index").down_revision == (
+        "0017_failed_backup_creation"
+    )
     assert script.get_revision("0017_failed_backup_creation").down_revision == (
         "0016_private_beta_child_trial_consent"
     )
     assert script.get_revision("0016_private_beta_child_trial_consent").down_revision == (
         "0015_owner_action_sessions"
     )
     assert script.get_revision("0015_owner_action_sessions").down_revision == (
         "0014_argon2id_human_credentials"
     )
     assert script.get_revision("0014_argon2id_human_credentials").down_revision == (
@@ -362,21 +365,21 @@ def test_upgrade_from_old_0010_rebuilds_webauthn_challenge_restore_checks(
             _insert_restore_webauthn_challenge(
                 db,
                 challenge_id=_owner_auth_uuid(9703),
                 purpose="restore_admin",
             )
         assert db.execute(
             "SELECT purpose FROM webauthn_challenges WHERE id=?",
             (_owner_auth_uuid(9702),),
         ).fetchone() == ("restore",)
         assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-            ("0017_failed_backup_creation",)
+            ("0018_owner_backup_page_index",)
         ]
     finally:
         db.close()
 
 
 def test_0014_argon2id_migration_preserves_legacy_verifier_rows(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "argon2-legacy-preserve.db")
     config = _config(path)
@@ -394,21 +397,21 @@ def test_0014_argon2id_migration_preserves_legacy_verifier_rows(
             digest=b"d" * 32,
         )
     finally:
         db.close()
 
     command.upgrade(config, "head")
 
     db = open_sqlcipher(path, KEY)
     try:
         assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-            ("0017_failed_backup_creation",)
+            ("0018_owner_backup_page_index",)
         ]
         assert db.execute(
             "SELECT verifier_scheme,verifier_salt,verifier_hmac FROM auth_credentials WHERE id=?",
             (credential_id,),
         ).fetchone() == ("scrypt-sha256-v1", b"s" * 16, b"d" * 32)
     finally:
         db.close()
 
     command.downgrade(config, "0013_restore_webauthn_challenge_compat")
 
@@ -445,21 +448,21 @@ def test_0014_argon2id_downgrade_refuses_new_verifiers_fail_closed(
         )
     finally:
         db.close()
 
     with pytest.raises(RuntimeError, match="argon2id verifier downgrade refused"):
         command.downgrade(config, "0013_restore_webauthn_challenge_compat")
 
     db = open_sqlcipher(path, KEY)
     try:
         assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-            ("0017_failed_backup_creation",)
+            ("0018_owner_backup_page_index",)
         ]
         assert db.execute(
             "SELECT verifier_scheme FROM auth_credentials WHERE id=?",
             (credential_id,),
         ).fetchone() == ("argon2id-v1$m=65536,t=3,p=1",)
     finally:
         db.close()
 
 
 def test_0014_argon2id_migration_rejects_legacy_factor_scheme_mismatch_before_rewrite(
@@ -1740,43 +1743,43 @@ def test_foundation_upgrade_downgrade_upgrade(tmp_path: Path) -> None:
 
 def test_lifecycle_migration_state_verifier_accepts_exact_main_head_and_absent_search(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-state.db")
     command.upgrade(_config(path), "head")
 
     assert storage_commands._verify_installed_migration_state(
         path,
         KEY,
-        "0017_failed_backup_creation",
+        "0018_owner_backup_page_index",
     ) == {
-        "database_head": "0017_failed_backup_creation",
+        "database_head": "0018_owner_backup_page_index",
         "search_feature": "absent",
     }
 
 
 def test_lifecycle_migration_state_verifier_rejects_arbitrary_main_head(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-main-drift.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute("DELETE FROM alembic_version")
     db.execute("INSERT INTO alembic_version (version_num) VALUES (?)", ("9999_backdoor",))
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0017_failed_backup_creation",
+            "0018_owner_backup_page_index",
         )
 
 
 def test_lifecycle_migration_state_verifier_rejects_arbitrary_search_namespace(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-drift.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute(
@@ -1786,39 +1789,39 @@ def test_lifecycle_migration_state_verifier_rejects_arbitrary_search_namespace(
         "INSERT INTO alembic_version_experimental_search (version_num) VALUES (?)",
         ("search_9999_backdoor",),
     )
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0017_failed_backup_creation",
+            "0018_owner_backup_page_index",
         )
 
 
 def test_lifecycle_migration_state_verifier_rejects_search_tables_without_namespace(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-table-without-namespace.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0017_failed_backup_creation",
+            "0018_owner_backup_page_index",
         )
 
 
 def test_lifecycle_migration_state_verifier_accepts_exact_search_namespace(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-exact.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute(
@@ -1829,23 +1832,23 @@ def test_lifecycle_migration_state_verifier_accepts_exact_search_namespace(
         ("search_0001_experimental_search",),
     )
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.execute("CREATE TABLE experimental_search_attempts (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     assert storage_commands._verify_installed_migration_state(
         path,
         KEY,
-        "0017_failed_backup_creation",
+        "0018_owner_backup_page_index",
     ) == {
-        "database_head": "0017_failed_backup_creation",
+        "database_head": "0018_owner_backup_page_index",
         "search_feature": "present",
     }
 
 
 def test_lifecycle_migration_state_verifier_rejects_search_namespace_missing_table(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-missing-table.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
@@ -1857,21 +1860,21 @@ def test_lifecycle_migration_state_verifier_rejects_search_namespace_missing_tab
         ("search_0001_experimental_search",),
     )
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0017_failed_backup_creation",
+            "0018_owner_backup_page_index",
         )
 
 
 @pytest.mark.parametrize(
     "extra_table",
     (
         "alembic_version_experimental_search_shadow",
         "experimental_search_shadow",
         "search_capabilities_shadow",
     ),
@@ -1893,21 +1896,21 @@ def test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_ta
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.execute("CREATE TABLE experimental_search_attempts (id TEXT PRIMARY KEY)")
     db.execute(f"CREATE TABLE {extra_table} (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0017_failed_backup_creation",
+            "0018_owner_backup_page_index",
         )
 
 
 def test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_view(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-extra-view.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute(
@@ -1920,21 +1923,21 @@ def test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_vi
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.execute("CREATE TABLE experimental_search_attempts (id TEXT PRIMARY KEY)")
     db.execute("CREATE VIEW experimental_search_shadow AS SELECT id FROM search_capabilities")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0017_failed_backup_creation",
+            "0018_owner_backup_page_index",
         )
 
 
 def test_revision_0001_ignores_tables_added_to_future_application_metadata(
     tmp_path: Path,
 ) -> None:
     future = Table("future_phase_table", metadata, Column("id", Integer, primary_key=True))
     try:
         path = _private_path(tmp_path, "frozen-0001.db")
         command.upgrade(_config(path), "0001_foundation")
@@ -2000,21 +2003,21 @@ def test_downgrade_ddl_is_atomic_when_revision_fails(
         raise RuntimeError("injected downgrade failure")
 
     monkeypatch.setattr(MetaData, "drop_all", drop_then_fail)
     with pytest.raises(RuntimeError, match="injected downgrade failure"):
         command.downgrade(config, "base")
 
     db = open_sqlcipher(path, KEY)
     assert _non_sqlite_tables(db) == EXPECTED_HEAD_TABLES
     assert _triggers(db) == EXPECTED_HEAD_TRIGGERS
     assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-        ("0017_failed_backup_creation",)
+        ("0018_owner_backup_page_index",)
     ]
     db.close()
 
 
 def test_enrollment_template_binding_columns_are_migrated(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "biometric-template-binding.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
@@ -2077,21 +2080,21 @@ def test_enrollment_template_binding_columns_are_migrated(
     db = open_sqlcipher(path, KEY)
     reupgraded_template_columns = {
         str(row[1]): tuple(row) for row in db.execute("PRAGMA table_info('biometric_templates')")
     }
     reupgraded_enrollment_columns = {
         str(row[1]): tuple(row) for row in db.execute("PRAGMA table_info('enrollment_sessions')")
     }
     assert "enrollment_session_id" in reupgraded_template_columns
     assert "synthetic_template_id" in reupgraded_enrollment_columns
     assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-        ("0017_failed_backup_creation",)
+        ("0018_owner_backup_page_index",)
     ]
     db.close()
 
 
 def test_0007_adds_content_minimized_privacy_post_response_jobs(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "privacy-post-response.db")
     config = _config(path)
     command.upgrade(config, "0007_privacy_post_response_jobs")

## tests/integration/deploy/test_core_macos_lifecycle.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/deploy/test_core_macos_lifecycle.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/deploy/test_core_macos_lifecycle.py
index 9c09bcd..fabd0ea 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/deploy/test_core_macos_lifecycle.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/deploy/test_core_macos_lifecycle.py
@@ -667,21 +667,21 @@ def test_storage_migration_graph_rejects_non_linear_edge(tmp_path: Path) -> None
 
     with pytest.raises(InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_linear_migration_graph(versions)
 
 
 def test_storage_migration_graph_accepts_packaged_current_authoritative_head() -> None:
     root = Path(__file__).resolve().parents[3]
 
     assert (
         storage_commands._verify_linear_migration_graph(root / "apps/core/migrations/versions")
-        == "0017_failed_backup_creation"
+        == "0018_owner_backup_page_index"
     )
 
 
 def test_storage_migration_graph_derives_newer_linear_authoritative_heads(tmp_path: Path) -> None:
     versions = tmp_path / "versions"
     versions.mkdir()
     previous: str | None = None
     for number in range(1, 13):
         revision = f"{number:04d}_migration"
         (versions / f"{revision}.py").write_text(

## tests/security/test_identity_negative_reachability.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/security/test_identity_negative_reachability.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_identity_negative_reachability.py
index 71caeeb..16422f6 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/security/test_identity_negative_reachability.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_identity_negative_reachability.py
@@ -190,15 +190,15 @@ async def test_head_migrated_sqlcipher_schema_excludes_unknown_candidates(tmp_pa
                 "SELECT version_num FROM alembic_version"
             ).scalar_one()
             schema = [
                 dict(row)
                 for row in connection.exec_driver_sql(
                     "SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"
                 ).mappings()
             ]
 
         assert isinstance(cipher_version, str) and cipher_version
-        assert revision == "0017_failed_backup_creation"
+        assert revision == "0018_owner_backup_page_index"
         tables = {row["name"] for row in schema if row["type"] == "table"}
         assert {"subjects", "biometric_templates", "enrollment_sessions"} <= tables
         assert "unknown_identity_candidates" not in tables
         _assert_no_passive_identity(schema)

## tests/security/test_scenario_guard.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/security/test_scenario_guard.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_scenario_guard.py
index d987370..1c2577b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/security/test_scenario_guard.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_scenario_guard.py
@@ -1386,21 +1386,22 @@ with Path(os.environ["TUNTUN_UV_LOG"]).open("a", encoding="utf-8") as handle:
     assert "0008_prepared_mutations" in makefile
     assert "0009_lifecycle_action_results" in makefile
     assert "0010_production_webauthn" in makefile
     assert "0011_local_presence_recovery" in makefile
     assert "0012_managed_backups" in makefile
     assert "0013_restore_webauthn_challenge_compat" in makefile
     assert "0014_argon2id_human_credentials" in makefile
     assert "0015_owner_action_sessions" in makefile
     assert "0016_private_beta_child_trial_consent" in makefile
     assert "0017_failed_backup_creation" in makefile
-    assert '[("0017_failed_backup_creation",)]' in makefile
+    assert "0018_owner_backup_page_index" in makefile
+    assert '[("0018_owner_backup_page_index",)]' in makefile
     assert "private_beta_child_trial" in makefile
     assert "guardian_generation IS NOT NULL" in makefile
     assert '"lifecycle_action_results" in lifecycle_tables' in makefile
     assert '"local_presence_receipts" in lifecycle_tables' in makefile
     assert '"managed_backups" in lifecycle_tables' in makefile
     assert '"synthetic_template_id" in enrollment_columns' in makefile
     assert '"enrollment_session_id" in template_columns' in makefile
     assert '"content_json" in memory_columns' in makefile
     assert '"confidence_micros" in proposal_columns' in makefile
     assert '{"state", "claim_id", "announcement_receipt_id"} <= timer_columns' in makefile
@@ -1462,20 +1463,23 @@ with Path(os.environ["TUNTUN_UV_LOG"]).open("a", encoding="utf-8") as handle:
     )
     assert force_include["migrations/versions/0015_owner_action_sessions.py"] == (
         "tuntun_core/_migration_assets/migrations/versions/0015_owner_action_sessions.py"
     )
     assert force_include["migrations/versions/0016_private_beta_child_trial_consent.py"] == (
         "tuntun_core/_migration_assets/migrations/versions/0016_private_beta_child_trial_consent.py"
     )
     assert force_include["migrations/versions/0017_failed_backup_creation.py"] == (
         "tuntun_core/_migration_assets/migrations/versions/0017_failed_backup_creation.py"
     )
+    assert force_include["migrations/versions/0018_owner_backup_page_index.py"] == (
+        "tuntun_core/_migration_assets/migrations/versions/0018_owner_backup_page_index.py"
+    )
     assert all("policies/default.yaml" not in source for source in force_include)
 
 
 def test_guard_is_active_before_a_failing_yaml_import_and_error_is_content_free(
     tmp_path: Path,
 ) -> None:
     shadow = tmp_path / "shadow"
     shadow.mkdir()
     marker = tmp_path / "guard-state.txt"
     (shadow / "yaml.py").write_text(

## tests/integration/storage/test_durable_face_liveness.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_durable_face_liveness.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_durable_face_liveness.py
index 73f3b5d..0522ae3 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_durable_face_liveness.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_durable_face_liveness.py
@@ -629,14 +629,14 @@ async def test_storage_and_public_audit_retain_no_observations_or_raw_binding(
             supplied.proposal_id,
             supplied.turn_id,
             supplied.idempotency_key,
             supplied.session_id,
             supplied.subject_id,
         ):
             assert raw_id is not None
             assert str(raw_id) not in retained
         assert '"steps"' not in retained
         assert "blink" not in retained
-        assert revision == "0017_failed_backup_creation"
+        assert revision == "0018_owner_backup_page_index"
         assert "identity_challenges" not in tables
     finally:
         await factory.aclose()

## tests/integration/storage/test_owner_action_sessions.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_owner_action_sessions.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_action_sessions.py
index d351489..83c84c2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_owner_action_sessions.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_action_sessions.py
@@ -259,13 +259,13 @@ def test_downgrade_refuses_admin_backed_proposals(migrated_database):
     with migrated_database.engine.begin() as connection:
         _insert_raw(connection, values)
     with pytest.raises(RuntimeError, match="admin-backed action proposal downgrade refused"):
         command.downgrade(_config(migrated_database.path), "0014_argon2id_human_credentials")
     with migrated_database.engine.connect() as connection:
         assert connection.exec_driver_sql(
             "SELECT admin_session_id FROM action_proposals"
         ).scalar_one() == _owner_auth_uuid(9103)
         assert (
             connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
-            == "0017_failed_backup_creation"
+            == "0018_owner_backup_page_index"
         )
         assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []

## tests/integration/storage/test_enrolled_face_templates.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_enrolled_face_templates.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_enrolled_face_templates.py
index a0c298c..0930356 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_enrolled_face_templates.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_enrolled_face_templates.py
@@ -372,21 +372,21 @@ async def test_reader_scope_filters_and_operations_do_not_write(
             )
             assert result.templates == ()
         assert await enrolled.reader.revalidate(enrolled.snapshot) == enrolled.snapshot
         assert _counts(migrated_database) == before
         assert not any(
             hasattr(enrolled.reader, name) for name in ("insert", "update", "delete", "decrypt")
         )
         with migrated_database.engine.connect() as connection:
             assert (
                 connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
-                == "0017_failed_backup_creation"
+                == "0018_owner_backup_page_index"
             )
 
 
 @pytest.mark.asyncio
 @pytest.mark.parametrize("state", ("calibrating", "revoked", "expired"))
 async def test_unapproved_revoked_or_expired_template_is_not_eligible(
     migrated_database: MigratedDatabase,
     clock,
     state: str,
 ) -> None:

## apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py
index e69de29..ec6abcd 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py
@@ -0,0 +1,267 @@
+"""Private, bounded backup-list snapshots."""
+
+from __future__ import annotations
+
+import hmac
+import re
+from collections.abc import Mapping
+from datetime import datetime
+from typing import cast
+from uuid import UUID
+
+from tuntun_contracts.base import parse_bounded_json_value
+from tuntun_core.services.data_lifecycle.backup_format import (
+    CHUNK_BYTES,
+    MAX_CHUNKS,
+    MAX_HEADER_BYTES,
+    MAX_PLAINTEXT_BYTES,
+)
+from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
+from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
+
+from .owner_backup_tokens import BackupPageBoundary
+
+_PAGE_SIZE = 100
+_FETCH_SIZE = _PAGE_SIZE + 1
+_HEX_ARCHIVE_ID = re.compile(r"^[0-9a-f]{32}$", re.ASCII)
+_HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$", re.ASCII)
+_CONFIRMATION_LABEL = re.compile(
+    r"^(?:backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}"
+    r"|post-deletion-[0-9a-f]{12}-[0-9a-f]{12})$",
+    re.ASCII,
+)
+_STATES = {"creating", "available", "verified", "restore_running", "restored", "failed"}
+_INTEGRITY_STATES = {"not_verified", "verified", "failed", "unavailable"}
+_COMPLETE_STATE_INTEGRITY = {
+    "available": {"not_verified"},
+    "verified": {"verified"},
+    "restore_running": {"not_verified", "verified"},
+    "restored": {"verified"},
+    "failed": {"failed"},
+}
+_MANIFEST_FIELDS = {
+    "archive_id",
+    "manifest_sha256",
+    "plaintext_sha256",
+    "total_plaintext_bytes",
+    "chunk_count",
+}
+_COLUMNS = (
+    "backup_id,confirmation_label,state,integrity_state,created_at,completed_at,"
+    "manifest_json,manifest_sha256,archive_id"
+)
+_FIRST_PAGE_QUERY = (
+    f"SELECT {_COLUMNS} FROM managed_backups WHERE household_id=? "
+    "ORDER BY created_at DESC,backup_id DESC LIMIT 101"
+)
+_NEXT_PAGE_QUERY = (
+    f"SELECT {_COLUMNS} FROM managed_backups WHERE household_id=? "
+    "AND (created_at,backup_id) < (?,?) "
+    "ORDER BY created_at DESC,backup_id DESC LIMIT 101"
+)
+
+type BackupSnapshot = tuple[
+    UUID,
+    str | None,
+    str,
+    str,
+    datetime,
+    datetime | None,
+    int | None,
+    int | None,
+    str | None,
+]
+
+
+def _uuid(value: object) -> UUID:
+    if type(value) is not str:
+        raise ValueError("noncanonical backup UUID")
+    result = UUID(value)
+    if str(result) != value:
+        raise ValueError("noncanonical backup UUID")
+    return result
+
+
+def _time(value: object) -> datetime:
+    if type(value) is not str:
+        raise ValueError("noncanonical backup timestamp")
+    return parse_utc_storage(value)
+
+
+def _nullable_time(value: object) -> datetime | None:
+    return None if value is None else _time(value)
+
+
+def _enum(value: object, allowed: set[str], label: str) -> str:
+    if type(value) is not str or value not in allowed:
+        raise ValueError(f"invalid backup {label}")
+    return value
+
+
+def _label(value: object) -> str:
+    if type(value) is not str or _CONFIRMATION_LABEL.fullmatch(value) is None:
+        raise ValueError("invalid backup confirmation label")
+    return value
+
+
+def _hex(value: object, pattern: re.Pattern[str], label: str) -> str:
+    if type(value) is not str or pattern.fullmatch(value) is None:
+        raise ValueError(f"invalid backup {label}")
+    return value
+
+
+def _manifest(
+    raw: object,
+    manifest_sha256_column: object,
+    archive_id_column: object,
+) -> tuple[int, int, str]:
+    if type(raw) is not str:
+        raise ValueError("invalid backup manifest JSON")
+    try:
+        encoded = raw.encode("utf-8", errors="strict")
+    except UnicodeError as error:
+        raise ValueError("invalid backup manifest JSON") from error
+    parsed = parse_bounded_json_value(
+        encoded,
+        max_bytes=MAX_HEADER_BYTES,
+        max_depth=1,
+        max_containers=1,
+        # The parser counts its initial root token plus five colons and four
+        # commas, so an exact five-field scalar object has ten structure tokens.
+        max_structure_tokens=10,
+    )
+    if not isinstance(parsed, dict) or set(parsed) != _MANIFEST_FIELDS:
+        raise ValueError("invalid backup manifest fields")
+    archive_id = _hex(parsed["archive_id"], _HEX_ARCHIVE_ID, "archive id")
+    manifest_sha256 = _hex(parsed["manifest_sha256"], _HEX_SHA256, "manifest hash")
+    _hex(parsed["plaintext_sha256"], _HEX_SHA256, "plaintext hash")
+    column_archive_id = _hex(archive_id_column, _HEX_ARCHIVE_ID, "archive id column")
+    column_manifest_sha256 = _hex(manifest_sha256_column, _HEX_SHA256, "manifest hash column")
+    if archive_id != column_archive_id or not hmac.compare_digest(
+        manifest_sha256, column_manifest_sha256
+    ):
+        raise ValueError("backup manifest duplicate fields mismatch")
+    total_plaintext_bytes = parsed["total_plaintext_bytes"]
+    chunk_count = parsed["chunk_count"]
+    if (
+        type(total_plaintext_bytes) is not int
+        or not 1 <= total_plaintext_bytes <= MAX_PLAINTEXT_BYTES
+        or type(chunk_count) is not int
+        or not 1 <= chunk_count <= MAX_CHUNKS
+        or chunk_count != (total_plaintext_bytes + CHUNK_BYTES - 1) // CHUNK_BYTES
+    ):
+        raise ValueError("invalid backup manifest size or chunk count")
+    return total_plaintext_bytes, chunk_count, manifest_sha256
+
+
+def _snapshot(row: Mapping[str, object]) -> BackupSnapshot:
+    backup_id = _uuid(row["backup_id"])
+    state = _enum(row["state"], _STATES, "state")
+    integrity = _enum(row["integrity_state"], _INTEGRITY_STATES, "integrity state")
+    created_at = _time(row["created_at"])
+    completed_at = _nullable_time(row["completed_at"])
+    label_value = row["confirmation_label"]
+    manifest_json = row["manifest_json"]
+    manifest_sha256 = row["manifest_sha256"]
+    archive_id = row["archive_id"]
+    incomplete = manifest_json is None or manifest_sha256 is None or archive_id is None
+
+    if state == "creating":
+        if (
+            integrity != "unavailable"
+            or completed_at is not None
+            or label_value is not None
+            or any(value is not None for value in (manifest_json, manifest_sha256, archive_id))
+        ):
+            raise ValueError("invalid creating backup metadata")
+        return (
+            backup_id,
+            None,
+            state,
+            integrity,
+            created_at,
+            None,
+            None,
+            None,
+            None,
+        )
+
+    if state == "failed" and incomplete:
+        if (
+            integrity != "failed"
+            or completed_at is None
+            or completed_at < created_at
+            or label_value is not None
+            or any(value is not None for value in (manifest_json, manifest_sha256, archive_id))
+        ):
+            raise ValueError("invalid incomplete failed backup metadata")
+        return (
+            backup_id,
+            None,
+            state,
+            integrity,
+            created_at,
+            completed_at,
+            None,
+            None,
+            None,
+        )
+
+    if (
+        incomplete
+        or state not in _COMPLETE_STATE_INTEGRITY
+        or integrity not in _COMPLETE_STATE_INTEGRITY[state]
+        or completed_at is None
+        or completed_at < created_at
+    ):
+        raise ValueError("invalid complete backup lifecycle metadata")
+    label = _label(label_value)
+    size, chunks, persisted_hash = _manifest(manifest_json, manifest_sha256, archive_id)
+    return (
+        backup_id,
+        label,
+        state,
+        integrity,
+        created_at,
+        completed_at,
+        size,
+        chunks,
+        persisted_hash if integrity == "verified" else None,
+    )
+
+
+def list_backup_snapshots(
+    uow: UnitOfWorkProtocol,
+    *,
+    household_id: UUID,
+    boundary: BackupPageBoundary | None,
+) -> tuple[BackupSnapshot, ...]:
+    if type(household_id) is not UUID:
+        raise TypeError("backup snapshot household must be exact UUID")
+    if boundary is not None and type(boundary) is not BackupPageBoundary:
+        raise TypeError("backup snapshot boundary must be exact")
+    if boundary is None:
+        query = _FIRST_PAGE_QUERY
+        parameters: tuple[object, ...] = (str(household_id),)
+        previous: tuple[datetime, str] | None = None
+    else:
+        boundary_text = utc_storage(boundary.created_at)
+        if type(boundary.backup_id) is not UUID:
+            raise TypeError("backup snapshot boundary id must be exact UUID")
+        query = _NEXT_PAGE_QUERY
+        parameters = (
+            str(household_id),
+            boundary_text,
+            str(boundary.backup_id),
+        )
+        previous = (boundary.created_at, str(boundary.backup_id))
+    rows = uow.exec_driver_sql(query, parameters).mappings().all()
+    snapshots = tuple(_snapshot(cast(Mapping[str, object], row)) for row in rows)
+    if len(snapshots) > _FETCH_SIZE:
+        raise ValueError("backup page overflow")
+    for snapshot in snapshots:
+        position = (snapshot[4], str(snapshot[0]))
+        if previous is not None and position >= previous:
+            raise ValueError("backup page order mismatch")
+        previous = position
+    return snapshots

## apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_views.py
index e69de29..5ba25fb 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_views.py
@@ -0,0 +1,203 @@
+"""Owner-authorized SQL backup-list reads."""
+
+from __future__ import annotations
+
+from datetime import UTC, datetime, timedelta
+from typing import cast
+from uuid import UUID
+
+from sqlalchemy.exc import SQLAlchemyError
+from tuntun_contracts.policy import AdminSessionPrincipal
+from tuntun_contracts.ports import ClockPort
+from tuntun_core.api.lifecycle_dtos import (
+    BackupFilter,
+    BackupIntegrityState,
+    BackupLifecycleState,
+    BackupListView,
+    BackupSummaryView,
+    LifecycleCountBand,
+    LifecycleSizeBand,
+)
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
+
+from .async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
+from .owner_backup_snapshots import BackupSnapshot, list_backup_snapshots
+from .owner_backup_tokens import BackupPageBoundary, BackupTokenCipher
+from .owner_metadata_views import OwnerMetadataAuthority
+
+_PAGE_SIZE = 100
+_UNAVAILABLE = "owner_backup_unavailable"
+
+
+def _utc(value: datetime) -> datetime:
+    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() != timedelta(0):
+        raise ValueError("owner backup reads require aware UTC time")
+    return value.astimezone(UTC)
+
+
+def _size_band(size: int) -> LifecycleSizeBand:
+    if size <= 16 << 20:
+        return "small"
+    if size <= 128 << 20:
+        return "medium"
+    return "large"
+
+
+def _chunk_band(chunks: int) -> LifecycleCountBand:
+    if chunks == 1:
+        return "single"
+    if chunks <= 10:
+        return "few"
+    return "many"
+
+
+class SqlOwnerBackupReader:
+    def __init__(
+        self,
+        *,
+        household_id: UUID,
+        async_uow_factory: AsyncUnitOfWorkFactory,
+        clock: ClockPort,
+        keys: Task1IdentityKeyBundle,
+        authority: OwnerMetadataAuthority,
+    ) -> None:
+        if (
+            type(household_id) is not UUID
+            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
+            or type(keys) is not Task1IdentityKeyBundle
+        ):
+            raise TypeError("owner backup composition is incomplete")
+        self._household_id = household_id
+        self._factory = async_uow_factory
+        self._clock = clock
+        self._authority = authority
+        self._tokens = BackupTokenCipher(
+            keys.profile.root_key,
+            source_key_id=keys.profile.key_id,
+            household_id=household_id,
+        )
+
+    def _context(self, context: OwnerRequestContext) -> None:
+        if (
+            type(context) is not OwnerRequestContext
+            or type(context.principal) is not AdminSessionPrincipal
+        ):
+            raise TypeError("owner backup reads require exact owner context")
+        principal = context.principal
+        AdminSessionPrincipal.model_validate(principal.model_dump(mode="python"), strict=True)
+        OwnerRequestContext(
+            principal=principal,
+            lan_origin_generation=context.lan_origin_generation,
+        )
+        for value in (
+            principal.admin_session_id,
+            principal.household_id,
+            principal.subject_id,
+        ):
+            if type(value) is not UUID:
+                raise TypeError("owner backup reads require exact principal UUIDs")
+        for epoch in (
+            principal.owner_generation,
+            principal.profile_version,
+            principal.session_version,
+        ):
+            if type(epoch) is not int or epoch < 1:
+                raise TypeError("owner backup reads require exact principal epochs")
+        for timestamp in (
+            principal.authenticated_at,
+            principal.idle_expires_at,
+            principal.absolute_expires_at,
+        ):
+            _utc(timestamp)
+        if principal.household_id != self._household_id:
+            raise PermissionError("owner_backup_household_mismatch")
+
+    async def _authorize(
+        self,
+        uow: AsyncUnitOfWork,
+        context: OwnerRequestContext,
+    ) -> None:
+        now = _utc(self._clock.now())
+        current = await self._authority.require_current_in_uow(uow, context, now)
+        if type(current) is not OwnerRequestContext or current != context:
+            raise PermissionError("owner_read_authority_mismatch")
+        principal = current.principal
+        if not (
+            principal.authenticated_at
+            <= now
+            < min(principal.idle_expires_at, principal.absolute_expires_at)
+        ):
+            raise PermissionError("owner_read_authority_expired")
+
+    def _summary(
+        self,
+        context: OwnerRequestContext,
+        row: BackupSnapshot,
+    ) -> BackupSummaryView:
+        (
+            backup_id,
+            label,
+            state,
+            integrity,
+            created_at,
+            completed_at,
+            size,
+            chunks,
+            public_hash,
+        ) = row
+        if (size is None) is not (chunks is None) or (size is None) is not (label is None):
+            raise ValueError("backup public metadata coherence failure")
+        return BackupSummaryView(
+            backup_handle=self._tokens.seal_handle(context, backup_id),
+            confirmation_label=label,
+            state=cast(BackupLifecycleState, state),
+            created_at=created_at,
+            completed_at=completed_at,
+            expires_at=None,
+            size_band=None if size is None else _size_band(size),
+            chunk_count_band=None if chunks is None else _chunk_band(chunks),
+            integrity_state=cast(BackupIntegrityState, integrity),
+            manifest_hash_hex=public_hash,
+        )
+
+    async def backups(
+        self,
+        context: OwnerRequestContext,
+        filters: BackupFilter,
+    ) -> BackupListView:
+        self._context(context)
+        if type(filters) is not BackupFilter:
+            raise TypeError("backup filter must be exact")
+        if filters.cursor is not None and type(filters.cursor) is not str:
+            raise TypeError("backup filter fields must be exact")
+        BackupFilter.model_validate(filters.model_dump(mode="python"), strict=True)
+        async with self._factory() as uow:
+            await self._authorize(uow, context)
+            boundary = (
+                None
+                if filters.cursor is None
+                else self._tokens.open_cursor(context, filters.cursor)
+            )
+            try:
+                snapshot_data = await uow.run_sync(
+                    lambda tx: list_backup_snapshots(
+                        tx,
+                        household_id=self._household_id,
+                        boundary=boundary,
+                    )
+                )
+                returned = snapshot_data[:_PAGE_SIZE]
+                summaries = tuple(self._summary(context, row) for row in returned)
+                next_cursor = None
+                if len(snapshot_data) > _PAGE_SIZE:
+                    last = returned[-1]
+                    next_cursor = self._tokens.seal_cursor(
+                        context,
+                        BackupPageBoundary(created_at=last[4], backup_id=last[0]),
+                    )
+                result = BackupListView(items=summaries, next_cursor=next_cursor)
+            except (ValueError, TypeError, OverflowError, SQLAlchemyError) as error:
+                raise PermissionError(_UNAVAILABLE) from error
+            await uow.rollback()
+        return result

## tests/integration/storage/test_owner_backup_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_owner_backup_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_backup_views.py
index e69de29..c91a1cf 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_owner_backup_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_backup_views.py
@@ -0,0 +1,501 @@
+from __future__ import annotations
+
+import importlib.util
+import json
+from collections.abc import AsyncIterator
+from dataclasses import dataclass, replace
+from datetime import timedelta
+from pathlib import Path
+from typing import Any
+from uuid import UUID, uuid4
+
+import pytest
+import pytest_asyncio
+import sqlalchemy as sa
+from cryptography.hazmat.primitives.asymmetric import ec
+from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlManagedBackupCatalog
+from tuntun_core.adapters.sqlcipher.owner_backup_tokens import BackupTokenCipher
+from tuntun_core.adapters.sqlcipher.owner_backup_views import SqlOwnerBackupReader
+from tuntun_core.api.lifecycle_dtos import BackupFilter
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.bootstrap.container import build_task1_sqlcipher_uow_factory
+from tuntun_core.services.data_lifecycle.backup_format import BackupManifest
+from tuntun_core.services.storage_time import utc_storage
+
+from tests.identity_support import task1_test_identity_keys
+from tests.integration.data_lifecycle import test_backup_restore as backup_support
+from tests.integration.storage import test_production_owner_passkeys as auth
+
+pytestmark = pytest.mark.asyncio
+
+
+class Clock(auth._MutableClock):
+    def monotonic(self) -> float:
+        return self.now().timestamp()
+
+
+@dataclass
+class Runtime:
+    engine: Any
+    factory: Any
+    clock: Clock
+    keys: Any
+    context: OwnerRequestContext
+    authority: Any
+    reader: SqlOwnerBackupReader
+    tokens: BackupTokenCipher
+    tmp_path: Path
+    statements: list[str]
+    rollback_events: list[bool]
+
+    @property
+    def household(self) -> UUID:
+        return self.context.principal.household_id
+
+
+@pytest_asyncio.fixture
+async def runtime(migrated_database: Any, tmp_path: Path) -> AsyncIterator[Runtime]:
+    engine = migrated_database.engine
+    household, owner = auth._seed_owner_and_passkey(engine, ec.generate_private_key(ec.SECP256R1()))
+    context = OwnerRequestContext(principal=auth._principal(household, owner))
+    auth._seed_admin_session(engine, context.principal)
+    auth._seed_webauthn_session_authority(engine, context.principal)
+    keys, clock = task1_test_identity_keys(), Clock()
+    factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
+    authority = auth._owner_service(factory, None, clock)
+    reader = SqlOwnerBackupReader(
+        household_id=household,
+        async_uow_factory=factory,
+        clock=clock,
+        keys=keys,
+        authority=authority,
+    )
+    tokens = BackupTokenCipher(
+        keys.profile.root_key,
+        source_key_id=keys.profile.key_id,
+        household_id=household,
+    )
+    statements: list[str] = []
+    rollback_events: list[bool] = []
+
+    def observe(conn: Any, cursor: Any, statement: str, params: Any, ctx: Any, many: Any) -> None:
+        statements.append(statement)
+
+    def observe_rollback(connection: Any) -> None:
+        del connection
+        rollback_events.append(True)
+
+    sa.event.listen(engine, "before_cursor_execute", observe)
+    sa.event.listen(engine, "rollback", observe_rollback)
+    try:
+        yield Runtime(
+            engine,
+            factory,
+            clock,
+            keys,
+            context,
+            authority,
+            reader,
+            tokens,
+            tmp_path,
+            statements,
+            rollback_events,
+        )
+    finally:
+        sa.event.remove(engine, "before_cursor_execute", observe)
+        sa.event.remove(engine, "rollback", observe_rollback)
+        await factory.aclose()
+
+
+def _command(rt: Runtime, backup_id: UUID) -> Any:
+    command = backup_support._create_command(rt.tmp_path, backup_id, "owner-recovery-v1")
+    return replace(command, household_id=rt.household)
+
+
+def _manifest(index: int = 1, *, size: int = 128, chunks: int = 1) -> BackupManifest:
+    return BackupManifest(
+        archive_id=f"{index:032x}",
+        plaintext_sha256=f"{index + 100:064x}",
+        manifest_sha256=f"{index + 200:064x}",
+        chunk_count=chunks,
+        total_plaintext_bytes=size,
+    )
+
+
+async def _complete(
+    rt: Runtime,
+    backup_id: UUID,
+    *,
+    index: int = 1,
+    size: int = 128,
+    chunks: int = 1,
+    label: str = "backup-Cafe_2026.09.20",
+) -> tuple[SqlManagedBackupCatalog, Any, BackupManifest]:
+    store = SqlManagedBackupCatalog(rt.factory, clock=rt.clock.now)
+    command = _command(rt, backup_id)
+    manifest = _manifest(index, size=size, chunks=chunks)
+    await store.begin_create(command)
+    await store.complete_create(
+        command,
+        manifest=manifest,
+        path=command.destination,
+        confirmation_label=label,
+    )
+    return store, command, manifest
+
+
+def _backup_selects(rt: Runtime) -> list[str]:
+    return [
+        statement
+        for statement in rt.statements
+        if "FROM managed_backups WHERE household_id" in statement
+    ]
+
+
+def _insert_complete(
+    rt: Runtime,
+    backup_id: UUID,
+    *,
+    household_id: UUID | None = None,
+    created_at: Any = auth._NOW,
+    label: str = "backup-Cafe_2026.09.20",
+    manifest: BackupManifest | None = None,
+) -> None:
+    manifest = _manifest(1) if manifest is None else manifest
+    payload = json.dumps(
+        {
+            "archive_id": manifest.archive_id,
+            "chunk_count": manifest.chunk_count,
+            "manifest_sha256": manifest.manifest_sha256,
+            "plaintext_sha256": manifest.plaintext_sha256,
+            "total_plaintext_bytes": manifest.total_plaintext_bytes,
+        },
+        separators=(",", ":"),
+        sort_keys=True,
+    )
+    with rt.engine.begin() as tx:
+        tx.exec_driver_sql(
+            "INSERT INTO managed_backups "
+            "(backup_id,household_id,proposal_id,create_idempotency_key,recipient_key_id,path,"
+            "confirmation_label,manifest_json,manifest_sha256,archive_id,state,integrity_state,"
+            "created_at,completed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(backup_id),
+                str(household_id or rt.household),
+                str(uuid4()),
+                str(uuid4()),
+                "owner-recovery-v1",
+                "/synthetic/not-read.ttbk",
+                label,
+                payload,
+                manifest.manifest_sha256,
+                manifest.archive_id,
+                "available",
+                "not_verified",
+                utc_storage(created_at),
+                utc_storage(created_at + timedelta(seconds=1)),
+            ),
+        )
+
+
+async def test_owner_backup_reader_feature_exists() -> None:
+    assert (
+        importlib.util.find_spec("tuntun_core.adapters.sqlcipher.owner_backup_snapshots")
+        is not None
+    )
+    assert importlib.util.find_spec("tuntun_core.adapters.sqlcipher.owner_backup_views") is not None
+
+
+async def test_real_writer_states_are_truthfully_projected(runtime: Runtime) -> None:
+    rt = runtime
+    creating = UUID(int=1)
+    incomplete_failed = UUID(int=2)
+    available = UUID(int=3)
+    verified = UUID(int=4)
+    running = UUID(int=5)
+    restored = UUID(int=6)
+
+    await SqlManagedBackupCatalog(rt.factory, clock=rt.clock.now).begin_create(
+        _command(rt, creating)
+    )
+    failed_store = SqlManagedBackupCatalog(rt.factory, clock=rt.clock.now)
+    await failed_store.begin_create(_command(rt, incomplete_failed))
+    await failed_store.mark_failed(incomplete_failed, "synthetic")
+    await _complete(rt, available, index=3)
+    verified_store, _, verified_manifest = await _complete(
+        rt, verified, index=4, size=(16 << 20) + 1, chunks=5
+    )
+    await verified_store.mark_verified(verified, manifest_sha256=verified_manifest.manifest_sha256)
+    running_store, _, _ = await _complete(rt, running, index=5, size=(128 << 20) + 1, chunks=33)
+    await running_store.mark_restore_running(running, restore_id=uuid4())
+    restored_store, _, restored_manifest = await _complete(rt, restored, index=6)
+    await restored_store.mark_verified(restored, manifest_sha256=restored_manifest.manifest_sha256)
+    restore_id = uuid4()
+    await restored_store.mark_restore_running(restored, restore_id=restore_id)
+    await restored_store.mark_restored(restored, restore_id=restore_id)
+
+    rt.statements.clear()
+    result = await rt.reader.backups(rt.context, BackupFilter())
+    by_id = {rt.tokens.open_handle(rt.context, item.backup_handle): item for item in result.items}
+
+    assert set(by_id) == {creating, incomplete_failed, available, verified, running, restored}
+    assert by_id[creating].model_dump() | {} == {
+        "backup_handle": by_id[creating].backup_handle,
+        "confirmation_label": None,
+        "state": "creating",
+        "created_at": auth._NOW,
+        "completed_at": None,
+        "expires_at": None,
+        "size_band": None,
+        "chunk_count_band": None,
+        "integrity_state": "unavailable",
+        "manifest_hash_hex": None,
+    }
+    assert by_id[incomplete_failed].confirmation_label is None
+    assert by_id[incomplete_failed].integrity_state == "failed"
+    assert by_id[available].size_band == "small"
+    assert by_id[available].chunk_count_band == "single"
+    assert by_id[verified].size_band == "medium"
+    assert by_id[verified].chunk_count_band == "few"
+    assert by_id[verified].manifest_hash_hex == verified_manifest.manifest_sha256
+    assert by_id[running].state == "restore_running"
+    assert by_id[running].integrity_state == "not_verified"
+    assert by_id[running].size_band == "large"
+    assert by_id[running].chunk_count_band == "many"
+    assert by_id[restored].state == "restored"
+    assert by_id[restored].integrity_state == "verified"
+    assert result.next_cursor is None
+
+    statements = _backup_selects(rt)
+    assert len(statements) == 1
+    compact = " ".join(statements[0].split())
+    assert compact.startswith(
+        "SELECT backup_id,confirmation_label,state,integrity_state,created_at,"
+        "completed_at,manifest_json,manifest_sha256,archive_id FROM managed_backups "
+        "WHERE household_id=?"
+    )
+    assert "ORDER BY created_at DESC,backup_id DESC LIMIT 101" in compact
+    for forbidden in ("path", "recipient", "verified_at", "restore_run_id", "SELECT *"):
+        assert forbidden not in compact
+
+
+async def test_unrelated_household_malformed_metadata_is_not_parsed(runtime: Runtime) -> None:
+    _insert_complete(runtime, UUID(int=10))
+    _insert_complete(runtime, UUID(int=11), household_id=uuid4())
+    with runtime.engine.begin() as tx:
+        tx.exec_driver_sql(
+            "UPDATE managed_backups SET manifest_json='not-json' WHERE backup_id=?",
+            (str(UUID(int=11)),),
+        )
+
+    page = await runtime.reader.backups(runtime.context, BackupFilter())
+
+    assert [
+        runtime.tokens.open_handle(runtime.context, item.backup_handle) for item in page.items
+    ] == [UUID(int=10)]
+
+
+async def test_exact_post_deletion_label_is_preserved(runtime: Runtime) -> None:
+    label = "post-deletion-0123456789ab-cdef01234567"
+    _insert_complete(runtime, UUID(int=12), label=label)
+
+    page = await runtime.reader.backups(runtime.context, BackupFilter())
+
+    assert len(page.items) == 1
+    assert page.items[0].confirmation_label == label
+
+
+@pytest.mark.parametrize(
+    "mutation,value",
+    (
+        (
+            "manifest_json",
+            '{"archive_id":"00000000000000000000000000000001",'
+            '"archive_id":"00000000000000000000000000000001",'
+            f'"chunk_count":1,"manifest_sha256":"{201:064x}",'
+            f'"plaintext_sha256":"{101:064x}",'
+            '"total_plaintext_bytes":128}',
+        ),
+        (
+            "manifest_json",
+            '{"archive_id":"00000000000000000000000000000001",'
+            f'"chunk_count":1,"manifest_sha256":"{201:064x}",'
+            f'"plaintext_sha256":"{101:064x}",'
+            '"total_plaintext_bytes":128,"extra":0}',
+        ),
+        ("manifest_json", '{"nested":{}}'),
+        ("manifest_json", "x" * 65_537),
+        ("manifest_json", '{"archive_id":"00000000000000000000000000000001"}'),
+        ("manifest_sha256", "f" * 64),
+        ("archive_id", "f" * 32),
+        ("archive_id", "0" * 31 + "G"),
+        ("archive_id", "00000000-0000-0000-0000-000000000001"),
+        ("confirmation_label", "backup-bad label"),
+        ("backup_id", "00000000-0000-0000-0000-00000000000A"),
+        ("created_at", "2026-02-31T12:00:00.000000Z"),
+    ),
+)
+async def test_malformed_source_is_content_free_unavailable(
+    runtime: Runtime, mutation: str, value: object
+) -> None:
+    backup_id = UUID(int=20)
+    _insert_complete(runtime, backup_id)
+    with runtime.engine.begin() as tx:
+        tx.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
+        tx.exec_driver_sql(
+            f"UPDATE managed_backups SET {mutation}=? WHERE backup_id=?",
+            (value, str(backup_id)),
+        )
+
+    before_rollbacks = len(runtime.rollback_events)
+    with pytest.raises(PermissionError, match="^owner_backup_unavailable$"):
+        await runtime.reader.backups(runtime.context, BackupFilter())
+    assert len(runtime.rollback_events) == before_rollbacks + 1
+
+
+@pytest.mark.parametrize(
+    "field,value",
+    (
+        ("total_plaintext_bytes", True),
+        ("total_plaintext_bytes", 0),
+        ("total_plaintext_bytes", (512 << 20) + 1),
+        ("chunk_count", True),
+        ("chunk_count", 0),
+        ("chunk_count", 129),
+        ("chunk_count", 2),
+        ("plaintext_sha256", "A" * 64),
+    ),
+)
+async def test_manifest_scalar_and_chunk_coherence_is_strict(
+    runtime: Runtime, field: str, value: object
+) -> None:
+    backup_id = UUID(int=30)
+    _insert_complete(runtime, backup_id)
+    with runtime.engine.begin() as tx:
+        raw = tx.exec_driver_sql(
+            "SELECT manifest_json FROM managed_backups WHERE backup_id=?", (str(backup_id),)
+        ).scalar_one()
+        payload = json.loads(raw)
+        payload[field] = value
+        tx.exec_driver_sql(
+            "UPDATE managed_backups SET manifest_json=? WHERE backup_id=?",
+            (json.dumps(payload, separators=(",", ":"), sort_keys=True), str(backup_id)),
+        )
+
+    before_rollbacks = len(runtime.rollback_events)
+    with pytest.raises(PermissionError, match="^owner_backup_unavailable$"):
+        await runtime.reader.backups(runtime.context, BackupFilter())
+    assert len(runtime.rollback_events) == before_rollbacks + 1
+
+
+@pytest.mark.parametrize(
+    "assignments",
+    (
+        "manifest_json=NULL",
+        "manifest_sha256=NULL",
+        "archive_id=NULL",
+        "confirmation_label=NULL",
+        "completed_at=NULL",
+        "state='creating'",
+        "state='verified',integrity_state='not_verified'",
+        "state='available',integrity_state='verified'",
+    ),
+)
+async def test_null_and_lifecycle_coherence_is_strict(runtime: Runtime, assignments: str) -> None:
+    backup_id = UUID(int=40)
+    _insert_complete(runtime, backup_id)
+    with runtime.engine.begin() as tx:
+        tx.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
+        tx.exec_driver_sql(
+            f"UPDATE managed_backups SET {assignments} WHERE backup_id=?", (str(backup_id),)
+        )
+
+    before_rollbacks = len(runtime.rollback_events)
+    with pytest.raises(PermissionError, match="^owner_backup_unavailable$"):
+        await runtime.reader.backups(runtime.context, BackupFilter())
+    assert len(runtime.rollback_events) == before_rollbacks + 1
+
+
+async def test_tied_timestamp_page_traversal_has_no_duplicates_and_terminal_null(
+    runtime: Runtime,
+) -> None:
+    for index in range(1, 102):
+        _insert_complete(runtime, UUID(int=index), manifest=_manifest(index))
+
+    first = await runtime.reader.backups(runtime.context, BackupFilter())
+    assert first.next_cursor is not None
+    second = await runtime.reader.backups(runtime.context, BackupFilter(cursor=first.next_cursor))
+
+    assert len(first.items) == 100
+    assert len(second.items) == 1
+    assert second.next_cursor is None
+    first_ids = [
+        runtime.tokens.open_handle(runtime.context, item.backup_handle) for item in first.items
+    ]
+    second_ids = [
+        runtime.tokens.open_handle(runtime.context, item.backup_handle) for item in second.items
+    ]
+    assert first_ids == [UUID(int=index) for index in range(101, 1, -1)]
+    assert second_ids == [UUID(int=1)]
+
+
+async def test_malformed_lookahead_row_fails_the_whole_page(runtime: Runtime) -> None:
+    for index in range(1, 102):
+        _insert_complete(runtime, UUID(int=index), manifest=_manifest(index))
+    with runtime.engine.begin() as tx:
+        tx.exec_driver_sql(
+            "UPDATE managed_backups SET manifest_json='{}' WHERE backup_id=?",
+            (str(UUID(int=1)),),
+        )
+
+    before_rollbacks = len(runtime.rollback_events)
+    with pytest.raises(PermissionError, match="^owner_backup_unavailable$"):
+        await runtime.reader.backups(runtime.context, BackupFilter())
+    assert len(runtime.rollback_events) == before_rollbacks + 1
+
+
+@pytest.mark.parametrize("mutation", ("owner_epoch", "session_epoch", "revoked"))
+async def test_current_authority_denial_happens_before_backup_select(
+    runtime: Runtime, mutation: str
+) -> None:
+    _insert_complete(runtime, UUID(int=50))
+    statements = {
+        "owner_epoch": (
+            "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
+            (str(runtime.household),),
+        ),
+        "session_epoch": (
+            "UPDATE admin_sessions SET session_version=2 WHERE id=?",
+            (str(runtime.context.principal.admin_session_id),),
+        ),
+        "revoked": (
+            "UPDATE admin_sessions SET revoked_at=? WHERE id=?",
+            (utc_storage(auth._NOW), str(runtime.context.principal.admin_session_id)),
+        ),
+    }
+    with runtime.engine.begin() as tx:
+        statement, parameters = statements[mutation]
+        tx.exec_driver_sql(statement, parameters)
+    runtime.statements.clear()
+
+    before_rollbacks = len(runtime.rollback_events)
+    with pytest.raises(PermissionError):
+        await runtime.reader.backups(runtime.context, BackupFilter())
+
+    assert len(runtime.rollback_events) == before_rollbacks + 1
+    assert _backup_selects(runtime) == []
+
+
+async def test_filter_context_and_composition_require_exact_types(runtime: Runtime) -> None:
+    with pytest.raises(TypeError):
+        await runtime.reader.backups(runtime.context, object())
+    with pytest.raises(TypeError):
+        await runtime.reader.backups(object(), BackupFilter())
+    with pytest.raises(TypeError):
+        SqlOwnerBackupReader(
+            household_id=str(runtime.household),
+            async_uow_factory=runtime.factory,
+            clock=runtime.clock,
+            keys=runtime.keys,
+            authority=runtime.authority,
+        )

## apps/admin/src/api/client.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/api/client.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/client.ts
index d7be80d..417550c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/api/client.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/client.ts
@@ -172,20 +172,23 @@ const OWNER_PATH_PARAMETER_RULES = {
   "/api/v1/providers/{provider}/review": {provider: "provider"},
   "/api/v1/reachy/gestures/{gesture}/test": {gesture: "gesture"},
   "/api/v1/backups/{backup_id}/verify": {backup_id: "backup_handle"},
   "/api/v1/backups/{backup_id}/restore": {backup_id: "backup_handle"},
   "/api/v1/downloads/{one_time_token}": {one_time_token: "one_time_token"},
 } as const satisfies {
   readonly [P in OwnerPathWithPathParameters]: PathParameterRuleMapFor<P>;
 };
 
 const OWNER_READ_QUERY_PARAMETERS = {
+  "/api/v1/backups": {
+    cursor: {kind: "cursor"},
+  },
   "/api/v1/profiles": {
     active: {kind: "boolean"},
     cursor: {kind: "cursor"},
     limit: {kind: "limit", minimum: 1, maximum: 100},
     profile_class: {kind: "token", maximumLength: 64},
   },
   "/api/v1/memories": {
     consent_health: {kind: "list", maximumItems: 4, itemMaximumLength: 64},
     created_after: {kind: "date_time"},
     created_before: {kind: "date_time"},
@@ -826,20 +829,21 @@ export type OwnerClientAccessMode = "lan_https" | "loopback";
 export type OwnerDownloadArtifact = Readonly<{
   bytes: Uint8Array;
   filename: string;
   mediaType: "application/json" | "application/octet-stream";
 }>;
 
 type CommonTuntunClientOptions = Readonly<{
   baseOrigin: string;
   transport: (request: LoopbackTransportRequest) => Promise<Response>;
   idempotencyKey?: () => string;
+  onAuthenticationCleared?: () => void;
   requestTimeoutMs?: number;
   downloadTimeoutMs?: number;
 }>;
 
 export type LoopbackTuntunClientOptions = CommonTuntunClientOptions &
   Readonly<{
     accessMode?: "loopback";
     token: string;
     proofNonce: string;
     signProof: (input: LoopbackProofInput) => Promise<string>;
@@ -919,20 +923,21 @@ export function classifyOwnerBaseOrigin(value: string): OwnerClientAccessMode {
     return "lan_https";
   }
 }
 
 export class TuntunClient {
   readonly #baseOrigin: string;
   readonly #transport: (request: LoopbackTransportRequest) => Promise<Response>;
   readonly #idempotencyKey: () => string;
   readonly #requestTimeoutMs: number;
   readonly #downloadTimeoutMs: number;
+  readonly #onAuthenticationCleared: (() => void) | undefined;
   #auth: OwnerAuthState | null;
   #generation = 0;
   #requestTail: Promise<void> = Promise.resolve();
   #downloadTail: Promise<void> = Promise.resolve();
   #downloadQueueDepth = 0;
   readonly #activeDownloadControllers = new Set<AbortController>();
   readonly #downloadControllersWithHeaders = new Set<AbortController>();
   #logoutPending = false;
 
   constructor(options: TuntunClientOptions) {
@@ -956,22 +961,29 @@ export class TuntunClient {
       this.#auth = {
         mode: "loopback",
         proofNonce: requireOpaqueValue(options.proofNonce, "proof nonce"),
         signProof: options.signProof,
         token: requireOpaqueValue(options.token, "loopback token"),
       };
     }
     if (options.idempotencyKey !== undefined && typeof options.idempotencyKey !== "function") {
       throw new TypeError("idempotency key factory must be callable");
     }
+    if (
+      options.onAuthenticationCleared !== undefined &&
+      typeof options.onAuthenticationCleared !== "function"
+    ) {
+      throw new TypeError("authentication observer must be callable");
+    }
     this.#transport = options.transport;
     this.#idempotencyKey = options.idempotencyKey ?? (() => crypto.randomUUID());
+    this.#onAuthenticationCleared = options.onAuthenticationCleared;
     this.#requestTimeoutMs = requireRequestTimeoutMs(options.requestTimeoutMs);
     this.#downloadTimeoutMs = requireDownloadTimeoutMs(options.downloadTimeoutMs);
   }
 
   read<P extends OwnerJsonReadPath>(
     path: P,
     options?: RequestOptions<OperationFor<P, "GET">>,
   ): Promise<OwnerReadResponse<P>> {
     return this.request("GET", path, options);
   }
@@ -1438,23 +1450,31 @@ export class TuntunClient {
     });
   }
 
   clear(): void {
     this.#clearAuthentication(
       new TuntunClientProtocolError("session was cleared during download"),
     );
   }
 
   #clearAuthentication(reason: TuntunClientProtocolError): void {
+    const authenticationChanged = this.#auth !== null;
     this.#generation += 1;
     this.#auth = null;
     this.#abortActiveDownloads(reason);
+    if (authenticationChanged) {
+      try {
+        this.#onAuthenticationCleared?.();
+      } catch {
+        // Observation cannot replace the authentication-clearing outcome.
+      }
+    }
   }
 
   isAuthenticated(): boolean {
     return this.#auth !== null;
   }
 
   #abortActiveDownloads(reason: TuntunClientProtocolError): void {
     for (const controller of this.#activeDownloadControllers) {
       controller.abort(reason);
     }

## apps/admin/src/api/owner-console-client.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/api/owner-console-client.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
index a1f3ccd..f332f91 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/api/owner-console-client.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
@@ -239,36 +239,39 @@ export type AdminMutationRequest =
   | {
       method: "POST";
       path: "/api/v1/backups/{backup_id}/restore";
       pathParams: PathParameters<"/api/v1/backups/{backup_id}/restore", "post">;
       payload: PreparedMutationBody<"/api/v1/backups/{backup_id}/restore", "post">;
     };
 
 export type AdminApiClient = {
   activatePrivacyShield: () => Promise<PrivacyView>;
   authorityFreshMs: () => number;
+  backupPage: (cursor?: string | null) => Promise<AdminReadViews["backups"]>;
   capabilities: () => Promise<OwnerConsoleCapabilitiesView>;
   clearSession: () => void;
   completeStepUp: (
     required: StepUpRequired,
     response?: {pin?: string},
   ) => Promise<string>;
   downloadOneTime: (oneTimeToken: string) => Promise<OwnerDownloadArtifact>;
   isAuthenticated: () => boolean;
   loginWithPasskey: () => Promise<void>;
   logout: () => Promise<void>;
   mutate: <Result>(
     request: AdminMutationRequest,
     stepUp: (required: StepUpRequired) => Promise<string>,
   ) => Promise<Result>;
   read: <Key extends AdminReadKey>(key: Key) => Promise<AdminReadViews[Key]>;
   searchOwnerConsole: (query: string, limit?: number) => Promise<OwnerSearchView>;
+  sessionRevision: () => number;
+  subscribeSessionChanges: (listener: (revision: number) => void) => () => void;
   subscribeStatusEvents: (
     onEvent: (event: StatusEventView) => void,
     options?: {
       maxReconnects?: number;
       onStale?: (reason: StatusStreamStaleReason) => void;
       signal?: AbortSignal;
     },
   ) => () => void;
 };
 
@@ -291,58 +294,84 @@ export function createAdminApiClient(
 ): AdminApiClient {
   const fetchImpl = options.fetch ?? globalThis.fetch?.bind(globalThis);
   const baseOrigin = options.baseOrigin ?? currentLoopbackOrigin();
   const baseOriginAccessMode = classifyOwnerBaseOrigin(baseOrigin);
   const authorityFreshMs = AUTHORITY_FRESH_MS;
   let proofKey: ProofKeyState | null = null;
   let client: TuntunClient | null =
     options.initialSession === undefined
       ? null
       : clientFromSession(options.initialSession);
+  let sessionRevision = 0;
+  const sessionChangeListeners = new Set<(revision: number) => void>();
+
+  function publishSessionChange(): void {
+    sessionRevision += 1;
+    for (const listener of sessionChangeListeners) listener(sessionRevision);
+  }
+
+  function handleConcreteClientAuthenticationCleared(
+    clearedClient: TuntunClient,
+  ): void {
+    if (client !== clearedClient) return;
+    client = null;
+    proofKey = null;
+    publishSessionChange();
+  }
 
   function clientFromSession(session: LoopbackSessionView): TuntunClient {
     if (!isOwnerSessionView(session)) {
       throw new TuntunClientProtocolError("owner session is invalid");
     }
+    let concreteClient: TuntunClient | null = null;
+    const onAuthenticationCleared = () => {
+      if (concreteClient !== null) {
+        handleConcreteClientAuthenticationCleared(concreteClient);
+      }
+    };
     if (session.access_mode === "lan_https") {
       const csrfToken = session.csrf_token;
       if (typeof csrfToken !== "string") {
         throw new TuntunClientProtocolError("owner session is invalid");
       }
-      return new TuntunClient({
+      concreteClient = new TuntunClient({
         accessMode: "lan_https",
         baseOrigin,
         csrfToken,
         idempotencyKey: options.idempotencyKey,
+        onAuthenticationCleared,
         transport:
           options.fetch === undefined
             ? browserLanHttpsTransport(baseOrigin)
             : injectedLoopbackTransport(baseOrigin, fetchImpl),
       });
+      return concreteClient;
     }
     const proofNonce = session.proof_nonce;
     const token = session.loopback_token;
     if (typeof proofNonce !== "string" || typeof token !== "string") {
       throw new TuntunClientProtocolError("owner session is invalid");
     }
-    return new TuntunClient({
+    concreteClient = new TuntunClient({
       accessMode: "loopback",
       baseOrigin,
       idempotencyKey: options.idempotencyKey,
+      onAuthenticationCleared,
       proofNonce,
       signProof: options.signProof ?? defaultSignProof,
       token,
       transport:
         options.fetch === undefined
           ? browserLoopbackTransport(baseOrigin)
           : injectedLoopbackTransport(baseOrigin, fetchImpl),
     });
+    return concreteClient;
   }
 
   function requireClient(): TuntunClient {
     if (client === null) {
       throw new TuntunClientProtocolError("owner session is cleared");
     }
     return client;
   }
 
   async function defaultSignProof(input: LoopbackProofInput): Promise<string> {
@@ -374,46 +403,80 @@ export function createAdminApiClient(
         signal,
       });
       if (response.status !== 200) {
         throw new TuntunClientProtocolError("owner API request failed");
       }
       requireResponseMedia(response, "application/json");
       return readBoundedJson(response, 262_144, signal);
     });
   }
 
+  async function readBackupPage(
+    cursor?: string | null,
+  ): Promise<AdminReadViews["backups"]> {
+    const requestClient = requireClient();
+    let value: unknown;
+    try {
+      value = await requestClient.read(
+        "/api/v1/backups",
+        cursor === undefined || cursor === null ? undefined : {query: {cursor}},
+      );
+    } catch (error) {
+      if (client === requestClient && !requestClient.isAuthenticated()) {
+        client = null;
+        proofKey = null;
+        publishSessionChange();
+      }
+      throw error;
+    }
+    if (client !== requestClient || !requestClient.isAuthenticated()) {
+      throw new TuntunClientProtocolError(
+        "owner session changed during backup request",
+      );
+    }
+    return validateAdminRead("backups", value);
+  }
+
   return {
     async activatePrivacyShield() {
       const result = await requireClient().mutate(
         "POST",
         "/api/v1/privacy/activate",
         {body: {reason_code: "owner_console"}},
       );
       if (!isPrivacyView(result)) {
         throw new TuntunClientProtocolError("privacy response is invalid");
       }
       return result;
     },
     authorityFreshMs() {
       return authorityFreshMs;
     },
+    backupPage(cursor) {
+      return readBackupPage(cursor);
+    },
     async capabilities() {
       const result = await requireClient().read("/api/v1/capabilities");
       if (!isOwnerConsoleCapabilitiesView(result)) {
         throw new TuntunClientProtocolError("capabilities response is invalid");
       }
       return result;
     },
     clearSession() {
-      client?.clear();
-      client = null;
-      proofKey = null;
+      const concreteClient = client;
+      const sessionChanged = client !== null || proofKey !== null;
+      concreteClient?.clear();
+      if (client === concreteClient) {
+        client = null;
+        proofKey = null;
+        if (sessionChanged) publishSessionChange();
+      }
     },
     async completeStepUp(required, response = {}) {
       const authenticated = requireClient();
       if (required.required_assurance === "confirmed") {
         const grant = await authenticated.request(
           "POST",
           "/api/v1/auth/step-up/confirmation",
           {
             body: {
               idempotency_key: required.idempotency_key,
@@ -503,45 +566,61 @@ export function createAdminApiClient(
         assertion: encodeAssertion(credential),
         proof_public_key_p256_jwk_b64: await exportProofPublicKey(
           nextProofKey.publicKey,
         ),
       });
       if (!isOwnerSessionView(verified)) {
         throw new TuntunClientProtocolError("owner session is invalid");
       }
       proofKey = nextProofKey;
       client = clientFromSession(verified);
+      publishSessionChange();
     },
     async logout() {
+      const concreteClient = client;
+      const sessionChanged = client !== null || proofKey !== null;
       try {
-        await client?.logout();
+        await concreteClient?.logout();
       } finally {
-        client?.clear();
-        client = null;
-        proofKey = null;
+        concreteClient?.clear();
+        if (client === concreteClient) {
+          client = null;
+          proofKey = null;
+          if (sessionChanged) publishSessionChange();
+        }
       }
     },
     async mutate(request, stepUp) {
       return runC15Mutation(requireClient(), request, stepUp);
     },
     read(key) {
+      if (key === "backups") {
+        return readBackupPage() as Promise<AdminReadViews[typeof key]>;
+      }
       return readAdminView(requireClient(), key);
     },
     async searchOwnerConsole(query, limit = 8) {
       const result = await requireClient().read("/api/v1/search", {
         query: {limit, query},
       });
       if (!isOwnerSearchView(result)) {
         throw new TuntunClientProtocolError("search response is invalid");
       }
       return result;
     },
+    sessionRevision() {
+      return sessionRevision;
+    },
+    subscribeSessionChanges(listener) {
+      sessionChangeListeners.add(listener);
+      return () => sessionChangeListeners.delete(listener);
+    },
     subscribeStatusEvents(onEvent, optionsForStream = {}) {
       const controller = new AbortController();
       const accumulator = createStatusEventAccumulator();
       const outerSignal = optionsForStream.signal;
       const stop = () => controller.abort();
       const maxReconnects = normalizeReconnects(optionsForStream.maxReconnects);
       const seenEventIds: string[] = [];
       const seenEventIdSet = new Set<string>();
       let lastEventId: string | null = null;
       outerSignal?.addEventListener("abort", stop, {once: true});
@@ -1149,21 +1228,27 @@ const backupLifecycleStates = new Set([
   "restored",
   "verified",
   "verifying",
 ]);
 const backupIntegrityStates = new Set([
   "failed",
   "not_verified",
   "unavailable",
   "verified",
 ]);
-const lifecycleSizeBands = new Set(["empty", "large", "medium", "small"]);
+const backupSummaryCountBands = new Set(["few", "many", "none", "single"]);
+const backupSummarySizeBands = new Set(["empty", "large", "medium", "small"]);
+const backupConfirmationLabelPattern =
+  /^(?:backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}|post-deletion-[0-9a-f]{12}-[0-9a-f]{12})$/u;
+const backupHandlePattern = /^backh_v1_[A-Za-z0-9_]+$/u;
+const lifecycleCursorPattern = /^curh_v1_[A-Za-z0-9_]+$/u;
+const integrityHashPattern = /^[0-9a-f]{64}$/u;
 const profileClasses = new Set(["adult", "guest", "k2", "n1", "owner"]);
 const providerNames = new Set(["openai", "qwen"]);
 const providerAvailabilities = new Set([
   "disabled",
   "enabled",
   "pricing_required",
   "review_required",
   "unavailable",
 ]);
 const providerReviewStates = new Set([
@@ -1265,21 +1350,29 @@ function isValidAdminRead(key: AdminReadKey, value: unknown): boolean {
         hasExactKeys(value, ["access_mode", "lan_https", "updated_at"]) &&
         (value.access_mode === "loopback" || value.access_mode === "lan_https") &&
         (value.lan_https === null || isRecord(value.lan_https)) &&
         typeof value.updated_at === "string"
       );
     case "approvals":
       return isPagedItemsView(value, isApprovalSummaryView);
     case "audit":
       return isPagedItemsView(value, isAuditEventSummaryView);
     case "backups":
-      return isPagedItemsView(value, isBackupSummaryView);
+      return (
+        hasExactKeys(value, ["items", "next_cursor"]) &&
+        (value.next_cursor === null ||
+          (typeof value.next_cursor === "string" &&
+            value.next_cursor.length >= 16 &&
+            value.next_cursor.length <= 512 &&
+            lifecycleCursorPattern.test(value.next_cursor))) &&
+        isArrayOf(value.items, isBackupSummaryView)
+      );
     case "memories":
       return isPagedItemsView(value, isMemoryView);
     case "profiles":
       return (
         hasExactKeys(value, ["next_cursor", "profiles"]) &&
         isNullableString(value.next_cursor) &&
         isArrayOf(value.profiles, isProfileSummaryView)
       );
     case "budget":
       return (
@@ -1611,44 +1704,107 @@ function isAuditEventSummaryView(value: unknown): boolean {
     enumHas(auditCategories, value.category) &&
     enumHas(auditOutcomes, value.outcome) &&
     isString(value.reason_code) &&
     enumHas(auditIntegrityStates, value.integrity_state) &&
     isString(value.public_hash_hex)
   );
 }
 
 function isBackupSummaryView(value: unknown): boolean {
   if (!isRecord(value)) return false;
-  return (
-    hasExactKeys(value, [
+  if (
+    !hasExactKeys(value, [
       "backup_handle",
       "chunk_count_band",
       "completed_at",
       "confirmation_label",
       "created_at",
       "expires_at",
       "integrity_state",
       "manifest_hash_hex",
       "size_band",
       "state",
-    ]) &&
-    isString(value.backup_handle) &&
-    isString(value.confirmation_label) &&
-    enumHas(backupLifecycleStates, value.state) &&
-    isString(value.created_at) &&
-    isNullableString(value.completed_at) &&
-    isNullableString(value.expires_at) &&
-    enumHas(lifecycleSizeBands, value.size_band) &&
-    enumHas(countImpactBands, value.chunk_count_band) &&
-    enumHas(backupIntegrityStates, value.integrity_state) &&
-    isNullableString(value.manifest_hash_hex)
-  );
+    ]) ||
+    typeof value.backup_handle !== "string" ||
+    value.backup_handle.length < 16 ||
+    value.backup_handle.length > 128 ||
+    !backupHandlePattern.test(value.backup_handle) ||
+    !enumHas(backupLifecycleStates, value.state) ||
+    !isAwareRfc3339Timestamp(value.created_at) ||
+    (value.completed_at !== null && !isAwareRfc3339Timestamp(value.completed_at)) ||
+    (value.expires_at !== null && !isAwareRfc3339Timestamp(value.expires_at)) ||
+    !enumHas(backupIntegrityStates, value.integrity_state) ||
+    (value.manifest_hash_hex !== null &&
+      (typeof value.manifest_hash_hex !== "string" ||
+        !integrityHashPattern.test(value.manifest_hash_hex)))
+  ) {
+    return false;
+  }
+  const createdAt = Date.parse(value.created_at);
+  const completedAt = value.completed_at === null
+    ? null
+    : Date.parse(value.completed_at);
+  const expiresAt = value.expires_at === null ? null : Date.parse(value.expires_at);
+  if (completedAt !== null && completedAt < createdAt) return false;
+  if (
+    expiresAt !== null &&
+    (expiresAt <= createdAt || (completedAt !== null && expiresAt <= completedAt))
+  ) {
+    return false;
+  }
+  if (value.state === "expired" && expiresAt === null) return false;
+  if (
+    (value.state === "creating" || value.state === "verifying") &&
+    completedAt !== null
+  ) {
+    return false;
+  }
+  if (
+    value.state !== "creating" &&
+    value.state !== "verifying" &&
+    completedAt === null
+  ) {
+    return false;
+  }
+  if (
+    (value.state === "verified" ||
+      value.state === "restore_pending" ||
+      value.state === "restored") &&
+    value.integrity_state !== "verified"
+  ) {
+    return false;
+  }
+  const metadata = [
+    value.confirmation_label,
+    value.size_band,
+    value.chunk_count_band,
+  ];
+  const metadataMissing = metadata.some((item) => item === null);
+  if (metadataMissing) {
+    if (!metadata.every((item) => item === null)) return false;
+    const incompleteStateMatches =
+      (value.state === "creating" && value.integrity_state === "unavailable") ||
+      (value.state === "failed" && value.integrity_state === "failed");
+    return incompleteStateMatches && value.manifest_hash_hex === null;
+  }
+  if (
+    typeof value.confirmation_label !== "string" ||
+    !backupConfirmationLabelPattern.test(value.confirmation_label) ||
+    !enumHas(backupSummarySizeBands, value.size_band) ||
+    !enumHas(backupSummaryCountBands, value.chunk_count_band)
+  ) {
+    return false;
+  }
+  if (value.integrity_state === "verified") {
+    return value.manifest_hash_hex !== null;
+  }
+  return value.manifest_hash_hex === null;
 }
 
 function isProfileSummaryView(value: unknown): boolean {
   if (!isRecord(value)) return false;
   return (
     hasExactKeys(value, [
       "active",
       "consent_health",
       "display_label",
       "profile_class",

## apps/admin/src/api/owner-console-client.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/api/owner-console-client.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
index d0d36bc..4c1f458 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/api/owner-console-client.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
@@ -7,20 +7,47 @@ import {
   type LoopbackSessionView,
 } from "./owner-console-client";
 
 const token = "t".repeat(43);
 const csrfToken = "c".repeat(43);
 const initialNonce = "n".repeat(43);
 const secondNonce = "o".repeat(43);
 const thirdNonce = "p".repeat(43);
 const fourthNonce = "q".repeat(43);
 const fifthNonce = "r".repeat(43);
+const backupCursor = `curh_v1_${"A".repeat(116)}`;
+
+function deferred<T>() {
+  let resolve!: (value: T | PromiseLike<T>) => void;
+  let reject!: (reason?: unknown) => void;
+  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
+    resolve = resolvePromise;
+    reject = rejectPromise;
+  });
+  return {promise, reject, resolve};
+}
+
+function backupSummary(overrides: Record<string, unknown> = {}) {
+  return {
+    backup_handle: "backh_v1_backup_0001",
+    chunk_count_band: "few",
+    completed_at: "2026-09-20T09:03:00Z",
+    confirmation_label: "backup-2026-09-20",
+    created_at: "2026-09-20T09:00:00Z",
+    expires_at: null,
+    integrity_state: "not_verified",
+    manifest_hash_hex: null,
+    size_band: "small",
+    state: "available",
+    ...overrides,
+  };
+}
 
 function jsonResponse(status: number, value: unknown, nonce?: string): Response {
   return new Response(canonicalJson(value), {
     status,
     headers: {
       "Cache-Control": "no-store",
       "Content-Type": "application/json",
       ...(nonce === undefined ? {} : {"DPoP-Nonce": nonce}),
     },
   });
@@ -510,20 +537,365 @@ describe("owner console browser client", () => {
     vi.spyOn(globalThis, "fetch").mockImplementation(fetchImpl);
     const client = createAdminApiClient({
       baseOrigin: "http://127.0.0.1:4173",
       initialSession: session(),
       signProof: async () => "proof.signature",
     });
 
     await expect(client.read("profiles")).resolves.toEqual(profileList);
   });
 
+  it("loads first and cursor backup pages through exact signed URLs", async () => {
+    const calls: Array<Readonly<{url: string; init: RequestInit | undefined}>> = [];
+    const signedUrls: string[] = [];
+    const firstPage = {items: [backupSummary()], next_cursor: backupCursor};
+    const nextPage = {
+      items: [
+        backupSummary({
+          backup_handle: "backh_v1_backup_0002",
+          confirmation_label: "post-deletion-0123456789ab-cdef01234567",
+        }),
+      ],
+      next_cursor: null,
+    };
+    const fetchImpl: FetchLike = vi
+      .fn()
+      .mockImplementationOnce(async (input, init) => {
+        calls.push({url: String(input), init});
+        return jsonResponse(200, firstPage, secondNonce);
+      })
+      .mockImplementationOnce(async (input, init) => {
+        calls.push({url: String(input), init});
+        return jsonResponse(200, nextPage, thirdNonce);
+      });
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: fetchImpl,
+      initialSession: session(),
+      signProof: async (input) => {
+        signedUrls.push(input.url);
+        return "proof.signature";
+      },
+    });
+
+    const first = await client.backupPage();
+    const next = await client.backupPage(first.next_cursor);
+
+    expect(first).toEqual(firstPage);
+    expect(next).toEqual(nextPage);
+    expect(calls.map(({url}) => url)).toEqual([
+      "http://127.0.0.1:4173/api/v1/backups",
+      `http://127.0.0.1:4173/api/v1/backups?cursor=${backupCursor}`,
+    ]);
+    expect(signedUrls).toEqual(calls.map(({url}) => url));
+  });
+
+  it("omits absent and null backup cursors and keeps read(backups) compatible", async () => {
+    const calls: string[] = [];
+    const page = {items: [], next_cursor: null};
+    const fetchImpl: FetchLike = vi.fn(async (input) => {
+      calls.push(String(input));
+      return jsonResponse(
+        200,
+        page,
+        calls.length === 1 ? secondNonce : calls.length === 2 ? thirdNonce : fourthNonce,
+      );
+    });
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: fetchImpl,
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+
+    await expect(client.backupPage()).resolves.toEqual(page);
+    await expect(client.backupPage(null)).resolves.toEqual(page);
+    await expect(client.read("backups")).resolves.toEqual(page);
+    expect(calls).toEqual([
+      "http://127.0.0.1:4173/api/v1/backups",
+      "http://127.0.0.1:4173/api/v1/backups",
+      "http://127.0.0.1:4173/api/v1/backups",
+    ]);
+  });
+
+  it("accepts coherent unavailable backup summaries and exact post-deletion labels", async () => {
+    const page = {
+      items: [
+        backupSummary({
+          chunk_count_band: null,
+          completed_at: null,
+          confirmation_label: null,
+          integrity_state: "unavailable",
+          size_band: null,
+          state: "creating",
+        }),
+        backupSummary({
+          backup_handle: "backh_v1_backup_0002",
+          chunk_count_band: null,
+          confirmation_label: null,
+          integrity_state: "failed",
+          size_band: null,
+          state: "failed",
+        }),
+        backupSummary({
+          backup_handle: "backh_v1_backup_0003",
+          confirmation_label: "post-deletion-0123456789ab-cdef01234567",
+        }),
+      ],
+      next_cursor: null,
+    };
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: vi.fn(async () => jsonResponse(200, page, secondNonce)),
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+
+    await expect(client.backupPage()).resolves.toEqual(page);
+  });
+
+  it("accepts public DTO legacy bands and temporally valid expiry metadata", async () => {
+    const page = {
+      items: [
+        backupSummary({chunk_count_band: "none", size_band: "empty"}),
+        backupSummary({
+          backup_handle: "backh_v1_backup_expired_0002",
+          expires_at: "2026-09-20T10:00:00Z",
+          state: "expired",
+        }),
+      ],
+      next_cursor: null,
+    };
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: vi.fn(async () => jsonResponse(200, page, secondNonce)),
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+
+    await expect(client.backupPage()).resolves.toEqual(page);
+  });
+
+  it("rejects malformed, oversized, and incoherent backup pages", async () => {
+    const missingLabel: Record<string, unknown> = backupSummary();
+    delete missingLabel.confirmation_label;
+    const invalidItems = [
+      missingLabel,
+      backupSummary({confirmation_label: "unknown-label"}),
+      backupSummary({confirmation_label: "post-deletion-0123456789AB-cdef01234567"}),
+      backupSummary({completed_at: null}),
+      backupSummary({
+        completed_at: "2026-09-20T08:59:59Z",
+      }),
+      backupSummary({
+        completed_at: "2026-09-20T09:03:00Z",
+        state: "creating",
+      }),
+      backupSummary({confirmation_label: null}),
+      backupSummary({backup_handle: "backh_v1_A"}),
+      backupSummary({expires_at: "not-a-time"}),
+      backupSummary({expires_at: "2026-09-20T08:59:59Z"}),
+      backupSummary({expires_at: "2026-09-20T09:02:59Z"}),
+      backupSummary({state: "expired"}),
+      backupSummary({
+        chunk_count_band: null,
+        confirmation_label: null,
+        integrity_state: "unavailable",
+        size_band: null,
+        state: "available",
+      }),
+      backupSummary({
+        chunk_count_band: null,
+        confirmation_label: null,
+        integrity_state: "failed",
+        manifest_hash_hex: "0".repeat(64),
+        size_band: null,
+        state: "failed",
+      }),
+    ];
+    const pages = [
+      ...invalidItems.map((item) => ({items: [item], next_cursor: null})),
+      {
+        items: Array.from({length: 101}, (_, index) =>
+          backupSummary({backup_handle: `backh_v1_backup_${String(index).padStart(4, "0")}`}),
+        ),
+        next_cursor: null,
+      },
+    ];
+
+    for (const page of pages) {
+      const client = createAdminApiClient({
+        baseOrigin: "http://127.0.0.1:4173",
+        fetch: vi.fn(async () => jsonResponse(200, page, secondNonce)),
+        initialSession: session(),
+        signProof: async () => "proof.signature",
+      });
+      await expect(client.backupPage(), JSON.stringify(page)).rejects.toThrow(
+        "backups response is invalid",
+      );
+    }
+  });
+
+  it("rejects a backup page that completes after the concrete request client is replaced", async () => {
+    Object.defineProperty(window.navigator, "credentials", {
+      configurable: true,
+      value: {get: vi.fn().mockResolvedValue(credential())},
+    });
+    const pendingBackup = deferred<Response>();
+    const fetchImpl: FetchLike = vi.fn(async (input) => {
+      const url = String(input);
+      if (url.endsWith("/api/v1/backups")) return pendingBackup.promise;
+      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
+        return jsonResponse(200, passkeyOptions());
+      }
+      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
+        return jsonResponse(200, session());
+      }
+      throw new Error(`unexpected URL ${url}`);
+    });
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: fetchImpl,
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+
+    const latePage = client.backupPage();
+    await vi.waitFor(() => expect(fetchImpl).toHaveBeenCalledOnce());
+    await client.loginWithPasskey();
+    pendingBackup.resolve(
+      jsonResponse(200, {items: [backupSummary()], next_cursor: null}, secondNonce),
+    );
+
+    await expect(latePage).rejects.toThrow(
+      "owner session changed during backup request",
+    );
+  });
+
+  it("ignores a late authentication failure from a replaced concrete client", async () => {
+    Object.defineProperty(window.navigator, "credentials", {
+      configurable: true,
+      value: {get: vi.fn().mockResolvedValue(credential())},
+    });
+    const pendingBackup = deferred<Response>();
+    const fetchImpl: FetchLike = vi.fn(async (input) => {
+      const url = String(input);
+      if (url.endsWith("/api/v1/backups")) return pendingBackup.promise;
+      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
+        return jsonResponse(200, passkeyOptions());
+      }
+      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
+        return jsonResponse(200, session());
+      }
+      throw new Error(`unexpected URL ${url}`);
+    });
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: fetchImpl,
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+    const revisions: number[] = [];
+    client.subscribeSessionChanges((revision) => revisions.push(revision));
+
+    const latePage = client.backupPage();
+    await vi.waitFor(() => expect(fetchImpl).toHaveBeenCalledOnce());
+    await client.loginWithPasskey();
+    pendingBackup.reject(new Error("old client transport failed"));
+
+    await expect(latePage).rejects.toThrow(
+      "request outcome is ambiguous; session is cleared",
+    );
+    expect(client.isAuthenticated()).toBe(true);
+    expect(client.sessionRevision()).toBe(1);
+    expect(revisions).toEqual([1]);
+  });
+
+  it("publishes monotonic in-memory session revisions for clear and client replacement", async () => {
+    Object.defineProperty(window.navigator, "credentials", {
+      configurable: true,
+      value: {get: vi.fn().mockResolvedValue(credential())},
+    });
+    const fetchImpl: FetchLike = vi.fn(async (input) => {
+      const url = String(input);
+      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
+        return jsonResponse(200, passkeyOptions());
+      }
+      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
+        return jsonResponse(200, session());
+      }
+      throw new Error(`unexpected URL ${url}`);
+    });
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: fetchImpl,
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+    const revisions: number[] = [];
+    const unsubscribe = client.subscribeSessionChanges((revision) => {
+      revisions.push(revision);
+    });
+
+    expect(client.sessionRevision()).toBe(0);
+    client.clearSession();
+    expect(client.sessionRevision()).toBe(1);
+    await client.loginWithPasskey();
+    expect(client.sessionRevision()).toBe(2);
+    expect(revisions).toEqual([1, 2]);
+
+    unsubscribe();
+    client.clearSession();
+    expect(client.sessionRevision()).toBe(3);
+    expect(revisions).toEqual([1, 2]);
+  });
+
+  it("publishes one revision for logout and backup transport invalidation", async () => {
+    const logoutClient = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: vi.fn(async () => new Response(null, {
+        status: 204,
+        headers: {
+          "Cache-Control": "no-store",
+          "DPoP-Nonce": secondNonce,
+        },
+      })),
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+    const logoutRevisions: number[] = [];
+    logoutClient.subscribeSessionChanges((revision) => logoutRevisions.push(revision));
+
+    await logoutClient.logout();
+    logoutClient.clearSession();
+    expect(logoutRevisions).toEqual([1]);
+
+    const failedBackupClient = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: vi.fn(async () => {
+        throw new Error("backup transport failed");
+      }),
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+    const backupRevisions: number[] = [];
+    failedBackupClient.subscribeSessionChanges((revision) => {
+      backupRevisions.push(revision);
+    });
+
+    await expect(failedBackupClient.backupPage()).rejects.toThrow(
+      "request outcome is ambiguous; session is cleared",
+    );
+    failedBackupClient.clearSession();
+    expect(backupRevisions).toEqual([1]);
+  });
+
   it("reads and validates the composed passkey inventory route", async () => {
     Object.defineProperty(window, "location", {
       configurable: true,
       value: new URL("http://127.0.0.1:4173/"),
     });
     const passkeyList = {
       passkeys: [
         {
           capability: "owner_admin",
           created_at: "2026-08-27T09:00:00Z",

## apps/admin/src/app.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/app.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
index e8f3d24..2a60753 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/app.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
@@ -23,20 +23,24 @@ import {
 import {isPrivateLanHost} from "./api/client";
 import {
   formatMessage,
   formatSgdMicrosExactForLocale,
   formatSgdMicrosForLocale,
   formatTimestampForLocale,
   type Locale,
   type MessageKey,
 } from "./i18n";
 import {LanguageControl} from "./language-control";
+import {
+  BackupPagingController,
+  type BackupPagingView,
+} from "./backup-paging";
 import "./styles/global.css";
 
 export type {ManagementViews} from "./api/owner-console-client";
 
 type RouteId =
   | "home"
   | "family"
   | "approvals"
   | "people-identity"
   | "memory"
@@ -118,40 +122,46 @@ type SearchResource = {
   query: string;
   status: "idle" | "loading" | "ready" | "unavailable";
 };
 
 export type AdminClient = Pick<AdminApiClient, "read"> &
   Partial<
     Pick<
       AdminApiClient,
       | "activatePrivacyShield"
       | "authorityFreshMs"
+      | "backupPage"
       | "capabilities"
       | "completeStepUp"
       | "isAuthenticated"
       | "mutate"
       | "searchOwnerConsole"
+      | "sessionRevision"
+      | "subscribeSessionChanges"
       | "subscribeStatusEvents"
     >
   >;
 
 type AppProps = {
   activatePrivacyShield?: () => Promise<OwnerConsoleSnapshot>;
   initialSnapshot?: OwnerConsoleSnapshot;
   initialCapabilities?: OwnerConsoleCapabilitiesView;
   initialManagementViews?: Partial<ManagementViews>;
   adminClient?: AdminClient;
   locale?: Locale;
   onLocaleChange?: (locale: Locale) => void;
   onLogout?: () => void;
 };
 
+type BackupSummary = ManagementViews["backups"]["items"][number];
+type RestorableBackupSummary = BackupSummary & {confirmation_label: string};
+
 const routes: Array<{id: RouteId; labelKey: MessageKey}> = [
   {id: "home", labelKey: "route.home"},
   {id: "family", labelKey: "route.family"},
   {id: "approvals", labelKey: "route.approvals"},
   {id: "people-identity", labelKey: "route.peopleIdentity"},
   {id: "memory", labelKey: "route.memory"},
   {id: "ai-budget", labelKey: "route.aiBudget"},
   {id: "reachy-offline", labelKey: "route.reachyOffline"},
   {id: "privacy", labelKey: "route.privacy"},
   {id: "privacy-access", labelKey: "route.privacyAccess"},
@@ -178,21 +188,21 @@ const rfc3339TimestampPattern =
   /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(Z|([+-])(\d{2}):(\d{2}))$/;
 const maxObservedClockSkewMs = 5 * 60 * 1000;
 
 const managementResourceKeys = Object.keys(
   managementResourcePaths,
 ) as ManagementKey[];
 const routeManagementResourceKeys = {
   "ai-budget": ["budget", "providers", "searchStatus"],
   approvals: ["approvals"],
   audit: ["audit"],
-  backups: ["backups"],
+  backups: [],
   family: [],
   home: [],
   memory: ["memories"],
   "people-identity": ["profiles"],
   privacy: ["privacy"],
   "privacy-access": ["privacy", "access", "passkeys"],
   "reachy-offline": ["reachy", "offline"],
   system: [],
 } as const satisfies Record<RouteId, readonly ManagementKey[]>;
 const emptyManagementViews: Partial<ManagementViews> = {};
@@ -255,21 +265,21 @@ export function App({
       : {data: initialCapabilities, status: "ready"},
   );
   const [activationPending, setActivationPending] = useState(false);
   const [statusNotice, setStatusNotice] = useState<StatusNotice>(
     snapshot === null
       ? {kind: "message", key: "status.coreNotConnected"}
       : {kind: "message", key: "status.coreEvidenceLoaded"},
   );
   const [budgetDraft, setBudgetDraft] = useState("");
   const [restoreTarget, setRestoreTarget] = useState<
-    ManagementViews["backups"]["items"][number] | null
+    RestorableBackupSummary | null
   >(null);
   const [restoreConfirmation, setRestoreConfirmation] = useState("");
   const [pendingStepUp, setPendingStepUp] = useState<PendingStepUp | null>(null);
   const [searchQuery, setSearchQuery] = useState("");
   const [searchResource, setSearchResource] = useState<SearchResource>({
     data: null,
     query: "",
     status: "idle",
   });
   const [stepUpPinDraft, setStepUpPinDraft] = useState("");
@@ -378,20 +388,25 @@ export function App({
           if (abortController.signal.aborted) return;
           setManagement((current) => ({
             ...current,
             [key]: {data: null, status: "unavailable"},
           }));
         });
     }
     return () => abortController.abort();
   }, [adminClient, authenticated, initialManagementViews, route]);
 
+  useEffect(() => {
+    setRestoreTarget(null);
+    setRestoreConfirmation("");
+  }, [adminClient, authenticated, route]);
+
   useEffect(() => {
     if (
       !authenticated ||
       !statusEventsAvailable ||
       adminClient.subscribeStatusEvents === undefined
     ) {
       return undefined;
     }
     return adminClient.subscribeStatusEvents(
       (event) => {
@@ -750,37 +765,49 @@ export function App({
             locale={locale}
             mutationAvailable={mutationAvailable}
             onRunMutation={runPreparedMutation}
             passkeys={management.passkeys}
             privacy={management.privacy}
             access={management.access}
             t={t}
           />
         )}
         {route === "backups" && (
-          <BackupsView
-            actionAuthorityFresh={actionAuthorityFresh}
-            locale={locale}
-            mutationAvailable={mutationAvailable}
-            onRunMutation={runPreparedMutation}
-            resource={management.backups}
-            restoreConfirmation={restoreConfirmation}
-            restoreTarget={restoreTarget}
-            onConfirmationChange={setRestoreConfirmation}
-            onOpenRestore={(backup) => {
-              restoreOpenerRef.current = activeElementOrNull();
-              setRestoreTarget(backup);
+          <BackupPagingController
+            authenticated={authenticated}
+            client={adminClient}
+            initialPage={initialManagementViews.backups}
+            onPageChange={() => {
+              setRestoreTarget(null);
               setRestoreConfirmation("");
             }}
-            onCloseRestore={closeRestoreDialog}
-            t={t}
-          />
+          >
+            {(paging) => (
+              <BackupsView
+                actionAuthorityFresh={actionAuthorityFresh}
+                locale={locale}
+                mutationAvailable={mutationAvailable}
+                onRunMutation={runPreparedMutation}
+                paging={paging}
+                restoreConfirmation={restoreConfirmation}
+                restoreTarget={restoreTarget}
+                onConfirmationChange={setRestoreConfirmation}
+                onOpenRestore={(backup) => {
+                  restoreOpenerRef.current = activeElementOrNull();
+                  setRestoreTarget(backup);
+                  setRestoreConfirmation("");
+                }}
+                onCloseRestore={closeRestoreDialog}
+                t={t}
+              />
+            )}
+          </BackupPagingController>
         )}
         {route === "audit" && (
           <AuditView
             actionAuthorityFresh={actionAuthorityFresh}
             locale={locale}
             mutationAvailable={mutationAvailable}
             onRunMutation={runPreparedMutation}
             resource={management.audit}
             t={t}
           />
@@ -2231,41 +2258,48 @@ function PrivacyAccessView({
                 </div>
               )
             )}
           </section>
         </div>
       )}
     </section>
   );
 }
 
+function asRestorableBackup(backup: BackupSummary): RestorableBackupSummary {
+  if (backup.confirmation_label === null) {
+    throw new Error("backup confirmation label is unavailable");
+  }
+  return backup as RestorableBackupSummary;
+}
+
 function BackupsView({
   actionAuthorityFresh,
   locale,
   mutationAvailable,
   onRunMutation,
-  resource,
+  paging,
   restoreTarget,
   restoreConfirmation,
   onOpenRestore,
   onCloseRestore,
   onConfirmationChange,
   t,
 }: {
   actionAuthorityFresh: boolean;
   locale: Locale;
   mutationAvailable: (path: AdminMutationRequest["path"]) => boolean;
   onRunMutation: RunPreparedMutation;
-  resource: ManagementResource<"backups">;
-  restoreTarget: ManagementViews["backups"]["items"][number] | null;
+  paging: BackupPagingView;
+  restoreTarget: RestorableBackupSummary | null;
   restoreConfirmation: string;
-  onOpenRestore: (backup: ManagementViews["backups"]["items"][number]) => void;
+  onOpenRestore: (backup: RestorableBackupSummary) => void;
   onCloseRestore: () => void;
   onConfirmationChange: (value: string) => void;
   t: Translate;
 }) {
   const restoreInputRef = useRef<HTMLInputElement | null>(null);
   const createAvailable = mutationAvailable("/api/v1/backups");
   const verifyAvailable = mutationAvailable("/api/v1/backups/{backup_id}/verify");
   const restoreAvailable = mutationAvailable("/api/v1/backups/{backup_id}/restore");
   const writeControlsAvailable = createAvailable || verifyAvailable || restoreAvailable;
 
@@ -2305,45 +2339,64 @@ function BackupsView({
                 method: "POST",
                 path: "/api/v1/backups",
                 payload: {scope: "owner_private_data"},
               });
             }}
           >
             {t("action.createBackup")}
           </button>
         </div>
       )}
-      <ResourceMessage resources={[resource]} t={t} />
-      {resource.status === "ready" && resource.data !== null && (
+      {paging.pending && paging.page === null && (
+        <p className="muted-copy" role="status">{t("common.loadingOwnerApi")}</p>
+      )}
+      {paging.failed && paging.page === null && (
+        <p className="unavailable-state" role="alert">
+          {t("common.ownerApiUnavailable")}
+        </p>
+      )}
+      {paging.failed && paging.page !== null && (
+        <p className="unavailable-state" role="alert">
+          {t("backups.pageLoadFailed")}
+        </p>
+      )}
+      {paging.failed && (
+        <div className="toolbar-row">
+          <button type="button" disabled={paging.pending} onClick={paging.retry}>
+            {t("backups.retry")}
+          </button>
+        </div>
+      )}
+      {paging.page !== null && (
         <div className="management-stack">
-          {resource.data.items.length === 0 ? (
+          {paging.page.items.length === 0 ? (
             <p className="muted-copy">{t("backups.empty")}</p>
           ) : (
-            resource.data.items.map((backup) => (
+            paging.page.items.map((backup) => (
               <article className="management-card" key={backup.backup_handle}>
                 <div className="card-head">
                   <div>
                     <p className="eyebrow">{backup.state}</p>
-                    <h3>{backup.confirmation_label}</h3>
+                    <h3>{backup.confirmation_label ?? t("common.unavailable")}</h3>
                   </div>
                   <span className={`state-pill ${backup.integrity_state}`}>
                     {backup.integrity_state}
                   </span>
                 </div>
                 <dl className="detail-grid">
                   <div>
-                    <dt>{t("common.size")}</dt>
-                    <dd>{backup.size_band}</dd>
+                    <dt>{t("backups.contentSize")}</dt>
+                    <dd>{backup.size_band ?? t("common.unavailable")}</dd>
                   </div>
                   <div>
                     <dt>{t("common.chunks")}</dt>
-                    <dd>{backup.chunk_count_band}</dd>
+                    <dd>{backup.chunk_count_band ?? t("common.unavailable")}</dd>
                   </div>
                   <div>
                     <dt>{t("common.created")}</dt>
                     <dd>{formatTimestamp(locale, backup.created_at)}</dd>
                   </div>
                 </dl>
                 {(verifyAvailable || restoreAvailable) && (
                   <div className="action-row">
                     {verifyAvailable && (
                       <button
@@ -2352,35 +2405,51 @@ function BackupsView({
                         onClick={() => {
                           void onRunMutation({
                             action: t("action.verifyBackupRequest"),
                             method: "POST",
                             path: "/api/v1/backups/{backup_id}/verify",
                             pathParams: {backup_id: backup.backup_handle},
                             payload: {},
                           });
                         }}
                       >
-                        {t("action.verifyBackup", {label: backup.confirmation_label})}
+                        {backup.confirmation_label === null
+                          ? t("action.verifyBackupRequest")
+                          : t("action.verifyBackup", {label: backup.confirmation_label})}
                       </button>
                     )}
-                    {restoreAvailable && (
-                      <button type="button" onClick={() => onOpenRestore(backup)}>
+                    {restoreAvailable && backup.confirmation_label !== null && (
+                      <button
+                        type="button"
+                        onClick={() => onOpenRestore(asRestorableBackup(backup))}
+                      >
                         {t("action.restore", {label: backup.confirmation_label})}
                       </button>
                     )}
                   </div>
                 )}
               </article>
             ))
           )}
         </div>
       )}
+      <div className="toolbar-row" aria-label={t("backups.pagination")}>
+        <button type="button" disabled={!paging.canFirst} onClick={paging.first}>
+          {t("backups.first")}
+        </button>
+        <button type="button" disabled={!paging.canBack} onClick={paging.back}>
+          {t("backups.back")}
+        </button>
+        <button type="button" disabled={!paging.canNext} onClick={paging.next}>
+          {t("backups.next")}
+        </button>
+      </div>
       {restoreTarget !== null && (
         <div
           aria-labelledby="restore-dialog-title"
           aria-modal="true"
           className="modal-panel"
           onKeyDownCapture={(event) => handleDialogKeyDown(event, onCloseRestore)}
           onKeyDown={(event) => handleDialogKeyDown(event, onCloseRestore)}
           role="dialog"
         >
           <h3 id="restore-dialog-title">{t("backups.confirmRestore")}</h3>
@@ -2395,20 +2464,26 @@ function BackupsView({
           />
           <div className="action-row">
             <button
               type="button"
               disabled={
                 !restoreAvailable ||
                 !actionAuthorityFresh ||
                 restoreConfirmation !== restoreTarget.confirmation_label
               }
               onClick={() => {
+                if (
+                  restoreTarget.confirmation_label === null ||
+                  restoreConfirmation !== restoreTarget.confirmation_label
+                ) {
+                  return;
+                }
                 void onRunMutation({
                   action: t("action.restore", {
                     label: restoreTarget.confirmation_label,
                   }),
                   method: "POST",
                   path: "/api/v1/backups/{backup_id}/restore",
                   pathParams: {backup_id: restoreTarget.backup_handle},
                   payload: {exact_label: restoreTarget.confirmation_label},
                 });
               }}

## apps/admin/src/app.test.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/app.test.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
index ef0e7d9..d7fafcb 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/app.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
@@ -9,23 +9,26 @@ import {
 } from "@testing-library/react";
 import {afterEach, describe, expect, it, vi} from "vitest";
 import {
   App,
   classifyRouteOrigin,
   type AdminClient,
   type ManagementViews,
   type OwnerConsoleSnapshot,
 } from "./app";
 import type {
+  FetchLike,
+  LoopbackSessionView,
   OwnerConsoleCapabilitiesView,
   OwnerSearchView,
 } from "./api/owner-console-client";
+import {createAdminApiClient} from "./api/owner-console-client";
 import type {StatusEventView} from "./api/status-events";
 
 afterEach(() => {
   cleanup();
   vi.useRealTimers();
   window.history.replaceState(null, "", "/");
 });
 
 function freshSnapshot(
   overrides: Partial<OwnerConsoleSnapshot> = {},
@@ -57,20 +60,88 @@ function unavailableAdminClient() {
   return {
     isAuthenticated: vi.fn(() => true),
     read: vi.fn().mockRejectedValue(new Error("Owner API unavailable")),
   };
 }
 
 function neverRead(): AdminClient["read"] {
   return vi.fn(() => new Promise(() => {})) as unknown as AdminClient["read"];
 }
 
+function deferred<T>() {
+  let resolve!: (value: T | PromiseLike<T>) => void;
+  let reject!: (reason?: unknown) => void;
+  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
+    resolve = resolvePromise;
+    reject = rejectPromise;
+  });
+  return {promise, reject, resolve};
+}
+
+function backupPage(
+  label: string | null,
+  nextCursor: string | null,
+  index = 1,
+): ManagementViews["backups"] {
+  const metadataAvailable = label !== null;
+  return {
+    items: [
+      {
+        backup_handle: `backh_v1_backup_${String(index).padStart(4, "0")}`,
+        chunk_count_band: metadataAvailable ? "few" : null,
+        completed_at: metadataAvailable ? "2026-09-20T09:03:00Z" : null,
+        confirmation_label: label,
+        created_at: "2026-09-20T09:00:00Z",
+        expires_at: null,
+        integrity_state: metadataAvailable ? "not_verified" : "unavailable",
+        manifest_hash_hex: null,
+        size_band: metadataAvailable ? "small" : null,
+        state: metadataAvailable ? "available" : "creating",
+      },
+    ],
+    next_cursor: nextCursor,
+  };
+}
+
+function canonicalJson(value: unknown): string {
+  if (
+    value === null ||
+    typeof value === "boolean" ||
+    typeof value === "number" ||
+    typeof value === "string"
+  ) {
+    return JSON.stringify(value);
+  }
+  if (Array.isArray(value)) {
+    return `[${value.map((item) => canonicalJson(item)).join(",")}]`;
+  }
+  if (typeof value === "object" && value !== null) {
+    const record = value as Record<string, unknown>;
+    return `{${Object.keys(record)
+      .sort()
+      .map((key) => `${JSON.stringify(key)}:${canonicalJson(record[key])}`)
+      .join(",")}}`;
+  }
+  throw new TypeError("test fixture must be JSON");
+}
+
+function authenticatedSession(): LoopbackSessionView {
+  return {
+    absolute_expires_at: "2026-09-20T10:00:00Z",
+    access_mode: "loopback",
+    csrf_token: null,
+    idle_expires_at: "2026-09-20T09:30:00Z",
+    loopback_token: "t".repeat(43),
+    proof_nonce: "n".repeat(43),
+  };
+}
+
 function readOnlyCapabilities(
   overrides: Partial<OwnerConsoleCapabilitiesView> = {},
 ): OwnerConsoleCapabilitiesView {
   return {
     access_mode: "loopback",
     event_stream_paths: [],
     feature_manifest_available: false,
     generated_at: "2026-08-27T09:00:00Z",
     lan_https_available: false,
     mutation_paths: [],
@@ -1043,20 +1114,551 @@ describe("App", () => {
     expect(closeAction).toHaveFocus();
     fireEvent.keyDown(closeAction, {key: "Tab"});
     expect(restoreInput).toHaveFocus();
     fireEvent.keyDown(restoreInput, {key: "Escape"});
     await waitFor(() => {
       expect(dialog).not.toBeInTheDocument();
       expect(opener).toHaveFocus();
     });
   });
 
+  it("replaces backup pages and navigates with exact Next, Back, and First cursors", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    const first = deferred<ManagementViews["backups"]>();
+    const next = deferred<ManagementViews["backups"]>();
+    const calls: Array<string | null | undefined> = [];
+    const backupPageRequest = vi.fn((cursor?: string | null) => {
+      calls.push(cursor);
+      if (calls.length === 1) return first.promise;
+      if (calls.length === 2) return next.promise;
+      return Promise.resolve(
+        cursor === null || cursor === undefined
+          ? backupPage("backup-first", "curh_v1_NEXTCURSOR0001", 1)
+          : backupPage("backup-next", null, 2),
+      );
+    });
+    const client: AdminClient = {
+      backupPage: backupPageRequest,
+      isAuthenticated: vi.fn(() => true),
+      read: neverRead(),
+    };
+    render(<App adminClient={client} initialCapabilities={readOnlyCapabilities()} />);
+
+    await waitFor(() => expect(backupPageRequest).toHaveBeenCalledWith(undefined));
+    expect(screen.getByRole("button", {name: "Next"})).toBeDisabled();
+    first.resolve(backupPage("backup-first", "curh_v1_NEXTCURSOR0001", 1));
+    expect(await screen.findByText("backup-first")).toBeVisible();
+
+    fireEvent.click(screen.getByRole("button", {name: "Next"}));
+    expect(backupPageRequest).toHaveBeenLastCalledWith("curh_v1_NEXTCURSOR0001");
+    expect(screen.getByRole("button", {name: "Next"})).toBeDisabled();
+    expect(screen.getByRole("button", {name: "Back"})).toBeDisabled();
+    expect(screen.getByText("backup-first")).toBeVisible();
+    next.resolve(backupPage("backup-next", null, 2));
+    expect(await screen.findByText("backup-next")).toBeVisible();
+    expect(screen.queryByText("backup-first")).toBeNull();
+    expect(screen.getByRole("button", {name: "Next"})).toBeDisabled();
+
+    fireEvent.click(screen.getByRole("button", {name: "Back"}));
+    await waitFor(() => expect(backupPageRequest).toHaveBeenLastCalledWith(null));
+    expect(await screen.findByText("backup-first")).toBeVisible();
+    fireEvent.click(screen.getByRole("button", {name: "Next"}));
+    expect(await screen.findByText("backup-next")).toBeVisible();
+    fireEvent.click(screen.getByRole("button", {name: "First"}));
+    await waitFor(() => expect(backupPageRequest).toHaveBeenLastCalledWith(null));
+    expect(await screen.findByText("backup-first")).toBeVisible();
+    expect(calls).toEqual([
+      undefined,
+      "curh_v1_NEXTCURSOR0001",
+      null,
+      "curh_v1_NEXTCURSOR0001",
+      null,
+    ]);
+  });
+
+  it("retains the displayed backup page on failure and retries the exact cursor", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    const failedNext = deferred<ManagementViews["backups"]>();
+    const backupPageRequest = vi
+      .fn()
+      .mockResolvedValueOnce(backupPage("backup-current", "curh_v1_RETRYCURSOR001", 1))
+      .mockImplementationOnce(() => failedNext.promise)
+      .mockResolvedValueOnce(backupPage("backup-retried", null, 2));
+    render(
+      <App
+        adminClient={{
+          backupPage: backupPageRequest,
+          isAuthenticated: vi.fn(() => true),
+          read: neverRead(),
+        }}
+        initialCapabilities={readOnlyCapabilities()}
+      />,
+    );
+
+    expect(await screen.findByText("backup-current")).toBeVisible();
+    fireEvent.click(screen.getByRole("button", {name: "Next"}));
+    failedNext.reject(new Error("offline"));
+    expect(
+      await screen.findByText(
+        "Could not load this backup page. The current page is still shown.",
+      ),
+    ).toBeVisible();
+    expect(screen.getByText("backup-current")).toBeVisible();
+    fireEvent.click(screen.getByRole("button", {name: "Retry"}));
+    expect(await screen.findByText("backup-retried")).toBeVisible();
+    expect(backupPageRequest.mock.calls.map(([cursor]) => cursor)).toEqual([
+      undefined,
+      "curh_v1_RETRYCURSOR001",
+      "curh_v1_RETRYCURSOR001",
+    ]);
+  });
+
+  it("bounds backup cursor history at 32 entries while keeping First available", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    const request = vi.fn(async (cursor?: string | null) => {
+      const index = cursor === undefined || cursor === null
+        ? 0
+        : Number(cursor.replace("curh_v1_CURSOR", ""));
+      return backupPage(
+        `backup-${index}`,
+        index < 33 ? `curh_v1_CURSOR${index + 1}` : null,
+        index + 1,
+      );
+    });
+    render(
+      <App
+        adminClient={{
+          backupPage: request,
+          isAuthenticated: vi.fn(() => true),
+          read: neverRead(),
+        }}
+        initialCapabilities={readOnlyCapabilities()}
+      />,
+    );
+
+    for (let index = 0; index < 33; index += 1) {
+      expect(await screen.findByText(`backup-${index}`)).toBeVisible();
+      fireEvent.click(screen.getByRole("button", {name: "Next"}));
+    }
+    expect(await screen.findByText("backup-33")).toBeVisible();
+    for (let index = 32; index >= 1; index -= 1) {
+      fireEvent.click(screen.getByRole("button", {name: "Back"}));
+      expect(await screen.findByText(`backup-${index}`)).toBeVisible();
+    }
+    expect(screen.getByRole("button", {name: "Back"})).toBeDisabled();
+    fireEvent.click(screen.getByRole("button", {name: "First"}));
+    expect(await screen.findByText("backup-0")).toBeVisible();
+  });
+
+  it("ignores late backup results after route exit and client replacement", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    const oldPage = deferred<ManagementViews["backups"]>();
+    const lateRoutePage = deferred<ManagementViews["backups"]>();
+    const oldClient: AdminClient = {
+      backupPage: vi.fn(() => oldPage.promise),
+      isAuthenticated: vi.fn(() => true),
+      read: neverRead(),
+    };
+    const newClient: AdminClient = {
+      backupPage: vi
+        .fn()
+        .mockResolvedValueOnce(
+          backupPage("backup-new-client", "curh_v1_NEWCLIENTNEXT1", 2),
+        )
+        .mockImplementationOnce(() => lateRoutePage.promise),
+      isAuthenticated: vi.fn(() => true),
+      read: neverRead(),
+    };
+    const view = render(
+      <App adminClient={oldClient} initialCapabilities={readOnlyCapabilities()} />,
+    );
+    await waitFor(() => expect(oldClient.backupPage).toHaveBeenCalledOnce());
+    view.rerender(
+      <App adminClient={newClient} initialCapabilities={readOnlyCapabilities()} />,
+    );
+    oldPage.reject(new Error("stale client failure"));
+    expect(await screen.findByText("backup-new-client")).toBeVisible();
+    expect(screen.queryByText(/Could not load this backup page/u)).toBeNull();
+
+    fireEvent.click(screen.getByRole("button", {name: "Next"}));
+    await waitFor(() => expect(newClient.backupPage).toHaveBeenCalledTimes(2));
+    fireEvent.click(screen.getByRole("link", {name: "Home"}));
+    lateRoutePage.reject(new Error("stale route failure"));
+    expect(screen.queryByText(/Could not load this backup page/u)).toBeNull();
+  });
+
+  it("invalidates a pending backup page when authentication changes", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    const pending = deferred<ManagementViews["backups"]>();
+    const authenticated = vi.fn(() => true);
+    const client: AdminClient = {
+      backupPage: vi.fn(() => pending.promise),
+      isAuthenticated: authenticated,
+      read: neverRead(),
+    };
+    const view = render(
+      <App adminClient={client} initialCapabilities={readOnlyCapabilities()} />,
+    );
+    await waitFor(() => expect(client.backupPage).toHaveBeenCalledOnce());
+
+    authenticated.mockReturnValue(false);
+    view.rerender(
+      <App adminClient={client} initialCapabilities={readOnlyCapabilities()} />,
+    );
+    pending.resolve(backupPage("backup-stale-auth", null));
+
+    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
+    expect(screen.queryByText("backup-stale-auth")).toBeNull();
+  });
+
+  it("clears a displayed backup page, history, and restore dialog on client replacement", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    const replacementPage = deferred<ManagementViews["backups"]>();
+    const oldClient: AdminClient = {
+      backupPage: vi.fn().mockResolvedValue(
+        backupPage("backup-old-client", "curh_v1_OLDCLIENTNEXT1"),
+      ),
+      isAuthenticated: vi.fn(() => true),
+      read: neverRead(),
+    };
+    const replacementClient: AdminClient = {
+      backupPage: vi.fn(() => replacementPage.promise),
+      isAuthenticated: vi.fn(() => true),
+      read: neverRead(),
+    };
+    const view = render(
+      <App
+        adminClient={oldClient}
+        initialCapabilities={writeCapabilities([
+          "/api/v1/backups/{backup_id}/restore",
+        ])}
+      />,
+    );
+    fireEvent.click(
+      await screen.findByRole("button", {name: "Restore backup-old-client"}),
+    );
+    expect(await screen.findByRole("dialog", {name: "Confirm restore"})).toBeVisible();
+
+    view.rerender(
+      <App
+        adminClient={replacementClient}
+        initialCapabilities={writeCapabilities([
+          "/api/v1/backups/{backup_id}/restore",
+        ])}
+      />,
+    );
+    expect(screen.queryByText("backup-old-client")).toBeNull();
+    expect(screen.queryByRole("dialog", {name: "Confirm restore"})).toBeNull();
+    expect(screen.getByRole("button", {name: "Back"})).toBeDisabled();
+    expect(screen.getByRole("button", {name: "First"})).toBeDisabled();
+
+    replacementPage.reject(new Error("replacement unavailable"));
+    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
+    expect(screen.queryByText("backup-old-client")).toBeNull();
+  });
+
+  it("does not revive an initial backup fixture after authentication is lost", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    const authenticated = vi.fn(() => true);
+    const client: AdminClient = {
+      backupPage: vi.fn(),
+      isAuthenticated: authenticated,
+      read: neverRead(),
+    };
+    const initialManagementViews = {
+      backups: backupPage("backup-initial-fixture", null),
+    } satisfies Partial<ManagementViews>;
+    const view = render(
+      <App
+        adminClient={client}
+        initialCapabilities={writeCapabilities([
+          "/api/v1/backups/{backup_id}/restore",
+        ])}
+        initialManagementViews={initialManagementViews}
+      />,
+    );
+    fireEvent.click(
+      screen.getByRole("button", {name: "Restore backup-initial-fixture"}),
+    );
+    expect(await screen.findByRole("dialog", {name: "Confirm restore"})).toBeVisible();
+
+    authenticated.mockReturnValue(false);
+    view.rerender(
+      <App
+        adminClient={client}
+        initialCapabilities={writeCapabilities([
+          "/api/v1/backups/{backup_id}/restore",
+        ])}
+        initialManagementViews={initialManagementViews}
+      />,
+    );
+
+    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
+    expect(screen.queryByText("backup-initial-fixture")).toBeNull();
+    expect(screen.queryByRole("dialog", {name: "Confirm restore"})).toBeNull();
+    expect(client.backupPage).not.toHaveBeenCalled();
+  });
+
+  it("clears backup state on same-facade session replacement and clear without an App rerender", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    const oldNext = deferred<ManagementViews["backups"]>();
+    const replacementFirst = deferred<ManagementViews["backups"]>();
+    const replacementNext = deferred<ManagementViews["backups"]>();
+    let authenticated = true;
+    let revision = 0;
+    const listeners = new Set<(revision: number) => void>();
+    const request = vi
+      .fn()
+      .mockResolvedValueOnce(
+        backupPage("backup-old-session", "curh_v1_OLDSESSIONNEXT1"),
+      )
+      .mockImplementationOnce(() => oldNext.promise)
+      .mockImplementationOnce(() => replacementFirst.promise)
+      .mockImplementationOnce(() => replacementNext.promise);
+    const client: AdminClient = {
+      backupPage: request,
+      isAuthenticated: vi.fn(() => authenticated),
+      read: neverRead(),
+      sessionRevision: () => revision,
+      subscribeSessionChanges(listener) {
+        listeners.add(listener);
+        return () => listeners.delete(listener);
+      },
+    };
+    const publishSessionChange = (nextAuthenticated: boolean) => {
+      authenticated = nextAuthenticated;
+      revision += 1;
+      for (const listener of listeners) listener(revision);
+    };
+    render(
+      <App
+        adminClient={client}
+        initialCapabilities={writeCapabilities([
+          "/api/v1/backups/{backup_id}/restore",
+        ])}
+      />,
+    );
+    fireEvent.click(
+      await screen.findByRole("button", {name: "Restore backup-old-session"}),
+    );
+    expect(await screen.findByRole("dialog", {name: "Confirm restore"})).toBeVisible();
+    fireEvent.click(screen.getByRole("button", {name: "Next"}));
+
+    act(() => publishSessionChange(true));
+    expect(screen.queryByText("backup-old-session")).toBeNull();
+    expect(screen.queryByRole("dialog", {name: "Confirm restore"})).toBeNull();
+    await waitFor(() => expect(request).toHaveBeenCalledTimes(3));
+    replacementFirst.resolve(
+      backupPage("backup-replacement-session", "curh_v1_REPLACENEXT001", 2),
+    );
+    expect(await screen.findByText("backup-replacement-session")).toBeVisible();
+    expect(screen.getByRole("button", {name: "Back"})).toBeDisabled();
+    expect(screen.getByRole("button", {name: "First"})).toBeDisabled();
+    await act(async () => {
+      oldNext.reject(new Error("late old-session error"));
+      await Promise.resolve();
+    });
+    expect(screen.queryByText(/Could not load this backup page/u)).toBeNull();
+
+    fireEvent.click(screen.getByRole("button", {name: "Next"}));
+    await waitFor(() => expect(request).toHaveBeenCalledTimes(4));
+    act(() => publishSessionChange(false));
+    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
+    expect(screen.queryByText("backup-replacement-session")).toBeNull();
+    await act(async () => {
+      replacementNext.resolve(backupPage("backup-late-after-clear", null, 3));
+      await Promise.resolve();
+    });
+    expect(screen.queryByText("backup-late-after-clear")).toBeNull();
+  });
+
+  it("clears backup state when a real facade loses authentication on a non-backup request", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    let failOverview = false;
+    let nonceIndex = 0;
+    let backupCalls = 0;
+    let overviewCalls = 0;
+    const response = (value: unknown) => {
+      nonceIndex += 1;
+      return new Response(canonicalJson(value), {
+        status: 200,
+        headers: {
+          "Cache-Control": "no-store",
+          "Content-Type": "application/json",
+          "DPoP-Nonce": `nonce-${String(nonceIndex).padStart(37, "0")}`,
+        },
+      });
+    };
+    const fetchImpl: FetchLike = vi.fn(async (input) => {
+      const url = new URL(String(input));
+      if (url.pathname === "/api/v1/backups") {
+        backupCalls += 1;
+        return response(
+          backupCalls === 1
+            ? backupPage("backup-real-first", "curh_v1_REALNEXTCURSOR1", 1)
+            : backupPage("backup-real-second", null, 2),
+        );
+      }
+      if (url.pathname === "/api/v1/overview") {
+        overviewCalls += 1;
+        if (failOverview) throw new Error("non-backup transport failed");
+        return response({
+          active_profile_count: 0,
+          consent_health: "ok",
+          generated_at: "2026-09-20T09:00:00Z",
+          pending_operation_count: 0,
+          profile_count: 0,
+        });
+      }
+      throw new Error(`unexpected URL ${url}`);
+    });
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: fetchImpl,
+      initialSession: authenticatedSession(),
+      signProof: async () => "proof.signature",
+    });
+    render(
+      <App
+        adminClient={client}
+        initialCapabilities={writeCapabilities([
+          "/api/v1/backups/{backup_id}/restore",
+        ], [])}
+      />,
+    );
+
+    expect(await screen.findByText("backup-real-first")).toBeVisible();
+    fireEvent.click(screen.getByRole("button", {name: "Next"}));
+    expect(await screen.findByText("backup-real-second")).toBeVisible();
+    expect(screen.getByRole("button", {name: "Back"})).toBeEnabled();
+    expect(screen.getByRole("button", {name: "First"})).toBeEnabled();
+    fireEvent.click(
+      screen.getByRole("button", {name: "Restore backup-real-second"}),
+    );
+    expect(await screen.findByRole("dialog", {name: "Confirm restore"})).toBeVisible();
+    await waitFor(() => expect(overviewCalls).toBe(1));
+
+    failOverview = true;
+    await act(async () => {
+      await expect(client.read("overview")).rejects.toThrow(
+        "request outcome is ambiguous; session is cleared",
+      );
+    });
+
+    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
+    expect(screen.queryByText("backup-real-second")).toBeNull();
+    expect(screen.queryByRole("dialog", {name: "Confirm restore"})).toBeNull();
+    expect(screen.getByRole("button", {name: "Back"})).toBeDisabled();
+    expect(screen.getByRole("button", {name: "First"})).toBeDisabled();
+  });
+
+  it("shows unavailable backup metadata without creating a restore target", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    render(
+      <App
+        adminClient={{
+          backupPage: vi.fn().mockResolvedValue(backupPage(null, null)),
+          isAuthenticated: vi.fn(() => true),
+          read: neverRead(),
+        }}
+        initialCapabilities={writeCapabilities([
+          "/api/v1/backups/{backup_id}/verify",
+          "/api/v1/backups/{backup_id}/restore",
+        ])}
+      />,
+    );
+
+    await screen.findByRole("heading", {name: "Backups"});
+    expect(await screen.findAllByText("Unavailable")).toHaveLength(3);
+    expect(screen.queryByRole("button", {name: /Restore/u})).toBeNull();
+    expect(screen.getByRole("button", {name: "Verify backup"})).toBeVisible();
+  });
+
+  it("keeps exact known backup labels in restore payloads and clears the dialog on route exit", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    let emitStatus: ((event: StatusEventView) => void) | null = null;
+    const mutate = vi.fn().mockResolvedValue({state: "accepted"});
+    render(
+      <App
+        adminClient={{
+          backupPage: vi.fn().mockResolvedValue(
+            backupPage("post-deletion-0123456789ab-cdef01234567", null),
+          ),
+          isAuthenticated: vi.fn(() => true),
+          mutate,
+          read: neverRead(),
+          subscribeStatusEvents: vi.fn((onEvent) => {
+            emitStatus = onEvent;
+            return () => {};
+          }),
+        }}
+        initialCapabilities={writeCapabilities([
+          "/api/v1/backups/{backup_id}/restore",
+        ])}
+      />,
+    );
+    const label = "post-deletion-0123456789ab-cdef01234567";
+    const opener = await screen.findByRole("button", {name: `Restore ${label}`});
+    act(() => {
+      emitStatus?.({
+        event_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
+        kind: "overview_changed",
+        occurred_at: "2026-09-20T09:00:00Z",
+        profile_class: null,
+        profile_id: null,
+        sequence: 1,
+        summary: "Authority fresh",
+      });
+    });
+    fireEvent.click(opener);
+    const dialog = await screen.findByRole("dialog", {name: "Confirm restore"});
+    fireEvent.change(within(dialog).getByLabelText(`Type ${label}`), {
+      target: {value: label},
+    });
+    fireEvent.click(
+      within(dialog).getByRole("button", {name: "Verify passkey and restore"}),
+    );
+    await waitFor(() =>
+      expect(mutate).toHaveBeenCalledWith(
+        {
+          method: "POST",
+          path: "/api/v1/backups/{backup_id}/restore",
+          pathParams: {backup_id: "backh_v1_backup_0001"},
+          payload: {exact_label: label},
+        },
+        expect.any(Function),
+      ),
+    );
+    fireEvent.click(screen.getByRole("link", {name: "Home"}));
+    expect(screen.queryByRole("dialog", {name: "Confirm restore"})).toBeNull();
+  });
+
+  it("keeps legacy backup clients on one page without pretending Next is available", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    const read = vi.fn(async (key: keyof ManagementViews | "overview") => {
+      if (key === "backups") {
+        return backupPage("backup-legacy", "curh_v1_LEGACYNEXT0001");
+      }
+      return new Promise(() => {});
+    }) as unknown as AdminClient["read"];
+    render(
+      <App
+        adminClient={{isAuthenticated: vi.fn(() => true), read}}
+        initialCapabilities={readOnlyCapabilities()}
+      />,
+    );
+
+    expect(await screen.findByText("backup-legacy")).toBeVisible();
+    expect(screen.getByRole("button", {name: "Next"})).toBeDisabled();
+    expect(read).toHaveBeenCalledWith("backups");
+  });
+
   it("does not render synthetic records when production has no API data", async () => {
     render(<App adminClient={unavailableAdminClient()} />);
 
     for (const routeName of [
       "Approvals",
       "People & identity",
       "Memory",
       "AI & budget",
       "Reachy & offline",
       "Privacy & access",

## apps/admin/src/i18n.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/i18n.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
index b5c1354..1499446 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/i18n.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
@@ -32,22 +32,30 @@ const englishMessages = {
   "action.verifyBackupRequest": "Verify backup",
   "action.verifyAuditChain": "Verify audit chain",
   "action.verifyChain": "Verify chain",
   "action.verifyPasskeyRestore": "Verify passkey and restore",
   "approvals.disabled": "Controls disabled until owner authority is fresh",
   "approvals.empty": "No approval requests returned by Core.",
   "approvals.stepUpRequired": "Server-prepared step-up required",
   "audit.empty": "No audit events returned by Core.",
   "audit.kicker": "Lifecycle",
   "backups.confirmRestore": "Confirm restore",
+  "backups.back": "Back",
+  "backups.contentSize": "Content size",
   "backups.empty": "No backups returned by Core.",
+  "backups.first": "First",
   "backups.kicker": "Lifecycle",
+  "backups.next": "Next",
+  "backups.pageLoadFailed":
+    "Could not load this backup page. The current page is still shown.",
+  "backups.pagination": "Backup pages",
+  "backups.retry": "Retry",
   "backups.typeLabel": "Type {label}",
   "brand.beta": "Local beta",
   "brand.mark": "T",
   "brand.ownerConsole": "Tuntun owner console",
   "common.available": "available",
   "common.catalog": "Catalog",
   "common.chunks": "Chunks",
   "common.consent": "Consent",
   "common.created": "Created",
   "common.enabled": "Enabled",
@@ -352,22 +360,30 @@ const hindiMessages: Record<MessageKey, string> = {
   "action.verifyBackupRequest": "बैकअप सत्यापन",
   "action.verifyAuditChain": "ऑडिट श्रृंखला सत्यापन",
   "action.verifyChain": "श्रृंखला सत्यापित करें",
   "action.verifyPasskeyRestore": "पासकी सत्यापित कर पुनर्स्थापित करें",
   "approvals.disabled": "ताजा मालिक अधिकार मिलने तक नियंत्रण बंद हैं",
   "approvals.empty": "Core ने कोई अनुमोदन अनुरोध नहीं लौटाया।",
   "approvals.stepUpRequired": "सर्वर-तैयार अतिरिक्त सत्यापन आवश्यक",
   "audit.empty": "Core ने कोई ऑडिट घटना नहीं लौटाई।",
   "audit.kicker": "जीवनचक्र",
   "backups.confirmRestore": "पुनर्स्थापन की पुष्टि करें",
+  "backups.back": "पीछे",
+  "backups.contentSize": "सामग्री का आकार",
   "backups.empty": "Core ने कोई बैकअप नहीं लौटाया।",
+  "backups.first": "पहला",
   "backups.kicker": "जीवनचक्र",
+  "backups.next": "आगे",
+  "backups.pageLoadFailed":
+    "यह बैकअप पृष्ठ लोड नहीं हुआ। वर्तमान पृष्ठ अभी भी दिखाया गया है।",
+  "backups.pagination": "बैकअप पृष्ठ",
+  "backups.retry": "फिर प्रयास करें",
   "backups.typeLabel": "{label} टाइप करें",
   "brand.beta": "स्थानीय बीटा",
   "brand.mark": "T",
   "brand.ownerConsole": "टुनटुन मालिक कंसोल",
   "common.available": "उपलब्ध",
   "common.catalog": "कैटलॉग",
   "common.chunks": "खंड",
   "common.consent": "सहमति",
   "common.created": "बनाया गया",
   "common.enabled": "चालू",

## tests/unit/admin/client.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/admin/client.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/client.test.ts
index ae3b04d..9a8e975 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/admin/client.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/client.test.ts
@@ -255,20 +255,62 @@ describe("TuntunClient", () => {
   it("reports only whether in-memory owner authentication is still present", () => {
     const client = clientFor([], [], []) as TuntunClient & {
       isAuthenticated: () => boolean;
     };
 
     expect(client.isAuthenticated()).toBe(true);
     client.clear();
     expect(client.isAuthenticated()).toBe(false);
   });
 
+  it("reports a concrete authentication transition exactly once", async () => {
+    const onAuthenticationCleared = vi.fn();
+    const client = clientFromOptions({
+      baseOrigin,
+      token,
+      proofNonce: initialNonce,
+      onAuthenticationCleared,
+      signProof: async () => "proof.signature",
+      transport: async () => {
+        throw new Error("transport failed");
+      },
+    });
+
+    await expect(client.read("/api/v1/overview")).rejects.toThrow(
+      "request outcome is ambiguous; session is cleared",
+    );
+    expect(onAuthenticationCleared).toHaveBeenCalledOnce();
+
+    client.clear();
+    expect(onAuthenticationCleared).toHaveBeenCalledOnce();
+  });
+
+  it("does not let an authentication observer replace the protocol failure", async () => {
+    const client = clientFromOptions({
+      baseOrigin,
+      token,
+      proofNonce: initialNonce,
+      onAuthenticationCleared: () => {
+        throw new Error("observer failed");
+      },
+      signProof: async () => "proof.signature",
+      transport: async () => {
+        throw new Error("transport failed");
+      },
+    });
+
+    await expect(client.read("/api/v1/overview")).rejects.toThrow(
+      "request outcome is ambiguous; session is cleared",
+    );
+    expect(client.isAuthenticated()).toBe(false);
+  });
+
   it("accepts the backend opaque visible-ASCII token domain exactly", () => {
     const opaqueToken = "+/=" + "x".repeat(40);
     const opaqueNonce = "!~" + "y".repeat(41);
 
     expect(
       () =>
         new TuntunClient({
           baseOrigin,
           token: opaqueToken,
           proofNonce: opaqueNonce,
@@ -988,20 +1030,63 @@ describe("TuntunClient", () => {
         "POST",
         "/api/v1/backups/{backup_id}/verify",
         {path: {backup_id: backupConfirmationLabel}, body: {}},
         async () => stepUpGrantId,
       ),
     ).rejects.toThrow("path parameter is invalid: backup_id");
     expect(invalidProofs).toEqual([]);
     expect(invalidCalls).toEqual([]);
   });
 
+  it("signs the exact backup cursor URL and rejects every non-cursor query before signing", async () => {
+    const calls: LoopbackTransportRequest[] = [];
+    const proofs: LoopbackProofInput[] = [];
+    const cursor = `curh_v1_${"A".repeat(116)}`;
+    const client = clientFor(
+      [
+        jsonResponse(200, {items: [], next_cursor: cursor}, secondNonce),
+        jsonResponse(200, {items: [], next_cursor: null}, thirdNonce),
+        jsonResponse(200, {items: [], next_cursor: null}, fourthNonce),
+      ],
+      calls,
+      proofs,
+    );
+
+    await expect(
+      client.read("/api/v1/backups", {query: {cursor}}),
+    ).resolves.toEqual({items: [], next_cursor: cursor});
+    await expect(
+      client.read("/api/v1/backups", {query: {cursor: null}}),
+    ).resolves.toEqual({items: [], next_cursor: null});
+    await expect(client.read("/api/v1/backups")).resolves.toEqual({
+      items: [],
+      next_cursor: null,
+    });
+
+    expect(calls.map(({url}) => url)).toEqual([
+      `${baseOrigin}/api/v1/backups?cursor=${cursor}`,
+      `${baseOrigin}/api/v1/backups`,
+      `${baseOrigin}/api/v1/backups`,
+    ]);
+    expect(proofs.map(({url}) => url)).toEqual(calls.map(({url}) => url));
+
+    const unsafeRequest = client.request.bind(client) as unknown as UnsafeRequest;
+    await expect(
+      unsafeRequest("GET", "/api/v1/backups", {query: {limit: 100}}),
+    ).rejects.toThrow("query parameter is not registered: limit");
+    await expect(
+      unsafeRequest("GET", "/api/v1/backups", {query: {debug: true}}),
+    ).rejects.toThrow("query parameter is not registered: debug");
+    expect(calls).toHaveLength(3);
+    expect(proofs).toHaveLength(3);
+  });
+
   it("rejects path parameter and query escape hatches before signing", async () => {
     const calls: LoopbackTransportRequest[] = [];
     const proofs: LoopbackProofInput[] = [];
     const client = clientFor([], calls, proofs);
     const request = client.request.bind(client) as unknown as UnsafeRequest;
 
     for (const options of [
       {},
       {path: {}},
       {path: {profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f", extra: "x"}},

## tests/unit/admin/client-types.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/admin/client-types.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/client-types.ts
index e3d6693..11c3bf7 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/admin/client-types.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/client-types.ts
@@ -5,20 +5,26 @@ import {
 } from "../../../apps/admin/src/api/client";
 
 declare const client: TuntunClient;
 declare const stepUp: (required: StepUpRequired) => Promise<string>;
 
 const preparedMutationId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c";
 const idempotencyKey = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b";
 
 void client.request("GET", "/api/v1/overview");
 void client.request("GET", "/api/v1/audit", {query: {limit: 25}});
+void client.request("GET", "/api/v1/backups", {
+  query: {cursor: "curh_v1_AAAAAAAAAAAAAAAA"},
+});
+void client.request("GET", "/api/v1/backups", {query: {cursor: null}});
+// @ts-expect-error Backup pages have a fixed server-side limit.
+void client.request("GET", "/api/v1/backups", {query: {limit: 100}});
 void client.request("POST", "/api/v1/auth/step-up/pin", {
   body: {
     prepared_mutation_id: preparedMutationId,
     idempotency_key: idempotencyKey,
     pin: "12345678",
   },
 });
 void client.mutate(
   "PATCH",
   "/api/v1/budget",

## tests/unit/admin/owner-console-client-types.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/admin/owner-console-client-types.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/owner-console-client-types.ts
index dbb8d7f..448b9e3 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/admin/owner-console-client-types.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/owner-console-client-types.ts
@@ -24,20 +24,45 @@ const deleteRequest: AdminMutationRequest = {
   pathParams: {profile_id: profileId},
   payload: {exact_label: "Cafe\u0301"},
 };
 
 void client.mutate(exportRequest, stepUp);
 void client.mutate(deleteRequest, stepUp);
 const downloadArtifact: Promise<OwnerDownloadArtifact> = client.downloadOneTime(
   "download-token-0000000000000000001",
 );
 void downloadArtifact;
+const firstBackupPage = client.backupPage();
+const nextBackupPage = client.backupPage("curh_v1_AAAAAAAAAAAAAAAA");
+const nullBackupPage = client.backupPage(null);
+void firstBackupPage;
+void nextBackupPage;
+void nullBackupPage;
+
+declare const backupPage: Awaited<typeof firstBackupPage>;
+const nullableSummaryLabel: string | null = backupPage.items[0].confirmation_label;
+void nullableSummaryLabel;
+const sessionRevision: number = client.sessionRevision();
+void sessionRevision;
+const stopSessionChanges = client.subscribeSessionChanges((revision) => {
+  const nextRevision: number = revision;
+  void nextRevision;
+});
+stopSessionChanges();
+// @ts-expect-error Nullable list labels are not valid restore payload labels.
+const invalidRestoreRequest: AdminMutationRequest = {
+  method: "POST",
+  path: "/api/v1/backups/{backup_id}/restore",
+  pathParams: {backup_id: backupPage.items[0].backup_handle},
+  payload: {exact_label: backupPage.items[0].confirmation_label},
+};
+void invalidRestoreRequest;
 
 // @ts-expect-error Profile export is a generated POST operation.
 const wrongExportMethod: AdminMutationRequest = {
   method: "DELETE",
   path: "/api/v1/profiles/{profile_id}/exports",
   pathParams: {profile_id: profileId},
   payload: {
     desired_export: {format: "ttbk", scope: "whole_profile"},
     exact_label: "Adult profile",
   },

## apps/admin/src/backup-paging.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/backup-paging.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/backup-paging.tsx
index e69de29..33197bf 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/backup-paging.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/backup-paging.tsx
@@ -0,0 +1,205 @@
+import {
+  useCallback,
+  useLayoutEffect,
+  useRef,
+  useState,
+  type ReactNode,
+} from "react";
+
+import type {AdminReadViews} from "./api/owner-console-client";
+
+type BackupPage = AdminReadViews["backups"];
+
+export type BackupPageState = {
+  page: BackupPage | null;
+  cursor: string | null;
+  previousCursors: (string | null)[];
+  pending: boolean;
+  failed: boolean;
+};
+
+export type BackupPagingClient = {
+  backupPage?: (cursor?: string | null) => Promise<BackupPage>;
+  isAuthenticated?: () => boolean;
+  read: (key: "backups") => Promise<BackupPage>;
+  sessionRevision?: () => number;
+  subscribeSessionChanges?: (listener: (revision: number) => void) => () => void;
+};
+
+export type BackupPagingView = BackupPageState & {
+  back: () => void;
+  canBack: boolean;
+  canFirst: boolean;
+  canNext: boolean;
+  first: () => void;
+  next: () => void;
+  retry: () => void;
+};
+
+type RequestIntent = {
+  cursor: string | null | undefined;
+  nextCursor: string | null;
+  previousCursors: (string | null)[];
+};
+
+const emptyState: BackupPageState = {
+  cursor: null,
+  failed: false,
+  page: null,
+  pending: true,
+  previousCursors: [],
+};
+
+export function BackupPagingController({
+  authenticated,
+  children,
+  client,
+  initialPage,
+  onPageChange,
+}: {
+  authenticated: boolean;
+  children: (view: BackupPagingView) => ReactNode;
+  client: BackupPagingClient;
+  initialPage?: BackupPage;
+  onPageChange: () => void;
+}) {
+  const [state, setState] = useState<BackupPageState>(emptyState);
+  const [observedSessionRevision, setObservedSessionRevision] = useState(
+    () => client.sessionRevision?.() ?? 0,
+  );
+  const generationRef = useRef(0);
+  const initialContextRef = useRef({
+    authenticated,
+    client,
+    initialPage,
+    sessionRevision: observedSessionRevision,
+  });
+  const initialPageAllowedRef = useRef(true);
+  const retryRef = useRef<RequestIntent | null>(null);
+  const onPageChangeRef = useRef(onPageChange);
+  onPageChangeRef.current = onPageChange;
+
+  const load = useCallback((intent: RequestIntent) => {
+    const generation = ++generationRef.current;
+    retryRef.current = intent;
+    setState((current) => ({...current, failed: false, pending: true}));
+    const request = client.backupPage === undefined
+      ? client.read("backups")
+      : client.backupPage(intent.cursor);
+    void request
+      .then((page) => {
+        if (generation !== generationRef.current) return;
+        retryRef.current = null;
+        setState({
+          cursor: intent.nextCursor,
+          failed: false,
+          page,
+          pending: false,
+          previousCursors: intent.previousCursors,
+        });
+        onPageChangeRef.current();
+      })
+      .catch(() => {
+        if (generation !== generationRef.current) return;
+        setState((current) => ({...current, failed: true, pending: false}));
+      });
+  }, [client]);
+
+  useLayoutEffect(() => {
+    setObservedSessionRevision(client.sessionRevision?.() ?? 0);
+    return client.subscribeSessionChanges?.((revision) => {
+      generationRef.current += 1;
+      retryRef.current = null;
+      initialPageAllowedRef.current = false;
+      const currentAuthenticated = client.isAuthenticated?.() ?? authenticated;
+      setState(
+        currentAuthenticated
+          ? emptyState
+          : {...emptyState, failed: true, pending: false},
+      );
+      onPageChangeRef.current();
+      setObservedSessionRevision(revision);
+    });
+  }, [authenticated, client]);
+
+  useLayoutEffect(() => {
+    generationRef.current += 1;
+    retryRef.current = null;
+    if (
+      client !== initialContextRef.current.client ||
+      authenticated !== initialContextRef.current.authenticated ||
+      observedSessionRevision !== initialContextRef.current.sessionRevision
+    ) {
+      initialPageAllowedRef.current = false;
+    }
+    const useInitialPage =
+      initialPageAllowedRef.current &&
+      initialContextRef.current.initialPage !== undefined;
+    if (useInitialPage) {
+      setState({
+        cursor: null,
+        failed: false,
+        page: initialContextRef.current.initialPage ?? null,
+        pending: false,
+        previousCursors: [],
+      });
+    } else if (client.isAuthenticated?.() ?? authenticated) {
+      setState(emptyState);
+      load({cursor: undefined, nextCursor: null, previousCursors: []});
+    } else {
+      setState({...emptyState, failed: true, pending: false});
+    }
+    return () => {
+      generationRef.current += 1;
+      retryRef.current = null;
+    };
+  }, [authenticated, client, load, observedSessionRevision]);
+
+  const next = () => {
+    if (
+      state.pending ||
+      client.backupPage === undefined ||
+      state.page?.next_cursor === null ||
+      state.page?.next_cursor === undefined
+    ) {
+      return;
+    }
+    load({
+      cursor: state.page.next_cursor,
+      nextCursor: state.page.next_cursor,
+      previousCursors: [...state.previousCursors, state.cursor].slice(-32),
+    });
+  };
+  const back = () => {
+    if (state.pending || state.previousCursors.length === 0) return;
+    const cursor = state.previousCursors[state.previousCursors.length - 1];
+    load({
+      cursor,
+      nextCursor: cursor,
+      previousCursors: state.previousCursors.slice(0, -1),
+    });
+  };
+  const first = () => {
+    if (state.pending || state.cursor === null) return;
+    load({cursor: null, nextCursor: null, previousCursors: []});
+  };
+  const retry = () => {
+    if (state.pending || retryRef.current === null) return;
+    load(retryRef.current);
+  };
+
+  return children({
+    ...state,
+    back,
+    canBack: !state.pending && state.previousCursors.length > 0,
+    canFirst: !state.pending && state.cursor !== null,
+    canNext:
+      !state.pending &&
+      client.backupPage !== undefined &&
+      state.page?.next_cursor !== null &&
+      state.page?.next_cursor !== undefined,
+    first,
+    next,
+    retry,
+  });
+}

## apps/core/src/tuntun_core/bootstrap/owner_read_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
index 9a29ead..5d7c307 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
@@ -1,17 +1,18 @@
 from __future__ import annotations
 
 from typing import Never
 from uuid import UUID
 
 from tuntun_contracts.ports import ClockPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.owner_backup_views import SqlOwnerBackupReader
 from tuntun_core.adapters.sqlcipher.owner_metadata_views import SqlOwnerMetadataReader
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
 from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
 
 
 def build_owner_read_ports(
     *,
@@ -38,20 +39,27 @@ def build_owner_read_ports(
     ):
         raise TypeError("owner read composition authority is incomplete")
 
     metadata = SqlOwnerMetadataReader(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         keys=keys,
         authority=service,
     )
+    backups = SqlOwnerBackupReader(
+        household_id=household_id,
+        async_uow_factory=async_uow_factory,
+        clock=clock,
+        keys=keys,
+        authority=service,
+    )
 
     async def passkeys(context: OwnerRequestContext) -> PasskeyListView:
         if type(context) is not OwnerRequestContext or (
             context.principal.household_id != household_id
         ):
             raise PermissionError("owner_read_household_mismatch")
         return await service.passkeys(context)
 
     async def unavailable(*args: object) -> Never:
         del args
@@ -63,21 +71,21 @@ def build_owner_read_ports(
         budget_reader=unavailable,
         reachy_reader=unavailable,
         offline_capability_reader=unavailable,
         privacy_reader=unavailable,
         access_config_reader=unavailable,
         passkey_list_reader=passkeys,
         profile_reader=metadata.profile,
         consent_list_reader=unavailable,
         enrollment_reader=metadata.enrollment,
         memory_reader=unavailable,
-        backup_list_reader=unavailable,
+        backup_list_reader=backups.backups,
         profile_list_reader=metadata.profiles,
         memory_list_reader=unavailable,
         approval_list_reader=unavailable,
         owner_search_reader=unavailable,
         search_status_reader=unavailable,
         audit_list_reader=unavailable,
     )
 
 
 __all__ = ("build_owner_read_ports",)

## tests/unit/api/test_owner_read_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/api/test_owner_read_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
index 03a68d0..585e73e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/api/test_owner_read_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
@@ -4,20 +4,21 @@ import importlib
 import importlib.util
 from dataclasses import MISSING, fields
 from datetime import UTC, datetime, timedelta
 from types import SimpleNamespace
 from typing import Any, cast
 from uuid import UUID, uuid4
 
 import pytest
 from tuntun_contracts.policy import AdminSessionPrincipal
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.api.lifecycle_dtos import BackupFilter
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.bootstrap import owner_mutations
 from tuntun_core.bootstrap.action_memory import ActionMemoryRuntime
 from tuntun_core.bootstrap.owner_mutations import OwnerProfileMutationRuntime
 from tuntun_core.services.auth.local import LocalAuthenticationService
 from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
 from tuntun_core.services.identity.runtime import (
     Task1IdentityKeyBundle,
@@ -193,79 +194,97 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     module = _composition_module()
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     clock = _Clock()
     passkey_calls: list[OwnerRequestContext] = []
     service = _service_with_passkey_spy(passkey_calls)
     auth = _auth(service)
-    captured: dict[str, object] = {}
+    metadata_captured: dict[str, object] = {}
+    backup_captured: dict[str, object] = {}
+    backup_result = object()
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
-            captured.update(dependencies)
+            metadata_captured.update(dependencies)
 
         async def profile(self, context: OwnerRequestContext, profile_id: UUID) -> object:
             return (context, profile_id)
 
         async def profiles(self, context: OwnerRequestContext, filters: object) -> object:
             return (context, filters)
 
         async def enrollment(self, context: OwnerRequestContext, enrollment_id: UUID) -> object:
             return (context, enrollment_id)
 
+    class _Backups:
+        def __init__(self, **dependencies: object) -> None:
+            backup_captured.update(dependencies)
+
+        async def backups(
+            self,
+            context: OwnerRequestContext,
+            filters: BackupFilter,
+        ) -> object:
+            assert type(filters) is BackupFilter
+            return (context, filters, backup_result)
+
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
+    monkeypatch.setattr(module, "SqlOwnerBackupReader", _Backups, raising=False)
     reads = module.build_owner_read_ports(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         auth=auth,
     )
 
     assert type(reads) is OwnerReadPorts
-    assert captured == {
+    expected_dependencies = {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "authority": service,
     }
+    assert metadata_captured == expected_dependencies
+    assert backup_captured == expected_dependencies
     context = OwnerRequestContext(principal=_principal(household_id))
     await reads.passkeys(context)
     assert passkey_calls == [context]
+    filters = BackupFilter()
+    assert await reads.backups(context, filters) == (context, filters, backup_result)
 
     wrong_context = OwnerRequestContext(principal=_principal(uuid4()))
     with pytest.raises(PermissionError, match="owner_read_household_mismatch"):
         await reads.passkeys(wrong_context)
     assert passkey_calls == [context]
 
     unsupported_calls = (
         (reads.overview_reader, (context,)),
         (reads.provider_list_reader, (context,)),
         (reads.budget_reader, (context,)),
         (reads.reachy_reader, (context,)),
         (reads.offline_capability_reader, (context,)),
         (reads.privacy_reader, (context,)),
         (reads.access_config_reader, (context,)),
         (reads.consent_list_reader, (context, uuid4())),
         (reads.memory_reader, (context, "memh_v1_abcdefghijklmnop")),
-        (reads.backup_list_reader, (context,)),
         (reads.memory_list_reader, (context, object())),
         (reads.approval_list_reader, (context, object())),
         (reads.owner_search_reader, (context, object())),
         (reads.search_status_reader, (context,)),
         (reads.audit_list_reader, (context, object())),
     )
-    assert len(unsupported_calls) == 15
+    assert len(unsupported_calls) == 14
     for reader, arguments in unsupported_calls:
         with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
             await reader(*arguments)
 
 
 @pytest.mark.parametrize(
     "replacement",
     [
         OwnerAuthPorts(login=None, loopback_proofs=None, sessions=None),
         OwnerAuthPorts(

## tests/integration/storage/test_owner_read_runtime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_owner_read_runtime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
index d8cc0b0..1374214 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_owner_read_runtime.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
@@ -1,26 +1,33 @@
 from __future__ import annotations
 
 import base64
 import json
+from dataclasses import replace
 from datetime import timedelta
 from typing import Any
-from uuid import uuid4
+from uuid import UUID, uuid4
 
 import httpx
 import pytest
+import sqlalchemy as sa
 from cryptography.hazmat.primitives.asymmetric import ec
-from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
+    AsyncUnitOfWork,
+    AsyncUnitOfWorkFactory,
+)
+from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlManagedBackupCatalog
 from tuntun_core.adapters.sqlcipher.owner_auth_repositories import owner_auth_repository_facades
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.identity_memory_dtos import EnrollmentView
+from tuntun_core.api.lifecycle_dtos import BackupFilter, BackupListView
 from tuntun_core.api.owner_auth import OwnerRequestContext
 from tuntun_core.api.profile_consent_dtos import ProfileFilter, ProfileListView, ProfileView
 from tuntun_core.services.storage_time import utc_storage
 
 from tests.integration.storage import test_production_owner_passkeys as passkey_support
 
 pytestmark = pytest.mark.asyncio
 
 
 async def test_direct_passkey_read_rejects_authority_before_credential_projection() -> None:
@@ -150,20 +157,21 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
         install_lifecycle_external_action_provider,
     )
     from tuntun_core.bootstrap.container import (
         build_task1_identity_container,
         build_task1_sqlcipher_uow_factory,
     )
     from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime
     from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
     from tuntun_core.services.budget.evidence import BudgetEvidenceService
 
+    from tests.integration.data_lifecycle import test_backup_restore as backup_support
     from tests.integration.data_lifecycle.test_export_delete import (
         _CompletingManagedBackupCatalog,
         _insert_lifecycle_subject,
         _profile_export_verifier,
         _profile_export_writer,
         _task1_test_keys,
     )
     from tests.integration.storage import test_owner_profile_mutations as mutation_support
     from tests.security.test_loopback_dpop import _proof
 
@@ -233,21 +241,41 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
                 "face",
                 str(uuid4()),
                 str(consent_id),
                 180,
                 utc_storage(passkey_support._NOW),
                 utc_storage(passkey_support._NOW + timedelta(minutes=10)),
             ),
         )
 
     factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
+    rollback_events: list[bool] = []
+    observing_rollbacks = False
     try:
+
+        class _ArchiveTrap(_CompletingManagedBackupCatalog):
+            def __init__(self) -> None:
+                self.calls: list[tuple[str, UUID]] = []
+
+            async def delete_all_containing(self, profile_id: UUID) -> Any:
+                self.calls.append(("delete", profile_id))
+                return await super().delete_all_containing(profile_id)
+
+            async def create_verified_post_deletion_once(
+                self,
+                job_id: UUID,
+                profile_id: UUID,
+            ) -> Any:
+                self.calls.append(("create", profile_id))
+                return await super().create_verified_post_deletion_once(job_id, profile_id)
+
+        archive_trap = _ArchiveTrap()
         identity = build_task1_identity_container(
             factory,
             clock,
             keys,
             action_authorities_installed=True,
         )
         actions = build_sqlcipher_action_memory_runtime(
             factory,
             clock,
             keys,
@@ -259,57 +287,170 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
             ),
         )
         provider = build_sqlcipher_lifecycle_external_action_provider(
             factory,
             clock,
             keys,
             receipts=actions.action_receipts,
             action_results=actions.action_results,
             memory_queries=actions.memory_queries,
             subject_revocations=identity.subject_revocation_cascade,
-            backups=_CompletingManagedBackupCatalog(),
+            backups=archive_trap,
             profile_export_verifier=_profile_export_verifier(),
             profile_export_writer=_profile_export_writer(migrated_database.path.parent),
         )
         install_lifecycle_external_action_provider(actions.action_provider_registry, provider)
         runtime = build_owner_profile_mutation_runtime(
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=identity.identity_services.authentication,
             relying_party=WebAuthnRelyingParty(
                 rp_id=mutation_support._HTTP_RP_ID,
                 origin=mutation_support._HTTP_ORIGIN,
                 rp_name="Tuntun",
             ),
         )
+        backup_store = SqlManagedBackupCatalog(factory, clock=clock.now)
+        expected_backup_states: dict[UUID, str] = {}
+        for index in range(101):
+            backup_id = UUID(int=10_000 + index)
+            command = replace(
+                backup_support._create_command(
+                    migrated_database.path.parent,
+                    backup_id,
+                    "owner-recovery-v1",
+                ),
+                household_id=household_id,
+            )
+            await backup_store.begin_create(command)
+            state = "creating"
+            if index % 2:
+                await backup_store.mark_failed(backup_id, "synthetic-runtime-failure")
+                state = "failed"
+            expected_backup_states[backup_id] = state
+        expected_backup_order = [
+            UUID(int=10_000 + index) for index in range(100, -1, -1)
+        ]
+
         service = runtime.auth.sessions
         assert service is not None
         assert all(
             slot is service
             for slot in (
                 runtime.auth.login,
                 runtime.auth.loopback_proofs,
                 runtime.auth.step_up,
                 runtime.auth.credentials,
             )
         )
         metadata = runtime.reads.profile_reader.__self__
         assert runtime.reads.profile_list_reader.__self__ is metadata
         assert runtime.reads.enrollment_reader.__self__ is metadata
         assert metadata._household_id == household_id
         assert metadata._factory is factory
         assert metadata._clock is clock
         assert metadata._keys is keys
         assert metadata._authority is service
+        backups = runtime.reads.backup_list_reader.__self__
+        assert runtime.reads.backups.__self__ is runtime.reads
+        assert backups._household_id == household_id
+        assert backups._factory is factory
+        assert backups._clock is clock
+        assert backups._authority is service
+
+        authority_uows: list[object] = []
+        authority_contexts: list[OwnerRequestContext] = []
+        original_require_current_in_uow = service.require_current_in_uow
+
+        async def require_current_in_uow(
+            uow: object,
+            supplied_context: OwnerRequestContext,
+            now: Any,
+        ) -> OwnerRequestContext:
+            authority_uows.append(uow)
+            authority_contexts.append(supplied_context)
+            return await original_require_current_in_uow(uow, supplied_context, now)
+
+        service.require_current_in_uow = require_current_in_uow
+
+        def record_rollback(connection: Any) -> None:
+            del connection
+            rollback_events.append(True)
+
+        sa.event.listen(engine, "rollback", record_rollback)
+        observing_rollbacks = True
+
+        before_rollbacks = len(rollback_events)
+        backup_first = await runtime.reads.backups(context, BackupFilter())
+        assert type(backup_first) is BackupListView
+        assert len(backup_first.items) == 100
+        assert backup_first.next_cursor is not None
+        assert len(rollback_events) == before_rollbacks + 1
+
+        before_rollbacks = len(rollback_events)
+        backup_second = await runtime.reads.backups(
+            context,
+            BackupFilter(cursor=backup_first.next_cursor),
+        )
+        assert len(backup_second.items) == 1
+        assert backup_second.next_cursor is None
+        assert len(rollback_events) == before_rollbacks + 1
+        direct_items = backup_first.items + backup_second.items
+        direct_ids = [
+            backups._tokens.open_handle(context, item.backup_handle)
+            for item in direct_items
+        ]
+        direct_id_states = {
+            backups._tokens.open_handle(context, item.backup_handle): item.state
+            for item in direct_items
+        }
+        assert direct_ids == expected_backup_order
+        assert len(direct_id_states) == len(direct_items) == 101
+        assert direct_id_states == expected_backup_states
+        assert all(item.confirmation_label is None for item in direct_items)
+        assert all(item.size_band is None for item in direct_items)
+        assert all(item.chunk_count_band is None for item in direct_items)
+        assert all(item.manifest_hash_hex is None for item in direct_items)
+        assert len(authority_uows) == 2
+        assert all(type(uow) is AsyncUnitOfWork for uow in authority_uows)
+        assert archive_trap.calls == []
+
+        with engine.begin() as connection:
+            connection.exec_driver_sql(
+                "UPDATE webauthn_credentials SET credential_version=2 WHERE id=?",
+                (str(passkey_support._uuid(9403)),),
+            )
+        before_rollbacks = len(rollback_events)
+        with pytest.raises(PermissionError):
+            await runtime.reads.backups(context, BackupFilter())
+        assert len(rollback_events) == before_rollbacks + 1
+        with engine.begin() as connection:
+            connection.exec_driver_sql(
+                "UPDATE webauthn_credentials SET credential_version=1 WHERE id=?",
+                (str(passkey_support._uuid(9403)),),
+            )
+            connection.exec_driver_sql(
+                "UPDATE admin_sessions SET session_version=2 WHERE id=?",
+                (str(principal.admin_session_id),),
+            )
+        before_rollbacks = len(rollback_events)
+        with pytest.raises(PermissionError):
+            await runtime.reads.backups(context, BackupFilter())
+        assert len(rollback_events) == before_rollbacks + 1
+        with engine.begin() as connection:
+            connection.exec_driver_sql(
+                "UPDATE admin_sessions SET session_version=1 WHERE id=?",
+                (str(principal.admin_session_id),),
+            )
 
         passkey_result = await runtime.reads.passkeys(context)
         profile_result = await runtime.reads.profile(context, profile_id)
         enrollment_result = await runtime.reads.enrollment(context, enrollment_id)
         profile_list_result = await runtime.reads.profiles(context, ProfileFilter())
         assert type(passkey_result) is PasskeyListView
         assert type(profile_result) is ProfileView
         assert type(enrollment_result) is EnrollmentView
         assert type(profile_list_result) is ProfileListView
         assert profile_result.display_label == profile_label
@@ -322,28 +463,27 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
         unsupported_calls = (
             (runtime.reads.overview_reader, (context,)),
             (runtime.reads.provider_list_reader, (context,)),
             (runtime.reads.budget_reader, (context,)),
             (runtime.reads.reachy_reader, (context,)),
             (runtime.reads.offline_capability_reader, (context,)),
             (runtime.reads.privacy_reader, (context,)),
             (runtime.reads.access_config_reader, (context,)),
             (runtime.reads.consent_list_reader, (context, profile_id)),
             (runtime.reads.memory_reader, (context, "memh_v1_abcdefghijklmnop")),
-            (runtime.reads.backup_list_reader, (context,)),
             (runtime.reads.memory_list_reader, (context, object())),
             (runtime.reads.approval_list_reader, (context, object())),
             (runtime.reads.owner_search_reader, (context, object())),
             (runtime.reads.search_status_reader, (context,)),
             (runtime.reads.audit_list_reader, (context, object())),
         )
-        assert len(unsupported_calls) == 15
+        assert len(unsupported_calls) == 14
         for reader, arguments in unsupported_calls:
             with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
                 await reader(*arguments)
 
         app = create_owner_app(
             OwnerAppDependencies(
                 boundary=OwnerApiBoundaryConfig(
                     access_mode="loopback",
                     allowed_host="127.0.0.1:8787",
                     allowed_origin=mutation_support._HTTP_ORIGIN,
@@ -428,20 +568,56 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
                 if field == "profile_id":
                     assert response.json()["display_label"] == profile_label
                 if field == "profiles":
                     profile_json = next(
                         item
                         for item in response.json()["profiles"]
                         if item["profile_id"] == str(profile_id)
                     )
                     assert profile_json["display_label"] == profile_label
 
+            before_rollbacks = len(rollback_events)
+            backup_response_first = await signed("/api/v1/backups")
+            assert backup_response_first.status_code == 200, backup_response_first.text
+            assert backup_response_first.headers["cache-control"] == "no-store"
+            backup_body_first = backup_response_first.json()
+            assert len(backup_body_first["items"]) == 100
+            assert backup_body_first["next_cursor"] is not None
+            assert len(rollback_events) == before_rollbacks + 1
+
+            before_rollbacks = len(rollback_events)
+            backup_response_second = await signed(
+                f"/api/v1/backups?cursor={backup_body_first['next_cursor']}"
+            )
+            assert backup_response_second.status_code == 200, backup_response_second.text
+            assert backup_response_second.headers["cache-control"] == "no-store"
+            backup_body_second = backup_response_second.json()
+            assert len(backup_body_second["items"]) == 1
+            assert backup_body_second["next_cursor"] is None
+            assert len(rollback_events) == before_rollbacks + 1
+            http_items = backup_body_first["items"] + backup_body_second["items"]
+            http_context = authority_contexts[-1]
+            http_id_states: dict[UUID, str] = {}
+            http_ids: list[UUID] = []
+            for item in http_items:
+                handle, state = item["backup_handle"], item["state"]
+                assert type(handle) is str
+                assert type(state) is str
+                backup_id = backups._tokens.open_handle(http_context, handle)
+                assert backup_id not in http_id_states
+                http_ids.append(backup_id)
+                http_id_states[backup_id] = state
+            assert http_ids == expected_backup_order
+            assert len(http_id_states) == len(http_items) == 101
+            assert http_id_states == expected_backup_states
+            assert archive_trap.calls == []
+
             unavailable = await signed("/api/v1/overview")
             assert unavailable.status_code == 503
             assert unavailable.headers["cache-control"] == "no-store"
             assert unavailable.json() == {"detail": {"code": "owner_read_unavailable"}}
 
             original_revalidate = service.require_current_loopback_principal
             final_checks = 0
 
             async def revoke_before_publication(current: Any) -> Any:
                 nonlocal final_checks
@@ -449,19 +625,26 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
                 if final_checks == 2:
                     with engine.begin() as connection:
                         connection.exec_driver_sql(
                             "UPDATE current_owner_authority SET owner_generation=2 "
                             "WHERE household_id=?",
                             (str(household_id),),
                         )
                 return await original_revalidate(current)
 
             service.require_current_loopback_principal = revoke_before_publication
-            rejected = await signed(f"/api/v1/profiles/{profile_id}")
+            before_rollbacks = len(rollback_events)
+            rejected = await signed("/api/v1/backups")
             assert rejected.status_code == 401
             assert rejected.headers["cache-control"] == "no-store"
             assert final_checks == 2
+            assert len(rollback_events) > before_rollbacks
 
+        before_rollbacks = len(rollback_events)
         with pytest.raises(PermissionError):
-            await runtime.reads.profile(context, profile_id)
+            await runtime.reads.backups(context, BackupFilter())
+        assert len(rollback_events) == before_rollbacks + 1
+        assert archive_trap.calls == []
     finally:
+        if observing_rollbacks:
+            sa.event.remove(engine, "rollback", record_rollback)
         await factory.aclose()
