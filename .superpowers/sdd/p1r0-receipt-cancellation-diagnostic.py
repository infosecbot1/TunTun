"""Confirm function-level cancellation behavior with a real persisted SQLCipher receipt.

The held proposal reader delegates to the original real reader before pausing.
No verifier/UoW authorization rule or loop guard is replaced. Expected observation
is an unfinished real transaction after the async caller receives cancellation;
the diagnostic releases and drains it before closing the factory and test database.
"""

from __future__ import annotations

import asyncio
import tempfile
from contextlib import suppress
from pathlib import Path
from threading import get_ident
from typing import Any

import pytest

from tests.acceptance.test_release_action_approval import (
    APPROVED_AT,
    _executed_release_authority,
    _p1r0_draft,
)
from tests.integration.storage.conftest import migrated_database


async def observe_cancellation(state: Any) -> None:
    caller_loop = asyncio.get_running_loop()
    caller_thread = get_ident()
    started: asyncio.Future[tuple[asyncio.AbstractEventLoop, asyncio.Event, int]] = (
        caller_loop.create_future()
    )
    finished = asyncio.Event()
    worker_results: list[Any] = []
    worker_errors: list[BaseException] = []
    worker_gate: tuple[asyncio.AbstractEventLoop, asyncio.Event] | None = None
    actual_reload = state.verifier._proposals.reload_validated_in_uow
    actual_run = state.verifier._run_verify_on_runner

    async def held_reload(uow: Any, proposal_id: Any) -> Any:
        nonlocal worker_gate
        proposal = await actual_reload(uow, proposal_id)
        worker_loop = asyncio.get_running_loop()
        release = asyncio.Event()
        worker_gate = (worker_loop, release)

        def publish_started() -> None:
            if not started.done():
                started.set_result((worker_loop, release, get_ident_value))

        get_ident_value = get_ident()
        caller_loop.call_soon_threadsafe(publish_started)
        # A safety bound only: normal release is an explicit cross-loop event.
        await asyncio.wait_for(release.wait(), timeout=10)
        return proposal

    def traced_run(*args: Any) -> Any:
        try:
            result = actual_run(*args)
            worker_results.append(result)
            return result
        except BaseException as error:
            worker_errors.append(error)
            raise
        finally:
            caller_loop.call_soon_threadsafe(finished.set)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(state.verifier._proposals, "reload_validated_in_uow", held_reload)
        patch.setattr(state.verifier, "_run_verify_on_runner", traced_run)
        verification = asyncio.create_task(
            state.verifier.verify(
                state.receipt.receipt_id,
                state.proposal.validated.binding,
                APPROVED_AT,
            )
        )
        try:
            worker_loop, _, worker_thread = await asyncio.wait_for(
                asyncio.shield(started), timeout=5
            )
            assert worker_loop is state.verifier._runner.get_loop()
            assert worker_loop is not caller_loop
            assert worker_thread != caller_thread
            assert state.environment.factory._active_owner is not None
            verification.cancel("synthetic diagnostic cancellation")
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(verification, timeout=1)
            assert verification.cancelled()
            assert not finished.is_set()
            assert state.environment.factory._active_owner is not None
            assert not state.environment.factory._closed
            print("CANCELLATION REPRODUCED: caller finished while real SQLCipher UoW is active")
            print("OWNERSHIP: retained verifier Runner is still running on its worker thread")
        finally:
            if worker_gate is not None:
                loop, release = worker_gate
                loop.call_soon_threadsafe(release.set)
            if not verification.done():
                verification.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await verification
            await asyncio.wait_for(finished.wait(), timeout=12)
        assert state.environment.factory._active_owner is None
        assert not state.verifier._runner.get_loop().is_running()
        assert not worker_errors
        assert len(worker_results) == 1
        assert worker_results[0].binding == state.proposal.validated.binding
        print("DRAIN: actual receipt worker completed before verifier cleanup")


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="tuntun-p1r0-cancellation-") as temporary:
        database_generator = migrated_database.__wrapped__(Path(temporary))
        database = next(database_generator)
        state = None
        try:
            state = asyncio.run(_executed_release_authority(database.engine, _p1r0_draft()))
            expected = state.verifier.verify_owner(
                state.receipt.receipt_id, state.proposal.validated.binding, APPROVED_AT
            )
            assert expected.binding == state.proposal.validated.binding
            print("POSITIVE CONTROL: real persisted P1R0 authority validates")
            asyncio.run(observe_cancellation(state))
            # This is diagnostic cleanup after verified worker completion, not a
            # claim that current verify() drains itself.
            state.verifier.close()
            assert state.environment.factory._closed
            assert state.environment.factory._active_owner is None
            assert state.verifier._runner is None
            print("CLEANUP: factory closed, no transaction, Runner reference cleared")
        finally:
            if state is not None:
                state.verifier.close()
            with suppress(StopIteration):
                next(database_generator)


if __name__ == "__main__":
    main()
