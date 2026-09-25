from __future__ import annotations

import asyncio
from contextlib import suppress
from threading import get_ident
from typing import Any
from uuid import uuid4

import pytest

from tests.acceptance.test_release_action_approval import (
    APPROVED_AT,
    _executed_release_authority,
    _p1r0_draft,
)


def _hold_actual_proposal_reload(
    state: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> asyncio.Future[tuple[asyncio.AbstractEventLoop, asyncio.Event, int]]:
    caller_loop = asyncio.get_running_loop()
    started: asyncio.Future[tuple[asyncio.AbstractEventLoop, asyncio.Event, int]] = (
        caller_loop.create_future()
    )
    actual_reload = state.verifier._proposals.reload_validated_in_uow

    async def held_reload(uow: Any, proposal_id: Any) -> Any:
        proposal = await actual_reload(uow, proposal_id)
        worker_loop = asyncio.get_running_loop()
        release = asyncio.Event()
        worker_thread = get_ident()

        def publish_started() -> None:
            if not started.done():
                started.set_result((worker_loop, release, worker_thread))

        caller_loop.call_soon_threadsafe(publish_started)
        await release.wait()
        return proposal

    monkeypatch.setattr(
        state.verifier._proposals,
        "reload_validated_in_uow",
        held_reload,
    )
    return started


@pytest.mark.asyncio
async def test_cancelled_receipt_verification_drains_real_transaction(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = await _executed_release_authority(migrated_database.engine, _p1r0_draft())
    caller_loop = asyncio.get_running_loop()
    caller_thread = get_ident()
    started = _hold_actual_proposal_reload(state, monkeypatch)
    verification = asyncio.create_task(
        state.verifier.verify(
            state.receipt.receipt_id,
            state.proposal.validated.binding,
            APPROVED_AT,
        )
    )
    worker_loop: asyncio.AbstractEventLoop | None = None
    release: asyncio.Event | None = None
    try:
        worker_loop, release, worker_thread = await asyncio.wait_for(
            asyncio.shield(started),
            timeout=2,
        )
        runner = state.verifier._runner
        assert runner is not None
        assert worker_loop is runner.get_loop()
        assert worker_loop is not caller_loop
        assert worker_thread != caller_thread
        assert state.environment.factory._active_owner is not None

        verification.cancel("first receipt cancellation")
        await asyncio.sleep(0)
        verification.cancel("second receipt cancellation")
        await asyncio.sleep(0)

        assert not verification.done()
        assert state.environment.factory._active_owner is not None
        worker_loop.call_soon_threadsafe(release.set)
        with pytest.raises(asyncio.CancelledError):
            await verification
        assert verification.cancelled()
        assert state.environment.factory._active_owner is None

        await state.verifier.aclose()
        assert state.environment.factory._closed
        assert state.verifier._runner is None
    finally:
        if worker_loop is not None and not worker_loop.is_closed() and release is not None:
            worker_loop.call_soon_threadsafe(release.set)
        if not verification.done():
            verification.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await verification
        if not state.environment.factory._closed:
            with suppress(asyncio.CancelledError, Exception):
                await state.verifier.aclose()


@pytest.mark.asyncio
async def test_concurrent_receipt_close_waits_for_admitted_verification(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = await _executed_release_authority(migrated_database.engine, _p1r0_draft())
    started = _hold_actual_proposal_reload(state, monkeypatch)
    verification = asyncio.create_task(
        state.verifier.verify(
            state.receipt.receipt_id,
            state.proposal.validated.binding,
            APPROVED_AT,
        )
    )
    closure: asyncio.Task[None] | None = None
    worker_loop: asyncio.AbstractEventLoop | None = None
    release: asyncio.Event | None = None
    try:
        worker_loop, release, _ = await asyncio.wait_for(
            asyncio.shield(started),
            timeout=2,
        )
        closure = asyncio.create_task(state.verifier.aclose())
        await asyncio.sleep(0)

        assert not verification.done()
        assert not closure.done()
        with pytest.raises(PermissionError, match="release action receipt"):
            await state.verifier.verify(
                state.receipt.receipt_id,
                state.proposal.validated.binding,
                APPROVED_AT,
            )

        worker_loop.call_soon_threadsafe(release.set)
        auth = await verification
        await closure
        assert auth.binding == state.proposal.validated.binding
        assert state.environment.factory._active_owner is None
        assert state.environment.factory._closed
        assert state.verifier._runner is None
    finally:
        if worker_loop is not None and not worker_loop.is_closed() and release is not None:
            worker_loop.call_soon_threadsafe(release.set)
        await asyncio.gather(verification, return_exceptions=True)
        if closure is not None:
            await asyncio.gather(closure, return_exceptions=True)
        if not state.environment.factory._closed:
            with suppress(asyncio.CancelledError, Exception):
                await state.verifier.aclose()


def test_sync_then_async_receipt_verification_retains_worker_and_runner(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = asyncio.run(_executed_release_authority(migrated_database.engine, _p1r0_draft()))
    verification_threads: list[int] = []
    verification_loops: list[asyncio.AbstractEventLoop] = []
    actual_verify = state.verifier._verify

    async def traced_verify(*args: Any, **kwargs: Any) -> Any:
        verification_threads.append(get_ident())
        verification_loops.append(asyncio.get_running_loop())
        return await actual_verify(*args, **kwargs)

    monkeypatch.setattr(state.verifier, "_verify", traced_verify)
    try:
        sync_auth = state.verifier.verify_owner(
            state.receipt.receipt_id,
            state.proposal.validated.binding,
            APPROVED_AT,
        )
        runner = state.verifier._runner
        assert runner is not None
        async_auth = asyncio.run(
            state.verifier.verify(
                state.receipt.receipt_id,
                state.proposal.validated.binding,
                APPROVED_AT,
            )
        )

        assert sync_auth.binding == async_auth.binding
        assert state.verifier._runner is runner
        assert verification_loops == [runner.get_loop(), runner.get_loop()]
        assert len(set(verification_threads)) == 1
    finally:
        state.verifier.close()
    assert state.environment.factory._closed


@pytest.mark.asyncio
async def test_async_denial_does_not_abandon_receipt_worker(
    migrated_database: Any,
) -> None:
    state = await _executed_release_authority(migrated_database.engine, _p1r0_draft())
    try:
        with pytest.raises(PermissionError, match="release action receipt"):
            await state.verifier.verify(
                uuid4(),
                state.proposal.validated.binding,
                APPROVED_AT,
            )

        auth = await state.verifier.verify(
            state.receipt.receipt_id,
            state.proposal.validated.binding,
            APPROVED_AT,
        )
        assert auth.binding == state.proposal.validated.binding
    finally:
        await state.verifier.aclose()
    assert state.environment.factory._closed
    assert state.verifier._runner is None


@pytest.mark.asyncio
async def test_unused_receipt_close_owns_factory_on_worker(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = await _executed_release_authority(migrated_database.engine, _p1r0_draft())
    caller_loop = asyncio.get_running_loop()
    caller_thread = get_ident()
    close_owners: list[tuple[asyncio.AbstractEventLoop, int]] = []
    actual_close = state.environment.factory.aclose

    async def traced_close() -> None:
        close_owners.append((asyncio.get_running_loop(), get_ident()))
        await actual_close()

    monkeypatch.setattr(state.environment.factory, "aclose", traced_close)
    assert state.verifier._runner is None

    await state.verifier.aclose()

    assert len(close_owners) == 1
    worker_loop, worker_thread = close_owners[0]
    assert worker_loop is not caller_loop
    assert worker_thread != caller_thread
    assert state.environment.factory._closed
    assert state.verifier._runner is None


@pytest.mark.asyncio
async def test_factory_close_failure_still_closes_runner_and_retains_secondary(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = await _executed_release_authority(migrated_database.engine, _p1r0_draft())
    await state.verifier.verify(
        state.receipt.receipt_id,
        state.proposal.validated.binding,
        APPROVED_AT,
    )
    runner = state.verifier._runner
    assert runner is not None
    runner_loop = runner.get_loop()
    factory_error = RuntimeError("synthetic factory close failure")
    runner_error = RuntimeError("synthetic runner close failure")
    actual_factory_close = state.environment.factory.aclose
    actual_runner_close = asyncio.Runner.close
    runner_close_calls: list[asyncio.Runner] = []

    async def close_factory_then_fail() -> None:
        await actual_factory_close()
        raise factory_error

    def close_runner_then_fail(target: asyncio.Runner) -> None:
        runner_close_calls.append(target)
        actual_runner_close(target)
        raise runner_error

    monkeypatch.setattr(state.environment.factory, "aclose", close_factory_then_fail)
    try:
        with monkeypatch.context() as runner_patch:
            runner_patch.setattr(asyncio.Runner, "close", close_runner_then_fail)
            with pytest.raises(RuntimeError, match="factory close failure") as raised:
                await state.verifier.aclose()

        assert raised.value is factory_error
        assert raised.value.__cause__ is runner_error
        assert runner_close_calls == [runner]
        assert runner_loop.is_closed()
        assert state.environment.factory._closed
        assert state.verifier._runner is None
    finally:
        if not runner_loop.is_closed():
            await asyncio.to_thread(actual_runner_close, runner)
