from __future__ import annotations

import base64
import hashlib
import json
import sys
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.owner_approval_history import (
    ApprovalHistoryVerificationKeys,
)
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.api.middleware import OwnerApiBoundaryConfig
from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
from tuntun_core.bootstrap.owner_read_views import build_owner_read_ports
from tuntun_core.services.auth.owner_passkeys import build_production_owner_auth_ports
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.budget.evidence import BudgetEvidenceService

from tests.identity_support import task1_test_identity_keys
from tests.integration.privacy.test_runtime_observation_composition import _build_container
from tests.integration.storage import test_owner_metadata_views as metadata_support
from tests.integration.storage import test_owner_profile_mutations as support
from tests.integration.storage import test_production_owner_passkeys as passkeys

pytestmark = pytest.mark.asyncio
pytest_plugins = ("tests.integration.storage.conftest", "tests.fixtures.budget")


@dataclass
class Runtime:
    client: httpx.AsyncClient
    proof_key: ec.EllipticCurvePrivateKey
    token: str
    nonce: str
    clock: Any

    async def signed_get(self, path: str) -> httpx.Response:
        payload = json.dumps(
            {
                "ath": passkeys._b64url(hashlib.sha256(self.token.encode("ascii")).digest()),
                "body_sha256": passkeys._b64url(hashlib.sha256(b"").digest()),
                "htm": "GET",
                "htu": support._HTTP_ORIGIN + path,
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
            path,
            headers={
                "Authorization": f"Tuntun {self.token}",
                "DPoP": proof,
            },
        )
        self.nonce = response.headers.get("dpop-nonce", self.nonce)
        return response


@pytest_asyncio.fixture
async def search_runtime(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
) -> AsyncIterator[Runtime]:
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
                rp_id=support._HTTP_RP_ID,
                origin=support._HTTP_ORIGIN,
                rp_name="Tuntun",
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
                client=client,
                proof_key=proof_key,
                token=login.json()["loopback_token"],
                nonce=login.json()["proof_nonce"],
                clock=clock,
            )
    finally:
        primary = sys.exception()
        errors: list[BaseException] = []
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
                    primary.add_note(
                        f"Owner search fixture cleanup: {type(error).__name__}: {error}"
                    )
            else:
                first, *rest = errors
                for error in rest:
                    first.add_note(f"Additional cleanup: {type(error).__name__}: {error}")
                raise first


async def test_authenticated_production_owner_search_is_available(
    search_runtime: Runtime,
) -> None:
    response = await search_runtime.signed_get("/api/v1/search?query=Home&limit=8")
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "query": "Home",
        "results": [
            {
                "result_id": "route:home",
                "kind": "route",
                "label": "Home",
                "target_route": "home",
                "description": None,
            }
        ],
        "truncated": False,
    }
