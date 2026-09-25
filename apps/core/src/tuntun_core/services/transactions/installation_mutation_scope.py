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


def _preserve(primary: BaseException | None, secondary: BaseException) -> BaseException:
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

    def require_lease_in_uow(self, uow: OwnerLockoutUnitOfWork) -> ClosedEnrollmentLease:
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
