from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, fields
from typing import Annotated
from uuid import UUID

from fastapi import HTTPException, Request
from pydantic import BeforeValidator, Field
from tuntun_core.api.auth_dtos import PasskeyListView
from tuntun_core.api.dtos import OwnerApiModel
from tuntun_core.api.identity_memory_dtos import (
    EnrollmentView,
    MemoryBodyView,
    MemoryView,
    OpaqueAdminMemoryView,
)
from tuntun_core.api.lifecycle_dtos import BackupListView
from tuntun_core.api.operational_dtos import (
    AccessConfigView,
    OfflineCapabilityView,
    PrivacyView,
    ReachyView,
)
from tuntun_core.api.owner_admin_dtos import BudgetView, ProviderListView
from tuntun_core.api.owner_auth import OwnerRequestContext, revalidate_owner_request_context
from tuntun_core.api.profile_consent_dtos import ConsentListView, OverviewView, ProfileView

_CANONICAL_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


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
type ProviderListReader = Callable[[OwnerRequestContext], Awaitable[ProviderListView]]
type BudgetReader = Callable[[OwnerRequestContext], Awaitable[BudgetView]]
type ReachyReader = Callable[[OwnerRequestContext], Awaitable[ReachyView]]
type OfflineCapabilityReader = Callable[[OwnerRequestContext], Awaitable[OfflineCapabilityView]]
type PrivacyReader = Callable[[OwnerRequestContext], Awaitable[PrivacyView]]
type AccessConfigReader = Callable[[OwnerRequestContext], Awaitable[AccessConfigView]]
type PasskeyListReader = Callable[[OwnerRequestContext], Awaitable[PasskeyListView]]
type ProfileReader = Callable[[OwnerRequestContext, UUID], Awaitable[ProfileView]]
type ConsentListReader = Callable[[OwnerRequestContext, UUID], Awaitable[ConsentListView]]
type EnrollmentReader = Callable[[OwnerRequestContext, UUID], Awaitable[EnrollmentView]]
type MemoryReader = Callable[[OwnerRequestContext, str], Awaitable[MemoryView]]
type BackupListReader = Callable[[OwnerRequestContext], Awaitable[BackupListView]]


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

    async def backups(self, context: OwnerRequestContext) -> BackupListView:
        return await self.backup_list_reader(context)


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
    if type(result.memory_handle) is not str or result.memory_handle != memory_handle:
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
    "BackupListReader",
    "BudgetReader",
    "CanonicalUuidPath",
    "ConsentListReader",
    "EnrollmentReader",
    "MemoryReader",
    "OfflineCapabilityReader",
    "OpaqueMemoryHandlePath",
    "OverviewReader",
    "OwnerReadPorts",
    "PasskeyListReader",
    "PrivacyReader",
    "ProfileReader",
    "ProviderListReader",
    "ReachyReader",
    "owner_read_ports_from_request",
    "owner_read_request_invalid",
    "owner_read_unavailable",
    "reject_owner_read_request_authority",
    "require_exact_owner_argument_read_model",
    "require_exact_owner_memory_read",
    "require_exact_owner_read_model",
)
