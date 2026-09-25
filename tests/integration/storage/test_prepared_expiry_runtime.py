from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_testing.fake_clock import FakeClock

from tests.integration.identity.test_production_container_wiring import (
    _build_production_container,
)
from tests.integration.storage.conftest import MigratedDatabase
from tests.integration.storage.test_owner_action_sessions import _seed
from tests.integration.storage.test_prepared_expiry import NOW, _insert_pair, _rows


@pytest.mark.asyncio
async def test_production_start_drains_real_expired_keys_before_readiness(
    migrated_database: MigratedDatabase, tmp_path: Path
) -> None:
    _seed(migrated_database)
    factory = AsyncUnitOfWorkFactory(migrated_database.engine)
    production = _build_production_container(
        tmp_path=tmp_path, async_uow_factory=factory, clock=FakeClock(NOW)
    )
    started = False
    try:
        _, expired = await _insert_pair(factory, sequence=101, expires_at=NOW)
        _, active = await _insert_pair(factory, sequence=102, expires_at=NOW + timedelta(seconds=1))
        active_before = _rows(migrated_database, active.id)
        assert _rows(migrated_database, expired.id)[0][1] != bytes(48)
        await production.start()
        started = True
        for dependency in production.readiness_dependencies:
            dependency.require_ready()
        prepared, proposal = _rows(migrated_database, expired.id)
        assert prepared[:2] == ("expired", bytes(48))
        assert proposal[:2] == ("expired", bytes(48))
        assert _rows(migrated_database, active.id) == active_before
        production.core_process_lease.require_held()
    finally:
        if started:
            await production.stop()
        else:
            production.core_process_lease.release_after_shutdown()
        await factory.aclose()
