from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from tuntun_core.adapters.sqlcipher import connection as connection_module
from tuntun_core.adapters.sqlcipher import migrations
from tuntun_core.adapters.sqlcipher.connection import QualifiedSQLCipherConnection
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine

KEY = bytes(range(32))


class OpaqueMigrationError(RuntimeError):
    def add_note(self, note: str) -> None:
        raise AssertionError("cleanup must not invoke the primary's note hook")


@pytest.mark.parametrize("body_fails", [False, True])
def test_migration_never_acknowledges_or_removes_a_live_original(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body_fails: bool
) -> None:
    path = tmp_path.resolve() / "original.db"
    real_upgrade = migrations.command.upgrade
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    originals = []
    wrappers = []
    guards = []
    attempts = []
    primary = OpaqueMigrationError("synthetic migration failure")
    cause = ValueError("synthetic migration cause")
    cleanup = RuntimeError("synthetic original close failure")

    def upgrade(config: Config, revision: str) -> None:
        wrapper = config.attributes["sqlalchemy_connection"]
        native = wrapper.connection.driver_connection
        originals.append(native)
        wrappers.append(wrapper)
        guards.append(native._path_guard)
        real_upgrade(config, revision)
        if body_fails:
            raise primary from cause

    def close(native):
        if originals and native is originals[0]:
            attempts.append(native)
            raise cleanup
        real_close(native)

    monkeypatch.setattr(migrations.command, "upgrade", upgrade)
    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", close)
    try:
        with pytest.raises(RuntimeError) as caught:
            migrations.upgrade_encrypted(path, KEY, None)
        assert caught.value is (primary if body_fails else cleanup)
        if body_fails:
            assert caught.value.__cause__ is cause
        assert wrappers[0].closed  # NullPool swallowed the original native failure.
        assert originals[0]._path_guard is guards[0]
        assert not guards[0].reservation.released
        assert not guards[0]._closed
        assert path.exists(), "a live original must never lose its database pathname"
        value = path.stat()
        assert (value.st_dev, value.st_ino) == (
            guards[0].main_identity.device,
            guards[0].main_identity.inode,
        )
        state = connection_module._registry_snapshot(path)
        assert state is not None and state.failed_closes == 1
        assert attempts and all(item is originals[0] for item in attempts)
    finally:
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close)
        # Close only this fixture's exact original, including when RED exposed
        # premature file removal. Never open a replacement for cleanup evidence.
        for native in originals:
            if native._path_guard is not None:
                native.close()
    assert connection_module._registry_snapshot(path) is None


def test_migration_rejects_an_uncaptured_native_without_closing_unknown_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path.resolve() / "uncaptured.db"
    wrappers = []
    natives = []
    engines = []
    close_attempts = []
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base

    def preopened_engine(candidate: Path, key: bytes):
        engine = create_sqlcipher_engine(candidate, key)
        wrapper = engine.connect()
        engines.append(engine)
        wrappers.append(wrapper)
        natives.append(wrapper.connection.driver_connection)
        monkeypatch.setattr(engine, "connect", lambda: wrapper)
        return engine

    def close(native):
        if natives and native is natives[0]:
            close_attempts.append(native)
        real_close(native)

    monkeypatch.setattr(migrations, "create_sqlcipher_engine", preopened_engine)
    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", close)
    try:
        with pytest.raises(RuntimeError, match="original_qualified_capture_required"):
            migrations.upgrade_encrypted(path, KEY, None)
        assert close_attempts == []
        assert not wrappers[0].closed
        assert natives[0]._path_guard is not None
        assert path.exists()
    finally:
        # This fixture, unlike the migration, is the actual original opener.
        for wrapper in wrappers:
            wrapper.close()
        for native in natives:
            if native._path_guard is not None:
                native.close()
        for engine in engines:
            engine.dispose()
    assert connection_module._registry_snapshot(path) is None


def test_successful_migration_releases_its_exact_original(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path.resolve() / "released.db"
    real_upgrade = migrations.command.upgrade
    originals = []
    guards = []

    def upgrade(config: Config, revision: str) -> None:
        native = config.attributes["sqlalchemy_connection"].connection.driver_connection
        originals.append(native)
        guards.append(native._path_guard)
        real_upgrade(config, revision)

    monkeypatch.setattr(migrations.command, "upgrade", upgrade)
    migrations.upgrade_encrypted(path, KEY, None)
    assert path.exists()
    assert len(originals) == 1 and originals[0]._path_guard is None
    assert guards[0].reservation.released and guards[0]._registry_released
    assert guards[0]._closed
    assert connection_module._registry_snapshot(path) is None


def test_uncaptured_prebind_error_is_retained_without_outer_native_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path.resolve() / "prebind.db"
    real_bind = QualifiedSQLCipherConnection._bind_path_guard
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    natives = []
    guards = []
    attempts = []
    primary = RuntimeError("synthetic prebind failure")
    cleanup = RuntimeError("synthetic prebind close failure")

    def bind(native, guard):
        natives.append(native)
        guards.append(guard)
        raise primary

    def close(native):
        attempts.append(native)
        raise cleanup

    monkeypatch.setattr(QualifiedSQLCipherConnection, "_bind_path_guard", bind)
    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", close)
    try:
        with pytest.raises(connection_module.SQLCipherCleanupError) as caught:
            migrations.upgrade_encrypted(path, KEY, None)
        assert caught.value.initialization_error is primary
        assert caught.value.close_error is cleanup
        assert caught.value.__cause__ is cleanup
        assert caught.value.connection is natives[0]
        assert caught.value.guard is guards[0]
        assert natives[0]._path_guard is None
        # Only the opener knows this prebind native's creator. The migration
        # has no captured original worker and may not retry its close.
        assert attempts == [natives[0]]
        assert not guards[0].reservation.released and not guards[0]._closed
        assert path.exists()
    finally:
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_bind_path_guard", real_bind)
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close)
        # The fixture retained the exact original at its creation on this thread.
        for native in natives:
            native.close()
        for guard in guards:
            with connection_module._hold_open_lock():
                guard.rollback_connect_failure_locked()
    assert connection_module._registry_snapshot(path) is None
