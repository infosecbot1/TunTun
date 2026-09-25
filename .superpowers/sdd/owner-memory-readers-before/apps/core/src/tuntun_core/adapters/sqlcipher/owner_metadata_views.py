"""Owner-authorized SQL metadata reads in one rollback-only transaction."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_contracts.ports import ClockPort
from tuntun_core.api.identity_memory_dtos import EnrollmentView
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.profile_consent_dtos import (
    ProfileFilter,
    ProfileListView,
    ProfileSummaryView,
    ProfileView,
)
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle

from .async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
from .owner_metadata_snapshots import (
    EnrollmentSnapshot,
    ProfileSnapshot,
    select_enrollment,
    select_profile,
    select_profiles,
)
from .owner_profile_cursor import ProfileCursorCipher, ProfilePageBoundary
from .profile_crypto import ProfileCrypto

_UNAVAILABLE = "owner_metadata_unavailable"
_POLICY_UNAVAILABLE = "owner_metadata_policy_unavailable"


class OwnerMetadataAuthority(Protocol):
    async def require_current_in_uow(
        self,
        uow: object,
        context: OwnerRequestContext,
        now: datetime,
    ) -> OwnerRequestContext: ...


def _utc(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError("owner metadata requires aware UTC time")
    return value.astimezone(UTC)


def _require_visible(active: bool, revoked_at: datetime | None) -> None:
    if not active or revoked_at is not None:
        raise PermissionError(_POLICY_UNAVAILABLE)


class SqlOwnerMetadataReader:
    def __init__(
        self,
        *,
        household_id: UUID,
        async_uow_factory: AsyncUnitOfWorkFactory,
        clock: ClockPort,
        keys: Task1IdentityKeyBundle,
        authority: OwnerMetadataAuthority,
    ) -> None:
        if (
            type(household_id) is not UUID
            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
            or type(keys) is not Task1IdentityKeyBundle
        ):
            raise TypeError("owner metadata composition is incomplete")
        self._household_id = household_id
        self._factory = async_uow_factory
        self._clock = clock
        self._keys = keys
        self._authority = authority
        self._crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
        self._cursor = ProfileCursorCipher(
            keys.profile.root_key,
            source_key_id=keys.profile.key_id,
            household_id=household_id,
        )

    def _context(self, context: OwnerRequestContext) -> None:
        if (
            type(context) is not OwnerRequestContext
            or type(context.principal) is not AdminSessionPrincipal
        ):
            raise TypeError("owner metadata requires exact owner context")
        principal = context.principal
        AdminSessionPrincipal.model_validate(principal.model_dump(mode="python"), strict=True)
        OwnerRequestContext(
            principal=principal, lan_origin_generation=context.lan_origin_generation
        )
        for value in (principal.admin_session_id, principal.household_id, principal.subject_id):
            if type(value) is not UUID:
                raise TypeError("owner metadata requires exact principal UUIDs")
        for epoch in (
            principal.owner_generation,
            principal.profile_version,
            principal.session_version,
        ):
            if type(epoch) is not int or epoch < 1:
                raise TypeError("owner metadata requires exact principal epochs")
        for timestamp in (
            principal.authenticated_at,
            principal.idle_expires_at,
            principal.absolute_expires_at,
        ):
            _utc(timestamp)
        if principal.household_id != self._household_id:
            raise PermissionError("owner_metadata_household_mismatch")

    async def _authorize(self, uow: AsyncUnitOfWork, context: OwnerRequestContext) -> None:
        now = _utc(self._clock.now())
        current = await self._authority.require_current_in_uow(uow, context, now)
        if type(current) is not OwnerRequestContext or current != context:
            raise PermissionError("owner_read_authority_mismatch")
        principal = current.principal
        if (
            not principal.authenticated_at
            <= now
            < min(principal.idle_expires_at, principal.absolute_expires_at)
        ):
            raise PermissionError("owner_read_authority_expired")

    def _summary(self, row: ProfileSnapshot) -> ProfileSummaryView:
        try:
            return ProfileSummaryView(
                profile_id=row.subject_id,
                profile_class=ProfileClass(row.profile_class),
                display_label=self._crypto.open_display_label(
                    row.household_id,
                    row.subject_id,
                    row.version,
                    row.encrypted_display_label,
                ),
                active=row.active,
                consent_health="unavailable",
                updated_at=row.updated_at,
            )
        except (PermissionError, ValueError, TypeError) as error:
            raise PermissionError(_UNAVAILABLE) from error

    async def profile(self, context: OwnerRequestContext, profile_id: UUID) -> ProfileView:
        self._context(context)
        if type(profile_id) is not UUID:
            raise TypeError("profile ID must be exact UUID")
        async with self._factory() as uow:
            await self._authorize(uow, context)
            try:
                row = await uow.run_sync(
                    lambda tx: select_profile(tx, self._household_id, profile_id)
                )
            except (ValueError, TypeError, SQLAlchemyError) as error:
                raise PermissionError(_UNAVAILABLE) from error
            _require_visible(row.active, row.revoked_at)
            summary = self._summary(row)
            result = ProfileView(
                **summary.model_dump(), created_at=row.created_at, revoked_at=row.revoked_at
            )
            await uow.rollback()
        return result

    async def profiles(
        self, context: OwnerRequestContext, filters: ProfileFilter
    ) -> ProfileListView:
        self._context(context)
        if type(filters) is not ProfileFilter:
            raise TypeError("profile filter must be exact")
        if (
            type(filters.limit) is not int
            or (filters.active is not None and type(filters.active) is not bool)
            or (
                filters.profile_class is not None
                and type(filters.profile_class) is not ProfileClass
            )
        ):
            raise TypeError("profile filter fields must be exact")
        ProfileFilter.model_validate(filters.model_dump(mode="python"), strict=True)
        async with self._factory() as uow:
            await self._authorize(uow, context)
            boundary = (
                None
                if filters.cursor is None
                else self._cursor.open(context, filters, filters.cursor)
            )
            if filters.active is False:
                raise PermissionError(_POLICY_UNAVAILABLE)
            try:
                snapshot_data = await uow.run_sync(
                    lambda tx: select_profiles(tx, self._household_id, filters, boundary),
                )
            except (ValueError, TypeError, SQLAlchemyError) as error:
                raise PermissionError(_UNAVAILABLE) from error
            rows = tuple(ProfileSnapshot(*values) for values in snapshot_data)
            for row in rows:
                _require_visible(row.active, row.revoked_at)
            returned = rows[: filters.limit]
            summaries = tuple(self._summary(row) for row in returned)
            next_cursor = None
            if len(rows) > filters.limit:
                last = returned[-1]
                next_cursor = self._cursor.seal(
                    context,
                    filters,
                    ProfilePageBoundary(last.created_at, last.subject_id),
                )
            result = ProfileListView(profiles=summaries, next_cursor=next_cursor)
            await uow.rollback()
        return result

    async def enrollment(self, context: OwnerRequestContext, enrollment_id: UUID) -> EnrollmentView:
        self._context(context)
        if type(enrollment_id) is not UUID:
            raise TypeError("enrollment ID must be exact UUID")
        async with self._factory() as uow:
            await self._authorize(uow, context)
            try:
                row = await uow.run_sync(
                    lambda tx: select_enrollment(tx, self._household_id, enrollment_id)
                )
            except (ValueError, TypeError, SQLAlchemyError) as error:
                raise PermissionError(_UNAVAILABLE) from error
            _require_visible(row.subject_active, row.subject_revoked_at)
            try:
                result = _enrollment_view(row)
            except (ValueError, TypeError, OverflowError) as error:
                raise PermissionError(_UNAVAILABLE) from error
            await uow.rollback()
        return result


def _enrollment_view(row: EnrollmentSnapshot) -> EnrollmentView:
    if row.has_conflicting_template or (row.expected_template_exists and row.template_id is None):
        raise ValueError("template binding mismatch")
    reminder = hard_expiry = None
    if row.state == "approved":
        if (
            row.synthetic_template_id is None
            or row.template_id is None
            or row.template_created_at is None
            or row.closed_at is None
        ):
            raise ValueError("approved template required")
        if not row.created_at <= row.template_created_at <= row.closed_at:
            raise ValueError("template creation outside enrollment")
        if row.template_revoked_at is not None:
            if row.template_revoked_at < row.closed_at or row.template_expires_at is None:
                raise ValueError("invalid template revocation")
        elif row.profile_class in {ProfileClass.OWNER, ProfileClass.ADULT}:
            if row.template_expires_at is not None:
                raise ValueError("unexpected adult template expiry")
        else:
            hard_expiry = row.template_expires_at
            if hard_expiry != row.closed_at + timedelta(days=365):
                raise ValueError("invalid child template expiry")
            reminder = row.closed_at + timedelta(days=row.reenrollment_days)
            if reminder >= hard_expiry:
                raise ValueError("unsupported child schedule ordering")
    return EnrollmentView(
        enrollment_id=row.enrollment_id,
        profile_id=row.subject_id,
        modality=row.modality,
        state=row.state,
        reenrollment_days=row.reenrollment_days,
        created_at=row.created_at,
        expires_at=row.expires_at,
        closed_at=row.closed_at,
        next_reenrollment_reminder_at=reminder,
        biometric_hard_expires_at=hard_expiry,
    )
