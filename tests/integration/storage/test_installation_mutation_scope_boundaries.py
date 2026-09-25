from __future__ import annotations

import asyncio

import pytest
from sqlalchemy.engine import Connection
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.deploy.installation_ownership import _POSITIVE_QUARANTINE
from tuntun_core.deploy.owner_lockout_scope import ClosedEnrollmentAuthority
from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope

from tests.fixtures.owner_lockout_custody import (
    close_owner_original,
    require_owner_observation,
)
from tests.integration.storage.test_installation_mutation_scope import (
    _new_scope,
    _observe_lifecycle,
    _released,
)
from tests.integration.storage.test_owner_lockout_closed_scope import _installation
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = pytest.mark.asyncio


async def test_installation_custody_denies_nonowning_borrow_and_early_nested_entry(
    lockout_case, monkeypatch
):
    case = lockout_case
    custody, _ = _installation(case)
    scope, other_scope = _new_scope(case), _new_scope(case)
    plain = AtomicMutationScope(case.factory)
    acquired = []
    acquire = ClosedEnrollmentAuthority.acquire

    def observe_acquire(authority):
        result = acquire(authority)
        if authority._factory is case.factory:
            acquired.append(result)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(ClosedEnrollmentAuthority, "acquire", observe_acquire)

        async def exercise():
            async with plain.open() as unleased:
                assert scope.require_active_uow() is unleased
                with pytest.raises(
                    PermissionError, match="^owner_lockout_active_custody_required$"
                ):
                    scope.require_lease_in_uow(unleased)
                with pytest.raises(RuntimeError, match="^nested identity mutation scope$"):
                    async with scope.open():
                        pytest.fail("unleased caller entered nested custody")
                assert acquired == []
            _released(unleased, "rolled_back")

            async with scope.open() as original:
                lease = scope.require_lease_in_uow(original)
                assert acquired == [lease]
                assert plain.require_active_uow() is original
                before_denials = len(custody["originals"])
                with pytest.raises(
                    PermissionError, match="^owner_lockout_active_custody_required$"
                ):
                    other_scope.require_lease_in_uow(original)
                for nested in (scope, other_scope):
                    with pytest.raises(RuntimeError, match="^nested identity mutation scope$"):
                        async with nested.open():
                            pytest.fail("nested scope entered")

                async def copied_child():
                    with pytest.raises(RuntimeError, match="^no active atomic mutation scope$"):
                        scope.require_lease_in_uow(original)
                    with pytest.raises(
                        RuntimeError, match="^copied identity mutation scope authority$"
                    ):
                        async with scope.open():
                            pytest.fail("copied task entered")

                child = asyncio.create_task(copied_child())
                try:
                    await child
                finally:
                    if not child.done():
                        child.cancel()
                    await asyncio.gather(child, return_exceptions=True)
                assert len(custody["originals"]) == before_denials
                assert acquired == [lease]
                assert scope.require_lease_in_uow(original) is lease

                # The existing custody harness owns this exact, never-entered
                # wrong allocation and closes it in its allocating task.
                other = case.factory()
                primary = None
                try:
                    with pytest.raises(
                        PermissionError, match="^owner_lockout_active_custody_required$"
                    ):
                        scope.require_lease_in_uow(other)
                    assert other.transaction_outcome is None
                    assert scope.require_lease_in_uow(original) is lease
                except BaseException as error:
                    primary = error
                    raise
                finally:
                    await close_owner_original(case.factory, other, primary)
                assert other.terminal_release_complete and other.transaction_outcome is None
            _released(original, "rolled_back")
            with pytest.raises(RuntimeError, match="^no active atomic mutation scope$"):
                scope.require_lease_in_uow(original)
            return unleased, original, other

        start = len(custody["originals"])
        originals = await _canonical_await(case.factory, exercise())
        allocated = custody["originals"][start:]
        assert tuple(original for original, _ in allocated) == originals
        assert len(allocated) == 3 and len(acquired) == 1
        assert all(owner is allocated[0][1] for _, owner in allocated)
        assert allocated[0][1].done()
        assert not any(item is acquired[0]._positive for item in _POSITIVE_QUARANTINE)
    require_owner_observation(custody)


@pytest.mark.parametrize("failure", ["body", "cancel", "entered"])
async def test_installation_scope_preserves_primary_and_closes_same_task_original(
    lockout_case, monkeypatch, failure
):
    case = lockout_case
    custody, _ = _installation(case)
    scope = _new_scope(case)
    primary = (
        asyncio.CancelledError("synthetic_body_cancellation")
        if failure == "cancel"
        else RuntimeError(f"synthetic_{failure}_failure")
    )
    before = await _canonical_await(case.factory, case.snapshot())
    start = len(custody["originals"])
    with monkeypatch.context() as patch:
        events, originals, leases, owners = _observe_lifecycle(case, scope, patch)
        observed_enter = AsyncUnitOfWork.__aenter__

        async def fail_after_actual_entry(original):
            result = await observed_enter(original)
            if any(item is original for item in originals):
                assert original.transaction_outcome.state == "active"
                raise primary
            return result

        if failure == "entered":
            patch.setattr(AsyncUnitOfWork, "__aenter__", fail_after_actual_entry)

        async def exercise():
            # Catch within the canonical worker so CancelledError identity is
            # observed before Task.result() can synthesize its own cancellation.
            nonlocal primary
            try:
                async with scope.open() as original:
                    assert scope.require_lease_in_uow(original) is leases[0]
                    events.append("body")
                    if failure == "cancel":
                        owner = asyncio.current_task()
                        assert owner is owners[0]
                        owner.cancel("synthetic_body_cancellation")
                        try:
                            await asyncio.Future()
                        except asyncio.CancelledError as cancellation:
                            primary = cancellation
                            raise
                    raise primary
            except BaseException as caught:
                assert caught is primary
            else:
                pytest.fail("original failure was swallowed")
            with pytest.raises(RuntimeError, match="^no active atomic mutation scope$"):
                scope.require_active_uow()

        await _canonical_await(case.factory, exercise())
        assert len(originals) == len(leases) == 1
        assert custody["originals"][start:] == [(originals[0], owners[0])]
        assert owners[0].done()
        _released(originals[0], "rolled_back")
        assert events[-4:] == ["close", "positive_close", "lease_exit", "lease_released"]
        assert ("body" in events) is (failure != "entered")
    require_owner_observation(custody)
    assert await _canonical_await(case.factory, case.snapshot()) == before


@pytest.mark.parametrize("swallowed", [False, True], ids=["commit-primary", "unknown-gate"])
async def test_installation_scope_cannot_report_success_for_genuine_unknown_commit(
    lockout_case, monkeypatch, swallowed
):
    case = lockout_case
    custody, _ = _installation(case)
    scope = _new_scope(case)
    primary = RuntimeError("synthetic_native_commit_response_lost")
    actual_commit = Connection.commit
    committed = []
    start = len(custody["originals"])

    with monkeypatch.context() as patch:
        events, originals, leases, owners = _observe_lifecycle(case, scope, patch)

        def commit_then_lose_response(connection):
            selected = originals and originals[0]._sync.connection is connection
            result = actual_commit(connection)
            if selected:
                # Real UnitOfWork.commit marked unknown before reaching this
                # genuine SQL commit. Do not assign or forge its outcome.
                assert originals[0].transaction_outcome.state == "unknown"
                committed.append(connection)
                raise primary
            return result

        patch.setattr(Connection, "commit", commit_then_lose_response)

        async def exercise():
            async with scope.open() as original:
                assert scope.require_lease_in_uow(original) is leases[0]
                events.append("body")
                if swallowed:
                    with pytest.raises(RuntimeError) as caught:
                        await original.commit()
                    assert caught.value is primary
                else:
                    await original.commit()

        with pytest.raises(RuntimeError) as caught:
            await _canonical_await(case.factory, exercise())
        if swallowed:
            assert str(caught.value) == "owner_lockout_terminal_outcome_unresolved"
        else:
            assert caught.value is primary
        assert len(committed) == len(originals) == len(leases) == 1
        assert custody["originals"][start:] == [(originals[0], owners[0])]
        assert owners[0].done()
        _released(originals[0], "unknown")
        assert events[-4:] == ["close", "positive_close", "lease_exit", "lease_released"]
    require_owner_observation(custody)
