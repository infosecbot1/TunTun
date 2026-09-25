from __future__ import annotations

import base64
import hashlib
import json
import sys
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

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
from tuntun_core.api.owner_reads import OwnerReadPorts
from tuntun_core.bootstrap.owner_read_views import build_owner_read_ports
from tuntun_core.services.auth.owner_passkeys import build_production_owner_auth_ports
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.storage_time import utc_storage

from tests.identity_support import task1_test_identity_keys
from tests.integration.privacy.test_runtime_observation_composition import _build_container
from tests.integration.storage import test_owner_backup_views as backup_support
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
    engine: Any
    factory: AsyncUnitOfWorkFactory
    auth: Any
    reads: OwnerReadPorts
    household: UUID
    owner: UUID
    crypto: ProfileCrypto

    async def signed_get(self, path: str, *, body: bytes = b"") -> httpx.Response:
        payload = json.dumps(
            {
                "ath": passkeys._b64url(hashlib.sha256(self.token.encode("ascii")).digest()),
                "body_sha256": passkeys._b64url(hashlib.sha256(body).digest()),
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
        response = await self.client.request(
            "GET",
            path,
            content=body,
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
                engine=engine,
                factory=factory,
                auth=auth,
                reads=reads,
                household=household,
                owner=owner,
                crypto=crypto,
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


async def test_authenticated_search_returns_all_eligible_source_classes(
    search_runtime: Runtime, monkeypatch: pytest.MonkeyPatch
) -> None:
    rt = search_runtime
    label = "AI Cafe\u0301 花"
    profile_id = metadata_support._profile(rt, label=label)
    backup_id = uuid4()
    backup_label = "backup-AI_Cafe_2026.09.20"
    backup_support._insert_complete(rt, backup_id, label=backup_label)
    reader = rt.reads.owner_search_reader.__self__
    original = reader._authorize
    contexts = []

    async def authorize(uow, context, now):
        contexts.append(context)
        return await original(uow, context, now)

    monkeypatch.setattr(reader, "_authorize", authorize)
    response = await rt.signed_get("/api/v1/search?query=AI&limit=8")
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    payload = response.json()
    rows = payload["results"]
    assert payload["query"] == "AI" and payload["truncated"] is False
    assert len(rows) == 4
    handle = rows[3]["result_id"].removeprefix("owner_record:backup:")
    assert handle.startswith("backh_v1_") and len(handle) == 81
    assert len(contexts) == 2
    assert reader._tokens.open_handle(contexts[-1], handle) == backup_id
    assert str(backup_id) not in response.text
    assert rows == [
        {
            "result_id": "route:ai-budget",
            "kind": "route",
            "label": "AI & budget",
            "target_route": "ai-budget",
            "description": None,
        },
        {
            "result_id": f"owner_record:profile:{profile_id}",
            "kind": "owner_record",
            "label": label,
            "target_route": "people-identity",
            "description": None,
        },
        {
            "result_id": "owner_record:provider:openai",
            "kind": "owner_record",
            "label": "OpenAI",
            "target_route": "ai-budget",
            "description": None,
        },
        {
            "result_id": f"owner_record:backup:{handle}",
            "kind": "owner_record",
            "label": backup_label,
            "target_route": "backups",
            "description": None,
        },
    ]
    assert [ord(char) for char in rows[1]["label"]] == [ord(char) for char in label]
    assert rows[1]["label"].encode("utf-8") == label.encode("utf-8")
    assert label.encode("utf-8") in response.content
    assert all(row["kind"] != "device" and row["description"] is None for row in rows)


async def test_normalized_empty_query_returns_exact_empty_200(search_runtime: Runtime) -> None:
    response = await search_runtime.signed_get("/api/v1/search?query=%20%E3%80%80%20&limit=8")
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"query": " \u3000 ", "results": [], "truncated": False}


async def test_registered_capability_remains_true_when_search_health_returns_503(
    search_runtime: Runtime,
) -> None:
    rt = search_runtime
    before_nonce = rt.nonce
    capabilities = await rt.signed_get("/api/v1/capabilities")
    assert capabilities.status_code == 200, capabilities.text
    assert capabilities.json()["owner_search_available"] is True
    assert "/api/v1/search" in capabilities.json()["read_paths"]
    assert rt.nonce != before_nonce
    with rt.engine.begin() as tx:
        tx.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
            (b"corrupt", str(rt.owner)),
        )
    response = await rt.signed_get("/api/v1/search?query=Home&limit=8")
    assert response.status_code == 503
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
    after = await rt.signed_get("/api/v1/capabilities")
    assert after.status_code == 200
    assert after.json()["owner_search_available"] is True


@pytest.mark.parametrize(
    ("query", "body"),
    [
        ("query=Home&limit=08", b""),
        ("query=Home&limit=0", b""),
        ("query=Home&limit=21", b""),
        ("query=Home&query=Home", b""),
        ("query=Home&limit=8&limit=8", b""),
        ("query=Home&unknown=value", b""),
        ("query=", b""),
        ("query=%01", b""),
        ("query=Home", b"{}"),
    ],
    ids=[
        "leading-zero",
        "zero",
        "over-limit",
        "duplicate-query",
        "duplicate-limit",
        "unknown",
        "empty",
        "control",
        "body",
    ],
)
async def test_noncanonical_duplicate_unknown_or_body_query_never_calls_reader(
    search_runtime: Runtime, monkeypatch: pytest.MonkeyPatch, query: str, body: bytes
) -> None:
    calls = []

    async def forbidden(self, context, filters):
        calls.append((context, filters))
        raise AssertionError("invalid query reached reader")

    monkeypatch.setattr(OwnerReadPorts, "search", forbidden)
    response = await search_runtime.signed_get(f"/api/v1/search?{query}", body=body)
    assert response.status_code == 422, response.text
    assert response.headers["cache-control"] == "no-store"
    assert calls == []


@pytest.mark.parametrize("source", ["profile", "backup"])
async def test_corrupt_source_returns_no_store_503_without_partial_json(
    search_runtime: Runtime, source: str
) -> None:
    rt = search_runtime
    if source == "profile":
        with rt.engine.begin() as tx:
            tx.exec_driver_sql(
                "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
                (b"broken-envelope", str(rt.owner)),
            )
    else:
        backup_id = uuid4()
        backup_support._insert_complete(rt, backup_id)
        with rt.engine.begin() as tx:
            tx.exec_driver_sql(
                "UPDATE managed_backups SET confirmation_label=? WHERE backup_id=?",
                ("invalid/control\n", str(backup_id)),
            )
    response = await rt.signed_get("/api/v1/search?query=Home&limit=8")
    assert response.status_code == 503, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
    assert "results" not in response.text and "route:home" not in response.text


@pytest.mark.parametrize("change", ["revoked", "rotated", "expired"])
async def test_revoked_rotated_or_expired_owner_cannot_publish_search(
    search_runtime: Runtime, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    rt = search_runtime
    calls = []

    async def forbidden(self, context, filters):
        calls.append((context, filters))
        raise AssertionError("invalid owner reached reader")

    monkeypatch.setattr(OwnerReadPorts, "search", forbidden)
    if change == "expired":
        rt.clock.advance(timedelta(hours=9))
    else:
        with rt.engine.begin() as tx:
            if change == "revoked":
                tx.exec_driver_sql(
                    "UPDATE admin_sessions SET revoked_at=? WHERE household_id=?",
                    (utc_storage(rt.clock.now()), str(rt.household)),
                )
            else:
                tx.exec_driver_sql(
                    "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
                    (str(rt.household),),
                )
    response = await rt.signed_get("/api/v1/search?query=Home&limit=8")
    assert response.status_code == 401, response.text
    assert response.headers["cache-control"] == "no-store"
    assert "results" not in response.text
    assert calls == []


async def test_route_layer_final_revalidation_rejects_late_context_change(
    search_runtime: Runtime, monkeypatch: pytest.MonkeyPatch
) -> None:
    rt = search_runtime
    reader = rt.reads.owner_search_reader.__self__
    authorizations = []
    rejections = []
    original_authorize = reader._authorize
    original_current = rt.auth.sessions.require_current_loopback_principal

    async def authorize(uow, *args):
        result = await original_authorize(uow, *args)
        authorizations.append(uow)
        return result

    async def revoke(principal):
        if authorizations:
            assert len(authorizations) == 2 and authorizations[0] is authorizations[1]
            assert rt.factory._active_owner is None
            with rt.engine.begin() as tx:
                tx.exec_driver_sql(
                    "UPDATE admin_sessions SET revoked_at=? WHERE id=?",
                    (utc_storage(rt.clock.now()), str(principal.admin_session_id)),
                )
            rejections.append(principal.admin_session_id)
        return await original_current(principal)

    monkeypatch.setattr(reader, "_authorize", authorize)
    monkeypatch.setattr(rt.auth.sessions, "require_current_loopback_principal", revoke)
    response = await rt.signed_get("/api/v1/search?query=Home&limit=8")
    assert response.status_code == 401, response.text
    assert response.headers["cache-control"] == "no-store"
    assert len(rejections) == 1
    assert "results" not in response.text and "route:home" not in response.text


async def test_web_search_status_remains_a_separate_unavailable_port(
    search_runtime: Runtime,
) -> None:
    search = await search_runtime.signed_get("/api/v1/search?query=Home&limit=8")
    assert search.status_code == 200, search.text
    status = await search_runtime.signed_get("/api/v1/search/status")
    assert status.status_code == 503
    assert status.headers["cache-control"] == "no-store"
    assert status.json() == {"detail": {"code": "owner_read_unavailable"}}
