"""Invoke the real capacity test with a controlled failure after both waiters start."""

import asyncio

from tests.unit.privacy import test_closed_operation_observation as witness
from tuntun_core.services.privacy.operation_lifetime import ClosedOperationDrain


async def main():
    caller = asyncio.current_task()
    original_wait = ClosedOperationDrain.wait
    original_create = asyncio.create_task
    owned = []

    async def fail_at_capacity_probe(drain, *, deadline):
        if asyncio.current_task() is caller:
            raise AssertionError("injected capacity assertion failure")
        return await original_wait(drain, deadline=deadline)

    def capture(coroutine, **kwargs):
        task = original_create(coroutine, **kwargs)
        owned.append(task)
        return task

    ClosedOperationDrain.wait = fail_at_capacity_probe
    asyncio.create_task = capture
    try:
        try:
            await witness.test_mixed_turn_and_global_waiters_share_capacity_and_release_slots()
        except AssertionError as error:
            assert str(error) == "injected capacity assertion failure"
        else:
            raise AssertionError("controlled failure not reached")
        escaped = sum(not task.done() for task in owned)
        print(f"controlled_test_failure: owned={len(owned)}, still_live_after_test={escaped}")
    finally:
        ClosedOperationDrain.wait = original_wait
        asyncio.create_task = original_create
        for task in owned:
            if not task.done():
                task.cancel()
        await asyncio.gather(*owned, return_exceptions=True)
    assert escaped == 0, f"test failure escaped with {escaped} live waiters"


asyncio.run(main())
