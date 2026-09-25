from __future__ import annotations

import asyncio
import base64
import builtins
import importlib
import json
import socket
import sys
import urllib.request
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.adapters.local_audio.player import FixedPromptPlayer
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.owner_approval_history import ApprovalHistoryVerificationKeys
from tuntun_core.api.middleware import OwnerApiBoundaryConfig
from tuntun_core.api.operational_dtos import OFFLINE_PROMPT_TEST_REGISTRY
from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
from tuntun_core.api.owner_offline_read import OwnerOfflineReadResult
from tuntun_core.bootstrap.owner_read_views import build_owner_read_ports
from tuntun_core.offline import local_asr
from tuntun_core.offline.local_asr import LocalAsrRecognizer, VoskZipLocalAsrDecoder
from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle
from tuntun_core.services.auth.owner_passkeys import (
    ProductionOwnerPasskeyAuthService,
    build_production_owner_auth_ports,
)
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.models.registry import ModelRegistry

from tests.identity_support import task1_test_identity_keys
from tests.integration.privacy.test_runtime_observation_composition import _build_container
from tests.integration.storage import test_owner_profile_mutations as support
from tests.integration.storage import test_production_owner_passkeys as passkeys
from tests.security.test_loopback_dpop import _proof

pytestmark = pytest.mark.asyncio
pytest_plugins = ("tests.integration.storage.conftest", "tests.fixtures.budget")
_PATH = "/api/v1/offline"
_WAIT_SECONDS = 2.0


class _Clock:
    def __init__(self) -> None:
        self.current = support.Clock().now()
        self.tick = 0.0

    def now(self) -> datetime:
        return self.current

    def monotonic(self) -> float:
        return self.tick


@dataclass
class _Runtime:
    client: httpx.AsyncClient
    proof_key: ec.EllipticCurvePrivateKey
    token: str
    nonce: str
    engine: Any
    household: UUID
    clock: _Clock
    lifecycle: OfflineAsrStatusLifecycle
    privacy: Any | None
    evidence: dict[str, int]
    production: Any
    factory: AsyncUnitOfWorkFactory

    async def signed(self) -> httpx.Response:
        response = await self.client.get(
            _PATH,
            headers={
                "Authorization": f"Tuntun {self.token}",
                "DPoP": _proof(
                    self.proof_key,
                    method="GET",
                    url=support._HTTP_ORIGIN + _PATH,
                    body=b"",
                    token=self.token,
                    nonce=self.nonce,
                    jti=str(uuid4()),
                ),
            },
        )
        self.nonce = response.headers.get("dpop-nonce", self.nonce)
        assert response.headers["cache-control"] == "no-store"
        return response

    def revoke_owner(self) -> None:
        with self.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
                (str(self.household),),
            )


@asynccontextmanager
async def _runtime(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Any,
    catalog: Any,
    *,
    privacy_closed: bool | None = False,
) -> AsyncIterator[_Runtime]:
    engine = migrated_database.engine
    passkey = ec.generate_private_key(ec.SECP256R1())
    household, owner = passkeys._seed_owner_and_passkey(engine, passkey)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE webauthn_credentials SET rp_id=?,origin=?",
            (support._HTTP_RP_ID, support._HTTP_ORIGIN),
        )
    keys, clock = task1_test_identity_keys(), _Clock()
    factory = AsyncUnitOfWorkFactory(engine)
    production = None
    lifecycle = None
    try:
        production, _ports = _build_container(
            tmp_path,
            factory,
            clock,
            catalog,
            BudgetEvidenceService(bytes(range(32)), "synthetic-budget", clock),
            enabled=privacy_closed is not None,
        )
        lifecycle = production.offline_asr_lifecycle
        evidence = {"inspections": 0, "captured": 0, "finalized": 0, "terminal": 0}

        def inspect(_recognizer: LocalAsrRecognizer) -> bool:
            with pytest.raises(RuntimeError):
                asyncio.get_running_loop()
            evidence["inspections"] += 1
            return True

        def no_audio_or_models(*args: Any, **kwargs: Any) -> Any:
            raise AssertionError("synthetic HTTP readiness must not use audio or model assets")

        monkeypatch.setattr(LocalAsrRecognizer, "inspect_readiness", inspect)
        lifecycle.bind(
            LocalAsrRecognizer(
                SimpleNamespace(require_activated=no_audio_or_models), no_audio_or_models
            )
        )
        await lifecycle.start()
        async with asyncio.timeout(_WAIT_SECONDS):
            while lifecycle.snapshot().state != "ready":
                await asyncio.sleep(0)
        identity = production.task1_identity
        actions = production.action_memory
        assert identity is not None
        assert actions is not None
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
        privacy_runtime = production.privacy_post_response
        privacy = None if privacy_runtime is None else privacy_runtime.authority
        if privacy_closed is False and privacy is not None:
            privacy.reopen_after_verified_owner(privacy.observe_closed_for_verified_owner())
        boundary = OwnerApiBoundaryConfig(
            access_mode="loopback",
            allowed_host="127.0.0.1:8787",
            allowed_origin=support._HTTP_ORIGIN,
        )
        reachy = production.owner_reachy_access_read_sources(boundary)
        offline = production.owner_offline_read_sources(boundary)
        reads = build_owner_read_ports(
            household_id=household,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            auth=auth,
            memory_queries=actions.memory_queries,
            action_proposals=actions.action_proposals,
            consents=actions.child_memory_consents,
            provider_budget_read_sources=production.require_owner_provider_budget_read_sources(),
            reachy_access_read_sources=reachy,
            offline_read_sources=offline,
            privacy_read_sources=production.owner_privacy_read_sources(boundary),
            approval_history_keys=ApprovalHistoryVerificationKeys(keys.action_parameters),
        )
        real_reader = reads.offline_capability_reader

        async def observed_reader(context: Any) -> OwnerOfflineReadResult:
            pending = await real_reader(context)
            evidence["captured"] += 1

            def finalize() -> Any:
                evidence["finalized"] += 1
                return pending.finalize()

            return OwnerOfflineReadResult(finalize=finalize)

        app = create_owner_app(
            OwnerAppDependencies(
                boundary=reachy.boundary,
                auth=auth,
                reads=replace(reads, offline_capability_reader=observed_reader),
            )
        )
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
            yield _Runtime(
                client,
                proof_key,
                login.json()["loopback_token"],
                login.json()["proof_nonce"],
                engine,
                household,
                clock,
                lifecycle,
                privacy,
                evidence,
                production,
                factory,
            )
    finally:
        primary = sys.exception()
        cleanup_errors: list[BaseException] = []
        if lifecycle is not None:
            try:
                await asyncio.wait_for(lifecycle.stop(), timeout=_WAIT_SECONDS)
            except BaseException as error:
                cleanup_errors.append(error)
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
                        f"owner offline HTTP fixture cleanup raised {type(error).__name__}: {error}"
                    )
            else:
                first, *rest = cleanup_errors
                for error in rest:
                    first.add_note(
                        "additional owner offline HTTP fixture cleanup raised "
                        f"{type(error).__name__}: {error}"
                    )
                raise first


def _terminal_auth_hook(
    runtime: _Runtime,
    monkeypatch: pytest.MonkeyPatch,
    effect: Callable[[], Awaitable[None]],
    *,
    before_authorize: bool = False,
) -> None:
    original = ProductionOwnerPasskeyAuthService.require_current_loopback_principal

    async def checked(self: Any, principal: Any) -> Any:
        terminal = runtime.evidence["captured"] > runtime.evidence["terminal"]
        if terminal and before_authorize:
            await effect()
        current = await original(self, principal)
        if terminal:
            runtime.evidence["terminal"] += 1
            if not before_authorize:
                await effect()
        return current

    monkeypatch.setattr(
        ProductionOwnerPasskeyAuthService, "require_current_loopback_principal", checked
    )


@pytest.mark.parametrize("privacy_closed", (False, True, None))
async def test_real_authenticated_offline_projection_and_stable_source_time(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Any,
    catalog: Any,
    privacy_closed: bool | None,
) -> None:
    async with _runtime(
        migrated_database,
        monkeypatch,
        tmp_path,
        catalog,
        privacy_closed=privacy_closed,
    ) as runtime:
        anonymous = await runtime.client.get(_PATH)
        assert anonymous.status_code == 401
        assert runtime.evidence["captured"] == runtime.evidence["finalized"] == 0
        first = await runtime.signed()
        assert first.status_code == 200, first.text
        body = first.json()
        assert set(body) == {
            "state",
            "initialization_state",
            "offline_asr_available",
            "privacy_closed",
            "asr_observed_at",
            "observed_at",
            "prompt_catalog_version",
            "prompt_tests",
        }
        assert body["initialization_state"] == "ready"
        assert body["privacy_closed"] is privacy_closed
        assert body["offline_asr_available"] is (privacy_closed is not None)
        assert body["state"] == (
            "unavailable"
            if privacy_closed is None
            else "privacy_blocked"
            if privacy_closed
            else "ready"
        )
        assert body["prompt_catalog_version"] == "guest-1"
        assert body["prompt_tests"] == [
            prompt.model_dump(mode="json") for prompt in OFFLINE_PROMPT_TEST_REGISTRY
        ]
        runtime.clock.current += timedelta(seconds=1)
        runtime.clock.tick += 1.0
        second = await runtime.signed()
        assert second.status_code == 200, second.text
        assert second.json()["asr_observed_at"] == body["asr_observed_at"]
        assert second.json()["observed_at"] > body["observed_at"]
        assert runtime.evidence["inspections"] == 1
        assert runtime.evidence["captured"] == runtime.evidence["finalized"] == 2
        runtime.revoke_owner()
        assert (await runtime.signed()).status_code == 401
        assert runtime.evidence["captured"] == 2


@pytest.mark.parametrize("change", ("rebind", "expire", "stop", "privacy_word", "privacy_epoch"))
async def test_terminal_owner_await_rejects_changed_source_or_privacy_without_partial_data(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Any,
    catalog: Any,
    change: str,
) -> None:
    async with _runtime(migrated_database, monkeypatch, tmp_path, catalog) as runtime:

        async def effect() -> None:
            assert runtime.evidence["captured"] == 1
            assert runtime.evidence["finalized"] == 0
            if change == "rebind":
                runtime.lifecycle.bind(object())
            elif change == "expire":
                runtime.clock.tick += 301.0
            elif change == "stop":
                await runtime.lifecycle.stop()
            elif change == "privacy_word":
                assert runtime.privacy is not None
                runtime.privacy.close_and_capture()
                runtime.privacy.reopen_after_verified_owner(
                    runtime.privacy.observe_closed_for_verified_owner()
                )
                assert runtime.privacy.is_closed is False
            else:
                assert runtime.privacy is not None
                runtime.privacy._process_epoch = uuid4()

        _terminal_auth_hook(runtime, monkeypatch, effect)
        response = await runtime.signed()
        assert response.status_code == 503, response.text
        assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
        assert runtime.evidence["terminal"] == runtime.evidence["finalized"] == 1
        assert runtime.evidence["inspections"] == 1


async def test_owner_revoked_during_terminal_authorization_never_finalizes(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Any,
    catalog: Any,
) -> None:
    async with _runtime(migrated_database, monkeypatch, tmp_path, catalog) as runtime:

        async def revoke() -> None:
            runtime.revoke_owner()

        _terminal_auth_hook(runtime, monkeypatch, revoke, before_authorize=True)
        response = await runtime.signed()
        assert response.status_code == 401, response.text
        assert runtime.evidence["captured"] == 1
        assert runtime.evidence["finalized"] == 0


async def test_http_cancellation_during_terminal_authorization_propagates_without_finalizing(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Any,
    catalog: Any,
) -> None:
    async with _runtime(migrated_database, monkeypatch, tmp_path, catalog) as runtime:
        entered, release = asyncio.Event(), asyncio.Event()

        async def hold() -> None:
            entered.set()
            await release.wait()

        _terminal_auth_hook(runtime, monkeypatch, hold)
        request = asyncio.create_task(runtime.signed())
        try:
            await asyncio.wait_for(entered.wait(), timeout=_WAIT_SECONDS)
            request.cancel()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(request, timeout=_WAIT_SECONDS)
            assert runtime.evidence["captured"] == 1
            assert runtime.evidence["finalized"] == 0
        finally:
            release.set()
            if not request.done():
                request.cancel()
            await asyncio.wait_for(
                asyncio.gather(request, return_exceptions=True), timeout=_WAIT_SECONDS
            )


async def test_get_never_initializes_recognizes_plays_downloads_or_starts_listeners(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Any,
    catalog: Any,
) -> None:
    async with _runtime(migrated_database, monkeypatch, tmp_path, catalog) as runtime:
        effects: list[str] = []

        def forbidden(*args: Any, **kwargs: Any) -> Any:
            effects.append("forbidden GET effect")
            raise AssertionError("GET must be observation-only")

        original_import = importlib.import_module
        original_builtin_import = builtins.__import__

        def guarded_import(name: str, *args: Any, **kwargs: Any) -> Any:
            if name == "vosk":
                return forbidden()
            return original_import(name, *args, **kwargs)

        def guarded_builtin_import(name: str, *args: Any, **kwargs: Any) -> Any:
            if name == "vosk" or name.startswith("vosk."):
                return forbidden()
            return original_builtin_import(name, *args, **kwargs)

        for target, name in (
            (ModelRegistry, "activate"),
            (ModelRegistry, "require_activated"),
            (LocalAsrRecognizer, "inspect_readiness"),
            (LocalAsrRecognizer, "recognize"),
            (VoskZipLocalAsrDecoder, "__call__"),
            (VoskZipLocalAsrDecoder, "verify_initialization"),
            (local_asr, "_load_vosk_runtime"),
            (local_asr, "_extract_vosk_archive"),
            (OfflineAsrStatusLifecycle, "start"),
            (OfflineAsrStatusLifecycle, "_run"),
            (FixedPromptPlayer, "play"),
            (urllib.request, "urlopen"),
            (socket.socket, "connect"),
            (socket.socket, "connect_ex"),
            (socket.socket, "bind"),
            (socket.socket, "listen"),
        ):
            monkeypatch.setattr(target, name, forbidden)
        monkeypatch.setattr(importlib, "import_module", guarded_import)
        monkeypatch.setattr(builtins, "__import__", guarded_builtin_import)
        source_token = runtime.lifecycle.snapshot()
        owned_task = runtime.lifecycle._task
        response = await runtime.signed()
        assert response.status_code == 200, response.text
        assert response.json()["initialization_state"] == "ready"
        assert effects == []
        assert runtime.evidence["inspections"] == 1
        assert runtime.lifecycle.snapshot() is source_token
        assert runtime.lifecycle._task is owned_task
        assert runtime.lifecycle._probe_future is None


async def test_runtime_cleanup_attempts_every_owned_resource_after_failures(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Any,
    catalog: Any,
) -> None:
    events: list[str] = []
    original_stop = OfflineAsrStatusLifecycle.stop
    original_close = AsyncUnitOfWorkFactory.aclose

    with pytest.raises(RuntimeError, match="synthetic lifecycle cleanup failure") as caught:
        async with _runtime(migrated_database, monkeypatch, tmp_path, catalog) as runtime:
            lease_type = type(runtime.production.core_process_lease)
            original_release = lease_type.release_after_shutdown

            async def failing_stop(self: OfflineAsrStatusLifecycle) -> None:
                events.append("lifecycle_stop")
                await original_stop(self)
                raise RuntimeError("synthetic lifecycle cleanup failure")

            def failing_release(self: Any) -> None:
                events.append("lease_release")
                original_release(self)
                raise RuntimeError("synthetic lease cleanup failure")

            async def failing_close(self: AsyncUnitOfWorkFactory) -> None:
                events.append("factory_close")
                await original_close(self)
                raise RuntimeError("synthetic factory cleanup failure")

            monkeypatch.setattr(OfflineAsrStatusLifecycle, "stop", failing_stop)
            monkeypatch.setattr(lease_type, "release_after_shutdown", failing_release)
            monkeypatch.setattr(AsyncUnitOfWorkFactory, "aclose", failing_close)

    assert events == ["lifecycle_stop", "lease_release", "factory_close"]
    notes = tuple(getattr(caught.value, "__notes__", ()))
    assert any("synthetic lease cleanup failure" in note for note in notes)
    assert any("synthetic factory cleanup failure" in note for note in notes)
