from __future__ import annotations

import pytest
from tuntun_core.bootstrap.lifecycle import CoreProcessLease
from tuntun_core.bootstrap.search_process_binding import _SearchProcessBinding

from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import owner_original, require_owner_observation

pytest_plugins = ("tests.owner_lockout_support",)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["search_identity_inputs"], indirect=True)
async def test_search_process_inputs_bind_the_existing_owned_original(lockout_case):
    case = lockout_case

    async def exercise():
        assert case.phase == "search_identity_inputs"
        inputs = case.search
        assert inputs.uow_factory is case.factory is case.custody["factory"]
        assert inputs.database == case.layout.database == case.custody["paths"][0]
        assert type(inputs.lease) is CoreProcessLease
        assert type(inputs.binding) is _SearchProcessBinding
        assert inputs.lease is case.custody["search"]["lease"]
        assert inputs.epoch is case.custody["search"]["epoch"]
        assert case.custody["search"]["view"] is inputs
        assert case.custody["search"]["unsupported_roots"] == []
        inputs.lease.require_held()
        async with owner_original(case.factory) as original:

            def require_same_process(tx):
                inputs.binding.require_start(original, tx, epoch=inputs.epoch)
                return tuple(
                    tx.exec_driver_sql(
                        "SELECT (SELECT count(*) FROM owner_lockout_runs),"
                        "(SELECT count(*) FROM owner_lockout_qualifications)"
                    ).one()
                )

            counts = await original.run_sync(require_same_process)
            assert counts == (0, 0)
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete
        assert original.terminal_release_complete
        inputs.lease.require_held()
        require_owner_observation(case.custody)

    await lockout_support._canonical_await(case.factory, exercise())
