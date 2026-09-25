# Installation ownership foundation: concrete regression supplement

Source-only plan supplement. No production or test file has been created by this
document. These tests join Task 1 of the main installation-continuity plan; they
do not replace its connected installer/restore acceptance. ROOT owns runtime.

## File-only witness and signature regressions

Add this complete block to `tests/unit/deploy/test_ownership_store.py`, combining
its imports with the main plan's initial three tests. All paths resolve under
`tmp_path`; cryptographic keys are synthetic and remain in memory. No installed
authority constructor, native authentication or Keychain method is called.

```python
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
```

`test_publication_failure_is_not_a_success_receipt` injects failure before link
publication. The existing primary exception must survive a second directory-fsync
cleanup failure. Restore integration tests separately prove no database publication
when fence publication fails. Do not make the production reader permissive merely
to accept a malformed test artifact.

## Transactional projection regressions

Add the following complete block to
`tests/integration/storage/test_installation_ownership.py`. Its existing local
`migrated_database` fixture creates a real temporary SQLCipher database at `head`.
The intent below is a SQL-shape fixture only; it is never treated as evidence of a
genuine installer. That evidence comes exclusively from the connected producer tests.

```python
from __future__ import annotations

from uuid import UUID

import pytest
from sqlalchemy.exc import IntegrityError
from tuntun_core.adapters.sqlcipher.installation_ownership import (
    close_ownership_in_tx,
    ownership_row_in_tx,
    require_exact_genesis_in_tx,
    seed_genesis_in_tx,
)
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.identity.installation_ownership import OwnershipIntent


def fixture_intent() -> OwnershipIntent:
    return OwnershipIntent(
        schema_version="tuntun.installation-ownership.intent.v1",
        installation_epoch=str(UUID(int=10)), database_genesis_id=str(UUID(int=11)),
        install_record_id=str(UUID(int=12)), target_id="target:synthetic-01",
        target_public_key_sha256="a" * 64, approved_uid=501,
        home_sha256="b" * 64, home_device=1, home_inode=2,
        approval_commitment_sha256="c" * 64, source_policy_sha256="d" * 64,
        consumed_claim_sha256="e" * 64, preflight_report_sha256="f" * 64,
        candidate_manifest_sha256="1" * 64,
    )


def test_genesis_and_closure_share_actual_transaction_rollback(migrated_database) -> None:
    intent = fixture_intent()
    with UnitOfWork(migrated_database.engine) as tx:
        seed_genesis_in_tx(tx, intent)
        require_exact_genesis_in_tx(tx, intent)
        tx.commit()
    with UnitOfWork(migrated_database.engine) as tx:
        assert close_ownership_in_tx(
            tx, state="closed_enrolled", closure_id=str(UUID(int=20)),
            household_id=str(UUID(int=21)), subject_id=str(UUID(int=22)),
        )
        assert ownership_row_in_tx(tx)["state"] == "closed_enrolled"
        # No commit: neither a closure nor its revision may escape rollback.
    with UnitOfWork(migrated_database.engine) as tx:
        require_exact_genesis_in_tx(tx, intent)
        assert ownership_row_in_tx(tx)["revision"] == 1


def test_first_terminal_closure_preserves_original_scope_and_identity(migrated_database) -> None:
    intent = fixture_intent()
    original_id = str(UUID(int=30))
    with UnitOfWork(migrated_database.engine) as tx:
        seed_genesis_in_tx(tx, intent)
        close_ownership_in_tx(tx, state="closed_restore", closure_id=original_id)
        tx.commit()
    with UnitOfWork(migrated_database.engine) as tx:
        assert close_ownership_in_tx(tx, state="closed_failed", closure_id=str(UUID(int=31)))
        row = ownership_row_in_tx(tx)
        assert (row["state"], row["revision"], row["closure_id"]) == (
            "closed_restore", 2, original_id,
        )
        assert row["scope_json"] == intent.canonical().decode()
        assert row["scope_sha256"] == intent.digest()
        with pytest.raises(PermissionError, match="ownership_genesis_unavailable"):
            require_exact_genesis_in_tx(tx, intent)


@pytest.mark.parametrize("statement", [
    "DELETE FROM installation_ownership",
    "INSERT OR REPLACE INTO installation_ownership(singleton,revision,state) "
    "VALUES(1,0,'unavailable')",
    "UPDATE installation_ownership SET revision=3,state='unavailable',"
    "scope_json=NULL,scope_sha256=NULL,closure_id=NULL",
    "UPDATE installation_ownership SET revision=3,state='eligible',closure_id=NULL",
])
def test_sql_trigger_prevents_terminal_reset(migrated_database, statement: str) -> None:
    with UnitOfWork(migrated_database.engine) as tx:
        seed_genesis_in_tx(tx, fixture_intent())
        close_ownership_in_tx(tx, state="closed_restore", closure_id=str(UUID(int=40)))
        tx.commit()
    with UnitOfWork(migrated_database.engine) as tx:
        with pytest.raises(IntegrityError):
            tx.exec_driver_sql(statement)
        assert ownership_row_in_tx(tx)["state"] == "closed_restore"


@pytest.mark.parametrize("column,value", [
    ("state", "eligible" + "x" * 100),
    ("revision", -1),
    ("scope_json", "x" * 8193),
    ("scope_sha256", "g" * 64),
    ("closure_id", str(UUID(int=0))),
])
def test_strict_reader_rejects_corrupt_stored_rows(migrated_database, column, value) -> None:
    with UnitOfWork(migrated_database.engine) as tx:
        seed_genesis_in_tx(tx, fixture_intent())
        tx.commit()
    with UnitOfWork(migrated_database.engine) as tx:
        tx.exec_driver_sql("DROP TRIGGER installation_ownership_transition")
        tx.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
        # The column is selected from this fixed test-only parameter matrix.
        tx.exec_driver_sql(f"UPDATE installation_ownership SET {column}=?", (value,))
        with pytest.raises((PermissionError, ValueError)):
            ownership_row_in_tx(tx)
```

ROOT-owned test command, only after plan acceptance and writing the tests:

```bash
.venv/bin/python -m pytest -q tests/unit/deploy/test_ownership_store.py tests/integration/storage/test_installation_ownership.py --tb=short
```

First run must fail because the feature is absent. After implementation these tests
must pass alongside the original Task 1 tests, migration regression tests and then
the connected lifecycle acceptance. No passing result is claimed by this plan.
