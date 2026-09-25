from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path
from threading import get_ident
from uuid import uuid4

import pytest
from sqlalchemy import Engine
from tuntun_core.adapters.sqlcipher import connection as connection_module
from tuntun_core.adapters.sqlcipher import native_terminal, restore_ownership
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.connection import (
    QualifiedSQLCipherConnection,
    open_sqlcipher,
)
from tuntun_core.adapters.sqlcipher.migrations import upgrade_encrypted
from tuntun_core.adapters.sqlcipher.probe import probe_storage
from tuntun_core.cli.commands import storage_probe as storage_commands
from tuntun_core.cli.main import app
from tuntun_core.deploy.lifecycle import ReleaseLayout
from tuntun_core.deploy.ownership_store import OwnershipStore
from tuntun_core.services.data_lifecycle.restore_reconciliation import (
    restore_requires_reconciliation,
)
from typer.testing import CliRunner

KEY = bytes(range(32))


@dataclass(frozen=True, slots=True)
class _RealRestore:
    layout: ReleaseLayout
    backup: Path


def _write_probe(path: Path, value: str) -> None:
    database = open_sqlcipher(path, KEY)
    try:
        database.execute("CREATE TABLE direct_restore_probe(value TEXT NOT NULL)")
        database.execute("INSERT INTO direct_restore_probe(value) VALUES (?)", (value,))
    finally:
        database.close()


def _read_database(path: Path) -> tuple[str, str, str | None]:
    database = open_sqlcipher(path, KEY)
    try:
        probe = str(database.execute("SELECT value FROM direct_restore_probe").fetchone()[0])
        state, closure_id = database.execute(
            "SELECT state,closure_id FROM installation_ownership WHERE singleton=1"
        ).fetchone()
        return probe, str(state), None if closure_id is None else str(closure_id)
    finally:
        database.close()


def _restore_temps(target: Path, suffix: str) -> list[Path]:
    return list(target.parent.glob(f".{target.name}.*.{suffix}"))


def _finish_retained_publisher(holder: restore_ownership.PublisherLease) -> None:
    invocation = holder.invocation
    assert invocation is not None
    original = invocation.pending
    assert original is not None
    factory = holder.factory

    async def finish_on_creator() -> None:
        loop = asyncio.get_running_loop()

        def close_original() -> None:
            assert get_ident() == invocation.worker
            original.close_once()

        await loop.run_in_executor(factory._executor, close_original)
        assert original.complete
        await loop.run_in_executor(factory._executor, factory._engine.dispose)

    asyncio.run(finish_on_creator())
    factory._executor.shutdown(wait=True, cancel_futures=False)
    holder.context.__exit__(None, None, None)
    assert factory._publisher_quarantine is invocation
    assert holder in restore_ownership._PUBLISHER_LEASES


@pytest.fixture
def real_restore(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> _RealRestore:
    layout = ReleaseLayout.for_home(tmp_path.resolve() / "account")
    layout.ensure_owner_only_roots()
    backup = tmp_path.resolve() / "verified-source.db"
    upgrade_encrypted(backup, KEY, backup=None)
    _write_probe(backup, "restored")
    upgrade_encrypted(layout.database, KEY, backup=None)
    _write_probe(layout.database, "prior")
    monkeypatch.setattr(storage_commands, "layout", lambda: layout)
    monkeypatch.setattr(storage_commands, "_read_lifecycle_database_key", lambda: KEY)
    return _RealRestore(layout, backup)


def test_storage_restore_cli_fences_projects_and_finishes_local_scope(
    real_restore: _RealRestore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    factories: list[AsyncUnitOfWorkFactory] = []
    before = len(restore_ownership._PUBLISHER_LEASES)
    real_factory_close = AsyncUnitOfWorkFactory.aclose
    real_engine_dispose = Engine.dispose

    async def observe_factory_close(factory: AsyncUnitOfWorkFactory) -> None:
        active = [
            holder
            for holder in restore_ownership._PUBLISHER_LEASES[before:]
            if holder.factory is factory
        ]
        assert len(active) == 1
        with (
            pytest.raises(PermissionError, match="ownership_busy"),
            OwnershipStore(real_restore.layout.database).locked(),
        ):
            raise AssertionError("direct finish_scope lost ownership lease")
        events.append("factory:close")
        factories.append(factory)
        await real_factory_close(factory)

    def observe_engine_dispose(engine: Engine, close: bool = True) -> None:
        assert factories and engine is factories[-1]._engine
        events.append("engine:dispose")
        real_engine_dispose(engine, close=close)

    monkeypatch.setattr(AsyncUnitOfWorkFactory, "aclose", observe_factory_close)
    monkeypatch.setattr(Engine, "dispose", observe_engine_dispose)
    result = CliRunner().invoke(
        app,
        ["storage", "restore", "--backup", str(real_restore.backup), "--json"],
    )

    assert result.exit_code == 0, result.output
    assert events == ["factory:close", "engine:dispose"]
    assert len(factories) == 1 and factories[0]._closed
    assert len(restore_ownership._PUBLISHER_LEASES) == before
    with OwnershipStore(real_restore.layout.database).locked() as ownership:
        fence = ownership.require_fenced()
    assert fence.reason == "restore"
    assert _read_database(real_restore.layout.database) == (
        "restored",
        "closed_restore",
        fence.first_operation_id,
    )
    assert _read_database(real_restore.backup) == ("restored", "unavailable", None)


def test_storage_restore_projection_failure_keeps_published_data_and_fence(
    real_restore: _RealRestore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    failure = RuntimeError("synthetic direct projection failure")
    before = len(restore_ownership._PUBLISHER_LEASES)

    def fail_projection(tx: object, *, fence: object) -> bool:
        del tx, fence
        raise failure

    monkeypatch.setattr(
        restore_ownership,
        "project_restore_closure_in_tx",
        fail_projection,
    )
    result = CliRunner().invoke(
        app,
        ["storage", "restore", "--backup", str(real_restore.backup), "--json"],
    )

    assert result.exit_code == 70, result.output
    assert "synthetic direct projection failure" in result.output
    assert restore_requires_reconciliation(failure)
    assert len(restore_ownership._PUBLISHER_LEASES) == before
    assert connection_module._registry_snapshot(real_restore.layout.database) is None
    with OwnershipStore(real_restore.layout.database).locked() as ownership:
        ownership.require_fenced()
    assert _read_database(real_restore.layout.database) == ("restored", "unavailable", None)
    assert _restore_temps(real_restore.layout.database, "restore.tmp") == []
    assert _restore_temps(real_restore.layout.database, "rollback") == []


@pytest.mark.parametrize("failure_point", ["source", "staging"])
def test_storage_restore_probe_close_pending_suppresses_destructive_cleanup(
    real_restore: _RealRestore,
    monkeypatch: pytest.MonkeyPatch,
    failure_point: str,
) -> None:
    target = real_restore.layout.database
    prior_bytes = target.read_bytes()
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    failure = RuntimeError(f"synthetic direct {failure_point} probe close failure")
    attempts: list[QualifiedSQLCipherConnection] = []
    captured: list[QualifiedSQLCipherConnection] = []
    before = len(restore_ownership._PUBLISHER_LEASES)

    def selected(native: QualifiedSQLCipherConnection) -> bool:
        guard = native._path_guard
        if guard is None:
            return False
        if failure_point == "source":
            return guard.path == real_restore.backup
        return (
            guard.path.parent == target.parent
            and guard.path.name.startswith(f".{target.name}.")
            and guard.path.name.endswith(".restore.tmp")
        )

    def fail_selected(native: QualifiedSQLCipherConnection) -> None:
        if selected(native):
            if not captured:
                captured.append(native)
            assert captured[0] is native
            attempts.append(native)
            raise failure
        real_close(native)

    monkeypatch.setattr(
        QualifiedSQLCipherConnection,
        "_close_sqlcipher_base",
        fail_selected,
    )
    try:
        result = CliRunner().invoke(
            app,
            ["storage", "restore", "--backup", str(real_restore.backup), "--json"],
        )
        retained = restore_ownership._PUBLISHER_LEASES[before:]
        assert result.exit_code == 70, result.output
        assert str(failure) in result.output
        assert len(retained) == 1
        holder = retained[0]
        invocation = holder.invocation
        assert invocation is not None and invocation.pending is invocation.original
        assert invocation.pending is not None
        assert invocation.pending.native is captured[0]
        assert invocation.pending.guard is not None
        assert invocation.pending.thread == invocation.worker
        assert len(attempts) == 3 and all(item is captured[0] for item in attempts)
        assert holder.reconciliation.terminal_quarantined
        assert holder.factory._publisher_quarantine is invocation
        assert not holder.factory._closed
        assert holder.ownership.require_fenced().reason == "restore"
        assert restore_requires_reconciliation(failure)
        assert target.read_bytes() == prior_bytes
        staging = _restore_temps(target, "restore.tmp")
        if failure_point == "source":
            assert staging == []
        else:
            assert staging == [invocation.pending.guard.path]
        assert _restore_temps(target, "rollback") == []
    finally:
        monkeypatch.setattr(
            QualifiedSQLCipherConnection,
            "_close_sqlcipher_base",
            real_close,
        )
        for holder in restore_ownership._PUBLISHER_LEASES[before:]:
            _finish_retained_publisher(holder)


def test_standalone_probe_retains_failed_original_and_cleans_on_creator_thread(
    real_restore: _RealRestore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    failure = RuntimeError("synthetic standalone probe close failure")
    attempts: list[QualifiedSQLCipherConnection] = []
    before = len(native_terminal._unscoped_originals)

    def fail_backup(native: QualifiedSQLCipherConnection) -> None:
        guard = native._path_guard
        if guard is not None and guard.path == real_restore.backup:
            attempts.append(native)
            raise failure
        real_close(native)

    monkeypatch.setattr(
        QualifiedSQLCipherConnection,
        "_close_sqlcipher_base",
        fail_backup,
    )
    original: native_terminal.NativeTerminal | None = None
    try:
        with pytest.raises(RuntimeError) as caught:
            probe_storage(real_restore.backup, KEY)
        assert caught.value is failure
        retained = native_terminal._unscoped_originals[before:]
        assert len(retained) == 1
        original = retained[0]
        assert original.thread == get_ident()
        assert len(attempts) == 3
        assert original.native is attempts[0]
        assert all(item is attempts[0] for item in attempts)
        assert not original.complete
    finally:
        monkeypatch.setattr(
            QualifiedSQLCipherConnection,
            "_close_sqlcipher_base",
            real_close,
        )
        retained = native_terminal._unscoped_originals[before:]
        if retained:
            # Recover the exact fixture-owned original even if an assertion
            # failed before the local `original` assignment above.
            for terminal in retained:
                assert terminal.thread == get_ident()
                terminal.close_once()
        elif attempts:
            # Baseline-only failure cleanup: this synchronous fixture observed
            # the original on the current creator thread before any retention.
            attempts[0].close()
    assert original is not None and original.complete
    assert original in native_terminal._unscoped_originals
    assert connection_module._registry_snapshot(real_restore.backup) is None


def test_direct_scope_cleanup_preserves_factory_error_before_engine_error(
    real_restore: _RealRestore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    factory_error = RuntimeError("synthetic direct factory cleanup failure")
    engine_error = RuntimeError("synthetic direct engine cleanup failure")
    factories: list[AsyncUnitOfWorkFactory] = []
    events: list[str] = []
    before = len(restore_ownership._PUBLISHER_LEASES)
    real_factory_close = AsyncUnitOfWorkFactory.aclose
    real_engine_dispose = Engine.dispose

    async def fail_after_factory_close(factory: AsyncUnitOfWorkFactory) -> None:
        await real_factory_close(factory)
        factories.append(factory)
        events.append("factory:close")
        raise factory_error

    def fail_after_engine_dispose(engine: Engine, close: bool = True) -> None:
        real_engine_dispose(engine, close=close)
        if factories and engine is factories[-1]._engine:
            events.append("engine:dispose")
            raise engine_error

    monkeypatch.setattr(AsyncUnitOfWorkFactory, "aclose", fail_after_factory_close)
    monkeypatch.setattr(Engine, "dispose", fail_after_engine_dispose)
    operation_id = uuid4()
    with pytest.raises(RuntimeError) as caught:
        restore_ownership.restore_with_sql_closure(
            database=real_restore.layout.database,
            key=KEY,
            operation_id=operation_id,
            publish=lambda: storage_commands._restore_verified_sqlcipher_backup_locked(
                real_restore.backup,
                real_restore.layout.database,
                KEY,
            ),
        )

    assert caught.value is factory_error
    assert events == ["factory:close", "engine:dispose"]
    assert "additional restore terminal cleanup failure" in " ".join(
        getattr(factory_error, "__notes__", ())
    )
    assert restore_requires_reconciliation(factory_error)
    assert len(factories) == 1 and factories[0]._closed
    assert len(restore_ownership._PUBLISHER_LEASES) == before
    with OwnershipStore(real_restore.layout.database).locked() as ownership:
        fence = ownership.require_fenced()
    assert fence.first_operation_id == str(operation_id)
    assert _read_database(real_restore.layout.database) == (
        "restored",
        "closed_restore",
        str(operation_id),
    )


def test_direct_factory_constructor_failure_disposes_engine_and_preserves_first_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database = tmp_path.resolve() / "unused.db"
    factory_error = RuntimeError("synthetic direct factory constructor failure")
    engine_error = RuntimeError("synthetic constructor engine disposal failure")
    events: list[str] = []
    before = len(restore_ownership._PUBLISHER_LEASES)

    class _Engine:
        def dispose(self) -> None:
            events.append("engine:dispose")
            raise engine_error

    engine = _Engine()

    def create_engine(path: Path, key: bytes) -> _Engine:
        assert path == database and key == KEY
        return engine

    def create_factory(value: object) -> None:
        assert value is engine
        events.append("factory:construct")
        raise factory_error

    monkeypatch.setattr(restore_ownership, "create_sqlcipher_engine", create_engine)
    monkeypatch.setattr(restore_ownership, "AsyncUnitOfWorkFactory", create_factory)
    with pytest.raises(RuntimeError) as caught:
        restore_ownership.restore_with_sql_closure(
            database=database,
            key=KEY,
            operation_id=uuid4(),
            publish=lambda: pytest.fail("publication ran after factory construction failure"),
        )

    assert caught.value is factory_error
    assert events == ["factory:construct", "engine:dispose"]
    assert "additional restore terminal cleanup failure" in " ".join(
        getattr(factory_error, "__notes__", ())
    )
    assert not restore_requires_reconciliation(factory_error)
    assert len(restore_ownership._PUBLISHER_LEASES) == before
    assert not (database.parent / "ownership-continuity").exists()


@pytest.mark.asyncio
async def test_direct_restore_boundary_rejects_an_existing_event_loop(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def forbidden_engine(path: Path, key: bytes) -> None:
        del path, key
        raise AssertionError("engine created inside caller event loop")

    monkeypatch.setattr(restore_ownership, "create_sqlcipher_engine", forbidden_engine)
    with pytest.raises(RuntimeError, match="cannot run inside an event loop"):
        restore_ownership.restore_with_sql_closure(
            database=tmp_path.resolve() / "unused.db",
            key=KEY,
            operation_id=uuid4(),
            publish=lambda: pytest.fail("publication ran inside caller event loop"),
        )
