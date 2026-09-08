from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command as alembic_command
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine

from tests.integration.data_lifecycle.test_delete_backup_no_resurrection import (
    _assert_wal_sentinel_absent,
)
from tests.integration.data_lifecycle.test_export_delete import (
    SQLCIPHER_KEY,
    _Clock,
    _lifecycle_config,
    _LifecycleDatabase,
    _private_path,
    _profile_delete_command_for,
    _seed_deleted_profile_memory,
    _seed_deletion_inventory,
    _sql_profile_deletion_service,
)


@pytest.fixture
def lifecycle_database(tmp_path: Path) -> Iterator[_LifecycleDatabase]:
    path = _private_path(tmp_path, "lifecycle.db")
    alembic_command.upgrade(_lifecycle_config(path), "head")
    engine = create_sqlcipher_engine(path, SQLCIPHER_KEY)
    try:
        yield _LifecycleDatabase(path, engine)
    finally:
        engine.dispose()


@pytest.mark.asyncio
async def test_profile_delete_checkpoints_and_truncates_sqlcipher_wal(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    wal_sentinel = f"C21-WAL-PURGE:{profile_id}".encode("ascii")
    _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
        actor_id=profile_id,
    )
    await _seed_deleted_profile_memory(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
    )
    keeper = lifecycle_database.engine.connect()
    try:
        keeper.exec_driver_sql("PRAGMA journal_mode=WAL")
        with lifecycle_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
                (wal_sentinel, str(profile_id)),
            )
        wal = Path(f"{lifecycle_database.path}-wal")
        assert wal.exists()
        assert wal.stat().st_size > 0
    finally:
        keeper.close()

    factory, deletion = _sql_profile_deletion_service(
        lifecycle_database,
        clock=_Clock(),
        backups=None,
    )
    try:
        command, auth = _profile_delete_command_for(
            profile_id=profile_id,
            household_id=household_id,
            actor_id=profile_id,
        )
        await deletion.delete(command, auth)
    finally:
        await factory.aclose()

    _assert_wal_sentinel_absent(lifecycle_database, wal_sentinel)
