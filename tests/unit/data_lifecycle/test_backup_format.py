from __future__ import annotations

import base64
import hashlib
import json
import os
import stat
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.services.data_lifecycle import backup_format as backup_format_module
from tuntun_core.services.data_lifecycle.backup_format import (
    CHUNK_BYTES,
    MAX_CHUNKS,
    MAX_HEADER_BYTES,
    MAX_PLAINTEXT_BYTES,
    BackupFormatError,
    BackupIdentity,
    BackupKeyBundle,
    BackupKeyMaterial,
    BackupManifest,
    BackupPublishContext,
    BackupReader,
    BackupRecipient,
    BackupWriter,
    RecoveryKeyBundle,
    VerifiedBackup,
    stage_verified_backup_snapshot,
    validate_ttbk_archive_bytes,
    verify_ttbk_archive_bytes,
)

LOCAL_SLOT_KEY = b"L" * 32
ARCHIVE_KEY = b"A" * 32
DB_KEY = b"D" * 32
AUDIT_KEY = b"U" * 32
AUDIT_PAYLOAD_KEY = b"V" * 32
RECORD_ROOT = b"R" * 32
PROFILE_ROOT = b"P" * 32
SMALL_PLAINTEXT = b"alpha-bravo-charlie-delta-echo"
PLAINTEXT = b"A" * CHUNK_BYTES + b"tail"
HEADER_AUTH_ALGORITHM = "AES-256-GCM-empty"


class ScriptedEntropy:
    def __init__(self, *values: bytes) -> None:
        self._values = iter(values)

    def __call__(self, size: int) -> bytes:
        value = next(self._values)
        if len(value) != size:
            raise AssertionError(f"expected entropy request for {len(value)}, got {size}")
        return value


@dataclass(frozen=True, slots=True)
class ArchiveCase:
    path: Path
    source: Path
    quarantine_dir: Path
    identity: BackupIdentity
    manifest_sha256: str

    def bytes(self) -> bytes:
        return self.path.read_bytes()

    def replace_bytes(self, raw: bytes, name: str) -> ArchiveCase:
        changed = self.path.with_name(name)
        changed.write_bytes(raw)
        os.chmod(changed, 0o600)
        return replace(self, path=changed)

    def flip_chunk_byte(self, index: int) -> ArchiveCase:
        header, chunks = split_archive(self.bytes())
        mutated = bytearray(chunks[index])
        mutated[-1] ^= 0x01
        chunks[index] = bytes(mutated)
        return self.replace_bytes(join_archive(header, chunks), f"changed-chunk-{index}.ttbk")

    def reorder_chunks(self) -> ArchiveCase:
        header, chunks = split_archive(self.bytes())
        chunks[0], chunks[1] = chunks[1], chunks[0]
        return self.replace_bytes(join_archive(header, chunks), "reordered.ttbk")

    def duplicate_chunk(self) -> ArchiveCase:
        header, chunks = split_archive(self.bytes())
        chunks[1] = chunks[0]
        return self.replace_bytes(join_archive(header, chunks), "duplicated.ttbk")

    def missing_chunk(self) -> ArchiveCase:
        header, chunks = split_archive(self.bytes())
        return self.replace_bytes(join_archive(header, chunks[:-1]), "missing.ttbk")

    def replay_chunk(self) -> ArchiveCase:
        header, chunks = split_archive(self.bytes())
        return self.replace_bytes(join_archive(header, chunks + [chunks[0]]), "replayed.ttbk")

    def trailing_data(self) -> ArchiveCase:
        return self.replace_bytes(self.bytes() + b"tail", "trailing.ttbk")


@pytest.fixture
def archive(tmp_path: Path) -> ArchiveCase:
    source = tmp_path / "snapshot.db"
    source.write_bytes(PLAINTEXT)
    os.chmod(source, 0o600)
    quarantine = tmp_path / "quarantine"
    quarantine.mkdir(mode=0o700)
    os.chmod(quarantine, 0o700)
    archive_path = tmp_path / "backup.ttbk"
    manifest = BackupWriter(
        archive_path,
        entropy=ScriptedEntropy(b"I" * 16, b"N" * 8, b"S" * 12, b"H" * 12),
    ).write(
        source,
        (BackupRecipient.local_slot("owner-local", "slot-v1"),),
        BackupKeyBundle(local_slot_key=LOCAL_SLOT_KEY, archive_key=ARCHIVE_KEY),
    )
    return ArchiveCase(
        path=archive_path,
        source=source,
        quarantine_dir=quarantine,
        identity=BackupIdentity.local_slot("owner-local", "slot-v1", LOCAL_SLOT_KEY),
        manifest_sha256=manifest.manifest_sha256,
    )


def split_archive(raw: bytes) -> tuple[bytes, list[bytes]]:
    assert raw[:5] == b"TTBK1"
    header_length = int.from_bytes(raw[5:9], "big")
    header_end = 9 + header_length
    chunks: list[bytes] = []
    offset = header_end
    while offset < len(raw):
        if offset + 4 > len(raw):
            chunks.append(raw[offset:])
            break
        chunk_length = int.from_bytes(raw[offset : offset + 4], "big")
        record_end = offset + 4 + chunk_length
        chunks.append(raw[offset:record_end])
        offset = record_end
    return raw[9:header_end], chunks


def join_archive(header: bytes, chunks: Sequence[bytes]) -> bytes:
    return b"TTBK1" + len(header).to_bytes(4, "big") + b"".join((header, *chunks))


def first_chunk_ciphertext_bounds(raw: bytes) -> tuple[int, int]:
    assert raw[:5] == b"TTBK1"
    header_length = int.from_bytes(raw[5:9], "big")
    offset = 9 + header_length
    chunk_length = int.from_bytes(raw[offset : offset + 4], "big")
    start = offset + 4
    return start, start + chunk_length


def flip_first_chunk_ciphertext_byte(raw: bytes) -> bytes:
    start, _end = first_chunk_ciphertext_bounds(raw)
    mutated = bytearray(raw)
    mutated[start] ^= 0x01
    return bytes(mutated)


def flip_first_chunk_tag_byte(raw: bytes) -> bytes:
    _start, end = first_chunk_ciphertext_bounds(raw)
    mutated = bytearray(raw)
    mutated[end - 1] ^= 0x01
    return bytes(mutated)


def tamper_header_authentication_tag(raw: bytes) -> bytes:
    header, chunks = split_archive(raw)
    parsed = json.loads(header)
    assert type(parsed) is dict
    authentication = parsed["header_authentication"]
    assert type(authentication) is dict
    tag_b64 = authentication["tag_b64"]
    assert type(tag_b64) is str
    tag = bytearray(base64.b64decode(tag_b64))
    tag[-1] ^= 0x01
    authentication["tag_b64"] = base64.b64encode(tag).decode("ascii")
    return join_archive(canonical_mapping_bytes(parsed), chunks)


def slot_aad(manifest: Mapping[str, Any], slot_public: Mapping[str, Any]) -> bytes:
    return canonical_mapping_bytes(
        {
            "domain": "ttbk1-key-slot",
            "format": "TTBK1",
            "manifest_sha256": hashlib.sha256(canonical_mapping_bytes(manifest)).hexdigest(),
            "slot": dict(slot_public),
        }
    )


def header_authentication_aad(
    *,
    manifest: Mapping[str, Any],
    slots: Sequence[Mapping[str, Any]],
    nonce_b64: str,
) -> bytes:
    manifest_sha256 = hashlib.sha256(canonical_mapping_bytes(manifest)).hexdigest()
    return canonical_mapping_bytes(
        {
            "format": "TTBK1",
            "header_authentication": {
                "algorithm": HEADER_AUTH_ALGORITHM,
                "nonce_b64": nonce_b64,
            },
            "manifest": dict(manifest),
            "manifest_sha256": manifest_sha256,
            "slots": [dict(slot) for slot in slots],
        }
    )


def reauthenticate_header(parsed: dict[str, Any], archive_key: bytes = ARCHIVE_KEY) -> bytes:
    authentication = parsed["header_authentication"]
    assert type(authentication) is dict
    nonce_b64 = authentication["nonce_b64"]
    assert type(nonce_b64) is str
    tag = AESGCM(archive_key).encrypt(
        base64.b64decode(nonce_b64),
        b"",
        header_authentication_aad(
            manifest=parsed["manifest"],
            slots=parsed["slots"],
            nonce_b64=nonce_b64,
        ),
    )
    authentication["tag_b64"] = base64.b64encode(tag).decode("ascii")
    return canonical_mapping_bytes(parsed)


def rewrite_header_authenticated(raw: bytes, mutator: Callable[[dict[str, Any]], None]) -> bytes:
    header, chunks = split_archive(raw)
    parsed = json.loads(header)
    assert type(parsed) is dict
    mutator(parsed)
    return join_archive(reauthenticate_header(parsed), chunks)


def key_material(name: str, key_id: str, root_key: bytes) -> BackupKeyMaterial:
    return BackupKeyMaterial(name=name, key_id=key_id, root_key=root_key)


def recovery_bundle(archive_key: bytes = ARCHIVE_KEY) -> RecoveryKeyBundle:
    return RecoveryKeyBundle(
        sqlcipher_db_key=key_material("sqlcipher.database", "database-root-v1", DB_KEY),
        audit_hmac_keys=(
            key_material("audit.chain", "audit-chain-v1", AUDIT_KEY),
            key_material("audit.payload", "audit-payload-v1", AUDIT_PAYLOAD_KEY),
        ),
        record_encryption_roots=(
            key_material("records", "records-root-v1", RECORD_ROOT),
            key_material("identity.profile", "profile-root-v1", PROFILE_ROOT),
        ),
        archive_data_key=key_material("backup.archive", "archive-data-v1", archive_key),
    )


def authenticated_archive_with_manifest(
    path: Path,
    *,
    manifest: Mapping[str, Any],
    slot_key: bytes = LOCAL_SLOT_KEY,
    archive_key: bytes = ARCHIVE_KEY,
) -> None:
    slot_public: dict[str, object] = {
        "kind": "local-slot",
        "key_id": "slot-v1",
        "nonce_b64": base64.b64encode(b"S" * 12).decode("ascii"),
        "recipient_id": "owner-local",
    }
    encrypted_key = AESGCM(slot_key).encrypt(
        b"S" * 12,
        archive_key,
        slot_aad(manifest, slot_public),
    )
    slots = [
        slot_public | {"encrypted_archive_key_b64": base64.b64encode(encrypted_key).decode("ascii")}
    ]
    header_authentication_nonce_b64 = base64.b64encode(b"H" * 12).decode("ascii")
    header_authentication_tag = AESGCM(archive_key).encrypt(
        b"H" * 12,
        b"",
        header_authentication_aad(
            manifest=manifest,
            slots=slots,
            nonce_b64=header_authentication_nonce_b64,
        ),
    )
    header = canonical_mapping_bytes(
        {
            "format": "TTBK1",
            "header_authentication": {
                "algorithm": HEADER_AUTH_ALGORITHM,
                "nonce_b64": header_authentication_nonce_b64,
                "tag_b64": base64.b64encode(header_authentication_tag).decode("ascii"),
            },
            "manifest": dict(manifest),
            "manifest_sha256": hashlib.sha256(canonical_mapping_bytes(manifest)).hexdigest(),
            "slots": slots,
        }
    )
    path.write_bytes(b"TTBK1" + len(header).to_bytes(4, "big") + header)
    os.chmod(path, 0o600)


def oversized_manifest(total_plaintext_bytes: int = MAX_PLAINTEXT_BYTES + 1) -> dict[str, object]:
    return {
        "archive_id": "1" * 32,
        "chunk_count": 1,
        "chunk_nonce_prefix_b64": base64.b64encode(b"N" * 8).decode("ascii"),
        "chunks": [{"ciphertext_length": 17, "index": 0, "plaintext_length": 1}],
        "manifest_schema": "tuntun.backup.manifest.v1",
        "plaintext_sha256": "0" * 64,
        "total_plaintext_bytes": total_plaintext_bytes,
    }


def tiny_non_final_manifest() -> dict[str, object]:
    return {
        "archive_id": "2" * 32,
        "chunk_count": 2,
        "chunk_nonce_prefix_b64": base64.b64encode(b"N" * 8).decode("ascii"),
        "chunks": [
            {"ciphertext_length": 17, "index": 0, "plaintext_length": 1},
            {"ciphertext_length": 17, "index": 1, "plaintext_length": 1},
        ],
        "manifest_schema": "tuntun.backup.manifest.v1",
        "plaintext_sha256": hashlib.sha256(b"ab").hexdigest(),
        "total_plaintext_bytes": 2,
    }


def rewrite_header(raw: bytes, mutator: Callable[[dict[str, Any]], None]) -> bytes:
    header, chunks = split_archive(raw)
    parsed = json.loads(header)
    assert type(parsed) is dict
    mutator(parsed)
    changed_header = canonical_mapping_bytes(parsed)
    return join_archive(changed_header, chunks)


def assert_no_quarantine_plaintext(quarantine: Path) -> None:
    assert list(quarantine.iterdir()) == []


def verified_plaintext_snapshot(path: Path) -> VerifiedBackup:
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    identity = path.stat()
    return VerifiedBackup(
        manifest=BackupManifest(
            archive_id="a" * 32,
            chunk_count=1,
            manifest_sha256="b" * 64,
            plaintext_sha256=digest,
            total_plaintext_bytes=len(raw),
        ),
        path=path,
        device=identity.st_dev,
        inode=identity.st_ino,
        plaintext_bytes=len(raw),
        plaintext_sha256=digest,
        recovery_key_bundle=None,
    )


def test_staged_verified_snapshot_rejects_hardlink_and_closes_retained_fd(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source.db"
    staging = tmp_path / "staging.db"
    hardlink = tmp_path / "staging-hardlink.db"
    source.write_bytes(SMALL_PLAINTEXT)
    os.chmod(source, 0o600)
    staged = stage_verified_backup_snapshot(
        verified_plaintext_snapshot(source),
        staging,
    )
    descriptor = staged.descriptor

    try:
        os.link(staging, hardlink)

        with pytest.raises(PermissionError, match="restore_verified_snapshot_invalid"):
            staged.require_named()
    finally:
        hardlink.unlink(missing_ok=True)
        staged.close()
        staging.unlink(missing_ok=True)

    with pytest.raises(OSError):
        os.fstat(descriptor)


def assert_backup_error(
    case: ArchiveCase,
    expected: str,
    *,
    identity: BackupIdentity | None = None,
    before_publish: Callable[[BackupPublishContext], None] | None = None,
) -> None:
    with pytest.raises(BackupFormatError, match=expected):
        BackupReader(case.quarantine_dir, before_publish=before_publish).verify(
            case.path,
            case.identity if identity is None else identity,
        )
    assert_no_quarantine_plaintext(case.quarantine_dir)


def test_writer_round_trip_authenticates_manifest_and_publishes_verified_inode(
    archive: ArchiveCase,
) -> None:
    verified = BackupReader(archive.quarantine_dir).verify(archive.path, archive.identity)
    published = verified.path.stat(follow_symlinks=False)

    assert verified.path.read_bytes() == PLAINTEXT
    assert verified.manifest.manifest_sha256 == archive.manifest_sha256
    assert verified.manifest.plaintext_sha256 == hashlib.sha256(PLAINTEXT).hexdigest()
    assert verified.manifest.total_plaintext_bytes == len(PLAINTEXT)
    assert verified.manifest.chunk_count == 2
    assert verified.plaintext_bytes == len(PLAINTEXT)
    assert (verified.device, verified.inode) == (published.st_dev, published.st_ino)
    assert stat.S_IMODE(published.st_mode) == 0o600
    assert not list(archive.quarantine_dir.glob(".tuntun-restore-*.tmp"))


def test_writer_encrypts_memory_payload_without_plaintext_source_path(tmp_path: Path) -> None:
    archive_path = tmp_path / "profile-export.ttbk"
    quarantine = tmp_path / "quarantine"
    quarantine.mkdir(mode=0o700)
    os.chmod(quarantine, 0o700)

    manifest, archive_bytes = BackupWriter(
        tmp_path / "unused-destination.ttbk",
        entropy=ScriptedEntropy(b"I" * 16, b"N" * 8, b"S" * 12, b"H" * 12),
    ).write_payload_bytes(
        SMALL_PLAINTEXT,
        (BackupRecipient.local_slot("owner-local", "slot-v1"),),
        BackupKeyBundle(local_slot_key=LOCAL_SLOT_KEY, archive_key=ARCHIVE_KEY),
        max_plaintext_bytes=1024,
    )
    archive_path.write_bytes(archive_bytes)
    os.chmod(archive_path, 0o600)

    assert archive_bytes.startswith(b"TTBK1")
    assert SMALL_PLAINTEXT not in archive_bytes
    assert not (tmp_path / "unused-destination.ttbk").exists()
    assert manifest.plaintext_sha256 == hashlib.sha256(SMALL_PLAINTEXT).hexdigest()
    verified = BackupReader(quarantine).verify(
        archive_path,
        BackupIdentity.local_slot("owner-local", "slot-v1", LOCAL_SLOT_KEY),
    )
    assert verified.path.read_bytes() == SMALL_PLAINTEXT


def test_validate_ttbk_archive_bytes_returns_exact_public_manifest(tmp_path: Path) -> None:
    manifest, archive_bytes = BackupWriter(
        tmp_path / "unused-destination.ttbk",
        entropy=ScriptedEntropy(b"I" * 16, b"N" * 8, b"S" * 12, b"H" * 12),
    ).write_payload_bytes(
        SMALL_PLAINTEXT,
        (BackupRecipient.local_slot("owner-local", "slot-v1"),),
        BackupKeyBundle(local_slot_key=LOCAL_SLOT_KEY, archive_key=ARCHIVE_KEY),
        max_plaintext_bytes=1024,
    )

    assert (
        validate_ttbk_archive_bytes(archive_bytes, max_archive_bytes=len(archive_bytes)) == manifest
    )


@pytest.mark.parametrize(
    ("mutate", "expected"),
    (
        (lambda raw: raw[:5], "prefix_length|header_length"),
        (lambda raw: raw[:-1], "truncated"),
        (lambda raw: raw + b"x", "trailing_data"),
    ),
)
def test_validate_ttbk_archive_bytes_rejects_malformed_framing(
    tmp_path: Path,
    mutate: Callable[[bytes], bytes],
    expected: str,
) -> None:
    _manifest, archive_bytes = BackupWriter(
        tmp_path / "unused-destination.ttbk",
        entropy=ScriptedEntropy(b"I" * 16, b"N" * 8, b"S" * 12, b"H" * 12),
    ).write_payload_bytes(
        SMALL_PLAINTEXT,
        (BackupRecipient.local_slot("owner-local", "slot-v1"),),
        BackupKeyBundle(local_slot_key=LOCAL_SLOT_KEY, archive_key=ARCHIVE_KEY),
        max_plaintext_bytes=1024,
    )

    with pytest.raises(BackupFormatError, match=expected):
        validate_ttbk_archive_bytes(mutate(archive_bytes), max_archive_bytes=len(archive_bytes) + 1)


def test_validate_ttbk_archive_bytes_rejects_payload_above_bound(tmp_path: Path) -> None:
    _manifest, archive_bytes = BackupWriter(
        tmp_path / "unused-destination.ttbk",
        entropy=ScriptedEntropy(b"I" * 16, b"N" * 8, b"S" * 12, b"H" * 12),
    ).write_payload_bytes(
        SMALL_PLAINTEXT,
        (BackupRecipient.local_slot("owner-local", "slot-v1"),),
        BackupKeyBundle(local_slot_key=LOCAL_SLOT_KEY, archive_key=ARCHIVE_KEY),
        max_plaintext_bytes=1024,
    )

    with pytest.raises(BackupFormatError, match="archive_size"):
        validate_ttbk_archive_bytes(archive_bytes, max_archive_bytes=len(archive_bytes) - 1)


def test_verify_ttbk_archive_bytes_authenticates_and_returns_plaintext(
    tmp_path: Path,
) -> None:
    manifest, archive_bytes = BackupWriter(
        tmp_path / "unused-destination.ttbk",
        entropy=ScriptedEntropy(b"I" * 16, b"N" * 8, b"S" * 12, b"H" * 12),
    ).write_payload_bytes(
        SMALL_PLAINTEXT,
        (BackupRecipient.local_slot("owner-local", "slot-v1"),),
        BackupKeyBundle(local_slot_key=LOCAL_SLOT_KEY, archive_key=ARCHIVE_KEY),
        max_plaintext_bytes=1024,
    )

    verified = verify_ttbk_archive_bytes(
        archive_bytes,
        BackupIdentity.local_slot("owner-local", "slot-v1", LOCAL_SLOT_KEY),
        max_archive_bytes=len(archive_bytes),
    )

    assert verified.manifest == manifest
    assert verified.plaintext == SMALL_PLAINTEXT
    assert verified.recovery_key_bundle is None
    assert not (tmp_path / "unused-destination.ttbk").exists()


@pytest.mark.parametrize(
    "mutate",
    (flip_first_chunk_ciphertext_byte, flip_first_chunk_tag_byte),
)
def test_verify_ttbk_archive_bytes_rejects_ciphertext_or_tag_tamper(
    tmp_path: Path,
    mutate: Callable[[bytes], bytes],
) -> None:
    manifest, archive_bytes = BackupWriter(
        tmp_path / "unused-destination.ttbk",
        entropy=ScriptedEntropy(b"I" * 16, b"N" * 8, b"S" * 12, b"H" * 12),
    ).write_payload_bytes(
        SMALL_PLAINTEXT,
        (BackupRecipient.local_slot("owner-local", "slot-v1"),),
        BackupKeyBundle(local_slot_key=LOCAL_SLOT_KEY, archive_key=ARCHIVE_KEY),
        max_plaintext_bytes=1024,
    )
    tampered = mutate(archive_bytes)

    assert validate_ttbk_archive_bytes(tampered, max_archive_bytes=len(tampered)) == manifest
    with pytest.raises(BackupFormatError, match="chunk_authentication"):
        verify_ttbk_archive_bytes(
            tampered,
            BackupIdentity.local_slot("owner-local", "slot-v1", LOCAL_SLOT_KEY),
            max_archive_bytes=len(tampered),
        )


def test_verify_ttbk_archive_bytes_rejects_wrong_local_slot_key(tmp_path: Path) -> None:
    _manifest, archive_bytes = BackupWriter(
        tmp_path / "unused-destination.ttbk",
        entropy=ScriptedEntropy(b"I" * 16, b"N" * 8, b"S" * 12, b"H" * 12),
    ).write_payload_bytes(
        SMALL_PLAINTEXT,
        (BackupRecipient.local_slot("owner-local", "slot-v1"),),
        BackupKeyBundle(local_slot_key=LOCAL_SLOT_KEY, archive_key=ARCHIVE_KEY),
        max_plaintext_bytes=1024,
    )

    with pytest.raises(BackupFormatError, match="header_authentication"):
        verify_ttbk_archive_bytes(
            archive_bytes,
            BackupIdentity.local_slot("owner-local", "slot-v1", b"W" * 32),
            max_archive_bytes=len(archive_bytes),
        )


def test_verify_ttbk_archive_bytes_rejects_header_authentication_tamper(
    tmp_path: Path,
) -> None:
    manifest, archive_bytes = BackupWriter(
        tmp_path / "unused-destination.ttbk",
        entropy=ScriptedEntropy(b"I" * 16, b"N" * 8, b"S" * 12, b"H" * 12),
    ).write_payload_bytes(
        SMALL_PLAINTEXT,
        (BackupRecipient.local_slot("owner-local", "slot-v1"),),
        BackupKeyBundle(local_slot_key=LOCAL_SLOT_KEY, archive_key=ARCHIVE_KEY),
        max_plaintext_bytes=1024,
    )
    tampered = tamper_header_authentication_tag(archive_bytes)

    assert validate_ttbk_archive_bytes(tampered, max_archive_bytes=len(tampered)) == manifest
    with pytest.raises(BackupFormatError, match="header_authentication"):
        verify_ttbk_archive_bytes(
            tampered,
            BackupIdentity.local_slot("owner-local", "slot-v1", LOCAL_SLOT_KEY),
            max_archive_bytes=len(tampered),
        )


def test_x25519_recipient_round_trip_and_wrong_private_key_fails_closed(tmp_path: Path) -> None:
    source = tmp_path / "snapshot.db"
    source.write_bytes(SMALL_PLAINTEXT)
    os.chmod(source, 0o600)
    quarantine = tmp_path / "quarantine"
    quarantine.mkdir(mode=0o700)
    os.chmod(quarantine, 0o700)
    recipient_private = x25519.X25519PrivateKey.from_private_bytes(b"R" * 32)
    ephemeral_private = x25519.X25519PrivateKey.from_private_bytes(b"E" * 32)
    recipient_public = recipient_private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    archive_path = tmp_path / "x25519.ttbk"

    BackupWriter(
        archive_path,
        entropy=ScriptedEntropy(b"I" * 16, b"N" * 8, b"S" * 12, b"B" * 12, b"H" * 12),
        x25519_ephemeral_key_source=lambda: ephemeral_private,
    ).write(
        source,
        (BackupRecipient.x25519("owner-recovery", "recovery-v1", recipient_public),),
        BackupKeyBundle(archive_key=ARCHIVE_KEY, recovery_bundle=recovery_bundle()),
    )

    verified = BackupReader(quarantine).verify(
        archive_path,
        BackupIdentity.x25519("owner-recovery", "recovery-v1", recipient_private),
    )
    assert verified.path.read_bytes() == SMALL_PLAINTEXT
    assert verified.recovery_key_bundle == recovery_bundle()

    second_quarantine = tmp_path / "wrong-quarantine"
    second_quarantine.mkdir(mode=0o700)
    os.chmod(second_quarantine, 0o700)
    with pytest.raises(BackupFormatError, match="header_authentication"):
        BackupReader(second_quarantine).verify(
            archive_path,
            BackupIdentity.x25519(
                "owner-recovery",
                "recovery-v1",
                x25519.X25519PrivateKey.from_private_bytes(b"W" * 32),
            ),
        )
    assert list(second_quarantine.iterdir()) == []


def test_x25519_recovery_slot_wraps_full_bundle_and_excludes_prohibited_keys(
    tmp_path: Path,
) -> None:
    source = tmp_path / "snapshot.db"
    source.write_bytes(SMALL_PLAINTEXT)
    os.chmod(source, 0o600)
    quarantine = tmp_path / "quarantine"
    quarantine.mkdir(mode=0o700)
    os.chmod(quarantine, 0o700)
    recipient_private = x25519.X25519PrivateKey.from_private_bytes(b"R" * 32)
    ephemeral_private = x25519.X25519PrivateKey.from_private_bytes(b"E" * 32)
    recipient_public = recipient_private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    expected_bundle = recovery_bundle()
    archive_path = tmp_path / "x25519-bundle.ttbk"

    BackupWriter(
        archive_path,
        entropy=ScriptedEntropy(b"I" * 16, b"N" * 8, b"S" * 12, b"B" * 12, b"H" * 12),
        x25519_ephemeral_key_source=lambda: ephemeral_private,
    ).write(
        source,
        (BackupRecipient.x25519("owner-recovery", "recovery-v1", recipient_public),),
        BackupKeyBundle(archive_key=ARCHIVE_KEY, recovery_bundle=expected_bundle),
    )

    archive_bytes = archive_path.read_bytes()
    for forbidden in (
        expected_bundle.sqlcipher_db_key.root_key,
        *(key.root_key for key in expected_bundle.audit_hmac_keys),
        *(key.root_key for key in expected_bundle.record_encryption_roots),
        expected_bundle.archive_data_key.root_key,
        b"provider-api-secret",
        b"tls-private-key",
        b"passkey-private-key",
        b"recovery-code-private-key",
    ):
        assert forbidden not in archive_bytes

    verified = BackupReader(quarantine).verify(
        archive_path,
        BackupIdentity.x25519("owner-recovery", "recovery-v1", recipient_private),
    )

    assert verified.path.read_bytes() == SMALL_PLAINTEXT
    assert verified.recovery_key_bundle == expected_bundle


def test_recovery_bundle_tamper_truncate_and_nonce_replay_fail_closed(
    tmp_path: Path,
) -> None:
    source = tmp_path / "snapshot.db"
    source.write_bytes(SMALL_PLAINTEXT)
    os.chmod(source, 0o600)
    recipient_private = x25519.X25519PrivateKey.from_private_bytes(b"R" * 32)
    ephemeral_private = x25519.X25519PrivateKey.from_private_bytes(b"E" * 32)
    recipient_public = recipient_private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    archive_path = tmp_path / "x25519-bundle.ttbk"
    BackupWriter(
        archive_path,
        entropy=ScriptedEntropy(b"I" * 16, b"N" * 8, b"S" * 12, b"B" * 12, b"H" * 12),
        x25519_ephemeral_key_source=lambda: ephemeral_private,
    ).write(
        source,
        (BackupRecipient.x25519("owner-recovery", "recovery-v1", recipient_public),),
        BackupKeyBundle(archive_key=ARCHIVE_KEY, recovery_bundle=recovery_bundle()),
    )
    identity = BackupIdentity.x25519("owner-recovery", "recovery-v1", recipient_private)

    def _case(name: str, mutator: Callable[[dict[str, Any]], None]) -> ArchiveCase:
        path = tmp_path / name
        path.write_bytes(rewrite_header_authenticated(archive_path.read_bytes(), mutator))
        os.chmod(path, 0o600)
        quarantine = tmp_path / f"{name}.quarantine"
        quarantine.mkdir(mode=0o700)
        os.chmod(quarantine, 0o700)
        return ArchiveCase(
            path=path,
            source=source,
            quarantine_dir=quarantine,
            identity=identity,
            manifest_sha256="0" * 64,
        )

    def _tamper(parsed: dict[str, Any]) -> None:
        slot = parsed["slots"][0]
        assert type(slot) is dict
        encrypted = bytearray(base64.b64decode(slot["encrypted_recovery_bundle_b64"]))
        encrypted[-1] ^= 0x01
        slot["encrypted_recovery_bundle_b64"] = base64.b64encode(encrypted).decode("ascii")

    def _truncate(parsed: dict[str, Any]) -> None:
        slot = parsed["slots"][0]
        assert type(slot) is dict
        encrypted = base64.b64decode(slot["encrypted_recovery_bundle_b64"])
        slot["encrypted_recovery_bundle_b64"] = base64.b64encode(encrypted[:-1]).decode("ascii")

    def _replay_nonce(parsed: dict[str, Any]) -> None:
        slot = parsed["slots"][0]
        assert type(slot) is dict
        slot["recovery_bundle_nonce_b64"] = slot["nonce_b64"]

    for name, mutator, expected in (
        ("tampered-bundle.ttbk", _tamper, "header_authentication"),
        ("truncated-bundle.ttbk", _truncate, "header"),
        ("replayed-bundle-nonce.ttbk", _replay_nonce, "nonce_reuse"),
    ):
        assert_backup_error(_case(name, mutator), expected, identity=identity)


def test_x25519_all_zero_public_material_maps_to_backup_error_without_residue(
    tmp_path: Path,
) -> None:
    source = tmp_path / "snapshot.db"
    source.write_bytes(SMALL_PLAINTEXT)
    os.chmod(source, 0o600)
    archive_path = tmp_path / "all-zero-x25519.ttbk"

    with pytest.raises(BackupFormatError, match="recipient"):
        BackupWriter(
            archive_path,
            entropy=ScriptedEntropy(b"I" * 16, b"N" * 8, b"S" * 12, b"H" * 12),
            x25519_ephemeral_key_source=x25519.X25519PrivateKey.generate,
        ).write(
            source,
            (
                BackupRecipient.x25519(
                    "owner-recovery",
                    "recovery-v1",
                    b"\x00" * 32,
                ),
            ),
            BackupKeyBundle(archive_key=ARCHIVE_KEY, recovery_bundle=recovery_bundle()),
        )

    assert not archive_path.exists()


def test_x25519_malformed_ephemeral_public_material_fails_closed_without_residue(
    tmp_path: Path,
) -> None:
    source = tmp_path / "snapshot.db"
    source.write_bytes(SMALL_PLAINTEXT)
    os.chmod(source, 0o600)
    quarantine = tmp_path / "quarantine"
    quarantine.mkdir(mode=0o700)
    os.chmod(quarantine, 0o700)
    recipient_private = x25519.X25519PrivateKey.from_private_bytes(b"R" * 32)
    ephemeral_private = x25519.X25519PrivateKey.from_private_bytes(b"E" * 32)
    recipient_public = recipient_private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    archive_path = tmp_path / "malformed-ephemeral.ttbk"
    BackupWriter(
        archive_path,
        entropy=ScriptedEntropy(b"I" * 16, b"N" * 8, b"S" * 12, b"B" * 12, b"H" * 12),
        x25519_ephemeral_key_source=lambda: ephemeral_private,
    ).write(
        source,
        (BackupRecipient.x25519("owner-recovery", "recovery-v1", recipient_public),),
        BackupKeyBundle(archive_key=ARCHIVE_KEY, recovery_bundle=recovery_bundle()),
    )
    tampered_path = tmp_path / "malformed-ephemeral-tampered.ttbk"
    tampered_path.write_bytes(
        rewrite_header(
            archive_path.read_bytes(),
            lambda header: header["slots"][0].__setitem__(
                "ephemeral_public_key_b64",
                base64.b64encode(b"\x00" * 32).decode("ascii"),
            ),
        )
    )
    os.chmod(tampered_path, 0o600)

    with pytest.raises(BackupFormatError, match="header_authentication"):
        BackupReader(quarantine).verify(
            tampered_path,
            BackupIdentity.x25519("owner-recovery", "recovery-v1", recipient_private),
        )

    assert_no_quarantine_plaintext(quarantine)


def test_changed_chunk_and_oversized_header_fail_before_plaintext(archive: ArchiveCase) -> None:
    assert_backup_error(archive.flip_chunk_byte(0), "chunk_authentication")

    reader = BackupReader(archive.quarantine_dir)
    with pytest.raises(BackupFormatError, match="header_length"):
        reader.parse_prefix(b"TTBK1" + (MAX_HEADER_BYTES + 1).to_bytes(4, "big"))


def test_authenticated_oversized_manifest_fails_before_quarantine_allocation(
    archive: ArchiveCase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    oversized = archive.path.with_name("oversized-manifest.ttbk")
    authenticated_archive_with_manifest(oversized, manifest=oversized_manifest())
    temp_creations = 0
    original_create_temp = BackupReader._create_quarantine_temp

    def counting_create_temp(self: BackupReader) -> tuple[Any, int, str]:
        nonlocal temp_creations
        temp_creations += 1
        return original_create_temp(self)

    monkeypatch.setattr(BackupReader, "_create_quarantine_temp", counting_create_temp)

    with pytest.raises(BackupFormatError, match="total_plaintext_bytes"):
        BackupReader(archive.quarantine_dir).verify(oversized, archive.identity)

    assert temp_creations == 0
    assert_no_quarantine_plaintext(archive.quarantine_dir)


def test_tiny_non_final_chunk_fails_before_quarantine_allocation(
    archive: ArchiveCase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    malformed = archive.path.with_name("tiny-non-final.ttbk")
    authenticated_archive_with_manifest(malformed, manifest=tiny_non_final_manifest())
    temp_creations = 0
    original_create_temp = BackupReader._create_quarantine_temp

    def counting_create_temp(self: BackupReader) -> tuple[Any, int, str]:
        nonlocal temp_creations
        temp_creations += 1
        return original_create_temp(self)

    monkeypatch.setattr(BackupReader, "_create_quarantine_temp", counting_create_temp)

    with pytest.raises(BackupFormatError, match="chunk_length"):
        BackupReader(archive.quarantine_dir).verify(malformed, archive.identity)

    assert temp_creations == 0
    assert_no_quarantine_plaintext(archive.quarantine_dir)


def test_corruption_never_publishes_partial_plaintext(archive: ArchiveCase) -> None:
    assert_backup_error(archive.flip_chunk_byte(1), "chunk_authentication")


def test_restore_fsyncs_quarantine_after_temp_cleanup_and_preserves_primary_error(
    archive: ArchiveCase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    changed = archive.flip_chunk_byte(0)
    quarantine = archive.quarantine_dir.stat()
    cleanup_fsync_attempts = 0
    original_fsync = os.fsync

    def fsync_fails_for_quarantine(descriptor: int) -> None:
        nonlocal cleanup_fsync_attempts
        opened = os.fstat(descriptor)
        if stat.S_ISDIR(opened.st_mode) and (opened.st_dev, opened.st_ino) == (
            quarantine.st_dev,
            quarantine.st_ino,
        ):
            cleanup_fsync_attempts += 1
            raise OSError(5, "synthetic cleanup fsync failure")
        original_fsync(descriptor)

    monkeypatch.setattr(os, "fsync", fsync_fails_for_quarantine)

    with pytest.raises(BackupFormatError, match="chunk_authentication"):
        BackupReader(archive.quarantine_dir).verify(changed.path, archive.identity)

    assert cleanup_fsync_attempts >= 1
    assert_no_quarantine_plaintext(archive.quarantine_dir)


@pytest.mark.parametrize(
    ("attack", "expected"),
    (
        ("wrong_key", "header_authentication"),
        ("wrong_recipient", "recipient"),
        ("reordered", "chunk_length"),
        ("duplicate", "chunk_length"),
        ("missing", "truncated"),
        ("replayed", "trailing_data"),
        ("trailing", "trailing_data"),
    ),
)
def test_wrong_key_recipient_reordered_duplicate_missing_and_replayed_chunks_fail_closed(
    archive: ArchiveCase,
    attack: str,
    expected: str,
) -> None:
    identity = archive.identity
    case = archive
    if attack == "wrong_key":
        identity = BackupIdentity.local_slot("owner-local", "slot-v1", b"W" * 32)
    elif attack == "wrong_recipient":
        identity = BackupIdentity.local_slot("other-local", "slot-v1", LOCAL_SLOT_KEY)
    elif attack == "reordered":
        case = archive.reorder_chunks()
    elif attack == "duplicate":
        case = archive.duplicate_chunk()
    elif attack == "missing":
        case = archive.missing_chunk()
    elif attack == "replayed":
        case = archive.replay_chunk()
    elif attack == "trailing":
        case = archive.trailing_data()
    else:
        raise AssertionError(f"unknown attack: {attack}")

    assert_backup_error(case, expected, identity=identity)


def test_tampered_unselected_slot_fails_before_quarantine_temp_creation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "snapshot.db"
    source.write_bytes(SMALL_PLAINTEXT)
    os.chmod(source, 0o600)
    quarantine = tmp_path / "quarantine"
    quarantine.mkdir(mode=0o700)
    os.chmod(quarantine, 0o700)
    archive_path = tmp_path / "two-slots.ttbk"
    BackupWriter(
        archive_path,
        entropy=ScriptedEntropy(
            b"I" * 16,
            b"N" * 8,
            b"S" * 12,
            b"T" * 12,
            b"H" * 12,
        ),
    ).write(
        source,
        (
            BackupRecipient.local_slot("owner-local", "slot-v1"),
            BackupRecipient.local_slot("observer-local", "slot-v2"),
        ),
        BackupKeyBundle(local_slot_key=LOCAL_SLOT_KEY, archive_key=ARCHIVE_KEY),
    )
    tampered_path = tmp_path / "tampered-unselected-slot.ttbk"
    tampered_path.write_bytes(
        rewrite_header(
            archive_path.read_bytes(),
            lambda header: header["slots"][1].__setitem__(
                "nonce_b64",
                base64.b64encode(b"U" * 12).decode("ascii"),
            ),
        )
    )
    os.chmod(tampered_path, 0o600)
    temp_creations = 0
    original_create_temp = BackupReader._create_quarantine_temp

    def counting_create_temp(self: BackupReader) -> tuple[Any, int, str]:
        nonlocal temp_creations
        temp_creations += 1
        return original_create_temp(self)

    monkeypatch.setattr(BackupReader, "_create_quarantine_temp", counting_create_temp)

    with pytest.raises(BackupFormatError, match="header_authentication"):
        BackupReader(quarantine).verify(
            tampered_path,
            BackupIdentity.local_slot("owner-local", "slot-v1", LOCAL_SLOT_KEY),
        )

    assert temp_creations == 0
    assert_no_quarantine_plaintext(quarantine)


@pytest.mark.parametrize(
    ("prefix", "expected"),
    (
        (b"", "prefix_length"),
        (b"WRONG" + (1).to_bytes(4, "big"), "magic"),
        (b"TTBK2" + (1).to_bytes(4, "big"), "version"),
        (b"TTBK1" + (0).to_bytes(4, "big"), "header_length"),
    ),
)
def test_prefix_validation_rejects_bad_magic_version_and_lengths(
    archive: ArchiveCase,
    prefix: bytes,
    expected: str,
) -> None:
    with pytest.raises(BackupFormatError, match=expected):
        BackupReader(archive.quarantine_dir).parse_prefix(prefix)


def test_hostile_manifest_counts_and_integer_overflow_fail_before_quarantine_allocation(
    archive: ArchiveCase,
) -> None:
    too_many_chunks = archive.path.with_name("too-many-chunks.ttbk")
    manifest = oversized_manifest(total_plaintext_bytes=1)
    manifest["chunk_count"] = MAX_CHUNKS + 1
    authenticated_archive_with_manifest(too_many_chunks, manifest=manifest)
    with pytest.raises(BackupFormatError, match="chunk_count"):
        BackupReader(archive.quarantine_dir).verify(too_many_chunks, archive.identity)

    huge_integer = archive.path.with_name("integer-overflow.ttbk")
    header = (
        b'{"format":"TTBK1","manifest":{"archive_id":"11111111111111111111111111111111",'
        b'"chunk_count":1,"chunk_nonce_prefix_b64":"Tk5OTk5OTk4=",'
        b'"chunks":[{"ciphertext_length":17,"index":0,"plaintext_length":1}],'
        b'"manifest_schema":"tuntun.backup.manifest.v1","plaintext_sha256":"'
        + b"0"
        * 64
        + b'","total_plaintext_bytes":9007199254740992},'
        b'"manifest_sha256":"' + b"0" * 64 + b'","slots":[]}'
    )
    huge_integer.write_bytes(b"TTBK1" + len(header).to_bytes(4, "big") + header)
    os.chmod(huge_integer, 0o600)
    with pytest.raises(BackupFormatError, match="header"):
        BackupReader(archive.quarantine_dir).verify(huge_integer, archive.identity)

    assert_no_quarantine_plaintext(archive.quarantine_dir)


def test_declared_chunk_length_is_bounded_before_ciphertext_allocation(
    archive: ArchiveCase,
) -> None:
    header, chunks = split_archive(archive.bytes())
    hostile = (CHUNK_BYTES + 17).to_bytes(4, "big") + b"x"
    case = archive.replace_bytes(join_archive(header, [hostile, *chunks[1:]]), "huge-chunk.ttbk")

    assert_backup_error(case, "chunk_length")


def test_writer_rejects_non_c07_chunk_size(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="4 MiB"):
        BackupWriter(tmp_path / "backup.ttbk", chunk_bytes=9)


def test_writer_rejects_oversized_source_before_archive_file_creation(tmp_path: Path) -> None:
    source = tmp_path / "oversized-snapshot.db"
    with source.open("wb") as handle:
        handle.truncate(MAX_PLAINTEXT_BYTES + 1)
    os.chmod(source, 0o600)
    archive_path = tmp_path / "oversized-source.ttbk"

    with pytest.raises(BackupFormatError, match="total_plaintext_bytes"):
        BackupWriter(
            archive_path,
            entropy=ScriptedEntropy(b"I" * 16, b"N" * 8, b"S" * 12, b"H" * 12),
        ).write(
            source,
            (BackupRecipient.local_slot("owner-local", "slot-v1"),),
            BackupKeyBundle(local_slot_key=LOCAL_SLOT_KEY, archive_key=ARCHIVE_KEY),
        )

    assert not archive_path.exists()


def test_writer_detects_source_mutation_during_encryption_and_cleans_archive_parent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "snapshot.db"
    source.write_bytes(SMALL_PLAINTEXT)
    os.chmod(source, 0o600)
    archive_path = tmp_path / "mutated-source.ttbk"
    parent = tmp_path.stat()
    parent_fsyncs = 0
    original_fsync = os.fsync

    def fsync_spy(descriptor: int) -> None:
        nonlocal parent_fsyncs
        opened = os.fstat(descriptor)
        if stat.S_ISDIR(opened.st_mode) and (opened.st_dev, opened.st_ino) == (
            parent.st_dev,
            parent.st_ino,
        ):
            parent_fsyncs += 1
        original_fsync(descriptor)

    class MutatingSourceWriter(BackupWriter):
        def _scan_source(self, source_file: Any) -> tuple[tuple[int, ...], str]:
            result = super()._scan_source(source_file)
            descriptor = os.open(source, os.O_WRONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
            try:
                os.pwrite(descriptor, b"Z", 0)
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
            return result

    monkeypatch.setattr(os, "fsync", fsync_spy)

    with pytest.raises(BackupFormatError, match="manifest_digest"):
        MutatingSourceWriter(
            archive_path,
            entropy=ScriptedEntropy(b"I" * 16, b"N" * 8, b"S" * 12, b"H" * 12),
        ).write(
            source,
            (BackupRecipient.local_slot("owner-local", "slot-v1"),),
            BackupKeyBundle(local_slot_key=LOCAL_SLOT_KEY, archive_key=ARCHIVE_KEY),
        )

    assert not archive_path.exists()
    assert parent_fsyncs >= 1


def test_writer_fsyncs_archive_parent_after_success(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "snapshot.db"
    source.write_bytes(SMALL_PLAINTEXT)
    os.chmod(source, 0o600)
    archive_path = tmp_path / "backup.ttbk"
    parent = tmp_path.stat()
    parent_fsyncs = 0
    original_fsync = os.fsync

    def fsync_spy(descriptor: int) -> None:
        nonlocal parent_fsyncs
        opened = os.fstat(descriptor)
        if stat.S_ISDIR(opened.st_mode) and (opened.st_dev, opened.st_ino) == (
            parent.st_dev,
            parent.st_ino,
        ):
            parent_fsyncs += 1
        original_fsync(descriptor)

    monkeypatch.setattr(os, "fsync", fsync_spy)

    BackupWriter(
        archive_path,
        entropy=ScriptedEntropy(b"I" * 16, b"N" * 8, b"S" * 12, b"H" * 12),
    ).write(
        source,
        (BackupRecipient.local_slot("owner-local", "slot-v1"),),
        BackupKeyBundle(local_slot_key=LOCAL_SLOT_KEY, archive_key=ARCHIVE_KEY),
    )

    assert parent_fsyncs >= 1


def test_writer_rejects_nonce_reuse_before_archive_file_creation(tmp_path: Path) -> None:
    source = tmp_path / "snapshot.db"
    source.write_bytes(b"plain")
    os.chmod(source, 0o600)
    archive_path = tmp_path / "backup.ttbk"

    with pytest.raises(BackupFormatError, match="nonce_reuse"):
        BackupWriter(
            archive_path,
            entropy=ScriptedEntropy(b"I" * 16, b"N" * 8, b"N" * 8 + (0).to_bytes(4, "big")),
        ).write(
            source,
            (BackupRecipient.local_slot("owner-local", "slot-v1"),),
            BackupKeyBundle(local_slot_key=LOCAL_SLOT_KEY, archive_key=ARCHIVE_KEY),
        )

    assert not archive_path.exists()


def test_canonical_key_collision_maps_to_backup_error_without_quarantine_residue(
    archive: ArchiveCase,
) -> None:
    colliding = archive.path.with_name("canonical-key-collision.ttbk")
    header = (
        b'{"format":"TTBK1","header_authentication":{"algorithm":"'
        + HEADER_AUTH_ALGORITHM.encode("ascii")
        + b'","nonce_b64":"SEhISEhISEhISEhI","tag_b64":"SEhISEhISEhISEhISEhISA=="},'
        b'"manifest":{"archive_id":"11111111111111111111111111111111",'
        b'"chunk_count":1,"chunk_nonce_prefix_b64":"Tk5OTk5OTk4=",'
        b'"chunks":[{"ciphertext_length":17,"index":0,"plaintext_length":1}],'
        b'"e\\u0301":1,"manifest_schema":"tuntun.backup.manifest.v1",'
        b'"plaintext_sha256":"' + b"0" * 64 + b'","total_plaintext_bytes":1,"\\u00e9":2},'
        b'"manifest_sha256":"' + b"0" * 64 + b'","slots":[]}'
    )
    colliding.write_bytes(b"TTBK1" + len(header).to_bytes(4, "big") + header)
    os.chmod(colliding, 0o600)

    with pytest.raises(BackupFormatError, match="header"):
        BackupReader(archive.quarantine_dir).verify(colliding, archive.identity)

    assert_no_quarantine_plaintext(archive.quarantine_dir)


def test_canonical_key_collision_is_normalized_to_backup_format_error() -> None:
    with pytest.raises(BackupFormatError, match="header"):
        backup_format_module._canonical({"é": 1, "e\u0301": 2})


@pytest.mark.parametrize(
    "attack",
    (
        "archive_symlink",
        "archive_fifo",
        "archive_swap",
        "path_traversal",
        "quarantine_symlink",
        "quarantine_directory_swap",
        "temporary_inode_replacement",
        "publish_race",
    ),
)
def test_restore_never_follows_or_reopens_mutable_paths(
    archive: ArchiveCase,
    tmp_path: Path,
    attack: str,
) -> None:
    path = archive.path
    quarantine = archive.quarantine_dir
    before_publish: Callable[[BackupPublishContext], None] | None = None

    if attack == "archive_symlink":
        symlink_path = tmp_path / "archive-link.ttbk"
        symlink_path.symlink_to(archive.path.name)
        path = symlink_path
    elif attack == "archive_fifo":
        if not hasattr(os, "mkfifo"):
            pytest.skip("FIFO creation unavailable")
        path = tmp_path / "archive-fifo.ttbk"
        os.mkfifo(path)
    elif attack == "archive_swap":
        replacement_archive = tmp_path / "replacement.ttbk"
        replacement_archive.write_bytes(archive.bytes())
        os.chmod(replacement_archive, 0o600)

        def swap_archive(_: BackupPublishContext) -> None:
            os.replace(replacement_archive, archive.path)

        before_publish = swap_archive
    elif attack == "path_traversal":
        nested = tmp_path / "nested"
        nested.mkdir(mode=0o700)
        path = nested / ".." / archive.path.name
    elif attack == "quarantine_symlink":
        actual = tmp_path / "actual-quarantine"
        actual.mkdir(mode=0o700)
        os.chmod(actual, 0o700)
        link = tmp_path / "quarantine-link"
        link.symlink_to(actual, target_is_directory=True)
        quarantine = link
    elif attack == "quarantine_directory_swap":
        moved = tmp_path / "moved-quarantine"

        def swap_quarantine(_: BackupPublishContext) -> None:
            quarantine.rename(moved)
            quarantine.mkdir(mode=0o700)
            os.chmod(quarantine, 0o700)

        before_publish = swap_quarantine
    elif attack == "temporary_inode_replacement":

        def replace_temp(context: BackupPublishContext) -> None:
            os.unlink(context.temporary_name, dir_fd=context.quarantine_dir_fd)
            descriptor = os.open(
                context.temporary_name,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW,
                0o600,
                dir_fd=context.quarantine_dir_fd,
            )
            try:
                os.write(descriptor, PLAINTEXT)
                os.fchmod(descriptor, 0o600)
            finally:
                os.close(descriptor)

        before_publish = replace_temp
    elif attack == "publish_race":

        def create_destination(context: BackupPublishContext) -> None:
            descriptor = os.open(
                context.final_name,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW,
                0o600,
                dir_fd=context.quarantine_dir_fd,
            )
            try:
                os.write(descriptor, b"existing")
                os.fchmod(descriptor, 0o600)
            finally:
                os.close(descriptor)

        before_publish = create_destination
    else:
        raise AssertionError(f"unknown attack: {attack}")

    with pytest.raises(BackupFormatError, match="archive_or_quarantine_identity"):
        BackupReader(quarantine, before_publish=before_publish).verify(path, archive.identity)

    if attack == "quarantine_symlink":
        assert list((tmp_path / "actual-quarantine").iterdir()) == []
    else:
        assert not any(
            item.is_file() and item.read_bytes() == PLAINTEXT
            for item in archive.quarantine_dir.iterdir()
        )


def test_same_inode_temp_mutation_after_plaintext_digest_check_fails_without_publication(
    archive: ArchiveCase,
) -> None:
    def corrupt_temp_same_inode(context: BackupPublishContext) -> None:
        descriptor = os.open(
            context.temporary_name,
            os.O_WRONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
            dir_fd=context.quarantine_dir_fd,
        )
        try:
            os.pwrite(descriptor, b"Z", 0)
            os.fsync(descriptor)
        finally:
            os.close(descriptor)

    with pytest.raises(BackupFormatError, match="manifest_digest"):
        BackupReader(archive.quarantine_dir, before_publish=corrupt_temp_same_inode).verify(
            archive.path,
            archive.identity,
        )

    assert_no_quarantine_plaintext(archive.quarantine_dir)
