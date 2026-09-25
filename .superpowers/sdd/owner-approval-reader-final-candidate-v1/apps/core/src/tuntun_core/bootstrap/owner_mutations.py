from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, cast
from uuid import UUID

from tuntun_contracts.ports import ClockPort
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.memory_approval_locators import SqlMemoryApprovalLocatorService
from tuntun_core.adapters.sqlcipher.owner_approval_history import ApprovalHistoryVerificationKeys
from tuntun_core.adapters.sqlcipher.owner_approval_tokens import OwnerApprovalTokenCipher
from tuntun_core.adapters.sqlcipher.prepared_display_crypto import PreparedMutationDisplayCipher
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.api.downloads import OwnerDownloadPorts
from tuntun_core.api.memory_action_mapper import MemoryDecisionActionMapper, OwnerActionMapper
from tuntun_core.api.mutations import MutationCoordinator
from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
from tuntun_core.api.owner_reads import OwnerReadPorts
from tuntun_core.api.profile_action_mapper import ProfileLifecycleActionMapper
from tuntun_core.api.profile_mutations import OwnerProfileMutationPorts
from tuntun_core.api.profile_results import OwnerProfileExportResults
from tuntun_core.bootstrap.action_memory import (
    ActionMemoryRuntime,
    UuidFactory,
    require_lifecycle_external_action_provider_ready,
)
from tuntun_core.bootstrap.owner_offline_sources import OwnerOfflineReadSources
from tuntun_core.bootstrap.owner_privacy_sources import OwnerPrivacyReadSources
from tuntun_core.bootstrap.owner_provider_budget_sources import (
    OwnerProviderBudgetReadSources,
)
from tuntun_core.bootstrap.owner_reachy_access_sources import OwnerReachyAccessReadSources
from tuntun_core.bootstrap.owner_read_views import build_owner_read_ports
from tuntun_core.services.actions.executor import ActionMutationCoordinatorPort
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.auth.owner_passkeys import (
    ProductionOwnerPasskeyAuthService,
    build_production_owner_auth_ports,
)
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.identity.consent import ConsentService
from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope


@dataclass(frozen=True, slots=True)
class OwnerProfileMutationRuntime:
    auth: OwnerAuthPorts
    reads: OwnerReadPorts
    mutations: MutationCoordinator
    profile_mutations: OwnerProfileMutationPorts
    downloads: OwnerDownloadPorts
    memory_approvals: SqlMemoryApprovalLocatorService


class _HouseholdOwnerAuthority:
    def __init__(self, household_id: UUID, service: ProductionOwnerPasskeyAuthService) -> None:
        self._household_id = household_id
        self._service = service

    async def require_current_in_uow(
        self,
        uow: object,
        context: OwnerRequestContext,
        now: datetime,
    ) -> OwnerRequestContext:
        if type(context) is not OwnerRequestContext or (
            context.principal.household_id != self._household_id
        ):
            raise PermissionError("owner_mutation_household_mismatch")
        return await self._service.require_current_in_uow(uow, context, now)


def build_owner_profile_mutation_runtime(
    *,
    household_id: UUID,
    async_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
    action_memory: ActionMemoryRuntime,
    authentication: LocalAuthenticationService,
    relying_party: WebAuthnRelyingParty,
    provider_budget_read_sources: OwnerProviderBudgetReadSources,
    reachy_access_read_sources: OwnerReachyAccessReadSources,
    offline_read_sources: OwnerOfflineReadSources,
    privacy_read_sources: OwnerPrivacyReadSources,
) -> OwnerProfileMutationRuntime:
    """Compose the existing authenticated action path; never accept an AuthContext.

    The caller supplies the already-installed action/lifecycle and identity runtime.
    This builder performs no provider, Keychain, listener, or hardware operations.
    Auth ports and mutation revalidation share one production WebAuthn service;
    issued grants use the same key material as the identity/action runtime.
    """
    if (
        type(household_id) is not UUID
        or type(async_uow_factory) is not AsyncUnitOfWorkFactory
        or type(keys) is not Task1IdentityKeyBundle
        or type(action_memory) is not ActionMemoryRuntime
        or type(action_memory.child_memory_consents) is not ConsentService
        or type(authentication) is not LocalAuthenticationService
        or type(relying_party) is not WebAuthnRelyingParty
        or type(provider_budget_read_sources) is not OwnerProviderBudgetReadSources
        or type(reachy_access_read_sources) is not OwnerReachyAccessReadSources
        or type(offline_read_sources) is not OwnerOfflineReadSources
        or type(privacy_read_sources) is not OwnerPrivacyReadSources
    ):
        raise TypeError("owner profile composition is incomplete")
    if (
        offline_read_sources.boundary is not reachy_access_read_sources.boundary
        or privacy_read_sources.boundary is not reachy_access_read_sources.boundary
        or offline_read_sources.privacy_authority
        is not reachy_access_read_sources.privacy_authority
        or privacy_read_sources.privacy_authority
        is not reachy_access_read_sources.privacy_authority
    ):
        raise TypeError("owner profile read source composition mismatch")
    require_lifecycle_external_action_provider_ready(action_memory.action_provider_registry)
    ports = build_production_owner_auth_ports(
        uow_factory=async_uow_factory,
        clock=clock,
        relying_party=relying_party,
        local_authentication=authentication,
        binding_root=keys.action_parameters.root_key,
        binding_key_id=keys.action_parameters.key_id,
    )
    if (
        type(ports) is not OwnerAuthPorts
        or type(ports.sessions) is not ProductionOwnerPasskeyAuthService
    ):
        raise TypeError("owner profile composition authority is incomplete")
    approval_history_keys = ApprovalHistoryVerificationKeys(keys.action_parameters)
    reads = build_owner_read_ports(
        household_id=household_id,
        async_uow_factory=async_uow_factory,
        clock=clock,
        keys=keys,
        auth=ports,
        memory_queries=action_memory.memory_queries,
        action_proposals=action_memory.action_proposals,
        consents=action_memory.child_memory_consents,
        provider_budget_read_sources=provider_budget_read_sources,
        reachy_access_read_sources=reachy_access_read_sources,
        offline_read_sources=offline_read_sources,
        privacy_read_sources=privacy_read_sources,
        approval_history_keys=approval_history_keys,
    )
    authority = _HouseholdOwnerAuthority(household_id, ports.sessions)
    ids = UuidFactory()
    profiles_mapper = ProfileLifecycleActionMapper(
        authority=authority,
        profile_crypto=ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id),
        commitments=action_memory.action_parameter_commitments,
        provenance=action_memory.action_provenance,
        sources=action_memory.local_action_sources,
        clock=clock,
        ids=ids,
    )
    locators = SqlMemoryApprovalLocatorService(
        factory=async_uow_factory,
        authority=authority,
        consents=action_memory.child_memory_consents,
        commitments=action_memory.action_parameter_commitments,
        approval_tokens=OwnerApprovalTokenCipher(
            keys.action_parameters.root_key,
            source_key_id=keys.action_parameters.key_id,
            household_id=household_id,
        ),
        clock=clock,
    )
    mapper = OwnerActionMapper(
        profiles=profiles_mapper,
        memory=MemoryDecisionActionMapper(
            locators=locators,
            commitments=action_memory.action_parameter_commitments,
            provenance=action_memory.action_provenance,
            sources=action_memory.local_action_sources,
            clock=clock,
            ids=ids,
        ),
    )
    mutation_scope = AtomicMutationScope(async_uow_factory)
    coordinator = MutationCoordinator(
        # The SQLCipher factory has registered the concrete repositories for these
        # narrower structural UoW protocols in the existing identity/action builders.
        proposals=cast(Any, action_memory.action_proposals),
        prepared_display=PreparedMutationDisplayCipher(
            keys.profile.root_key,
            source_key_id=keys.profile.key_id,
            household_id=household_id,
        ),
        mapper=mapper,
        authority=authority,
        clock=clock,
        ids=ids,
        uow_factory=cast(Any, mutation_scope),
        actions=cast(ActionMutationCoordinatorPort, action_memory.action_mutations),
    )
    results = OwnerProfileExportResults(
        uow_factory=cast(Any, mutation_scope),
        authority=authority,
        proposals=cast(Any, action_memory.action_proposals),
        authentication=authentication,
        store=action_memory.action_results,
        clock=clock,
    )
    return OwnerProfileMutationRuntime(
        auth=ports,
        reads=reads,
        mutations=coordinator,
        profile_mutations=OwnerProfileMutationPorts(
            mutations=coordinator, export_view=results.view_for_receipt
        ),
        downloads=OwnerDownloadPorts(consume_once=results.consume_once, monotonic=clock.monotonic),
        memory_approvals=locators,
    )
