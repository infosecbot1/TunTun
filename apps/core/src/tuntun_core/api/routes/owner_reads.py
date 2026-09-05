from __future__ import annotations

from fastapi import Depends, FastAPI, Request
from tuntun_core.api.auth_dtos import PasskeyListView
from tuntun_core.api.identity_memory_dtos import EnrollmentView, MemoryView
from tuntun_core.api.lifecycle_dtos import BackupListView
from tuntun_core.api.operational_dtos import (
    AccessConfigView,
    OfflineCapabilityView,
    PrivacyView,
    ReachyView,
)
from tuntun_core.api.owner_admin_dtos import BudgetView, ProviderListView
from tuntun_core.api.owner_auth import OwnerRequestContext, owner_context
from tuntun_core.api.owner_reads import (
    CanonicalUuidPath,
    OpaqueMemoryHandlePath,
    owner_read_ports_from_request,
    reject_owner_read_request_authority,
    require_exact_owner_argument_read_model,
    require_exact_owner_memory_read,
    require_exact_owner_read_model,
)
from tuntun_core.api.profile_consent_dtos import ConsentListView, OverviewView, ProfileView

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

    async def passkeys(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> PasskeyListView:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_read_model(
            request,
            ports.passkeys,
            context,
            PasskeyListView,
        )

    async def profile(
        profile_id: CanonicalUuidPath,
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> ProfileView:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_argument_read_model(
            request,
            ports.profile,
            context,
            profile_id,
            ProfileView,
            lambda result: result.profile_id,
        )

    async def consents(
        profile_id: CanonicalUuidPath,
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> ConsentListView:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_argument_read_model(
            request,
            ports.consents,
            context,
            profile_id,
            ConsentListView,
            lambda result: result.profile_id,
        )

    async def enrollment(
        enrollment_id: CanonicalUuidPath,
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> EnrollmentView:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_argument_read_model(
            request,
            ports.enrollment,
            context,
            enrollment_id,
            EnrollmentView,
            lambda result: result.enrollment_id,
        )

    async def memory(
        memory_id: OpaqueMemoryHandlePath,
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> MemoryView:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_memory_read(
            request,
            ports.memory,
            context,
            memory_id,
        )

    async def backups(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> BackupListView:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_read_model(
            request,
            ports.backups,
            context,
            BackupListView,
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
    app.add_api_route(
        "/api/v1/credentials/passkeys",
        passkeys,
        methods=["GET"],
        response_model=PasskeyListView,
        name="owner_reads.passkeys",
    )
    app.add_api_route(
        "/api/v1/profiles/{profile_id}",
        profile,
        methods=["GET"],
        response_model=ProfileView,
        name="owner_reads.profile",
    )
    app.add_api_route(
        "/api/v1/profiles/{profile_id}/consents",
        consents,
        methods=["GET"],
        response_model=ConsentListView,
        name="owner_reads.consents",
    )
    app.add_api_route(
        "/api/v1/identity/enrollments/{enrollment_id}",
        enrollment,
        methods=["GET"],
        response_model=EnrollmentView,
        name="owner_reads.enrollment",
    )
    app.add_api_route(
        "/api/v1/memories/{memory_id}",
        memory,
        methods=["GET"],
        response_model=MemoryView,
        name="owner_reads.memory",
    )
    app.add_api_route(
        "/api/v1/backups",
        backups,
        methods=["GET"],
        response_model=BackupListView,
        name="owner_reads.backups",
    )


__all__ = ("register_owner_read_routes",)
