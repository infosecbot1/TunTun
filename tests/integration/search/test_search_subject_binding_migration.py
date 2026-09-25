from __future__ import annotations

import asyncio
import os
import sys
import tomllib
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Engine
from sqlalchemy.exc import IntegrityError
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.bootstrap.lifecycle import CoreProcessLease
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.search.status_writes import _SearchStatusBridge
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
from tuntun_testing.fake_clock import FakeClock

_OLD = "0024_installation_ownership"
_NEW = "0025_search_operation_subject_binding"
_KEY = bytes(range(32))
_NOW = "2026-09-24T00:00:00.000000Z"
_HH, _OP, _TURN, _SESSION = (UUID(int=i).bytes for i in (11, 12, 13, 14))


@dataclass(eq=False)
class _Migration:
    path: Path
    lease: CoreProcessLease | None = None
    engine: Engine | None = None
    factory: AsyncUnitOfWorkFactory | None = None
    originals: list[AsyncUnitOfWork] = field(default_factory=list)
    shutdown: asyncio.Task[None] | None = None
    cleanup_errors: list[BaseException] = field(default_factory=list)


_MIGRATION_CUSTODY: list[_Migration] = []


def _require_terminal(original: AsyncUnitOfWork) -> None:
    if not (
        original.terminal_release_complete
        and original.transaction_outcome.exit_complete
        and original.transaction_outcome.state in {"committed", "rolled_back"}
    ):
        raise RuntimeError("migration_original_terminal_unproven")


async def _run(
    case: _Migration, action: Callable[[UnitOfWork], None], *, commit: bool = False
) -> None:
    if case.cleanup_errors:
        raise case.cleanup_errors[0]
    assert case.factory is not None
    assert case.lease is not None
    case.lease.require_held()
    original = case.factory()
    case.originals.append(original)  # Retain before __aenter__ or any other await.

    def invoke(tx: UnitOfWorkProtocol) -> None:
        if not isinstance(tx, UnitOfWork):
            raise TypeError("migration_original_sqlcipher_uow_required")
        action(tx)  # Discard even an accidentally returned cursor/evidence.

    try:
        async with original:
            await original.run_sync(invoke)
            if commit:
                await original.commit()
            else:
                await original.rollback()
    finally:
        primary = sys.exception()
        try:
            _require_terminal(original)
        except BaseException as cleanup:
            case.cleanup_errors.append(cleanup)
            if primary is None:
                raise
            # Retain the real failure as well as the unproven original.
            case.cleanup_errors.append(primary)
            with suppress(BaseException):
                BaseException.add_note(primary, "migration original cleanup unproven")
    assert original.transaction_outcome.state == ("committed" if commit else "rolled_back")


async def _migrate(case: _Migration, revision: str, *, downgrade: bool = False) -> None:
    def migrate(tx: UnitOfWork) -> None:
        assert tx.connection is not None and tx.active
        config = Config("apps/core/alembic.ini")
        config.attributes["sqlcipher_path"] = case.path
        config.attributes["sqlcipher_key"] = _KEY
        config.attributes["sqlalchemy_connection"] = tx.connection
        try:
            if downgrade:
                command.downgrade(config, revision)
            else:
                command.upgrade(config, revision)
        finally:
            del config.attributes["sqlalchemy_connection"]

    await _run(case, migrate, commit=True)


@asynccontextmanager
async def _migration_at(tmp_path: Path) -> AsyncIterator[_Migration]:
    private = Path(os.path.realpath(tmp_path)) / "durable-migration"
    private.mkdir(mode=0o700)
    case = _Migration(private / "state.db")
    _MIGRATION_CUSTODY.append(case)
    try:
        case.lease = CoreProcessLease.acquire(private / "core-process.lock")
        case.engine = create_sqlcipher_engine(case.path, _KEY)
        case.factory = AsyncUnitOfWorkFactory(case.engine)
        await _migrate(case, _OLD)
        yield case
    finally:
        primary = sys.exception()
        try:
            if case.cleanup_errors:
                raise case.cleanup_errors[0]
            for original in case.originals:
                _require_terminal(original)
            if case.factory is not None:
                coroutine = case.factory.aclose()
                try:
                    case.shutdown = asyncio.create_task(coroutine)
                except BaseException as error:
                    case.cleanup_errors.append(error)
                    with suppress(BaseException):
                        coroutine.close()
                    raise
                done, _ = await asyncio.wait({case.shutdown}, timeout=10)
                if case.shutdown not in done:
                    raise RuntimeError("migration_factory_shutdown_pending")
                case.shutdown.result()
                if (
                    case.factory.terminal_cleanup_quarantined
                    or case.factory._active_owner is not None
                    or case.factory._transaction_lock.locked()
                ):
                    raise RuntimeError("migration_factory_terminal_unproven")
            if case.engine is not None:
                case.engine.dispose()
            if case.lease is not None:
                case.lease.require_held()
                for candidate in (case.path, Path(f"{case.path}-wal"), Path(f"{case.path}-shm")):
                    candidate.unlink(missing_ok=True)
                case.lease.release_after_shutdown()
        except BaseException as cleanup:
            case.cleanup_errors.append(cleanup)
            if primary is None:
                raise
            with suppress(BaseException):
                BaseException.add_note(
                    primary, f"migration fixture cleanup: {type(cleanup).__name__}"
                )
        else:
            _MIGRATION_CUSTODY.remove(case)


@pytest_asyncio.fixture
async def migration(tmp_path: Path) -> AsyncIterator[_Migration]:
    async with _migration_at(tmp_path) as case:
        yield case


async def _rows(case: _Migration, sql: str) -> tuple[tuple[object, ...], ...]:
    rows: list[tuple[object, ...]] = []

    def read(tx: UnitOfWork) -> None:
        # Materialize only primitive cells; never retain the native result/row.
        rows.extend(tuple(row) for row in tx.exec_driver_sql(sql).fetchall())

    await _run(case, read)
    return tuple(rows)


async def _old_rows(case: _Migration) -> tuple[object, ...]:
    rows = []

    def read(tx: UnitOfWork) -> None:
        for name in (
            "search_status_household",
            "search_status_current",
            "search_status_route_index",
            "search_status_coverage",
            "installation_ownership",
        ):
            values = tuple(
                tuple(row) for row in tx.exec_driver_sql(f"SELECT * FROM {name} ORDER BY 1")
            )
            rows.append((name, values))

    await _run(case, read)
    return tuple(rows)


def _legacy_current(tx: UnitOfWork) -> None:
    # Schema-shape-only old projection; never authenticated guest authority.
    tx.exec_driver_sql("INSERT INTO search_status_household VALUES(?,1,?,1)", (_HH, _OP))
    tx.exec_driver_sql(
        "INSERT INTO search_status_current "
        "(household_id,operation_id,admission_sequence,turn_id,context_session_id,"
        "revision,phase,validation_entered,cleanup_complete,admitted_at,transitioned_at) "
        "VALUES(?,?,1,?,?,0,'starting',0,0,?,?)",
        (_HH, _OP, _TURN, _SESSION, _NOW, _NOW),
    )
    tx.exec_driver_sql(
        "UPDATE search_status_coverage SET state='complete',installed_route_count=0,"
        "installed_receipt_count=0"
    )


def _row(**changes):
    values = dict(
        operation_id=_OP,
        household_id=_HH,
        admission_sequence=1,
        turn_id=_TURN,
        binding_kind="guest",
        subject_id=None,
        subject_authority_generation=None,
        profile_class="guest",
        process_epoch=uuid4().bytes,
        admitted_at=_NOW,
        integrity_key_id="schema-only-key-v1",
        integrity_hmac=b"x" * 32,
    )
    values.update(changes)
    return values


def _insert(tx: UnitOfWork, values) -> None:
    # Fixed digest probes schema only; it is NOT authentication evidence.
    tx.exec_driver_sql(
        "INSERT INTO search_operation_subject_bindings ("
        + ",".join(values)
        + ") VALUES("
        + ",".join("?" for _ in values)
        + ")",
        tuple(values.values()),
    )


@pytest.mark.asyncio
async def test_upgrade_preserves_old_rows_foreign_keys_and_all_old_triggers(migration):
    await _run(migration, _legacy_current, commit=True)
    before = await _old_rows(migration)
    triggers = dict(
        await _rows(migration, "SELECT name,sql FROM sqlite_master WHERE type='trigger'")
    )
    await _migrate(migration, _NEW)
    assert await _old_rows(migration) == before
    assert await _rows(migration, "SELECT * FROM search_operation_subject_bindings") == ()
    after = dict(await _rows(migration, "SELECT name,sql FROM sqlite_master WHERE type='trigger'"))
    assert all(after[name] == sql for name, sql in triggers.items())
    assert await _rows(migration, "PRAGMA foreign_key_check") == ()
    foreign = {
        (r[2], r[3], r[4], r[6])
        for r in await _rows(
            migration, "PRAGMA foreign_key_list(search_operation_subject_bindings)"
        )
    }
    assert foreign == {
        ("subjects", "subject_id", "id", "RESTRICT"),
        ("search_status_household", "household_id", "household_id", "RESTRICT"),
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "changes",
    [
        {"operation_id": b"short"},
        {"turn_id": b"\x00" * 16},
        {"process_epoch": b"\x00" * 16},
        {"admission_sequence": 0},
        {"admission_sequence": b"1"},
        {"binding_kind": "unknown"},
        {"binding_kind": "verified"},
        {"subject_authority_generation": 1},
        {"profile_class": "adult"},
        {"integrity_key_id": "short"},
        {"integrity_hmac": b"short"},
        {"admitted_at": "not-a-time"},
    ],
)
async def test_binding_schema_rejects_invalid_stored_shape_and_null_groups(migration, changes):
    await _run(migration, _legacy_current, commit=True)
    await _migrate(migration, _NEW)

    def insert_invalid(tx: UnitOfWork) -> None:
        _insert(tx, _row(**changes))

    # SQLAlchemy wraps the genuine SQLCipher integrity failure.
    with pytest.raises(IntegrityError):
        await _run(migration, insert_invalid, commit=True)
    assert not migration.cleanup_errors
    assert migration.originals[-1].transaction_outcome.state == "rolled_back"
    assert await _rows(migration, "SELECT COUNT(*) FROM search_operation_subject_bindings") == (
        (0,),
    )


@pytest.mark.asyncio
async def test_immutable_owned_row_unique_sequence_and_affinity_are_honest(migration):
    await _run(migration, _legacy_current, commit=True)
    await _migrate(migration, _NEW)

    def insert_affinity(tx: UnitOfWork) -> None:
        _insert(tx, _row(admission_sequence="1"))

    await _run(migration, insert_affinity, commit=True)
    assert await _rows(
        migration, "SELECT typeof(admission_sequence) FROM search_operation_subject_bindings"
    ) == (("integer",),)
    # SQLite canonicalizes bound text under INTEGER affinity; no input-type claim.
    for sql in (
        "UPDATE search_operation_subject_bindings SET integrity_hmac=integrity_hmac",
        "DELETE FROM search_operation_subject_bindings",
    ):

        def forbidden(tx: UnitOfWork, sql: str = sql) -> None:
            tx.exec_driver_sql(sql)

        with pytest.raises(IntegrityError):
            await _run(migration, forbidden, commit=True)
        assert not migration.cleanup_errors
        assert migration.originals[-1].transaction_outcome.state == "rolled_back"

    def duplicate_sequence(tx: UnitOfWork) -> None:
        _insert(tx, _row(operation_id=uuid4().bytes))

    with pytest.raises(IntegrityError):
        await _run(migration, duplicate_sequence, commit=True)
    assert not migration.cleanup_errors
    assert migration.originals[-1].transaction_outcome.state == "rolled_back"


@pytest.mark.asyncio
async def test_empty_downgrade_preserves_old_rows_but_binding_evidence_refuses(migration):
    await _run(migration, _legacy_current, commit=True)
    before = await _old_rows(migration)
    await _migrate(migration, _NEW)
    await _migrate(migration, _OLD, downgrade=True)
    assert await _old_rows(migration) == before
    await _migrate(migration, _NEW)

    def insert_shape_only(tx: UnitOfWork) -> None:
        _insert(tx, _row())

    await _run(migration, insert_shape_only, commit=True)
    bound = await _rows(migration, "SELECT * FROM search_operation_subject_bindings")
    with pytest.raises(RuntimeError, match="^search_operation_subject_downgrade_has_evidence$"):
        await _migrate(migration, _OLD, downgrade=True)
    assert not migration.cleanup_errors
    assert migration.originals[-1].transaction_outcome.state == "rolled_back"
    assert await _rows(migration, "SELECT version_num FROM alembic_version") == ((_NEW,),)
    assert await _old_rows(migration) == before
    assert await _rows(migration, "SELECT * FROM search_operation_subject_bindings") == bound


@pytest.mark.asyncio
async def test_upgrade_does_not_adopt_unresolved_legacy_preroute_projection(migration):
    await _run(migration, _legacy_current, commit=True)
    await _migrate(migration, _NEW)
    before = await _old_rows(migration)
    clock = FakeClock(datetime(2026, 9, 24, tzinfo=UTC))
    repository = SqlSearchStatusRepository(
        budget_evidence=BudgetEvidenceService(b"e" * 32, "legacy-denial-key", clock),
        clock=clock,
        status=_SearchStatusBridge(process_epoch=uuid4(), clock=clock)._worker_facet(),
    )

    def select_for_denial(tx: UnitOfWork) -> None:
        repository.select_in_uow(tx, household_id=UUID(bytes=_HH))

    # Read-only legacy denial: no start, fabricated capture, or process permission.
    with pytest.raises(PermissionError, match="^search_operation_subject_unavailable$"):
        await _run(migration, select_for_denial)
    assert not migration.cleanup_errors
    assert migration.originals[-1].transaction_outcome.state == "rolled_back"
    assert await _old_rows(migration) == before
    assert await _rows(migration, "SELECT * FROM search_operation_subject_bindings") == ()


def test_single_packaged_head_and_source_smoke_assertions():
    config = Config("apps/core/alembic.ini")
    assert ScriptDirectory.from_config(config).get_heads() == [_NEW]
    packaging = tomllib.loads(Path("apps/core/pyproject.toml").read_text())
    includes = packaging["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"]
    assert includes["migrations/versions/0025_search_operation_subject_binding.py"] == (
        "tuntun_core/_migration_assets/migrations/versions/0025_search_operation_subject_binding.py"
    )
    recipe = Path("Makefile").read_text().split("core-wheel-smoke:\n", 1)[1]
    recipe = recipe.split("\ncheck:", 1)[0]
    commands = [
        line
        for line in recipe.splitlines()
        if line.startswith("\tTUNTUN_CORE_WHEEL_DB=")
        and "migration_module.upgrade_encrypted(db_path, key, None)" in line
    ]
    assert len(commands) == 1
    smoke = commands[0]
    asset = (
        'assert (config_path.parent / "migrations" / "versions" / '
        '"0025_search_operation_subject_binding.py").is_file();'
    )
    empty = (
        'assert db.execute("SELECT COUNT(*) FROM search_operation_subject_bindings")'
        ".fetchone() == (0,);"
    )
    member = 'assert "search_operation_subject_bindings" in lifecycle_tables;'
    assert asset in smoke
    assert 'fetchall() == [("0025_search_operation_subject_binding",)];' in smoke
    assert smoke.index(asset) < smoke.index("migration_module.upgrade_encrypted(")
    assert smoke.index("db = open_sqlcipher(") < smoke.index(empty) < smoke.index("db.close()")
    assert smoke.index("lifecycle_tables = ") < smoke.index(member) < smoke.index("db.close()")
    assert (
        'if name.startswith("search_status_")} == {"search_status_coverage", '
        '"search_status_household", "search_status_current", "search_status_route_index"};'
    ) in smoke
