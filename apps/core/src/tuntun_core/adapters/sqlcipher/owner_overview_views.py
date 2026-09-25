"""Household metadata snapshot, checked through rollback and worker cleanup."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_contracts.ports import ClockPort
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.profile_consent_dtos import OverviewView
from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, ProfileClass
from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
from tuntun_core.services.identity.consent import (
    ConsentDenied,
    ConsentLatestAssessment,
    ConsentService,
    applicable_consent_purposes,
)
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork

from .async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
from .owner_overview_snapshots import overview_snapshot_from_data, select_owner_overview

_UNAVAILABLE = "owner_overview_read_unavailable"
_MAX_INTEGER = 2**53 - 1


def _utc(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError(_UNAVAILABLE)
    return value.astimezone(UTC)


class SqlOwnerOverviewReader:
    def __init__(
        self,
        *,
        household_id: UUID,
        async_uow_factory: AsyncUnitOfWorkFactory,
        clock: ClockPort,
        authority: ProductionOwnerPasskeyAuthService,
        consents: ConsentService,
    ) -> None:
        if (
            type(household_id) is not UUID
            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
            or type(authority) is not ProductionOwnerPasskeyAuthService
            or type(consents) is not ConsentService
            or not isinstance(clock, ClockPort)
            or not callable(getattr(clock, "now", None))
        ):
            raise TypeError(_UNAVAILABLE)
        authority.require_uow_factory(async_uow_factory)
        self._household_id = household_id
        self._factory = async_uow_factory
        self._clock = clock
        self._authority = authority
        self._consents = consents

    def _context(self, context: OwnerRequestContext) -> OwnerRequestContext:
        if (
            type(context) is not OwnerRequestContext
            or type(context.principal) is not AdminSessionPrincipal
        ):
            raise TypeError(_UNAVAILABLE)
        principal = context.principal
        if set(principal.__dict__) != set(AdminSessionPrincipal.model_fields):
            raise ValueError(_UNAVAILABLE)
        for value in (principal.admin_session_id, principal.household_id, principal.subject_id):
            if type(value) is not UUID:
                raise TypeError(_UNAVAILABLE)
        for generation in (
            principal.owner_generation,
            principal.profile_version,
            principal.session_version,
        ):
            if type(generation) is not int or not 1 <= generation <= _MAX_INTEGER:
                raise ValueError(_UNAVAILABLE)
        for timestamp in (
            principal.authenticated_at,
            principal.idle_expires_at,
            principal.absolute_expires_at,
        ):
            _utc(timestamp)
        validated = AdminSessionPrincipal.model_validate(
            principal.model_dump(mode="python", warnings=False), strict=True
        )
        if validated != principal or principal.household_id != self._household_id:
            raise PermissionError(_UNAVAILABLE)
        return OwnerRequestContext(
            principal=validated, lan_origin_generation=context.lan_origin_generation
        )

    def _check(
        self,
        context: OwnerRequestContext,
        original: OwnerRequestContext,
        previous: datetime | None = None,
        boundary: datetime | None = None,
    ) -> datetime:
        self._authority.require_uow_factory(self._factory)
        if self._context(context) != original:
            raise PermissionError(_UNAVAILABLE)
        now = _utc(self._clock.now())
        principal = original.principal
        if (
            (previous is not None and now < previous)
            or (boundary is not None and now >= boundary)
            or not principal.authenticated_at
            <= now
            < min(principal.idle_expires_at, principal.absolute_expires_at)
        ):
            raise PermissionError(_UNAVAILABLE)
        return now

    async def _authorize(
        self,
        uow: AsyncUnitOfWork,
        context: OwnerRequestContext,
        original: OwnerRequestContext,
        now: datetime,
    ) -> None:
        current = await self._authority.require_current_in_uow(uow, context, now)
        if self._context(current) != original or self._context(context) != original:
            raise PermissionError(_UNAVAILABLE)

    def _assessment(
        self,
        assessment: ConsentLatestAssessment,
        subject_id: UUID,
        purpose: ConsentPurpose,
        observed_at: datetime,
    ) -> None:
        if type(assessment) is not ConsentLatestAssessment:
            raise TypeError(_UNAVAILABLE)
        assessment.__post_init__()
        if _utc(assessment.observed_at) != observed_at:
            raise ValueError(_UNAVAILABLE)
        if assessment.next_change_at is not None:
            _utc(assessment.next_change_at)
        receipt = assessment.latest_receipt
        if receipt is not None and (
            type(receipt) is not ConsentReceipt
            or receipt.household_id != self._household_id
            or receipt.subject_id != subject_id
            or receipt.purpose is not purpose
        ):
            raise PermissionError(_UNAVAILABLE)

    async def overview(self, context: OwnerRequestContext) -> OverviewView:
        try:
            original = self._context(context)
            self._authority.require_uow_factory(self._factory)
            async with self._factory() as uow:
                authorization_time = self._check(context, original)
                await self._authorize(uow, context, original, authorization_time)
                observed_at = self._check(context, original, authorization_time)
                data = await uow.run_sync(
                    lambda tx: select_owner_overview(tx, self._household_id, observed_at)
                )
                snapshot = overview_snapshot_from_data(data)
                if not any(
                    row.subject_id == original.principal.subject_id
                    and row.active
                    and row.profile_class is ProfileClass.OWNER
                    for row in snapshot.subjects
                ):
                    raise PermissionError(_UNAVAILABLE)
                boundaries = (
                    []
                    if snapshot.next_operation_change_at is None
                    else [_utc(snapshot.next_operation_change_at)]
                )
                attention = False
                identity_uow = cast(IdentityUnitOfWork, uow)
                for subject in snapshot.subjects:
                    if not subject.active:
                        continue
                    for purpose in applicable_consent_purposes(subject.profile_class):
                        assessment = await self._consents.assess_latest_in_uow(
                            identity_uow, subject.subject_id, purpose, observed_at
                        )
                        self._assessment(assessment, subject.subject_id, purpose, observed_at)
                        attention |= assessment.state in {"expired", "authority_changed"}
                        if assessment.next_change_at is not None:
                            boundaries.append(_utc(assessment.next_change_at))
                result = OverviewView(
                    generated_at=observed_at,
                    profile_count=len(snapshot.subjects),
                    active_profile_count=sum(row.active for row in snapshot.subjects),
                    consent_health="needs_attention" if attention else "ok",
                    pending_operation_count=snapshot.pending_operation_count,
                )
                boundary = min(boundaries) if boundaries else None
                terminal_time = self._check(context, original, observed_at, boundary)
                await self._authorize(uow, context, original, terminal_time)
                publication_time = self._check(context, original, terminal_time, boundary)
                await uow.rollback()
            self._check(context, original, publication_time, boundary)
            return OverviewView.model_validate(result.model_dump(mode="python"), strict=True)
        except PermissionError:
            raise
        except (
            ConsentDenied,
            KeyError,
            OverflowError,
            RuntimeError,
            SQLAlchemyError,
            TypeError,
            ValueError,
        ) as error:
            raise PermissionError(_UNAVAILABLE) from error


__all__ = ("SqlOwnerOverviewReader",)
