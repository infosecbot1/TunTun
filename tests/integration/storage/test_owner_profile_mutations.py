from __future__ import annotations

import base64
import json
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
    SqlCloudActivationEvidenceStore,
)
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.api.auth_dtos import BoundActionRequest, BoundPasskeyAssertionRequest
from tuntun_core.api.middleware import OwnerApiBoundaryConfig
from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.profile_action_mapper import ProfileDeleteIntent, ProfileExportIntent
from tuntun_core.bootstrap.action_memory import (
    build_sqlcipher_action_memory_runtime,
    build_sqlcipher_lifecycle_external_action_provider,
    install_lifecycle_external_action_provider,
)
from tuntun_core.bootstrap.container import (
    build_task1_identity_container,
)
from tuntun_core.bootstrap.owner_mutations import (
    OwnerProfileMutationRuntime,
    build_owner_profile_mutation_runtime,
)
from tuntun_core.bootstrap.owner_provider_budget_sources import (
    OwnerProviderBudgetReadSources,
)
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.budget.catalog import PriceCatalog
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.data_lifecycle.deletion import ManagedBackupReconciliationPending
from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
from tuntun_core.services.providers.review import RuntimeProviderIdentity

from tests.identity_support import build_test_task1_accounting_factory
from tests.integration.api import test_owner_app_composition as api_support
from tests.integration.data_lifecycle.test_export_delete import (
    _CompletingManagedBackupCatalog,
    _insert_lifecycle_subject,
    _profile_export_verifier,
    _profile_export_writer,
    _task1_test_keys,
)
from tests.integration.storage import test_production_owner_passkeys as passkeys
from tests.owner_privacy_read_support import disabled_owner_privacy_read_bundles
from tests.security.test_loopback_dpop import _proof
from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources

_HTTP_ORIGIN = "http://127.0.0.1:8787"
_HTTP_RP_ID = "127.0.0.1"


class Clock(passkeys._Clock):
    def monotonic(self) -> float:
        return self.now().timestamp()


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


class _PendingOnceBackups(_CompletingManagedBackupCatalog):
    def __init__(self):
        self.pending = True

    async def delete_all_containing(self, profile_id):
        if self.pending:
            self.pending = False
            raise ManagedBackupReconciliationPending("private backup reconciliation detail")
        return await super().delete_all_containing(profile_id)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "intent_type,through_http,pending_backup",
    [
        (ProfileExportIntent, False, False),
        (ProfileDeleteIntent, False, False),
        (ProfileExportIntent, True, False),
        (ProfileDeleteIntent, True, False),
        (ProfileDeleteIntent, True, True),
    ],
)
async def test_owner_profile_lifecycle_uses_real_admin_session_without_conversation_alias(
    migrated_database: Any,
    intent_type: type[ProfileExportIntent] | type[ProfileDeleteIntent],
    through_http: bool,
    pending_backup: bool,
) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, owner_id = passkeys._seed_owner_and_passkey(migrated_database.engine, private_key)
    principal = passkeys._principal(household_id, owner_id)
    context = OwnerRequestContext(principal=principal)
    if not through_http:
        passkeys._seed_admin_session(migrated_database.engine, principal)
        passkeys._seed_webauthn_session_authority(migrated_database.engine, principal)
    profile_id = uuid4()
    keys, clock = _task1_test_keys(), Clock()
    with migrated_database.engine.begin() as connection:
        if through_http:
            connection.exec_driver_sql(
                "UPDATE webauthn_credentials SET rp_id=?,origin=?", (_HTTP_RP_ID, _HTTP_ORIGIN)
            )
        _insert_lifecycle_subject(connection, household_id=household_id, subject_id=profile_id)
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
        assert connection.exec_driver_sql("SELECT count(*) FROM sessions").scalar_one() == 0
    factory, budget_guard = build_test_task1_accounting_factory(
        migrated_database.engine,
        clock,
        keys,
    )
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
            budget_evidence=BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", clock),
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
            backups=_PendingOnceBackups() if pending_backup else _CompletingManagedBackupCatalog(),
            profile_export_verifier=_profile_export_verifier(),
            profile_export_writer=_profile_export_writer(migrated_database.path.parent),
        )
        install_lifecycle_external_action_provider(actions.action_provider_registry, provider)
        privacy_sources = disabled_owner_privacy_read_bundles(
            factory=factory,
            clock=clock,
            boundary=_reachy_access_sources(privacy_authority=None).boundary,
        )
        owner = build_owner_profile_mutation_runtime(
            household_id=household_id,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            action_memory=actions,
            authentication=identity.identity_services.authentication,
            relying_party=WebAuthnRelyingParty(
                rp_id=_HTTP_RP_ID if through_http else passkeys._RP_ID,
                origin=_HTTP_ORIGIN if through_http else passkeys._ORIGIN,
                rp_name="Tuntun",
            ),
            provider_budget_read_sources=_provider_budget_sources(),
            reachy_access_read_sources=privacy_sources.reachy_access,
            offline_read_sources=privacy_sources.offline,
            privacy_read_sources=privacy_sources.privacy,
        )
        if through_http:
            await _exercise_http_runtime(
                owner,
                private_key,
                household_id,
                owner_id,
                profile_id,
                intent_type,
                migrated_database.engine,
                pending_backup,
            )
            return
        authentication = owner.auth.step_up
        assert authentication is not None
        coordinator = owner.mutations
        intent = intent_type(profile_id=profile_id, exact_label="Shalini")
        idempotency_key = uuid4()
        with pytest.raises(PermissionError, match="profile_confirmation_label_mismatch"):
            await coordinator.prepare(
                context, intent.model_copy(update={"exact_label": "wrong"}), idempotency_key
            )
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql("SELECT count(*) FROM prepared_mutations").scalar_one()
                == 0
            )
        prepared = await coordinator.prepare(context, intent, idempotency_key)
        assert prepared.prepared_review is None
        repeated = await coordinator.prepare(context, intent, idempotency_key)
        assert repeated == prepared
        with pytest.raises(PermissionError, match="prepared_mutation_intent_mismatch"):
            await coordinator.prepare(
                context, intent.model_copy(update={"exact_label": "changed"}), idempotency_key
            )
        assert prepared.binding.subject_id == owner_id != profile_id
        assert prepared.binding.session_id == principal.admin_session_id
        assert prepared.binding.resource_id == profile_id
        assert prepared.proposal.required_assurance == "passkey_verified"
        with migrated_database.engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT count(*) FROM sessions").scalar_one() == 0
            assert (
                connection.exec_driver_sql("SELECT count(*) FROM action_proposals").scalar_one()
                == 1
            )
            assert (
                connection.exec_driver_sql("SELECT count(*) FROM prepared_mutations").scalar_one()
                == 1
            )
            encrypted = connection.exec_driver_sql(
                "SELECT display_ciphertext FROM prepared_mutations"
            ).scalar_one()
            assert b"Shalini" not in encrypted
        options = await authentication.create_passkey_options(
            BoundActionRequest(prepared_mutation_id=prepared.id, idempotency_key=idempotency_key),
            context,
        )
        payload = json.loads(base64.b64decode(options.public_key_options_json_b64))
        grant = await authentication.verify_passkey_assertion(
            BoundPasskeyAssertionRequest(
                prepared_mutation_id=prepared.id,
                idempotency_key=idempotency_key,
                assertion=passkeys._assertion(
                    private_key=private_key,
                    challenge=passkeys._unb64url(payload["challenge"]),
                    user_handle=passkeys._user_handle(household_id, owner_id),
                ),
            ),
            context,
        )
        with pytest.raises((PermissionError, KeyError)):
            await coordinator.execute(context, intent, idempotency_key, uuid4())
        receipt = await coordinator.execute(
            context, intent, idempotency_key, grant.step_up_grant_id
        )
        assert receipt.action_name == intent.action_name
        assert receipt.resource_id == profile_id
        assert receipt.outcome == "executed"
        assert (
            await coordinator.execute(context, intent, idempotency_key, grant.step_up_grant_id)
            == receipt
        )
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql("SELECT state FROM prepared_mutations").scalar_one()
                == "executed"
            )
            result_count = connection.exec_driver_sql(
                "SELECT count(*) FROM lifecycle_action_results"
            ).scalar_one()
            assert result_count == (1 if intent_type is ProfileExportIntent else 0)
            if intent_type is ProfileDeleteIntent:
                assert (
                    connection.exec_driver_sql(
                        "SELECT count(*) FROM subjects WHERE id=? AND active=1", (str(profile_id),)
                    ).scalar_one()
                    == 0
                )
            assert connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
        if intent_type is ProfileExportIntent:
            async with factory() as uow:
                auth = (
                    await identity.identity_services.authentication.require_consumed_context_in_uow(
                        uow, grant.step_up_grant_id, prepared.binding
                    )
                )
                await uow.rollback()
            result = await actions.action_results.recover_token_for_receipt(receipt, auth)
            assert result.token is not None
            consumed = await actions.action_results.consume_authenticated_once(
                result.token, auth, receipt=receipt
            )
            assert consumed.filename == "profile-export.ttbk"
            assert consumed.cache_control == "no-store"
            assert consumed.payload is not None and consumed.payload.startswith(b"TTBK1")
            assert b"Shalini" not in consumed.payload
            with pytest.raises(PermissionError):
                await actions.action_results.consume_authenticated_once(
                    result.token, auth, receipt=receipt
                )
    finally:
        await factory.aclose()


async def _exercise_http_runtime(
    runtime: OwnerProfileMutationRuntime,
    private_key: ec.EllipticCurvePrivateKey,
    household_id: UUID,
    owner_id: UUID,
    profile_id: UUID,
    intent_type: type[ProfileExportIntent] | type[ProfileDeleteIntent],
    engine: Any,
    pending_backup: bool,
) -> None:
    app = create_owner_app(
        OwnerAppDependencies(
            boundary=OwnerApiBoundaryConfig(
                access_mode="loopback",
                allowed_host="127.0.0.1:8787",
                allowed_origin=_HTTP_ORIGIN,
            ),
            auth=runtime.auth,
            reads=api_support._read_ports(api_support._Reads()),
            profile_mutations=runtime.profile_mutations,
            downloads=runtime.downloads,
        )
    )
    proof_key = ec.generate_private_key(ec.SECP256R1())
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47000))
    async with httpx.AsyncClient(
        transport=transport, base_url=_HTTP_ORIGIN, headers={"Origin": _HTTP_ORIGIN}
    ) as client:
        options = await client.post("/api/v1/auth/login/passkey/options", json={})
        assert options.status_code == 200, options.text
        options_body = json.loads(base64.b64decode(options.json()["public_key_options_json_b64"]))
        login = await client.post(
            "/api/v1/auth/login/passkey/verify",
            json={
                "assertion": passkeys._assertion(
                    private_key=private_key,
                    challenge=passkeys._unb64url(options_body["challenge"]),
                    user_handle=passkeys._user_handle(household_id, owner_id),
                    origin=_HTTP_ORIGIN,
                    rp_id=_HTTP_RP_ID,
                ).model_dump(mode="json"),
                "proof_public_key_p256_jwk_b64": passkeys._proof_public_key_b64(proof_key),
            },
        )
        assert login.status_code == 200, login.text
        session = login.json()
        token, nonce = session["loopback_token"], session["proof_nonce"]

        async def signed(method: str, path: str, payload: dict[str, Any] | None = None):
            nonlocal nonce
            raw = b"" if payload is None else json.dumps(payload, ensure_ascii=False).encode()
            headers = {
                "Authorization": f"Tuntun {token}",
                "DPoP": _proof(
                    proof_key,
                    method=method,
                    url=_HTTP_ORIGIN + path,
                    body=raw,
                    token=token,
                    nonce=nonce,
                    jti=str(uuid4()),
                ),
            }
            if payload is not None:
                headers["Content-Type"] = "application/json"
                if "idempotency_key" in payload:
                    headers["Idempotency-Key"] = payload["idempotency_key"]
            response = await client.request(method, path, content=raw, headers=headers)
            assert "dpop-nonce" in response.headers, response.text
            nonce = response.headers["dpop-nonce"]
            return response

        export = intent_type is ProfileExportIntent
        path = f"/api/v1/profiles/{profile_id}" + ("/exports" if export else "")
        method = "POST" if export else "DELETE"
        body = {
            "idempotency_key": str(uuid4()),
            "step_up_grant_id": None,
            "exact_label": "Shalini",
        }
        if export:
            body["desired_export"] = {"format": "ttbk", "scope": "whole_profile"}
        wrong = await signed(method, path, {**body, "exact_label": "incorrect private label"})
        assert wrong.status_code == 403 and "incorrect" not in wrong.text
        prepared = await signed(method, path, body)
        assert prepared.status_code == 428, prepared.text
        again = await signed(method, path, body)
        assert again.status_code == 428 and again.json() == prepared.json()
        changed = await signed(method, path, {**body, "exact_label": "changed"})
        assert changed.status_code == 409, changed.text
        confirmation = prepared.json()
        assert confirmation["required_assurance"] == "passkey_verified"
        bound = {
            "prepared_mutation_id": confirmation["prepared_mutation_id"],
            "idempotency_key": body["idempotency_key"],
        }
        step_options = await signed("POST", "/api/v1/auth/step-up/passkey/options", bound)
        assert step_options.status_code == 200, step_options.text
        step_body = json.loads(base64.b64decode(step_options.json()["public_key_options_json_b64"]))
        grant = await signed(
            "POST",
            "/api/v1/auth/step-up/passkey/verify",
            {
                **bound,
                "assertion": passkeys._assertion(
                    private_key=private_key,
                    challenge=passkeys._unb64url(step_body["challenge"]),
                    user_handle=passkeys._user_handle(household_id, owner_id),
                    sign_count=3,
                    origin=_HTTP_ORIGIN,
                    rp_id=_HTTP_RP_ID,
                ).model_dump(mode="json"),
            },
        )
        assert grant.status_code == 200, grant.text
        body["step_up_grant_id"] = grant.json()["step_up_grant_id"]
        executed = await signed(method, path, body)
        if pending_backup:
            assert executed.status_code == 503, executed.text
            assert executed.json() == {"detail": {"code": "profile_mutation_external_pending"}}
            with engine.connect() as connection:
                assert (
                    connection.exec_driver_sql("SELECT state FROM prepared_mutations").scalar_one()
                    == "external_pending"
                )
                assert (
                    connection.exec_driver_sql("SELECT count(*) FROM action_receipts").scalar_one()
                    == 0
                )
                assert (
                    connection.exec_driver_sql(
                        "SELECT consumed_at FROM authentication_grants WHERE id=?",
                        (body["step_up_grant_id"],),
                    ).scalar_one()
                    is not None
                )
            executed = await signed(method, path, body)
        assert executed.status_code == 200, executed.text
        assert executed.headers["cache-control"] == "no-store"
        replay = await signed(method, path, body)
        assert replay.status_code == 200 and replay.json() == executed.json(), replay.text
        if export:
            result = executed.json()
            assert result["expires_in_seconds"] == 60
            download_path = f"/api/v1/downloads/{result['one_time_token']}"
            download = await signed("GET", download_path)
            assert download.status_code == 200, download.text
            assert download.content.startswith(b"TTBK1")
            assert b"Shalini" not in download.content
            assert download.headers["cache-control"] == "no-store"
            assert "profile-export.ttbk" in download.headers["content-disposition"]
            consumed = await signed("GET", download_path)
            assert consumed.status_code == 410, consumed.text
            repeated_after_download = await signed(method, path, body)
            assert repeated_after_download.status_code == 403, repeated_after_download.text
        else:
            assert executed.json()["state"] == "executed"
        with engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT count(*) FROM sessions").scalar_one() == 0
            assert connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
            assert (
                connection.exec_driver_sql("SELECT state FROM prepared_mutations").scalar_one()
                == "executed"
            )
            assert (
                connection.exec_driver_sql("SELECT count(*) FROM action_receipts").scalar_one() == 1
            )
            if not export:
                assert (
                    connection.exec_driver_sql(
                        "SELECT count(*) FROM subjects WHERE id=? AND active=1", (str(profile_id),)
                    ).scalar_one()
                    == 0
                )
