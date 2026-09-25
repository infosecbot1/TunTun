from __future__ import annotations

import base64
import json
from datetime import timedelta
from types import SimpleNamespace
from typing import Any, cast
from uuid import uuid4

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
    SqlCloudActivationEvidenceStore,
)
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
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
from tuntun_core.bootstrap.owner_provider_budget_sources import (
    OwnerProviderBudgetReadSources,
)
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.providers.openai_speech_activation_commissioning import (
    openai_speech_activation_snapshot_uuid,
    require_current_openai_speech_policy_in_transaction,
)
from tuntun_core.services.providers.review import (
    commission_openai_provider_review_for_owner_attended_ceremony,
)
from tuntun_core.services.providers.tts_activation import (
    ProductionCloudSttActivationEvidenceVerifier,
    ProductionCloudTtsActivationEvidenceVerifier,
    encode_cloud_stt_activation_evidence,
    encode_cloud_tts_activation_evidence,
)

from tests.identity_support import (
    build_test_task1_accounting_factory,
    task1_test_identity_keys,
)
from tests.integration.data_lifecycle.test_export_delete import (
    _CompletingManagedBackupCatalog,
    _profile_export_verifier,
    _profile_export_writer,
)
from tests.integration.providers import test_sql_cloud_activation_evidence_store as activation
from tests.integration.storage import test_owner_profile_mutations as mutation_support
from tests.integration.storage import test_owner_provider_budget_views as provider_support
from tests.integration.storage import test_production_owner_passkeys as passkeys
from tests.owner_privacy_read_support import disabled_owner_privacy_read_bundles
from tests.security.test_loopback_dpop import _proof
from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources

pytestmark = pytest.mark.asyncio
pytest_plugins = ("tests.integration.storage.conftest",)


async def _sources(
    *,
    engine: Any,
    factory: Any,
    clock: Any,
) -> OwnerProviderBudgetReadSources:
    identities = provider_support.RuntimeIdentities()
    with UnitOfWork(engine) as transaction:
        commission_openai_provider_review_for_owner_attended_ceremony(
            transaction,
            identities,
            source_capture=b"synthetic authenticated owner review",
            hard_limit_response=(
                b'{"object":"project.spend_limit","threshold_amount":10000,'
                b'"currency":"USD","interval":"month",'
                b'"enforcement":{"status":"enforcing"}}'
            ),
            observed_project_id=provider_support.PROJECT_ID,
            expected_provider_version=1,
            expires_at=clock.now() + timedelta(days=1),
            allow_attended_commissioning=True,
            now=clock.now(),
        )
        transaction.commit()
    with UnitOfWork(engine) as transaction:
        policy = require_current_openai_speech_policy_in_transaction(
            transaction,
            runtime_identity=identities.identity,
            observed_at=clock.now(),
        )
        transaction.rollback()
    review_id = openai_speech_activation_snapshot_uuid("review", policy)
    stt = activation._bind_stt(
        activation._cloud_stt_evidence(
            review_receipt_id=review_id,
            provenance_receipt_id=openai_speech_activation_snapshot_uuid(
                "stt-provenance",
                policy,
            ),
            measured_at=clock.now(),
        ),
        issued_at=clock.now(),
        expires_at=clock.now() + timedelta(minutes=5),
    )
    tts = activation._bind_tts(
        activation._cloud_tts_evidence(
            review_receipt_id=review_id,
            provenance_receipt_id=openai_speech_activation_snapshot_uuid(
                "tts-provenance",
                policy,
            ),
            measured_at=clock.now(),
        ),
        issued_at=clock.now(),
        expires_at=clock.now() + timedelta(minutes=5),
    )
    activation_store = SqlCloudActivationEvidenceStore(
        factory,
        stt_verifier=ProductionCloudSttActivationEvidenceVerifier(
            commitment_root=activation.ROOT,
            key_id=activation.KEY_ID,
        ),
        tts_verifier=ProductionCloudTtsActivationEvidenceVerifier(
            commitment_root=activation.ROOT,
            key_id=activation.KEY_ID,
        ),
        clock=clock,
    )
    await activation_store.upsert_openai_speech_pair(
        encode_cloud_stt_activation_evidence(stt),
        encode_cloud_tts_activation_evidence(tts),
    )
    identities.calls = 0
    return OwnerProviderBudgetReadSources(
        provider_defaults=provider_support._provider_defaults(),
        price_catalog=provider_support._reader_catalog(clock),
        runtime_identities=identities,
        activation_evidence=activation_store,
    )


async def test_authenticated_provider_budget_reads_expose_real_evidence_and_deny_revocation(
    migrated_database: Any,
) -> None:
    engine = migrated_database.engine
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, owner_id = passkeys._seed_owner_and_passkey(engine, private_key)
    keys = task1_test_identity_keys()
    clock = mutation_support.Clock()
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE webauthn_credentials SET rp_id=?,origin=?",
            (mutation_support._HTTP_RP_ID, mutation_support._HTTP_ORIGIN),
        )
        connection.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
            (
                ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id).seal_display_label(
                    household_id,
                    owner_id,
                    1,
                    "Owner",
                ),
                str(owner_id),
            ),
        )
    factory, budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
    try:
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
        lifecycle = build_sqlcipher_lifecycle_external_action_provider(
            factory,
            clock,
            keys,
            budget_guard=budget_guard,
            receipts=actions.action_receipts,
            action_results=actions.action_results,
            memory_queries=actions.memory_queries,
            subject_revocations=identity.subject_revocation_cascade,
            backups=_CompletingManagedBackupCatalog(),
            profile_export_verifier=_profile_export_verifier(),
            profile_export_writer=_profile_export_writer(migrated_database.path.parent),
        )
        install_lifecycle_external_action_provider(actions.action_provider_registry, lifecycle)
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
            authentication=cast(
                LocalAuthenticationService,
                identity.identity_services.authentication,
            ),
            relying_party=WebAuthnRelyingParty(
                rp_id=mutation_support._HTTP_RP_ID,
                origin=mutation_support._HTTP_ORIGIN,
                rp_name="Tuntun",
            ),
            provider_budget_read_sources=await _sources(
                engine=engine,
                factory=factory,
                clock=clock,
            ),
            reachy_access_read_sources=privacy_sources.reachy_access,
            offline_read_sources=privacy_sources.offline,
            privacy_read_sources=privacy_sources.privacy,
        )
        reservation_runtime = SimpleNamespace(
            engine=engine,
            household=household_id,
            clock=clock,
        )
        provider_support._seed_reservation(
            cast(Any, reservation_runtime),
            state="settled",
            amount=25_000_000,
        )
        provider_support._seed_reservation(
            cast(Any, reservation_runtime),
            state="reserved",
            amount=50_000_000,
        )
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
            public_key_options = json.loads(
                base64.b64decode(options.json()["public_key_options_json_b64"])
            )
            login = await client.post(
                "/api/v1/auth/login/passkey/verify",
                json={
                    "assertion": passkeys._assertion(
                        private_key=private_key,
                        challenge=passkeys._unb64url(public_key_options["challenge"]),
                        user_handle=passkeys._user_handle(household_id, owner_id),
                        origin=mutation_support._HTTP_ORIGIN,
                        rp_id=mutation_support._HTTP_RP_ID,
                    ).model_dump(mode="json"),
                    "proof_public_key_p256_jwk_b64": passkeys._proof_public_key_b64(proof_key),
                },
            )
            assert login.status_code == 200, login.text
            token = login.json()["loopback_token"]
            nonce = login.json()["proof_nonce"]

            async def signed(path: str, *, expect_nonce: bool = True) -> httpx.Response:
                nonlocal nonce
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
                assert response.headers["cache-control"] == "no-store"
                if expect_nonce:
                    nonce = response.headers["dpop-nonce"]
                return response

            providers = await signed("/api/v1/providers")
            assert providers.status_code == 200, providers.text
            provider_body = providers.json()
            assert provider_body["runtime_identity_observed_at"] is not None
            assert [provider["provider"] for provider in provider_body["providers"]] == ["openai"]
            assert provider_body["providers"][0]["availability"] == "ready"
            assert [route["availability"] for route in provider_body["providers"][0]["routes"]] == [
                "ready",
                "ready",
                "ready",
            ]

            budget = await signed("/api/v1/budget")
            assert budget.status_code == 200, budget.text
            assert budget.json() | {"generated_at": None} == {
                "generated_at": None,
                "month_key": "2026-09",
                "timezone": "Asia/Singapore",
                "soft_limit_micros_sgd": 100_000_000,
                "hard_limit_micros_sgd": 150_000_000,
                "spent_micros_sgd": 25_000_000,
                "reserved_micros_sgd": 50_000_000,
                "projected_micros_sgd": 75_000_000,
                "accounting_state": "recorded",
                "freeze": {"state": "none", "reason_code": None, "recorded_at": None},
                "state": "ok",
                "provider_review_state": "current",
                "pricing_state": "current",
                "updated_at": None,
            }

            with engine.begin() as connection:
                connection.exec_driver_sql(
                    "UPDATE runtime_settings SET value_json='{}',version=version+1 "
                    "WHERE key='provider.openai.cloud_stt.activation.current'"
                )
            malformed = await signed("/api/v1/providers")
            assert malformed.status_code == 200, malformed.text
            malformed_openai = malformed.json()["providers"][0]
            assert malformed_openai["availability"] == "unavailable"
            assert [route["activation"]["state"] for route in malformed_openai["routes"]] == [
                "unavailable",
                "not_required",
                "unavailable",
            ]

            with engine.begin() as connection:
                connection.exec_driver_sql(
                    "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
                    (str(household_id),),
                )
            revoked = await signed("/api/v1/budget", expect_nonce=False)
            assert revoked.status_code == 401
    finally:
        await factory.aclose()
