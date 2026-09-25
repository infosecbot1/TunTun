from __future__ import annotations

import importlib.util
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass, replace
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
import sqlalchemy as sa
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlManagedBackupCatalog
from tuntun_core.adapters.sqlcipher.owner_backup_tokens import BackupTokenCipher
from tuntun_core.adapters.sqlcipher.owner_backup_views import SqlOwnerBackupReader
from tuntun_core.api.lifecycle_dtos import BackupFilter
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.bootstrap.container import build_task1_sqlcipher_uow_factory
from tuntun_core.services.data_lifecycle.backup_format import BackupManifest
from tuntun_core.services.storage_time import utc_storage

from tests.identity_support import task1_test_identity_keys
from tests.integration.data_lifecycle import test_backup_restore as backup_support
from tests.integration.storage import test_production_owner_passkeys as auth

pytestmark = pytest.mark.asyncio


class Clock(auth._MutableClock):
    def monotonic(self) -> float:
        return self.now().timestamp()


@dataclass
class Runtime:
    engine: Any
    factory: Any
    clock: Clock
    keys: Any
    context: OwnerRequestContext
    authority: Any
    reader: SqlOwnerBackupReader
    tokens: BackupTokenCipher
    tmp_path: Path
    statements: list[str]
    rollback_events: list[bool]

    @property
    def household(self) -> UUID:
        return self.context.principal.household_id


@pytest_asyncio.fixture
async def runtime(migrated_database: Any, tmp_path: Path) -> AsyncIterator[Runtime]:
    engine = migrated_database.engine
    household, owner = auth._seed_owner_and_passkey(engine, ec.generate_private_key(ec.SECP256R1()))
    context = OwnerRequestContext(principal=auth._principal(household, owner))
    auth._seed_admin_session(engine, context.principal)
    auth._seed_webauthn_session_authority(engine, context.principal)
    keys, clock = task1_test_identity_keys(), Clock()
    factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
    authority = auth._owner_service(factory, None, clock)
    reader = SqlOwnerBackupReader(
        household_id=household,
        async_uow_factory=factory,
        clock=clock,
        keys=keys,
        authority=authority,
    )
    tokens = BackupTokenCipher(
        keys.profile.root_key,
        source_key_id=keys.profile.key_id,
        household_id=household,
    )
    statements: list[str] = []
    rollback_events: list[bool] = []

    def observe(conn: Any, cursor: Any, statement: str, params: Any, ctx: Any, many: Any) -> None:
        statements.append(statement)

    def observe_rollback(connection: Any) -> None:
        del connection
        rollback_events.append(True)

    sa.event.listen(engine, "before_cursor_execute", observe)
    sa.event.listen(engine, "rollback", observe_rollback)
    try:
        yield Runtime(
            engine,
            factory,
            clock,
            keys,
            context,
            authority,
            reader,
            tokens,
            tmp_path,
            statements,
            rollback_events,
        )
    finally:
        sa.event.remove(engine, "before_cursor_execute", observe)
        sa.event.remove(engine, "rollback", observe_rollback)
        await factory.aclose()


def _command(rt: Runtime, backup_id: UUID) -> Any:
    command = backup_support._create_command(rt.tmp_path, backup_id, "owner-recovery-v1")
    return replace(command, household_id=rt.household)


def _manifest(index: int = 1, *, size: int = 128, chunks: int = 1) -> BackupManifest:
    return BackupManifest(
        archive_id=f"{index:032x}",
        plaintext_sha256=f"{index + 100:064x}",
        manifest_sha256=f"{index + 200:064x}",
        chunk_count=chunks,
        total_plaintext_bytes=size,
    )


async def _complete(
    rt: Runtime,
    backup_id: UUID,
    *,
    index: int = 1,
    size: int = 128,
    chunks: int = 1,
    label: str = "backup-Cafe_2026.09.20",
) -> tuple[SqlManagedBackupCatalog, Any, BackupManifest]:
    store = SqlManagedBackupCatalog(rt.factory, clock=rt.clock.now)
    command = _command(rt, backup_id)
    manifest = _manifest(index, size=size, chunks=chunks)
    await store.begin_create(command)
    await store.complete_create(
        command,
        manifest=manifest,
        path=command.destination,
        confirmation_label=label,
    )
    return store, command, manifest


def _backup_selects(rt: Runtime) -> list[str]:
    return [
        statement
        for statement in rt.statements
        if "FROM managed_backups WHERE household_id" in statement
    ]


def _insert_complete(
    rt: Runtime,
    backup_id: UUID,
    *,
    household_id: UUID | None = None,
    created_at: Any = auth._NOW,
    label: str = "backup-Cafe_2026.09.20",
    manifest: BackupManifest | None = None,
) -> None:
    manifest = _manifest(1) if manifest is None else manifest
    payload = json.dumps(
        {
            "archive_id": manifest.archive_id,
            "chunk_count": manifest.chunk_count,
            "manifest_sha256": manifest.manifest_sha256,
            "plaintext_sha256": manifest.plaintext_sha256,
            "total_plaintext_bytes": manifest.total_plaintext_bytes,
        },
        separators=(",", ":"),
        sort_keys=True,
    )
    with rt.engine.begin() as tx:
        tx.exec_driver_sql(
            "INSERT INTO managed_backups "
            "(backup_id,household_id,proposal_id,create_idempotency_key,recipient_key_id,path,"
            "confirmation_label,manifest_json,manifest_sha256,archive_id,state,integrity_state,"
            "created_at,completed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(backup_id),
                str(household_id or rt.household),
                str(uuid4()),
                str(uuid4()),
                "owner-recovery-v1",
                "/synthetic/not-read.ttbk",
                label,
                payload,
                manifest.manifest_sha256,
                manifest.archive_id,
                "available",
                "not_verified",
                utc_storage(created_at),
                utc_storage(created_at + timedelta(seconds=1)),
            ),
        )


async def test_owner_backup_reader_feature_exists() -> None:
    assert (
        importlib.util.find_spec("tuntun_core.adapters.sqlcipher.owner_backup_snapshots")
        is not None
    )
    assert importlib.util.find_spec("tuntun_core.adapters.sqlcipher.owner_backup_views") is not None


async def test_real_writer_states_are_truthfully_projected(runtime: Runtime) -> None:
    rt = runtime
    creating = UUID(int=1)
    incomplete_failed = UUID(int=2)
    available = UUID(int=3)
    verified = UUID(int=4)
    running = UUID(int=5)
    restored = UUID(int=6)

    await SqlManagedBackupCatalog(rt.factory, clock=rt.clock.now).begin_create(
        _command(rt, creating)
    )
    failed_store = SqlManagedBackupCatalog(rt.factory, clock=rt.clock.now)
    await failed_store.begin_create(_command(rt, incomplete_failed))
    await failed_store.mark_failed(incomplete_failed, "synthetic")
    await _complete(rt, available, index=3)
    verified_store, _, verified_manifest = await _complete(
        rt, verified, index=4, size=(16 << 20) + 1, chunks=5
    )
    await verified_store.mark_verified(verified, manifest_sha256=verified_manifest.manifest_sha256)
    running_store, _, _ = await _complete(rt, running, index=5, size=(128 << 20) + 1, chunks=33)
    await running_store.mark_restore_running(running, restore_id=uuid4())
    restored_store, _, restored_manifest = await _complete(rt, restored, index=6)
    await restored_store.mark_verified(restored, manifest_sha256=restored_manifest.manifest_sha256)
    restore_id = uuid4()
    await restored_store.mark_restore_running(restored, restore_id=restore_id)
    await restored_store.mark_restored(restored, restore_id=restore_id)

    rt.statements.clear()
    result = await rt.reader.backups(rt.context, BackupFilter())
    by_id = {rt.tokens.open_handle(rt.context, item.backup_handle): item for item in result.items}

    assert set(by_id) == {creating, incomplete_failed, available, verified, running, restored}
    assert by_id[creating].model_dump() | {} == {
        "backup_handle": by_id[creating].backup_handle,
        "confirmation_label": None,
        "state": "creating",
        "created_at": auth._NOW,
        "completed_at": None,
        "expires_at": None,
        "size_band": None,
        "chunk_count_band": None,
        "integrity_state": "unavailable",
        "manifest_hash_hex": None,
    }
    assert by_id[incomplete_failed].confirmation_label is None
    assert by_id[incomplete_failed].integrity_state == "failed"
    assert by_id[available].size_band == "small"
    assert by_id[available].chunk_count_band == "single"
    assert by_id[verified].size_band == "medium"
    assert by_id[verified].chunk_count_band == "few"
    assert by_id[verified].manifest_hash_hex == verified_manifest.manifest_sha256
    assert by_id[running].state == "restore_running"
    assert by_id[running].integrity_state == "not_verified"
    assert by_id[running].size_band == "large"
    assert by_id[running].chunk_count_band == "many"
    assert by_id[restored].state == "restored"
    assert by_id[restored].integrity_state == "verified"
    assert result.next_cursor is None

    statements = _backup_selects(rt)
    assert len(statements) == 1
    compact = " ".join(statements[0].split())
    assert compact.startswith(
        "SELECT backup_id,confirmation_label,state,integrity_state,created_at,"
        "completed_at,manifest_json,manifest_sha256,archive_id FROM managed_backups "
        "WHERE household_id=?"
    )
    assert "ORDER BY created_at DESC,backup_id DESC LIMIT 101" in compact
    for forbidden in ("path", "recipient", "verified_at", "restore_run_id", "SELECT *"):
        assert forbidden not in compact


async def test_unrelated_household_malformed_metadata_is_not_parsed(runtime: Runtime) -> None:
    _insert_complete(runtime, UUID(int=10))
    _insert_complete(runtime, UUID(int=11), household_id=uuid4())
    with runtime.engine.begin() as tx:
        tx.exec_driver_sql(
            "UPDATE managed_backups SET manifest_json='not-json' WHERE backup_id=?",
            (str(UUID(int=11)),),
        )

    page = await runtime.reader.backups(runtime.context, BackupFilter())

    assert [
        runtime.tokens.open_handle(runtime.context, item.backup_handle) for item in page.items
    ] == [UUID(int=10)]


async def test_exact_post_deletion_label_is_preserved(runtime: Runtime) -> None:
    label = "post-deletion-0123456789ab-cdef01234567"
    _insert_complete(runtime, UUID(int=12), label=label)

    page = await runtime.reader.backups(runtime.context, BackupFilter())

    assert len(page.items) == 1
    assert page.items[0].confirmation_label == label


@pytest.mark.parametrize(
    "mutation,value",
    (
        (
            "manifest_json",
            '{"archive_id":"00000000000000000000000000000001",'
            '"archive_id":"00000000000000000000000000000001",'
            f'"chunk_count":1,"manifest_sha256":"{201:064x}",'
            f'"plaintext_sha256":"{101:064x}",'
            '"total_plaintext_bytes":128}',
        ),
        (
            "manifest_json",
            '{"archive_id":"00000000000000000000000000000001",'
            f'"chunk_count":1,"manifest_sha256":"{201:064x}",'
            f'"plaintext_sha256":"{101:064x}",'
            '"total_plaintext_bytes":128,"extra":0}',
        ),
        ("manifest_json", '{"nested":{}}'),
        ("manifest_json", "x" * 65_537),
        ("manifest_json", '{"archive_id":"00000000000000000000000000000001"}'),
        ("manifest_sha256", "f" * 64),
        ("archive_id", "f" * 32),
        ("archive_id", "0" * 31 + "G"),
        ("archive_id", "00000000-0000-0000-0000-000000000001"),
        ("confirmation_label", "backup-bad label"),
        ("backup_id", "00000000-0000-0000-0000-00000000000A"),
        ("created_at", "2026-02-31T12:00:00.000000Z"),
    ),
)
async def test_malformed_source_is_content_free_unavailable(
    runtime: Runtime, mutation: str, value: object
) -> None:
    backup_id = UUID(int=20)
    _insert_complete(runtime, backup_id)
    with runtime.engine.begin() as tx:
        tx.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
        tx.exec_driver_sql(
            f"UPDATE managed_backups SET {mutation}=? WHERE backup_id=?",
            (value, str(backup_id)),
        )

    before_rollbacks = len(runtime.rollback_events)
    with pytest.raises(PermissionError, match="^owner_backup_unavailable$"):
        await runtime.reader.backups(runtime.context, BackupFilter())
    assert len(runtime.rollback_events) == before_rollbacks + 1


@pytest.mark.parametrize(
    "field,value",
    (
        ("total_plaintext_bytes", True),
        ("total_plaintext_bytes", 0),
        ("total_plaintext_bytes", (512 << 20) + 1),
        ("chunk_count", True),
        ("chunk_count", 0),
        ("chunk_count", 129),
        ("chunk_count", 2),
        ("plaintext_sha256", "A" * 64),
    ),
)
async def test_manifest_scalar_and_chunk_coherence_is_strict(
    runtime: Runtime, field: str, value: object
) -> None:
    backup_id = UUID(int=30)
    _insert_complete(runtime, backup_id)
    with runtime.engine.begin() as tx:
        raw = tx.exec_driver_sql(
            "SELECT manifest_json FROM managed_backups WHERE backup_id=?", (str(backup_id),)
        ).scalar_one()
        payload = json.loads(raw)
        payload[field] = value
        tx.exec_driver_sql(
            "UPDATE managed_backups SET manifest_json=? WHERE backup_id=?",
            (json.dumps(payload, separators=(",", ":"), sort_keys=True), str(backup_id)),
        )

    before_rollbacks = len(runtime.rollback_events)
    with pytest.raises(PermissionError, match="^owner_backup_unavailable$"):
        await runtime.reader.backups(runtime.context, BackupFilter())
    assert len(runtime.rollback_events) == before_rollbacks + 1


@pytest.mark.parametrize(
    "assignments",
    (
        "manifest_json=NULL",
        "manifest_sha256=NULL",
        "archive_id=NULL",
        "confirmation_label=NULL",
        "completed_at=NULL",
        "state='creating'",
        "state='verified',integrity_state='not_verified'",
        "state='available',integrity_state='verified'",
    ),
)
async def test_null_and_lifecycle_coherence_is_strict(runtime: Runtime, assignments: str) -> None:
    backup_id = UUID(int=40)
    _insert_complete(runtime, backup_id)
    with runtime.engine.begin() as tx:
        tx.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
        tx.exec_driver_sql(
            f"UPDATE managed_backups SET {assignments} WHERE backup_id=?", (str(backup_id),)
        )

    before_rollbacks = len(runtime.rollback_events)
    with pytest.raises(PermissionError, match="^owner_backup_unavailable$"):
        await runtime.reader.backups(runtime.context, BackupFilter())
    assert len(runtime.rollback_events) == before_rollbacks + 1


async def test_tied_timestamp_page_traversal_has_no_duplicates_and_terminal_null(
    runtime: Runtime,
) -> None:
    for index in range(1, 102):
        _insert_complete(runtime, UUID(int=index), manifest=_manifest(index))

    first = await runtime.reader.backups(runtime.context, BackupFilter())
    assert first.next_cursor is not None
    second = await runtime.reader.backups(runtime.context, BackupFilter(cursor=first.next_cursor))

    assert len(first.items) == 100
    assert len(second.items) == 1
    assert second.next_cursor is None
    first_ids = [
        runtime.tokens.open_handle(runtime.context, item.backup_handle) for item in first.items
    ]
    second_ids = [
        runtime.tokens.open_handle(runtime.context, item.backup_handle) for item in second.items
    ]
    assert first_ids == [UUID(int=index) for index in range(101, 1, -1)]
    assert second_ids == [UUID(int=1)]


async def test_malformed_lookahead_row_fails_the_whole_page(runtime: Runtime) -> None:
    for index in range(1, 102):
        _insert_complete(runtime, UUID(int=index), manifest=_manifest(index))
    with runtime.engine.begin() as tx:
        tx.exec_driver_sql(
            "UPDATE managed_backups SET manifest_json='{}' WHERE backup_id=?",
            (str(UUID(int=1)),),
        )

    before_rollbacks = len(runtime.rollback_events)
    with pytest.raises(PermissionError, match="^owner_backup_unavailable$"):
        await runtime.reader.backups(runtime.context, BackupFilter())
    assert len(runtime.rollback_events) == before_rollbacks + 1


@pytest.mark.parametrize("mutation", ("owner_epoch", "session_epoch", "revoked"))
async def test_current_authority_denial_happens_before_backup_select(
    runtime: Runtime, mutation: str
) -> None:
    _insert_complete(runtime, UUID(int=50))
    statements = {
        "owner_epoch": (
            "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
            (str(runtime.household),),
        ),
        "session_epoch": (
            "UPDATE admin_sessions SET session_version=2 WHERE id=?",
            (str(runtime.context.principal.admin_session_id),),
        ),
        "revoked": (
            "UPDATE admin_sessions SET revoked_at=? WHERE id=?",
            (utc_storage(auth._NOW), str(runtime.context.principal.admin_session_id)),
        ),
    }
    with runtime.engine.begin() as tx:
        statement, parameters = statements[mutation]
        tx.exec_driver_sql(statement, parameters)
    runtime.statements.clear()

    before_rollbacks = len(runtime.rollback_events)
    with pytest.raises(PermissionError):
        await runtime.reader.backups(runtime.context, BackupFilter())

    assert len(runtime.rollback_events) == before_rollbacks + 1
    assert _backup_selects(runtime) == []


async def test_filter_context_and_composition_require_exact_types(runtime: Runtime) -> None:
    with pytest.raises(TypeError):
        await runtime.reader.backups(runtime.context, object())
    with pytest.raises(TypeError):
        await runtime.reader.backups(object(), BackupFilter())
    with pytest.raises(TypeError):
        SqlOwnerBackupReader(
            household_id=str(runtime.household),
            async_uow_factory=runtime.factory,
            clock=runtime.clock,
            keys=runtime.keys,
            authority=runtime.authority,
        )
