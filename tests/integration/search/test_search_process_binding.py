from __future__ import annotations

from copy import copy
from uuid import uuid4

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.bootstrap.search_process_binding import _SearchProcessBinding

from tests.integration.search.test_search_status_budget_writes import database

__all__ = ["database"]
pytestmark = pytest.mark.asyncio


def _binding(database):
    return _SearchProcessBinding(
        lease=database.process_lease,
        factory=database.factory,
        database=database.path,
        epoch=database.process_epoch,
    )


async def test_same_original_target_is_read_only_and_opens_no_verification_connection(
    database,
    monkeypatch,
):
    binding = _binding(database)
    async with database.factory() as original:

        def forbidden():
            raise AssertionError("process verification opened a second connection")

        with monkeypatch.context() as patch:
            patch.setattr(database.engine, "connect", forbidden)

            def verify(tx):
                before = tx.exec_driver_sql("SELECT total_changes()").scalar_one()
                binding.require_start(original, tx, epoch=database.process_epoch)
                assert tx.exec_driver_sql("SELECT total_changes()").scalar_one() == before

            await original.run_sync(verify)
        await original.rollback()
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "rolled_back"
    database.process_lease.require_held()


async def test_same_engine_other_actual_factory_original_is_not_the_configured_original(database):
    binding = _binding(database)
    foreign = AsyncUnitOfWorkFactory(database.engine)
    # Retain before first native entry. The database fixture must prove BOTH
    # factories terminal before disposing their shared engine or releasing lease.
    database.additional_factories.append(foreign)
    assert foreign._engine is database.factory._engine
    assert foreign._executor is not database.factory._executor
    async with foreign() as original:
        with pytest.raises(PermissionError, match="^search_process_original_mismatch$"):
            await original.run_sync(
                lambda tx: binding.require_start(
                    original,
                    tx,
                    epoch=database.process_epoch,
                )
            )
        await original.rollback()
    assert original.terminal_release_complete
    database.process_lease.require_held()


async def test_copied_genuine_acquisition_cannot_configure_process_authority(database):
    copied = copy(database.process_lease)
    with pytest.raises(RuntimeError, match="^core_process_lease_not_acquired$"):
        _SearchProcessBinding(
            lease=copied,
            factory=database.factory,
            database=database.path,
            epoch=database.process_epoch,
        )
    database.process_lease.require_held()


async def test_wrong_epoch_or_closed_original_does_not_reuse_held_process_authority(database):
    binding = _binding(database)
    async with database.factory() as original:
        with pytest.raises(PermissionError, match="^search_process_original_mismatch$"):
            await original.run_sync(lambda tx: binding.require_start(original, tx, epoch=uuid4()))
        await original.rollback()
    assert original.terminal_release_complete
    async with database.factory() as current:
        with pytest.raises(PermissionError, match="^search_process_original_mismatch$"):
            await current.run_sync(
                lambda tx: binding.require_start(
                    original,
                    tx,
                    epoch=database.process_epoch,
                )
            )
        await current.rollback()
    database.process_lease.require_held()
