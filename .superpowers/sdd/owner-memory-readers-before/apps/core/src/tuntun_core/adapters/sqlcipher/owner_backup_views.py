"""Owner-authorized SQL backup-list reads."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_contracts.ports import ClockPort
from tuntun_core.api.lifecycle_dtos import (
    BackupFilter,
    BackupIntegrityState,
    BackupLifecycleState,
    BackupListView,
    BackupSummaryView,
    LifecycleCountBand,
    LifecycleSizeBand,
)
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle

from .async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
from .owner_backup_snapshots import BackupSnapshot, list_backup_snapshots
from .owner_backup_tokens import BackupPageBoundary, BackupTokenCipher
from .owner_metadata_views import OwnerMetadataAuthority

_PAGE_SIZE = 100
_UNAVAILABLE = "owner_backup_unavailable"


def _utc(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError("owner backup reads require aware UTC time")
    return value.astimezone(UTC)


def _size_band(size: int) -> LifecycleSizeBand:
    if size <= 16 << 20:
        return "small"
    if size <= 128 << 20:
        return "medium"
    return "large"


def _chunk_band(chunks: int) -> LifecycleCountBand:
    if chunks == 1:
        return "single"
    if chunks <= 10:
        return "few"
    return "many"


class SqlOwnerBackupReader:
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
            raise TypeError("owner backup composition is incomplete")
        self._household_id = household_id
        self._factory = async_uow_factory
        self._clock = clock
        self._authority = authority
        self._tokens = BackupTokenCipher(
            keys.profile.root_key,
            source_key_id=keys.profile.key_id,
            household_id=household_id,
        )

    def _context(self, context: OwnerRequestContext) -> None:
        if (
            type(context) is not OwnerRequestContext
            or type(context.principal) is not AdminSessionPrincipal
        ):
            raise TypeError("owner backup reads require exact owner context")
        principal = context.principal
        AdminSessionPrincipal.model_validate(principal.model_dump(mode="python"), strict=True)
        OwnerRequestContext(
            principal=principal,
            lan_origin_generation=context.lan_origin_generation,
        )
        for value in (
            principal.admin_session_id,
            principal.household_id,
            principal.subject_id,
        ):
            if type(value) is not UUID:
                raise TypeError("owner backup reads require exact principal UUIDs")
        for epoch in (
            principal.owner_generation,
            principal.profile_version,
            principal.session_version,
        ):
            if type(epoch) is not int or epoch < 1:
                raise TypeError("owner backup reads require exact principal epochs")
        for timestamp in (
            principal.authenticated_at,
            principal.idle_expires_at,
            principal.absolute_expires_at,
        ):
            _utc(timestamp)
        if principal.household_id != self._household_id:
            raise PermissionError("owner_backup_household_mismatch")

    async def _authorize(
        self,
        uow: AsyncUnitOfWork,
        context: OwnerRequestContext,
    ) -> None:
        now = _utc(self._clock.now())
        current = await self._authority.require_current_in_uow(uow, context, now)
        if type(current) is not OwnerRequestContext or current != context:
            raise PermissionError("owner_read_authority_mismatch")
        principal = current.principal
        if not (
            principal.authenticated_at
            <= now
            < min(principal.idle_expires_at, principal.absolute_expires_at)
        ):
            raise PermissionError("owner_read_authority_expired")

    def _summary(
        self,
        context: OwnerRequestContext,
        row: BackupSnapshot,
    ) -> BackupSummaryView:
        (
            backup_id,
            label,
            state,
            integrity,
            created_at,
            completed_at,
            size,
            chunks,
            public_hash,
        ) = row
        if (size is None) is not (chunks is None) or (size is None) is not (label is None):
            raise ValueError("backup public metadata coherence failure")
        return BackupSummaryView(
            backup_handle=self._tokens.seal_handle(context, backup_id),
            confirmation_label=label,
            state=cast(BackupLifecycleState, state),
            created_at=created_at,
            completed_at=completed_at,
            expires_at=None,
            size_band=None if size is None else _size_band(size),
            chunk_count_band=None if chunks is None else _chunk_band(chunks),
            integrity_state=cast(BackupIntegrityState, integrity),
            manifest_hash_hex=public_hash,
        )

    async def backups(
        self,
        context: OwnerRequestContext,
        filters: BackupFilter,
    ) -> BackupListView:
        self._context(context)
        if type(filters) is not BackupFilter:
            raise TypeError("backup filter must be exact")
        if filters.cursor is not None and type(filters.cursor) is not str:
            raise TypeError("backup filter fields must be exact")
        BackupFilter.model_validate(filters.model_dump(mode="python"), strict=True)
        async with self._factory() as uow:
            await self._authorize(uow, context)
            boundary = (
                None
                if filters.cursor is None
                else self._tokens.open_cursor(context, filters.cursor)
            )
            try:
                snapshot_data = await uow.run_sync(
                    lambda tx: list_backup_snapshots(
                        tx,
                        household_id=self._household_id,
                        boundary=boundary,
                    )
                )
                returned = snapshot_data[:_PAGE_SIZE]
                summaries = tuple(self._summary(context, row) for row in returned)
                next_cursor = None
                if len(snapshot_data) > _PAGE_SIZE:
                    last = returned[-1]
                    next_cursor = self._tokens.seal_cursor(
                        context,
                        BackupPageBoundary(created_at=last[4], backup_id=last[0]),
                    )
                result = BackupListView(items=summaries, next_cursor=next_cursor)
            except (ValueError, TypeError, OverflowError, SQLAlchemyError) as error:
                raise PermissionError(_UNAVAILABLE) from error
            await uow.rollback()
        return result
