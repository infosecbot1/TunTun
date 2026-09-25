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
