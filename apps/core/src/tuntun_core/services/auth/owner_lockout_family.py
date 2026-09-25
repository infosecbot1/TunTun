"""Read current family recovery qualification in the caller's held original."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, cast
from uuid import UUID

from tuntun_core.services.auth.owner_lockout_ports import (
    ActiveInstallationCustodyPort,
    ClosedEnrollmentLease,
    OwnerLockoutUnitOfWork,
    OwnerLockoutUnitOfWorkFactory,
)
from tuntun_core.services.auth.owner_lockout_records import OwnerLockoutQualificationV1
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class OwnerLockoutFamilyQualificationGuard:
    def __init__(
        self,
        factory: OwnerLockoutUnitOfWorkFactory,
        custody: ActiveInstallationCustodyPort,
        clock: ClockPort,
    ) -> None:
        if not callable(factory) or not callable(getattr(clock, "now", None)):
            raise TypeError("owner_lockout_factory_and_clock_required")
        if not callable(getattr(custody, "require_uow_factory", None)) or not callable(
            getattr(custody, "require_lease_in_uow", None)
        ):
            raise TypeError("owner_lockout_active_custody_required")
        custody.require_uow_factory(factory)
        self._factory, self._custody, self._clock = factory, custody, clock

    def require_uow_factory(self, factory: object) -> None:
        if factory is not self._factory:
            raise TypeError("owner_lockout_factory_mismatch")
        self._custody.require_uow_factory(factory)

    def _require_same_lease(
        self,
        original: OwnerLockoutUnitOfWork,
        lease: ClosedEnrollmentLease,
    ) -> None:
        if self._custody.require_lease_in_uow(original) is not lease:
            raise PermissionError("owner_lockout_active_custody_changed")

    async def require_lockout_recovery_qualified_in_uow(
        self,
        uow: IdentityUnitOfWork,
        *,
        household_id: UUID,
        owner_subject_id: UUID,
        now: datetime,
    ) -> OwnerLockoutQualificationV1:
        if any(
            type(identifier) is not UUID or identifier.int == 0
            for identifier in (household_id, owner_subject_id)
        ):
            raise TypeError("owner_lockout_exact_identity_required")
        supplied_time = utc_storage(now)
        original = cast(OwnerLockoutUnitOfWork, uow)
        lease = self._custody.require_lease_in_uow(original)
        started_at = utc_storage(self._clock.now())
        if started_at < supplied_time:
            raise PermissionError("owner_lockout_family_clock_regressed")

        scope = await lease.require_current_scope_in_uow(
            original,
            household_id=household_id,
            owner_subject_id=owner_subject_id,
        )
        self._require_same_lease(original, lease)
        qualification = await original.owner_lockout.require_current_qualification_in_uow(
            scope, now=now
        )
        self._require_same_lease(original, lease)
        if type(qualification) is not OwnerLockoutQualificationV1:
            raise TypeError("owner_lockout_exact_qualification_required")

        # Reread using the already-held lease; never acquire a second lock/writer.
        await lease.require_scope_in_uow(original, scope)
        self._require_same_lease(original, lease)
        finished_at = utc_storage(self._clock.now())
        if finished_at < started_at:
            raise PermissionError("owner_lockout_family_clock_regressed")
        return qualification
