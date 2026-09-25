from __future__ import annotations

import base64
import hashlib
import json
from collections import defaultdict
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
import sqlalchemy as sa
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.adapters.sqlcipher.owner_memory_tokens import (
    MemoryHandleTarget,
    OwnerMemoryTokenCipher,
)
from tuntun_core.api.identity_memory_dtos import (
    MemoryBodyView,
    MemoryListView,
    MemoryStorageImpactView,
    OpaqueAdminMemoryView,
)
from tuntun_core.api.middleware import OwnerApiBoundaryConfig
from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
from tuntun_core.services.storage_time import utc_storage

from tests.integration.storage import test_production_owner_passkeys as passkeys
from tests.integration.storage.test_owner_memory_mutations import (
    _owner_memory_runtime,
    _prepare,
    _verify,
)
from tests.integration.storage.test_owner_memory_snapshots import _stage_direct_deletes
from tests.security.test_loopback_dpop import _proof

pytestmark = pytest.mark.asyncio

_HTTP_ORIGIN = "http://127.0.0.1:8787"


def _admin_session_snapshot(engine: sa.Engine) -> tuple[tuple[object, ...], ...]:
    with engine.connect() as connection:
        return tuple(
            tuple(row)
            for row in connection.exec_driver_sql("SELECT * FROM admin_sessions ORDER BY id").all()
        )


def _is_dml(statement: str) -> bool:
    return statement.lstrip().split(maxsplit=1)[0].upper() in {
        "DELETE",
        "INSERT",
        "REPLACE",
        "UPDATE",
    }


def _selects_memory_or_proposal_body(statement: str) -> bool:
    normalized = " ".join(statement.lower().split())
    if not normalized.startswith(("select ", "with ")):
        return False
    projection = normalized.split(" from ", maxsplit=1)[0]
    if "memory_records" in normalized:
        return "content_json" in projection or "*" in projection
    if "memory_proposals" in normalized:
        return any(
            field in projection
            for field in (
                "claim_commitment_json",
                "content_json",
                "reason",
                "source_receipt_ids_json",
                "*",
            )
        )
    # The existing action repository intentionally opens its encrypted envelope
    # for canonical direct-delete authentication. It is not a memory body read.
    return False


def _is_action_envelope_reload(statement: str) -> bool:
    normalized = " ".join(statement.lower().split())
    return normalized.startswith("select * from action_proposals where id=")


@dataclass
class _SignedSession:
    client: httpx.AsyncClient
    proof_key: ec.EllipticCurvePrivateKey
    token: str
    nonce: str

    async def get(self, path: str, *, require_nonce: bool = True) -> httpx.Response:
        response = await self.client.get(
            path,
            headers={
                "Authorization": f"Tuntun {self.token}",
                "DPoP": _proof(
                    self.proof_key,
                    method="GET",
                    url=_HTTP_ORIGIN + path,
                    body=b"",
                    token=self.token,
                    nonce=self.nonce,
                    jti=str(uuid4()),
                ),
            },
        )
        if require_nonce:
            assert "dpop-nonce" in response.headers, response.text
            self.nonce = response.headers["dpop-nonce"]
        elif "dpop-nonce" in response.headers:
            self.nonce = response.headers["dpop-nonce"]
        return response


@dataclass
class _RouteRuntime:
    harness: Any
    memory_id: UUID
    app: Any
    session: _SignedSession
    statements: dict[str, list[str]]
    rollback_counts: dict[str, int]
    contexts: dict[str, list[Any]]
    results: dict[str, list[Any]]

    def tokens(self) -> OwnerMemoryTokenCipher:
        return OwnerMemoryTokenCipher(
            self.harness.keys.profile.root_key,
            source_key_id=self.harness.keys.profile.key_id,
            household_id=self.harness.context.principal.household_id,
        )

    async def require_positive(
        self,
        *,
        detail_projection: str = "authorized_body",
    ) -> tuple[str, dict[str, Any], dict[str, Any]]:
        listed = await self.session.get(f"/api/v1/memories?profile_id={self.harness.child_id}")
        assert listed.status_code == 200, listed.text
        listed_body = listed.json()
        assert listed_body["next_cursor"] is None
        assert len(listed_body["items"]) == 1
        item = listed_body["items"][0]
        assert item["projection_kind"] == "opaque_admin"
        assert item["kind"] == "preference"
        assert not {
            "audience",
            "content",
            "profile_id",
            "sensitivity",
            "subject_id",
        }.intersection(item)
        handle = item["memory_handle"]
        assert type(handle) is str and handle.startswith("memh_v1_")

        detailed = await self.session.get(f"/api/v1/memories/{handle}")
        assert detailed.status_code == 200, detailed.text
        detail = detailed.json()
        assert detail["projection_kind"] == detail_projection
        assert detail["memory_handle"] == handle
        assert detail["kind"] == "preference"
        if detail_projection == "authorized_body":
            assert detail["content"] == {
                "category": "voice",
                "key": "detail",
                "kind": "preference",
                "strength_micros": 900000,
                "value": "brief",
            }
        else:
            assert detail_projection == "opaque_admin"
            assert "content" not in detail
        return handle, item, detail


async def _login(
    client: httpx.AsyncClient,
    harness: Any,
    *,
    subject_id: UUID,
    sign_count: int,
    private_key: ec.EllipticCurvePrivateKey | None = None,
    credential_id_bytes: bytes | None = None,
) -> _SignedSession:
    options = await client.post("/api/v1/auth/login/passkey/options", json={})
    assert options.status_code == 200, options.text
    options_body = json.loads(base64.b64decode(options.json()["public_key_options_json_b64"]))
    proof_key = ec.generate_private_key(ec.SECP256R1())
    assertion = passkeys._assertion(
        private_key=harness.private_key if private_key is None else private_key,
        challenge=passkeys._unb64url(options_body["challenge"]),
        user_handle=passkeys._user_handle(
            harness.context.principal.household_id,
            subject_id,
        ),
        sign_count=sign_count,
    )
    if credential_id_bytes is not None:
        assertion = assertion.model_copy(
            update={"credential_id_b64": base64.b64encode(credential_id_bytes).decode("ascii")}
        )
    login = await client.post(
        "/api/v1/auth/login/passkey/verify",
        json={
            "assertion": assertion.model_dump(mode="json"),
            "proof_public_key_p256_jwk_b64": passkeys._proof_public_key_b64(proof_key),
        },
    )
    assert login.status_code == 200, login.text
    return _SignedSession(
        client=client,
        proof_key=proof_key,
        token=login.json()["loopback_token"],
        nonce=login.json()["proof_nonce"],
    )


def _seed_successor_owner(
    harness: Any,
) -> tuple[UUID, ec.EllipticCurvePrivateKey, bytes]:
    previous = harness.context.principal
    successor_id, credential_id = uuid4(), uuid4()
    credential_bytes = uuid4().bytes + uuid4().bytes
    private_key = ec.generate_private_key(ec.SECP256R1())
    now_text = utc_storage(harness.clock.now())
    with harness.database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE subjects SET profile_class='adult' WHERE id=?",
            (str(previous.subject_id),),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,created_at,"
            "updated_at,revoked_at) VALUES(?,?,NULL,0,'owner',?,NULL,?,1,2,1,NULL,?,?,NULL)",
            (
                str(successor_id),
                str(previous.household_id),
                b"successor-owner",
                b"[]",
                now_text,
                now_text,
            ),
        )
        connection.exec_driver_sql(
            "UPDATE current_owner_authority SET subject_id=?,owner_generation=2,changed_at=? "
            "WHERE household_id=?",
            (str(successor_id), now_text, str(previous.household_id)),
        )
        connection.exec_driver_sql(
            "INSERT INTO webauthn_credentials "
            "(id,household_id,subject_id,capability,credential_id_bytes,credential_id_sha256,"
            "public_key_cose,user_handle,sign_count,transports_json,rp_id,origin,"
            "owner_generation,profile_version,credential_version,aaguid,attestation_format,"
            "device_type,backed_up,created_at,last_used_at,revoked_at) "
            "SELECT ?,household_id,?,capability,?,?,?,?,0,transports_json,rp_id,origin,"
            "2,1,1,aaguid,attestation_format,device_type,backed_up,?,NULL,NULL "
            "FROM webauthn_credentials WHERE household_id=? AND subject_id=?",
            (
                str(credential_id),
                str(successor_id),
                credential_bytes,
                hashlib.sha256(credential_bytes).digest(),
                passkeys._cose_p256_public_key(private_key),
                passkeys._user_handle(previous.household_id, successor_id),
                now_text,
                str(previous.household_id),
                str(previous.subject_id),
            ),
        )
    return successor_id, private_key, credential_bytes


@asynccontextmanager
async def _actual_route_runtime(
    migrated_database: Any,
    *,
    successor_owner: bool = False,
):
    async with _owner_memory_runtime(migrated_database) as harness:
        intent, idempotency_key, prepared = await _prepare(harness)
        grant = await _verify(harness, prepared, idempotency_key)
        receipt = await harness.owner.mutations.execute(
            harness.context,
            intent,
            idempotency_key,
            grant.step_up_grant_id,
        )
        assert receipt.outcome == "executed"
        evidence = prepared.proposal.draft.child_decision_evidence
        assert evidence is not None and type(evidence.result_memory_id) is UUID
        memory_id = evidence.result_memory_id
        if successor_owner:
            subject_id, login_private_key, credential_id_bytes = _seed_successor_owner(harness)
            login_sign_count = 1
        else:
            subject_id = harness.context.principal.subject_id
            login_private_key = harness.private_key
            credential_id_bytes = None
            login_sign_count = harness.sign_count + 1

        statements: dict[str, list[str]] = defaultdict(list)
        rollback_counts: dict[str, int] = defaultdict(int)
        contexts: dict[str, list[Any]] = defaultdict(list)
        results: dict[str, list[Any]] = defaultdict(list)

        async def observed_read(
            phase: str,
            reader: Callable[..., Awaitable[Any]],
            context: Any,
            argument: object,
        ) -> Any:
            contexts[phase].append(context)

            def observe(
                connection: object,
                cursor: object,
                statement: str,
                parameters: object,
                query_context: object,
                executemany: bool,
            ) -> None:
                del connection, cursor, parameters, query_context, executemany
                statements[phase].append(statement)

            def record_rollback(connection: object) -> None:
                del connection
                rollback_counts[phase] += 1

            sa.event.listen(harness.database.engine, "before_cursor_execute", observe)
            sa.event.listen(harness.database.engine, "rollback", record_rollback)
            try:
                result = await reader(context, argument)
                results[phase].append(result)
                return result
            finally:
                sa.event.remove(harness.database.engine, "before_cursor_execute", observe)
                sa.event.remove(harness.database.engine, "rollback", record_rollback)

        original_reads = harness.owner.reads
        reads = replace(
            original_reads,
            memory_list_reader=lambda context, filters: observed_read(
                "list",
                original_reads.memory_list_reader,
                context,
                filters,
            ),
            memory_reader=lambda context, handle: observed_read(
                "detail",
                original_reads.memory_reader,
                context,
                handle,
            ),
        )
        app = create_owner_app(
            OwnerAppDependencies(
                boundary=OwnerApiBoundaryConfig(
                    access_mode="loopback",
                    allowed_host="127.0.0.1:8787",
                    allowed_origin=_HTTP_ORIGIN,
                ),
                auth=harness.owner.auth,
                reads=reads,
                profile_mutations=harness.owner.profile_mutations,
                downloads=harness.owner.downloads,
            )
        )
        transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47000))
        async with httpx.AsyncClient(
            transport=transport,
            base_url=_HTTP_ORIGIN,
            headers={"Origin": _HTTP_ORIGIN},
        ) as client:
            session = await _login(
                client,
                harness,
                subject_id=subject_id,
                sign_count=login_sign_count,
                private_key=login_private_key,
                credential_id_bytes=credential_id_bytes,
            )
            yield _RouteRuntime(
                harness=harness,
                memory_id=memory_id,
                app=app,
                session=session,
                statements=statements,
                rollback_counts=rollback_counts,
                contexts=contexts,
                results=results,
            )


def _assert_uniform_unavailable(response: httpx.Response, memory_id: UUID) -> None:
    assert response.status_code == 503, response.text
    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
    assert "brief" not in response.text
    assert str(memory_id) not in response.text


def _assert_unauthorized(
    response: httpx.Response,
    *,
    code: str,
    memory_id: UUID,
) -> None:
    assert response.status_code == 401, response.text
    assert response.json() == {"detail": {"code": code}}
    assert "brief" not in response.text
    assert str(memory_id) not in response.text


def _apply_authority_change(route: _RouteRuntime, change: str) -> None:
    principal = route.contexts["detail"][-1].principal
    now_text = utc_storage(route.harness.clock.now())
    statements = {
        "session": (
            "UPDATE admin_sessions SET revoked_at=? WHERE id=?",
            (now_text, str(principal.admin_session_id)),
        ),
        "credential": (
            "UPDATE webauthn_credentials SET revoked_at=?,"
            "credential_version=credential_version+1 WHERE id=(SELECT credential_id "
            "FROM webauthn_session_authorities WHERE admin_session_id=?)",
            (now_text, str(principal.admin_session_id)),
        ),
        "owner": (
            "UPDATE current_owner_authority SET owner_generation=owner_generation+1,"
            "changed_at=? WHERE household_id=?",
            (now_text, str(principal.household_id)),
        ),
    }
    statement, parameters = statements[change]
    with route.harness.database.engine.begin() as connection:
        assert connection.exec_driver_sql(statement, parameters).rowcount == 1


async def test_actual_owner_session_lists_opaque_child_memory_then_reads_exact_body(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as harness:
        intent, idempotency_key, prepared = await _prepare(harness)
        grant = await _verify(harness, prepared, idempotency_key)
        receipt = await harness.owner.mutations.execute(
            harness.context,
            intent,
            idempotency_key,
            grant.step_up_grant_id,
        )
        assert receipt.outcome == "executed"
        with harness.database.engine.connect() as connection:
            stored = connection.exec_driver_sql(
                "SELECT subject_id,kind,content_json FROM memory_records"
            ).one()
        assert stored[0] == str(harness.child_id)
        assert stored[1] == "preference"
        assert json.loads(stored[2]) == {
            "category": "voice",
            "key": "detail",
            "kind": "preference",
            "strength_micros": 900000,
            "value": "brief",
        }

        statements: dict[str, list[str]] = defaultdict(list)
        rollback_counts: dict[str, int] = defaultdict(int)

        async def observed_read(
            phase: str,
            reader: Callable[..., Awaitable[Any]],
            *arguments: object,
        ) -> Any:
            def observe(
                connection: object,
                cursor: object,
                statement: str,
                parameters: object,
                context: object,
                executemany: bool,
            ) -> None:
                del connection, cursor, parameters, context, executemany
                statements[phase].append(statement)

            def record_rollback(connection: object) -> None:
                del connection
                rollback_counts[phase] += 1

            sa.event.listen(harness.database.engine, "before_cursor_execute", observe)
            sa.event.listen(harness.database.engine, "rollback", record_rollback)
            try:
                return await reader(*arguments)
            finally:
                sa.event.remove(harness.database.engine, "before_cursor_execute", observe)
                sa.event.remove(harness.database.engine, "rollback", record_rollback)

        reads = replace(
            harness.owner.reads,
            memory_list_reader=lambda context, filters: observed_read(
                "list",
                harness.owner.reads.memory_list_reader,
                context,
                filters,
            ),
            memory_reader=lambda context, handle: observed_read(
                "detail",
                harness.owner.reads.memory_reader,
                context,
                handle,
            ),
        )
        app = create_owner_app(
            OwnerAppDependencies(
                boundary=OwnerApiBoundaryConfig(
                    access_mode="loopback",
                    allowed_host="127.0.0.1:8787",
                    allowed_origin=_HTTP_ORIGIN,
                ),
                auth=harness.owner.auth,
                reads=reads,
                profile_mutations=harness.owner.profile_mutations,
                downloads=harness.owner.downloads,
            )
        )
        proof_key = ec.generate_private_key(ec.SECP256R1())
        transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47000))
        async with httpx.AsyncClient(
            transport=transport,
            base_url=_HTTP_ORIGIN,
            headers={"Origin": _HTTP_ORIGIN},
        ) as client:
            options = await client.post("/api/v1/auth/login/passkey/options", json={})
            assert options.status_code == 200, options.text
            options_body = json.loads(
                base64.b64decode(options.json()["public_key_options_json_b64"])
            )
            login = await client.post(
                "/api/v1/auth/login/passkey/verify",
                json={
                    "assertion": passkeys._assertion(
                        private_key=harness.private_key,
                        challenge=passkeys._unb64url(options_body["challenge"]),
                        user_handle=passkeys._user_handle(
                            harness.context.principal.household_id,
                            harness.context.principal.subject_id,
                        ),
                        sign_count=2,
                    ).model_dump(mode="json"),
                    "proof_public_key_p256_jwk_b64": passkeys._proof_public_key_b64(proof_key),
                },
            )
            assert login.status_code == 200, login.text
            token = login.json()["loopback_token"]
            nonce = login.json()["proof_nonce"]
            sessions_before_reads = _admin_session_snapshot(harness.database.engine)

            async def signed(path: str) -> httpx.Response:
                nonlocal nonce
                response = await client.get(
                    path,
                    headers={
                        "Authorization": f"Tuntun {token}",
                        "DPoP": _proof(
                            proof_key,
                            method="GET",
                            url=_HTTP_ORIGIN + path,
                            body=b"",
                            token=token,
                            nonce=nonce,
                            jti=str(uuid4()),
                        ),
                    },
                )
                assert "dpop-nonce" in response.headers, response.text
                nonce = response.headers["dpop-nonce"]
                return response

            listed = await signed(f"/api/v1/memories?profile_id={harness.child_id}")
            assert listed.status_code == 200, listed.text
            listed_body = listed.json()
            assert listed_body["next_cursor"] is None
            assert len(listed_body["items"]) == 1
            item = listed_body["items"][0]
            assert item["projection_kind"] == "opaque_admin"
            assert item["kind"] == "preference"
            assert item["consent_health"]["state"] == "current"
            assert not {
                "audience",
                "content",
                "profile_id",
                "sensitivity",
                "subject_id",
            }.intersection(item)
            handle = item["memory_handle"]
            assert type(handle) is str and handle.startswith("memh_v1_")

            detailed = await signed(f"/api/v1/memories/{handle}")
            assert detailed.status_code == 200, detailed.text
            detail_body = detailed.json()
            assert detail_body["projection_kind"] == "authorized_body"
            assert detail_body["memory_handle"] == handle
            assert detail_body["kind"] == "preference"
            assert detail_body["content"] == {
                "category": "voice",
                "key": "detail",
                "kind": "preference",
                "strength_micros": 900000,
                "value": "brief",
            }
            assert detail_body["consent_health"]["state"] == "current"

        assert _admin_session_snapshot(harness.database.engine) == sessions_before_reads
        assert rollback_counts == {"list": 2, "detail": 3}
        assert not [
            statement
            for phase_statements in statements.values()
            for statement in phase_statements
            if _is_dml(statement)
        ]
        assert not [
            statement
            for statement in statements["list"]
            if _selects_memory_or_proposal_body(statement)
        ]
        assert any("content_json" in statement.lower() for statement in statements["detail"])


@pytest.mark.parametrize(
    "case",
    ("malformed", "tampered", "wrong_scope", "stale_version", "unknown", "deleted"),
)
async def test_authenticated_bad_handles_are_uniform_and_never_reach_memory_body(
    migrated_database: Any,
    case: str,
) -> None:
    async with _actual_route_runtime(migrated_database) as route:
        handle, _item, _detail = await route.require_positive()
        context = route.contexts["detail"][-1]
        if case == "malformed":
            rejected_handle = "memh_v1_AAAAAAAA"
        elif case == "tampered":
            rejected_handle = handle[:-1] + ("A" if handle[-1] != "A" else "B")
        elif case == "wrong_scope":
            rejected_handle = route.tokens().seal_memory(
                context,
                MemoryHandleTarget(
                    route.memory_id,
                    route.harness.context.principal.subject_id,
                    1,
                ),
            )
        elif case == "unknown":
            rejected_handle = route.tokens().seal_memory(
                context,
                MemoryHandleTarget(uuid4(), route.harness.child_id, 1),
            )
        else:
            rejected_handle = handle
            with route.harness.database.engine.begin() as connection:
                if case == "stale_version":
                    changed = connection.exec_driver_sql(
                        "UPDATE memory_records SET version=2 WHERE memory_id=?",
                        (str(route.memory_id),),
                    ).rowcount
                else:
                    changed = connection.exec_driver_sql(
                        "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
                        "deleted_proposal_id=? WHERE memory_id=?",
                        (
                            utc_storage(route.harness.clock.now()),
                            str(route.harness.context.principal.subject_id),
                            str(uuid4()),
                            str(route.memory_id),
                        ),
                    ).rowcount
                assert changed == 1

        statement_offset = len(route.statements["detail"])
        context_offset = len(route.contexts["detail"])
        response = await route.session.get(f"/api/v1/memories/{rejected_handle}")

        _assert_uniform_unavailable(response, route.memory_id)
        assert len(route.contexts["detail"]) == context_offset + 1
        assert not any(
            _selects_memory_or_proposal_body(statement)
            for statement in route.statements["detail"][statement_offset:]
        )


async def test_handle_from_another_current_session_is_uniformly_unavailable(
    migrated_database: Any,
) -> None:
    async with _actual_route_runtime(migrated_database) as route:
        await route.require_positive()
        transport = httpx.ASGITransport(app=route.app, client=("127.0.0.1", 47001))
        async with httpx.AsyncClient(
            transport=transport,
            base_url=_HTTP_ORIGIN,
            headers={"Origin": _HTTP_ORIGIN},
        ) as second_client:
            second = await _login(
                second_client,
                route.harness,
                subject_id=route.harness.context.principal.subject_id,
                sign_count=route.harness.sign_count + 2,
            )
            listed = await second.get(f"/api/v1/memories?profile_id={route.harness.child_id}")
            assert listed.status_code == 200, listed.text
            second_handle = listed.json()["items"][0]["memory_handle"]
            detailed = await second.get(f"/api/v1/memories/{second_handle}")
            assert detailed.status_code == 200, detailed.text
            assert detailed.json()["memory_handle"] == second_handle

        statement_offset = len(route.statements["detail"])
        rejected = await route.session.get(f"/api/v1/memories/{second_handle}")
        _assert_uniform_unavailable(rejected, route.memory_id)
        assert not any(
            _selects_memory_or_proposal_body(statement)
            for statement in route.statements["detail"][statement_offset:]
        )


@pytest.mark.parametrize("corruption", ("source_receipts", "consent_receipt"))
async def test_corrupted_memory_source_or_authority_is_uniformly_unavailable(
    migrated_database: Any,
    corruption: str,
) -> None:
    async with _actual_route_runtime(migrated_database) as route:
        handle, _item, _detail = await route.require_positive()
        with route.harness.database.engine.begin() as connection:
            if corruption == "source_receipts":
                changed = connection.exec_driver_sql(
                    "UPDATE memory_records SET source_receipt_ids_json=? WHERE memory_id=?",
                    (json.dumps(["not-a-uuid"]), str(route.memory_id)),
                ).rowcount
            else:
                changed = connection.exec_driver_sql(
                    "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
                    (b"x" * 32, str(route.harness.consent.id)),
                ).rowcount
            assert changed == 1

        statement_offset = len(route.statements["detail"])
        rejected = await route.session.get(f"/api/v1/memories/{handle}")
        _assert_uniform_unavailable(rejected, route.memory_id)
        assert not any(
            _selects_memory_or_proposal_body(statement)
            for statement in route.statements["detail"][statement_offset:]
        )


@pytest.mark.parametrize("change", ("session", "credential", "owner"))
async def test_real_authority_revocation_rejects_before_memory_reader_without_nonce(
    migrated_database: Any,
    change: str,
) -> None:
    async with _actual_route_runtime(migrated_database) as route:
        await route.require_positive()
        context_counts = {phase: len(values) for phase, values in route.contexts.items()}
        statement_counts = {phase: len(values) for phase, values in route.statements.items()}
        _apply_authority_change(route, change)

        rejected = await route.session.get(
            f"/api/v1/memories?profile_id={route.harness.child_id}",
            require_nonce=False,
        )

        _assert_unauthorized(
            rejected,
            code="owner_dpop_proof_rejected",
            memory_id=route.memory_id,
        )
        assert "dpop-nonce" not in rejected.headers
        assert {phase: len(values) for phase, values in route.contexts.items()} == context_counts
        assert {
            phase: len(values) for phase, values in route.statements.items()
        } == statement_counts


@pytest.mark.parametrize("endpoint", ("list", "detail"))
@pytest.mark.parametrize("change", ("session", "credential", "owner"))
async def test_route_final_authority_check_rejects_after_successful_reader_phase(
    migrated_database: Any,
    endpoint: str,
    change: str,
) -> None:
    async with _actual_route_runtime(migrated_database) as route:
        handle, _item, _detail = await route.require_positive()
        service = route.harness.owner.auth.sessions
        original = service.require_current_loopback_principal
        phase = "list" if endpoint == "list" else "detail"
        context_offset = len(route.contexts[phase])
        result_offset = len(route.results[phase])
        statement_offset = len(route.statements[phase])
        calls = 0

        async def change_before_publication(current: Any) -> Any:
            nonlocal calls
            calls += 1
            if calls == 2:
                _apply_authority_change(route, change)
            return await original(current)

        service.require_current_loopback_principal = change_before_publication
        path = (
            f"/api/v1/memories?profile_id={route.harness.child_id}"
            if endpoint == "list"
            else f"/api/v1/memories/{handle}"
        )
        try:
            rejected = await route.session.get(path)
        finally:
            service.require_current_loopback_principal = original

        _assert_unauthorized(
            rejected,
            code="owner_session_rejected",
            memory_id=route.memory_id,
        )
        assert calls == 2
        assert len(route.contexts[phase]) == context_offset + 1
        assert len(route.results[phase]) == result_offset + 1
        if endpoint == "list":
            assert not any(
                _selects_memory_or_proposal_body(statement)
                for statement in route.statements[phase][statement_offset:]
            )
        else:
            assert any(
                "content_json" in statement.lower()
                for statement in route.statements[phase][statement_offset:]
            )


@pytest.mark.parametrize("case", ("list", "detail", "list_equality"))
async def test_malformed_successful_memory_dto_is_uniformly_unavailable(
    migrated_database: Any,
    case: str,
) -> None:
    async with _actual_route_runtime(migrated_database) as route:
        handle, _item, _detail = await route.require_positive()
        current = route.app._inner.state.owner_read_ports
        if case in {"list", "list_equality"}:
            valid = route.results["list"][-1]
            assert type(valid) is MemoryListView
            if case == "list":
                valid_item = valid.items[0]
                malformed_item = valid_item.model_copy(
                    update={
                        "storage_impact": MemoryStorageImpactView.model_construct(
                            storage_band="private-runtime-sentinel",
                            pending_erasure=False,
                        )
                    }
                )
                assert type(malformed_item) is OpaqueAdminMemoryView
                malformed = valid.model_copy(update={"items": (malformed_item,)})
            else:
                malformed = valid.model_copy(
                    update={"next_cursor": "private-runtime-equality-sentinel"}
                )
                object.__delattr__(malformed, "__pydantic_extra__")

            async def malformed_reader(context: object, filters: object) -> object:
                del context, filters
                return malformed

            route.app._inner.state.owner_read_ports = replace(
                current,
                memory_list_reader=malformed_reader,
            )
            path = f"/api/v1/memories?profile_id={route.harness.child_id}"
        else:
            valid = route.results["detail"][-1]
            assert type(valid) is MemoryBodyView
            malformed = valid.model_copy(update={"kind": "semantic"})

            async def malformed_reader(context: object, supplied_handle: str) -> object:
                del context, supplied_handle
                return malformed

            route.app._inner.state.owner_read_ports = replace(
                current,
                memory_reader=malformed_reader,
            )
            path = f"/api/v1/memories/{handle}"

        rejected = await route.session.get(path)
        _assert_uniform_unavailable(rejected, route.memory_id)
        assert "private-runtime-equality-sentinel" not in rejected.text


async def test_actual_pending_direct_delete_uses_authenticated_envelope_on_routes(
    migrated_database: Any,
) -> None:
    async with _actual_route_runtime(migrated_database) as route:
        await _stage_direct_deletes(
            route.harness,
            route.memory_id,
            proposal_ids=(uuid4(),),
        )
        sessions_before = _admin_session_snapshot(route.harness.database.engine)

        _handle, item, detail = await route.require_positive()

        for projection in (item, detail):
            assert projection["state"] == "pending_delete"
            assert projection["storage_impact"]["pending_erasure"] is True
            assert projection["count_impact"]["pending_lifecycle_actions"] == 1
        assert any(_is_action_envelope_reload(statement) for statement in route.statements["list"])
        assert any(
            _is_action_envelope_reload(statement) for statement in route.statements["detail"]
        )
        assert not any(
            _selects_memory_or_proposal_body(statement) for statement in route.statements["list"]
        )
        assert not any(
            _is_dml(statement)
            for phase_statements in route.statements.values()
            for statement in phase_statements
        )
        assert route.rollback_counts == {"list": 2, "detail": 3}
        assert _admin_session_snapshot(route.harness.database.engine) == sessions_before


async def test_actual_successor_owner_gets_opaque_child_detail_without_body_sql(
    migrated_database: Any,
) -> None:
    async with _actual_route_runtime(migrated_database, successor_owner=True) as route:
        sessions_before = _admin_session_snapshot(route.harness.database.engine)

        _handle, item, detail = await route.require_positive(detail_projection="opaque_admin")

        assert item["consent_health"]["state"] == "current"
        assert detail["consent_health"]["state"] == "current"
        assert not any(
            _selects_memory_or_proposal_body(statement)
            for statement in route.statements["list"] + route.statements["detail"]
        )
        assert not any(
            _is_dml(statement)
            for phase_statements in route.statements.values()
            for statement in phase_statements
        )
        assert route.rollback_counts == {"list": 2, "detail": 2}
        assert _admin_session_snapshot(route.harness.database.engine) == sessions_before
