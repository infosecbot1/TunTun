from __future__ import annotations

import base64
import json
import sys
from dataclasses import replace
from typing import Any
from uuid import uuid4

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.owner_approval_history import ApprovalHistoryVerificationKeys
from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
from tuntun_core.bootstrap.owner_read_views import build_owner_read_ports
from tuntun_core.services.auth.owner_passkeys import build_production_owner_auth_ports
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.budget.evidence import BudgetEvidenceService

from tests.identity_support import task1_test_identity_keys
from tests.integration.privacy.test_runtime_observation_composition import _build_container
from tests.integration.storage import test_owner_profile_mutations as support
from tests.integration.storage import test_production_owner_passkeys as passkeys
from tests.security.test_loopback_dpop import _proof
from tests.unit.api.test_owner_offline_sources import sources as offline_sources
from tests.unit.api.test_owner_reachy_access_sources import sources

pytestmark = pytest.mark.asyncio
pytest_plugins = ("tests.integration.storage.conftest", "tests.fixtures.budget")


async def test_authenticated_reachy_access_reads_real_sources_and_denies_revocation(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
) -> None:
    engine = migrated_database.engine
    passkey = ec.generate_private_key(ec.SECP256R1())
    household, owner = passkeys._seed_owner_and_passkey(engine, passkey)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE webauthn_credentials SET rp_id=?,origin=?",
            (support._HTTP_RP_ID, support._HTTP_ORIGIN),
        )
    keys, clock = task1_test_identity_keys(), support.Clock()
    factory = AsyncUnitOfWorkFactory(engine)
    production = None
    try:
        production, _ports = _build_container(
            tmp_path,
            factory,
            clock,
            catalog,
            BudgetEvidenceService(bytes(range(32)), "synthetic-budget", clock),
            enabled=True,
        )
        identity = production.task1_identity
        actions = production.action_memory
        runtime = production.privacy_post_response
        assert identity is not None
        assert actions is not None
        assert runtime is not None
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
        src = sources(privacy_authority=runtime.authority)
        await src.current_session.publish(uuid4(), object())
        src.supervisor.latch_disconnect_degraded(("private synthetic disconnect",))
        src.privacy_authority.close_and_capture()
        reads = build_owner_read_ports(
            household_id=household,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            auth=auth,
            memory_queries=actions.memory_queries,
            action_proposals=actions.action_proposals,
            consents=actions.child_memory_consents,
            provider_budget_read_sources=support._provider_budget_sources(),
            reachy_access_read_sources=src,
            offline_read_sources=offline_sources(
                boundary=src.boundary,
                privacy_authority=src.privacy_authority,
            ),
            privacy_read_sources=production.owner_privacy_read_sources(src.boundary),
            approval_history_keys=ApprovalHistoryVerificationKeys(keys.action_parameters),
        )
        assert reads.bound_boundary is src.boundary
        with pytest.raises((TypeError, ValueError)):
            OwnerAppDependencies(boundary=replace(src.boundary), auth=auth, reads=reads)
        app = create_owner_app(OwnerAppDependencies(boundary=src.boundary, auth=auth, reads=reads))
        proof_key = ec.generate_private_key(ec.SECP256R1())
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, client=("127.0.0.1", 47000)),
            base_url=support._HTTP_ORIGIN,
            headers={"Origin": support._HTTP_ORIGIN},
        ) as client:
            assert (await client.get("/api/v1/reachy")).status_code == 401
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
            token, nonce = login.json()["loopback_token"], login.json()["proof_nonce"]

            async def signed(path: str) -> httpx.Response:
                nonlocal nonce
                response = await client.get(
                    path,
                    headers={
                        "Authorization": f"Tuntun {token}",
                        "DPoP": _proof(
                            proof_key,
                            method="GET",
                            url=support._HTTP_ORIGIN + path,
                            body=b"",
                            token=token,
                            nonce=nonce,
                            jti=str(uuid4()),
                        ),
                    },
                )
                nonce = response.headers.get("dpop-nonce", nonce)
                assert response.headers["cache-control"] == "no-store"
                return response

            reachy = await signed("/api/v1/reachy")
            assert reachy.status_code == 200, reachy.text
            body = reachy.json()
            assert body["state"] == "degraded"
            assert body["transport_configured"] is True
            assert body["transport_ready"] is False
            assert body["authenticated_session_available"] is True
            assert body["privacy_closed"] is True
            assert "private synthetic disconnect" not in reachy.text
            access = await signed("/api/v1/access")
            assert access.status_code == 200, access.text
            assert access.json() == {
                "access_mode": "loopback",
                "lan_https": None,
                "observed_at": body["observed_at"],
            }
            with engine.begin() as connection:
                connection.exec_driver_sql(
                    "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
                    (str(household),),
                )
            assert (await signed("/api/v1/reachy")).status_code == 401
            assert (await signed("/api/v1/access")).status_code == 401
    finally:
        primary = sys.exception()
        cleanup_errors: list[BaseException] = []
        if production is not None:
            try:
                production.core_process_lease.release_after_shutdown()
            except BaseException as error:
                cleanup_errors.append(error)
        try:
            await factory.aclose()
        except BaseException as error:
            cleanup_errors.append(error)
        if cleanup_errors:
            if primary is not None:
                for error in cleanup_errors:
                    primary.add_note(
                        f"owner Reachy HTTP fixture cleanup raised {type(error).__name__}: {error}"
                    )
            else:
                first, *rest = cleanup_errors
                for error in rest:
                    first.add_note(
                        "additional owner Reachy HTTP fixture cleanup raised "
                        f"{type(error).__name__}: {error}"
                    )
                raise first
