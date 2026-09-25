"""Owner search reader callable real-authority scaffold."""

from __future__ import annotations

from uuid import UUID

from tuntun_contracts.ports import ClockPort
from tuntun_core.api.owner_admin_dtos import OwnerSearchFilter, OwnerSearchView
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
from tuntun_core.services.owner_search import OwnerSearchCatalog, project_owner_search

from .async_unit_of_work import AsyncUnitOfWorkFactory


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
        authority.require_uow_factory(async_uow_factory)
        self._factory = async_uow_factory
        self._clock = clock
        self._authority = authority
        self._catalog = catalog

    async def search(
        self, context: OwnerRequestContext, filters: OwnerSearchFilter
    ) -> OwnerSearchView:
        async with self._factory() as uow:
            now = self._clock.now()
            current = await self._authority.require_sole_current_owner_in_uow(uow, context, now)
            if type(current) is not OwnerRequestContext or current != context:
                raise PermissionError("owner_search_unavailable")
            await uow.rollback()
        return project_owner_search(filters, self._catalog, (), ())

