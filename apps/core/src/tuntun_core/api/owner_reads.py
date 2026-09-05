from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, fields

from fastapi import HTTPException, Request
from tuntun_core.api.dtos import OwnerApiModel
from tuntun_core.api.operational_dtos import (
    AccessConfigView,
    OfflineCapabilityView,
    PrivacyView,
    ReachyView,
)
from tuntun_core.api.owner_admin_dtos import BudgetView, ProviderListView
from tuntun_core.api.owner_auth import OwnerRequestContext, revalidate_owner_request_context
from tuntun_core.api.profile_consent_dtos import OverviewView

type OverviewReader = Callable[[OwnerRequestContext], Awaitable[OverviewView]]
type ProviderListReader = Callable[[OwnerRequestContext], Awaitable[ProviderListView]]
type BudgetReader = Callable[[OwnerRequestContext], Awaitable[BudgetView]]
type ReachyReader = Callable[[OwnerRequestContext], Awaitable[ReachyView]]
type OfflineCapabilityReader = Callable[[OwnerRequestContext], Awaitable[OfflineCapabilityView]]
type PrivacyReader = Callable[[OwnerRequestContext], Awaitable[PrivacyView]]
type AccessConfigReader = Callable[[OwnerRequestContext], Awaitable[AccessConfigView]]


@dataclass(frozen=True, slots=True, kw_only=True)
class OwnerReadPorts:
    """Closed read-only owner dependency bundle for the first C13 route slice."""

    overview_reader: OverviewReader
    provider_list_reader: ProviderListReader
    budget_reader: BudgetReader
    reachy_reader: ReachyReader
    offline_capability_reader: OfflineCapabilityReader
    privacy_reader: PrivacyReader
    access_config_reader: AccessConfigReader

    def __post_init__(self) -> None:
        for dependency in fields(self):
            if not callable(getattr(self, dependency.name)):
                raise TypeError("owner read ports must be callable")

    async def overview(self, context: OwnerRequestContext) -> OverviewView:
        return await self.overview_reader(context)

    async def providers(self, context: OwnerRequestContext) -> ProviderListView:
        return await self.provider_list_reader(context)

    async def budget(self, context: OwnerRequestContext) -> BudgetView:
        return await self.budget_reader(context)

    async def reachy(self, context: OwnerRequestContext) -> ReachyView:
        return await self.reachy_reader(context)

    async def offline(self, context: OwnerRequestContext) -> OfflineCapabilityView:
        return await self.offline_capability_reader(context)

    async def privacy(self, context: OwnerRequestContext) -> PrivacyView:
        return await self.privacy_reader(context)

    async def access(self, context: OwnerRequestContext) -> AccessConfigView:
        return await self.access_config_reader(context)


def owner_read_ports_from_request(request: Request) -> OwnerReadPorts:
    ports = getattr(request.app.state, "owner_read_ports", None)
    if type(ports) is not OwnerReadPorts:
        raise owner_read_unavailable()
    return ports


async def reject_owner_read_request_authority(request: Request) -> None:
    if request.url.query:
        raise owner_read_request_invalid()
    if await request.body():
        raise owner_read_request_invalid()


async def require_exact_owner_read_model[OwnerReadModel: OwnerApiModel](
    request: Request,
    reader: Callable[[OwnerRequestContext], Awaitable[OwnerReadModel]],
    context: OwnerRequestContext,
    model_type: type[OwnerReadModel],
) -> OwnerReadModel:
    try:
        result = await reader(context)
    except Exception as error:
        raise owner_read_unavailable() from error
    if type(result) is not model_type:
        raise owner_read_unavailable()
    await revalidate_owner_request_context(request, context)
    return result


def owner_read_unavailable() -> HTTPException:
    return HTTPException(
        status_code=503,
        detail={"code": "owner_read_unavailable"},
        headers={"Cache-Control": "no-store"},
    )


def owner_read_request_invalid() -> HTTPException:
    return HTTPException(
        status_code=422,
        detail={"code": "owner_read_request_invalid"},
        headers={"Cache-Control": "no-store"},
    )


__all__ = (
    "AccessConfigReader",
    "BudgetReader",
    "OfflineCapabilityReader",
    "OverviewReader",
    "OwnerReadPorts",
    "PrivacyReader",
    "ProviderListReader",
    "ReachyReader",
    "owner_read_ports_from_request",
    "owner_read_request_invalid",
    "owner_read_unavailable",
    "reject_owner_read_request_authority",
    "require_exact_owner_read_model",
)
