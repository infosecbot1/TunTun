from __future__ import annotations

import base64
import binascii
import ctypes
import errno
import hashlib
import hmac
import os
import re
import stat
import sys
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from tuntun_contracts.base import (
    ContractParseError,
    JSONValue,
    canonical_mapping_bytes,
    parse_bounded_json_value,
)
from tuntun_core.config.secure_paths import (
    OwnedDirectory,
    absolute_lexical_path,
    open_owned_directory,
    open_trusted_directory,
    require_no_unsafe_acl,
)

MAGIC = b"TTBK1"
FORMAT = "TTBK1"
VERSION = 1
MAX_HEADER_BYTES = 65_536
MAX_HEADER = MAX_HEADER_BYTES
CHUNK_BYTES = 4 * 1024 * 1024
MAX_PLAINTEXT_BYTES = 512 << 20
MAX_CHUNKS = (MAX_PLAINTEXT_BYTES + CHUNK_BYTES - 1) // CHUNK_BYTES
MAX_RECIPIENTS = 8
MAX_ARCHIVE_BYTES = 9 + MAX_HEADER_BYTES + MAX_PLAINTEXT_BYTES + MAX_CHUNKS * (4 + 16)
MAX_IN_MEMORY_ARCHIVE_PLAINTEXT_BYTES = 1_048_576

_AES_KEY_BYTES = 32
_AES_GCM_NONCE_BYTES = 12
_AES_GCM_TAG_BYTES = 16
_MAX_RECOVERY_BUNDLE_BYTES = 16_384
_ARCHIVE_ID_BYTES = 16
_CHUNK_NONCE_PREFIX_BYTES = 8
_HEADER_AUTHENTICATION_ALGORITHM = "AES-256-GCM-empty"
_RECOVERY_BUNDLE_SCHEMA = "tuntun.backup.recovery-key-bundle.v1"
_HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$", flags=re.ASCII)
_HEX_ARCHIVE_ID = re.compile(r"^[0-9a-f]{32}$", flags=re.ASCII)
_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$", flags=re.ASCII)
_TEMPORARY_NAME = re.compile(r"^[.]tuntun-restore-[0-9a-f]{32}[.]tmp$", flags=re.ASCII)
_FINAL_NAME = re.compile(r"^verified-[0-9a-f]{32}[.]snapshot$", flags=re.ASCII)
_PRIVATE_FILE_MODE = 0o600
_PRIVATE_DIRECTORY_MODE = 0o700
_READ_FLAGS = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK
_CREATE_FLAGS = os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW
_DARWIN_RENAME_EXCL = 0x4
_LINUX_RENAME_NOREPLACE = 1


def _max_archive_bytes_for_plaintext(plaintext_bytes: int) -> int:
    if type(plaintext_bytes) is not int or not 1 <= plaintext_bytes <= MAX_PLAINTEXT_BYTES:
        raise BackupFormatError("total_plaintext_bytes")
    chunk_count = (plaintext_bytes + CHUNK_BYTES - 1) // CHUNK_BYTES
    return 9 + MAX_HEADER_BYTES + plaintext_bytes + chunk_count * (4 + _AES_GCM_TAG_BYTES)


class BackupFormatError(ValueError):
    """A backup archive or restore target failed closed."""


@dataclass(frozen=True, slots=True)
class BackupPrefix:
    header_length: int


@dataclass(frozen=True, slots=True)
class BackupManifest:
    archive_id: str
    manifest_sha256: str
    plaintext_sha256: str
    total_plaintext_bytes: int
    chunk_count: int


@dataclass(frozen=True, slots=True)
class VerifiedBackup:
    manifest: BackupManifest
    path: Path
    device: int
    inode: int
    plaintext_bytes: int
    plaintext_sha256: str
    recovery_key_bundle: RecoveryKeyBundle | None = None


@dataclass(frozen=True, slots=True)
class VerifiedBackupPayload:
    manifest: BackupManifest
    plaintext: bytes
    plaintext_bytes: int
    plaintext_sha256: str
    recovery_key_bundle: RecoveryKeyBundle | None = None


@dataclass(frozen=True, slots=True)
class VerifiedBackupStagedSnapshot:
    path: Path
    descriptor: int
    device: int
    inode: int
    plaintext_bytes: int
    plaintext_sha256: str

    def close(self) -> None:
        os.close(self.descriptor)

    def unlink_if_named(self) -> None:
        try:
            named = os.stat(self.path, follow_symlinks=False)
        except OSError:
            return
        if (named.st_dev, named.st_ino) != (self.device, self.inode):
            return
        with suppress(OSError):
            self.path.unlink()

    def require_named(
        self,
        path: Path | None = None,
        *,
        invalid_code: str = "restore_verified_snapshot_invalid",
    ) -> None:
        _require_staged_backup_snapshot_named_descriptor(
            self.descriptor,
            self.path if path is None else path,
            self,
            max_links=1,
            invalid_code=invalid_code,
        )

    def require_published_at(
        self,
        path: Path,
        *,
        invalid_code: str = "restore_target_invalid",
    ) -> None:
        try:
            descriptor = os.open(path, _READ_FLAGS)
        except OSError as error:
            raise PermissionError(invalid_code) from error
        try:
            _require_staged_backup_snapshot_named_descriptor(
                descriptor,
                path,
                self,
                max_links=2,
                invalid_code=invalid_code,
            )
            _require_staged_backup_snapshot_descriptor(
                self.descriptor,
                self,
                max_links=2,
                invalid_code=invalid_code,
            )
            digest = _hash_verified_backup_descriptor(
                descriptor,
                size=self.plaintext_bytes,
                invalid_code=invalid_code,
            )
            if not hmac.compare_digest(digest, self.plaintext_sha256):
                raise PermissionError(invalid_code)
        finally:
            os.close(descriptor)


def copy_verified_backup_snapshot(
    verified: VerifiedBackup,
    destination: Path,
    *,
    invalid_code: str = "restore_verified_snapshot_invalid",
) -> None:
    """Copy a verified plaintext snapshot while binding the copy to its descriptor.

    The VerifiedBackup path is only a locator. The trust boundary is the device,
    inode, size, and plaintext digest recorded when the archive was verified.
    """
    staged = stage_verified_backup_snapshot(
        verified,
        destination,
        invalid_code=invalid_code,
    )
    staged.close()


def stage_verified_backup_snapshot(
    verified: VerifiedBackup,
    destination: Path,
    *,
    invalid_code: str = "restore_verified_snapshot_invalid",
) -> VerifiedBackupStagedSnapshot:
    """Stage a verified plaintext snapshot and keep its destination fd open."""
    _require_verified_backup_snapshot_metadata(verified, invalid_code=invalid_code)
    source_descriptor = _open_verified_backup_snapshot(verified, invalid_code=invalid_code)
    try:
        return _stage_verified_backup_descriptor_to_destination(
            source_descriptor,
            verified,
            destination,
            expected_bytes=verified.plaintext_bytes,
            expected_sha256=verified.plaintext_sha256,
            require_exact_snapshot=True,
            invalid_code=invalid_code,
        )
    finally:
        os.close(source_descriptor)


def copy_current_verified_backup_snapshot(
    verified: VerifiedBackup,
    destination: Path,
    *,
    invalid_code: str = "restore_verified_snapshot_invalid",
) -> None:
    """Copy the current bytes of a verified snapshot inode from a retained descriptor.

    Fresh-Mac staging intentionally writes restore challenge state into the decrypted
    snapshot before activation. The inode still must be the originally verified
    private regular file, and the digest used for the destination copy is bound to
    the descriptor kept open through hashing and copying.
    """
    staged = stage_current_verified_backup_snapshot(
        verified,
        destination,
        invalid_code=invalid_code,
    )
    staged.close()


def stage_current_verified_backup_snapshot(
    verified: VerifiedBackup,
    destination: Path,
    *,
    invalid_code: str = "restore_verified_snapshot_invalid",
) -> VerifiedBackupStagedSnapshot:
    """Stage the current bytes of a verified snapshot inode and keep its fd open."""
    _require_verified_backup_snapshot_metadata(verified, invalid_code=invalid_code)
    source_descriptor = _open_verified_backup_snapshot_inode(
        verified,
        invalid_code=invalid_code,
    )
    try:
        current = _require_verified_backup_snapshot_inode(
            source_descriptor,
            verified,
            invalid_code=invalid_code,
        )
        current_sha256 = _hash_verified_backup_descriptor(
            source_descriptor,
            size=current.st_size,
            invalid_code=invalid_code,
        )
        after_hash = _require_verified_backup_snapshot_inode(
            source_descriptor,
            verified,
            invalid_code=invalid_code,
        )
        if current.st_size != after_hash.st_size:
            raise PermissionError(invalid_code)
        return _stage_verified_backup_descriptor_to_destination(
            source_descriptor,
            verified,
            destination,
            expected_bytes=current.st_size,
            expected_sha256=current_sha256,
            require_exact_snapshot=False,
            invalid_code=invalid_code,
        )
    finally:
        os.close(source_descriptor)


def _stage_verified_backup_descriptor_to_destination(
    source_descriptor: int,
    verified: VerifiedBackup,
    destination: Path,
    *,
    expected_bytes: int,
    expected_sha256: str,
    require_exact_snapshot: bool,
    invalid_code: str,
) -> VerifiedBackupStagedSnapshot:
    if not isinstance(destination, Path) or not destination.is_absolute():
        raise PermissionError(invalid_code)
    destination_descriptor: int | None = None
    staged = False
    try:
        try:
            destination_descriptor = os.open(destination, _CREATE_FLAGS, _PRIVATE_FILE_MODE)
            os.fchmod(destination_descriptor, _PRIVATE_FILE_MODE)
        except OSError as error:
            raise PermissionError(invalid_code) from error
        copied_bytes, copied_sha256 = _copy_verified_backup_descriptor(
            source_descriptor,
            destination_descriptor,
            max_bytes=expected_bytes,
            invalid_code=invalid_code,
        )
        if copied_bytes != expected_bytes or not hmac.compare_digest(
            copied_sha256,
            expected_sha256,
        ):
            raise PermissionError(invalid_code)
        _require_verified_backup_snapshot_copy_source(
            source_descriptor,
            verified,
            expected_bytes=expected_bytes,
            require_exact_snapshot=require_exact_snapshot,
            invalid_code=invalid_code,
        )
        destination_sha256 = _hash_verified_backup_descriptor(
            destination_descriptor,
            size=expected_bytes,
            invalid_code=invalid_code,
        )
        if not hmac.compare_digest(destination_sha256, expected_sha256):
            raise PermissionError(invalid_code)
        source_sha256 = _hash_verified_backup_descriptor(
            source_descriptor,
            size=expected_bytes,
            invalid_code=invalid_code,
        )
        if not hmac.compare_digest(source_sha256, expected_sha256):
            raise PermissionError(invalid_code)
        _require_verified_backup_snapshot_copy_source(
            source_descriptor,
            verified,
            expected_bytes=expected_bytes,
            require_exact_snapshot=require_exact_snapshot,
            invalid_code=invalid_code,
        )
        os.fsync(destination_descriptor)
        snapshot = _staged_backup_snapshot_from_descriptor(
            destination_descriptor,
            destination,
            expected_bytes=expected_bytes,
            expected_sha256=expected_sha256,
            invalid_code=invalid_code,
        )
        staged = True
        destination_descriptor = None
        return snapshot
    except OSError as error:
        raise PermissionError(invalid_code) from error
    finally:
        if destination_descriptor is not None:
            with suppress(OSError):
                os.close(destination_descriptor)
            if not staged:
                with suppress(OSError):
                    destination.unlink()


@dataclass(frozen=True, slots=True)
class BackupPublishContext:
    quarantine_dir_fd: int
    temporary_name: str
    final_name: str
    expected_device: int
    expected_inode: int
    plaintext_bytes: int
    manifest: BackupManifest


@dataclass(frozen=True, slots=True)
class BackupRecipient:
    kind: Literal["local-slot", "x25519"]
    recipient_id: str
    key_id: str
    public_key: bytes | None = None

    @classmethod
    def local_slot(cls, recipient_id: str, key_id: str) -> BackupRecipient:
        return cls("local-slot", recipient_id, key_id)

    @classmethod
    def x25519(cls, recipient_id: str, key_id: str, public_key: bytes) -> BackupRecipient:
        return cls("x25519", recipient_id, key_id, public_key)

    def __post_init__(self) -> None:
        _validate_token(self.recipient_id, label="recipient_id")
        _validate_token(self.key_id, label="key_id")
        if self.kind == "local-slot":
            if self.public_key is not None:
                raise ValueError("local-slot recipient must not include a public key")
        elif self.kind == "x25519":
            _validate_bytes(self.public_key, length=32, label="x25519 public key")
        else:
            raise ValueError("recipient kind is invalid")


@dataclass(frozen=True, slots=True)
class BackupKeyMaterial:
    name: str
    key_id: str
    root_key: bytes

    def __post_init__(self) -> None:
        _validate_token(self.name, label="key material name")
        _validate_token(self.key_id, label="key material key id")
        _validate_bytes(self.root_key, length=_AES_KEY_BYTES, label="key material root")


@dataclass(frozen=True, slots=True)
class RecoveryKeyBundle:
    sqlcipher_db_key: BackupKeyMaterial
    audit_hmac_keys: tuple[BackupKeyMaterial, ...]
    record_encryption_roots: tuple[BackupKeyMaterial, ...]
    archive_data_key: BackupKeyMaterial

    @classmethod
    def single(
        cls,
        *,
        sqlcipher_db_key: bytes,
        audit_hmac_key: bytes,
        record_encryption_root: bytes,
        archive_data_key: bytes,
    ) -> RecoveryKeyBundle:
        return cls(
            sqlcipher_db_key=BackupKeyMaterial(
                name="sqlcipher.database",
                key_id="root-v1",
                root_key=sqlcipher_db_key,
            ),
            audit_hmac_keys=(
                BackupKeyMaterial(
                    name="audit.hmac",
                    key_id="hmac-v1",
                    root_key=audit_hmac_key,
                ),
            ),
            record_encryption_roots=(
                BackupKeyMaterial(
                    name="records.root",
                    key_id="root-v1",
                    root_key=record_encryption_root,
                ),
            ),
            archive_data_key=BackupKeyMaterial(
                name="backup.archive",
                key_id="archive-data-v1",
                root_key=archive_data_key,
            ),
        )

    def __post_init__(self) -> None:
        if type(self.sqlcipher_db_key) is not BackupKeyMaterial:
            raise TypeError("SQLCipher database key material must be exact")
        if type(self.archive_data_key) is not BackupKeyMaterial:
            raise TypeError("archive data key material must be exact")
        if (
            type(self.audit_hmac_keys) is not tuple
            or not self.audit_hmac_keys
            or any(type(item) is not BackupKeyMaterial for item in self.audit_hmac_keys)
        ):
            raise TypeError("audit HMAC key material must be a non-empty exact tuple")
        if (
            type(self.record_encryption_roots) is not tuple
            or not self.record_encryption_roots
            or any(type(item) is not BackupKeyMaterial for item in self.record_encryption_roots)
        ):
            raise TypeError("record encryption roots must be a non-empty exact tuple")
        material_ids = (
            (self.sqlcipher_db_key.name, self.sqlcipher_db_key.key_id),
            *((item.name, item.key_id) for item in self.audit_hmac_keys),
            *((item.name, item.key_id) for item in self.record_encryption_roots),
            (self.archive_data_key.name, self.archive_data_key.key_id),
        )
        if len(set(material_ids)) != len(material_ids):
            raise ValueError("recovery key bundle material ids must be unique")


@dataclass(frozen=True, slots=True)
class BackupKeyBundle:
    local_slot_key: bytes | None = None
    archive_key: bytes | None = None
    recovery_bundle: RecoveryKeyBundle | None = None

    def __post_init__(self) -> None:
        if self.local_slot_key is not None:
            _validate_bytes(self.local_slot_key, length=_AES_KEY_BYTES, label="local slot key")
        if self.archive_key is not None:
            _validate_bytes(self.archive_key, length=_AES_KEY_BYTES, label="archive key")
        if self.recovery_bundle is not None:
            if type(self.recovery_bundle) is not RecoveryKeyBundle:
                raise TypeError("recovery key bundle must be exact")
            if (
                self.archive_key is not None
                and self.archive_key != self.recovery_bundle.archive_data_key.root_key
            ):
                raise ValueError("archive key must match recovery bundle archive data key")


@dataclass(frozen=True, slots=True)
class BackupIdentity:
    recipient_id: str
    key_id: str
    local_slot_key: bytes | None = None
    x25519_private_key: x25519.X25519PrivateKey | None = None

    @classmethod
    def local_slot(cls, recipient_id: str, key_id: str, local_slot_key: bytes) -> BackupIdentity:
        return cls(recipient_id, key_id, local_slot_key=local_slot_key)

    @classmethod
    def x25519(
        cls,
        recipient_id: str,
        key_id: str,
        private_key: x25519.X25519PrivateKey,
    ) -> BackupIdentity:
        return cls(recipient_id, key_id, x25519_private_key=private_key)

    def __post_init__(self) -> None:
        _validate_token(self.recipient_id, label="recipient_id")
        _validate_token(self.key_id, label="key_id")
        if (self.local_slot_key is None) == (self.x25519_private_key is None):
            raise ValueError("backup identity must contain exactly one unwrap authority")
        if self.local_slot_key is not None:
            _validate_bytes(self.local_slot_key, length=_AES_KEY_BYTES, label="local slot key")
        if self.x25519_private_key is not None and not isinstance(
            self.x25519_private_key,
            x25519.X25519PrivateKey,
        ):
            raise TypeError("x25519 private key must implement X25519PrivateKey")


@dataclass(frozen=True, slots=True)
class _ChunkPlan:
    index: int
    plaintext_length: int
    ciphertext_length: int


@dataclass(frozen=True, slots=True)
class _Header:
    raw: bytes
    authentication_aad: bytes
    authentication_nonce: bytes
    authentication_tag: bytes
    manifest: Mapping[str, JSONValue]
    manifest_sha256: str
    slots: tuple[Mapping[str, JSONValue], ...]
    chunk_nonce_prefix: bytes
    chunk_plans: tuple[_ChunkPlan, ...]
    public_manifest: BackupManifest


@dataclass(frozen=True, slots=True)
class _UnwrappedSlot:
    archive_key: bytes
    recovery_key_bundle: RecoveryKeyBundle | None = None


@dataclass(slots=True)
class _OpenedPath:
    path: Path
    parent: OwnedDirectory
    name: str
    descriptor: int
    device: int
    inode: int
    size: int

    def close(self) -> None:
        try:
            os.close(self.descriptor)
        finally:
            self.parent.close()

    def revalidate(self) -> None:
        try:
            opened = os.fstat(self.descriptor)
            named = os.stat(self.name, dir_fd=self.parent.fd, follow_symlinks=False)
        except OSError:
            raise BackupFormatError("archive_or_quarantine_identity") from None
        if (
            not stat.S_ISREG(opened.st_mode)
            or not stat.S_ISREG(named.st_mode)
            or (opened.st_dev, opened.st_ino, opened.st_size)
            != (self.device, self.inode, self.size)
            or (named.st_dev, named.st_ino, named.st_size) != (self.device, self.inode, self.size)
            or opened.st_nlink != 1
            or named.st_nlink != 1
        ):
            raise BackupFormatError("archive_or_quarantine_identity")


class _NonceRegistry:
    def __init__(self) -> None:
        self._seen: set[bytes] = set()

    def add(self, nonce: bytes) -> None:
        _validate_bytes(nonce, length=_AES_GCM_NONCE_BYTES, label="nonce")
        if nonce in self._seen:
            raise BackupFormatError("nonce_reuse")
        self._seen.add(nonce)


def _validate_bytes(value: object, *, length: int, label: str) -> bytes:
    if type(value) is not bytes:
        raise TypeError(f"{label} must be exact bytes")
    result = value
    if len(result) != length:
        raise ValueError(f"{label} must be {length} bytes")
    return result


def _validate_token(value: object, *, label: str) -> str:
    if type(value) is not str or _TOKEN.fullmatch(value) is None:
        raise ValueError(f"{label} must be bounded canonical ASCII")
    return value


def _header_token(value: object) -> str:
    try:
        return _validate_token(value, label="header")
    except ValueError as error:
        raise BackupFormatError("header") from error


def _hex_sha256(value: object, *, label: str) -> str:
    if type(value) is not str or _HEX_SHA256.fullmatch(value) is None:
        raise BackupFormatError(label)
    return value


def _archive_id(value: object) -> str:
    if type(value) is not str or _HEX_ARCHIVE_ID.fullmatch(value) is None:
        raise BackupFormatError("manifest")
    return value


def _exact_int(value: object, *, label: str) -> int:
    if type(value) is not int:
        raise BackupFormatError(label)
    return value


def _b64(value: object, *, expected_bytes: int, label: str) -> bytes:
    if type(value) is not str:
        raise BackupFormatError(label)
    try:
        decoded = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as error:
        raise BackupFormatError(label) from error
    if len(decoded) != expected_bytes or base64.b64encode(decoded).decode("ascii") != value:
        raise BackupFormatError(label)
    return decoded


def _b64_bounded(
    value: object,
    *,
    minimum_bytes: int,
    maximum_bytes: int,
    label: str,
) -> bytes:
    if type(value) is not str:
        raise BackupFormatError(label)
    try:
        decoded = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as error:
        raise BackupFormatError(label) from error
    if (
        not minimum_bytes <= len(decoded) <= maximum_bytes
        or base64.b64encode(decoded).decode("ascii") != value
    ):
        raise BackupFormatError(label)
    return decoded


def _b64_text(value: bytes) -> str:
    return base64.b64encode(value).decode("ascii")


def _canonical(value: Mapping[str, object]) -> bytes:
    try:
        return canonical_mapping_bytes(cast(Mapping[str, Any], value))
    except (ContractParseError, TypeError, ValueError) as error:
        raise BackupFormatError("header") from error


def _require_keys(value: Mapping[str, object], keys: frozenset[str], *, label: str) -> None:
    if frozenset(value) != keys:
        raise BackupFormatError(label)


def _as_mapping(value: object, *, label: str) -> Mapping[str, JSONValue]:
    if type(value) is not dict or any(type(key) is not str for key in value):
        raise BackupFormatError(label)
    return cast(Mapping[str, JSONValue], value)


def _as_sequence(value: object, *, label: str) -> Sequence[JSONValue]:
    if type(value) is not list:
        raise BackupFormatError(label)
    return cast(Sequence[JSONValue], value)


def _key_material_mapping(material: BackupKeyMaterial) -> dict[str, object]:
    if type(material) is not BackupKeyMaterial:
        raise BackupFormatError("recovery_bundle")
    return {
        "key_id": material.key_id,
        "name": material.name,
        "root_key_b64": _b64_text(material.root_key),
    }


def _key_material_from_mapping(value: object) -> BackupKeyMaterial:
    mapping = _as_mapping(value, label="recovery_bundle")
    _require_keys(
        cast(Mapping[str, object], mapping),
        frozenset({"key_id", "name", "root_key_b64"}),
        label="recovery_bundle",
    )
    return BackupKeyMaterial(
        name=_header_token(mapping["name"]),
        key_id=_header_token(mapping["key_id"]),
        root_key=_b64(
            mapping["root_key_b64"],
            expected_bytes=_AES_KEY_BYTES,
            label="recovery_bundle",
        ),
    )


def _recovery_bundle_bytes(bundle: RecoveryKeyBundle) -> bytes:
    if type(bundle) is not RecoveryKeyBundle:
        raise BackupFormatError("recovery_bundle")
    payload = {
        "archive_data_key": _key_material_mapping(bundle.archive_data_key),
        "audit_hmac_keys": [_key_material_mapping(material) for material in bundle.audit_hmac_keys],
        "record_encryption_roots": [
            _key_material_mapping(material) for material in bundle.record_encryption_roots
        ],
        "schema_version": _RECOVERY_BUNDLE_SCHEMA,
        "sqlcipher_db_key": _key_material_mapping(bundle.sqlcipher_db_key),
    }
    encoded = _canonical(payload)
    if len(encoded) > _MAX_RECOVERY_BUNDLE_BYTES:
        raise BackupFormatError("recovery_bundle")
    return encoded


def _recovery_bundle_from_bytes(raw: bytes) -> RecoveryKeyBundle:
    if type(raw) is not bytes or not 1 <= len(raw) <= _MAX_RECOVERY_BUNDLE_BYTES:
        raise BackupFormatError("recovery_bundle")
    try:
        parsed = parse_bounded_json_value(raw, max_bytes=_MAX_RECOVERY_BUNDLE_BYTES)
    except ContractParseError as error:
        raise BackupFormatError("recovery_bundle") from error
    mapping = _as_mapping(parsed, label="recovery_bundle")
    _require_keys(
        cast(Mapping[str, object], mapping),
        frozenset(
            {
                "archive_data_key",
                "audit_hmac_keys",
                "record_encryption_roots",
                "schema_version",
                "sqlcipher_db_key",
            }
        ),
        label="recovery_bundle",
    )
    if mapping["schema_version"] != _RECOVERY_BUNDLE_SCHEMA:
        raise BackupFormatError("recovery_bundle")
    audit = tuple(
        _key_material_from_mapping(item)
        for item in _as_sequence(mapping["audit_hmac_keys"], label="recovery_bundle")
    )
    records = tuple(
        _key_material_from_mapping(item)
        for item in _as_sequence(mapping["record_encryption_roots"], label="recovery_bundle")
    )
    try:
        return RecoveryKeyBundle(
            sqlcipher_db_key=_key_material_from_mapping(mapping["sqlcipher_db_key"]),
            audit_hmac_keys=audit,
            record_encryption_roots=records,
            archive_data_key=_key_material_from_mapping(mapping["archive_data_key"]),
        )
    except (TypeError, ValueError) as error:
        raise BackupFormatError("recovery_bundle") from error


def _read_exact(descriptor: int, size: int) -> bytes:
    if type(size) is not int or size < 0 or size > MAX_ARCHIVE_BYTES:
        raise BackupFormatError("chunk_length")
    chunks: list[bytes] = []
    remaining = size
    while remaining:
        try:
            chunk = os.read(descriptor, min(remaining, 64 * 1024))
        except BlockingIOError as error:
            raise BackupFormatError("archive_or_quarantine_identity") from error
        if not chunk:
            raise BackupFormatError("truncated")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _write_all(descriptor: int, raw: bytes) -> None:
    view = memoryview(raw)
    offset = 0
    while offset < len(view):
        written = os.write(descriptor, view[offset:])
        if written <= 0:
            raise OSError(errno.EIO, "short backup write")
        offset += written


def _hash_descriptor(descriptor: int, *, size: int) -> str:
    if type(size) is not int or not 0 <= size <= MAX_PLAINTEXT_BYTES:
        raise BackupFormatError("total_plaintext_bytes")
    digest = hashlib.sha256()
    offset = 0
    while offset < size:
        try:
            chunk = os.pread(descriptor, min(size - offset, 1024 * 1024), offset)
        except OSError as error:
            raise BackupFormatError("archive_or_quarantine_identity") from error
        if not chunk:
            raise BackupFormatError("archive_or_quarantine_identity")
        digest.update(chunk)
        offset += len(chunk)
    try:
        if os.fstat(descriptor).st_size != size:
            raise BackupFormatError("archive_or_quarantine_identity")
    except OSError as error:
        raise BackupFormatError("archive_or_quarantine_identity") from error
    return digest.hexdigest()


def _staged_backup_snapshot_from_descriptor(
    descriptor: int,
    path: Path,
    *,
    expected_bytes: int,
    expected_sha256: str,
    invalid_code: str,
) -> VerifiedBackupStagedSnapshot:
    opened = _require_staged_backup_snapshot_named_descriptor(
        descriptor,
        path,
        expected=None,
        max_links=1,
        invalid_code=invalid_code,
    )
    if opened.st_size != expected_bytes:
        raise PermissionError(invalid_code)
    return VerifiedBackupStagedSnapshot(
        path=path,
        descriptor=descriptor,
        device=opened.st_dev,
        inode=opened.st_ino,
        plaintext_bytes=expected_bytes,
        plaintext_sha256=expected_sha256,
    )


def _require_staged_backup_snapshot_named_descriptor(
    descriptor: int,
    path: Path,
    expected: VerifiedBackupStagedSnapshot | None,
    *,
    max_links: int,
    invalid_code: str,
) -> os.stat_result:
    try:
        opened = os.fstat(descriptor)
        named = os.stat(path, follow_symlinks=False)
    except OSError as error:
        raise PermissionError(invalid_code) from error
    _require_staged_backup_snapshot_stat(
        opened,
        expected,
        max_links=max_links,
        invalid_code=invalid_code,
    )
    _require_staged_backup_snapshot_stat(
        named,
        expected,
        max_links=max_links,
        invalid_code=invalid_code,
    )
    identity_fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_uid")
    if any(getattr(opened, field) != getattr(named, field) for field in identity_fields):
        raise PermissionError(invalid_code)
    return opened


def _require_staged_backup_snapshot_descriptor(
    descriptor: int,
    expected: VerifiedBackupStagedSnapshot,
    *,
    max_links: int,
    invalid_code: str,
) -> os.stat_result:
    try:
        opened = os.fstat(descriptor)
    except OSError as error:
        raise PermissionError(invalid_code) from error
    return _require_staged_backup_snapshot_stat(
        opened,
        expected,
        max_links=max_links,
        invalid_code=invalid_code,
    )


def _require_staged_backup_snapshot_stat(
    value: os.stat_result,
    expected: VerifiedBackupStagedSnapshot | None,
    *,
    max_links: int,
    invalid_code: str,
) -> os.stat_result:
    if (
        not stat.S_ISREG(value.st_mode)
        or value.st_uid != os.geteuid()
        or stat.S_IMODE(value.st_mode) != _PRIVATE_FILE_MODE
        or not 1 <= value.st_nlink <= max_links
    ):
        raise PermissionError(invalid_code)
    if expected is not None and (
        value.st_dev != expected.device
        or value.st_ino != expected.inode
        or value.st_size != expected.plaintext_bytes
    ):
        raise PermissionError(invalid_code)
    return value


def _require_verified_backup_snapshot_metadata(
    verified: VerifiedBackup,
    *,
    invalid_code: str,
) -> None:
    if type(verified) is not VerifiedBackup:
        raise TypeError("verified backup must be exact")
    if not isinstance(verified.path, Path) or not verified.path.is_absolute():
        raise PermissionError(invalid_code)
    if (
        type(verified.device) is not int
        or verified.device < 0
        or type(verified.inode) is not int
        or verified.inode < 0
        or type(verified.plaintext_bytes) is not int
        or not 0 <= verified.plaintext_bytes <= MAX_PLAINTEXT_BYTES
        or type(verified.plaintext_sha256) is not str
        or _HEX_SHA256.fullmatch(verified.plaintext_sha256) is None
        or verified.manifest.total_plaintext_bytes != verified.plaintext_bytes
        or verified.manifest.plaintext_sha256 != verified.plaintext_sha256
    ):
        raise PermissionError(invalid_code)


def _open_verified_backup_snapshot(
    verified: VerifiedBackup,
    *,
    invalid_code: str,
) -> int:
    try:
        descriptor = os.open(verified.path, _READ_FLAGS)
    except OSError as error:
        raise PermissionError(invalid_code) from error
    try:
        _require_verified_backup_snapshot_descriptor(
            descriptor,
            verified,
            invalid_code=invalid_code,
        )
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def _open_verified_backup_snapshot_inode(
    verified: VerifiedBackup,
    *,
    invalid_code: str,
) -> int:
    try:
        descriptor = os.open(verified.path, _READ_FLAGS)
    except OSError as error:
        raise PermissionError(invalid_code) from error
    try:
        _require_verified_backup_snapshot_inode(
            descriptor,
            verified,
            invalid_code=invalid_code,
        )
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def _require_verified_backup_snapshot_copy_source(
    descriptor: int,
    verified: VerifiedBackup,
    *,
    expected_bytes: int,
    require_exact_snapshot: bool,
    invalid_code: str,
) -> None:
    if require_exact_snapshot:
        _require_verified_backup_snapshot_descriptor(
            descriptor,
            verified,
            invalid_code=invalid_code,
        )
        return
    current = _require_verified_backup_snapshot_inode(
        descriptor,
        verified,
        invalid_code=invalid_code,
    )
    if current.st_size != expected_bytes:
        raise PermissionError(invalid_code)


def _require_verified_backup_snapshot_descriptor(
    descriptor: int,
    verified: VerifiedBackup,
    *,
    invalid_code: str,
) -> None:
    try:
        opened = os.fstat(descriptor)
        named = os.stat(verified.path, follow_symlinks=False)
    except OSError as error:
        raise PermissionError(invalid_code) from error
    expected = (verified.device, verified.inode, verified.plaintext_bytes)
    if (
        not stat.S_ISREG(opened.st_mode)
        or not stat.S_ISREG(named.st_mode)
        or opened.st_uid != os.geteuid()
        or named.st_uid != os.geteuid()
        or stat.S_IMODE(opened.st_mode) != _PRIVATE_FILE_MODE
        or stat.S_IMODE(named.st_mode) != _PRIVATE_FILE_MODE
        or opened.st_nlink != 1
        or named.st_nlink != 1
        or (opened.st_dev, opened.st_ino, opened.st_size) != expected
        or (named.st_dev, named.st_ino, named.st_size) != expected
    ):
        raise PermissionError(invalid_code)
    try:
        require_no_unsafe_acl(descriptor, invalid_code)
    except PermissionError as error:
        raise PermissionError(invalid_code) from error


def _require_verified_backup_snapshot_inode(
    descriptor: int,
    verified: VerifiedBackup,
    *,
    invalid_code: str,
) -> os.stat_result:
    try:
        opened = os.fstat(descriptor)
        named = os.stat(verified.path, follow_symlinks=False)
    except OSError as error:
        raise PermissionError(invalid_code) from error
    if (
        not stat.S_ISREG(opened.st_mode)
        or not stat.S_ISREG(named.st_mode)
        or opened.st_uid != os.geteuid()
        or named.st_uid != os.geteuid()
        or stat.S_IMODE(opened.st_mode) != _PRIVATE_FILE_MODE
        or stat.S_IMODE(named.st_mode) != _PRIVATE_FILE_MODE
        or opened.st_nlink != 1
        or named.st_nlink != 1
        or (opened.st_dev, opened.st_ino) != (verified.device, verified.inode)
        or (named.st_dev, named.st_ino) != (verified.device, verified.inode)
        or opened.st_size < 0
        or opened.st_size > MAX_PLAINTEXT_BYTES
        or opened.st_size != named.st_size
    ):
        raise PermissionError(invalid_code)
    try:
        require_no_unsafe_acl(descriptor, invalid_code)
    except PermissionError as error:
        raise PermissionError(invalid_code) from error
    return opened


def _copy_verified_backup_descriptor(
    source_descriptor: int,
    destination_descriptor: int,
    *,
    max_bytes: int,
    invalid_code: str,
) -> tuple[int, str]:
    digest = hashlib.sha256()
    total = 0
    while True:
        try:
            chunk = os.read(source_descriptor, min(1024 * 1024, max_bytes + 1 - total))
        except BlockingIOError as error:
            raise PermissionError(invalid_code) from error
        except OSError as error:
            raise PermissionError(invalid_code) from error
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise PermissionError(invalid_code)
        digest.update(chunk)
        try:
            _write_all(destination_descriptor, chunk)
        except OSError as error:
            raise PermissionError(invalid_code) from error
    return total, digest.hexdigest()


def _hash_verified_backup_descriptor(
    descriptor: int,
    *,
    size: int,
    invalid_code: str,
) -> str:
    try:
        return _hash_descriptor(descriptor, size=size)
    except BackupFormatError as error:
        raise PermissionError(invalid_code) from error


def _chunk_nonce(prefix: bytes, index: int) -> bytes:
    return prefix + index.to_bytes(4, "big")


def _chunk_aad(header_sha256: str, index: int) -> bytes:
    return _canonical(
        {
            "domain": "ttbk1-chunk",
            "format": FORMAT,
            "header_sha256": header_sha256,
            "index": index,
        }
    )


def _slot_public(slot: Mapping[str, JSONValue]) -> dict[str, object]:
    fields: dict[str, object] = {
        "kind": slot["kind"],
        "key_id": slot["key_id"],
        "nonce_b64": slot["nonce_b64"],
        "recipient_id": slot["recipient_id"],
    }
    if slot["kind"] == "x25519":
        fields["ephemeral_public_key_b64"] = slot["ephemeral_public_key_b64"]
        fields["recovery_bundle_nonce_b64"] = slot["recovery_bundle_nonce_b64"]
    return fields


def _slot_aad(manifest: Mapping[str, JSONValue], slot_public: Mapping[str, object]) -> bytes:
    manifest_digest = hashlib.sha256(_canonical(cast(Mapping[str, object], manifest))).hexdigest()
    return _canonical(
        {
            "domain": "ttbk1-key-slot",
            "format": FORMAT,
            "manifest_sha256": manifest_digest,
            "slot": dict(slot_public),
        }
    )


def _recovery_bundle_aad(
    manifest: Mapping[str, JSONValue],
    slot_public: Mapping[str, object],
) -> bytes:
    manifest_digest = hashlib.sha256(_canonical(cast(Mapping[str, object], manifest))).hexdigest()
    return _canonical(
        {
            "domain": "ttbk1-recovery-bundle-slot",
            "format": FORMAT,
            "manifest_sha256": manifest_digest,
            "slot": dict(slot_public),
        }
    )


def _header_authentication_aad(header: Mapping[str, JSONValue]) -> bytes:
    authentication = _as_mapping(header["header_authentication"], label="header")
    return _canonical(
        {
            "format": header["format"],
            "header_authentication": {
                "algorithm": authentication["algorithm"],
                "nonce_b64": authentication["nonce_b64"],
            },
            "manifest": header["manifest"],
            "manifest_sha256": header["manifest_sha256"],
            "slots": header["slots"],
        }
    )


def _x25519_public_bytes(public_key: x25519.X25519PublicKey) -> bytes:
    return public_key.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )


def _x25519_wrapping_key(
    *,
    private_key: x25519.X25519PrivateKey,
    public_key: x25519.X25519PublicKey,
    salt: bytes,
    info: bytes,
    error_label: str,
) -> bytes:
    try:
        shared = private_key.exchange(public_key)
    except ValueError as error:
        raise BackupFormatError(error_label) from error
    return HKDF(
        algorithm=hashes.SHA256(),
        length=_AES_KEY_BYTES,
        salt=salt,
        info=info,
    ).derive(shared)


def _require_private_regular_file(
    descriptor: int,
    *,
    name: str,
    parent_descriptor: int,
    expected_uid: int,
) -> os.stat_result:
    try:
        opened = os.fstat(descriptor)
        named = os.stat(name, dir_fd=parent_descriptor, follow_symlinks=False)
    except OSError:
        raise BackupFormatError("archive_or_quarantine_identity") from None
    if (
        not stat.S_ISREG(opened.st_mode)
        or not stat.S_ISREG(named.st_mode)
        or opened.st_uid != expected_uid
        or named.st_uid != expected_uid
        or stat.S_IMODE(opened.st_mode) != _PRIVATE_FILE_MODE
        or stat.S_IMODE(named.st_mode) != _PRIVATE_FILE_MODE
        or opened.st_nlink != 1
        or named.st_nlink != 1
        or (opened.st_dev, opened.st_ino) != (named.st_dev, named.st_ino)
    ):
        raise BackupFormatError("archive_or_quarantine_identity")
    try:
        require_no_unsafe_acl(descriptor, "archive_or_quarantine_identity")
    except PermissionError as error:
        raise BackupFormatError("archive_or_quarantine_identity") from error
    return opened


def _split_path(path: Path) -> tuple[Path, str]:
    try:
        absolute = absolute_lexical_path(path)
    except PermissionError as error:
        raise BackupFormatError("archive_or_quarantine_identity") from error
    name = absolute.name
    if not name or name in {".", ".."} or "/" in name or "\x00" in name:
        raise BackupFormatError("archive_or_quarantine_identity")
    return absolute.parent, name


def _open_regular_path(path: Path) -> _OpenedPath:
    parent_path, name = _split_path(path)
    try:
        parent = open_trusted_directory(parent_path)
    except (OSError, PermissionError) as error:
        raise BackupFormatError("archive_or_quarantine_identity") from error
    descriptor: int | None = None
    try:
        descriptor = os.open(name, _READ_FLAGS, dir_fd=parent.fd)
        opened = _require_private_regular_file(
            descriptor,
            name=name,
            parent_descriptor=parent.fd,
            expected_uid=os.geteuid(),
        )
        return _OpenedPath(
            path=parent.path / name,
            parent=parent,
            name=name,
            descriptor=descriptor,
            device=opened.st_dev,
            inode=opened.st_ino,
            size=opened.st_size,
        )
    except OSError as error:
        if descriptor is not None:
            os.close(descriptor)
        parent.close()
        raise BackupFormatError("archive_or_quarantine_identity") from error
    except BaseException:
        if descriptor is not None:
            os.close(descriptor)
        parent.close()
        raise


def _create_private_path(path: Path) -> tuple[OwnedDirectory, int, str]:
    parent_path, name = _split_path(path)
    if _FINAL_NAME.fullmatch(name) is not None or _TEMPORARY_NAME.fullmatch(name) is not None:
        raise BackupFormatError("archive_or_quarantine_identity")
    try:
        parent = open_trusted_directory(parent_path)
    except (OSError, PermissionError) as error:
        raise BackupFormatError("archive_or_quarantine_identity") from error
    descriptor: int | None = None
    try:
        descriptor = os.open(name, _CREATE_FLAGS, _PRIVATE_FILE_MODE, dir_fd=parent.fd)
        os.fchmod(descriptor, _PRIVATE_FILE_MODE)
        _require_private_regular_file(
            descriptor,
            name=name,
            parent_descriptor=parent.fd,
            expected_uid=os.geteuid(),
        )
        return parent, descriptor, name
    except OSError as error:
        if descriptor is not None:
            os.close(descriptor)
        parent.close()
        raise BackupFormatError("archive_or_quarantine_identity") from error
    except BaseException:
        if descriptor is not None:
            os.close(descriptor)
        parent.close()
        raise


def _rename_noreplace(directory_descriptor: int, source: str, destination: str) -> None:
    if (
        type(directory_descriptor) is not int
        or type(source) is not str
        or type(destination) is not str
        or _TEMPORARY_NAME.fullmatch(source) is None
        or _FINAL_NAME.fullmatch(destination) is None
    ):
        raise BackupFormatError("archive_or_quarantine_identity")
    source_bytes = os.fsencode(source)
    destination_bytes = os.fsencode(destination)
    library = ctypes.CDLL(None, use_errno=True)
    if sys.platform == "darwin":
        try:
            renamer = library.renameatx_np
        except AttributeError:
            raise OSError(errno.ENOTSUP, "atomic rename primitive is unavailable") from None
        renamer.argtypes = [
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_uint,
        ]
        renamer.restype = ctypes.c_int
        arguments = (
            directory_descriptor,
            source_bytes,
            directory_descriptor,
            destination_bytes,
            _DARWIN_RENAME_EXCL,
        )
    elif sys.platform.startswith("linux"):
        try:
            renamer = library.renameat2
        except AttributeError:
            raise OSError(errno.ENOTSUP, "atomic rename primitive is unavailable") from None
        renamer.argtypes = [
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_uint,
        ]
        renamer.restype = ctypes.c_int
        arguments = (
            directory_descriptor,
            source_bytes,
            directory_descriptor,
            destination_bytes,
            _LINUX_RENAME_NOREPLACE,
        )
    else:
        raise OSError(errno.ENOTSUP, "atomic rename primitive is unsupported")
    ctypes.set_errno(0)
    if renamer(*arguments) != 0:
        error_number = ctypes.get_errno()
        if error_number == errno.EEXIST:
            raise FileExistsError(error_number, os.strerror(error_number), destination)
        raise OSError(error_number, os.strerror(error_number), source, destination)


def _manifest_from_mapping(
    manifest: Mapping[str, JSONValue],
    manifest_sha256: str,
) -> BackupManifest:
    return BackupManifest(
        archive_id=_archive_id(manifest["archive_id"]),
        manifest_sha256=manifest_sha256,
        plaintext_sha256=_hex_sha256(manifest["plaintext_sha256"], label="manifest"),
        total_plaintext_bytes=_exact_int(
            manifest["total_plaintext_bytes"],
            label="total_plaintext_bytes",
        ),
        chunk_count=_exact_int(manifest["chunk_count"], label="chunk_count"),
    )


def _validate_manifest(
    manifest: Mapping[str, JSONValue],
    manifest_sha256: str,
) -> tuple[bytes, tuple[_ChunkPlan, ...], BackupManifest]:
    _require_keys(
        cast(Mapping[str, object], manifest),
        frozenset(
            {
                "archive_id",
                "chunk_count",
                "chunk_nonce_prefix_b64",
                "chunks",
                "manifest_schema",
                "plaintext_sha256",
                "total_plaintext_bytes",
            }
        ),
        label="manifest",
    )
    if manifest["manifest_schema"] != "tuntun.backup.manifest.v1":
        raise BackupFormatError("manifest")
    _archive_id(manifest["archive_id"])
    _hex_sha256(manifest["plaintext_sha256"], label="manifest")
    chunk_count = _exact_int(manifest["chunk_count"], label="chunk_count")
    total_plaintext_bytes = _exact_int(
        manifest["total_plaintext_bytes"],
        label="total_plaintext_bytes",
    )
    if not 1 <= chunk_count <= MAX_CHUNKS:
        raise BackupFormatError("chunk_count")
    if not 1 <= total_plaintext_bytes <= MAX_PLAINTEXT_BYTES:
        raise BackupFormatError("total_plaintext_bytes")
    nonce_prefix = _b64(
        manifest["chunk_nonce_prefix_b64"],
        expected_bytes=_CHUNK_NONCE_PREFIX_BYTES,
        label="authenticated_header_fields",
    )
    chunks = _as_sequence(manifest["chunks"], label="chunk_count")
    if len(chunks) != chunk_count:
        raise BackupFormatError("chunk_count")
    plans: list[_ChunkPlan] = []
    observed_plaintext = 0
    observed_ciphertext = 0
    for expected_index, raw_chunk in enumerate(chunks):
        chunk = _as_mapping(raw_chunk, label="chunk_length")
        _require_keys(
            cast(Mapping[str, object], chunk),
            frozenset({"ciphertext_length", "index", "plaintext_length"}),
            label="chunk_length",
        )
        index = _exact_int(chunk["index"], label="chunk_count")
        plaintext_length = _exact_int(chunk["plaintext_length"], label="chunk_length")
        ciphertext_length = _exact_int(chunk["ciphertext_length"], label="chunk_length")
        if index != expected_index:
            raise BackupFormatError("chunk_count")
        if expected_index < chunk_count - 1:
            if plaintext_length != CHUNK_BYTES:
                raise BackupFormatError("chunk_length")
        elif not 1 <= plaintext_length <= CHUNK_BYTES:
            raise BackupFormatError("chunk_length")
        if ciphertext_length != plaintext_length + _AES_GCM_TAG_BYTES:
            raise BackupFormatError("chunk_length")
        observed_plaintext += plaintext_length
        observed_ciphertext += 4 + ciphertext_length
        if observed_plaintext > MAX_PLAINTEXT_BYTES or observed_ciphertext > MAX_ARCHIVE_BYTES:
            raise BackupFormatError("total_plaintext_bytes")
        plans.append(_ChunkPlan(index, plaintext_length, ciphertext_length))
    if observed_plaintext != total_plaintext_bytes:
        raise BackupFormatError("total_plaintext_bytes")
    return nonce_prefix, tuple(plans), _manifest_from_mapping(manifest, manifest_sha256)


def _parse_header(raw: bytes) -> _Header:
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_HEADER_BYTES:
        raise BackupFormatError("header_length")
    try:
        parsed = parse_bounded_json_value(raw, max_bytes=MAX_HEADER_BYTES)
    except ContractParseError as error:
        raise BackupFormatError("header") from error
    header = _as_mapping(parsed, label="header")
    _require_keys(
        cast(Mapping[str, object], header),
        frozenset(
            {
                "format",
                "header_authentication",
                "manifest",
                "manifest_sha256",
                "slots",
            }
        ),
        label="header",
    )
    if header["format"] != FORMAT:
        raise BackupFormatError("version")
    if _canonical(cast(Mapping[str, object], header)) != raw:
        raise BackupFormatError("header")
    authentication = _as_mapping(header["header_authentication"], label="header")
    _require_keys(
        cast(Mapping[str, object], authentication),
        frozenset({"algorithm", "nonce_b64", "tag_b64"}),
        label="header",
    )
    if authentication["algorithm"] != _HEADER_AUTHENTICATION_ALGORITHM:
        raise BackupFormatError("header")
    authentication_nonce = _b64(
        authentication["nonce_b64"],
        expected_bytes=_AES_GCM_NONCE_BYTES,
        label="header",
    )
    authentication_tag = _b64(
        authentication["tag_b64"],
        expected_bytes=_AES_GCM_TAG_BYTES,
        label="header",
    )
    authentication_aad = _header_authentication_aad(header)
    manifest = _as_mapping(header["manifest"], label="manifest")
    manifest_sha256 = _hex_sha256(header["manifest_sha256"], label="manifest_digest")
    computed_manifest_sha256 = hashlib.sha256(
        _canonical(cast(Mapping[str, object], manifest))
    ).hexdigest()
    if not hmac.compare_digest(manifest_sha256, computed_manifest_sha256):
        raise BackupFormatError("manifest_digest")
    slots = _as_sequence(header["slots"], label="header")
    if not 1 <= len(slots) <= MAX_RECIPIENTS:
        raise BackupFormatError("header")
    parsed_slots = tuple(_validate_slot(raw_slot) for raw_slot in slots)
    nonce_prefix, plans, public_manifest = _validate_manifest(manifest, manifest_sha256)
    _validate_unique_header_nonces(
        nonce_prefix,
        plans,
        parsed_slots,
        authentication_nonce,
    )
    return _Header(
        raw=raw,
        authentication_aad=authentication_aad,
        authentication_nonce=authentication_nonce,
        authentication_tag=authentication_tag,
        manifest=manifest,
        manifest_sha256=manifest_sha256,
        slots=parsed_slots,
        chunk_nonce_prefix=nonce_prefix,
        chunk_plans=plans,
        public_manifest=public_manifest,
    )


def _parse_prefix(raw: bytes) -> BackupPrefix:
    if type(raw) is not bytes or len(raw) != 9:
        raise BackupFormatError("prefix_length")
    if raw[:4] != b"TTBK":
        raise BackupFormatError("magic")
    if raw[4:5] != b"1":
        raise BackupFormatError("version")
    header_length = int.from_bytes(raw[5:9], "big")
    if not 1 <= header_length <= MAX_HEADER_BYTES:
        raise BackupFormatError("header_length")
    return BackupPrefix(header_length)


def validate_ttbk_archive_bytes(
    raw: bytes,
    *,
    max_archive_bytes: int,
) -> BackupManifest:
    if type(raw) is not bytes:
        raise TypeError("backup archive must be exact bytes")
    if type(max_archive_bytes) is not int or not 1 <= max_archive_bytes <= MAX_ARCHIVE_BYTES:
        raise ValueError("backup archive byte cap is invalid")
    if len(raw) > max_archive_bytes:
        raise BackupFormatError("archive_size")
    prefix = _parse_prefix(raw[:9])
    header_start = 9
    header_end = header_start + prefix.header_length
    if header_end > len(raw):
        raise BackupFormatError("truncated")
    header = _parse_header(raw[header_start:header_end])
    offset = header_end
    for plan in header.chunk_plans:
        if offset + 4 > len(raw):
            raise BackupFormatError("truncated")
        declared_length = int.from_bytes(raw[offset : offset + 4], "big")
        offset += 4
        if declared_length != plan.ciphertext_length:
            raise BackupFormatError("chunk_length")
        if not _AES_GCM_TAG_BYTES < declared_length <= CHUNK_BYTES + _AES_GCM_TAG_BYTES:
            raise BackupFormatError("chunk_length")
        if offset + declared_length > len(raw):
            raise BackupFormatError("truncated")
        offset += declared_length
    if offset != len(raw):
        raise BackupFormatError("trailing_data")
    return header.public_manifest


def verify_ttbk_archive_bytes(
    raw: bytes,
    identity: BackupIdentity,
    *,
    max_archive_bytes: int,
) -> VerifiedBackupPayload:
    if type(raw) is not bytes:
        raise TypeError("backup archive must be exact bytes")
    if type(identity) is not BackupIdentity:
        raise TypeError("backup identity must be exact")
    if type(max_archive_bytes) is not int or not 1 <= max_archive_bytes <= MAX_ARCHIVE_BYTES:
        raise ValueError("backup archive byte cap is invalid")
    if len(raw) > max_archive_bytes:
        raise BackupFormatError("archive_size")
    prefix = _parse_prefix(raw[:9])
    header_start = 9
    header_end = header_start + prefix.header_length
    if header_end > len(raw):
        raise BackupFormatError("truncated")
    header = _parse_header(raw[header_start:header_end])
    if header.public_manifest.total_plaintext_bytes > MAX_IN_MEMORY_ARCHIVE_PLAINTEXT_BYTES:
        raise BackupFormatError("total_plaintext_bytes")
    unwrapped = _slot_from_identity(header, identity)
    digest = hashlib.sha256()
    plaintext_total = 0
    plaintext_chunks: list[bytes] = []
    aes = AESGCM(unwrapped.archive_key)
    header_sha256 = hashlib.sha256(header.raw).hexdigest()
    offset = header_end
    for plan in header.chunk_plans:
        if offset + 4 > len(raw):
            raise BackupFormatError("truncated")
        declared_length = int.from_bytes(raw[offset : offset + 4], "big")
        offset += 4
        if declared_length != plan.ciphertext_length:
            raise BackupFormatError("chunk_length")
        if not _AES_GCM_TAG_BYTES < declared_length <= CHUNK_BYTES + _AES_GCM_TAG_BYTES:
            raise BackupFormatError("chunk_length")
        if offset + declared_length > len(raw):
            raise BackupFormatError("truncated")
        ciphertext = raw[offset : offset + declared_length]
        offset += declared_length
        try:
            plaintext = aes.decrypt(
                _chunk_nonce(header.chunk_nonce_prefix, plan.index),
                ciphertext,
                _chunk_aad(header_sha256, plan.index),
            )
        except InvalidTag as error:
            raise BackupFormatError("chunk_authentication") from error
        if len(plaintext) != plan.plaintext_length:
            raise BackupFormatError("chunk_length")
        plaintext_total += len(plaintext)
        if plaintext_total > header.public_manifest.total_plaintext_bytes:
            raise BackupFormatError("total_plaintext_bytes")
        if plaintext_total > MAX_IN_MEMORY_ARCHIVE_PLAINTEXT_BYTES:
            raise BackupFormatError("total_plaintext_bytes")
        digest.update(plaintext)
        plaintext_chunks.append(plaintext)
    if offset != len(raw):
        raise BackupFormatError("trailing_data")
    if plaintext_total != header.public_manifest.total_plaintext_bytes:
        raise BackupFormatError("total_plaintext_bytes")
    plaintext_sha256 = digest.hexdigest()
    if not hmac.compare_digest(plaintext_sha256, header.public_manifest.plaintext_sha256):
        raise BackupFormatError("manifest_digest")
    plaintext = b"".join(plaintext_chunks)
    return VerifiedBackupPayload(
        manifest=header.public_manifest,
        plaintext=plaintext,
        plaintext_bytes=plaintext_total,
        plaintext_sha256=plaintext_sha256,
        recovery_key_bundle=unwrapped.recovery_key_bundle,
    )


def _validate_slot(raw_slot: JSONValue) -> Mapping[str, JSONValue]:
    slot = _as_mapping(raw_slot, label="header")
    kind = slot.get("kind")
    if kind == "local-slot":
        _require_keys(
            cast(Mapping[str, object], slot),
            frozenset(
                {
                    "encrypted_archive_key_b64",
                    "key_id",
                    "kind",
                    "nonce_b64",
                    "recipient_id",
                }
            ),
            label="header",
        )
    elif kind == "x25519":
        _require_keys(
            cast(Mapping[str, object], slot),
            frozenset(
                {
                    "encrypted_archive_key_b64",
                    "encrypted_recovery_bundle_b64",
                    "ephemeral_public_key_b64",
                    "key_id",
                    "kind",
                    "nonce_b64",
                    "recipient_id",
                    "recovery_bundle_nonce_b64",
                }
            ),
            label="header",
        )
        _b64(slot["ephemeral_public_key_b64"], expected_bytes=32, label="header")
        _b64(
            slot["recovery_bundle_nonce_b64"],
            expected_bytes=_AES_GCM_NONCE_BYTES,
            label="header",
        )
        _b64_bounded(
            slot["encrypted_recovery_bundle_b64"],
            minimum_bytes=_AES_GCM_TAG_BYTES + 1,
            maximum_bytes=_MAX_RECOVERY_BUNDLE_BYTES + _AES_GCM_TAG_BYTES,
            label="header",
        )
    else:
        raise BackupFormatError("header")
    _header_token(slot["recipient_id"])
    _header_token(slot["key_id"])
    _b64(slot["nonce_b64"], expected_bytes=_AES_GCM_NONCE_BYTES, label="header")
    _b64(
        slot["encrypted_archive_key_b64"],
        expected_bytes=_AES_KEY_BYTES + _AES_GCM_TAG_BYTES,
        label="header",
    )
    return slot


def _validate_unique_header_nonces(
    nonce_prefix: bytes,
    plans: Sequence[_ChunkPlan],
    slots: Sequence[Mapping[str, JSONValue]],
    authentication_nonce: bytes,
) -> None:
    registry = _NonceRegistry()
    for plan in plans:
        registry.add(_chunk_nonce(nonce_prefix, plan.index))
    registry.add(authentication_nonce)
    seen_slots: set[tuple[str, str, str]] = set()
    for slot in slots:
        slot_id = (
            cast(str, slot["kind"]),
            cast(str, slot["recipient_id"]),
            cast(str, slot["key_id"]),
        )
        if slot_id in seen_slots:
            raise BackupFormatError("recipient")
        seen_slots.add(slot_id)
        registry.add(_b64(slot["nonce_b64"], expected_bytes=_AES_GCM_NONCE_BYTES, label="header"))
        if slot["kind"] == "x25519":
            registry.add(
                _b64(
                    slot["recovery_bundle_nonce_b64"],
                    expected_bytes=_AES_GCM_NONCE_BYTES,
                    label="header",
                )
            )


def _unwrap_slot(header: _Header, identity: BackupIdentity) -> _UnwrappedSlot:
    for slot in header.slots:
        if (
            slot["recipient_id"] != identity.recipient_id
            or slot["key_id"] != identity.key_id
            or ((slot["kind"] == "local-slot") != (identity.local_slot_key is not None))
        ):
            continue
        slot_public = _slot_public(slot)
        aad = _slot_aad(header.manifest, slot_public)
        nonce = _b64(slot["nonce_b64"], expected_bytes=_AES_GCM_NONCE_BYTES, label="header")
        ciphertext = _b64(
            slot["encrypted_archive_key_b64"],
            expected_bytes=_AES_KEY_BYTES + _AES_GCM_TAG_BYTES,
            label="header",
        )
        if identity.local_slot_key is not None:
            try:
                archive_key = AESGCM(identity.local_slot_key).decrypt(nonce, ciphertext, aad)
            except InvalidTag as error:
                raise BackupFormatError("header_authentication") from error
            return _UnwrappedSlot(archive_key=archive_key)
        if identity.x25519_private_key is None or slot["kind"] != "x25519":
            continue
        try:
            ephemeral_public = x25519.X25519PublicKey.from_public_bytes(
                _b64(slot["ephemeral_public_key_b64"], expected_bytes=32, label="header")
            )
        except ValueError as error:
            raise BackupFormatError("header_authentication") from error
        wrapping_key = _x25519_wrapping_key(
            private_key=identity.x25519_private_key,
            public_key=ephemeral_public,
            salt=nonce,
            info=aad,
            error_label="header_authentication",
        )
        try:
            archive_key = AESGCM(wrapping_key).decrypt(nonce, ciphertext, aad)
            bundle_plaintext = AESGCM(wrapping_key).decrypt(
                _b64(
                    slot["recovery_bundle_nonce_b64"],
                    expected_bytes=_AES_GCM_NONCE_BYTES,
                    label="header",
                ),
                _b64_bounded(
                    slot["encrypted_recovery_bundle_b64"],
                    minimum_bytes=_AES_GCM_TAG_BYTES + 1,
                    maximum_bytes=_MAX_RECOVERY_BUNDLE_BYTES + _AES_GCM_TAG_BYTES,
                    label="header",
                ),
                _recovery_bundle_aad(header.manifest, slot_public),
            )
        except InvalidTag as error:
            raise BackupFormatError("header_authentication") from error
        bundle = _recovery_bundle_from_bytes(bundle_plaintext)
        if not hmac.compare_digest(bundle.archive_data_key.root_key, archive_key):
            raise BackupFormatError("recovery_bundle")
        return _UnwrappedSlot(archive_key=archive_key, recovery_key_bundle=bundle)
    raise BackupFormatError("recipient")


def _verify_header_authentication(header: _Header, archive_key: bytes) -> None:
    try:
        authenticated_plaintext = AESGCM(archive_key).decrypt(
            header.authentication_nonce,
            header.authentication_tag,
            header.authentication_aad,
        )
    except InvalidTag as error:
        raise BackupFormatError("header_authentication") from error
    if authenticated_plaintext != b"":
        raise BackupFormatError("header_authentication")


def _slot_from_identity(header: _Header, identity: BackupIdentity) -> _UnwrappedSlot:
    unwrapped = _unwrap_slot(header, identity)
    if type(unwrapped.archive_key) is not bytes or len(unwrapped.archive_key) != _AES_KEY_BYTES:
        raise BackupFormatError("header_authentication")
    _verify_header_authentication(header, unwrapped.archive_key)
    return unwrapped


class BackupWriter:
    def __init__(
        self,
        destination: Path,
        *,
        chunk_bytes: int = CHUNK_BYTES,
        entropy: Callable[[int], bytes] | None = None,
        x25519_ephemeral_key_source: Callable[[], x25519.X25519PrivateKey] | None = None,
    ) -> None:
        if type(chunk_bytes) is not int or chunk_bytes != CHUNK_BYTES:
            raise ValueError("backup chunk size is fixed at 4 MiB")
        if entropy is not None and not callable(entropy):
            raise TypeError("backup entropy source must be callable")
        if x25519_ephemeral_key_source is not None and not callable(x25519_ephemeral_key_source):
            raise TypeError("x25519 ephemeral key source must be callable")
        self._destination = Path(destination)
        self._chunk_bytes = CHUNK_BYTES
        self._entropy = os.urandom if entropy is None else entropy
        self._x25519_ephemeral_key_source = (
            x25519.X25519PrivateKey.generate
            if x25519_ephemeral_key_source is None
            else x25519_ephemeral_key_source
        )

    def write(
        self,
        source: Path,
        recipients: Sequence[BackupRecipient],
        key_bundle: BackupKeyBundle,
    ) -> BackupManifest:
        if type(key_bundle) is not BackupKeyBundle:
            raise TypeError("backup key bundle must be exact")
        selected_recipients = tuple(recipients)
        if not 1 <= len(selected_recipients) <= MAX_RECIPIENTS:
            raise BackupFormatError("recipient")
        if any(type(item) is not BackupRecipient for item in selected_recipients):
            raise TypeError("backup recipients must be exact")
        recipient_ids = {
            (item.kind, item.recipient_id, item.key_id) for item in selected_recipients
        }
        if len(recipient_ids) != len(selected_recipients):
            raise BackupFormatError("recipient")
        source_file = _open_regular_path(Path(source))
        archive_descriptor: int | None = None
        archive_parent: OwnedDirectory | None = None
        archive_name: str | None = None
        try:
            if not 1 <= source_file.size <= MAX_PLAINTEXT_BYTES:
                raise BackupFormatError("total_plaintext_bytes")
            chunk_lengths, plaintext_sha256 = self._scan_source(source_file)
            archive_key = (
                key_bundle.archive_key
                or (
                    None
                    if key_bundle.recovery_bundle is None
                    else key_bundle.recovery_bundle.archive_data_key.root_key
                )
                or self._random_bytes(_AES_KEY_BYTES)
            )
            _validate_bytes(archive_key, length=_AES_KEY_BYTES, label="archive key")
            header = self._build_header(
                chunk_lengths,
                plaintext_sha256=plaintext_sha256,
                recipients=selected_recipients,
                key_bundle=key_bundle,
                archive_key=archive_key,
            )
            if len(header.raw) > MAX_HEADER_BYTES:
                raise BackupFormatError("header_length")
            archive_parent, archive_descriptor, archive_name = _create_private_path(
                self._destination
            )
            encrypted_plaintext_sha256 = self._write_archive(
                source_file,
                archive_descriptor,
                header,
                archive_key,
            )
            if not hmac.compare_digest(encrypted_plaintext_sha256, plaintext_sha256):
                raise BackupFormatError("manifest_digest")
            os.fsync(archive_descriptor)
            os.fsync(archive_parent.fd)
            source_file.revalidate()
            return header.public_manifest
        except BaseException:
            if (
                archive_descriptor is not None
                and archive_parent is not None
                and archive_name is not None
            ):
                with suppress(OSError):
                    os.unlink(archive_name, dir_fd=archive_parent.fd)
                with suppress(OSError):
                    os.fsync(archive_parent.fd)
            raise
        finally:
            if archive_descriptor is not None:
                os.close(archive_descriptor)
            if archive_parent is not None:
                archive_parent.close()
            source_file.close()

    def write_payload_bytes(
        self,
        plaintext: bytes,
        recipients: Sequence[BackupRecipient],
        key_bundle: BackupKeyBundle,
        *,
        max_plaintext_bytes: int,
    ) -> tuple[BackupManifest, bytes]:
        if type(plaintext) is not bytes:
            raise TypeError("backup payload must be exact bytes")
        if type(key_bundle) is not BackupKeyBundle:
            raise TypeError("backup key bundle must be exact")
        if (
            type(max_plaintext_bytes) is not int
            or not 1 <= max_plaintext_bytes <= MAX_IN_MEMORY_ARCHIVE_PLAINTEXT_BYTES
        ):
            raise ValueError("backup payload memory cap is invalid")
        selected_recipients = self._validated_recipients(recipients)
        if not 1 <= len(plaintext) <= max_plaintext_bytes:
            raise BackupFormatError("total_plaintext_bytes")
        chunk_lengths, plaintext_sha256 = self._scan_payload(plaintext)
        archive_key = self._archive_key(key_bundle)
        header = self._build_header(
            chunk_lengths,
            plaintext_sha256=plaintext_sha256,
            recipients=selected_recipients,
            key_bundle=key_bundle,
            archive_key=archive_key,
        )
        if len(header.raw) > MAX_HEADER_BYTES:
            raise BackupFormatError("header_length")
        payload, encrypted_plaintext_sha256 = self._archive_payload_bytes(
            plaintext,
            header,
            archive_key,
        )
        if not hmac.compare_digest(encrypted_plaintext_sha256, plaintext_sha256):
            raise BackupFormatError("manifest_digest")
        if len(payload) > _max_archive_bytes_for_plaintext(max_plaintext_bytes):
            raise BackupFormatError("archive_length")
        return header.public_manifest, payload

    def _random_bytes(self, size: int) -> bytes:
        value = self._entropy(size)
        _validate_bytes(value, length=size, label="backup entropy")
        return value

    def _validated_recipients(
        self,
        recipients: Sequence[BackupRecipient],
    ) -> tuple[BackupRecipient, ...]:
        selected_recipients = tuple(recipients)
        if not 1 <= len(selected_recipients) <= MAX_RECIPIENTS:
            raise BackupFormatError("recipient")
        if any(type(item) is not BackupRecipient for item in selected_recipients):
            raise TypeError("backup recipients must be exact")
        recipient_ids = {
            (item.kind, item.recipient_id, item.key_id) for item in selected_recipients
        }
        if len(recipient_ids) != len(selected_recipients):
            raise BackupFormatError("recipient")
        return selected_recipients

    def _archive_key(self, key_bundle: BackupKeyBundle) -> bytes:
        archive_key = (
            key_bundle.archive_key
            or (
                None
                if key_bundle.recovery_bundle is None
                else key_bundle.recovery_bundle.archive_data_key.root_key
            )
            or self._random_bytes(_AES_KEY_BYTES)
        )
        _validate_bytes(archive_key, length=_AES_KEY_BYTES, label="archive key")
        return archive_key

    def _scan_source(self, source_file: _OpenedPath) -> tuple[tuple[int, ...], str]:
        digest = hashlib.sha256()
        lengths: list[int] = []
        offset = 0
        while offset < source_file.size:
            if len(lengths) >= MAX_CHUNKS:
                raise BackupFormatError("chunk_count")
            size = min(self._chunk_bytes, source_file.size - offset)
            chunk = os.pread(source_file.descriptor, size, offset)
            if len(chunk) != size:
                raise BackupFormatError("archive_or_quarantine_identity")
            digest.update(chunk)
            lengths.append(len(chunk))
            offset += len(chunk)
        if not 1 <= len(lengths) <= MAX_CHUNKS:
            raise BackupFormatError("chunk_count")
        source_file.revalidate()
        return tuple(lengths), digest.hexdigest()

    def _scan_payload(self, plaintext: bytes) -> tuple[tuple[int, ...], str]:
        digest = hashlib.sha256()
        lengths: list[int] = []
        offset = 0
        while offset < len(plaintext):
            if len(lengths) >= MAX_CHUNKS:
                raise BackupFormatError("chunk_count")
            size = min(self._chunk_bytes, len(plaintext) - offset)
            chunk = plaintext[offset : offset + size]
            digest.update(chunk)
            lengths.append(len(chunk))
            offset += len(chunk)
        if not 1 <= len(lengths) <= MAX_CHUNKS:
            raise BackupFormatError("chunk_count")
        return tuple(lengths), digest.hexdigest()

    def _build_header(
        self,
        chunk_lengths: Sequence[int],
        *,
        plaintext_sha256: str,
        recipients: Sequence[BackupRecipient],
        key_bundle: BackupKeyBundle,
        archive_key: bytes,
    ) -> _Header:
        registry = _NonceRegistry()
        archive_id = self._random_bytes(_ARCHIVE_ID_BYTES).hex()
        nonce_prefix = self._random_bytes(_CHUNK_NONCE_PREFIX_BYTES)
        chunk_entries: list[dict[str, object]] = []
        for index, plaintext_length in enumerate(chunk_lengths):
            chunk_nonce = _chunk_nonce(nonce_prefix, index)
            registry.add(chunk_nonce)
            chunk_entries.append(
                {
                    "ciphertext_length": plaintext_length + _AES_GCM_TAG_BYTES,
                    "index": index,
                    "plaintext_length": plaintext_length,
                }
            )
        manifest: dict[str, JSONValue] = {
            "archive_id": archive_id,
            "chunk_count": len(chunk_lengths),
            "chunk_nonce_prefix_b64": _b64_text(nonce_prefix),
            "chunks": cast(JSONValue, chunk_entries),
            "manifest_schema": "tuntun.backup.manifest.v1",
            "plaintext_sha256": plaintext_sha256,
            "total_plaintext_bytes": sum(chunk_lengths),
        }
        manifest_sha256 = hashlib.sha256(_canonical(manifest)).hexdigest()
        slots = [
            self._wrap_archive_key(
                recipient,
                manifest=manifest,
                archive_key=archive_key,
                key_bundle=key_bundle,
                registry=registry,
            )
            for recipient in recipients
        ]
        header_authentication_nonce = self._random_bytes(_AES_GCM_NONCE_BYTES)
        registry.add(header_authentication_nonce)
        unsigned_header = {
            "format": FORMAT,
            "header_authentication": {
                "algorithm": _HEADER_AUTHENTICATION_ALGORITHM,
                "nonce_b64": _b64_text(header_authentication_nonce),
            },
            "manifest": manifest,
            "manifest_sha256": manifest_sha256,
            "slots": slots,
        }
        header_authentication_tag = AESGCM(archive_key).encrypt(
            header_authentication_nonce,
            b"",
            _canonical(unsigned_header),
        )
        raw = _canonical(
            {
                "format": FORMAT,
                "header_authentication": {
                    "algorithm": _HEADER_AUTHENTICATION_ALGORITHM,
                    "nonce_b64": _b64_text(header_authentication_nonce),
                    "tag_b64": _b64_text(header_authentication_tag),
                },
                "manifest": manifest,
                "manifest_sha256": manifest_sha256,
                "slots": slots,
            }
        )
        return _parse_header(raw)

    def _wrap_archive_key(
        self,
        recipient: BackupRecipient,
        *,
        manifest: Mapping[str, JSONValue],
        archive_key: bytes,
        key_bundle: BackupKeyBundle,
        registry: _NonceRegistry,
    ) -> dict[str, object]:
        nonce = self._random_bytes(_AES_GCM_NONCE_BYTES)
        registry.add(nonce)
        slot_public: dict[str, object] = {
            "kind": recipient.kind,
            "key_id": recipient.key_id,
            "nonce_b64": _b64_text(nonce),
            "recipient_id": recipient.recipient_id,
        }
        if recipient.kind == "local-slot":
            if key_bundle.local_slot_key is None:
                raise BackupFormatError("recipient")
            wrapping_key = key_bundle.local_slot_key
        else:
            if key_bundle.recovery_bundle is None:
                raise BackupFormatError("recovery_bundle")
            if not hmac.compare_digest(
                key_bundle.recovery_bundle.archive_data_key.root_key,
                archive_key,
            ):
                raise BackupFormatError("recovery_bundle")
            bundle_nonce = self._random_bytes(_AES_GCM_NONCE_BYTES)
            registry.add(bundle_nonce)
            public_key_raw = _validate_bytes(
                recipient.public_key,
                length=32,
                label="x25519 public key",
            )
            try:
                recipient_public = x25519.X25519PublicKey.from_public_bytes(public_key_raw)
            except ValueError as error:
                raise BackupFormatError("recipient") from error
            ephemeral_private = self._x25519_ephemeral_key_source()
            if not isinstance(ephemeral_private, x25519.X25519PrivateKey):
                raise TypeError("x25519 ephemeral key source must return X25519 private keys")
            ephemeral_public = _x25519_public_bytes(ephemeral_private.public_key())
            slot_public["ephemeral_public_key_b64"] = _b64_text(ephemeral_public)
            slot_public["recovery_bundle_nonce_b64"] = _b64_text(bundle_nonce)
            wrapping_key = _x25519_wrapping_key(
                private_key=ephemeral_private,
                public_key=recipient_public,
                salt=nonce,
                info=_slot_aad(manifest, slot_public),
                error_label="recipient",
            )
        encrypted = AESGCM(wrapping_key).encrypt(
            nonce,
            archive_key,
            _slot_aad(manifest, slot_public),
        )
        if recipient.kind == "local-slot":
            return slot_public | {"encrypted_archive_key_b64": _b64_text(encrypted)}
        recovery_bundle = key_bundle.recovery_bundle
        if recovery_bundle is None:
            raise BackupFormatError("recipient")
        encrypted_bundle = AESGCM(wrapping_key).encrypt(
            bundle_nonce,
            _recovery_bundle_bytes(recovery_bundle),
            _recovery_bundle_aad(manifest, slot_public),
        )
        return slot_public | {
            "encrypted_archive_key_b64": _b64_text(encrypted),
            "encrypted_recovery_bundle_b64": _b64_text(encrypted_bundle),
        }

    def _write_archive(
        self,
        source_file: _OpenedPath,
        archive_descriptor: int,
        header: _Header,
        archive_key: bytes,
    ) -> str:
        _write_all(archive_descriptor, MAGIC + len(header.raw).to_bytes(4, "big") + header.raw)
        aes = AESGCM(archive_key)
        header_sha256 = hashlib.sha256(header.raw).hexdigest()
        plaintext_digest = hashlib.sha256()
        offset = 0
        for plan in header.chunk_plans:
            plaintext = os.pread(source_file.descriptor, plan.plaintext_length, offset)
            if len(plaintext) != plan.plaintext_length:
                raise BackupFormatError("archive_or_quarantine_identity")
            plaintext_digest.update(plaintext)
            ciphertext = aes.encrypt(
                _chunk_nonce(header.chunk_nonce_prefix, plan.index),
                plaintext,
                _chunk_aad(header_sha256, plan.index),
            )
            if len(ciphertext) != plan.ciphertext_length:
                raise BackupFormatError("chunk_length")
            _write_all(archive_descriptor, len(ciphertext).to_bytes(4, "big") + ciphertext)
            offset += len(plaintext)
        return plaintext_digest.hexdigest()

    def _archive_payload_bytes(
        self,
        plaintext: bytes,
        header: _Header,
        archive_key: bytes,
    ) -> tuple[bytes, str]:
        chunks = [MAGIC + len(header.raw).to_bytes(4, "big") + header.raw]
        aes = AESGCM(archive_key)
        header_sha256 = hashlib.sha256(header.raw).hexdigest()
        plaintext_digest = hashlib.sha256()
        offset = 0
        for plan in header.chunk_plans:
            chunk = plaintext[offset : offset + plan.plaintext_length]
            if len(chunk) != plan.plaintext_length:
                raise BackupFormatError("archive_or_quarantine_identity")
            plaintext_digest.update(chunk)
            ciphertext = aes.encrypt(
                _chunk_nonce(header.chunk_nonce_prefix, plan.index),
                chunk,
                _chunk_aad(header_sha256, plan.index),
            )
            if len(ciphertext) != plan.ciphertext_length:
                raise BackupFormatError("chunk_length")
            chunks.append(len(ciphertext).to_bytes(4, "big") + ciphertext)
            offset += len(chunk)
        return b"".join(chunks), plaintext_digest.hexdigest()


class BackupReader:
    def __init__(
        self,
        quarantine_dir: Path,
        *,
        before_publish: Callable[[BackupPublishContext], None] | None = None,
    ) -> None:
        if before_publish is not None and not callable(before_publish):
            raise TypeError("backup publish hook must be callable")
        self._quarantine_dir = Path(quarantine_dir)
        self._before_publish = before_publish

    def parse_prefix(self, raw: bytes) -> BackupPrefix:
        return _parse_prefix(raw)

    def verify(self, path: Path, identity: BackupIdentity) -> VerifiedBackup:
        if type(identity) is not BackupIdentity:
            raise TypeError("backup identity must be exact")
        archive = _open_regular_path(Path(path))
        quarantine: OwnedDirectory | None = None
        temporary_descriptor: int | None = None
        temporary_name: str | None = None
        published_name: str | None = None
        publication_committed = False
        try:
            if archive.size > MAX_ARCHIVE_BYTES:
                raise BackupFormatError("archive_size")
            prefix = self.parse_prefix(_read_exact(archive.descriptor, 9))
            header = _parse_header(_read_exact(archive.descriptor, prefix.header_length))
            unwrapped = _slot_from_identity(header, identity)
            archive_key = unwrapped.archive_key
            quarantine, temporary_descriptor, temporary_name = self._create_quarantine_temp()
            digest = hashlib.sha256()
            plaintext_total = 0
            aes = AESGCM(archive_key)
            header_sha256 = hashlib.sha256(header.raw).hexdigest()
            for plan in header.chunk_plans:
                declared_length = int.from_bytes(_read_exact(archive.descriptor, 4), "big")
                if declared_length != plan.ciphertext_length:
                    raise BackupFormatError("chunk_length")
                if not _AES_GCM_TAG_BYTES < declared_length <= CHUNK_BYTES + _AES_GCM_TAG_BYTES:
                    raise BackupFormatError("chunk_length")
                ciphertext = _read_exact(archive.descriptor, declared_length)
                try:
                    plaintext = aes.decrypt(
                        _chunk_nonce(header.chunk_nonce_prefix, plan.index),
                        ciphertext,
                        _chunk_aad(header_sha256, plan.index),
                    )
                except InvalidTag as error:
                    raise BackupFormatError("chunk_authentication") from error
                if len(plaintext) != plan.plaintext_length:
                    raise BackupFormatError("chunk_length")
                plaintext_total += len(plaintext)
                if plaintext_total > header.public_manifest.total_plaintext_bytes:
                    raise BackupFormatError("total_plaintext_bytes")
                digest.update(plaintext)
                _write_all(temporary_descriptor, plaintext)
            if os.read(archive.descriptor, 1):
                raise BackupFormatError("trailing_data")
            if plaintext_total != header.public_manifest.total_plaintext_bytes:
                raise BackupFormatError("total_plaintext_bytes")
            plaintext_sha256 = digest.hexdigest()
            if not hmac.compare_digest(plaintext_sha256, header.public_manifest.plaintext_sha256):
                raise BackupFormatError("manifest_digest")
            os.fsync(temporary_descriptor)
            expected = _require_private_regular_file(
                temporary_descriptor,
                name=temporary_name,
                parent_descriptor=quarantine.fd,
                expected_uid=os.geteuid(),
            )
            archive.revalidate()
            quarantine.revalidate()
            final_name = f"verified-{header.public_manifest.archive_id}.snapshot"
            context = BackupPublishContext(
                quarantine_dir_fd=quarantine.fd,
                temporary_name=temporary_name,
                final_name=final_name,
                expected_device=expected.st_dev,
                expected_inode=expected.st_ino,
                plaintext_bytes=plaintext_total,
                manifest=header.public_manifest,
            )
            if self._before_publish is not None:
                self._before_publish(context)
            archive.revalidate()
            quarantine.revalidate()
            after_hook = _require_private_regular_file(
                temporary_descriptor,
                name=temporary_name,
                parent_descriptor=quarantine.fd,
                expected_uid=os.geteuid(),
            )
            if (after_hook.st_dev, after_hook.st_ino, after_hook.st_size) != (
                expected.st_dev,
                expected.st_ino,
                plaintext_total,
            ):
                raise BackupFormatError("archive_or_quarantine_identity")
            final_plaintext_sha256 = _hash_descriptor(
                temporary_descriptor,
                size=plaintext_total,
            )
            if not hmac.compare_digest(
                final_plaintext_sha256,
                header.public_manifest.plaintext_sha256,
            ):
                raise BackupFormatError("manifest_digest")
            after_hash = _require_private_regular_file(
                temporary_descriptor,
                name=temporary_name,
                parent_descriptor=quarantine.fd,
                expected_uid=os.geteuid(),
            )
            if (after_hash.st_dev, after_hash.st_ino, after_hash.st_size) != (
                expected.st_dev,
                expected.st_ino,
                plaintext_total,
            ):
                raise BackupFormatError("archive_or_quarantine_identity")
            os.fsync(temporary_descriptor)
            os.fsync(quarantine.fd)
            _rename_noreplace(quarantine.fd, temporary_name, final_name)
            published_name = final_name
            temporary_name = None
            named = _require_private_regular_file(
                temporary_descriptor,
                name=final_name,
                parent_descriptor=quarantine.fd,
                expected_uid=os.geteuid(),
            )
            if (named.st_dev, named.st_ino, named.st_size) != (
                expected.st_dev,
                expected.st_ino,
                plaintext_total,
            ):
                raise BackupFormatError("archive_or_quarantine_identity")
            os.fsync(quarantine.fd)
            quarantine.revalidate()
            publication_committed = True
            return VerifiedBackup(
                manifest=header.public_manifest,
                path=quarantine.path / final_name,
                device=named.st_dev,
                inode=named.st_ino,
                plaintext_bytes=plaintext_total,
                plaintext_sha256=final_plaintext_sha256,
                recovery_key_bundle=unwrapped.recovery_key_bundle,
            )
        except OSError as error:
            raise BackupFormatError("archive_or_quarantine_identity") from error
        finally:
            cleanup_changed_directory = False
            if published_name is not None and quarantine is not None and not publication_committed:
                with suppress(OSError, BackupFormatError):
                    published = os.stat(
                        published_name,
                        dir_fd=quarantine.fd,
                        follow_symlinks=False,
                    )
                    opened = (
                        None if temporary_descriptor is None else os.fstat(temporary_descriptor)
                    )
                    if opened is not None and (published.st_dev, published.st_ino) == (
                        opened.st_dev,
                        opened.st_ino,
                    ):
                        os.unlink(published_name, dir_fd=quarantine.fd)
                        cleanup_changed_directory = True
            if temporary_name is not None and quarantine is not None:
                with suppress(OSError):
                    os.unlink(temporary_name, dir_fd=quarantine.fd)
                    cleanup_changed_directory = True
            if cleanup_changed_directory and quarantine is not None:
                with suppress(OSError):
                    os.fsync(quarantine.fd)
            if temporary_descriptor is not None:
                os.close(temporary_descriptor)
            if quarantine is not None:
                quarantine.close()
            archive.close()

    def _create_quarantine_temp(self) -> tuple[OwnedDirectory, int, str]:
        try:
            quarantine = open_owned_directory(self._quarantine_dir)
        except (OSError, PermissionError) as error:
            raise BackupFormatError("archive_or_quarantine_identity") from error
        descriptor: int | None = None
        for _ in range(32):
            name = f".tuntun-restore-{os.urandom(16).hex()}.tmp"
            try:
                descriptor = os.open(
                    name,
                    _CREATE_FLAGS,
                    _PRIVATE_FILE_MODE,
                    dir_fd=quarantine.fd,
                )
            except FileExistsError:
                continue
            except OSError as error:
                quarantine.close()
                raise BackupFormatError("archive_or_quarantine_identity") from error
            try:
                os.fchmod(descriptor, _PRIVATE_FILE_MODE)
                _require_private_regular_file(
                    descriptor,
                    name=name,
                    parent_descriptor=quarantine.fd,
                    expected_uid=os.geteuid(),
                )
                return quarantine, descriptor, name
            except BaseException:
                os.close(descriptor)
                with suppress(OSError):
                    os.unlink(name, dir_fd=quarantine.fd)
                quarantine.close()
                raise
        quarantine.close()
        raise BackupFormatError("archive_or_quarantine_identity")
