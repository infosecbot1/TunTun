from __future__ import annotations

import base64
import hashlib
import json
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import uuid4

import httpx
import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.owner_approval_history import ApprovalHistoryVerificationKeys
from tuntun_core.adapters.sqlcipher.owner_overview_views import SqlOwnerOverviewReader
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.api.auth_dtos import BoundActionRequest, BoundPasskeyAssertionRequest
from tuntun_core.api.middleware import OwnerApiBoundaryConfig
from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
from tuntun_core.api.profile_action_mapper import ProfileDeleteIntent
from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime
from tuntun_core.bootstrap.owner_read_views import build_owner_read_ports
from tuntun_core.services.auth.owner_passkeys import build_production_owner_auth_ports
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.storage_time import utc_storage

from tests.identity_support import task1_test_identity_keys
from tests.integration.privacy.test_runtime_observation_composition import _build_container
from tests.integration.storage import test_owner_consent_views as consent_support
from tests.integration.storage import test_owner_metadata_views as metadata_support
from tests.integration.storage import test_owner_profile_mutations as support
from tests.integration.storage import test_production_owner_passkeys as passkeys

pytestmark = pytest.mark.asyncio
pytest_plugins = ("tests.integration.storage.conftest", "tests.fixtures.budget")
_PATH = "/api/v1/overview"


@dataclass
class Runtime:
    client: Any
    proof_key: Any
    token: str
    nonce: str
    production: Any
    factory: Any
    clock: Any
    engine: Any
    household: Any
    owner: Any
    auth: Any
    reads: Any
    keys: Any
    passkey: Any

    @property
    def crypto(self):
        return ProfileCrypto(self.keys.profile.root_key, key_id=self.keys.profile.key_id)

    async def signed(self):
        payload = json.dumps(
            {
                "ath": passkeys._b64url(hashlib.sha256(self.token.encode("ascii")).digest()),
                "body_sha256": passkeys._b64url(hashlib.sha256(b"").digest()),
                "htm": "GET",
                "htu": support._HTTP_ORIGIN + _PATH,
                "iat": int(self.clock.now().timestamp()),
                "jti": str(uuid4()),
                "nonce": self.nonce,
                "v": 1,
            },
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
        signature = self.proof_key.sign(payload, ec.ECDSA(hashes.SHA256()))
        proof = f"tuntun-dpop-v1.{passkeys._b64url(payload)}.{passkeys._b64url(signature)}"
        response = await self.client.get(
            _PATH,
            headers={
                "Authorization": f"Tuntun {self.token}",
                "DPoP": proof,
            },
        )
        self.nonce = response.headers.get("dpop-nonce", self.nonce)
        return response


@asynccontextmanager
async def runtime(migrated_database, tmp_path, catalog) -> AsyncIterator[Runtime]:
    engine = migrated_database.engine
    passkey = ec.generate_private_key(ec.SECP256R1())
    household, owner = passkeys._seed_owner_and_passkey(engine, passkey)
    with engine.begin() as tx:
        tx.exec_driver_sql(
            "UPDATE webauthn_credentials SET rp_id=?,origin=?",
            (support._HTTP_RP_ID, support._HTTP_ORIGIN),
        )
    keys, clock = task1_test_identity_keys(), metadata_support.Clock()
    crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
    with engine.begin() as tx:
        tx.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
            (crypto.seal_display_label(household, owner, 1, "Synthetic owner"), str(owner)),
        )
    factory = AsyncUnitOfWorkFactory(engine)
    production = None
    try:
        production, _ = _build_container(
            tmp_path,
            factory,
            clock,
            catalog,
            BudgetEvidenceService(bytes(range(32)), "overview-http-budget-v1", clock),
            enabled=True,
        )
        boundary = OwnerApiBoundaryConfig(
            access_mode="loopback",
            allowed_host="127.0.0.1:8787",
            allowed_origin=support._HTTP_ORIGIN,
        )
        identity, actions = production.task1_identity, production.action_memory
        assert identity is not None and actions is not None
        auth = build_production_owner_auth_ports(
            uow_factory=factory,
            clock=clock,
            relying_party=WebAuthnRelyingParty(
                rp_id=support._HTTP_RP_ID, origin=support._HTTP_ORIGIN, rp_name="Tuntun"
            ),
            local_authentication=identity.identity_services.authentication,
            binding_root=keys.action_parameters.root_key,
            binding_key_id=keys.action_parameters.key_id,
        )
        reads = build_owner_read_ports(
            household_id=household,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            auth=auth,
            memory_queries=actions.memory_queries,
            action_proposals=actions.action_proposals,
            consents=identity.identity_services.consents,
            provider_budget_read_sources=production.require_owner_provider_budget_read_sources(),
            reachy_access_read_sources=production.owner_reachy_access_read_sources(boundary),
            offline_read_sources=production.owner_offline_read_sources(boundary),
            privacy_read_sources=production.owner_privacy_read_sources(boundary),
            approval_history_keys=ApprovalHistoryVerificationKeys(keys.action_parameters),
        )
        app = create_owner_app(OwnerAppDependencies(boundary=boundary, auth=auth, reads=reads))
        proof_key = ec.generate_private_key(ec.SECP256R1())
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, client=("127.0.0.1", 47000)),
            base_url=support._HTTP_ORIGIN,
            headers={"Origin": support._HTTP_ORIGIN},
        ) as client:
            options = await client.post("/api/v1/auth/login/passkey/options", json={})
            assert options.status_code == 200, options.text
            challenge = json.loads(base64.b64decode(options.json()["public_key_options_json_b64"]))
            login = await client.post(
                "/api/v1/auth/login/passkey/verify",
                json={
                    "assertion": passkeys._assertion(
                        private_key=passkey,
                        challenge=passkeys._unb64url(challenge["challenge"]),
                        user_handle=passkeys._user_handle(household, owner),
                        origin=support._HTTP_ORIGIN,
                        rp_id=support._HTTP_RP_ID,
                    ).model_dump(mode="json"),
                    "proof_public_key_p256_jwk_b64": passkeys._proof_public_key_b64(proof_key),
                },
            )
            assert login.status_code == 200, login.text
            yield Runtime(
                client,
                proof_key,
                login.json()["loopback_token"],
                login.json()["proof_nonce"],
                production,
                factory,
                clock,
                engine,
                household,
                owner,
                auth,
                reads,
                keys,
                passkey,
            )
    finally:
        primary = sys.exception()
        errors = []
        if production is not None:
            try:
                production.core_process_lease.release_after_shutdown()
            except BaseException as error:
                errors.append(error)
        try:
            await factory.aclose()
        except BaseException as error:
            errors.append(error)
        if errors:
            if primary is not None:
                for error in errors:
                    primary.add_note(f"Overview fixture cleanup: {type(error).__name__}: {error}")
            else:
                first, *rest = errors
                for error in rest:
                    first.add_note(f"Additional cleanup: {type(error).__name__}: {error}")
                raise first


async def test_signed_overview_uses_actual_production_reader(migrated_database, tmp_path, catalog):
    async with runtime(migrated_database, tmp_path, catalog) as rt:
        response = await rt.signed()
        assert response.status_code == 200, response.text
        assert response.json() == {
            "generated_at": rt.clock.now().isoformat().replace("+00:00", "Z"),
            "profile_count": 1,
            "active_profile_count": 1,
            "consent_health": "ok",
            "pending_operation_count": 0,
        }
        assert response.headers["cache-control"] == "no-store"


async def test_no_auth_is_401(migrated_database, tmp_path, catalog):
    async with runtime(migrated_database, tmp_path, catalog) as rt:
        response = await rt.client.get(_PATH)
        assert response.status_code == 401


@pytest.mark.parametrize("state", ["revoked", "expired"])
async def test_actual_signed_consent_health(migrated_database, tmp_path, catalog, state):
    async with runtime(migrated_database, tmp_path, catalog) as rt:
        consent_support._receipt(
            rt, rt.owner, granted=state != "revoked", expires_at=rt.clock.now()
        )
        response = await rt.signed()
        assert response.status_code == 200, response.text
        assert response.json()["consent_health"] == (
            "ok" if state == "revoked" else "needs_attention"
        )


async def test_total_active_and_foreign_scope_without_labels(
    migrated_database, tmp_path, catalog, monkeypatch
):
    async with runtime(migrated_database, tmp_path, catalog) as rt:
        metadata_support._profile(rt)
        metadata_support._profile(rt, active=0)
        foreign = uuid4()
        with rt.engine.begin() as tx:
            tx.exec_driver_sql(
                "INSERT INTO households (id,display_label_ciphertext,timezone,created_at) "
                "VALUES(?,?,?,?)",
                (str(foreign), b"foreign", "Asia/Singapore", utc_storage(rt.clock.now())),
            )
        metadata_support._profile(rt, household=foreign)

        def no_decrypt(*args, **kwargs):
            raise AssertionError("Overview decrypted a profile label")

        monkeypatch.setattr(ProfileCrypto, "open_display_label", no_decrypt)
        response = await rt.signed()
        assert response.status_code == 200, response.text
        assert response.json()["profile_count"] == 3
        assert response.json()["active_profile_count"] == 2
        assert "Asha" not in response.text and "Synthetic owner" not in response.text


@pytest.mark.parametrize("fault", ["corrupt_consent", "overflow", "future_metadata"])
async def test_source_fault_is_generic_unavailable(migrated_database, tmp_path, catalog, fault):
    async with runtime(migrated_database, tmp_path, catalog) as rt:
        if fault == "overflow":
            for _ in range(16):
                metadata_support._profile(rt)
        elif fault == "future_metadata":
            with rt.engine.begin() as tx:
                tx.exec_driver_sql(
                    "UPDATE subjects SET updated_at=? WHERE id=?",
                    (utc_storage(rt.clock.now() + timedelta(seconds=1)), str(rt.owner)),
                )
        else:
            receipt = consent_support._receipt(rt, rt.owner)
            with rt.engine.begin() as tx:
                tx.exec_driver_sql(
                    "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
                    (b"x" * 32, str(receipt.id)),
                )
        response = await rt.signed()
        assert response.status_code == 503
        assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
        assert "profile_count" not in response.text


async def test_terminal_route_auth_revocation_is_401(
    migrated_database, tmp_path, catalog, monkeypatch
):
    async with runtime(migrated_database, tmp_path, catalog) as rt:
        reader = rt.reads.overview_reader.__self__
        assert type(reader) is SqlOwnerOverviewReader
        original = rt.auth.sessions.require_current_loopback_principal
        original_authorize = reader._authorize
        authorizations = []
        revocations = []

        async def authorize(uow, *args):
            result = await original_authorize(uow, *args)
            authorizations.append(uow)
            return result

        monkeypatch.setattr(reader, "_authorize", authorize)

        async def revoke(principal):
            if not authorizations:
                return await original(principal)
            # Ordinary route's post-reader revalidation: no reader UoW remains.
            assert len(authorizations) == 2 and authorizations[0] is authorizations[1]
            assert rt.factory._active_owner is None
            revocations.append(principal.admin_session_id)
            with rt.engine.begin() as tx:
                tx.exec_driver_sql(
                    "UPDATE admin_sessions SET revoked_at=? WHERE id=?",
                    (utc_storage(rt.clock.now()), str(principal.admin_session_id)),
                )
            return await original(principal)

        monkeypatch.setattr(rt.auth.sessions, "require_current_loopback_principal", revoke)
        response = await rt.signed()
        assert response.status_code == 401
        assert "profile_count" not in response.text
        assert len(revocations) == 1


async def test_nonce_writes_preserved_reader_uow_rolls_back(
    migrated_database, tmp_path, catalog, monkeypatch
):
    async with runtime(migrated_database, tmp_path, catalog) as rt:
        reader = rt.reads.overview_reader.__self__
        assert type(reader) is SqlOwnerOverviewReader
        assert reader._factory is rt.factory and reader._clock is rt.clock
        assert reader._authority is rt.auth.sessions
        assert reader._consents is rt.production.task1_identity.identity_services.consents
        reader_uows, rollbacks, commits = [], [], []
        original_authorize, original_rollback, original_commit = (
            reader._authorize,
            AsyncUnitOfWork.rollback,
            AsyncUnitOfWork.commit,
        )

        async def authorize(uow, *args):
            reader_uows.append(uow)
            return await original_authorize(uow, *args)

        async def rollback(self):
            rollbacks.append(self)
            return await original_rollback(self)

        async def commit(self):
            commits.append(self)
            return await original_commit(self)

        monkeypatch.setattr(reader, "_authorize", authorize)
        monkeypatch.setattr(AsyncUnitOfWork, "rollback", rollback)
        monkeypatch.setattr(AsyncUnitOfWork, "commit", commit)
        previous = rt.nonce
        assert (await rt.signed()).status_code == 200
        assert rt.nonce != previous
        assert len(reader_uows) == 2 and reader_uows[0] is reader_uows[1]
        assert reader_uows[0] in rollbacks and reader_uows[0] not in commits
        assert commits  # proof/ordinary route auth still commit their own work
        assert (await rt.signed()).status_code == 200
        assert len(reader_uows) == 4


@pytest.mark.parametrize("external", [False, True])
async def test_real_preparation_and_external_pending_after_expiry(
    migrated_database, tmp_path, catalog, monkeypatch, external
):
    async with runtime(migrated_database, tmp_path, catalog) as rt:
        contexts = []
        original = rt.auth.sessions.require_current_in_uow

        async def capture(uow, context, now):
            result = await original(uow, context, now)
            contexts.append(result)
            return result

        monkeypatch.setattr(rt.auth.sessions, "require_current_in_uow", capture)
        assert (await rt.signed()).status_code == 200
        context = contexts[-1]
        monkeypatch.setattr(rt.auth.sessions, "require_current_in_uow", original)
        target = metadata_support._profile(rt, label="Synthetic target")
        boundary = rt.reads.bound_boundary
        owner = build_owner_profile_mutation_runtime(
            household_id=rt.household,
            async_uow_factory=rt.factory,
            clock=rt.clock,
            keys=rt.keys,
            action_memory=rt.production.action_memory,
            authentication=rt.production.task1_identity.identity_services.authentication,
            relying_party=WebAuthnRelyingParty(
                rp_id=support._HTTP_RP_ID, origin=support._HTTP_ORIGIN, rp_name="Tuntun"
            ),
            provider_budget_read_sources=rt.production.require_owner_provider_budget_read_sources(),
            reachy_access_read_sources=rt.production.owner_reachy_access_read_sources(boundary),
            offline_read_sources=rt.production.owner_offline_read_sources(boundary),
            privacy_read_sources=rt.production.owner_privacy_read_sources(boundary),
        )
        idempotency = uuid4()
        prepared = await owner.mutations.prepare(
            context,
            ProfileDeleteIntent(profile_id=target, exact_label="Synthetic target"),
            idempotency,
        )
        response = await rt.signed()
        assert response.status_code == 200, response.text
        assert response.json()["pending_operation_count"] == 1
        if external:
            options = await owner.auth.step_up.create_passkey_options(
                BoundActionRequest(prepared_mutation_id=prepared.id, idempotency_key=idempotency),
                context,
            )
            challenge = json.loads(base64.b64decode(options.public_key_options_json_b64))
            grant = await owner.auth.step_up.verify_passkey_assertion(
                BoundPasskeyAssertionRequest(
                    prepared_mutation_id=prepared.id,
                    idempotency_key=idempotency,
                    assertion=passkeys._assertion(
                        private_key=rt.passkey,
                        challenge=passkeys._unb64url(challenge["challenge"]),
                        user_handle=passkeys._user_handle(rt.household, rt.owner),
                        origin=support._HTTP_ORIGIN,
                        rp_id=support._HTTP_RP_ID,
                        sign_count=3,
                    ),
                ),
                context,
            )
            async with rt.factory() as uow:
                await rt.production.task1_identity.identity_services.authentication.consume_in_uow(
                    uow, grant.step_up_grant_id, prepared.binding
                )
                claim, created = await uow.action_execution_claims.claim(
                    proposal_id=prepared.binding.proposal_id,
                    grant_id=grant.step_up_grant_id,
                    provider_name="lifecycle",
                    now=rt.clock.now(),
                )
                assert created
                await uow.prepared_mutations.mark_external_pending_in_uow(
                    prepared.id,
                    grant.step_up_grant_id,
                    claim.claim_id,
                    "lifecycle",
                    now=rt.clock.now(),
                )
                await uow.commit()
        rt.clock.current = prepared.expires_at + timedelta(seconds=1)
        assert rt.clock.now() < context.principal.idle_expires_at
        response = await rt.signed()
        assert response.status_code == 200, response.text
        assert response.json()["pending_operation_count"] == int(external)
