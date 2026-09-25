"""Complete owner search corpus in one authorized rollback-only snapshot."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_contracts.ports import ClockPort
from tuntun_core.api.owner_admin_dtos import OwnerSearchFilter, OwnerSearchView
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.profile_consent_dtos import ProfileSummaryView
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
from tuntun_core.services.owner_search import (
    OwnerSearchBackupLabel,
    OwnerSearchCatalog,
    OwnerSearchProfileLabel,
    OwnerSearchProviderLabel,
    OwnerSearchRouteLabel,
    project_owner_search,
)

from .async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
from .owner_backup_snapshots import list_owner_search_backups
from .owner_backup_tokens import BackupTokenCipher
from .owner_metadata_snapshots import ProfileSnapshot, select_owner_search_profiles
from .profile_crypto import ProfileCrypto

_UNAVAILABLE = "owner_search_unavailable"


def _utc(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError("search time must be aware UTC")
    return value.astimezone(UTC)


def _fingerprints(context: OwnerRequestContext, filters: OwnerSearchFilter) -> tuple[object, ...]:
    if (
        type(context) is not OwnerRequestContext
        or type(context.principal) is not AdminSessionPrincipal
        or type(filters) is not OwnerSearchFilter
    ):
        raise TypeError("search requires exact context and filter")
    principal = context.principal
    # Equal instants can have unequal UTC offsets; validate representation at every fence.
    for timestamp in (
        principal.authenticated_at,
        principal.idle_expires_at,
        principal.absolute_expires_at,
    ):
        _utc(timestamp)
    values = (
        principal.admin_session_id,
        principal.household_id,
        principal.subject_id,
        principal.owner_generation,
        principal.profile_version,
        principal.session_version,
        principal.access_mode,
        principal.authenticated_at,
        principal.idle_expires_at,
        principal.absolute_expires_at,
        context.lan_origin_generation,
        filters.query,
        filters.limit,
    )
    # Equality alone treats True and 1 as equal; fences must retain scalar types.
    return tuple((type(value), value) for value in values)


class SqlOwnerSearchReader:
    def __init__(
        self,
        *,
        household_id: UUID,
        async_uow_factory: AsyncUnitOfWorkFactory,
        clock: ClockPort,
        keys: Task1IdentityKeyBundle,
        authority: ProductionOwnerPasskeyAuthService,
        catalog: OwnerSearchCatalog,
    ) -> None:
        if (
            type(household_id) is not UUID
            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
            or type(keys) is not Task1IdentityKeyBundle
            or type(authority) is not ProductionOwnerPasskeyAuthService
            or type(catalog) is not OwnerSearchCatalog
            or not isinstance(clock, ClockPort)
        ):
            raise TypeError("search composition is incomplete")
        authority.require_uow_factory(async_uow_factory)
        catalog.__post_init__()
        self._catalog = OwnerSearchCatalog(
            tuple(
                OwnerSearchRouteLabel(row.route_id, row.english_label, row.hindi_label)
                for row in catalog.routes
            ),
            tuple(OwnerSearchProviderLabel(row.provider, row.label) for row in catalog.providers),
        )
        self._household_id = household_id
        self._factory = async_uow_factory
        self._clock = clock
        self._authority = authority
        self._crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
        self._tokens = BackupTokenCipher(
            keys.profile.root_key, source_key_id=keys.profile.key_id, household_id=household_id
        )

    def _context(self, context: OwnerRequestContext) -> OwnerRequestContext:
        if (
            type(context) is not OwnerRequestContext
            or type(context.principal) is not AdminSessionPrincipal
        ):
            raise TypeError("search requires exact owner context")
        principal = AdminSessionPrincipal.model_validate(
            dict(context.principal.__dict__), strict=True
        )
        for value in (principal.admin_session_id, principal.household_id, principal.subject_id):
            if type(value) is not UUID:
                raise TypeError("search requires exact principal UUIDs")
        for epoch in (
            principal.owner_generation,
            principal.profile_version,
            principal.session_version,
        ):
            if type(epoch) is not int or epoch < 1:
                raise TypeError("search requires exact principal epochs")
        for timestamp in (
            principal.authenticated_at,
            principal.idle_expires_at,
            principal.absolute_expires_at,
        ):
            _utc(timestamp)
        if principal.household_id != self._household_id:
            raise ValueError("search household mismatch")
        return OwnerRequestContext(
            principal=principal, lan_origin_generation=context.lan_origin_generation
        )

    def _now_after(self, previous: datetime, context: OwnerRequestContext) -> datetime:
        now = _utc(self._clock.now())
        principal = context.principal
        if not previous <= now < min(principal.idle_expires_at, principal.absolute_expires_at):
            raise ValueError("search clock outside current session or decreasing")
        return now

    async def _authorize(
        self, uow: AsyncUnitOfWork, original: OwnerRequestContext, now: datetime
    ) -> None:
        current = await self._authority.require_sole_current_owner_in_uow(uow, original, now)
        checked = self._context(current)
        marker = OwnerSearchFilter(query="authority")
        if _fingerprints(current, marker) != _fingerprints(original, marker) or checked != original:
            raise ValueError("search authority mismatch")

    async def search(
        self, context: OwnerRequestContext, filters: OwnerSearchFilter
    ) -> OwnerSearchView:
        try:
            fingerprint = _fingerprints(context, filters)
            original = self._context(context)
            copied_filters = OwnerSearchFilter.model_validate(dict(filters.__dict__), strict=True)
            if _fingerprints(original, copied_filters) != fingerprint:
                raise ValueError("search caller reconstruction changed")
            self._catalog.__post_init__()
            async with self._factory() as uow:
                observed_at = self._now_after(original.principal.authenticated_at, original)
                await self._authorize(uow, original, observed_at)
                snapshot_data = await uow.run_sync(
                    lambda tx: (
                        select_owner_search_profiles(tx, self._household_id),
                        list_owner_search_backups(tx, self._household_id),
                    )
                )
                profiles: list[OwnerSearchProfileLabel] = []
                for values in snapshot_data[0]:
                    row = ProfileSnapshot(*values)
                    if (
                        row.household_id != self._household_id
                        or row.active is not True
                        or row.revoked_at is not None
                    ):
                        raise ValueError("search profile scope mismatch")
                    label = self._crypto.open_display_label(
                        row.household_id, row.subject_id, row.version, row.encrypted_display_label
                    )
                    profile = OwnerSearchProfileLabel(row.subject_id, label)
                    ProfileSummaryView(
                        profile_id=row.subject_id,
                        profile_class=ProfileClass(row.profile_class),
                        display_label=label,
                        active=row.active,
                        consent_health="unavailable",
                        updated_at=row.updated_at,
                    )
                    profiles.append(profile)
                backup_labels = tuple(
                    (row[0], row[1]) for row in snapshot_data[1] if row[1] is not None
                )
                if _fingerprints(context, filters) != fingerprint:
                    raise ValueError("search caller changed")
                reauthenticated_at = self._now_after(observed_at, original)
                await self._authorize(uow, original, reauthenticated_at)
                await uow.rollback()
            issue_at = self._now_after(reauthenticated_at, original)
            if _fingerprints(context, filters) != fingerprint:
                raise ValueError("search caller changed")
            backups = tuple(
                OwnerSearchBackupLabel(
                    backup_id, self._tokens.seal_handle(original, backup_id), label
                )
                for backup_id, label in backup_labels
            )
            result = project_owner_search(copied_filters, self._catalog, tuple(profiles), backups)
            self._now_after(issue_at, original)
            if _fingerprints(context, filters) != fingerprint:
                raise ValueError("search caller changed")
            fresh = OwnerSearchView.model_validate(result.model_dump(mode="python"), strict=True)
            # ContractModel normalizes mapping strings. Exact labels were independently
            # validated above and in the projector; restore after strict reconstruction.
            return fresh.model_copy(
                update={
                    "results": tuple(
                        checked.model_copy(update={"label": exact.label})
                        for checked, exact in zip(fresh.results, result.results, strict=True)
                    )
                }
            )
        except (PermissionError, SQLAlchemyError, TypeError, ValueError, OverflowError) as error:
            raise PermissionError(_UNAVAILABLE) from error
