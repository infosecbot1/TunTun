from __future__ import annotations

import asyncio
from uuid import UUID

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import SqlOwnerLockoutRepository
from tuntun_core.deploy import owner_lockout_scope as scope_module
from tuntun_core.deploy.installation_ownership import _POSITIVE_QUARANTINE
from tuntun_core.deploy.owner_lockout_scope import _ClosedEnrollmentLease

from tests.fixtures.owner_lockout_custody import require_owner_observation
from tests.integration.search.test_search_status_budget_writes import _snapshot_in_uow
from tests.integration.storage.test_owner_lockout_closed_scope import _authority, _installation
from tests.integration.storage.test_owner_lockout_dpop import _prepared_login, _prove
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = pytest.mark.asyncio


def _new_scope(case):
    # Resolve only in a running test body, after the genuine fixture is ready.
    from tuntun_core.services.transactions.installation_mutation_scope import (
        InstallationOwnedMutationScope,
    )

    return InstallationOwnedMutationScope(case.factory, _authority(case))


def _released(original, state):
    outcome = original.transaction_outcome
    assert outcome is not None and outcome.state == state
    assert outcome.exit_complete and original.terminal_release_complete


def _observe_lifecycle(case, scope, patch):
    events, originals, leases, owners = [], [], [], []
    make = AsyncUnitOfWorkFactory.__call__
    enter = AsyncUnitOfWork.__aenter__
    lease_enter = _ClosedEnrollmentLease.__enter__
    bind = _ClosedEnrollmentLease.bind_original
    close = _ClosedEnrollmentLease.close_original
    lease_exit = _ClosedEnrollmentLease.__exit__

    def observe_lease_enter(lease):
        result = lease_enter(lease)
        if lease._factory is case.factory:
            assert result is lease
            assert any(item is lease._positive for item in _POSITIVE_QUARANTINE)
            leases.append(lease)
            events.append("lease_acquired")
        return result

    def observe_make(factory):
        if factory is case.factory:
            assert events == ["lease_acquired"]
        original = make(factory)  # Preserve the genuine fixture observer.
        if factory is case.factory:
            originals.append(original)
            owners.append(asyncio.current_task())
            events.append("allocated")
        return original

    def observe_bind(lease, original):
        if lease._factory is case.factory:
            assert len(originals) == len(leases) == 1
            assert original is originals[0] and lease is leases[0]
            assert original.transaction_outcome is None
            assert events == ["lease_acquired", "allocated"]
        result = bind(lease, original)
        if lease._factory is case.factory:
            assert lease._original is original
            events.append("bound")
        return result

    async def observe_enter(original):
        selected = any(item is original for item in originals)
        if selected:
            assert leases[0]._original is original
            assert events == ["lease_acquired", "allocated", "bound"]
            assert asyncio.current_task() is owners[0]
            events.append("native_entry")
        result = await enter(original)
        if selected:
            assert result is original
            assert original.transaction_outcome.state == "active"
            events.append("entered")
        return result

    async def observe_close(lease, original, primary):
        selected = lease._factory is case.factory
        if selected:
            assert original is originals[0] and lease._original is original
            assert asyncio.current_task() is owners[0]
            assert any(item is lease._positive for item in _POSITIVE_QUARANTINE)
            with pytest.raises(RuntimeError, match="^no active atomic mutation scope$"):
                scope.require_active_uow()
            with pytest.raises(RuntimeError, match="^no active atomic mutation scope$"):
                scope.require_lease_in_uow(original)
            events.append("close")
        result = await close(lease, original, primary)
        if selected:
            assert original.terminal_release_complete
            assert original.transaction_outcome.exit_complete
            assert any(item is lease._positive for item in _POSITIVE_QUARANTINE)
            events.append("positive_close")
        return result

    def observe_lease_exit(lease, kind, error, traceback):
        selected = lease._factory is case.factory
        if selected:
            assert originals[0].terminal_release_complete
            assert events[-1] == "positive_close"
            events.append("lease_exit")
        result = lease_exit(lease, kind, error, traceback)
        if selected:
            assert not any(item is lease._positive for item in _POSITIVE_QUARANTINE)
            events.append("lease_released")
        return result

    patch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_make)
    patch.setattr(AsyncUnitOfWork, "__aenter__", observe_enter)
    patch.setattr(_ClosedEnrollmentLease, "__enter__", observe_lease_enter)
    patch.setattr(_ClosedEnrollmentLease, "bind_original", observe_bind)
    patch.setattr(_ClosedEnrollmentLease, "close_original", observe_close)
    patch.setattr(_ClosedEnrollmentLease, "__exit__", observe_lease_exit)
    return events, originals, leases, owners


@pytest.mark.parametrize("explicit_commit", [False, True], ids=["rollback", "commit"])
async def test_installation_scope_owns_one_original_before_native_entry(
    lockout_case, monkeypatch, explicit_commit
):
    case = lockout_case
    custody, _ = _installation(case)
    scope = _new_scope(case)
    before = await _canonical_await(case.factory, case.snapshot())
    start = len(custody["originals"])

    def forbidden_authorization(*args, **kwargs):
        raise AssertionError("scope entry attempted family authorization")

    with monkeypatch.context() as patch:
        events, originals, leases, owners = _observe_lifecycle(case, scope, patch)
        patch.setattr(scope_module, "installed_ownership_context", forbidden_authorization)
        patch.setattr(_ClosedEnrollmentLease, "require_scope_in_uow", forbidden_authorization)
        patch.setattr(
            _ClosedEnrollmentLease, "require_current_scope_in_uow", forbidden_authorization
        )
        patch.setattr(
            SqlOwnerLockoutRepository,
            "require_current_qualification_in_uow",
            forbidden_authorization,
        )

        async def exercise():
            async with scope.open() as original:
                assert scope.require_active_uow() is original
                assert scope.require_lease_in_uow(original) is leases[0]
                assert await original.run_sync(_snapshot_in_uow) == before
                events.append("body")
                if explicit_commit:
                    await original.commit()
                    events.append("explicit_commit")
                    with pytest.raises(
                        PermissionError, match="^owner_lockout_active_custody_required$"
                    ):
                        scope.require_lease_in_uow(original)
            return original

        original = await _canonical_await(case.factory, exercise())
        assert originals == [original]
        assert custody["originals"][start:] == [(original, owners[0])]
        assert owners[0] is not None and owners[0].done()
        expected = ["lease_acquired", "allocated", "bound", "native_entry", "entered", "body"]
        if explicit_commit:
            expected.append("explicit_commit")
        assert events == expected + ["close", "positive_close", "lease_exit", "lease_released"]
        _released(original, "committed" if explicit_commit else "rolled_back")
        with pytest.raises(RuntimeError, match="^no active atomic mutation scope$"):
            scope.require_lease_in_uow(original)

    require_owner_observation(custody)
    assert await _canonical_await(case.factory, case.snapshot()) == before


@pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True)
async def test_installation_scope_borrows_genuine_current_phase5_qualification(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, key, session, _, _ = await _prepared_login(case, monkeypatch)
    qualified = await _prove(
        case, monkeypatch, finished, key, session, case.make_owner_login(qualify=True)
    )
    assert qualified.run.state == "replacement_login_verified"
    assert qualified.run.revision == 5
    assert qualified.run.scope.execution_provenance == "offline_fixture"
    custody, _ = _installation(case)
    scope = _new_scope(case)
    before = await _canonical_await(case.factory, case.snapshot())
    start = len(custody["originals"])

    async def exercise():
        async with scope.open() as original:
            lease = scope.require_lease_in_uow(original)
            assert lease._original is original
            actual = await lease.require_current_scope_in_uow(
                original,
                household_id=UUID(finished.scope.household_id),
                owner_subject_id=UUID(finished.scope.owner_subject_id),
            )
            assert actual == qualified.run.scope
            assert actual.execution_provenance == "offline_fixture"
            assert actual.original_setup_request_id is None
            receipt = await original.owner_lockout.require_current_qualification_in_uow(
                actual, now=case.clock.now()
            )
            assert receipt == qualified.receipt
            assert scope.require_lease_in_uow(original) is lease
            assert original.transaction_outcome.state == "active"
            assert not original.transaction_outcome.exit_complete
            assert await original.run_sync(_snapshot_in_uow) == before
        _released(original, "rolled_back")
        return original, lease

    original, lease = await _canonical_await(case.factory, exercise())
    allocated = custody["originals"][start:]
    assert len(allocated) == 1 and allocated[0][0] is original
    assert allocated[0][1] is not None and allocated[0][1].done()
    assert not any(item is lease._positive for item in _POSITIVE_QUARANTINE)
    require_owner_observation(custody)
    assert await _canonical_await(case.factory, case.snapshot()) == before
