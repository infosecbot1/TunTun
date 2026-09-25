"""Signed HTTP specifications for the production owner approval reader.

The first test is deliberately callable against today's builder.  Until Task 6
wires the real reader it reaches the real unavailable port and returns 503; no
future constructor keyword appears in this authoring-only fixture.
"""

from __future__ import annotations

import base64
import json
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from unittest import mock
from uuid import UUID, uuid4

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import event
from tuntun_contracts.actions import IdentityActionDraft, MemoryActionDraft
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.owner_approval_tokens import OwnerApprovalTokenCipher
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.api.auth_dtos import BoundActionRequest, BoundPasskeyAssertionRequest
from tuntun_core.api.memory_action_mapper import MemoryApproveIntent
from tuntun_core.api.middleware import OwnerApiBoundaryConfig
from tuntun_core.api.owner_admin_dtos import ApprovalFilter
from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
from tuntun_core.api.owner_auth import LoopbackProofRequest, OwnerRequestContext
from tuntun_core.bootstrap.owner_mutations import (
    OwnerProfileMutationRuntime,
    build_owner_profile_mutation_runtime,
)
from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage

from tests.identity_support import StaticTask1IdentityKeyProvider, task1_test_identity_keys
from tests.integration.privacy import test_runtime_observation_composition as composition
from tests.integration.storage import test_child_trial_consent as consent_support
from tests.integration.storage import test_owner_approval_evidence_producers as evidence
from tests.integration.storage import test_owner_profile_mutations as support
from tests.integration.storage import test_production_owner_passkeys as passkeys
from tests.integration.storage.test_owner_memory_mutations import (
    _owner_memory_runtime,
    _provider_budget_sources,
)
from tests.owner_privacy_read_support import disabled_owner_privacy_read_bundles
from tests.security.test_loopback_dpop import _proof

pytestmark = pytest.mark.asyncio
pytest_plugins = (
    "tests.integration.storage.conftest",
    "tests.fixtures.budget",
)

_PATH = "/api/v1/approvals"
_BOUNDARY = OwnerApiBoundaryConfig(
    access_mode="loopback",
    allowed_host="127.0.0.1:8787",
    allowed_origin=support._HTTP_ORIGIN,
)


def _public_time(value: object) -> datetime:
    if type(value) is not str:
        raise TypeError("owner approval public timestamp must be text")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
        raise ValueError("owner approval public timestamp must be UTC")
    return parsed.astimezone(UTC)


def _seed_action_session(
    engine: Any,
    *,
    household_id: UUID,
    owner_id: UUID,
    now: Any,
) -> UUID:
    device_id, session_id = uuid4(), uuid4()
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO devices "
            "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
            "signing_key_id,last_sequence,paired_at,revoked_at) "
            "VALUES(?,?,?,?,?,?,0,?,NULL)",
            (
                str(device_id),
                str(household_id),
                "reachy-mini",
                f"owner-approval-http-{device_id}",
                b"h" * 32,
                "owner-approval-http-action-v1",
                utc_storage(now),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO sessions "
            "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
            "last_activity_at,closed_at) VALUES(?,?,?,'active',?,?,?,NULL)",
            (
                str(session_id),
                str(household_id),
                str(device_id),
                str(owner_id),
                utc_storage(now),
                utc_storage(now),
            ),
        )
    return session_id


@dataclass
class _Runtime:
    client: httpx.AsyncClient
    proof_key: ec.EllipticCurvePrivateKey
    token: str
    nonce: str
    production: Any
    owner: OwnerProfileMutationRuntime
    factory: AsyncUnitOfWorkFactory
    clock: Any
    engine: Any
    household_id: UUID
    owner_id: UUID
    session_id: UUID
    action_session_id: UUID
    identity: Any
    actions: Any
    keys: Any
    context: OwnerRequestContext

    async def signed(self, params: dict[str, str] | None = None) -> httpx.Response:
        response = await _signed_get(
            self.client,
            self.proof_key,
            self.token,
            self.nonce,
            params=params,
        )
        self.nonce = response.headers.get("dpop-nonce", self.nonce)
        return response


def _owner_runtime(
    *,
    household_id: UUID,
    factory: AsyncUnitOfWorkFactory,
    clock: Any,
    keys: Any,
    identity: Any,
    actions: Any,
    provider_budget_sources: Any,
    reachy_sources: Any,
    offline_sources: Any,
    privacy_sources: Any,
) -> OwnerProfileMutationRuntime:
    return build_owner_profile_mutation_runtime(
        household_id=household_id,
        async_uow_factory=factory,
        clock=clock,
        keys=keys,
        action_memory=actions,
        authentication=identity.identity_services.authentication,
        relying_party=WebAuthnRelyingParty(
            rp_id=support._HTTP_RP_ID,
            origin=support._HTTP_ORIGIN,
            rp_name="Tuntun",
        ),
        provider_budget_read_sources=provider_budget_sources,
        reachy_access_read_sources=reachy_sources,
        offline_read_sources=offline_sources,
        privacy_read_sources=privacy_sources,
    )


async def _login(
    client: httpx.AsyncClient,
    passkey: ec.EllipticCurvePrivateKey,
    household_id: UUID,
    owner_id: UUID,
) -> tuple[ec.EllipticCurvePrivateKey, str, str]:
    proof_key = ec.generate_private_key(ec.SECP256R1())
    options = await client.post("/api/v1/auth/login/passkey/options", json={})
    assert options.status_code == 200, options.text
    challenge = json.loads(base64.b64decode(options.json()["public_key_options_json_b64"]))
    login = await client.post(
        "/api/v1/auth/login/passkey/verify",
        json={
            "assertion": passkeys._assertion(
                private_key=passkey,
                challenge=passkeys._unb64url(challenge["challenge"]),
                user_handle=passkeys._user_handle(household_id, owner_id),
                origin=support._HTTP_ORIGIN,
                rp_id=support._HTTP_RP_ID,
            ).model_dump(mode="json"),
            "proof_public_key_p256_jwk_b64": passkeys._proof_public_key_b64(proof_key),
        },
    )
    assert login.status_code == 200, login.text
    return proof_key, login.json()["loopback_token"], login.json()["proof_nonce"]


async def _verify_login(
    sessions: Any,
    proof_key: ec.EllipticCurvePrivateKey,
    token: str,
    nonce: str,
) -> tuple[Any, str]:
    canonical_url = support._HTTP_ORIGIN + _PATH
    verification = await sessions.verify_once(
        LoopbackProofRequest(
            token=token,
            proof=_proof(
                proof_key,
                method="GET",
                url=canonical_url,
                body=b"",
                token=token,
                nonce=nonce,
                jti=str(uuid4()),
            ),
            method="GET",
            canonical_url=canonical_url,
            body=b"",
        )
    )
    return verification.principal, verification.next_nonce


@asynccontextmanager
async def _runtime(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
) -> AsyncIterator[_Runtime]:
    """Empty real ProductionContainer source for the connected 503 -> 200 RED."""
    engine = migrated_database.engine
    passkey = ec.generate_private_key(ec.SECP256R1())
    household_id, owner_id = passkeys._seed_owner_and_passkey(engine, passkey)
    keys = task1_test_identity_keys()
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE webauthn_credentials SET rp_id=?,origin=?",
            (support._HTTP_RP_ID, support._HTTP_ORIGIN),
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
    key_provider = StaticTask1IdentityKeyProvider(keys)
    assert key_provider.current_keys() is keys
    clock = support.Clock()
    action_session_id = _seed_action_session(
        engine,
        household_id=household_id,
        owner_id=owner_id,
        now=clock.now(),
    )
    factory = AsyncUnitOfWorkFactory(engine)
    production = None
    try:
        with mock.patch.object(
            composition,
            "StaticTask1IdentityKeyProvider",
            return_value=key_provider,
        ):
            production, _ports = composition._build_container(
                tmp_path,
                factory,
                clock,
                catalog,
                BudgetEvidenceService(bytes(range(32)), "approval-http-budget-v1", clock),
                enabled=True,
            )
        assert key_provider.current_keys() is keys
        identity = production.task1_identity
        actions = production.action_memory
        assert identity is not None and actions is not None
        owner = _owner_runtime(
            household_id=household_id,
            factory=factory,
            clock=clock,
            keys=keys,
            identity=identity,
            actions=actions,
            provider_budget_sources=production.require_owner_provider_budget_read_sources(),
            reachy_sources=production.owner_reachy_access_read_sources(_BOUNDARY),
            offline_sources=production.owner_offline_read_sources(_BOUNDARY),
            privacy_sources=production.owner_privacy_read_sources(_BOUNDARY),
        )
        app = create_owner_app(
            OwnerAppDependencies(boundary=_BOUNDARY, auth=owner.auth, reads=owner.reads)
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, client=("127.0.0.1", 47000)),
            base_url=support._HTTP_ORIGIN,
            headers={"Origin": support._HTTP_ORIGIN},
        ) as client:
            proof_key, token, nonce = await _login(client, passkey, household_id, owner_id)
            principal, nonce = await _verify_login(
                owner.auth.sessions,
                proof_key,
                token,
                nonce,
            )
            context = OwnerRequestContext(principal=principal)
            yield _Runtime(
                client,
                proof_key,
                token,
                nonce,
                production,
                owner,
                factory,
                clock,
                engine,
                household_id,
                owner_id,
                principal.admin_session_id,
                action_session_id,
                identity,
                actions,
                keys,
                context,
            )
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
                        f"owner approval HTTP cleanup raised {type(error).__name__}: {error}"
                    )
            else:
                first, *rest = cleanup_errors
                for error in rest:
                    first.add_note(
                        "additional owner approval HTTP cleanup raised "
                        f"{type(error).__name__}: {error}"
                    )
                raise first


@asynccontextmanager
async def _child_runtime(migrated_database: Any) -> AsyncIterator[tuple[Any, _Runtime]]:
    """Real child proposal + consent runtime, recomposed for the HTTP RP."""
    async with _owner_memory_runtime(migrated_database) as harness:
        with harness.database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE webauthn_credentials SET rp_id=?,origin=?",
                (support._HTTP_RP_ID, support._HTTP_ORIGIN),
            )
        action_session_id = _seed_action_session(
            harness.database.engine,
            household_id=harness.context.principal.household_id,
            owner_id=harness.context.principal.subject_id,
            now=harness.clock.now(),
        )
        privacy = disabled_owner_privacy_read_bundles(
            factory=harness.factory,
            clock=harness.clock,
            boundary=_BOUNDARY,
        )
        owner = _owner_runtime(
            household_id=harness.context.principal.household_id,
            factory=harness.factory,
            clock=harness.clock,
            keys=harness.keys,
            identity=harness.identity,
            actions=harness.actions,
            provider_budget_sources=_provider_budget_sources(),
            reachy_sources=privacy.reachy_access,
            offline_sources=privacy.offline,
            privacy_sources=privacy.privacy,
        )
        app = create_owner_app(
            OwnerAppDependencies(boundary=_BOUNDARY, auth=owner.auth, reads=owner.reads)
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, client=("127.0.0.1", 47001)),
            base_url=support._HTTP_ORIGIN,
            headers={"Origin": support._HTTP_ORIGIN},
        ) as client:
            principal = harness.context.principal
            proof_key, token, nonce = await _login(
                client,
                harness.private_key,
                principal.household_id,
                principal.subject_id,
            )
            http_principal, nonce = await _verify_login(
                owner.auth.sessions,
                proof_key,
                token,
                nonce,
            )
            with harness.database.engine.connect() as connection:
                harness.sign_count = int(
                    connection.exec_driver_sql(
                        "SELECT sign_count FROM webauthn_credentials WHERE subject_id=?",
                        (str(principal.subject_id),),
                    ).scalar_one()
                )
            runtime = _Runtime(
                client,
                proof_key,
                token,
                nonce,
                None,
                owner,
                harness.factory,
                harness.clock,
                harness.database.engine,
                principal.household_id,
                principal.subject_id,
                http_principal.admin_session_id,
                action_session_id,
                harness.identity,
                harness.actions,
                harness.keys,
                OwnerRequestContext(principal=http_principal),
            )
            yield harness, runtime


async def _signed_get(
    client: httpx.AsyncClient,
    proof_key: ec.EllipticCurvePrivateKey,
    token: str,
    nonce: str,
    *,
    params: dict[str, str] | None = None,
) -> httpx.Response:
    request = client.build_request("GET", _PATH, params=params)
    request.headers["Authorization"] = f"Tuntun {token}"
    request.headers["DPoP"] = _proof(
        proof_key,
        method="GET",
        url=str(request.url),
        body=b"",
        token=token,
        nonce=nonce,
        jti=str(uuid4()),
    )
    return await client.send(request)


def _production_harness(runtime: _Runtime) -> Any:
    """Adapter with the exact accepted producer-helper field names."""
    return SimpleNamespace(
        engine=runtime.engine,
        factory=runtime.factory,
        identity=runtime.identity,
        runtime=runtime.actions,
        clock=runtime.clock,
        household=runtime.household_id,
        actor=runtime.owner_id,
        session=runtime.action_session_id,
    )


def _approval_cipher(runtime: _Runtime) -> OwnerApprovalTokenCipher:
    material = runtime.keys.action_parameters
    return OwnerApprovalTokenCipher(
        material.root_key,
        source_key_id=material.key_id,
        household_id=runtime.household_id,
    )


async def _prepare_child(harness: Any, owner: OwnerProfileMutationRuntime) -> tuple[Any, Any, Any]:
    handle = await owner.memory_approvals.issue(harness.context, harness.proposal_id)
    intent = MemoryApproveIntent(approval_id=handle, confirmed=True)
    key = uuid4()
    prepared = await owner.mutations.prepare(harness.context, intent, key)
    return intent, key, prepared


async def _verify_child(
    harness: Any,
    owner: OwnerProfileMutationRuntime,
    prepared: Any,
    key: UUID,
) -> Any:
    harness.sign_count += 1
    step_up = owner.auth.step_up
    assert step_up is not None
    options = await step_up.create_passkey_options(
        BoundActionRequest(prepared_mutation_id=prepared.id, idempotency_key=key),
        harness.context,
    )
    payload = json.loads(base64.b64decode(options.public_key_options_json_b64))
    return await step_up.verify_passkey_assertion(
        BoundPasskeyAssertionRequest(
            prepared_mutation_id=prepared.id,
            idempotency_key=key,
            assertion=passkeys._assertion(
                private_key=harness.private_key,
                sign_count=harness.sign_count,
                challenge=passkeys._unb64url(payload["challenge"]),
                user_handle=passkeys._user_handle(
                    harness.context.principal.household_id,
                    harness.context.principal.subject_id,
                ),
                origin=support._HTTP_ORIGIN,
                rp_id=support._HTTP_RP_ID,
            ),
        ),
        harness.context,
    )


async def _stage_action(runtime: _Runtime, kind: str) -> Any:
    harness = _production_harness(runtime)
    context = evidence._context_for(harness, actorless=kind == "sensitive_change")
    if kind in {"memory.delete", "memory.export"}:
        target = uuid4()
        draft = MemoryActionDraft(
            proposal_id=uuid4(),
            schema_version="1.0",
            resource_type="memory",
            resource_id=target,
            parameters_commitment=evidence._commitment(),
            uncertainty_micros=0,
            expires_at=runtime.clock.now() + timedelta(minutes=5),
            idempotency_key=uuid4(),
            action_name=kind,
            subject_id=runtime.owner_id,
            memory_id=target,
            expected_version=1,
            export_format="json" if kind == "memory.export" else None,
        )
    else:
        draft = evidence._action(harness, kind)
    await evidence._attach(harness, draft, context)
    await runtime.actions.action_proposals.stage(draft, context)
    return draft


async def test_signed_empty_production_source_is_available(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
) -> None:
    async with _runtime(migrated_database, tmp_path, catalog) as runtime:
        writes: list[str] = []

        def observe_write(
            _connection: Any,
            _cursor: Any,
            statement: str,
            _parameters: Any,
            _context: Any,
            _many: bool,
        ) -> None:
            sql = statement.lower().lstrip()
            if sql.startswith(("insert ", "update ", "delete ", "replace ")):
                writes.append(sql)

        event.listen(runtime.engine, "before_cursor_execute", observe_write)
        try:
            response = await runtime.signed()
        finally:
            event.remove(runtime.engine, "before_cursor_execute", observe_write)

    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"items": [], "next_cursor": None}
    forbidden = (
        "approval_request_evidence",
        "approval_event_evidence",
        "child_memory_approval_locators",
        "action_proposals",
        "memory_proposals",
        "audit_events",
    )
    assert not any(name in statement for statement in writes for name in forbidden)


async def test_signed_empty_source_attributes_reader_rollback_separately_from_route_auth(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _runtime(migrated_database, tmp_path, catalog) as runtime:
        from tuntun_core.adapters.sqlcipher.async_unit_of_work import (  # noqa: PLC0415
            AsyncUnitOfWork,
        )
        from tuntun_core.adapters.sqlcipher.owner_approval_views import (  # noqa: PLC0415
            SqlOwnerApprovalReader,
        )
        from tuntun_core.api.owner_reads import OwnerReadPorts  # noqa: PLC0415

        bound_reader = runtime.owner.reads.approval_list_reader
        assert type(getattr(bound_reader, "__self__", None)) is SqlOwnerApprovalReader
        original_approvals = OwnerReadPorts.approvals
        original_enter = AsyncUnitOfWork.__aenter__
        original_commit = AsyncUnitOfWork.commit
        original_rollback = AsyncUnitOfWork.rollback
        original_exit = AsyncUnitOfWork.__aexit__
        reader_call_active = False
        reader_calls = 0
        reader_uows: set[AsyncUnitOfWork] = set()
        reader_commits = 0
        reader_rollbacks = 0
        reader_exits = 0
        route_commits = 0
        reader_writes: list[str] = []
        events: list[str] = []

        async def observed_approvals(self: Any, *args: Any, **kwargs: Any) -> Any:
            nonlocal reader_call_active, reader_calls
            assert self is runtime.owner.reads
            reader_calls += 1
            reader_call_active = True
            events.append("reader_call")
            try:
                return await original_approvals(self, *args, **kwargs)
            finally:
                reader_call_active = False

        async def observed_enter(self: Any) -> Any:
            result = await original_enter(self)
            if reader_call_active:
                reader_uows.add(self)
                events.append("reader_enter")
            return result

        async def observed_commit(self: Any) -> Any:
            nonlocal reader_commits, route_commits
            if self in reader_uows:
                reader_commits += 1
                events.append("reader_commit")
            else:
                route_commits += 1
            return await original_commit(self)

        async def observed_rollback(self: Any) -> Any:
            nonlocal reader_rollbacks
            if self in reader_uows:
                reader_rollbacks += 1
                events.append("reader_rollback")
            return await original_rollback(self)

        async def observed_exit(self: Any, *args: Any) -> Any:
            nonlocal reader_exits
            result = await original_exit(self, *args)
            if self in reader_uows:
                reader_exits += 1
                events.append("reader_exit")
            return result

        def observe_write(
            _connection: Any,
            _cursor: Any,
            statement: str,
            _parameters: Any,
            _context: Any,
            _many: bool,
        ) -> None:
            sql = statement.lower().lstrip()
            if reader_call_active and sql.startswith(("insert ", "update ", "delete ", "replace ")):
                reader_writes.append(sql)

        monkeypatch.setattr(OwnerReadPorts, "approvals", observed_approvals)
        monkeypatch.setattr(AsyncUnitOfWork, "__aenter__", observed_enter)
        monkeypatch.setattr(AsyncUnitOfWork, "commit", observed_commit)
        monkeypatch.setattr(AsyncUnitOfWork, "rollback", observed_rollback)
        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", observed_exit)
        event.listen(runtime.engine, "before_cursor_execute", observe_write)
        try:
            response = await runtime.signed()
        finally:
            event.remove(runtime.engine, "before_cursor_execute", observe_write)

    assert response.status_code == 200, response.text
    assert response.json() == {"items": [], "next_cursor": None}
    assert reader_calls == 1
    assert len(reader_uows) == 1
    assert reader_commits == 0
    assert reader_rollbacks == 1
    assert reader_exits == 1
    assert route_commits >= 1
    assert reader_writes == []
    assert events.index("reader_call") < events.index("reader_enter")
    assert events.index("reader_enter") < events.index("reader_rollback")
    assert events.index("reader_rollback") < events.index("reader_exit")


async def test_unsigned_request_is_unauthorized_and_not_cached(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
) -> None:
    async with _runtime(migrated_database, tmp_path, catalog) as runtime:
        response = await runtime.client.get(_PATH)

    assert response.status_code == 401
    assert response.headers["cache-control"] == "no-store"


async def test_signed_http_projects_all_five_actual_staged_kinds_and_paginates(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
) -> None:
    async with _runtime(migrated_database, tmp_path, catalog) as runtime:
        harness = _production_harness(runtime)
        context = evidence._context_for(harness)
        memory = evidence._memory(harness, context)
        await runtime.actions.memory_proposals.stage(memory, context)
        for kind in ("identity_enrollment", "budget", "provider", "sensitive_change"):
            await _stage_action(runtime, kind)

        response = await runtime.signed({"limit": "100"})
        assert response.status_code == 200, response.text
        body = response.json()
        assert {item["kind"] for item in body["items"]} == {
            "memory",
            "identity_enrollment",
            "budget",
            "provider",
            "sensitive_change",
        }
        cipher = _approval_cipher(runtime)
        ordered = tuple(
            (
                _public_time(item["created_at"]),
                target.key.namespace,
                target.key.request_id.bytes,
                target.key.version,
            )
            for item in body["items"]
            for target in (
                cipher.open_request(runtime.context, item["approval_id"], now=runtime.clock.now()),
            )
        )
        assert len({value[0] for value in ordered}) == 1
        assert ordered == tuple(sorted(ordered))
        assert len(set(ordered)) == len(ordered)
        assert {value[3] for value in ordered} == {1}

        first = await runtime.signed({"limit": "1"})
        assert first.status_code == 200 and first.json()["next_cursor"] is not None
        one = ApprovalFilter(limit=1)
        seen: list[Any] = []
        current = first
        while True:
            current_body = current.json()
            assert len(current_body["items"]) == 1
            item = current_body["items"][0]
            target = cipher.open_request(
                runtime.context,
                item["approval_id"],
                now=runtime.clock.now(),
            )
            logical = (
                _public_time(item["created_at"]),
                target.key.namespace,
                target.key.request_id.bytes,
                target.key.version,
            )
            seen.append(logical)
            cursor = current_body["next_cursor"]
            if cursor is None:
                break
            boundary = cipher.open_cursor(
                runtime.context,
                one,
                cursor,
                now=runtime.clock.now(),
            )
            assert (boundary.created_at, boundary.key) == (logical[0], target.key)
            current = await runtime.signed({"limit": "1", "cursor": cursor})
            assert current.status_code == 200, current.text
        assert tuple(seen) == ordered
        assert len(set(seen)) == len(seen) == len(body["items"])

        filtered = await runtime.signed({"kind": "provider", "limit": "100"})
        assert filtered.status_code == 200
        assert {item["kind"] for item in filtered.json()["items"]} == {"provider"}
        pending = await runtime.signed({"state": "pending", "limit": "100"})
        assert pending.status_code == 200
        assert len(pending.json()["items"]) == len(body["items"])
        approved = await runtime.signed({"state": "approved", "limit": "100"})
        assert approved.status_code == 200
        assert approved.json()["items"] == []
        known_risk = next(item["risk"] for item in body["items"] if item["risk"] != "unavailable")
        risk = await runtime.signed({"risk": known_risk, "limit": "100"})
        assert risk.status_code == 200
        assert risk.json()["items"]
        assert {item["risk"] for item in risk.json()["items"]} == {known_risk}


async def test_signed_http_projects_actual_identity_enrollment_creation(
    migrated_database: Any,
) -> None:
    async with _child_runtime(migrated_database) as (harness, runtime):
        producer = _production_harness(runtime)
        context = evidence._context_for(producer)
        create = IdentityActionDraft(
            proposal_id=uuid4(),
            schema_version="1.0",
            resource_type="identity",
            resource_id=harness.child_id,
            parameters_commitment=evidence._commitment(),
            uncertainty_micros=0,
            expires_at=runtime.clock.now() + timedelta(minutes=5),
            idempotency_key=uuid4(),
            action_name="identity.enroll",
            subject_id=harness.child_id,
            modality="face",
            expected_profile_version=1,
            expected_consent_receipt_id=harness.consent.id,
            reenrollment_days=365,
        )
        await evidence._attach(producer, create, context)
        await runtime.actions.action_proposals.stage(create, context)

        response = await runtime.signed({"kind": "identity_enrollment", "limit": "100"})

    assert response.status_code == 200, response.text
    assert {item["summary"] for item in response.json()["items"]} == {"approval.identity.enroll"}


async def test_action_memory_propose_folds_with_underlying_but_delete_and_export_do_not(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
) -> None:
    async with _runtime(migrated_database, tmp_path, catalog) as runtime:
        harness = _production_harness(runtime)
        context = evidence._context_for(harness)
        nested = evidence._memory(harness, context)
        propose = evidence._action(harness, "memory.propose", nested=nested)
        await evidence._attach(harness, propose, context)
        await runtime.actions.action_proposals.stage(propose, context)
        await runtime.actions.memory_proposals.stage(nested, context)
        delete = await _stage_action(runtime, "memory.delete")
        export = await _stage_action(runtime, "memory.export")

        response = await runtime.signed({"kind": "memory", "limit": "100"})
        assert response.status_code == 200, response.text
        items = response.json()["items"]
        assert len(items) == 3
        summaries = [item["summary"] for item in items]
        assert "approval.memory.create" in summaries
        assert summaries.count("approval.memory.action") == 2
        assert str(propose.proposal_id) not in response.text
        assert str(delete.proposal_id) not in response.text
        assert str(export.proposal_id) not in response.text


async def test_child_guardian_new_and_legacy_handles_resolve_then_history_is_immutable(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _child_runtime(migrated_database) as (harness, runtime):
        current = harness.clock.now()
        monkeypatch.setattr(harness.clock, "now", lambda: current)
        pending = await runtime.signed()
        assert pending.status_code == 200, pending.text
        (item,) = pending.json()["items"]
        assert item["summary"] == "approval.memory.guardian_review"
        new_handle = item["approval_id"]
        legacy_handle = await runtime.owner.memory_approvals.issue(
            runtime.context, harness.proposal_id
        )
        async with harness.factory() as uow:
            try:
                new_target = await runtime.owner.memory_approvals.resolve_in_uow(
                    uow, runtime.context, new_handle
                )
                legacy_target = await runtime.owner.memory_approvals.resolve_in_uow(
                    uow, runtime.context, legacy_handle
                )
                assert new_target == legacy_target
            finally:
                await uow.rollback()

        intent, key, prepared = await _prepare_child(harness, runtime.owner)
        issued_at = current
        current += timedelta(seconds=1)
        grant = await _verify_child(harness, runtime.owner, prepared, key)
        current += timedelta(seconds=1)
        receipt = await runtime.owner.mutations.execute(
            harness.context, intent, key, grant.step_up_grant_id
        )
        with harness.database.engine.connect() as connection:
            consumed = connection.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(grant.step_up_grant_id),),
            ).scalar_one()
            original_event = tuple(
                connection.exec_driver_sql(
                    "SELECT payload,key_id,mac FROM memory_approval_event_evidence "
                    "WHERE request_id=? AND record_kind='decision'",
                    (str(harness.proposal_id),),
                ).one()
            )
        approved = await runtime.signed()
        assert approved.status_code == 200, approved.text
        (historical,) = approved.json()["items"]
        assert historical["state"] == "approved"
        assert _public_time(historical["reviewed_at"]) == parse_utc_storage(consumed)
        assert issued_at < parse_utc_storage(consumed) == current
        assert historical["requires_step_up"] is False
        approved_only = await runtime.signed({"state": "approved", "limit": "100"})
        assert approved_only.status_code == 200
        assert len(approved_only.json()["items"]) == 1
        pending_only = await runtime.signed({"state": "pending", "limit": "100"})
        assert pending_only.status_code == 200
        assert pending_only.json()["items"] == []
        current += timedelta(seconds=1)
        retry_at = current
        assert (
            await runtime.owner.mutations.execute(
                harness.context, intent, key, grant.step_up_grant_id
            )
            == receipt
        )
        current += timedelta(seconds=1)
        revocation_at = current
        principal = harness.context.principal
        revoke = consent_support._runtime_revoke_command(
            harness.keys,
            household_id=principal.household_id,
            guardian_id=principal.subject_id,
            child_id=harness.child_id,
            current=harness.consent,
        )
        await harness.identity.identity_services.consents.revoke(
            revoke,
            consent_support._runtime_auth(revoke, harness.clock.now()),
        )
        after_revocation = await runtime.signed()
        assert after_revocation.status_code == 200, after_revocation.text
        assert after_revocation.json()["items"][0]["state"] == "approved"
        assert _public_time(after_revocation.json()["items"][0]["reviewed_at"]) == (
            parse_utc_storage(consumed)
        )
        assert parse_utc_storage(consumed) < retry_at < revocation_at
        with harness.database.engine.connect() as connection:
            assert (
                tuple(
                    connection.exec_driver_sql(
                        "SELECT payload,key_id,mac FROM memory_approval_event_evidence "
                        "WHERE request_id=? AND record_kind='decision'",
                        (str(harness.proposal_id),),
                    ).one()
                )
                == original_event
            )


async def test_inactive_history_is_visible_but_corrupt_history_is_unavailable(
    migrated_database: Any,
) -> None:
    async with _child_runtime(migrated_database) as (harness, runtime):
        with harness.database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET active=0 WHERE id=?", (str(harness.child_id),)
            )
        inactive = await runtime.signed()
        assert inactive.status_code == 200, inactive.text
        assert inactive.json()["items"][0]["summary"] != "approval.memory.guardian_review"
        assert inactive.json()["items"][0]["consent_health"] == "unavailable"

        with harness.database.engine.begin() as connection:
            row = tuple(
                connection.exec_driver_sql(
                    "SELECT request_id,request_version,payload,key_id,mac "
                    "FROM memory_approval_request_evidence WHERE request_id=?",
                    (str(harness.proposal_id),),
                ).one()
            )
            deleted = connection.exec_driver_sql(
                "DELETE FROM memory_approval_request_evidence WHERE request_id=?",
                (str(harness.proposal_id),),
            ).rowcount
            assert deleted == 1
            connection.exec_driver_sql(
                "INSERT INTO memory_approval_request_evidence "
                "(request_id,request_version,payload,key_id,mac) VALUES(?,?,?,?,?)",
                (*row[:-1], "A" * 43 + "="),
            )
        corrupt = await runtime.signed()
        assert corrupt.status_code == 503
        assert corrupt.headers["cache-control"] == "no-store"
        assert corrupt.json() == {"detail": {"code": "owner_read_unavailable"}}


@pytest.mark.parametrize("damage", ("missing", "overflow"))
async def test_dangling_source_and_candidate_overflow_are_unavailable(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
    damage: str,
) -> None:
    async with _runtime(migrated_database, tmp_path, catalog) as runtime:
        draft = await _stage_action(runtime, "budget")
        with runtime.engine.begin() as connection:
            if damage == "missing":
                connection.exec_driver_sql(
                    "DELETE FROM action_approval_request_evidence WHERE request_id=?",
                    (str(draft.proposal_id),),
                )
            else:
                baseline_candidates = int(
                    connection.exec_driver_sql(
                        "SELECT (SELECT COUNT(*) FROM action_proposals)+"
                        "(SELECT COUNT(*) FROM memory_proposals)"
                    ).scalar_one()
                )
                assert 1 <= baseline_candidates < 4097
                persisted_columns = tuple(
                    str(row[1])
                    for row in connection.exec_driver_sql(
                        "PRAGMA table_xinfo(action_proposals)"
                    ).all()
                    if row[1] != "id" and row[6] == 0
                )
                source = dict(
                    connection.exec_driver_sql(
                        f"SELECT {','.join(persisted_columns)} FROM action_proposals WHERE id=?",
                        (str(draft.proposal_id),),
                    )
                    .mappings()
                    .one()
                )
                columns = ("id", *persisted_columns)
                for _ in range(4097 - baseline_candidates):
                    values = tuple(
                        str(uuid4()) if name == "idempotency_key" else source[name]
                        for name in persisted_columns
                    )
                    connection.exec_driver_sql(
                        f"INSERT INTO action_proposals ({','.join(columns)}) VALUES "
                        f"({','.join('?' for _ in columns)})",
                        (str(uuid4()), *values),
                    )
                exact_candidates = int(
                    connection.exec_driver_sql(
                        "SELECT (SELECT COUNT(*) FROM action_proposals)+"
                        "(SELECT COUNT(*) FROM memory_proposals)"
                    ).scalar_one()
                )
                assert exact_candidates == 4097
        response = await runtime.signed({"limit": "1"})

    assert response.status_code == 503
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}


async def test_final_ordinary_request_revalidation_failure_is_unauthorized(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _runtime(migrated_database, tmp_path, catalog) as runtime:
        original = ProductionOwnerPasskeyAuthService.require_current_loopback_principal
        calls = 0

        async def fail_second(self: Any, principal: Any) -> Any:
            nonlocal calls
            calls += 1
            if calls == 2:
                raise PermissionError("synthetic terminal owner change")
            return await original(self, principal)

        monkeypatch.setattr(
            ProductionOwnerPasskeyAuthService,
            "require_current_loopback_principal",
            fail_second,
        )
        response = await runtime.signed()

    assert calls == 2
    assert response.status_code == 401
    assert response.headers["cache-control"] == "no-store"
