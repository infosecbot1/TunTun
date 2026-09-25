from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import timedelta
from uuid import uuid4

import pytest
import pytest_asyncio
from alembic import command as alembic_command
from alembic.config import Config
from sqlalchemy import Engine
from tuntun_core.adapters.sqlcipher import data_lifecycle as sql_lifecycle
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlManagedBackupCatalog
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.services.data_lifecycle.backup import BackupService
from tuntun_core.services.data_lifecycle.backup_format import BackupManifest
from tuntun_core.services.data_lifecycle.deletion import ManagedBackupReconciliationPending

from tests.integration.data_lifecycle.test_backup_restore import (
    NOW,
    PARAMETER_KEY_ID,
    PARAMETER_ROOT,
    SQLCIPHER_DB_KEY,
    _auth,
    _create_command,
    _Keys,
    _PresenceVerifier,
    _Recipients,
    _recovery_command,
    _restore_command,
    _Switcher,
    _verify_command,
)


@dataclass
class FailureDatabase:
    engine: Engine
    factory: AsyncUnitOfWorkFactory


@pytest_asyncio.fixture
async def database(tmp_path):
    path = tmp_path / "failure.sqlcipher"
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = path
    config.attributes["sqlcipher_key"] = SQLCIPHER_DB_KEY
    alembic_command.upgrade(config, "head")
    engine = create_sqlcipher_engine(path, SQLCIPHER_DB_KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    try:
        yield FailureDatabase(engine, factory)
    finally:
        await factory.aclose()
        engine.dispose()


def catalog(database, at=NOW):
    return SqlManagedBackupCatalog(database.factory, clock=lambda: at)


def row(database, backup_id):
    with database.engine.connect() as connection:
        return dict(
            connection.exec_driver_sql(
                "SELECT * FROM managed_backups WHERE backup_id=?", (str(backup_id),)
            )
            .mappings()
            .one()
        )


MANIFEST = BackupManifest(
    archive_id="b" * 32,
    plaintext_sha256="c" * 64,
    manifest_sha256="e" * 64,
    chunk_count=1,
    total_plaintext_bytes=128,
)


async def complete(store, command):
    await store.begin_create(command)
    return await store.complete_create(
        command,
        manifest=MANIFEST,
        path=command.destination,
        confirmation_label="backup-bbbb-eeeeeeeeeeee",
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ["initial", "complete", "restore"])
async def test_failure_commits_across_worker_boundary(database, tmp_path, stage):
    store = catalog(database)
    command = _create_command(tmp_path, uuid4(), "owner-recovery-v1")
    if stage == "initial":
        await store.begin_create(command)
    else:
        await complete(store, command)
    restore_id = uuid4() if stage == "restore" else None
    if restore_id is not None:
        await store.mark_restore_running(command.backup_id, restore_id=restore_id)
    await store.mark_failed(command.backup_id, "SnapshotError", restore_id=restore_id)
    persisted = row(database, command.backup_id)
    assert persisted["state"] == persisted["integrity_state"] == "failed"
    assert persisted["last_error"] == "SnapshotError"
    assert persisted["completed_at"] is not None
    if stage == "initial":
        assert all(
            persisted[name] is None
            for name in (
                "manifest_json",
                "manifest_sha256",
                "archive_id",
                "confirmation_label",
                "verified_at",
                "restore_run_id",
                "restore_started_at",
                "restored_at",
            )
        )
    else:
        assert (await catalog(database).require_backup(command.backup_id)).manifest == MANIFEST


@pytest.mark.asyncio
async def test_failed_attempt_list_replay_rejection_and_terminal_timestamp(database, tmp_path):
    store = catalog(database)
    command = _create_command(tmp_path, uuid4(), "owner-recovery-v1")
    await store.begin_create(command)
    assert await store.list_backups() == ()
    failed_at = NOW + timedelta(seconds=5)
    await catalog(database, failed_at).mark_failed(command.backup_id, "x" * 200)
    first_row = row(database, command.backup_id)
    await catalog(database, NOW + timedelta(seconds=10)).mark_failed(command.backup_id, "Again")
    assert row(database, command.backup_id)["completed_at"] == first_row["completed_at"]
    assert len(first_row["last_error"]) == 128
    completed = await complete(store, _create_command(tmp_path, uuid4(), "owner-recovery-v1"))
    listed = await catalog(database).list_backups()
    failed = next(entry for entry in listed if entry.backup_id == command.backup_id)
    assert type(failed).__name__ == "FailedBackupCreation"
    assert completed in listed
    assert failed.created_at == NOW
    assert failed.completed_at == failed_at
    assert failed.path == command.destination
    assert failed.manifest is failed.manifest_sha256 is failed.confirmation_label is None
    with pytest.raises(PermissionError, match="managed_backup_not_found"):
        await store.require_backup(command.backup_id)
    with pytest.raises(PermissionError, match="managed_backup_create_failed"):
        await store.begin_create(command)
    with pytest.raises(PermissionError, match="managed_backup_create_failed"):
        await store.complete_create(
            command, manifest=MANIFEST, path=command.destination, confirmation_label="unused"
        )
    before = row(database, command.backup_id)
    with pytest.raises(PermissionError):
        await store.mark_verified(command.backup_id, manifest_sha256=MANIFEST.manifest_sha256)
    with pytest.raises(PermissionError):
        await store.mark_restore_running(command.backup_id, restore_id=uuid4())
    assert row(database, command.backup_id) == before


@pytest.mark.asyncio
async def test_stale_restore_failure_and_unknown_ids_do_not_mutate(database, tmp_path):
    store = catalog(database)
    command = _create_command(tmp_path, uuid4(), "owner-recovery-v1")
    await complete(store, command)
    owner = uuid4()
    await store.mark_restore_running(command.backup_id, restore_id=owner)
    before = row(database, command.backup_id)
    await store.mark_failed(command.backup_id, "Foreign", restore_id=uuid4())
    assert row(database, command.backup_id) == before
    await store.mark_failed(uuid4(), "Unknown")
    await store.mark_failed(uuid4(), "Unknown", restore_id=owner)
    await store.mark_failed(command.backup_id, "Owned", restore_id=owner)
    failed = row(database, command.backup_id)
    await store.mark_failed(command.backup_id, "Replay", restore_id=owner)
    assert row(database, command.backup_id) == failed
    assert failed["completed_at"] == before["completed_at"]


@pytest.mark.asyncio
async def test_snapshot_error_identity_and_unavailable_service_operations(database, tmp_path):
    original = OSError("synthetic snapshot failure")

    class BrokenSnapshot:
        async def verified_online_backup_after_checkpoint(self):
            raise original

    store = catalog(database)
    service = BackupService(
        database=BrokenSnapshot(),
        keys=_Keys(),
        recipients=_Recipients(),
        catalog=store,
        presence=_PresenceVerifier(),
        switcher=_Switcher(),
        quarantine_dir=tmp_path / "quarantine",
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID),
    )
    recipient = _recovery_command("owner-recovery-v1")
    await service.create_recovery_recipient(
        recipient, _auth(recipient.binding), "signed-local-presence"
    )
    command = _create_command(tmp_path, uuid4(), "owner-recovery-v1")
    with pytest.raises(OSError) as caught:
        await service.create(command, _auth(command.binding))
    assert caught.value is original
    assert row(database, command.backup_id)["state"] == "failed"
    assert len(await service.list()) == 1
    verify = _verify_command(command.backup_id, MANIFEST.manifest_sha256)
    with pytest.raises(PermissionError, match="managed_backup_not_found"):
        await service.verify(verify, _auth(verify.binding))
    restore = _restore_command(command.backup_id, MANIFEST.manifest_sha256)
    with pytest.raises(PermissionError, match="managed_backup_not_found"):
        await service.restore(restore, _auth(restore.binding))


@pytest.mark.asyncio
@pytest.mark.parametrize("post_deletion", [False, True])
async def test_failed_unknown_archive_still_blocks_privacy_deletion(
    database, tmp_path, post_deletion
):
    store = catalog(database)
    command = _create_command(tmp_path, uuid4(), "owner-recovery-v1")
    profile_id = uuid4()
    deletion_key = uuid4()
    if post_deletion:
        job = sql_lifecycle._job_from_parts(
            profile_id=profile_id,
            idempotency_key=deletion_key,
            state="backup_reconciliation_pending",
        )
        backup_id = sql_lifecycle._post_deletion_backup_id(job.job_id, profile_id)
        command = replace(
            command, proposal_id=job.job_id, backup_id=backup_id, idempotency_key=backup_id
        )
    with database.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (
                str(command.household_id),
                b"synthetic",
                "Asia/Singapore",
                "2026-09-05T12:00:00.000000Z",
            ),
        )
        if post_deletion:
            connection.exec_driver_sql(
                "INSERT INTO idempotency_receipts "
                "(id,operation,scope,idempotency_key,state,result_hmac_key_id,"
                "result_hmac_b64,first_seen_at,last_seen_at,expires_at) "
                "VALUES (?,?,?,?,?,NULL,NULL,?,?,?)",
                (
                    str(uuid4()),
                    "profile.delete",
                    f"profile:{profile_id}",
                    str(deletion_key),
                    "backup_reconciliation_pending",
                    "2026-09-05T12:00:00.000000Z",
                    "2026-09-05T12:00:00.000000Z",
                    "2026-09-06T12:00:00.000000Z",
                ),
            )
        connection.exec_driver_sql(
            "INSERT INTO subjects (id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES(?,?,NULL,0,'owner',?,NULL,?,1,1,3,NULL,?,?,NULL)",
            (
                str(profile_id),
                str(command.household_id),
                b"synthetic",
                b"[]",
                "2026-09-05T12:00:00.000000Z",
                "2026-09-05T12:00:00.000000Z",
            ),
        )
    await store.begin_create(command)
    command.destination.parent.mkdir(parents=True, exist_ok=True)
    command.destination.write_bytes(b"synthetic archive written before catalog completion")
    if post_deletion:
        await store.delete_all_containing(profile_id)
    else:
        with pytest.raises(ManagedBackupReconciliationPending):
            await store.delete_all_containing(profile_id)
    await store.mark_failed(command.backup_id, "CatalogCompletionFailure")
    with pytest.raises(ManagedBackupReconciliationPending):
        await store.delete_all_containing(profile_id)
    assert (
        command.destination.read_bytes() == b"synthetic archive written before catalog completion"
    )
    assert row(database, command.backup_id)["state"] == "failed"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field,value",
    [
        ("archive_id", "b" * 32),
        ("confirmation_label", "made-up"),
        ("manifest_sha256", "e" * 64),
        ("integrity_state", "unavailable"),
        ("state", "available"),
        ("completed_at", None),
        ("completed_at", "not-a-time"),
        ("verified_at", "2026-09-05T12:00:00.000000Z"),
        ("restore_run_id", str(uuid4())),
        ("restore_started_at", "2026-09-05T12:00:00.000000Z"),
        ("restored_at", "2026-09-05T12:00:00.000000Z"),
        ("content_indexed_at", "2026-09-05T12:00:00.000000Z"),
        ("created_at", "not-a-time"),
    ],
)
async def test_malformed_failed_rows_are_not_represented_as_valid_attempts(
    database, tmp_path, field, value
):
    store = catalog(database)
    command = _create_command(tmp_path, uuid4(), "owner-recovery-v1")
    await store.begin_create(command)
    # Deliberately corrupt a private synthetic row; bypass constraints only in this connection.
    with database.engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
        try:
            connection.exec_driver_sql(
                "UPDATE managed_backups SET state='failed',integrity_state='failed',"
                "completed_at=? WHERE backup_id=?",
                ("2026-09-05T12:00:00.000000Z", str(command.backup_id)),
            )
            connection.exec_driver_sql(
                f"UPDATE managed_backups SET {field}=? WHERE backup_id=?",
                (value, str(command.backup_id)),
            )
        finally:
            connection.exec_driver_sql("PRAGMA ignore_check_constraints=OFF")
    with pytest.raises(ValueError):
        await store.list_backups()
