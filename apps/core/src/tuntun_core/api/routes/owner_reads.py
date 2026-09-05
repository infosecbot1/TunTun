from __future__ import annotations

from fastapi import Depends, FastAPI, Request
from tuntun_core.api.operational_dtos import (
    AccessConfigView,
    OfflineCapabilityView,
    PrivacyView,
    ReachyView,
)
from tuntun_core.api.owner_admin_dtos import BudgetView, ProviderListView
from tuntun_core.api.owner_auth import OwnerRequestContext, owner_context
from tuntun_core.api.owner_reads import (
    owner_read_ports_from_request,
    reject_owner_read_request_authority,
    require_exact_owner_read_model,
)
from tuntun_core.api.profile_consent_dtos import OverviewView

_OWNER_CONTEXT_DEPENDENCY = Depends(owner_context)


def register_owner_read_routes(app: FastAPI) -> None:
    async def overview(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> OverviewView:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_read_model(request, ports.overview, context, OverviewView)

    async def providers(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> ProviderListView:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_read_model(
            request, ports.providers, context, ProviderListView
        )

    async def budget(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> BudgetView:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_read_model(request, ports.budget, context, BudgetView)

    async def reachy(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> ReachyView:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_read_model(request, ports.reachy, context, ReachyView)

    async def offline(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> OfflineCapabilityView:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_read_model(
            request,
            ports.offline,
            context,
            OfflineCapabilityView,
        )

    async def privacy(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> PrivacyView:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_read_model(request, ports.privacy, context, PrivacyView)

    async def access(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> AccessConfigView:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_read_model(
            request, ports.access, context, AccessConfigView
        )

    app.add_api_route(
        "/api/v1/overview",
        overview,
        methods=["GET"],
        response_model=OverviewView,
        name="owner_reads.overview",
    )
    app.add_api_route(
        "/api/v1/providers",
        providers,
        methods=["GET"],
        response_model=ProviderListView,
        name="owner_reads.providers",
    )
    app.add_api_route(
        "/api/v1/budget",
        budget,
        methods=["GET"],
        response_model=BudgetView,
        name="owner_reads.budget",
    )
    app.add_api_route(
        "/api/v1/reachy",
        reachy,
        methods=["GET"],
        response_model=ReachyView,
        name="owner_reads.reachy",
    )
    app.add_api_route(
        "/api/v1/offline",
        offline,
        methods=["GET"],
        response_model=OfflineCapabilityView,
        name="owner_reads.offline",
    )
    app.add_api_route(
        "/api/v1/privacy",
        privacy,
        methods=["GET"],
        response_model=PrivacyView,
        name="owner_reads.privacy",
    )
    app.add_api_route(
        "/api/v1/access",
        access,
        methods=["GET"],
        response_model=AccessConfigView,
        name="owner_reads.access",
    )


__all__ = ("register_owner_read_routes",)
