# Installation-owned mutation scope: complete source proposal

2026-09-24. Markdown only. ROOT owns Python edits and all runtime/native checks.
This implements the custody prerequisite in `owner-lockout-family-custody-design.md`;
it does not change builders, family writers, qualification, routes or onboarding.

## Grounded close semantics

`AsyncUnitOfWork.aclose` calls the exact original's `UnitOfWork.close` on its
existing worker, then releases original task/transaction/result-source ownership.
`UnitOfWork.close -> _terminate` explicitly rolls back an active uncommitted
transaction before native close. A failed commit remains `unknown`: rollback
does not rewrite an outcome whose previous state was already unknown. Therefore
the scope must use existing `lease.close_original`, with a terminal outcome gate;
it must not also call original `__aexit__` or invent a second cleanup task/UoW.

An exception from commit or cancellation remains primary even when close later
observes committed/rolled_back. A normally completed body may finish committed
or rolled_back, because services own commits and an uncommitted scope rolls back.
An unknown/not_started/absent outcome cannot turn a normally entered scope into
success. An entry failure before any native transaction can legitimately have
no outcome; its original primary still propagates after actual release.

The real `AsyncUnitOfWorkFactory.__call__` only allocates an original and does not
enter native SQL. Allocation failure before a returned original therefore has
no new native original to close. Once returned, the exact object is recorded
before `bind_original`; binding is completed before the first native await.

## Exact protocol additions

In `apps/core/src/tuntun_core/services/auth/owner_lockout_ports.py`, extend the
existing factory and lease protocols with these members. The concrete factory
and lease already implement every member; no adapter/deploy edit is required.

```python
class OwnerLockoutUnitOfWorkFactory(Protocol):
    @property
    def terminal_cleanup_quarantined(self) -> bool: ...

    def __call__(self) -> OwnerLockoutUnitOfWork: ...
```

Add to `ClosedEnrollmentLease` (retain all its existing methods):

```python
    @property
    def quarantined(self) -> bool: ...

    def retain_unreleased(self, originals: tuple[object, ...]) -> None: ...
```

Add the narrow read-only borrow port after `ClosedEnrollmentAuthority`:

```python
class ActiveInstallationCustodyPort(Protocol):
    def require_uow_factory(self, factory: object) -> None: ...

    def require_lease_in_uow(
        self, uow: OwnerLockoutUnitOfWork
    ) -> ClosedEnrollmentLease: ...
```

This port belongs here for this slice; a later family guard can import it without
creating a premature guard module or a transactions-to-identity-runtime dependency.
It exposes no registration, release, scope discovery or allow-fallback method.

## Complete new module

Create `apps/core/src/tuntun_core/services/transactions/installation_mutation_scope.py`
with the following complete contents. Imports remain within services/stdlib.

```python
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass
from typing import cast

from tuntun_core.services.auth.owner_lockout_ports import (
    ClosedEnrollmentAuthority,
    ClosedEnrollmentLease,
    OwnerLockoutUnitOfWork,
    OwnerLockoutUnitOfWorkFactory,
)
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
from tuntun_core.services.transactions.mutation_scope import (
    MutationScopeAuthority,
    MutationScopeToken,
)
from tuntun_core.services.transactions.protocols import TransactionOutcome


def _preserve(
    primary: BaseException | None, secondary: BaseException
) -> BaseException:
    if primary is None:
        return secondary
    if secondary is not primary:
        try:  # noqa: SIM105 - diagnostics cannot interrupt custody retention.
            BaseException.add_note(primary, "additional installation mutation cleanup failure")
        except BaseException:
            pass
    return primary


@dataclass(slots=True, eq=False)
class _CustodyLifetime:
    factory: OwnerLockoutUnitOfWorkFactory
    lease: ClosedEnrollmentLease
    original: OwnerLockoutUnitOfWork | None = None
    record: _InstallationCustody | None = None
    live: bool = False


@dataclass(frozen=True, slots=True, eq=False)
class _InstallationCustody:
    factory: OwnerLockoutUnitOfWorkFactory
    original: OwnerLockoutUnitOfWork
    owner: asyncio.Task[object]
    lease: ClosedEnrollmentLease
    lifetime: _CustodyLifetime


# Register before original allocation/binding. This also roots an unbound
# allocation if close or the lease's retention callback itself fails.
_PENDING_INSTALLATION_CUSTODY: list[_CustodyLifetime] = []


class InstallationOwnedMutationScope:
    def __init__(
        self,
        factory: OwnerLockoutUnitOfWorkFactory,
        authority: ClosedEnrollmentAuthority,
    ) -> None:
        if not callable(factory):
            raise TypeError("owner_lockout_factory_required")
        authority.require_uow_factory(factory)
        self._factory = factory
        self._installation_authority = authority
        self._mutation = MutationScopeAuthority(factory, kind="identity")
        self._custody: ContextVar[_InstallationCustody | None] = ContextVar(
            "tuntun_active_installation_mutation_custody", default=None
        )

    def require_uow_factory(self, factory: object) -> None:
        if factory is not self._factory:
            raise TypeError("owner_lockout_scope_factory_mismatch")

    def require_active_uow(self) -> IdentityUnitOfWork:
        # Preserve existing same-raw-factory mutation authority semantics.
        # Family authorization additionally requires require_lease_in_uow.
        return cast(IdentityUnitOfWork, self._mutation.require_active_uow())

    def require_lease_in_uow(
        self, uow: OwnerLockoutUnitOfWork
    ) -> ClosedEnrollmentLease:
        if self._mutation.require_active_uow() is not uow:
            raise PermissionError("owner_lockout_active_custody_required")
        record = self._custody.get()
        owner = asyncio.current_task()
        if (
            type(record) is not _InstallationCustody
            or owner is None
            or record.owner is not owner
            or record.factory is not self._factory
            or record.original is not uow
            or record.lifetime.record is not record
            or record.lifetime.factory is not self._factory
            or record.lifetime.original is not uow
            or record.lifetime.lease is not record.lease
            or record.lifetime.live is not True
            or record.lease.quarantined
            or self._factory.terminal_cleanup_quarantined
            or uow.terminal_release_complete
        ):
            raise PermissionError("owner_lockout_active_custody_required")
        outcome = uow.transaction_outcome
        if (
            type(outcome) is not TransactionOutcome
            or outcome.state != "active"
            or outcome.exit_complete
        ):
            raise PermissionError("owner_lockout_active_custody_required")
        return record.lease

    @asynccontextmanager
    async def open(self) -> AsyncIterator[IdentityUnitOfWork]:
        # A copied/nested mutation is rejected before acquisition/allocation.
        self._mutation.reject_active()
        lease = self._installation_authority.acquire()
        lease_entered = False
        lifetime: _CustodyLifetime | None = None
        registered = False
        original: OwnerLockoutUnitOfWork | None = None
        bound = False
        entered = False
        mutation_token: MutationScopeToken | None = None
        custody_token: Token[_InstallationCustody | None] | None = None
        primary: BaseException | None = None
        try:
            obtained = lease.__enter__()
            lease_entered = True
            if obtained is not lease:
                raise RuntimeError("owner_lockout_exact_lease_required")
            lifetime = _CustodyLifetime(self._factory, lease)
            _PENDING_INSTALLATION_CUSTODY.append(lifetime)
            registered = True
            original = self._factory()
            lifetime.original = original
            lease.bind_original(original)
            bound = True
            obtained_original = await original.__aenter__()
            entered = True
            if obtained_original is not original:
                raise RuntimeError("owner_lockout_exact_original_required")
            owner = asyncio.current_task()
            if owner is None:
                raise RuntimeError("owner_lockout_original_task_required")
            record = _InstallationCustody(self._factory, original, owner, lease, lifetime)
            lifetime.record = record
            custody_token = self._custody.set(record)
            mutation_token = self._mutation.activate(original)
            lifetime.live = True
            yield original
        except BaseException as error:
            primary = error

        # A copied record cannot borrow during termination, even if token reset
        # fails. Both resets are attempted before the first original close.
        if lifetime is not None:
            lifetime.live = False
        tokens_cleared = True
        if mutation_token is not None:
            try:
                self._mutation.clear(mutation_token)
            except BaseException as error:
                tokens_cleared = False
                primary = _preserve(primary, error)
        if custody_token is not None:
            try:
                self._custody.reset(custody_token)
            except BaseException as error:
                tokens_cleared = False
                primary = _preserve(primary, error)

        released_or_absent = original is None
        if original is not None:
            if bound:
                try:
                    close_error = await lease.close_original(original, primary)
                    if close_error is not None:
                        primary = _preserve(primary, close_error)
                except BaseException as error:
                    primary = _preserve(primary, error)
            else:
                # Binding failed before native entry. Close this returned exact
                # allocation directly; do not pass an unbound object to the lease.
                for _ in range(3):
                    try:
                        if original.terminal_release_complete:
                            break
                        await original.aclose()
                    except BaseException as error:
                        primary = _preserve(primary, error)
            try:
                released_or_absent = original.terminal_release_complete is True
            except BaseException as error:
                primary = _preserve(primary, error)
            if not released_or_absent:
                primary = _preserve(
                    primary, RuntimeError("owner_lockout_original_cleanup_incomplete")
                )
                try:
                    lease.retain_unreleased((original,))
                except BaseException as error:
                    primary = _preserve(primary, error)
                # No lease __exit__: the process-rooted lifetime owns exact
                # lease/original/factory even if retain_unreleased raised.
            elif entered:
                try:
                    outcome = original.transaction_outcome
                    if (
                        type(outcome) is not TransactionOutcome
                        or not outcome.exit_complete
                        or outcome.state not in {"committed", "rolled_back"}
                    ):
                        primary = _preserve(
                            primary, RuntimeError("owner_lockout_terminal_outcome_unresolved")
                        )
                except BaseException as error:
                    primary = _preserve(primary, error)

        lease_exited = False
        if lease_entered and released_or_absent:
            try:
                lease.__exit__(
                    None if primary is None else type(primary),
                    primary,
                    None if primary is None else primary.__traceback__,
                )
                lease_exited = not lease.quarantined
            except BaseException as error:
                primary = _preserve(primary, error)
        if registered and lifetime is not None and tokens_cleared and lease_exited:
            try:
                # eq=False means removal compares these private records by identity.
                _PENDING_INSTALLATION_CUSTODY.remove(lifetime)
            except BaseException as error:
                primary = _preserve(primary, error)
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)
```

## Why these lifecycle details are necessary

- The pending registry owns only actual lifecycle objects and is registered before
  a factory returns an allocation. Successful paths remove their entry after both
  native close and lease exit. Failed physical/terminal cleanup leaves the entry
  strongly rooted, analogous to existing positive-lease quarantine; it does not
  manufacture a second native handle or imply that resources were released.
- Factory failure before return leaves `original=None`; this has no new native
  original because the verified real factory performs no entry. Binding failure
  leaves an explicitly retained returned allocation and invokes its real `aclose`.
  No `terminal_release_complete=True` assignment or invented outcome occurs.
- A bound original always closes through the existing lease. Its normal incomplete
  close path already quarantines exact original/factory. The registry additionally
  roots unexpected failures of that cleanup/retention operation. If release is
  unproved, no lease exit is invoked, so an exception cannot unlock filesystem
  custody merely because a `finally` block ran.
- Both publication tokens are cleared before close. A frozen record's separate
  lifetime is revoked first, which denies borrowing even under injected token-reset
  failure. Such a failure propagates and retains the diagnostic lifetime entry;
  it never authorizes a terminating original. No broad mutation-context reset or
  attempt to repair another task's ContextVars is made.
- This scope uses the exact raw factory as `MutationScopeAuthority` identity.
  A plain same-factory scope still satisfies generic mutation authority semantics,
  but cannot provide the private live custody record. Child-task context copies,
  a second original, equal-looking objects, exited/released originals and
  post-commit borrowing all deny.
- All awaited close work stays in the original asyncio task. `BaseException`
  captures cancellation without replacing it; secondary failures add a bounded
  note and cannot supersede the primary. The scope does not uncancel, spawn cleanup
  tasks, read back an unknown commit or retry a family mutation.
- No current installation/context/provenance/closed-state reader runs at entry.
  The later guard authenticates these on the already-held original. This scope
  adds ownership serialization only, leaving authorization in actual writers.

## Review points and finite test seams

Use existing `tests/unit/transactions/test_mutation_scope.py` task/nesting/factory
cases with a custody-aware fixture. Avoid wrapping the real raw factory in a
`CountedFactory` when testing real `ClosedEnrollmentAuthority`: its identity check
deliberately requires the original factory. Observe its existing genuine factory
with the owner custody harness instead.

For native checks, reuse `tests/fixtures/owner_lockout_custody.py`, the closed-scope
test's `_authority` and existing terminal probes. Let this new scope own the
original; do not place `owner_original()` around it and accidentally create a
second writer. Invoke the test coroutine through `_canonical_await` and use the
custody registry to inspect allocation/entry/release order and exact originals.

Finite checks should establish:

1. Lease enter -> one raw allocation -> bind -> actual native entry -> activation
   -> body -> token revocation -> original close -> lease exit. Successful explicit
   commit and normal no-commit rollback retain distinct genuine outcomes. No
   installed context/current-scope/qualification method runs at entry.
2. Borrow returns the exact held lease only for the same task/original/factory while
   transaction outcome is active; plain same-factory mutation, child copied context,
   nested scope and post-exit/post-commit calls deny before any new native work.
3. Real allocation/bind/entry failures preserve primary and show the exact returned
   allocation positively released or still retained. Inject activation/token-reset
   errors before their real operations to exercise cleanup without inventing
   impossible partially-returned ContextVar tokens.
4. Existing original terminal probe failures preserve cancellation/body/commit
   primary; incomplete original close leaves the positive lease and pending
   lifetime held. Unknown outcomes never yield a successful scope result and no
   second original is allocated. Do not clear production quarantine in tests;
   reuse existing bounded terminal-probe isolation/observation.

The small pending registry is an intentional implementation addition to the design:
the existing positive lease roots a **bound** original, but cannot root an original
whose bind failed before assignment. It closes that concrete custody gap without
moving adapter internals into services or changing existing lease bind semantics.
