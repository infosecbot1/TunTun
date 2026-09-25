from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import Protocol

import pytest
from tuntun_core.services.identity.runtime import SqlIdentityMutationScope
from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope


class _ScopeProbeUnit(Protocol):
    async def commit(self) -> None: ...

    async def rollback(self) -> None: ...


class ScopeProbeFactory(Protocol):
    active: int
    persisted: int
    rollbacks: int

    def __call__(self) -> _ScopeProbeUnit: ...

    async def persisted_probe_count(self) -> int: ...

    async def probe_scope_is_absent(self, scope: object) -> bool: ...


@pytest.mark.asyncio
async def test_scope_is_task_local_rejects_nesting_and_rolls_back_on_failure(
    async_uow_factory: ScopeProbeFactory,
) -> None:
    scope = AtomicMutationScope(async_uow_factory)
    with pytest.raises(RuntimeError, match="no active atomic mutation scope"):
        scope.require_active_uow()

    with pytest.raises(RuntimeError, match="nested atomic mutation scope"):
        async with scope.open():
            assert scope.require_active_uow() is not None
            assert await asyncio.create_task(async_uow_factory.probe_scope_is_absent(scope))
            async with scope.open():
                pass

    assert await async_uow_factory.persisted_probe_count() == 0
    assert async_uow_factory.rollbacks == 1
    assert await asyncio.create_task(async_uow_factory.probe_scope_is_absent(scope)) is True


class CountedFactory:
    def __init__(self, delegate):
        self.delegate, self.calls = delegate, 0

    def __call__(self):
        self.calls += 1
        return self.delegate()

    def __eq__(self, other):
        return True


@pytest.mark.asyncio
@pytest.mark.parametrize("outer_type", [AtomicMutationScope, SqlIdentityMutationScope])
@pytest.mark.parametrize("reader_type", [AtomicMutationScope, SqlIdentityMutationScope])
async def test_shared_scope_exact_factory_and_nested_admission(
    async_uow_factory, outer_type, reader_type
):
    factory = CountedFactory(async_uow_factory)
    other_factory = CountedFactory(async_uow_factory)
    outer, reader = outer_type(factory), reader_type(factory)
    wrong = reader_type(other_factory)
    kind = "atomic" if reader_type is AtomicMutationScope else "identity"
    async with outer.open() as uow:
        assert reader.require_active_uow() is uow
        with pytest.raises(RuntimeError, match="mutation scope factory mismatch"):
            wrong.require_active_uow()
        for nested in (reader, wrong):
            with pytest.raises(RuntimeError, match=f"nested {kind} mutation scope"):
                async with nested.open():
                    pytest.fail("nested body reached")
        assert factory.calls == 1 and other_factory.calls == 0
        assert async_uow_factory.active == 1
        assert async_uow_factory.persisted == 0
    assert async_uow_factory.active == async_uow_factory.persisted == 0
    assert async_uow_factory.rollbacks == 1
    with pytest.raises(RuntimeError, match="no active atomic mutation scope"):
        reader.require_active_uow()


@pytest.mark.asyncio
@pytest.mark.parametrize("outer_type", [AtomicMutationScope, SqlIdentityMutationScope])
@pytest.mark.parametrize("child_type", [AtomicMutationScope, SqlIdentityMutationScope])
async def test_copied_cross_scope_context_never_acquires_factory(
    async_uow_factory, outer_type, child_type
):
    factory = CountedFactory(async_uow_factory)
    outer, child_scope = outer_type(factory), child_type(factory)
    kind = "atomic" if child_type is AtomicMutationScope else "identity"

    async def child():
        with pytest.raises(RuntimeError, match="no active atomic mutation scope"):
            child_scope.require_active_uow()
        with pytest.raises(RuntimeError, match=f"copied {kind} mutation scope authority"):
            async with child_scope.open():
                pytest.fail("copied child acquired authority")

    async with outer.open() as uow:
        task = None
        try:
            task = asyncio.create_task(child())
            await task
        finally:
            if task is not None:
                if not task.done():
                    task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        assert factory.calls == 1
        assert outer.require_active_uow() is uow


@pytest.mark.asyncio
@pytest.mark.parametrize("outer_type", [AtomicMutationScope, SqlIdentityMutationScope])
async def test_shared_scope_exception_preserves_primary_and_clears(async_uow_factory, outer_type):
    reader_type = (
        SqlIdentityMutationScope if outer_type is AtomicMutationScope else AtomicMutationScope
    )
    outer, reader = outer_type(async_uow_factory), reader_type(async_uow_factory)
    primary = RuntimeError("body failure")
    with pytest.raises(RuntimeError) as raised:
        async with outer.open() as uow:
            assert reader.require_active_uow() is uow
            raise primary
    assert raised.value is primary
    with pytest.raises(RuntimeError, match="no active atomic mutation scope"):
        reader.require_active_uow()
    assert async_uow_factory.active == async_uow_factory.persisted == 0
    assert async_uow_factory.rollbacks == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("outer_type", [AtomicMutationScope, SqlIdentityMutationScope])
async def test_shared_scope_cancellation_clears_in_owner_task(async_uow_factory, outer_type):
    reader_type = (
        SqlIdentityMutationScope if outer_type is AtomicMutationScope else AtomicMutationScope
    )
    outer, reader = outer_type(async_uow_factory), reader_type(async_uow_factory)
    entered = asyncio.Event()
    task = waiter = None

    async def mutation():
        try:
            async with outer.open() as uow:
                assert reader.require_active_uow() is uow
                entered.set()
                await asyncio.Future()
        finally:
            with pytest.raises(RuntimeError, match="no active atomic mutation scope"):
                reader.require_active_uow()

    try:
        task = asyncio.create_task(mutation())
        waiter = asyncio.create_task(entered.wait())
        done, _ = await asyncio.wait({task, waiter}, timeout=5, return_when=asyncio.FIRST_COMPLETED)
        if task in done:
            await task
            pytest.fail("mutation exited before cancellation barrier")
        assert waiter in done
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    finally:
        for owned in (task, waiter):
            if owned is not None and not owned.done():
                owned.cancel()
        await asyncio.gather(*(x for x in (task, waiter) if x is not None), return_exceptions=True)
    assert async_uow_factory.active == async_uow_factory.persisted == 0
    assert async_uow_factory.rollbacks == 1


@pytest.mark.asyncio
async def test_atomic_rechecks_authority_after_factory_enter(async_uow_factory):
    first_factory = CountedFactory(async_uow_factory)
    second_factory = CountedFactory(async_uow_factory)

    @asynccontextmanager
    async def entering_factory():
        async with first_factory() as uow, AtomicMutationScope(second_factory).open():
            yield uow

    scope = AtomicMutationScope(entering_factory)
    with pytest.raises(RuntimeError, match="nested atomic mutation scope"):
        async with scope.open():
            pytest.fail("post-open authority was overwritten")
    assert first_factory.calls == second_factory.calls == 1
    assert async_uow_factory.active == async_uow_factory.persisted == 0
    assert async_uow_factory.rollbacks == 2
    with pytest.raises(RuntimeError, match="no active atomic mutation scope"):
        scope.require_active_uow()


@pytest.mark.asyncio
async def test_scope_rejects_nesting_across_scope_instances(
    async_uow_factory: ScopeProbeFactory,
) -> None:
    first = AtomicMutationScope(async_uow_factory)
    second = AtomicMutationScope(async_uow_factory)

    async with first.open() as uow:
        with pytest.raises(RuntimeError, match="nested atomic mutation scope"):
            async with second.open():
                pass
        await uow.rollback()

    assert async_uow_factory.active == 0


@pytest.mark.asyncio
async def test_copied_child_task_cannot_open_or_use_parent_scope(
    async_uow_factory: ScopeProbeFactory,
) -> None:
    scope = AtomicMutationScope(async_uow_factory)

    async def child() -> tuple[str, str]:
        with pytest.raises(RuntimeError) as use_error:
            scope.require_active_uow()
        with pytest.raises(RuntimeError) as open_error:
            async with scope.open():
                pass
        return str(use_error.value), str(open_error.value)

    async with scope.open() as uow:
        use_message, open_message = await asyncio.create_task(child())
        assert "no active atomic mutation scope" in use_message
        assert "copied atomic mutation scope authority" in open_message
        await uow.rollback()


@pytest.mark.asyncio
async def test_scope_commits_only_when_coordinator_explicitly_commits(
    async_uow_factory: ScopeProbeFactory,
) -> None:
    scope = AtomicMutationScope(async_uow_factory)

    async with scope.open():
        pass
    assert async_uow_factory.persisted == 0

    async with scope.open() as uow:
        await uow.commit()
    assert async_uow_factory.persisted == 1
    with pytest.raises(RuntimeError, match="no active atomic mutation scope"):
        scope.require_active_uow()


@pytest.mark.asyncio
async def test_cancellation_clears_scope_and_rolls_back(
    async_uow_factory: ScopeProbeFactory,
) -> None:
    scope = AtomicMutationScope(async_uow_factory)
    entered = asyncio.Event()

    async def mutation() -> None:
        async with scope.open():
            entered.set()
            await asyncio.Future()

    task = asyncio.create_task(mutation())
    await entered.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert async_uow_factory.active == 0
    assert async_uow_factory.persisted == 0
    assert async_uow_factory.rollbacks == 1
    with pytest.raises(RuntimeError, match="no active atomic mutation scope"):
        scope.require_active_uow()
