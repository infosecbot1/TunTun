from __future__ import annotations

import os
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.deploy import ownership_store as storage
from tuntun_core.deploy.installed_authority import TARGET_KEY_ID


class SyntheticSigner:
    def __init__(self) -> None:
        self.key = ec.generate_private_key(ec.SECP256R1())

    def sign(self, key_id: str, payload: bytes) -> bytes:
        assert key_id == TARGET_KEY_ID
        return self.key.sign(payload, ec.ECDSA(hashes.SHA256()))

    def public_der(self) -> bytes:
        return self.key.public_key().public_bytes(
            serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )


def _identity(path: Path) -> tuple[int, int]:
    value = path.stat()
    return value.st_dev, value.st_ino


def test_store_requires_existing_database_directory(tmp_path: Path) -> None:
    database = tmp_path.resolve() / "missing" / "tuntun.db"

    with (
        pytest.raises(PermissionError, match="unsafe application path"),
        storage.OwnershipStore(database).locked(),
    ):
        raise AssertionError("missing database directory was admitted")

    assert not database.parent.exists()


def test_first_fence_syncs_containing_database_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path.resolve() / "tuntun.db"
    containing_identity = _identity(database.parent)
    synced: list[tuple[int, int]] = []
    original_fsync = storage.os.fsync

    def capture_fsync(fd: int) -> None:
        value = storage.os.fstat(fd)
        synced.append((value.st_dev, value.st_ino))
        original_fsync(fd)

    with monkeypatch.context() as injection:
        injection.setattr(storage.os, "fsync", capture_fsync)
        with storage.OwnershipStore(database).locked() as owned:
            owned.fence("restore", UUID(int=1))
            assert _identity(database.parent / "ownership-continuity") in synced
            assert containing_identity in synced


def test_containing_directory_fsync_failure_prevents_admission_and_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path.resolve() / "tuntun.db"
    containing_identity = _identity(database.parent)
    original_fsync = storage.os.fsync
    failure = OSError("synthetic containing directory fsync failure")
    entered = False

    def fail_containing_fsync(fd: int) -> None:
        value = storage.os.fstat(fd)
        if (value.st_dev, value.st_ino) == containing_identity:
            raise failure
        original_fsync(fd)

    with monkeypatch.context() as injection:
        injection.setattr(storage.os, "fsync", fail_containing_fsync)
        with (
            pytest.raises(OSError) as caught,
            storage.OwnershipStore(database).locked() as owned,
        ):
            entered = True
            owned.fence("restore", UUID(int=2))
        assert caught.value is failure

    assert not entered
    assert not (database.parent / "ownership-continuity" / "closed.json").exists()
    with storage.OwnershipStore(database).locked() as owned:
        assert owned.fence("restore", UUID(int=2)).first_operation_id == str(UUID(int=2))


def test_restore_fence_survives_store_reopening(tmp_path: Path) -> None:
    database = tmp_path.resolve() / "tuntun.db"
    operation = uuid4()
    with storage.OwnershipStore(database).locked() as store:
        first = store.fence("restore", operation)
        assert store.require_fenced() == first
    with storage.OwnershipStore(database).locked() as store:
        assert store.fence("rollback", uuid4()) == first
        with pytest.raises(PermissionError, match="ownership_closed"):
            store.require_open()


def test_second_store_cannot_enter_the_same_lock(tmp_path: Path) -> None:
    database = tmp_path.resolve() / "tuntun.db"
    with (
        storage.OwnershipStore(database).locked(),
        pytest.raises(PermissionError, match="ownership_busy"),
        storage.OwnershipStore(database).locked(),
    ):
        raise AssertionError("second lock was admitted")


def test_signatures_bind_domain_payload_and_actual_target() -> None:
    signer = SyntheticSigner()
    other = SyntheticSigner()
    payload = b'{"fixture":"synthetic"}'
    signed = storage.sign_record(payload, storage.INTENT_DOMAIN, signer)
    assert storage.verify_record(signed, storage.INTENT_DOMAIN, signer.public_der()) == payload
    with pytest.raises(InvalidSignature):
        storage.verify_record(signed, storage.READY_DOMAIN, signer.public_der())
    with pytest.raises(InvalidSignature):
        storage.verify_record(signed, storage.INTENT_DOMAIN, other.public_der())
    with pytest.raises(PermissionError, match="ownership_signature_invalid"):
        storage.verify_record(signed + b"\n", storage.INTENT_DOMAIN, signer.public_der())


@pytest.mark.parametrize("name", ["../outside", "unknown.json", "lock", ""])
def test_record_names_are_closed(tmp_path: Path, name: str) -> None:
    with storage.OwnershipStore(tmp_path.resolve() / "db").locked() as owned:
        with pytest.raises(ValueError, match="ownership_name_invalid"):
            owned.read(name)
        with pytest.raises(ValueError, match="ownership_record_invalid"):
            owned.publish(name, b"synthetic")


def test_published_record_is_private_immutable_and_reopenable(tmp_path: Path) -> None:
    database = tmp_path.resolve() / "db"
    raw = b"synthetic intent"
    with storage.OwnershipStore(database).locked() as owned:
        owned.publish("intent.json", raw)
        owned.publish("intent.json", raw)
        with pytest.raises(PermissionError, match="ownership_record_conflict"):
            owned.publish("intent.json", b"other intent")
    record = database.parent / "ownership-continuity" / "intent.json"
    assert record.stat().st_mode & 0o777 == 0o600
    assert record.stat().st_nlink == 1
    with storage.OwnershipStore(database).locked() as owned:
        assert owned.read("intent.json") == raw
    assert record.read_bytes() == raw


@pytest.mark.parametrize("shape", ["symlink", "hardlink", "world_readable", "oversized"])
def test_unsafe_positive_record_never_reads(tmp_path: Path, shape: str) -> None:
    database = tmp_path.resolve() / "db"
    with storage.OwnershipStore(database).locked() as owned:
        root = database.parent / "ownership-continuity"
        record = root / "intent.json"
        if shape == "symlink":
            foreign = tmp_path.resolve() / "foreign"
            foreign.write_bytes(b"foreign")
            foreign.chmod(0o600)
            record.symlink_to(foreign)
        else:
            record.write_bytes(b"x" * (32769 if shape == "oversized" else 1))
            record.chmod(0o644 if shape == "world_readable" else 0o600)
            if shape == "hardlink":
                os.link(record, root / "unexpected-alias")
        with pytest.raises((OSError, PermissionError, ValueError)):
            owned.read("intent.json")


@pytest.mark.parametrize("shape", ["malformed", "symlink", "directory"])
def test_any_named_closure_denies_but_malformed_cannot_acknowledge(
    tmp_path: Path, shape: str
) -> None:
    database = tmp_path.resolve() / "db"
    with storage.OwnershipStore(database).locked() as owned:
        marker = database.parent / "ownership-continuity" / "closed.json"
        if shape == "directory":
            marker.mkdir(mode=0o700)
        elif shape == "symlink":
            marker.symlink_to(tmp_path.resolve() / "missing")
        else:
            marker.write_bytes(b"not-json")
            marker.chmod(0o600)
        with pytest.raises(PermissionError, match="ownership_closed"):
            owned.require_open()
        with pytest.raises((OSError, PermissionError, ValueError)):
            owned.require_fenced()


def test_durable_fence_is_first_operation_wins(tmp_path: Path) -> None:
    database = tmp_path.resolve() / "db"
    first_id = UUID(int=10)
    with storage.OwnershipStore(database).locked() as owned:
        first = owned.fence("restore", first_id)
    marker = database.parent / "ownership-continuity" / "closed.json"
    before = marker.read_bytes()
    with storage.OwnershipStore(database).locked() as owned:
        assert owned.fence("failed_install", uuid4()) == first
        assert owned.require_fenced().first_operation_id == str(first_id)
    assert marker.read_bytes() == before


def test_publication_failure_is_not_a_success_receipt(tmp_path: Path, monkeypatch) -> None:
    database = tmp_path.resolve() / "db"
    with storage.OwnershipStore(database).locked() as owned:
        failure = OSError("synthetic fsync failure")

        def fail_fsync(fd: int) -> None:
            raise failure

        with monkeypatch.context() as injection:
            injection.setattr(storage.os, "fsync", fail_fsync)
            with pytest.raises(OSError) as caught:
                owned.fence("restore", uuid4())
            assert caught.value is failure
        assert owned.read("closed.json") is None
        assert list((database.parent / "ownership-continuity").glob("*.tmp")) == []
    with storage.OwnershipStore(database).locked() as owned:
        owned.fence("restore", uuid4())
        owned.require_fenced()


def test_post_link_fsync_failure_requires_same_context_fence_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path.resolve() / "db"
    first_id = UUID(int=50)
    second_id = UUID(int=51)
    marker = database.parent / "ownership-continuity" / "closed.json"
    original_fsync = storage.os.fsync
    failure = OSError("synthetic ownership directory fsync failure")

    with storage.OwnershipStore(database).locked() as owned:
        ownership_identity = _identity(marker.parent)

        def fail_ownership_fsync(fd: int) -> None:
            value = storage.os.fstat(fd)
            if (value.st_dev, value.st_ino) == ownership_identity:
                raise failure
            original_fsync(fd)

        with monkeypatch.context() as injection:
            injection.setattr(storage.os, "fsync", fail_ownership_fsync)
            with pytest.raises(OSError) as caught:
                owned.fence("restore", first_id)
            assert caught.value is failure
            original = marker.read_bytes()
            assert marker.stat().st_nlink == 1
            assert list(marker.parent.glob("*.tmp")) == []

            with pytest.raises(OSError) as caught:
                owned.fence("failed_install", second_id)
            assert caught.value is failure
            with pytest.raises(OSError) as caught:
                owned.require_fenced()
            assert caught.value is failure

        assert owned.fence("failed_install", second_id).first_operation_id == str(first_id)
        assert owned.require_fenced().first_operation_id == str(first_id)
        assert marker.read_bytes() == original


def test_identical_record_retries_directory_barrier_after_post_link_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path.resolve() / "db"
    record = database.parent / "ownership-continuity" / "intent.json"
    raw = b"synthetic intent"
    original_fsync = storage.os.fsync
    failure = OSError("synthetic ownership directory fsync failure")

    with storage.OwnershipStore(database).locked() as owned:
        ownership_identity = _identity(record.parent)

        def fail_ownership_fsync(fd: int) -> None:
            value = storage.os.fstat(fd)
            if (value.st_dev, value.st_ino) == ownership_identity:
                raise failure
            original_fsync(fd)

        with monkeypatch.context() as injection:
            injection.setattr(storage.os, "fsync", fail_ownership_fsync)
            with pytest.raises(OSError) as caught:
                owned.publish("intent.json", raw)
            assert caught.value is failure
            identity = _identity(record)
            assert record.read_bytes() == raw
            assert record.stat().st_nlink == 1
            assert list(record.parent.glob("*.tmp")) == []

            with pytest.raises(OSError) as caught:
                owned.publish("intent.json", raw)
            assert caught.value is failure

        owned.publish("intent.json", raw)
        assert _identity(record) == identity
        assert record.read_bytes() == raw
