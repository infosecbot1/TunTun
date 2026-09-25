from __future__ import annotations

import base64
import json
from dataclasses import replace
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
import sqlalchemy as sa
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
    SqlCloudActivationEvidenceStore,
)
from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlManagedBackupCatalog
from tuntun_core.adapters.sqlcipher.owner_overview_views import SqlOwnerOverviewReader
from tuntun_core.adapters.sqlcipher.owner_search_views import SqlOwnerSearchReader
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.api.auth_dtos import PasskeyListView
from tuntun_core.api.identity_memory_dtos import EnrollmentView
from tuntun_core.api.lifecycle_dtos import BackupFilter, BackupListView
from tuntun_core.api.owner_admin_dtos import (
    ApprovalFilter,
    ApprovalListView,
    OwnerSearchFilter,
    OwnerSearchView,
)
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.profile_consent_dtos import (
    ConsentListView,
    ProfileFilter,
    ProfileListView,
    ProfileView,
)
from tuntun_core.bootstrap.owner_provider_budget_sources import (
    OwnerProviderBudgetReadSources,
)
from tuntun_core.services.budget.catalog import PriceCatalog
from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
from tuntun_core.services.providers.review import RuntimeProviderIdentity
from tuntun_core.services.storage_time import utc_storage

from tests import owner_lockout_support as lockout_support
from tests.integration.storage import test_production_owner_passkeys as passkey_support
from tests.owner_privacy_read_support import disabled_owner_privacy_read_bundles
from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = pytest.mark.asyncio


class _UnavailableRuntimeIdentities:
    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        del provider
        raise RuntimeError("synthetic runtime identity unavailable")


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
        runtime_identities=_UnavailableRuntimeIdentities(),
        activation_evidence=object.__new__(SqlCloudActivationEvidenceStore),
    )


async def test_direct_passkey_read_rejects_authority_before_credential_projection() -> None:
    principal = passkey_support._principal(
        passkey_support._uuid(9401),
        passkey_support._uuid(9402),
    )
    context = OwnerRequestContext(principal=principal)
    projection_calls: list[object] = []

    class _AdminSessions:
        async def require_principal_in_uow(self, supplied: Any, now: Any) -> Any:
            del now
            return supplied

    class _Credentials:
        async def list_active_for_subject_in_uow(self, *args: object, **kwargs: object) -> None:
            projection_calls.append((args, kwargs))
            raise AssertionError("credential projection ran after rejected authority")

    class _Uow:
        admin_sessions = _AdminSessions()
        webauthn_credentials = _Credentials()

        async def __aenter__(self) -> _Uow:
            return self

        async def __aexit__(self, *args: object) -> None:
            del args

    service = passkey_support._owner_service(lambda: _Uow(), None)

    async def reject_authority(*args: object) -> None:
        del args
        raise PermissionError("stale credential binding")

    service.require_current_in_uow = reject_authority
    with pytest.raises(PermissionError, match="stale credential binding"):
        await service.passkeys(context)
    assert projection_calls == []


def _accepted_direct_passkey_context(case: Any) -> OwnerRequestContext:
    from tests.fixtures.owner_lockout_custody import require_owner_observation

    assert case.phase == "guest_identity_base"
    assert case.identity.uow_factory is case.factory
    assert case.identity.identity_services is case.services
    assert case.custody["factory"] is case.factory
    assert case.custody["originals"] == []
    case.services.authentication.require_uow_factory(case.factory)
    require_owner_observation(case.custody)
    # The accepted empty phase starts at this exact original seed timestamp.
    # Preserve it rather than replacing the clock or shifting the principal.
    assert case.clock.now() == passkey_support._NOW
    private_key = ec.generate_private_key(ec.SECP256R1())
    engine = case.custody["engine"]
    household_id, subject_id = passkey_support._seed_owner_and_passkey(
        engine,
        private_key,
        custody=case.custody,
    )
    principal = passkey_support._principal(household_id, subject_id)
    context = OwnerRequestContext(principal=principal)
    # These remain explicit synthetic persisted session inputs, not WebAuthn
    # issuance, recovery qualification or a freshly issued action grant.
    passkey_support._seed_admin_session(engine, principal, custody=case.custody)
    passkey_support._seed_webauthn_session_authority(engine, principal, custody=case.custody)
    assert case.custody["originals"] == []
    require_owner_observation(case.custody)
    return context


@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_direct_passkey_read_returns_current_credential_metadata(
    lockout_case: Any,
) -> None:
    case = lockout_case
    context = _accepted_direct_passkey_context(case)

    async def exercise() -> None:
        service = passkey_support._owner_service(case.factory, None, case.clock)
        service.require_uow_factory(case.factory)
        result = await service.passkeys(context)

        assert type(result) is PasskeyListView
        assert len(result.passkeys) == 1
        assert result.passkeys[0].credential_id == passkey_support._uuid(9403)

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
@pytest.mark.parametrize("authority_change", ("changed", "revoked", "owner_epoch", "expired"))
async def test_direct_passkey_read_rejects_changed_revoked_or_expired_authority(
    lockout_case: Any,
    authority_change: str,
) -> None:
    case = lockout_case
    context = _accepted_direct_passkey_context(case)
    principal = context.principal

    async def exercise() -> None:
        statements = {
            "changed": (
                "UPDATE webauthn_credentials SET credential_version=2 WHERE id=?",
                (str(passkey_support._uuid(9403)),),
            ),
            "revoked": (
                "UPDATE webauthn_credentials SET revoked_at=? WHERE id=?",
                (utc_storage(passkey_support._NOW), str(passkey_support._uuid(9403))),
            ),
            "owner_epoch": (
                "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
                (str(principal.household_id),),
            ),
        }
        if authority_change in statements:
            statement, parameters = statements[authority_change]

            def mutate(connection: Any) -> None:
                connection.exec_driver_sql(statement, parameters)

            await lockout_support._canonical_sql(case.factory, mutate, commit=True)
        if authority_change == "expired":
            case.clock.advance(principal.absolute_expires_at - case.clock.now())
            assert case.clock.now() == principal.absolute_expires_at
        service = passkey_support._owner_service(case.factory, None, case.clock)
        service.require_uow_factory(case.factory)
        with pytest.raises(PermissionError):
            await service.passkeys(context)

    await lockout_support._canonical_await(case.factory, exercise())


async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
    migrated_database: Any,
) -> None:
    from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
    from tuntun_core.bootstrap.action_memory import (
        build_sqlcipher_action_memory_runtime,
        build_sqlcipher_lifecycle_external_action_provider,
        install_lifecycle_external_action_provider,
    )
    from tuntun_core.bootstrap.container import (
        build_task1_identity_container,
    )
    from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime
    from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
    from tuntun_core.services.budget.evidence import BudgetEvidenceService

    from tests.identity_support import build_test_task1_accounting_factory
    from tests.integration.data_lifecycle import test_backup_restore as backup_support
    from tests.integration.data_lifecycle.test_export_delete import (
        _CompletingManagedBackupCatalog,
        _insert_lifecycle_subject,
        _profile_export_verifier,
        _profile_export_writer,
        _task1_test_keys,
    )
    from tests.integration.storage import test_owner_profile_mutations as mutation_support
    from tests.security.test_loopback_dpop import _proof

    engine = migrated_database.engine
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, owner_id = passkey_support._seed_owner_and_passkey(engine, private_key)
    principal = passkey_support._principal(household_id, owner_id)
    context = OwnerRequestContext(principal=principal)
    passkey_support._seed_admin_session(engine, principal)
    passkey_support._seed_webauthn_session_authority(engine, principal)
    profile_id, child_id, enrollment_id, consent_id = uuid4(), uuid4(), uuid4(), uuid4()
    profile_label = "Shalini e\u0301 🌻"
    keys, clock = _task1_test_keys(), mutation_support.Clock()
    profile_crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE webauthn_credentials SET rp_id=?,origin=?",
            (mutation_support._HTTP_RP_ID, mutation_support._HTTP_ORIGIN),
        )
        connection.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
            (
                profile_crypto.seal_display_label(household_id, owner_id, 1, "Owner"),
                str(owner_id),
            ),
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=profile_id,
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=child_id,
            profile_class="k2",
            guardian_id=owner_id,
            guardian_generation=1,
        )
        connection.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
            (
                profile_crypto.seal_display_label(
                    household_id,
                    profile_id,
                    3,
                    profile_label,
                ),
                str(profile_id),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO consent_receipts "
            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
            "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
            "created_at,expires_at) VALUES(?,?,?,?,NULL,NULL,?,1,'p','d','k',?,?,NULL)",
            (
                str(consent_id),
                str(household_id),
                str(profile_id),
                str(owner_id),
                "face",
                b"c" * 32,
                utc_storage(passkey_support._NOW),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO enrollment_sessions "
            "(id,subject_id,modality,state,auth_receipt_id,consent_receipt_id,"
            "reenrollment_days,created_at,expires_at,closed_at,synthetic_template_id) "
            "VALUES(?,?,?,'requested',?,?,?,?,?,NULL,NULL)",
            (
                str(enrollment_id),
                str(profile_id),
                "face",
                str(uuid4()),
                str(consent_id),
                180,
                utc_storage(passkey_support._NOW),
                utc_storage(passkey_support._NOW + timedelta(minutes=10)),
            ),
        )

    factory, budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
    rollback_events: list[bool] = []
    observing_rollbacks = False
    try:

        class _ArchiveTrap(_CompletingManagedBackupCatalog):
            def __init__(self) -> None:
                self.calls: list[tuple[str, UUID]] = []

            async def delete_all_containing(self, profile_id: UUID) -> Any:
                self.calls.append(("delete", profile_id))
                return await super().delete_all_containing(profile_id)

            async def create_verified_post_deletion_once(
                self,
                job_id: UUID,
                profile_id: UUID,
            ) -> Any:
                self.calls.append(("create", profile_id))
                return await super().create_verified_post_deletion_once(job_id, profile_id)

        archive_trap = _ArchiveTrap()
        identity = build_task1_identity_container(
            factory,
            clock,
            keys,
            budget_guard=budget_guard,
            action_authorities_installed=True,
        )
        actions = build_sqlcipher_action_memory_runtime(
            factory,
            clock,
            keys,
            identity_services=identity.identity_services,
            budget_evidence=BudgetEvidenceService(
                bytes(range(32)),
                "budget-evidence-v1",
                clock,
            ),
        )
        provider = build_sqlcipher_lifecycle_external_action_provider(
            factory,
            clock,
            keys,
            budget_guard=budget_guard,
            receipts=actions.action_receipts,
            action_results=actions.action_results,
            memory_queries=actions.memory_queries,
            subject_revocations=identity.subject_revocation_cascade,
            backups=archive_trap,
            profile_export_verifier=_profile_export_verifier(),
            profile_export_writer=_profile_export_writer(migrated_database.path.parent),
        )
        install_lifecycle_external_action_provider(actions.action_provider_registry, provider)
        privacy_sources = disabled_owner_privacy_read_bundles(
            factory=factory,
            clock=clock,
            boundary=_reachy_access_sources(privacy_authority=None).boundary,
        )
        runtime = build_owner_profile_mutation_runtime(
            household_id=household_id,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            action_memory=actions,
            authentication=identity.identity_services.authentication,
            relying_party=WebAuthnRelyingParty(
                rp_id=mutation_support._HTTP_RP_ID,
                origin=mutation_support._HTTP_ORIGIN,
                rp_name="Tuntun",
            ),
            provider_budget_read_sources=_provider_budget_sources(),
            reachy_access_read_sources=privacy_sources.reachy_access,
            offline_read_sources=privacy_sources.offline,
            privacy_read_sources=privacy_sources.privacy,
        )
        backup_store = SqlManagedBackupCatalog(factory, clock=clock.now)
        expected_backup_states: dict[UUID, str] = {}
        for index in range(101):
            backup_id = UUID(int=10_000 + index)
            command = replace(
                backup_support._create_command(
                    migrated_database.path.parent,
                    backup_id,
                    "owner-recovery-v1",
                ),
                household_id=household_id,
            )
            await backup_store.begin_create(command)
            state = "creating"
            if index % 2:
                await backup_store.mark_failed(backup_id, "synthetic-runtime-failure")
                state = "failed"
            expected_backup_states[backup_id] = state
        expected_backup_order = [UUID(int=10_000 + index) for index in range(100, -1, -1)]

        service = runtime.auth.sessions
        assert service is not None
        assert all(
            slot is service
            for slot in (
                runtime.auth.login,
                runtime.auth.loopback_proofs,
                runtime.auth.step_up,
                runtime.auth.credentials,
            )
        )
        metadata = runtime.reads.profile_reader.__self__
        assert runtime.reads.profile_list_reader.__self__ is metadata
        assert runtime.reads.enrollment_reader.__self__ is metadata
        assert metadata._household_id == household_id
        assert metadata._factory is factory
        assert metadata._clock is clock
        assert metadata._keys is keys
        assert metadata._authority is service
        backups = runtime.reads.backup_list_reader.__self__
        assert runtime.reads.backups.__self__ is runtime.reads
        assert backups._household_id == household_id
        assert backups._factory is factory
        assert backups._clock is clock
        assert backups._authority is service
        memories = runtime.reads.memory_reader.__self__
        assert runtime.reads.memory_list_reader.__self__ is memories
        assert memories._household_id == household_id
        assert memories._factory is factory
        assert memories._clock is clock
        assert memories._authority is service
        assert memories._queries is actions.memory_queries
        assert memories._actions is actions.action_proposals
        provider_budget = runtime.reads.provider_list_reader.__self__
        assert runtime.reads.budget_reader.__self__ is provider_budget
        assert provider_budget._household_id == household_id
        assert provider_budget._factory is factory
        assert provider_budget._clock is clock
        assert provider_budget._authority is service
        search_reader = getattr(runtime.reads.owner_search_reader, "__self__", None)
        assert type(search_reader) is SqlOwnerSearchReader
        assert search_reader is not provider_budget
        approvals = runtime.reads.approval_list_reader.__self__
        assert runtime.reads.approvals.__self__ is runtime.reads
        assert approvals._household_id == household_id
        assert approvals._factory is factory
        assert approvals._clock is clock
        assert approvals._keys is keys
        assert approvals._authority is service
        assert approvals._consents is actions.child_memory_consents
        assert approvals._history_keys.request_decision_material is keys.action_parameters
        locator_tokens = runtime.memory_approvals._approval_tokens
        assert approvals._tokens is not locator_tokens
        assert approvals._tokens._household_id == locator_tokens._household_id == household_id
        assert (
            approvals._tokens._source_key_id
            == locator_tokens._source_key_id
            == keys.action_parameters.key_id
        )

        authority_uows: list[object] = []
        authority_contexts: list[OwnerRequestContext] = []
        original_require_current_in_uow = service.require_current_in_uow

        async def require_current_in_uow(
            uow: object,
            supplied_context: OwnerRequestContext,
            now: Any,
        ) -> OwnerRequestContext:
            authority_uows.append(uow)
            authority_contexts.append(supplied_context)
            return await original_require_current_in_uow(uow, supplied_context, now)

        service.require_current_in_uow = require_current_in_uow

        def record_rollback(connection: Any) -> None:
            del connection
            rollback_events.append(True)

        sa.event.listen(engine, "rollback", record_rollback)
        observing_rollbacks = True

        before_rollbacks = len(rollback_events)
        backup_first = await runtime.reads.backups(context, BackupFilter())
        assert type(backup_first) is BackupListView
        assert len(backup_first.items) == 100
        assert backup_first.next_cursor is not None
        assert len(rollback_events) == before_rollbacks + 1

        before_rollbacks = len(rollback_events)
        backup_second = await runtime.reads.backups(
            context,
            BackupFilter(cursor=backup_first.next_cursor),
        )
        assert len(backup_second.items) == 1
        assert backup_second.next_cursor is None
        assert len(rollback_events) == before_rollbacks + 1
        direct_items = backup_first.items + backup_second.items
        direct_ids = [
            backups._tokens.open_handle(context, item.backup_handle) for item in direct_items
        ]
        direct_id_states = {
            backups._tokens.open_handle(context, item.backup_handle): item.state
            for item in direct_items
        }
        assert direct_ids == expected_backup_order
        assert len(direct_id_states) == len(direct_items) == 101
        assert direct_id_states == expected_backup_states
        assert all(item.confirmation_label is None for item in direct_items)
        assert all(item.size_band is None for item in direct_items)
        assert all(item.chunk_count_band is None for item in direct_items)
        assert all(item.manifest_hash_hex is None for item in direct_items)
        assert len(authority_uows) == 2
        assert all(type(uow) is AsyncUnitOfWork for uow in authority_uows)
        assert archive_trap.calls == []

        with engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE webauthn_credentials SET credential_version=2 WHERE id=?",
                (str(passkey_support._uuid(9403)),),
            )
        before_rollbacks = len(rollback_events)
        with pytest.raises(PermissionError):
            await runtime.reads.backups(context, BackupFilter())
        assert len(rollback_events) == before_rollbacks + 1
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE webauthn_credentials SET credential_version=1 WHERE id=?",
                (str(passkey_support._uuid(9403)),),
            )
            connection.exec_driver_sql(
                "UPDATE admin_sessions SET session_version=2 WHERE id=?",
                (str(principal.admin_session_id),),
            )
        before_rollbacks = len(rollback_events)
        with pytest.raises(PermissionError):
            await runtime.reads.backups(context, BackupFilter())
        assert len(rollback_events) == before_rollbacks + 1
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE admin_sessions SET session_version=1 WHERE id=?",
                (str(principal.admin_session_id),),
            )

        passkey_result = await runtime.reads.passkeys(context)
        profile_result = await runtime.reads.profile(context, profile_id)
        enrollment_result = await runtime.reads.enrollment(context, enrollment_id)
        profile_list_result = await runtime.reads.profiles(context, ProfileFilter())
        before_rollbacks = len(rollback_events)
        owner_consent_result = await runtime.reads.consents(context, owner_id)
        child_consent_result = await runtime.reads.consents(context, child_id)
        assert type(passkey_result) is PasskeyListView
        assert type(profile_result) is ProfileView
        assert type(enrollment_result) is EnrollmentView
        assert type(profile_list_result) is ProfileListView
        assert type(owner_consent_result) is ConsentListView
        assert type(child_consent_result) is ConsentListView
        assert len(owner_consent_result.consents) == 7
        assert len(child_consent_result.consents) == 8
        assert len(rollback_events) == before_rollbacks + 2
        assert profile_result.display_label == profile_label
        assert enrollment_result.profile_id == profile_id
        assert {item.profile_id for item in profile_list_result.profiles} == {
            owner_id,
            profile_id,
            child_id,
        }

        before_rollbacks = len(rollback_events)
        approval_result = await runtime.reads.approvals(context, ApprovalFilter())
        assert type(approval_result) is ApprovalListView
        assert approval_result.items == ()
        assert approval_result.next_cursor is None
        assert len(rollback_events) == before_rollbacks + 1

        search_filter = OwnerSearchFilter(query="QZXVJ9371", limit=8)
        before_rollbacks = len(rollback_events)
        search_result = await runtime.reads.owner_search_reader(context, search_filter)
        assert search_result == OwnerSearchView(
            query=search_filter.query,
            results=(),
            truncated=False,
        )
        assert len(rollback_events) == before_rollbacks + 1

        unsupported_calls = (
            (runtime.reads.search_status_reader, (context,)),
            (runtime.reads.audit_list_reader, (context, object())),
        )
        assert len(unsupported_calls) == 2
        for reader, arguments in unsupported_calls:
            with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
                await reader(*arguments)

        privacy_reader = runtime.reads.privacy_reader.__self__
        assert privacy_reader._sources is privacy_sources.privacy
        assert privacy_reader._factory is factory
        assert privacy_reader._authority is service
        with pytest.raises(RuntimeError, match="^owner_privacy_observation_unavailable$"):
            await runtime.reads.privacy(context)

        app = create_owner_app(
            OwnerAppDependencies(
                boundary=runtime.reads.bound_boundary,
                auth=runtime.auth,
                reads=runtime.reads,
                profile_mutations=runtime.profile_mutations,
                downloads=runtime.downloads,
            )
        )
        proof_key = ec.generate_private_key(ec.SECP256R1())
        transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47000))
        async with httpx.AsyncClient(
            transport=transport,
            base_url=mutation_support._HTTP_ORIGIN,
            headers={"Origin": mutation_support._HTTP_ORIGIN},
        ) as client:
            options = await client.post("/api/v1/auth/login/passkey/options", json={})
            assert options.status_code == 200, options.text
            options_body = json.loads(
                base64.b64decode(options.json()["public_key_options_json_b64"])
            )
            login = await client.post(
                "/api/v1/auth/login/passkey/verify",
                json={
                    "assertion": passkey_support._assertion(
                        private_key=private_key,
                        challenge=passkey_support._unb64url(options_body["challenge"]),
                        user_handle=passkey_support._user_handle(household_id, owner_id),
                        origin=mutation_support._HTTP_ORIGIN,
                        rp_id=mutation_support._HTTP_RP_ID,
                    ).model_dump(mode="json"),
                    "proof_public_key_p256_jwk_b64": passkey_support._proof_public_key_b64(
                        proof_key
                    ),
                },
            )
            assert login.status_code == 200, login.text
            token = login.json()["loopback_token"]
            nonce = login.json()["proof_nonce"]

            async def signed(path: str) -> httpx.Response:
                nonlocal nonce
                prior_nonce = nonce
                response = await client.get(
                    path,
                    headers={
                        "Authorization": f"Tuntun {token}",
                        "DPoP": _proof(
                            proof_key,
                            method="GET",
                            url=mutation_support._HTTP_ORIGIN + path,
                            body=b"",
                            token=token,
                            nonce=nonce,
                            jti=str(uuid4()),
                        ),
                    },
                )
                assert "dpop-nonce" in response.headers, response.text
                nonce = response.headers["dpop-nonce"]
                assert nonce != prior_nonce
                return response

            supported = (
                (f"/api/v1/profiles/{profile_id}", "profile_id", str(profile_id)),
                ("/api/v1/profiles", "profiles", None),
                (
                    f"/api/v1/identity/enrollments/{enrollment_id}",
                    "enrollment_id",
                    str(enrollment_id),
                ),
                ("/api/v1/credentials/passkeys", "passkeys", None),
            )
            for path, field, expected in supported:
                response = await signed(path)
                assert response.status_code == 200, response.text
                assert response.headers["cache-control"] == "no-store"
                assert field in response.json()
                if expected is not None:
                    assert response.json()[field] == expected
                if field == "profile_id":
                    assert response.json()["display_label"] == profile_label
                if field == "profiles":
                    profile_json = next(
                        item
                        for item in response.json()["profiles"]
                        if item["profile_id"] == str(profile_id)
                    )
                    assert profile_json["display_label"] == profile_label

            before_rollbacks = len(rollback_events)
            owner_consents = await signed(f"/api/v1/profiles/{owner_id}/consents")
            assert owner_consents.status_code == 200, owner_consents.text
            assert owner_consents.headers["cache-control"] == "no-store"
            consent_body = owner_consents.json()
            assert consent_body["profile_id"] == str(owner_id)
            assert [item["purpose"] for item in consent_body["consents"]] == [
                "face",
                "voice",
                "personalization",
                "cloud_stt",
                "cloud_reasoning",
                "cloud_tts",
                "web_search",
            ]
            assert all(
                item["state"] == "missing"
                and item["updated_at"] is None
                and item["granted_at"] is None
                and item["expires_at"] is None
                for item in consent_body["consents"]
            )
            assert len(rollback_events) == before_rollbacks + 1

            before_rollbacks = len(rollback_events)
            child_consents = await signed(f"/api/v1/profiles/{child_id}/consents")
            assert child_consents.status_code == 200, child_consents.text
            assert child_consents.headers["cache-control"] == "no-store"
            child_consent_body = child_consents.json()
            assert child_consent_body["profile_id"] == str(child_id)
            assert [item["purpose"] for item in child_consent_body["consents"]] == [
                "face",
                "voice",
                "personalization",
                "cloud_stt",
                "cloud_reasoning",
                "cloud_tts",
                "child_durable_memory_v1",
                "private_beta_child_trial",
            ]
            assert all(
                item["state"] == "missing"
                and item["updated_at"] is None
                and item["granted_at"] is None
                and item["expires_at"] is None
                for item in child_consent_body["consents"]
            )
            assert len(rollback_events) == before_rollbacks + 1

            before_rollbacks = len(rollback_events)
            approvals_response = await signed("/api/v1/approvals")
            assert approvals_response.status_code == 200, approvals_response.text
            assert approvals_response.headers["cache-control"] == "no-store"
            assert approvals_response.json() == {"items": [], "next_cursor": None}
            assert len(rollback_events) == before_rollbacks + 1

            consent_reader = runtime.reads.consent_list_reader.__self__
            assert consent_reader._household_id == household_id
            assert consent_reader._factory is factory
            assert consent_reader._clock is clock
            assert consent_reader._authority is service
            assert consent_reader._consents is actions.child_memory_consents
            # This separate legacy enrollment fixture deliberately has an invalid
            # consent signature. Enabling the reader must not turn it into a grant.
            corrupt_consents = await signed(f"/api/v1/profiles/{profile_id}/consents")
            assert corrupt_consents.status_code == 503
            assert corrupt_consents.json() == {"detail": {"code": "owner_read_unavailable"}}

            before_rollbacks = len(rollback_events)
            backup_response_first = await signed("/api/v1/backups")
            assert backup_response_first.status_code == 200, backup_response_first.text
            assert backup_response_first.headers["cache-control"] == "no-store"
            backup_body_first = backup_response_first.json()
            assert len(backup_body_first["items"]) == 100
            assert backup_body_first["next_cursor"] is not None
            assert len(rollback_events) == before_rollbacks + 1

            before_rollbacks = len(rollback_events)
            backup_response_second = await signed(
                f"/api/v1/backups?cursor={backup_body_first['next_cursor']}"
            )
            assert backup_response_second.status_code == 200, backup_response_second.text
            assert backup_response_second.headers["cache-control"] == "no-store"
            backup_body_second = backup_response_second.json()
            assert len(backup_body_second["items"]) == 1
            assert backup_body_second["next_cursor"] is None
            assert len(rollback_events) == before_rollbacks + 1
            http_items = backup_body_first["items"] + backup_body_second["items"]
            http_context = authority_contexts[-1]
            http_id_states: dict[UUID, str] = {}
            http_ids: list[UUID] = []
            for item in http_items:
                handle, state = item["backup_handle"], item["state"]
                assert type(handle) is str
                assert type(state) is str
                backup_id = backups._tokens.open_handle(http_context, handle)
                assert backup_id not in http_id_states
                http_ids.append(backup_id)
                http_id_states[backup_id] = state
            assert http_ids == expected_backup_order
            assert len(http_id_states) == len(http_items) == 101
            assert http_id_states == expected_backup_states
            assert archive_trap.calls == []

            unavailable = await signed("/api/v1/overview")
            # This whole-household read encounters the deliberately corrupt adult
            # FACE receipt above; it must fail, not return a healthy partial count.
            overview_reader = runtime.reads.overview_reader.__self__
            assert type(overview_reader) is SqlOwnerOverviewReader
            assert overview_reader._household_id == household_id
            assert overview_reader._factory is factory
            assert overview_reader._clock is clock
            assert overview_reader._authority is service
            assert overview_reader._consents is actions.child_memory_consents
            assert unavailable.status_code == 503
            assert unavailable.headers["cache-control"] == "no-store"
            assert unavailable.json() == {"detail": {"code": "owner_read_unavailable"}}

            original_revalidate = service.require_current_loopback_principal
            final_checks = 0

            async def revoke_before_publication(current: Any) -> Any:
                nonlocal final_checks
                final_checks += 1
                if final_checks == 2:
                    with engine.begin() as connection:
                        connection.exec_driver_sql(
                            "UPDATE current_owner_authority SET owner_generation=2 "
                            "WHERE household_id=?",
                            (str(household_id),),
                        )
                return await original_revalidate(current)

            service.require_current_loopback_principal = revoke_before_publication
            before_rollbacks = len(rollback_events)
            rejected = await signed("/api/v1/backups")
            assert rejected.status_code == 401
            assert rejected.headers["cache-control"] == "no-store"
            assert final_checks == 2
            assert len(rollback_events) > before_rollbacks

        before_rollbacks = len(rollback_events)
        with pytest.raises(PermissionError):
            await runtime.reads.backups(context, BackupFilter())
        assert len(rollback_events) == before_rollbacks + 1
        assert archive_trap.calls == []
    finally:
        if observing_rollbacks:
            sa.event.remove(engine, "rollback", record_rollback)
        await factory.aclose()
