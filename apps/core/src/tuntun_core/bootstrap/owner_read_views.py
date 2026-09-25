from __future__ import annotations

from typing import Never
from uuid import UUID

from tuntun_contracts.ports import ClockPort
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
from tuntun_core.adapters.sqlcipher.owner_approval_history import ApprovalHistoryVerificationKeys
from tuntun_core.adapters.sqlcipher.owner_approval_views import SqlOwnerApprovalReader
from tuntun_core.adapters.sqlcipher.owner_backup_views import SqlOwnerBackupReader
from tuntun_core.adapters.sqlcipher.owner_consent_views import SqlOwnerConsentReader
from tuntun_core.adapters.sqlcipher.owner_memory_views import SqlOwnerMemoryReader
from tuntun_core.adapters.sqlcipher.owner_metadata_views import SqlOwnerMetadataReader
from tuntun_core.adapters.sqlcipher.owner_offline_views import OwnerOfflineReader
from tuntun_core.adapters.sqlcipher.owner_overview_views import SqlOwnerOverviewReader
from tuntun_core.adapters.sqlcipher.owner_privacy_views import OwnerPrivacyReader
from tuntun_core.adapters.sqlcipher.owner_provider_budget_views import (
    SqlOwnerProviderBudgetReader,
)
from tuntun_core.adapters.sqlcipher.owner_reachy_access_views import OwnerReachyAccessReader
from tuntun_core.adapters.sqlcipher.owner_search_views import SqlOwnerSearchReader
from tuntun_core.api.auth_dtos import PasskeyListView
from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
from tuntun_core.api.owner_reads import OwnerReadPorts
from tuntun_core.services.actions.proposals import ActionProposalService
from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
from tuntun_core.services.identity.consent import ConsentService
from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle

from .owner_offline_sources import OwnerOfflineReadSources
from .owner_privacy_sources import OwnerPrivacyReadSources
from .owner_provider_budget_sources import OwnerProviderBudgetReadSources
from .owner_reachy_access_sources import OwnerReachyAccessReadSources
from .owner_search_catalog import build_owner_search_catalog


def build_owner_read_ports(
    *,
    household_id: UUID,
    async_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
    auth: OwnerAuthPorts,
    memory_queries: LocalMemoryQueryService,
    action_proposals: ActionProposalService,
    consents: ConsentService,
    provider_budget_read_sources: OwnerProviderBudgetReadSources,
    reachy_access_read_sources: OwnerReachyAccessReadSources,
    offline_read_sources: OwnerOfflineReadSources,
    privacy_read_sources: OwnerPrivacyReadSources,
    approval_history_keys: ApprovalHistoryVerificationKeys,
) -> OwnerReadPorts:
    """Compose bounded owner reads over the installed auth and identity runtime."""

    if (
        type(household_id) is not UUID
        or type(async_uow_factory) is not AsyncUnitOfWorkFactory
        or not callable(getattr(clock, "now", None))
        or type(keys) is not Task1IdentityKeyBundle
        or type(auth) is not OwnerAuthPorts
        or type(memory_queries) is not LocalMemoryQueryService
        or type(action_proposals) is not ActionProposalService
        or type(consents) is not ConsentService
        or type(provider_budget_read_sources) is not OwnerProviderBudgetReadSources
        or type(reachy_access_read_sources) is not OwnerReachyAccessReadSources
        or type(offline_read_sources) is not OwnerOfflineReadSources
        or type(privacy_read_sources) is not OwnerPrivacyReadSources
        or type(approval_history_keys) is not ApprovalHistoryVerificationKeys
    ):
        raise TypeError("owner read composition is incomplete")
    if approval_history_keys.request_decision_material is not keys.action_parameters:
        raise TypeError("owner read approval history keys mismatch")
    if (
        offline_read_sources.boundary is not reachy_access_read_sources.boundary
        or privacy_read_sources.boundary is not reachy_access_read_sources.boundary
        or offline_read_sources.privacy_authority
        is not reachy_access_read_sources.privacy_authority
        or privacy_read_sources.privacy_authority
        is not reachy_access_read_sources.privacy_authority
    ):
        raise TypeError("owner read source composition mismatch")
    service = auth.sessions
    if type(service) is not ProductionOwnerPasskeyAuthService or any(
        slot is not service
        for slot in (auth.login, auth.loopback_proofs, auth.step_up, auth.credentials)
    ):
        raise TypeError("owner read composition authority is incomplete")
    service.require_uow_factory(async_uow_factory)
    privacy_read_sources.require_binding(
        factory=async_uow_factory,
        clock=clock,
        boundary=reachy_access_read_sources.boundary,
    )

    search_catalog = build_owner_search_catalog(provider_budget_read_sources.provider_defaults)
    search_reader = SqlOwnerSearchReader(
        household_id=household_id,
        async_uow_factory=async_uow_factory,
        clock=clock,
        keys=keys,
        authority=service,
        catalog=search_catalog,
    )
    metadata = SqlOwnerMetadataReader(
        household_id=household_id,
        async_uow_factory=async_uow_factory,
        clock=clock,
        keys=keys,
        authority=service,
    )
    backups = SqlOwnerBackupReader(
        household_id=household_id,
        async_uow_factory=async_uow_factory,
        clock=clock,
        keys=keys,
        authority=service,
    )
    memories = SqlOwnerMemoryReader(
        household_id=household_id,
        async_uow_factory=async_uow_factory,
        clock=clock,
        keys=keys,
        authority=service,
        memory_queries=memory_queries,
        action_proposals=action_proposals,
    )
    consent_reader = SqlOwnerConsentReader(
        household_id=household_id,
        async_uow_factory=async_uow_factory,
        clock=clock,
        authority=service,
        consents=consents,
    )
    overview_reader = SqlOwnerOverviewReader(
        household_id=household_id,
        async_uow_factory=async_uow_factory,
        clock=clock,
        authority=service,
        consents=consents,
    )
    provider_budget_reader = SqlOwnerProviderBudgetReader(
        household_id=household_id,
        async_uow_factory=async_uow_factory,
        clock=clock,
        authority=service,
        sources=provider_budget_read_sources,
    )

    reachy_access_reader = OwnerReachyAccessReader(
        household_id=household_id,
        async_uow_factory=async_uow_factory,
        clock=clock,
        authority=service,
        sources=reachy_access_read_sources,
    )
    offline_reader = OwnerOfflineReader(
        household_id=household_id,
        async_uow_factory=async_uow_factory,
        clock=clock,
        authority=service,
        sources=offline_read_sources,
    )
    privacy_reader = OwnerPrivacyReader(
        household_id=household_id,
        async_uow_factory=async_uow_factory,
        clock=clock,
        authority=service,
        sources=privacy_read_sources,
    )
    approval_reader = SqlOwnerApprovalReader(
        household_id=household_id,
        async_uow_factory=async_uow_factory,
        clock=clock,
        keys=keys,
        authority=service,
        consents=consents,
        history_keys=approval_history_keys,
    )

    async def passkeys(context: OwnerRequestContext) -> PasskeyListView:
        if type(context) is not OwnerRequestContext or (
            context.principal.household_id != household_id
        ):
            raise PermissionError("owner_read_household_mismatch")
        return await service.passkeys(context)

    async def unavailable(*args: object) -> Never:
        del args
        raise PermissionError("owner_read_source_unavailable")

    return OwnerReadPorts(
        overview_reader=overview_reader.overview,
        provider_list_reader=provider_budget_reader.providers,
        budget_reader=provider_budget_reader.budget,
        reachy_reader=reachy_access_reader.reachy,
        offline_capability_reader=offline_reader.offline,
        privacy_reader=privacy_reader.privacy,
        access_config_reader=reachy_access_reader.access,
        passkey_list_reader=passkeys,
        profile_reader=metadata.profile,
        consent_list_reader=consent_reader.consents,
        enrollment_reader=metadata.enrollment,
        memory_reader=memories.memory,
        backup_list_reader=backups.backups,
        profile_list_reader=metadata.profiles,
        memory_list_reader=memories.memories,
        approval_list_reader=approval_reader.approvals,
        owner_search_reader=search_reader.search,
        search_status_reader=unavailable,
        audit_list_reader=unavailable,
        bound_boundary=reachy_access_read_sources.boundary,
    )


__all__ = ("build_owner_read_ports",)
