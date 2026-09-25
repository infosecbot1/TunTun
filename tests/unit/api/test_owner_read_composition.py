from __future__ import annotations

import importlib
import importlib.util
import inspect
from dataclasses import MISSING, fields
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
    SqlCloudActivationEvidenceStore,
)
from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
from tuntun_core.adapters.sqlcipher.owner_approval_history import (
    ApprovalHistoryVerificationKeys,
)
from tuntun_core.api.lifecycle_dtos import BackupFilter
from tuntun_core.api.owner_admin_dtos import ApprovalFilter, OwnerSearchFilter
from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
from tuntun_core.api.owner_reads import OwnerReadPorts
from tuntun_core.bootstrap import owner_mutations
from tuntun_core.bootstrap.action_memory import ActionMemoryRuntime
from tuntun_core.bootstrap.owner_mutations import OwnerProfileMutationRuntime
from tuntun_core.bootstrap.owner_provider_budget_sources import (
    OwnerProviderBudgetReadSources,
)
from tuntun_core.bootstrap.owner_search_catalog import build_owner_search_catalog
from tuntun_core.services.actions.proposals import ActionProposalService
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.budget.catalog import PriceCatalog
from tuntun_core.services.identity.consent import ConsentService
from tuntun_core.services.identity.runtime import (
    Task1IdentityKeyBundle,
    Task1IdentityKeyMaterial,
)
from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
from tuntun_core.services.providers.review import RuntimeProviderIdentity

from tests.owner_privacy_read_support import (
    DisabledOwnerPrivacyReadBundles,
    disabled_owner_privacy_read_bundles,
)
from tests.unit.api.test_owner_offline_sources import sources as _offline_sources
from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources

_NOW = datetime(2026, 9, 20, 8, 0, tzinfo=UTC)


class _Clock:
    def now(self) -> datetime:
        return _NOW

    def monotonic(self) -> float:
        return _NOW.timestamp()


def _keys() -> Task1IdentityKeyBundle:
    def material(index: int) -> Task1IdentityKeyMaterial:
        return Task1IdentityKeyMaterial(
            root_key=bytes([index]) + bytes(range(1, 32)),
            key_id=f"owner-read-key-{index}",
        )

    return Task1IdentityKeyBundle(
        profile=material(1),
        receipt=material(2),
        action_parameters=material(3),
        audit_chain=material(4),
        audit_payload=material(5),
    )


def _principal(household_id: UUID) -> AdminSessionPrincipal:
    return AdminSessionPrincipal(
        admin_session_id=uuid4(),
        household_id=household_id,
        subject_id=uuid4(),
        owner_generation=1,
        profile_version=1,
        session_version=1,
        access_mode="loopback",
        authenticated_at=_NOW,
        idle_expires_at=_NOW + timedelta(minutes=15),
        absolute_expires_at=_NOW + timedelta(hours=8),
    )


def _composition_module() -> Any:
    module_name = "tuntun_core.bootstrap.owner_read_views"
    assert importlib.util.find_spec(module_name) is not None, (
        "owner read composition implementation is required"
    )
    return importlib.import_module(module_name)


def _service_with_passkey_spy(
    calls: list[OwnerRequestContext],
    factory: AsyncUnitOfWorkFactory,
) -> ProductionOwnerPasskeyAuthService:
    service = object.__new__(ProductionOwnerPasskeyAuthService)
    service._uow_factory = factory

    async def passkeys(context: OwnerRequestContext) -> object:
        calls.append(context)
        return object()

    service.passkeys = passkeys  # type: ignore[method-assign]
    return service


def _auth(service: ProductionOwnerPasskeyAuthService) -> OwnerAuthPorts:
    return OwnerAuthPorts(
        login=service,
        loopback_proofs=service,
        sessions=service,
        step_up=service,
        credentials=service,
    )


def _consents() -> ConsentService:
    return object.__new__(ConsentService)


class _RuntimeIdentities:
    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        assert provider == "openai"
        return RuntimeProviderIdentity(
            project_id_commitment_sha256="0" * 64,
            credential_kind="project_service_account",
            admin_key_present=False,
        )


def _provider_budget_sources() -> OwnerProviderBudgetReadSources:
    return OwnerProviderBudgetReadSources(
        provider_defaults=ProviderDefaultsDocumentV1.model_validate(
            {
                "schema_version": "tuntun.provider-defaults.v1",
                "budget": {
                    "timezone": "Asia/Singapore",
                    "soft_limit_micros_sgd": 100_000_000,
                    "hard_limit_micros_sgd": 150_000_000,
                    "reservation_expiry_seconds": 300,
                },
                "providers": {
                    "openai": {
                        "sdk_retries": 0,
                        "telemetry_enabled": False,
                        "dedicated_project_required": True,
                        "provider_hard_limit": {
                            "currency": "USD",
                            "interval": "provider_month",
                            "maximum_threshold_micros_usd": 100_000_000,
                            "enforcement_status": "enforcing",
                            "runtime_admin_key_forbidden": True,
                        },
                    },
                    "qwen": None,
                },
            },
            strict=True,
        ),
        price_catalog=PriceCatalog(prices=(), fx=None),
        runtime_identities=_RuntimeIdentities(),
        activation_evidence=object.__new__(SqlCloudActivationEvidenceStore),
    )


def _matching_offline_sources(reachy_access_sources: Any) -> Any:
    return _offline_sources(
        boundary=reachy_access_sources.boundary,
        privacy_authority=reachy_access_sources.privacy_authority,
    )


def _disabled_sources(
    factory: AsyncUnitOfWorkFactory,
    clock: _Clock,
) -> DisabledOwnerPrivacyReadBundles:
    return disabled_owner_privacy_read_bundles(
        factory=factory,
        clock=clock,
        boundary=_reachy_access_sources(privacy_authority=None).boundary,
    )


def test_owner_profile_runtime_requires_real_read_bundle() -> None:
    runtime_fields = {field.name: field for field in fields(OwnerProfileMutationRuntime)}

    assert "reads" in runtime_fields
    assert runtime_fields["reads"].default is MISSING
    assert runtime_fields["reads"].default_factory is MISSING


def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    household_id = uuid4()
    factory = object.__new__(AsyncUnitOfWorkFactory)
    keys = _keys()
    clock = _Clock()
    service = _service_with_passkey_spy([], factory)
    auth = _auth(service)
    provider_budget_sources = _provider_budget_sources()
    keys = _keys()
    privacy_sources = _disabled_sources(factory, clock)
    reachy_access_sources = privacy_sources.reachy_access
    offline_read_sources = privacy_sources.offline
    privacy_read_sources = privacy_sources.privacy
    reads = object.__new__(OwnerReadPorts)
    action_memory = object.__new__(ActionMemoryRuntime)
    child_memory_consents = _consents()
    memory_queries = object.__new__(LocalMemoryQueryService)
    action_proposals = object.__new__(ActionProposalService)
    for name in (
        "action_provider_registry",
        "action_results",
        "action_provenance",
        "local_action_sources",
        "action_parameter_commitments",
        "action_mutations",
    ):
        object.__setattr__(action_memory, name, object())
    object.__setattr__(action_memory, "action_proposals", action_proposals)
    object.__setattr__(action_memory, "memory_queries", memory_queries)
    object.__setattr__(action_memory, "child_memory_consents", child_memory_consents)
    authentication = object.__new__(LocalAuthenticationService)
    relying_party = WebAuthnRelyingParty(
        rp_id="localhost",
        origin="http://localhost:8787",
        rp_name="Tuntun",
    )
    read_calls: list[dict[str, object]] = []
    locator_calls: list[dict[str, object]] = []
    locator = object()

    def build_reads(**dependencies: object) -> OwnerReadPorts:
        read_calls.append(dependencies)
        return reads

    def build_locator(**dependencies: object) -> object:
        locator_calls.append(dependencies)
        return locator

    class _Coordinator:
        async def prepare(self, *args: object) -> None:
            del args

        async def execute(self, *args: object) -> None:
            del args

    class _Results:
        async def view_for_receipt(self, *args: object) -> None:
            del args

        async def consume_once(self, *args: object) -> None:
            del args

    coordinator = _Coordinator()
    results = _Results()
    monkeypatch.setattr(
        owner_mutations,
        "require_lifecycle_external_action_provider_ready",
        lambda _: None,
    )
    monkeypatch.setattr(owner_mutations, "build_production_owner_auth_ports", lambda **_: auth)
    monkeypatch.setattr(owner_mutations, "build_owner_read_ports", build_reads)
    monkeypatch.setattr(owner_mutations, "SqlMemoryApprovalLocatorService", build_locator)
    monkeypatch.setattr(owner_mutations, "ProfileLifecycleActionMapper", lambda **_: object())
    monkeypatch.setattr(owner_mutations, "AtomicMutationScope", lambda _: object())
    monkeypatch.setattr(owner_mutations, "MutationCoordinator", lambda **_: coordinator)
    monkeypatch.setattr(owner_mutations, "OwnerProfileExportResults", lambda **_: results)

    object.__setattr__(action_memory, "child_memory_consents", object())
    with pytest.raises(TypeError, match="owner profile composition is incomplete"):
        owner_mutations.build_owner_profile_mutation_runtime(
            household_id=household_id,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            action_memory=action_memory,
            authentication=authentication,
            relying_party=relying_party,
            provider_budget_read_sources=provider_budget_sources,
            reachy_access_read_sources=reachy_access_sources,
            offline_read_sources=offline_read_sources,
            privacy_read_sources=privacy_read_sources,
        )
    assert read_calls == []
    object.__setattr__(action_memory, "child_memory_consents", child_memory_consents)

    split_sources = _reachy_access_sources()
    with pytest.raises(TypeError, match="owner profile read source composition mismatch"):
        owner_mutations.build_owner_profile_mutation_runtime(
            household_id=household_id,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            action_memory=action_memory,
            authentication=authentication,
            relying_party=relying_party,
            provider_budget_read_sources=provider_budget_sources,
            reachy_access_read_sources=reachy_access_sources,
            offline_read_sources=_matching_offline_sources(split_sources),
            privacy_read_sources=privacy_read_sources,
        )
    assert read_calls == []

    runtime = owner_mutations.build_owner_profile_mutation_runtime(
        household_id=household_id,
        async_uow_factory=factory,
        clock=clock,
        keys=keys,
        action_memory=action_memory,
        authentication=authentication,
        relying_party=relying_party,
        provider_budget_read_sources=provider_budget_sources,
        reachy_access_read_sources=reachy_access_sources,
        offline_read_sources=offline_read_sources,
        privacy_read_sources=privacy_read_sources,
    )

    assert runtime.auth is auth
    assert runtime.auth.login is service
    assert runtime.auth.loopback_proofs is service
    assert runtime.auth.sessions is service
    assert runtime.auth.step_up is service
    assert runtime.auth.credentials is service
    assert runtime.reads is reads
    assert runtime.memory_approvals is locator
    assert len(read_calls) == 1
    approval_history_keys = read_calls[0].pop("approval_history_keys")
    assert type(approval_history_keys) is ApprovalHistoryVerificationKeys
    assert approval_history_keys.request_decision_material is keys.action_parameters
    assert read_calls[0] == {
        "household_id": household_id,
        "async_uow_factory": factory,
        "clock": clock,
        "keys": keys,
        "auth": auth,
        "memory_queries": memory_queries,
        "action_proposals": action_proposals,
        "consents": child_memory_consents,
        "provider_budget_read_sources": provider_budget_sources,
        "reachy_access_read_sources": reachy_access_sources,
        "offline_read_sources": offline_read_sources,
        "privacy_read_sources": privacy_read_sources,
    }
    assert len(locator_calls) == 1
    assert locator_calls[0]["consents"] is child_memory_consents


@pytest.mark.asyncio
async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _composition_module()
    household_id = uuid4()
    factory = object.__new__(AsyncUnitOfWorkFactory)
    keys = _keys()
    clock = _Clock()
    passkey_calls: list[OwnerRequestContext] = []
    service = _service_with_passkey_spy(passkey_calls, factory)
    auth = _auth(service)
    memory_queries = object.__new__(LocalMemoryQueryService)
    action_proposals = object.__new__(ActionProposalService)
    consents = _consents()
    provider_budget_sources = _provider_budget_sources()
    privacy_sources = _disabled_sources(factory, clock)
    reachy_access_sources = privacy_sources.reachy_access
    offline_read_sources = privacy_sources.offline
    privacy_read_sources = privacy_sources.privacy
    metadata_captured: dict[str, object] = {}
    backup_captured: dict[str, object] = {}
    memory_captured: dict[str, object] = {}
    consent_captured: dict[str, object] = {}
    overview_captured: dict[str, object] = {}
    provider_budget_captured: dict[str, object] = {}
    reachy_access_captured: dict[str, object] = {}
    offline_captured: dict[str, object] = {}
    privacy_captured: dict[str, object] = {}
    approval_captured: dict[str, object] = {}
    search_captured: dict[str, object] = {}
    catalog_calls: list[tuple[ProviderDefaultsDocumentV1, object]] = []
    search_instances: list[object] = []
    backup_result = object()
    search_result = object()

    class _Metadata:
        def __init__(self, **dependencies: object) -> None:
            metadata_captured.update(dependencies)

        async def profile(self, context: OwnerRequestContext, profile_id: UUID) -> object:
            return (context, profile_id)

        async def profiles(self, context: OwnerRequestContext, filters: object) -> object:
            return (context, filters)

        async def enrollment(self, context: OwnerRequestContext, enrollment_id: UUID) -> object:
            return (context, enrollment_id)

    class _Backups:
        def __init__(self, **dependencies: object) -> None:
            backup_captured.update(dependencies)

        async def backups(
            self,
            context: OwnerRequestContext,
            filters: BackupFilter,
        ) -> object:
            assert type(filters) is BackupFilter
            return (context, filters, backup_result)

    class _Memories:
        def __init__(self, **dependencies: object) -> None:
            memory_captured.update(dependencies)

        async def memory(self, context: OwnerRequestContext, handle: str) -> object:
            return (context, handle)

        async def memories(self, context: OwnerRequestContext, filters: object) -> object:
            return (context, filters)

    class _Consents:
        def __init__(self, **dependencies: object) -> None:
            consent_captured.update(dependencies)

        async def consents(self, context: OwnerRequestContext, profile_id: UUID) -> object:
            return (context, profile_id)

    class _Overview:
        def __init__(self, **dependencies: object) -> None:
            overview_captured.update(dependencies)

        async def overview(self, context: OwnerRequestContext) -> object:
            return ("overview", context)

    class _ProviderBudget:
        def __init__(self, **dependencies: object) -> None:
            provider_budget_captured.update(dependencies)

        async def providers(self, context: OwnerRequestContext) -> object:
            return ("providers", context)

        async def budget(self, context: OwnerRequestContext) -> object:
            return ("budget", context)

    class _ReachyAccess:
        def __init__(self, **dependencies: object) -> None:
            reachy_access_captured.update(dependencies)

        async def reachy(self, context: OwnerRequestContext) -> object:
            return ("reachy", context)

        async def access(self, context: OwnerRequestContext) -> object:
            return ("access", context)

    class _Offline:
        def __init__(self, **dependencies: object) -> None:
            offline_captured.update(dependencies)

        async def offline(self, context: OwnerRequestContext) -> object:
            return ("offline", context)

    class _Privacy:
        def __init__(self, **dependencies: object) -> None:
            privacy_captured.update(dependencies)

        async def privacy(self, context: OwnerRequestContext) -> object:
            return ("privacy", context)

    class _Approvals:
        def __init__(self, **dependencies: object) -> None:
            approval_captured.update(dependencies)

        async def approvals(
            self,
            context: OwnerRequestContext,
            filters: ApprovalFilter,
        ) -> object:
            return ("approvals", context, filters)

    class _Search:
        def __init__(self, **dependencies: object) -> None:
            search_captured.update(dependencies)
            search_instances.append(self)

        async def search(
            self,
            context: OwnerRequestContext,
            filters: OwnerSearchFilter,
        ) -> object:
            return (context, filters, search_result)

    def build_catalog(provider_defaults: ProviderDefaultsDocumentV1) -> object:
        catalog = build_owner_search_catalog(provider_defaults)
        catalog_calls.append((provider_defaults, catalog))
        return catalog

    monkeypatch.setattr(module, "OwnerReachyAccessReader", _ReachyAccess, raising=False)
    monkeypatch.setattr(module, "OwnerOfflineReader", _Offline, raising=False)
    monkeypatch.setattr(module, "OwnerPrivacyReader", _Privacy, raising=False)
    monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
    monkeypatch.setattr(module, "SqlOwnerBackupReader", _Backups, raising=False)
    monkeypatch.setattr(module, "SqlOwnerMemoryReader", _Memories, raising=False)
    monkeypatch.setattr(module, "SqlOwnerConsentReader", _Consents, raising=False)
    monkeypatch.setattr(module, "SqlOwnerOverviewReader", _Overview)
    monkeypatch.setattr(module, "SqlOwnerProviderBudgetReader", _ProviderBudget, raising=False)
    monkeypatch.setattr(module, "SqlOwnerApprovalReader", _Approvals, raising=False)
    # Keep the pre-binding RED behavioral even before these imports exist in composition.
    monkeypatch.setattr(module, "build_owner_search_catalog", build_catalog, raising=False)
    monkeypatch.setattr(module, "SqlOwnerSearchReader", _Search, raising=False)
    approval_history_keys = ApprovalHistoryVerificationKeys(keys.action_parameters)
    reads = module.build_owner_read_ports(
        household_id=household_id,
        async_uow_factory=factory,
        clock=clock,
        keys=keys,
        auth=auth,
        memory_queries=memory_queries,
        action_proposals=action_proposals,
        consents=consents,
        provider_budget_read_sources=provider_budget_sources,
        reachy_access_read_sources=reachy_access_sources,
        offline_read_sources=offline_read_sources,
        privacy_read_sources=privacy_read_sources,
        approval_history_keys=approval_history_keys,
    )

    assert type(reads) is OwnerReadPorts
    expected_dependencies = {
        "household_id": household_id,
        "async_uow_factory": factory,
        "clock": clock,
        "keys": keys,
        "authority": service,
    }
    assert metadata_captured == expected_dependencies
    assert backup_captured == expected_dependencies
    assert memory_captured == {
        **expected_dependencies,
        "memory_queries": memory_queries,
        "action_proposals": action_proposals,
    }
    assert consent_captured == {
        "household_id": household_id,
        "async_uow_factory": factory,
        "clock": clock,
        "authority": service,
        "consents": consents,
    }
    assert provider_budget_captured == {
        "household_id": household_id,
        "async_uow_factory": factory,
        "clock": clock,
        "authority": service,
        "sources": provider_budget_sources,
    }
    assert overview_captured == consent_captured
    for name, value in overview_captured.items():
        assert value is consent_captured[name]
    assert reads.memory_reader.__self__ is reads.memory_list_reader.__self__
    assert reachy_access_captured == {
        "household_id": household_id,
        "async_uow_factory": factory,
        "clock": clock,
        "authority": service,
        "sources": reachy_access_sources,
    }
    assert offline_captured == {
        "household_id": household_id,
        "async_uow_factory": factory,
        "clock": clock,
        "authority": service,
        "sources": offline_read_sources,
    }
    assert privacy_captured == {
        "household_id": household_id,
        "async_uow_factory": factory,
        "clock": clock,
        "authority": service,
        "sources": privacy_read_sources,
    }
    assert approval_captured == {
        **expected_dependencies,
        "consents": consents,
        "history_keys": approval_history_keys,
    }
    assert len(catalog_calls) == 1
    catalog_defaults, catalog = catalog_calls[0]
    assert catalog_defaults is provider_budget_sources.provider_defaults
    expected_search_dependencies = {
        **expected_dependencies,
        "catalog": catalog,
    }
    assert search_captured == expected_search_dependencies
    for name, value in expected_search_dependencies.items():
        assert search_captured[name] is value
    assert len(search_instances) == 1
    search_reader = getattr(reads.owner_search_reader, "__self__", None)
    assert search_reader is search_instances[0]
    assert reads.provider_list_reader.__self__ is not search_reader
    assert reads.bound_boundary is reachy_access_sources.boundary
    context = OwnerRequestContext(principal=_principal(household_id))
    await reads.passkeys(context)
    assert passkey_calls == [context]
    filters = BackupFilter()
    assert await reads.backups(context, filters) == (context, filters, backup_result)
    profile_id = uuid4()
    assert await reads.consents(context, profile_id) == (context, profile_id)
    assert await reads.providers(context) == ("providers", context)
    assert await reads.budget(context) == ("budget", context)
    assert await reads.reachy(context) == ("reachy", context)
    assert await reads.access(context) == ("access", context)
    assert await reads.offline(context) == ("offline", context)
    assert await reads.privacy(context) == ("privacy", context)
    assert await reads.overview(context) == ("overview", context)
    search_filter = OwnerSearchFilter(query="QZXVJ9371", limit=8)
    assert await reads.owner_search_reader(context, search_filter) == (
        context,
        search_filter,
        search_result,
    )
    approval_filter = ApprovalFilter()
    assert await reads.approvals(context, approval_filter) == (
        "approvals",
        context,
        approval_filter,
    )

    wrong_context = OwnerRequestContext(principal=_principal(uuid4()))
    with pytest.raises(PermissionError, match="owner_read_household_mismatch"):
        await reads.passkeys(wrong_context)
    assert passkey_calls == [context]

    unsupported_calls = (
        (reads.search_status_reader, (context,)),
        (reads.audit_list_reader, (context, object())),
    )
    assert len(unsupported_calls) == 2
    for reader, arguments in unsupported_calls:
        with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
            await reader(*arguments)


def test_owner_read_builder_rejects_equal_byte_foreign_history_material_before_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _composition_module()
    household_id = uuid4()
    factory = object.__new__(AsyncUnitOfWorkFactory)
    keys = _keys()
    clock = _Clock()
    service = _service_with_passkey_spy([], factory)
    source_calls: list[object] = []

    class _Metadata:
        def __init__(self, **dependencies: object) -> None:
            source_calls.append(dependencies)

    monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
    copied_material = Task1IdentityKeyMaterial(
        root_key=keys.action_parameters.root_key,
        key_id=keys.action_parameters.key_id,
    )
    privacy_sources = _disabled_sources(factory, clock)
    with pytest.raises(TypeError, match="owner read approval history keys mismatch"):
        module.build_owner_read_ports(
            household_id=household_id,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            auth=_auth(service),
            memory_queries=object.__new__(LocalMemoryQueryService),
            action_proposals=object.__new__(ActionProposalService),
            consents=_consents(),
            provider_budget_read_sources=_provider_budget_sources(),
            reachy_access_read_sources=privacy_sources.reachy_access,
            offline_read_sources=privacy_sources.offline,
            privacy_read_sources=privacy_sources.privacy,
            approval_history_keys=ApprovalHistoryVerificationKeys(copied_material),
        )
    assert source_calls == []


@pytest.mark.parametrize(
    "replacement",
    [
        OwnerAuthPorts(login=None, loopback_proofs=None, sessions=None),
        OwnerAuthPorts(
            login=cast(Any, SimpleNamespace()),
            loopback_proofs=cast(Any, SimpleNamespace()),
            sessions=cast(Any, SimpleNamespace()),
            step_up=cast(Any, SimpleNamespace()),
            credentials=cast(Any, SimpleNamespace()),
        ),
    ],
)
def test_owner_read_builder_rejects_incomplete_authority_before_source(
    replacement: OwnerAuthPorts,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _composition_module()
    source_calls: list[object] = []

    class _Metadata:
        def __init__(self, **dependencies: object) -> None:
            source_calls.append(dependencies)

    monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
    memory_queries = object.__new__(LocalMemoryQueryService)
    action_proposals = object.__new__(ActionProposalService)
    consents = _consents()
    provider_budget_sources = _provider_budget_sources()
    keys = _keys()
    factory = object.__new__(AsyncUnitOfWorkFactory)
    clock = _Clock()
    privacy_sources = _disabled_sources(factory, clock)
    with pytest.raises(TypeError, match="owner read composition authority is incomplete"):
        module.build_owner_read_ports(
            household_id=uuid4(),
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            auth=replacement,
            memory_queries=memory_queries,
            action_proposals=action_proposals,
            consents=consents,
            provider_budget_read_sources=provider_budget_sources,
            reachy_access_read_sources=privacy_sources.reachy_access,
            offline_read_sources=privacy_sources.offline,
            privacy_read_sources=privacy_sources.privacy,
            approval_history_keys=ApprovalHistoryVerificationKeys(keys.action_parameters),
        )
    assert source_calls == []


def test_owner_read_builder_rejects_split_authority_before_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _composition_module()
    factory = object.__new__(AsyncUnitOfWorkFactory)
    clock = _Clock()
    service = _service_with_passkey_spy([], factory)
    other = _service_with_passkey_spy([], factory)
    source_calls: list[object] = []
    search_calls: list[dict[str, object]] = []

    class _Metadata:
        def __init__(self, **dependencies: object) -> None:
            source_calls.append(dependencies)

    class _Search:
        def __init__(self, **dependencies: object) -> None:
            search_calls.append(dependencies)

    monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
    monkeypatch.setattr(module, "SqlOwnerSearchReader", _Search, raising=False)
    memory_queries = object.__new__(LocalMemoryQueryService)
    action_proposals = object.__new__(ActionProposalService)
    consents = _consents()
    provider_budget_sources = _provider_budget_sources()
    keys = _keys()
    privacy_sources = _disabled_sources(factory, clock)
    split = OwnerAuthPorts(
        login=service,
        loopback_proofs=service,
        sessions=service,
        step_up=other,
        credentials=service,
    )
    with pytest.raises(TypeError, match="owner read composition authority is incomplete"):
        module.build_owner_read_ports(
            household_id=uuid4(),
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            auth=split,
            memory_queries=memory_queries,
            action_proposals=action_proposals,
            consents=consents,
            provider_budget_read_sources=provider_budget_sources,
            reachy_access_read_sources=privacy_sources.reachy_access,
            offline_read_sources=privacy_sources.offline,
            privacy_read_sources=privacy_sources.privacy,
            approval_history_keys=ApprovalHistoryVerificationKeys(keys.action_parameters),
        )
    assert source_calls == []
    assert search_calls == []


def test_owner_read_builder_rejects_malformed_provider_defaults_before_search(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _composition_module()
    factory = object.__new__(AsyncUnitOfWorkFactory)
    clock = _Clock()
    keys = _keys()
    service = _service_with_passkey_spy([], factory)
    privacy_sources = _disabled_sources(factory, clock)
    valid_sources = _provider_budget_sources()
    malformed_sources = OwnerProviderBudgetReadSources(
        provider_defaults=ProviderDefaultsDocumentV1.model_construct(),
        price_catalog=valid_sources.price_catalog,
        runtime_identities=valid_sources.runtime_identities,
        activation_evidence=valid_sources.activation_evidence,
    )
    search_calls: list[dict[str, object]] = []

    class _Search:
        def __init__(self, **dependencies: object) -> None:
            search_calls.append(dependencies)

    monkeypatch.setattr(module, "SqlOwnerSearchReader", _Search, raising=False)
    with pytest.raises(ValidationError):
        module.build_owner_read_ports(
            household_id=uuid4(),
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            auth=_auth(service),
            memory_queries=object.__new__(LocalMemoryQueryService),
            action_proposals=object.__new__(ActionProposalService),
            consents=_consents(),
            provider_budget_read_sources=malformed_sources,
            reachy_access_read_sources=privacy_sources.reachy_access,
            offline_read_sources=privacy_sources.offline,
            privacy_read_sources=privacy_sources.privacy,
            approval_history_keys=ApprovalHistoryVerificationKeys(keys.action_parameters),
        )
    assert search_calls == []


def test_owner_read_builder_requires_exact_runtime_dependencies() -> None:
    module = _composition_module()
    parameters = inspect.signature(module.build_owner_read_ports).parameters
    for name in (
        "memory_queries",
        "action_proposals",
        "consents",
        "provider_budget_read_sources",
        "reachy_access_read_sources",
        "offline_read_sources",
        "privacy_read_sources",
        "approval_history_keys",
    ):
        assert name in parameters
        assert parameters[name].kind is inspect.Parameter.KEYWORD_ONLY
        assert parameters[name].default is inspect.Parameter.empty

    household_id = uuid4()
    factory = object.__new__(AsyncUnitOfWorkFactory)
    keys = _keys()
    clock = _Clock()
    service = _service_with_passkey_spy([], factory)
    auth = _auth(service)
    memory_queries = object.__new__(LocalMemoryQueryService)
    action_proposals = object.__new__(ActionProposalService)
    consents = _consents()
    provider_budget_sources = _provider_budget_sources()
    privacy_sources = _disabled_sources(factory, clock)
    reachy_access_sources = privacy_sources.reachy_access
    offline_read_sources = privacy_sources.offline
    privacy_read_sources = privacy_sources.privacy
    approval_history_keys = ApprovalHistoryVerificationKeys(keys.action_parameters)
    with pytest.raises(TypeError):
        module.build_owner_read_ports(
            household_id=household_id,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            auth=auth,
        )
    with pytest.raises(TypeError, match="approval_history_keys"):
        module.build_owner_read_ports(
            household_id=household_id,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            auth=auth,
            memory_queries=memory_queries,
            action_proposals=action_proposals,
            consents=consents,
            provider_budget_read_sources=provider_budget_sources,
            reachy_access_read_sources=reachy_access_sources,
            offline_read_sources=offline_read_sources,
            privacy_read_sources=privacy_read_sources,
        )
    with pytest.raises(TypeError, match="owner read composition is incomplete"):
        module.build_owner_read_ports(
            household_id=household_id,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            auth=auth,
            memory_queries=cast(Any, object()),
            action_proposals=action_proposals,
            consents=consents,
            provider_budget_read_sources=provider_budget_sources,
            reachy_access_read_sources=reachy_access_sources,
            offline_read_sources=offline_read_sources,
            privacy_read_sources=privacy_read_sources,
            approval_history_keys=approval_history_keys,
        )
    with pytest.raises(TypeError, match="owner read composition is incomplete"):
        module.build_owner_read_ports(
            household_id=household_id,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            auth=auth,
            memory_queries=memory_queries,
            action_proposals=cast(Any, object()),
            consents=consents,
            provider_budget_read_sources=provider_budget_sources,
            reachy_access_read_sources=reachy_access_sources,
            offline_read_sources=offline_read_sources,
            privacy_read_sources=privacy_read_sources,
            approval_history_keys=approval_history_keys,
        )
    with pytest.raises(TypeError, match="owner read composition is incomplete"):
        module.build_owner_read_ports(
            household_id=household_id,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            auth=auth,
            memory_queries=memory_queries,
            action_proposals=action_proposals,
            consents=cast(Any, object()),
            provider_budget_read_sources=provider_budget_sources,
            reachy_access_read_sources=reachy_access_sources,
            offline_read_sources=offline_read_sources,
            privacy_read_sources=privacy_read_sources,
            approval_history_keys=approval_history_keys,
        )
    with pytest.raises(TypeError, match="owner read composition is incomplete"):
        module.build_owner_read_ports(
            household_id=household_id,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            auth=auth,
            memory_queries=memory_queries,
            action_proposals=action_proposals,
            consents=consents,
            provider_budget_read_sources=cast(Any, object()),
            reachy_access_read_sources=reachy_access_sources,
            offline_read_sources=offline_read_sources,
            privacy_read_sources=privacy_read_sources,
            approval_history_keys=approval_history_keys,
        )
    with pytest.raises(TypeError, match="owner read composition is incomplete"):
        module.build_owner_read_ports(
            household_id=household_id,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            auth=auth,
            memory_queries=memory_queries,
            action_proposals=action_proposals,
            consents=consents,
            provider_budget_read_sources=provider_budget_sources,
            reachy_access_read_sources=reachy_access_sources,
            offline_read_sources=cast(Any, object()),
            privacy_read_sources=privacy_read_sources,
            approval_history_keys=approval_history_keys,
        )


@pytest.mark.parametrize("mismatch", ["boundary", "privacy"])
def test_owner_read_builder_rejects_split_read_sources_before_construction(
    mismatch: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _composition_module()
    source_calls: list[object] = []

    class _Metadata:
        def __init__(self, **dependencies: object) -> None:
            source_calls.append(dependencies)

    monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
    factory = object.__new__(AsyncUnitOfWorkFactory)
    clock = _Clock()
    privacy_sources = _disabled_sources(factory, clock)
    reachy_access_sources = _reachy_access_sources()
    other = _reachy_access_sources()
    offline_read_sources = _offline_sources(
        boundary=(other.boundary if mismatch == "boundary" else reachy_access_sources.boundary),
        privacy_authority=(
            other.privacy_authority
            if mismatch == "privacy"
            else reachy_access_sources.privacy_authority
        ),
    )
    service = _service_with_passkey_spy([], factory)
    keys = _keys()
    with pytest.raises(TypeError, match="owner read source composition mismatch"):
        module.build_owner_read_ports(
            household_id=uuid4(),
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            auth=_auth(service),
            memory_queries=object.__new__(LocalMemoryQueryService),
            action_proposals=object.__new__(ActionProposalService),
            consents=_consents(),
            provider_budget_read_sources=_provider_budget_sources(),
            reachy_access_read_sources=reachy_access_sources,
            offline_read_sources=offline_read_sources,
            privacy_read_sources=privacy_sources.privacy,
            approval_history_keys=ApprovalHistoryVerificationKeys(keys.action_parameters),
        )
    assert source_calls == []
