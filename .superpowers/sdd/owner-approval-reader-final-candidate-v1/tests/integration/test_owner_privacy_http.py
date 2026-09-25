from __future__ import annotations

import asyncio
import base64
import json
import sys
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field, replace
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.owner_approval_history import ApprovalHistoryVerificationKeys
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.api.middleware import OwnerApiBoundaryConfig
from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
from tuntun_core.api.owner_privacy_read import OwnerPrivacyReadResult
from tuntun_core.bootstrap.owner_read_views import build_owner_read_ports
from tuntun_core.services.auth.owner_passkeys import (
    ProductionOwnerPasskeyAuthService,
    build_production_owner_auth_ports,
)
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.privacy.observations import PrivacyObservationStore
from tuntun_core.services.storage_time import utc_storage

from tests.identity_support import task1_test_identity_keys
from tests.integration.privacy.test_runtime_observation_composition import _build_container
from tests.integration.storage import test_owner_profile_mutations as support
from tests.integration.storage import test_production_owner_passkeys as passkeys
from tests.security.test_loopback_dpop import _proof

pytestmark = pytest.mark.asyncio
pytest_plugins = (
    "tests.integration.storage.conftest",
    "tests.fixtures.budget",
)

_PATH = "/api/v1/privacy"


@dataclass
class _Runtime:
    client: httpx.AsyncClient
    proof_key: ec.EllipticCurvePrivateKey
    token: str
    nonce: str
    production: Any
    ports: dict[str, Any]
    engine: Any
    household_id: UUID
    auth_service: ProductionOwnerPasskeyAuthService
    auth: Any
    reads: Any
    boundary: OwnerApiBoundaryConfig

    async def signed(self) -> httpx.Response:
        response = await _signed_get(
            self.client,
            self.proof_key,
            self.token,
            self.nonce,
        )
        self.nonce = response.headers.get("dpop-nonce", self.nonce)
        return response


@asynccontextmanager
async def _runtime(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
    *,
    enabled: bool = True,
) -> AsyncIterator[_Runtime]:
    engine = migrated_database.engine
    passkey = ec.generate_private_key(ec.SECP256R1())
    household_id, owner_id = passkeys._seed_owner_and_passkey(engine, passkey)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE webauthn_credentials SET rp_id=?,origin=?",
            (support._HTTP_RP_ID, support._HTTP_ORIGIN),
        )

    keys = task1_test_identity_keys()
    clock = support.Clock()
    factory = AsyncUnitOfWorkFactory(engine)
    production = None
    try:
        production, ports = _build_container(
            tmp_path,
            factory,
            clock,
            catalog,
            BudgetEvidenceService(bytes(range(32)), "privacy-http-budget-v1", clock),
            enabled=enabled,
        )
        boundary = OwnerApiBoundaryConfig(
            access_mode="loopback",
            allowed_host="127.0.0.1:8787",
            allowed_origin=support._HTTP_ORIGIN,
        )
        identity = production.task1_identity
        actions = production.action_memory
        assert identity is not None
        assert actions is not None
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
            household_id=household_id,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            auth=auth,
            memory_queries=actions.memory_queries,
            action_proposals=actions.action_proposals,
            consents=identity.identity_services.consents,
            provider_budget_read_sources=(production.require_owner_provider_budget_read_sources()),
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
                        user_handle=passkeys._user_handle(household_id, owner_id),
                        origin=support._HTTP_ORIGIN,
                        rp_id=support._HTTP_RP_ID,
                    ).model_dump(mode="json"),
                    "proof_public_key_p256_jwk_b64": passkeys._proof_public_key_b64(proof_key),
                },
            )
            assert login.status_code == 200, login.text
            yield _Runtime(
                client,
                proof_key,
                login.json()["loopback_token"],
                login.json()["proof_nonce"],
                production,
                ports,
                engine,
                household_id,
                auth.sessions,
                auth,
                reads,
                boundary,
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
                        f"owner Privacy HTTP fixture cleanup raised {type(error).__name__}: {error}"
                    )
            else:
                first, *rest = cleanup_errors
                for error in rest:
                    first.add_note(
                        "additional owner Privacy HTTP fixture cleanup raised "
                        f"{type(error).__name__}: {error}"
                    )
                raise first


async def _signed_get(
    client: httpx.AsyncClient,
    proof_key: ec.EllipticCurvePrivateKey,
    token: str,
    nonce: str,
) -> httpx.Response:
    return await client.get(
        _PATH,
        headers={
            "Authorization": f"Tuntun {token}",
            "DPoP": _proof(
                proof_key,
                method="GET",
                url=support._HTTP_ORIGIN + _PATH,
                body=b"",
                token=token,
                nonce=nonce,
                jti=str(uuid4()),
            ),
        },
    )


async def test_authenticated_initial_closed_privacy_uses_installed_production_source(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
) -> None:
    async with _runtime(migrated_database, tmp_path, catalog) as runtime:
        source = runtime.production.owner_privacy_read_sources(
            runtime.production.owner_reachy_access_read_sources(
                OwnerApiBoundaryConfig(
                    access_mode="loopback",
                    allowed_host="127.0.0.1:8787",
                    allowed_origin=support._HTTP_ORIGIN,
                )
            ).boundary
        )
        observed_at = source.snapshot().observed_at
        response = await runtime.signed()

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["state"] == "degraded_local_blocked"
    assert payload["local_authority_closed"] is True
    assert payload["edge_acknowledged"] is False
    assert payload["missing_acknowledgements"] == [
        "reachy",
        "stt",
        "llm",
        "tts",
        "outputs",
        "graph",
        "ephemeral",
        "identity_buffers",
        "admin_cache",
    ]
    assert len(payload["privacy_effects"]) == 7
    assert payload["privacy_effects"][0]["reason_code"] == ("privacy_initial_closed_ack_incomplete")
    assert observed_at is not None
    assert payload["updated_at"] == observed_at.isoformat().replace("+00:00", "Z")


async def test_startup_recovery_retains_initial_origin_after_all_nine_acknowledge(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
) -> None:
    async with _runtime(migrated_database, tmp_path, catalog) as runtime:
        privacy = runtime.production.privacy_post_response
        assert privacy is not None
        await privacy.worker.recover_before_ready()
        response = await runtime.signed()

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["state"] == "active"
    assert payload["edge_acknowledged"] is True
    assert payload["missing_acknowledgements"] == []
    assert payload["privacy_effects"][0]["state"] == "acknowledged"
    assert payload["privacy_effects"][0]["reason_code"] == ("privacy_initial_closed_acknowledged")


async def test_edge_keyword_activation_projects_actor_neutral_activation_origin(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
) -> None:
    async with _runtime(migrated_database, tmp_path, catalog) as runtime:
        privacy = runtime.production.privacy_post_response
        assert privacy is not None
        privacy.authority.reopen_after_verified_owner(
            privacy.authority.observe_closed_for_verified_owner()
        )
        receipt = await privacy.supervisor.activate(
            PrivacyActivation(source="edge_keyword", turn_id=UUID(int=404))
        )
        await privacy.finish_registry.wait_finished(receipt.receipt_id)
        response = await runtime.signed()

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["state"] == "active"
    assert payload["privacy_effects"][0]["reason_code"] == ("privacy_activation_close_acknowledged")
    assert "owner" not in json.dumps(payload).lower()
    assert "edge_keyword" not in json.dumps(payload)


async def test_partial_activation_exposes_canonical_missing_acknowledgement(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _runtime(migrated_database, tmp_path, catalog) as runtime:
        privacy = runtime.production.privacy_post_response
        assert privacy is not None
        privacy.authority.reopen_after_verified_owner(
            privacy.authority.observe_closed_for_verified_owner()
        )

        async def unavailable(_request: Any) -> Any:
            raise RuntimeError("private synthetic llm failure")

        monkeypatch.setattr(
            runtime.ports["llm"],
            "acknowledge_privacy_component",
            unavailable,
        )
        receipt = await privacy.supervisor.activate(
            PrivacyActivation(source="owner_console", turn_id=UUID(int=405))
        )
        await privacy.finish_registry.wait_finished(receipt.receipt_id)
        response = await runtime.signed()

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["state"] == "degraded_local_blocked"
    assert payload["missing_acknowledgements"] == ["llm"]
    assert payload["edge_acknowledged"] is True
    assert payload["privacy_effects"][0]["reason_code"] == (
        "privacy_activation_close_ack_incomplete"
    )
    assert "private synthetic" not in response.text


async def test_verified_reopen_projects_inactive_with_empty_registry(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
) -> None:
    async with _runtime(migrated_database, tmp_path, catalog) as runtime:
        privacy = runtime.production.privacy_post_response
        assert privacy is not None
        privacy.authority.reopen_after_verified_owner(
            privacy.authority.observe_closed_for_verified_owner()
        )
        response = await runtime.signed()

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["state"] == "inactive"
    assert payload["local_authority_closed"] is False
    assert payload["edge_acknowledged"] is False
    assert payload["missing_acknowledgements"] == []
    assert payload["privacy_effects"] == []


async def test_disabled_privacy_source_is_unavailable(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
) -> None:
    async with _runtime(migrated_database, tmp_path, catalog, enabled=False) as runtime:
        response = await runtime.signed()

    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}


async def test_enabled_observation_snapshot_failure_is_unavailable(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _runtime(migrated_database, tmp_path, catalog) as runtime:
        privacy = runtime.production.privacy_post_response
        assert privacy is not None

        def unavailable() -> Any:
            raise RuntimeError("private synthetic observation failure")

        monkeypatch.setattr(privacy.authority.observations, "snapshot", unavailable)
        response = await runtime.signed()

    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
    assert "private synthetic" not in response.text


async def test_owner_revoked_before_ordinary_auth_returns_unauthorized(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
) -> None:
    async with _runtime(migrated_database, tmp_path, catalog) as runtime:
        with runtime.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
                (str(runtime.household_id),),
            )
        response = await runtime.signed()

    assert response.status_code == 401


@dataclass
class _ReadStages:
    prepared: bool = False
    reader_uows: list[AsyncUnitOfWork] = field(default_factory=list)
    reader_syncs: list[UnitOfWork] = field(default_factory=list)
    authorization_errors: list[BaseException] = field(default_factory=list)
    reader_commits: list[AsyncUnitOfWork] = field(default_factory=list)
    reader_rollbacks: list[AsyncUnitOfWork] = field(default_factory=list)
    finalize_calls: int = 0
    events: list[str] = field(default_factory=list)

    @property
    def final_uow(self) -> AsyncUnitOfWork | None:
        return self.reader_uows[1] if len(self.reader_uows) == 2 else None

    def require_closed_readers(self) -> None:
        assert len(self.reader_uows) == 2
        assert self.reader_uows[0] is not self.reader_uows[1]
        assert self.reader_commits == []
        assert all(sync.closed and not sync.active for sync in self.reader_syncs)
        assert all(uow._sync is None for uow in self.reader_uows)


@asynccontextmanager
async def _observed_client(
    runtime: _Runtime, monkeypatch: pytest.MonkeyPatch, stages: _ReadStages
) -> AsyncIterator[httpx.AsyncClient]:
    """Observe real auth/reader calls without replacing their decisions."""
    real_reader = runtime.reads.privacy_reader
    real_combined = ProductionOwnerPasskeyAuthService.require_sole_current_owner_in_uow
    real_commit = AsyncUnitOfWork.commit
    real_rollback = AsyncUnitOfWork.rollback

    async def combined(self: Any, uow: AsyncUnitOfWork, context: Any, now: Any) -> Any:
        assert self is runtime.auth_service
        stages.reader_uows.append(uow)
        assert uow._sync is not None
        stages.reader_syncs.append(uow._sync)
        stages.events.append(f"reader_auth_{len(stages.reader_uows)}")
        try:
            return await real_combined(self, uow, context, now)
        except BaseException as error:
            stages.authorization_errors.append(error)
            raise

    async def commit(self: AsyncUnitOfWork) -> None:
        if self in stages.reader_uows:
            stages.reader_commits.append(self)
        await real_commit(self)

    async def rollback(self: AsyncUnitOfWork) -> None:
        if self in stages.reader_uows:
            stages.reader_rollbacks.append(self)
        await real_rollback(self)

    async def observed(context: Any) -> OwnerPrivacyReadResult:
        pending = await real_reader(context)
        stages.prepared = True
        stages.events.append("prepared")

        def finalize() -> Any:
            stages.finalize_calls += 1
            stages.require_closed_readers()
            assert runtime.auth_service._uow_factory._active_owner is None
            assert not runtime.auth_service._uow_factory._transaction_lock.locked()
            stages.events.append("finalize")
            return pending.finalize()

        return OwnerPrivacyReadResult(revalidate=pending.revalidate, finalize=finalize)

    monkeypatch.setattr(
        ProductionOwnerPasskeyAuthService, "require_sole_current_owner_in_uow", combined
    )
    monkeypatch.setattr(AsyncUnitOfWork, "commit", commit)
    monkeypatch.setattr(AsyncUnitOfWork, "rollback", rollback)
    app = create_owner_app(
        OwnerAppDependencies(
            boundary=runtime.boundary,
            auth=runtime.auth,
            reads=replace(runtime.reads, privacy_reader=observed),
        )
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, client=("127.0.0.1", 47001)),
        base_url=support._HTTP_ORIGIN,
        headers={"Origin": support._HTTP_ORIGIN},
    ) as client:
        yield client


def _insert_second_owner(runtime: _Runtime) -> None:
    second_household, second_owner = UUID(int=9501), UUID(int=9502)
    now_text = utc_storage(runtime.production.core.clock.now())
    with runtime.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households "
            "(id,display_label_ciphertext,timezone,created_at) VALUES (?,?,?,?)",
            (str(second_household), b"second-owner-household", "Asia/Singapore", now_text),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,"
            "current_consent_receipt_ids,active,authority_generation,version,"
            "next_reenrollment_reminder_at,created_at,updated_at,revoked_at) "
            "VALUES (?,?,NULL,0,'owner',?,NULL,?,1,1,1,NULL,?,?,NULL)",
            (str(second_owner), str(second_household), b"second-owner", b"[]", now_text, now_text),
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(second_household), str(second_owner), now_text),
        )


@pytest.mark.parametrize("change", ("owner_generation", "second_eligible_owner"))
async def test_owner_change_after_terminal_ordinary_auth_is_rejected_by_final_reader(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
    monkeypatch: pytest.MonkeyPatch,
    change: str,
) -> None:
    async with _runtime(migrated_database, tmp_path, catalog) as runtime:
        stages = _ReadStages()
        original = ProductionOwnerPasskeyAuthService.require_current_loopback_principal
        ordinary_calls = 0

        async def checked(self: Any, principal: Any) -> Any:
            nonlocal ordinary_calls
            current = await original(self, principal)
            ordinary_calls += 1
            if stages.prepared:
                assert ordinary_calls == 2
                assert len(stages.reader_uows) == 1
                assert stages.final_uow is None
                assert stages.reader_syncs[0].closed
                assert self._uow_factory._active_owner is None
                stages.events.append("terminal_ordinary_auth")
                # Separate synthetic connection commits only after successful terminal
                # ordinary auth has fully exited, before final reader entry.
                if change == "owner_generation":
                    with runtime.engine.begin() as connection:
                        connection.exec_driver_sql(
                            "UPDATE current_owner_authority SET owner_generation=2 "
                            "WHERE household_id=?",
                            (str(runtime.household_id),),
                        )
                else:
                    _insert_second_owner(runtime)
                stages.events.append("external_commit")
            else:
                assert ordinary_calls == 1
                assert stages.reader_uows == []
            return current

        monkeypatch.setattr(
            ProductionOwnerPasskeyAuthService, "require_current_loopback_principal", checked
        )
        async with _observed_client(runtime, monkeypatch, stages) as client:
            response = await _signed_get(client, runtime.proof_key, runtime.token, runtime.nonce)

        assert ordinary_calls == 2
        assert stages.events == [
            "reader_auth_1",
            "prepared",
            "terminal_ordinary_auth",
            "external_commit",
            "reader_auth_2",
        ]
        assert len(stages.authorization_errors) == 1
        assert type(stages.authorization_errors[0]) is PermissionError
        assert stages.finalize_calls == 0
        stages.require_closed_readers()
        assert stages.reader_rollbacks == [stages.reader_uows[0]]
        assert runtime.auth_service._uow_factory._active_owner is None

    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}


@dataclass
class _FinalWorkerExit:
    entered: asyncio.Event = field(default_factory=asyncio.Event)
    release: threading.Event = field(default_factory=threading.Event)
    completed: bool = False

    def install(self, monkeypatch: pytest.MonkeyPatch, stages: _ReadStages) -> None:
        loop = asyncio.get_running_loop()
        original = UnitOfWork.__exit__

        def worker_exit(sync: UnitOfWork, *args: Any) -> Any:
            if stages.final_uow is None or sync is not stages.reader_syncs[1]:
                return original(sync, *args)
            # Rollback already completed but the real worker cleanup still owns SQL
            # and the factory. Gate this exact sync object, not an engine-wide exit.
            try:
                assert not sync.active and not sync.closed
                loop.call_soon_threadsafe(self.entered.set)
                assert self.release.wait(5), "final worker exit gate not released"
            finally:
                result = original(sync, *args)
                self.completed = True
            return result

        monkeypatch.setattr(UnitOfWork, "__exit__", worker_exit)


@pytest.mark.parametrize("change", ("native_version", "observation_revision", "graph_identity"))
async def test_source_change_during_actual_final_worker_exit_is_unavailable(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
    monkeypatch: pytest.MonkeyPatch,
    change: str,
) -> None:
    async with _runtime(migrated_database, tmp_path, catalog) as runtime:
        privacy = runtime.production.privacy_post_response
        assert privacy is not None
        stages, gate = _ReadStages(), _FinalWorkerExit()
        task: asyncio.Task[httpx.Response] | None = None
        async with _observed_client(runtime, monkeypatch, stages) as client:
            gate.install(monkeypatch, stages)
            try:
                task = asyncio.create_task(
                    _signed_get(client, runtime.proof_key, runtime.token, runtime.nonce)
                )
                await asyncio.wait_for(gate.entered.wait(), 3)
                assert stages.prepared and len(stages.reader_uows) == 2
                assert stages.authorization_errors == []
                assert stages.reader_rollbacks == stages.reader_uows
                assert not task.done()
                assert runtime.auth_service._uow_factory._active_owner is task
                before = privacy.authority.state_snapshot()
                if change == "native_version":
                    privacy.authority.reopen_after_verified_owner(
                        privacy.authority.observe_closed_for_verified_owner()
                    )
                    privacy.authority.close_and_capture()
                    assert privacy.authority.state_snapshot() != before
                elif change == "observation_revision":
                    store = privacy.authority.observations
                    assert store is not None
                    snapshot = store.snapshot()
                    store.record_authority("initial_closed", before)
                    assert privacy.authority.state_snapshot() == before
                    assert store.snapshot().revision > snapshot.revision
                else:
                    monkeypatch.setattr(privacy.supervisor, "_components", object())
                gate.release.set()
                response = await task
                assert gate.completed
                assert stages.finalize_calls == 0
                stages.require_closed_readers()
                assert runtime.auth_service._uow_factory._active_owner is None
            finally:
                gate.release.set()
                if task is not None:
                    if not task.done():
                        task.cancel()
                    await asyncio.gather(task, return_exceptions=True)

    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}


async def test_finalization_follows_final_cleanup_before_queued_factory_contender(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _runtime(migrated_database, tmp_path, catalog) as runtime:
        stages, gate = _ReadStages(), _FinalWorkerExit()
        factory = runtime.auth_service._uow_factory
        contender_attempted = asyncio.Event()
        request_task: asyncio.Task[httpx.Response] | None = None
        contender_task: asyncio.Task[None] | None = None
        original_exit = AsyncUnitOfWork.__aexit__

        async def watched_exit(self: AsyncUnitOfWork, *args: Any) -> bool:
            result = await original_exit(self, *args)
            if self is stages.final_uow:
                assert gate.completed
                assert self._sync is None
                assert factory._active_owner is None
                assert stages.reader_syncs[1].closed
                stages.events.append("cleanup_complete")
            return result

        async def contend() -> None:
            # Event.set does not yield: this coroutine reaches the locked factory
            # acquisition before its observer can resume from Event.wait.
            assert factory._transaction_lock.locked()
            assert factory._active_owner is request_task
            contender_attempted.set()
            async with factory() as uow:
                stages.events.append("contender_resumed")
                await uow.rollback()

        async with _observed_client(runtime, monkeypatch, stages) as client:
            gate.install(monkeypatch, stages)
            monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", watched_exit)
            try:
                request_task = asyncio.create_task(
                    _signed_get(client, runtime.proof_key, runtime.token, runtime.nonce)
                )
                await asyncio.wait_for(gate.entered.wait(), 3)
                assert stages.final_uow is not None
                assert stages.reader_rollbacks == stages.reader_uows
                contender_task = asyncio.create_task(contend())
                await asyncio.wait_for(contender_attempted.wait(), 3)
                assert not contender_task.done()
                assert factory._active_owner is request_task
                assert factory._transaction_lock.locked()
                stages.events.append("contender_queued")
                gate.release.set()
                response = await request_task
                await contender_task
                assert stages.authorization_errors == []
                assert stages.finalize_calls == 1
                stages.require_closed_readers()
            finally:
                gate.release.set()
                owned = [task for task in (request_task, contender_task) if task is not None]
                for task in owned:
                    if not task.done():
                        task.cancel()
                await asyncio.gather(*owned, return_exceptions=True)

    assert response.status_code == 200, response.text
    assert stages.events == [
        "reader_auth_1",
        "prepared",
        "reader_auth_2",
        "contender_queued",
        "cleanup_complete",
        "finalize",
        "contender_resumed",
    ]


async def test_enabled_observation_construction_failure_is_unavailable(
    migrated_database: Any,
    tmp_path: Any,
    catalog: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    constructions = 0

    def construction_fault(self: Any, *args: Any, **kwargs: Any) -> None:
        nonlocal constructions
        constructions += 1
        raise RuntimeError("private synthetic observer construction failure")

    monkeypatch.setattr(PrivacyObservationStore, "__init__", construction_fault)
    async with _runtime(migrated_database, tmp_path, catalog) as runtime:
        privacy = runtime.production.privacy_post_response
        assert privacy is not None
        assert constructions == 1
        assert privacy.authority.is_closed
        assert privacy.authority.observations is None
        assert privacy.worker._observation_store is None
        assert privacy.supervisor._observation_store is None
        assert privacy.component_reconciler._observations is None
        source = runtime.production.owner_privacy_read_sources(runtime.boundary)
        source.require_binding(
            factory=runtime.production.core.sqlcipher_uow_factory,
            clock=runtime.production.core.clock,
            boundary=runtime.boundary,
        )
        assert source.privacy_authority is privacy.authority
        response = await runtime.signed()
        assert constructions == 1
        assert privacy.authority.is_closed
        assert privacy.authority.observations is None

    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
    assert "private synthetic" not in response.text
