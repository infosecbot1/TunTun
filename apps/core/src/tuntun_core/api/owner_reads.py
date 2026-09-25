from __future__ import annotations

import inspect
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, fields
from datetime import datetime
from enum import Enum
from typing import Annotated, cast
from uuid import UUID

from fastapi import HTTPException, Request
from pydantic import BeforeValidator, Field
from tuntun_core.api.auth_dtos import PasskeyListView
from tuntun_core.api.dtos import OwnerApiModel
from tuntun_core.api.identity_memory_dtos import (
    EnrollmentView,
    MemoryBodyView,
    MemoryFilter,
    MemoryListView,
    MemoryView,
    OpaqueAdminMemoryView,
)
from tuntun_core.api.lifecycle_dtos import (
    AuditFilter,
    AuditListView,
    BackupFilter,
    BackupListView,
)
from tuntun_core.api.middleware import OwnerApiBoundaryConfig
from tuntun_core.api.operational_dtos import (
    OfflinePromptOptionView,
    PrivacyEffectStatusView,
    PrivacyView,
)
from tuntun_core.api.operational_read_dtos import (
    OwnerAccessStatusView,
    OwnerOfflineStatusView,
    OwnerReachyStatusView,
)
from tuntun_core.api.owner_admin_dtos import (
    ApprovalFilter,
    ApprovalListView,
    OwnerSearchFilter,
    OwnerSearchView,
)
from tuntun_core.api.owner_auth import OwnerRequestContext, revalidate_owner_request_context
from tuntun_core.api.owner_offline_read import OwnerOfflineReadResult
from tuntun_core.api.owner_privacy_read import OwnerPrivacyReadResult
from tuntun_core.api.profile_consent_dtos import (
    ConsentListView,
    ConsentView,
    OverviewView,
    ProfileFilter,
    ProfileListView,
    ProfileView,
)
from tuntun_core.api.provider_budget_read_dtos import OwnerBudgetView, OwnerProviderListView
from tuntun_core.api.search_dtos import SearchStatusV1

_CANONICAL_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_RFC3339_QUERY = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})$"
)


def _parse_canonical_uuid_path(value: object) -> UUID:
    if type(value) is not str or _CANONICAL_UUID.fullmatch(value) is None:
        raise ValueError("owner read identifier is invalid")
    try:
        parsed = UUID(value)
    except ValueError as error:
        raise ValueError("owner read identifier is invalid") from error
    if str(parsed) != value:
        raise ValueError("owner read identifier is invalid")
    return parsed


type CanonicalUuidPath = Annotated[UUID, BeforeValidator(_parse_canonical_uuid_path)]
type OpaqueMemoryHandlePath = Annotated[
    str,
    Field(min_length=16, max_length=128, pattern=r"^memh_v1_[A-Za-z0-9_]+$"),
]

type OverviewReader = Callable[[OwnerRequestContext], Awaitable[OverviewView]]
type ProviderListReader = Callable[[OwnerRequestContext], Awaitable[OwnerProviderListView]]
type BudgetReader = Callable[[OwnerRequestContext], Awaitable[OwnerBudgetView]]
type ReachyReader = Callable[[OwnerRequestContext], Awaitable[OwnerReachyStatusView]]
type OfflineCapabilityReader = Callable[[OwnerRequestContext], Awaitable[OwnerOfflineReadResult]]
type PrivacyReader = Callable[[OwnerRequestContext], Awaitable[OwnerPrivacyReadResult]]
type AccessConfigReader = Callable[[OwnerRequestContext], Awaitable[OwnerAccessStatusView]]
type PasskeyListReader = Callable[[OwnerRequestContext], Awaitable[PasskeyListView]]
type ProfileReader = Callable[[OwnerRequestContext, UUID], Awaitable[ProfileView]]
type ConsentListReader = Callable[[OwnerRequestContext, UUID], Awaitable[ConsentListView]]
type EnrollmentReader = Callable[[OwnerRequestContext, UUID], Awaitable[EnrollmentView]]
type MemoryReader = Callable[[OwnerRequestContext, str], Awaitable[MemoryView]]
type BackupListReader = Callable[[OwnerRequestContext, BackupFilter], Awaitable[BackupListView]]
type ProfileListReader = Callable[[OwnerRequestContext, ProfileFilter], Awaitable[ProfileListView]]
type MemoryListReader = Callable[[OwnerRequestContext, MemoryFilter], Awaitable[MemoryListView]]
type ApprovalListReader = Callable[
    [OwnerRequestContext, ApprovalFilter], Awaitable[ApprovalListView]
]
type OwnerSearchReader = Callable[
    [OwnerRequestContext, OwnerSearchFilter], Awaitable[OwnerSearchView]
]
type SearchStatusReader = Callable[[OwnerRequestContext], Awaitable[SearchStatusV1]]
type AuditListReader = Callable[[OwnerRequestContext, AuditFilter], Awaitable[AuditListView]]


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
    passkey_list_reader: PasskeyListReader
    profile_reader: ProfileReader
    consent_list_reader: ConsentListReader
    enrollment_reader: EnrollmentReader
    memory_reader: MemoryReader
    backup_list_reader: BackupListReader
    profile_list_reader: ProfileListReader
    memory_list_reader: MemoryListReader
    approval_list_reader: ApprovalListReader
    owner_search_reader: OwnerSearchReader
    search_status_reader: SearchStatusReader
    audit_list_reader: AuditListReader
    bound_boundary: OwnerApiBoundaryConfig | None = None

    def __post_init__(self) -> None:
        for dependency in fields(self):
            if dependency.name == "bound_boundary":
                continue
            if not callable(getattr(self, dependency.name)):
                raise TypeError("owner read ports must be callable")
        if (
            self.bound_boundary is not None
            and type(self.bound_boundary) is not OwnerApiBoundaryConfig
        ):
            raise TypeError("owner read boundary metadata must be exact")

    async def overview(self, context: OwnerRequestContext) -> OverviewView:
        return await self.overview_reader(context)

    async def providers(self, context: OwnerRequestContext) -> OwnerProviderListView:
        return await self.provider_list_reader(context)

    async def budget(self, context: OwnerRequestContext) -> OwnerBudgetView:
        return await self.budget_reader(context)

    async def reachy(self, context: OwnerRequestContext) -> OwnerReachyStatusView:
        return await self.reachy_reader(context)

    async def offline(self, context: OwnerRequestContext) -> OwnerOfflineReadResult:
        return await self.offline_capability_reader(context)

    async def privacy(self, context: OwnerRequestContext) -> OwnerPrivacyReadResult:
        return await self.privacy_reader(context)

    async def access(self, context: OwnerRequestContext) -> OwnerAccessStatusView:
        return await self.access_config_reader(context)

    async def passkeys(self, context: OwnerRequestContext) -> PasskeyListView:
        return await self.passkey_list_reader(context)

    async def profile(self, context: OwnerRequestContext, profile_id: UUID) -> ProfileView:
        return await self.profile_reader(context, profile_id)

    async def consents(self, context: OwnerRequestContext, profile_id: UUID) -> ConsentListView:
        return await self.consent_list_reader(context, profile_id)

    async def enrollment(
        self,
        context: OwnerRequestContext,
        enrollment_id: UUID,
    ) -> EnrollmentView:
        return await self.enrollment_reader(context, enrollment_id)

    async def memory(self, context: OwnerRequestContext, memory_handle: str) -> MemoryView:
        return await self.memory_reader(context, memory_handle)

    async def backups(
        self,
        context: OwnerRequestContext,
        filters: BackupFilter,
    ) -> BackupListView:
        return await self.backup_list_reader(context, filters)

    async def profiles(
        self,
        context: OwnerRequestContext,
        filters: ProfileFilter,
    ) -> ProfileListView:
        return await self.profile_list_reader(context, filters)

    async def memories(
        self,
        context: OwnerRequestContext,
        filters: MemoryFilter,
    ) -> MemoryListView:
        return await self.memory_list_reader(context, filters)

    async def approvals(
        self,
        context: OwnerRequestContext,
        filters: ApprovalFilter,
    ) -> ApprovalListView:
        return await self.approval_list_reader(context, filters)

    async def search(
        self,
        context: OwnerRequestContext,
        filters: OwnerSearchFilter,
    ) -> OwnerSearchView:
        return await self.owner_search_reader(context, filters)

    async def search_status(self, context: OwnerRequestContext) -> SearchStatusV1:
        return await self.search_status_reader(context)

    async def audit(
        self,
        context: OwnerRequestContext,
        filters: AuditFilter,
    ) -> AuditListView:
        return await self.audit_list_reader(context, filters)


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


def _query_scalar_is_canonical(raw: str, parsed: object) -> bool:
    if isinstance(parsed, Enum):
        return type(parsed.value) is str and raw == parsed.value
    if type(parsed) is bool:
        return raw == ("true" if parsed else "false")
    if type(parsed) is int:
        return raw == str(parsed)
    if type(parsed) is UUID:
        return raw == str(parsed)
    if type(parsed) is datetime:
        return _RFC3339_QUERY.fullmatch(raw) is not None
    if type(parsed) is str:
        return raw == parsed
    return False


async def require_exact_owner_filter_query[
    FilterModel: OwnerApiModel,
    QueryModel: OwnerApiModel,
](
    request: Request,
    query: QueryModel,
    model_type: type[FilterModel],
) -> FilterModel:
    if await request.body():
        raise owner_read_request_invalid()

    raw_fields: dict[str, list[str]] = {}
    for name, value in request.query_params.multi_items():
        raw_fields.setdefault(name, []).append(value)
    if not set(raw_fields).issubset(model_type.model_fields):
        raise owner_read_request_invalid()

    for name, raw_values in raw_fields.items():
        parsed = getattr(query, name, None)
        if type(parsed) is tuple:
            if len(raw_values) != len(parsed) or any(
                not _query_scalar_is_canonical(raw, item)
                for raw, item in zip(raw_values, parsed, strict=True)
            ):
                raise owner_read_request_invalid()
        elif len(raw_values) != 1 or not _query_scalar_is_canonical(raw_values[0], parsed):
            raise owner_read_request_invalid()

    try:
        result = model_type.model_validate(query.model_dump(mode="python"), strict=True)
    except Exception as error:
        raise owner_read_request_invalid() from error
    if type(result) is not model_type:
        raise owner_read_request_invalid()
    return result


def _reconstruct_exact_privacy(result: object) -> PrivacyView:
    if inspect.iscoroutine(result):
        result.close()
    if type(result) is not PrivacyView:
        raise TypeError("exact privacy status required")
    if set(result.__dict__) != set(PrivacyView.model_fields) or result.__pydantic_extra__:
        raise ValueError("exact privacy fields required")
    if type(result.privacy_effects) is not tuple or any(
        type(row) is not PrivacyEffectStatusView
        or set(row.__dict__) != set(PrivacyEffectStatusView.model_fields)
        or row.__pydantic_extra__
        for row in result.privacy_effects
    ):
        raise ValueError("exact privacy effect fields required")
    payload = dict(result.__dict__)
    payload["privacy_effects"] = tuple(
        PrivacyEffectStatusView.model_validate(dict(row.__dict__), strict=True)
        for row in result.privacy_effects
    )
    return PrivacyView.model_validate(payload, strict=True)


async def require_exact_owner_privacy_read(
    request: Request, reader: PrivacyReader, context: OwnerRequestContext
) -> PrivacyView:
    try:
        pending = await reader(context)
        if type(pending) is not OwnerPrivacyReadResult:
            raise TypeError("exact privacy read result required")
        pending.__post_init__()
    except Exception as error:
        raise owner_read_unavailable() from error
    await revalidate_owner_request_context(request, context)
    try:
        await pending.revalidate()
        return _reconstruct_exact_privacy(pending.finalize())
    except Exception as error:
        raise owner_read_unavailable() from error


async def require_exact_owner_offline_read(
    request: Request,
    reader: OfflineCapabilityReader,
    context: OwnerRequestContext,
) -> OwnerOfflineStatusView:
    try:
        pending = await reader(context)
        if type(pending) is not OwnerOfflineReadResult:
            raise TypeError("exact offline read result required")
        pending.__post_init__()
    except Exception as error:
        raise owner_read_unavailable() from error
    await revalidate_owner_request_context(request, context)
    try:
        result = pending.finalize()
        if inspect.iscoroutine(result):
            result.close()
        if type(result) is not OwnerOfflineStatusView:
            raise TypeError("exact offline status required")
        if set(result.__dict__) != set(OwnerOfflineStatusView.model_fields):
            raise ValueError("exact offline fields required")
        if type(result.prompt_tests) is not tuple or any(
            type(item) is not OfflinePromptOptionView
            or set(item.__dict__) != set(OfflinePromptOptionView.model_fields)
            for item in result.prompt_tests
        ):
            raise ValueError("exact offline prompt fields required")
        payload = dict(result.__dict__)
        payload["prompt_tests"] = tuple(
            OfflinePromptOptionView.model_validate(dict(item.__dict__), strict=True)
            for item in result.prompt_tests
        )
        return OwnerOfflineStatusView.model_validate(payload, strict=True)
    except Exception as error:
        raise owner_read_unavailable() from error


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


async def require_exact_owner_argument_read_model[ReadArgument, OwnerReadModel: OwnerApiModel](
    request: Request,
    reader: Callable[[OwnerRequestContext, ReadArgument], Awaitable[OwnerReadModel]],
    context: OwnerRequestContext,
    argument: ReadArgument,
    model_type: type[OwnerReadModel],
    result_argument: Callable[[OwnerReadModel], ReadArgument],
) -> OwnerReadModel:
    try:
        result = await reader(context, argument)
    except Exception as error:
        raise owner_read_unavailable() from error
    if type(result) is not model_type:
        raise owner_read_unavailable()
    try:
        bound_argument = result_argument(result)
    except Exception as error:
        raise owner_read_unavailable() from error
    if type(bound_argument) is not type(argument) or bound_argument != argument:
        raise owner_read_unavailable()
    await revalidate_owner_request_context(request, context)
    return result


async def require_exact_owner_consent_read(
    request: Request,
    reader: ConsentListReader,
    context: OwnerRequestContext,
    profile_id: UUID,
) -> ConsentListView:
    try:
        result = await reader(context, profile_id)
        if type(result) is not ConsentListView:
            raise TypeError("exact consent list required")
        if set(result.__dict__) != set(ConsentListView.model_fields):
            raise ValueError("exact consent list fields required")
        if type(result.profile_id) is not UUID or result.profile_id != profile_id:
            raise ValueError("consent list profile mismatch")
        if type(result.consents) is not tuple or any(
            type(item) is not ConsentView for item in result.consents
        ):
            raise TypeError("exact consent tuple required")
        if any(set(item.__dict__) != set(ConsentView.model_fields) for item in result.consents):
            raise ValueError("exact consent item fields required")
        rebuilt = ConsentListView.model_validate(
            result.model_dump(mode="python", warnings="error"),
            strict=True,
        )
        exact_result = type(rebuilt) is ConsentListView and rebuilt == result
        if (
            not exact_result
            or type(rebuilt.profile_id) is not UUID
            or rebuilt.profile_id != profile_id
            or type(rebuilt.consents) is not tuple
            or any(type(item) is not ConsentView for item in rebuilt.consents)
        ):
            raise ValueError("consent result reconstruction changed")
    except Exception as error:
        raise owner_read_unavailable() from error
    await revalidate_owner_request_context(request, context)
    return rebuilt


async def require_exact_owner_memory_read(
    request: Request,
    reader: MemoryReader,
    context: OwnerRequestContext,
    memory_handle: str,
) -> MemoryView:
    try:
        result = await reader(context, memory_handle)
    except Exception as error:
        raise owner_read_unavailable() from error
    if type(result) not in {OpaqueAdminMemoryView, MemoryBodyView}:
        raise owner_read_unavailable()
    try:
        result_handle = result.memory_handle
    except Exception as error:
        raise owner_read_unavailable() from error
    if type(result_handle) is not str or result_handle != memory_handle:
        raise owner_read_unavailable()
    result_type = type(result)
    if result_type is OpaqueAdminMemoryView:
        rebuilt = _strict_reconstruct_memory_result(result, OpaqueAdminMemoryView)
    else:
        rebuilt = _strict_reconstruct_memory_result(result, MemoryBodyView)
    if type(rebuilt.memory_handle) is not str or rebuilt.memory_handle != memory_handle:
        raise owner_read_unavailable()
    await revalidate_owner_request_context(request, context)
    return rebuilt


def _strict_reconstruct_memory_result[
    MemoryResult: OpaqueAdminMemoryView | MemoryBodyView | MemoryListView,
](
    result: MemoryResult,
    model_type: type[MemoryResult],
) -> MemoryResult:
    try:
        values = result.model_dump(mode="python", warnings="error")
        rebuilt = model_type.model_validate(values, strict=True)
        exact_result = type(rebuilt) is model_type and rebuilt == result
    except Exception as error:
        raise owner_read_unavailable() from error
    if not exact_result:
        raise owner_read_unavailable()
    return cast(MemoryResult, rebuilt)


async def require_exact_owner_filtered_read_model[
    FilterModel: OwnerApiModel,
    OwnerReadModel: OwnerApiModel,
](
    request: Request,
    reader: Callable[[OwnerRequestContext, FilterModel], Awaitable[OwnerReadModel]],
    context: OwnerRequestContext,
    filters: FilterModel,
    model_type: type[OwnerReadModel],
    item_sequence: Callable[[OwnerReadModel], tuple[OwnerApiModel, ...]],
    item_types: tuple[type[OwnerApiModel], ...],
) -> OwnerReadModel:
    try:
        result = await reader(context, filters)
    except Exception as error:
        raise owner_read_unavailable() from error
    if type(result) is not model_type:
        raise owner_read_unavailable()
    try:
        items = item_sequence(result)
    except Exception as error:
        raise owner_read_unavailable() from error
    if type(items) is not tuple or any(type(item) not in item_types for item in items):
        raise owner_read_unavailable()
    if model_type is MemoryListView:
        memory_list = _strict_reconstruct_memory_result(
            cast(MemoryListView, result),
            MemoryListView,
        )
        if type(memory_list.items) is not tuple or any(
            type(item) is not OpaqueAdminMemoryView for item in memory_list.items
        ):
            raise owner_read_unavailable()
        result = cast(OwnerReadModel, memory_list)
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
    "ApprovalListReader",
    "AuditListReader",
    "BackupListReader",
    "BudgetReader",
    "CanonicalUuidPath",
    "ConsentListReader",
    "EnrollmentReader",
    "MemoryReader",
    "MemoryListReader",
    "OfflineCapabilityReader",
    "OpaqueMemoryHandlePath",
    "OverviewReader",
    "OwnerReadPorts",
    "OwnerSearchReader",
    "PasskeyListReader",
    "PrivacyReader",
    "ProfileReader",
    "ProfileListReader",
    "ProviderListReader",
    "ReachyReader",
    "SearchStatusReader",
    "owner_read_ports_from_request",
    "owner_read_request_invalid",
    "owner_read_unavailable",
    "reject_owner_read_request_authority",
    "require_exact_owner_argument_read_model",
    "require_exact_owner_consent_read",
    "require_exact_owner_filter_query",
    "require_exact_owner_filtered_read_model",
    "require_exact_owner_memory_read",
    "require_exact_owner_offline_read",
    "require_exact_owner_read_model",
)
