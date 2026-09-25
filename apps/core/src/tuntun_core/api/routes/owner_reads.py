from __future__ import annotations

from typing import Annotated

from fastapi import Depends, FastAPI, Query, Request
from pydantic import ConfigDict
from tuntun_core.api.auth_dtos import PasskeyListView
from tuntun_core.api.identity_memory_dtos import (
    EnrollmentView,
    MemoryFilter,
    MemoryListView,
    MemoryView,
    OpaqueAdminMemoryView,
)
from tuntun_core.api.lifecycle_dtos import (
    AuditEventSummaryView,
    AuditFilter,
    AuditListView,
    BackupFilter,
    BackupListView,
    BackupSummaryView,
)
from tuntun_core.api.operational_dtos import PrivacyView
from tuntun_core.api.operational_read_dtos import (
    OwnerAccessStatusView,
    OwnerOfflineStatusView,
    OwnerReachyStatusView,
)
from tuntun_core.api.owner_admin_dtos import (
    ApprovalFilter,
    ApprovalListView,
    ApprovalSummaryView,
    OwnerConsoleCapabilitiesView,
    OwnerSearchFilter,
    OwnerSearchResultView,
    OwnerSearchView,
)
from tuntun_core.api.owner_auth import (
    OwnerRequestContext,
    owner_context,
    revalidate_owner_request_context,
)
from tuntun_core.api.owner_reads import (
    CanonicalUuidPath,
    OpaqueMemoryHandlePath,
    owner_read_ports_from_request,
    reject_owner_read_request_authority,
    require_exact_owner_argument_read_model,
    require_exact_owner_consent_read,
    require_exact_owner_filter_query,
    require_exact_owner_filtered_read_model,
    require_exact_owner_memory_read,
    require_exact_owner_offline_read,
    require_exact_owner_privacy_read,
    require_exact_owner_read_model,
)
from tuntun_core.api.profile_consent_dtos import (
    ConsentListView,
    OverviewView,
    ProfileFilter,
    ProfileListView,
    ProfileSummaryView,
    ProfileView,
)
from tuntun_core.api.provider_budget_read_dtos import OwnerBudgetView, OwnerProviderListView

_OWNER_CONTEXT_DEPENDENCY = Depends(owner_context)


class _ProfileFilterQuery(ProfileFilter):
    model_config = ConfigDict(strict=False)


class _MemoryFilterQuery(MemoryFilter):
    model_config = ConfigDict(strict=False)


class _ApprovalFilterQuery(ApprovalFilter):
    model_config = ConfigDict(strict=False)


class _OwnerSearchFilterQuery(OwnerSearchFilter):
    model_config = ConfigDict(strict=False)


class _AuditFilterQuery(AuditFilter):
    model_config = ConfigDict(strict=False)


class _BackupFilterQuery(BackupFilter):
    model_config = ConfigDict(strict=False)


type _ProfileFilterQueryParameter = Annotated[_ProfileFilterQuery, Query()]
type _MemoryFilterQueryParameter = Annotated[_MemoryFilterQuery, Query()]
type _ApprovalFilterQueryParameter = Annotated[_ApprovalFilterQuery, Query()]
type _OwnerSearchFilterQueryParameter = Annotated[_OwnerSearchFilterQuery, Query()]
type _AuditFilterQueryParameter = Annotated[_AuditFilterQuery, Query()]
type _BackupFilterQueryParameter = Annotated[_BackupFilterQuery, Query()]

_COMPOSED_READ_PATHS = (
    "/api/v1/access",
    "/api/v1/approvals",
    "/api/v1/audit",
    "/api/v1/backups",
    "/api/v1/budget",
    "/api/v1/capabilities",
    "/api/v1/credentials/passkeys",
    "/api/v1/identity/enrollments/{enrollment_id}",
    "/api/v1/memories",
    "/api/v1/memories/{memory_id}",
    "/api/v1/offline",
    "/api/v1/overview",
    "/api/v1/privacy",
    "/api/v1/profiles",
    "/api/v1/profiles/{profile_id}",
    "/api/v1/profiles/{profile_id}/consents",
    "/api/v1/providers",
    "/api/v1/reachy",
    "/api/v1/search",
    "/api/v1/search/status",
)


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
    ) -> OwnerProviderListView:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_read_model(
            request, ports.providers, context, OwnerProviderListView
        )

    async def capabilities(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> OwnerConsoleCapabilitiesView:
        await reject_owner_read_request_authority(request)
        result = OwnerConsoleCapabilitiesView(
            access_mode=context.principal.access_mode,
            read_paths=_COMPOSED_READ_PATHS,
            mutation_paths=(),
            event_stream_paths=(),
            lan_https_available=False,
            owner_search_available=True,
            feature_manifest_available=False,
            generated_at=context.principal.authenticated_at,
        )
        await revalidate_owner_request_context(request, context)
        return result

    async def budget(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> OwnerBudgetView:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_read_model(request, ports.budget, context, OwnerBudgetView)

    async def reachy(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> OwnerReachyStatusView:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_read_model(
            request, ports.reachy, context, OwnerReachyStatusView
        )

    async def offline(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> OwnerOfflineStatusView:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_offline_read(
            request,
            ports.offline,
            context,
        )

    async def privacy(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> PrivacyView:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_privacy_read(request, ports.privacy, context)

    async def access(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> OwnerAccessStatusView:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_read_model(
            request, ports.access, context, OwnerAccessStatusView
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
        return await require_exact_owner_consent_read(
            request,
            ports.consents,
            context,
            profile_id,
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
        query: _BackupFilterQueryParameter,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> BackupListView:
        filters = await require_exact_owner_filter_query(request, query, BackupFilter)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_filtered_read_model(
            request,
            ports.backups,
            context,
            filters,
            BackupListView,
            lambda result: result.items,
            (BackupSummaryView,),
        )

    async def profiles(
        request: Request,
        query: _ProfileFilterQueryParameter,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> ProfileListView:
        filters = await require_exact_owner_filter_query(request, query, ProfileFilter)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_filtered_read_model(
            request,
            ports.profiles,
            context,
            filters,
            ProfileListView,
            lambda result: result.profiles,
            (ProfileSummaryView,),
        )

    async def memories(
        request: Request,
        query: _MemoryFilterQueryParameter,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> MemoryListView:
        filters = await require_exact_owner_filter_query(request, query, MemoryFilter)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_filtered_read_model(
            request,
            ports.memories,
            context,
            filters,
            MemoryListView,
            lambda result: result.items,
            (OpaqueAdminMemoryView,),
        )

    async def approvals(
        request: Request,
        query: _ApprovalFilterQueryParameter,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> ApprovalListView:
        filters = await require_exact_owner_filter_query(request, query, ApprovalFilter)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_filtered_read_model(
            request,
            ports.approvals,
            context,
            filters,
            ApprovalListView,
            lambda result: result.items,
            (ApprovalSummaryView,),
        )

    async def search(
        request: Request,
        query: _OwnerSearchFilterQueryParameter,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> OwnerSearchView:
        filters = await require_exact_owner_filter_query(request, query, OwnerSearchFilter)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_filtered_read_model(
            request,
            ports.search,
            context,
            filters,
            OwnerSearchView,
            lambda result: result.results,
            (OwnerSearchResultView,),
        )

    async def audit(
        request: Request,
        query: _AuditFilterQueryParameter,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> AuditListView:
        filters = await require_exact_owner_filter_query(request, query, AuditFilter)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_filtered_read_model(
            request,
            ports.audit,
            context,
            filters,
            AuditListView,
            lambda result: result.items,
            (AuditEventSummaryView,),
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
        response_model=OwnerProviderListView,
        name="owner_reads.providers",
    )
    app.add_api_route(
        "/api/v1/capabilities",
        capabilities,
        methods=["GET"],
        response_model=OwnerConsoleCapabilitiesView,
        name="owner_reads.capabilities",
    )
    app.add_api_route(
        "/api/v1/budget",
        budget,
        methods=["GET"],
        response_model=OwnerBudgetView,
        name="owner_reads.budget",
    )
    app.add_api_route(
        "/api/v1/reachy",
        reachy,
        methods=["GET"],
        response_model=OwnerReachyStatusView,
        name="owner_reads.reachy",
    )
    app.add_api_route(
        "/api/v1/offline",
        offline,
        methods=["GET"],
        response_model=OwnerOfflineStatusView,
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
        response_model=OwnerAccessStatusView,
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
    app.add_api_route(
        "/api/v1/profiles",
        profiles,
        methods=["GET"],
        response_model=ProfileListView,
        name="owner_reads.profiles",
    )
    app.add_api_route(
        "/api/v1/memories",
        memories,
        methods=["GET"],
        response_model=MemoryListView,
        name="owner_reads.memories",
    )
    app.add_api_route(
        "/api/v1/approvals",
        approvals,
        methods=["GET"],
        response_model=ApprovalListView,
        name="owner_reads.approvals",
    )
    app.add_api_route(
        "/api/v1/search",
        search,
        methods=["GET"],
        response_model=OwnerSearchView,
        name="owner_reads.search",
    )
    app.add_api_route(
        "/api/v1/audit",
        audit,
        methods=["GET"],
        response_model=AuditListView,
        name="owner_reads.audit",
    )


__all__ = ("register_owner_read_routes",)
