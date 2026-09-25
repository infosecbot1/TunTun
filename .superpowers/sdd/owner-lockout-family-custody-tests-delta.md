# Installation-owned mutation scope: complete test source proposal

2026-09-25. Markdown only. ROOT applies Python and runs all Python/native tools.
The first module below is ready independently; remaining bounded cases follow.
No new engine, factory adapter, installed database, receipt forgery, provenance
promotion, qualification insertion or quarantine clearing is proposed.

## First RED slice: three native cases

New `tests/integration/storage/test_installation_mutation_scope.py`:

```python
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
```

The two lifecycle variants intentionally issue no family writes and require no
qualification. Their outcome assertions distinguish native explicit commit from
scope-owned rollback; the all-table snapshot proves neither scope entry nor
borrow creates authorization state. The third case obtains qualification through
the existing genuine reserve/attestation/factor/replacement/login/DPoP chain.
The later required family guard must use this identical offline authority and
borrow path; no guard stub is introduced here.

ROOT command, within its accepted process-group/scratch-space supervisor:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider --basetemp="$scope_scratch/positive" tests/integration/storage/test_installation_mutation_scope.py
```

`scope_scratch` must be a new `mktemp -d /private/tmp/tuntun-installation-scope.XXXXXX`
directory; ROOT owns launching, bounded supervision and any cleanup. The helper
imports the missing module inside the running test body, after genuine fixture
setup. ROOT can observe the missing-module RED there without a production stub.
Do not record this source-only proposal as executed proof.

## Native borrowing and primary-failure boundaries

New `tests/integration/storage/test_installation_mutation_scope_boundaries.py`:

```python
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
```

This adds six cases, not a cross-product. The cancellation case cancels the actual
tracked owning task and awaits delivery in the body. It captures and compares the
exact delivered exception inside that worker, without uncanceling it or creating
a replacement cleanup task.
The next isolated native probe exercises exhausted actual native close. The
unknown-commit test injects below `UnitOfWork.commit`, after actual SQL commit,
so its `unknown` state is produced by the real adapter rather than overwritten.

ROOT command under the same existing bounded supervisor:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider --basetemp="$scope_scratch/boundaries" tests/integration/storage/test_installation_mutation_scope_boundaries.py
```

## Cheap protocol-only lifecycle failures

These tests establish the scope's control flow and private registry retention.
Their synthetic originals are **not native evidence**, and are not supplied to
the real family guard, authority, qualification reader, or any production builder.
Native allocation/binding/entry/outcome/release proof belongs to the preceding
modules and following isolated terminal probe. Registry entries containing only
these synthetic objects remain rooted on intended retention paths; no registry
or production quarantine is cleared to make a test pass.

New `tests/unit/transactions/test_installation_mutation_scope_failures.py`:

```python
"""Protocol-only scope failure controls; never native or authorization evidence."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from uuid import UUID

import pytest
from tuntun_core.services.transactions import installation_mutation_scope as module
from tuntun_core.services.transactions.protocols import TransactionOutcome

pytestmark = pytest.mark.asyncio


class _Original:
    def __init__(self, factory):
        self.factory = factory
        self.transaction_outcome = None
        self.terminal_release_complete = False
        self.entry_calls = 0
        self.close_owners = []

    async def __aenter__(self):
        self.entry_calls += 1
        self.transaction_outcome = TransactionOutcome(UUID(int=1), "active", False)
        if self.factory.failure == "entry":
            raise self.factory.primary
        return self

    async def aclose(self):
        self.close_owners.append(asyncio.current_task())
        if self.factory.close_denied:
            raise self.factory.secondary
        if self.transaction_outcome is not None:
            self.transaction_outcome = replace(
                self.transaction_outcome, state="rolled_back", exit_complete=True
            )
        self.terminal_release_complete = True


class _Factory:
    terminal_cleanup_quarantined = False

    def __init__(self, failure=None):
        self.failure = failure
        self.primary = RuntimeError(f"synthetic_{failure}_primary")
        self.secondary = RuntimeError("synthetic_cleanup_secondary")
        self.calls = 0
        self.original = None
        self.close_denied = False

    def __call__(self):
        self.calls += 1
        if self.failure == "allocation":
            raise self.primary
        self.original = _Original(self)
        return self.original

    def __eq__(self, other):
        return True


class _Lease:
    quarantined = False

    def __init__(self, factory):
        self.factory = factory
        self.original = None
        self.exit_calls = 0
        self.close_calls = 0
        self.retained = None
        self.retain_denied = False
        self.before_close = None

    def __enter__(self):
        return self

    def bind_original(self, original):
        assert original.transaction_outcome is None
        if self.factory.failure == "bind":
            raise self.factory.primary
        self.original = original

    async def close_original(self, original, primary):
        assert original is self.original
        self.close_calls += 1
        if self.before_close is not None:
            self.before_close(original)
        await original.aclose()
        return primary

    def retain_unreleased(self, originals):
        self.retained = originals
        if self.retain_denied:
            raise self.factory.secondary
        self.quarantined = True

    def __exit__(self, kind, error, traceback):
        self.exit_calls += 1
        assert self.factory.original is None or self.factory.original.terminal_release_complete
        if self.factory.failure == "lease_exit":
            raise self.factory.secondary
        return False


class _Authority:
    def __init__(self, factory):
        self.factory = factory
        self.lease = _Lease(factory)
        self.acquisitions = 0

    def require_uow_factory(self, factory):
        if factory is not self.factory:
            raise TypeError("owner_lockout_scope_factory_mismatch")

    def acquire(self):
        self.acquisitions += 1
        return self.lease


class _FaultingContext:
    def __init__(self, actual, error, *, operation):
        self.actual, self.error, self.operation = actual, error, operation

    def get(self):
        return self.actual.get()

    def set(self, value):
        if self.operation == "set":
            raise self.error  # Before publication; no lost ContextVar token.
        return self.actual.set(value)

    def reset(self, token):
        if self.operation == "reset":
            raise self.error  # Before reset; the owning task ends below.
        return self.actual.reset(token)


def _arrange(failure=None):
    factory = _Factory(failure)
    authority = _Authority(factory)
    scope = module.InstallationOwnedMutationScope(factory, authority)
    return scope, factory, authority.lease


def _pending(factory):
    return [item for item in module._PENDING_INSTALLATION_CUSTODY if item.factory is factory]


@pytest.mark.parametrize("failure", ["allocation", "bind", "entry", "publish", "activate"])
async def test_scope_failure_preserves_primary_and_releases_returned_protocol_allocation(
    monkeypatch, failure
):
    scope, factory, lease = _arrange(failure)

    def fail_activation(original):
        raise factory.primary  # Before real activation; no lost token.

    if failure == "activate":
        monkeypatch.setattr(scope._mutation, "activate", fail_activation)
    elif failure == "publish":
        monkeypatch.setattr(
            scope, "_custody", _FaultingContext(scope._custody, factory.primary, operation="set")
        )
    with pytest.raises(RuntimeError) as caught:
        async with scope.open():
            pytest.fail("failure did not prevent body entry")
    assert caught.value is factory.primary
    assert factory.calls == lease.exit_calls == 1
    assert _pending(factory) == []
    if failure == "allocation":
        assert factory.original is None and lease.close_calls == 0
    else:
        assert factory.original.terminal_release_complete
        assert factory.original.close_owners == [asyncio.current_task()]
        assert factory.original.entry_calls == (0 if failure == "bind" else 1)
        assert lease.close_calls == (0 if failure == "bind" else 1)
    with pytest.raises(RuntimeError, match="^no active atomic mutation scope$"):
        scope.require_active_uow()


@pytest.mark.parametrize("failed_reset", ["mutation", "custody"])
async def test_token_reset_failure_revokes_borrow_before_close_and_preserves_body_primary(
    monkeypatch, failed_reset
):
    scope, factory, lease = _arrange("body")

    def fail_clear(token):
        raise factory.secondary  # The token was issued; its reset has not run.

    if failed_reset == "mutation":
        monkeypatch.setattr(scope._mutation, "clear", fail_clear)
    else:
        monkeypatch.setattr(
            scope,
            "_custody",
            _FaultingContext(scope._custody, factory.secondary, operation="reset"),
        )

    def denied_during_close(original):
        pending = _pending(factory)
        assert len(pending) == 1 and pending[0].live is False
        with pytest.raises((PermissionError, RuntimeError)):
            scope.require_lease_in_uow(original)

    lease.before_close = denied_during_close

    async def own_context():
        with pytest.raises(RuntimeError) as caught:
            async with scope.open():
                raise factory.primary
        assert caught.value is factory.primary
        with pytest.raises((PermissionError, RuntimeError)):
            scope.require_lease_in_uow(factory.original)

    # A failed token reset stays in its actual owner task's context. Do not
    # reach into global mutation ContextVars to repair another task's state.
    owner = asyncio.create_task(own_context())
    await owner
    assert factory.original.close_owners == [owner]
    assert factory.original.terminal_release_complete and lease.exit_calls == 1
    retained = _pending(factory)
    assert len(retained) == 1 and retained[0].original is factory.original
    assert retained[0].lease is lease and retained[0].live is False
    assert factory.primary.__notes__


@pytest.mark.parametrize("bound", [False, True], ids=["unbound-allocation", "bound-original"])
async def test_failed_close_and_retention_callback_keep_exact_protocol_lifetime(bound):
    scope, factory, lease = _arrange("body" if bound else "bind")
    factory.close_denied = True
    lease.retain_denied = True
    with pytest.raises(RuntimeError) as caught:
        async with scope.open():
            assert bound
            raise factory.primary
    assert caught.value is factory.primary
    assert factory.calls == 1 and not factory.original.terminal_release_complete
    assert lease.exit_calls == 0
    assert lease.retained == (factory.original,)
    assert factory.original.close_owners
    assert all(owner is asyncio.current_task() for owner in factory.original.close_owners)
    retained = _pending(factory)
    assert len(retained) == 1
    assert retained[0].original is factory.original and retained[0].lease is lease
    assert retained[0].live is False
    assert factory.primary.__notes__


async def test_lease_exit_failure_keeps_diagnostic_lifetime_and_body_primary():
    scope, factory, lease = _arrange("lease_exit")
    with pytest.raises(RuntimeError) as caught:
        async with scope.open():
            raise factory.primary
    assert caught.value is factory.primary
    assert factory.original.terminal_release_complete and lease.exit_calls == 1
    retained = _pending(factory)
    assert len(retained) == 1 and retained[0].lease is lease
    assert retained[0].original is factory.original and retained[0].live is False


async def test_factory_identity_cannot_be_substituted_by_equal_looking_protocol_factory():
    scope, factory, lease = _arrange()
    other = _Factory()
    assert other == factory and other is not factory
    scope.require_uow_factory(factory)
    with pytest.raises(TypeError, match="^owner_lockout_scope_factory_mismatch$"):
        scope.require_uow_factory(other)
    with pytest.raises(TypeError, match="^owner_lockout_scope_factory_mismatch$"):
        module.InstallationOwnedMutationScope(other, _Authority(factory))
    assert factory.calls == other.calls == lease.exit_calls == 0
```

ROOT command (protocol-only; no native fixture):

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider tests/unit/transactions/test_installation_mutation_scope_failures.py
```

## One isolated exhausted-close probe using the accepted native fixture

This is the existing `owner_lockout_terminal_probe` pattern with the operation
changed to the new scope and the loss injected inside genuine `Connection.commit`.
It uses `issued_install.__wrapped__` and `lockout_case.__wrapped__` exactly as the
accepted probe does. It creates no independent engine or cleanup handle. The
child exits holding the exact native/lock/original/factory; fixture teardown
refuses disposal and unlink. The parent records held-until-exit, never successful
cleanup. This case must not run inline in the main pytest process.

New `tests/fixtures/installation_mutation_terminal_probe.py`:

```python
"""One isolated unknown-commit/exhausted-close boundary; exact resources stay rooted."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from threading import get_ident
from types import SimpleNamespace

_PROBE_ROOTS = []


async def _probe(root):
    import pytest
    from sqlalchemy.engine import Connection
    from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
        AsyncUnitOfWork,
        AsyncUnitOfWorkFactory,
    )
    from tuntun_core.adapters.sqlcipher.connection import (
        QualifiedSQLCipherConnection,
        _registry_snapshot,
    )
    from tuntun_core.deploy.installation_ownership import _POSITIVE_QUARANTINE
    from tuntun_core.deploy.owner_lockout_scope import _ClosedEnrollmentLease
    from tuntun_core.services.transactions import installation_mutation_scope as scope_module

    from tests.fixtures.owner_lockout_custody import (
        OWNER_LOCKOUT_CUSTODY,
        owner_custody_for,
        require_owner_observation,
    )
    from tests.integration.deploy.test_installation_ownership_lifecycle import issued_install
    from tests.integration.storage.test_owner_lockout_closed_scope import _authority
    from tests.owner_lockout_support import lockout_case

    patch = pytest.MonkeyPatch()
    _PROBE_ROOTS.append(patch)
    installation = issued_install.__wrapped__(root, patch)
    generator = lockout_case.__wrapped__(installation, patch, SimpleNamespace())
    _PROBE_ROOTS.append((installation, generator))
    case = await generator.__anext__()
    custody = owner_custody_for(case.factory)
    _PROBE_ROOTS.append((case, custody, asyncio.current_task()))
    require_owner_observation(custody)
    scope = scope_module.InstallationOwnedMutationScope(case.factory, _authority(case))
    initial_originals = len(custody["originals"])
    primary = RuntimeError("synthetic_unknown_commit_response_lost_with_native_held")
    close_error = RuntimeError("synthetic_exact_native_close_denied")
    issued, leases, close_calls, native_calls, exits = [], [], [], [], []
    state = dict(terminal=None, commit_hits=0)
    make = AsyncUnitOfWorkFactory.__call__
    bind = _ClosedEnrollmentLease.bind_original
    commit = Connection.commit
    aclose = AsyncUnitOfWork.aclose
    base_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    lease_exit = _ClosedEnrollmentLease.__exit__

    def observe_make(factory):
        original = make(factory)
        if factory is case.factory:
            issued.append(original)
        return original

    def observe_bind(lease, original):
        result = bind(lease, original)
        if any(item is original for item in issued):
            assert original.transaction_outcome is None
            leases.append(lease)
        return result

    def commit_then_raise(connection):
        result = commit(connection)
        if issued and connection is issued[0]._sync.connection:
            assert issued[0].transaction_outcome.state == "unknown"
            state["commit_hits"] += 1
            state["terminal"] = issued[0]._sync._native_terminal
            raise primary
        return result

    def deny_exact_native_close(native):
        terminal = state["terminal"]
        if terminal is not None and native is terminal.native:
            assert get_ident() == terminal.thread
            native_calls.append(native)
            raise close_error
        return base_close(native)

    async def observe_close(original):
        if issued and original is issued[0]:
            close_calls.append((original, asyncio.current_task()))
        return await aclose(original)

    def observe_exit(lease, kind, error, traceback):
        if any(item is lease for item in leases):
            exits.append(lease)
        return lease_exit(lease, kind, error, traceback)

    patch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_make)
    patch.setattr(_ClosedEnrollmentLease, "bind_original", observe_bind)
    patch.setattr(Connection, "commit", commit_then_raise)
    patch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", deny_exact_native_close)
    patch.setattr(AsyncUnitOfWork, "aclose", observe_close)
    patch.setattr(_ClosedEnrollmentLease, "__exit__", observe_exit)
    _PROBE_ROOTS.append(
        (scope, state, issued, leases, close_calls, native_calls, exits, primary, close_error)
    )

    with pytest.raises(RuntimeError) as caught:
        async with scope.open() as original:
            assert scope.require_lease_in_uow(original) is leases[0]
            await original.commit()
    assert caught.value is primary
    assert state["commit_hits"] == 1
    assert len(issued) == len(leases) == 1 and exits == []
    original, lease = issued[0], leases[0]
    terminal = state["terminal"]
    native, guard = terminal.native, terminal.guard
    owner = asyncio.current_task()
    assert close_calls == [(original, owner)] * 3
    assert len(native_calls) >= 3 and all(item is native for item in native_calls)
    assert custody["originals"][initial_originals:] == [(original, owner)]
    assert original._task_owner is owner and original._sync._native_terminal is terminal
    assert original.transaction_outcome.state == "unknown"
    assert not original.transaction_outcome.exit_complete
    assert not original.terminal_release_complete and not terminal.complete
    assert case.factory._active_owner is owner and case.factory._transaction_lock.locked()
    assert case.factory.terminal_cleanup_quarantined
    assert case.factory._terminal_quarantine_original is original
    assert lease._original is original and lease._denied and lease._store is not None
    assert any(item is lease._positive for item in _POSITIVE_QUARANTINE)
    assert lease._positive._owner is lease
    assert native._path_guard is guard and not guard.reservation.released
    assert not guard._registry_released and not guard._closed
    assert _registry_snapshot(custody["paths"][0]) is not None
    assert any(item is native and saved is guard for item, saved in custody["native_connections"])
    pending = [
        lifetime
        for lifetime in scope_module._PENDING_INSTALLATION_CUSTODY
        if lifetime.factory is case.factory
    ]
    assert len(pending) == 1
    assert pending[0].original is original and pending[0].lease is lease
    assert pending[0].live is False
    with pytest.raises(RuntimeError, match="^no active atomic mutation scope$"):
        scope.require_lease_in_uow(original)
    with pytest.raises(RuntimeError, match="^sqlcipher_terminal_cleanup_quarantined$"):
        case.factory()
    assert len(issued) == 1
    with pytest.raises(RuntimeError, match="^owner_fixture_original_release_incomplete$"):
        require_owner_observation(custody)

    # Supply the genuine operation primary to the unmodified fixture finalizer.
    # It must retain native resources and paths instead of manufacturing release.
    with pytest.raises(RuntimeError) as finalizer:
        await generator.athrow(primary)
    assert finalizer.value is primary
    assert any(item is custody for item in OWNER_LOCKOUT_CUSTODY)
    assert not custody["factory_closed"] and not custody["engine_closed"]
    assert custody["shutdowns"] == []
    assert custody["errors"][-1].args == ("owner_fixture_original_release_incomplete",)
    assert any(note.startswith("owner_fixture_cleanup_retained:") for note in primary.__notes__)
    assert case.factory._terminal_quarantine_original is original
    assert any(item is lease._positive for item in _POSITIVE_QUARANTINE)
    assert not original.terminal_release_complete and native._path_guard is guard
    assert custody["paths"][0].is_file() and exits == []
    assert pending[0] in scope_module._PENDING_INSTALLATION_CUSTODY
    _PROBE_ROOTS.append((original, lease, terminal, native, guard, owner, finalizer.value, pending))
    return {
        "scenario": "installation_unknown_commit_close_held",
        "pid": os.getpid(),
        "pgid": os.getpgrp(),
        "database": str(custody["paths"][0]),
        "commit_hits": state["commit_hits"],
        "close_attempts": len(close_calls),
        "issued_originals": len(issued),
        "lease_exit_calls": len(exits),
        "outcome": original.transaction_outcome.state,
        "held_until_exit": True,
        "cleanup_complete": False,
    }


if __name__ == "__main__":
    (argument,) = sys.argv[1:]
    directory = Path(argument)
    assert directory.is_absolute() and directory.is_dir()
    report = asyncio.run(_probe(directory))
    print(json.dumps(report), flush=True)
```

New `tests/integration/storage/test_installation_mutation_scope_terminal.py`:

```python
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

_PROBE_MODULE = "tests.fixtures.installation_mutation_terminal_probe"


def test_unknown_commit_exhausted_close_retains_exact_scope_resources(tmp_path):
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join(str(Path(item).resolve()) for item in sys.path)
    with subprocess.Popen(
        [sys.executable, "-B", "-m", _PROBE_MODULE, str(tmp_path.resolve())],
        cwd=Path(__file__).resolve().parents[3],
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=False,
    ) as child:
        try:
            stdout, stderr = child.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            child.kill()
            stdout, stderr = child.communicate(timeout=5)
            pytest.fail(f"installation terminal custody child timed out\n{stdout}\n{stderr}")
        assert child.poll() == child.returncode == 0, f"{stdout}\n{stderr}"
        lines = [line for line in stdout.splitlines() if line.startswith("{")]
        assert len(lines) == 1, f"{stdout}\n{stderr}"
        report = json.loads(lines[0])
        database = Path(report.pop("database"))
        database.relative_to(tmp_path.resolve())
        assert report == {
            "scenario": "installation_unknown_commit_close_held",
            "pid": child.pid,
            "pgid": os.getpgrp(),
            "commit_hits": 1,
            "close_attempts": 3,
            "issued_originals": 1,
            "lease_exit_calls": 0,
            "outcome": "unknown",
            "held_until_exit": True,
            "cleanup_complete": False,
        }
    # The process exited with these held resources; this is not successful
    # fixture cleanup and the test performs no quarantine or native-state repair.
    assert database.is_file()
```

ROOT command within the same process-group/scratch-space supervisor:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider --basetemp="$scope_scratch/terminal" tests/integration/storage/test_installation_mutation_scope_terminal.py
```

## Bounded review/run inventory

- First module: three native cases (two lifecycle outcomes, one genuine phase-5 borrow).
- Boundaries module: six native cases (one bounded denial sequence, three primary
  failure boundaries, two unknown-commit outcome paths).
- Unit failure module: eleven protocol-only cases with no native proof claim.
- Terminal module: one native case in the accepted isolated subprocess pattern.

Do not add these across broad family writer/builders yet. ROOT should run the
new three-case native slice first, then the unit cases, then each native boundary
module once when justified by that slice. Existing mutation-scope compatibility
tests and existing current-scope/current-qualification tests are the relevant
regression set; no full-suite or wide failure cross-product is proposed.

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider --basetemp="$scope_scratch/regression" tests/unit/transactions/test_mutation_scope.py tests/integration/storage/test_owner_lockout_current_scope.py tests/integration/storage/test_owner_lockout_current_qualification.py
```

The complete source above was inspected only. No Python, imports, pytest, mypy,
ruff, formatter, Git write, native execution, network request, installed-database
operation or cleanup was run by this drafting agent.
