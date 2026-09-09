"""Database-owned context discovery for the installed live-cloud runner."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Any, cast
from uuid import UUID, uuid4

_UNAVAILABLE = "installed_live_cloud_context_unavailable"
_MAX_GENERATION = 9_000_000_000_000_000


@dataclass(frozen=True, repr=False, slots=True)
class InstalledGuestLiveContext:
    """Opaque database-derived scope for one installed guest voice session."""

    household_id: UUID
    device_id: UUID
    context_session_id: UUID
    owner_generation: int

    def __post_init__(self) -> None:
        for value in (self.household_id, self.device_id, self.context_session_id):
            if type(value) is not UUID or value.int == 0:
                raise ValueError(_UNAVAILABLE)
        if (
            type(self.owner_generation) is not int
            or not 1 <= self.owner_generation <= _MAX_GENERATION
        ):
            raise ValueError(_UNAVAILABLE)

    def __repr__(self) -> str:
        return "InstalledGuestLiveContext()"


class InstalledGuestLiveContextResolver:
    """Resolve the sole current household and Reachy without caller-authored scope."""

    def __init__(
        self,
        uow_factory: object,
        *,
        context_id_factory: object = uuid4,
    ) -> None:
        if not callable(uow_factory):
            raise TypeError("installed live cloud UOW factory required")
        if not callable(context_id_factory):
            raise TypeError("installed live cloud context ID factory required")
        self._uow_factory = cast(
            Callable[[], AbstractAsyncContextManager[Any]],
            uow_factory,
        )
        self._context_id_factory = cast(Callable[[], object], context_id_factory)

    async def resolve(self) -> InstalledGuestLiveContext:
        try:
            async with self._uow_factory() as uow:
                context: InstalledGuestLiveContext | None = None
                primary: BaseException | None = None
                try:
                    household_id, device_id, owner_generation = await uow.run_sync(
                        _load_installed_scope
                    )
                    context_id = self._context_id_factory()
                    if type(context_id) is not UUID or context_id.int == 0:
                        raise ValueError(_UNAVAILABLE)
                    context = InstalledGuestLiveContext(
                        household_id=household_id,
                        device_id=device_id,
                        context_session_id=context_id,
                        owner_generation=owner_generation,
                    )
                except BaseException as error:
                    primary = error
                try:
                    await uow.rollback()
                except BaseException as cleanup_error:
                    if primary is None or isinstance(cleanup_error, asyncio.CancelledError):
                        primary = cleanup_error
                    else:
                        primary.add_note("additional installed context rollback failure")
                if primary is not None:
                    raise primary
                if context is None:
                    raise RuntimeError(_UNAVAILABLE)
                return context
        except asyncio.CancelledError:
            raise
        except Exception:
            raise PermissionError(_UNAVAILABLE) from None


def _load_installed_scope(transaction: Any) -> tuple[UUID, UUID, int]:
    owner_rows = transaction.exec_driver_sql(
        "SELECT owner.household_id,owner.subject_id,owner.owner_generation "
        "FROM current_owner_authority AS owner "
        "JOIN households AS household ON household.id=owner.household_id "
        "JOIN subjects AS subject ON subject.household_id=owner.household_id "
        "AND subject.id=owner.subject_id AND subject.profile_class='owner' "
        "AND subject.active=1 AND subject.revoked_at IS NULL "
        "ORDER BY owner.household_id,owner.subject_id LIMIT 2"
    ).fetchall()
    if len(owner_rows) != 1:
        raise PermissionError(_UNAVAILABLE)
    owner_row = tuple(owner_rows[0])
    if len(owner_row) != 3:
        raise PermissionError(_UNAVAILABLE)
    household_id = _canonical_uuid(owner_row[0])
    _canonical_uuid(owner_row[1])
    owner_generation = owner_row[2]
    if (
        type(owner_generation) is not int
        or not 1 <= owner_generation <= _MAX_GENERATION
    ):
        raise PermissionError(_UNAVAILABLE)

    device_rows = transaction.exec_driver_sql(
        "SELECT device.id FROM devices AS device "
        "JOIN households AS household ON household.id=device.household_id "
        "WHERE device.household_id=? AND device.kind='reachy' "
        "AND device.revoked_at IS NULL ORDER BY device.id LIMIT 2",
        (str(household_id),),
    ).fetchall()
    if len(device_rows) != 1:
        raise PermissionError(_UNAVAILABLE)
    device_row = tuple(device_rows[0])
    if len(device_row) != 1:
        raise PermissionError(_UNAVAILABLE)
    return household_id, _canonical_uuid(device_row[0]), owner_generation


def _canonical_uuid(value: object) -> UUID:
    if type(value) is not str:
        raise PermissionError(_UNAVAILABLE)
    try:
        parsed = UUID(value)
    except (AttributeError, TypeError, ValueError):
        raise PermissionError(_UNAVAILABLE) from None
    if parsed.int == 0 or str(parsed) != value:
        raise PermissionError(_UNAVAILABLE)
    return parsed


__all__ = ["InstalledGuestLiveContext", "InstalledGuestLiveContextResolver"]
