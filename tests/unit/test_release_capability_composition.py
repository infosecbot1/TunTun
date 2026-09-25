from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn, cast

import pytest
from sqlalchemy.engine import Engine
from tuntun_core.adapters.keychain.provider import InMemorySecretProvider
from tuntun_core.adapters.sqlcipher import engine as engine_module
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.bootstrap import action_memory
from tuntun_core.bootstrap import container as container_module
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.identity.consent import ConsentReadService
from tuntun_core.services.identity.runtime import HmacReceiptSigner, Task1IdentityKeyBundle

from scripts import release_ceremony_composition as composition_module
from tests.identity_support import task1_test_identity_keys

_BASE_FACADES = (
    (
        "profiles",
        "consent_receipts",
        "enrollments",
        "biometric_templates",
        "guest_disclosure_challenges",
        "guest_session_consents",
        "sessions",
        "event_receipts",
        "subject_revocation_outbox",
        "subject_revocation_effects",
    ),
    (
        "admin_sessions",
        "prepared_mutations",
        "lan_admin_sessions",
        "webauthn_challenges",
        "webauthn_credentials",
    ),
)


class _UnopenedFactory:
    def __init__(
        self,
        events: list[str],
        registration_error: RuntimeError | None,
    ) -> None:
        self.events = events
        self.registration_error = registration_error
        self.registrations: list[dict[str, object]] = []
        self.original_calls = 0
        self._closed = False

    def __call__(self) -> NoReturn:
        self.original_calls += 1
        raise AssertionError("release construction allocated an original")

    def register_repository_facades(self, facades: Mapping[str, object]) -> None:
        assert not self._closed
        if self.registration_error is not None and tuple(facades) == ("action_receipts",):
            raise self.registration_error
        self.registrations.append(dict(facades))

    async def aclose(self) -> None:
        assert not self._closed
        self.events.append("factory")
        self._closed = True


class _UnopenedEngine:
    def __init__(self, factory: _UnopenedFactory, events: list[str]) -> None:
        self.factory = factory
        self.events = events

    def connect(self) -> NoReturn:
        raise AssertionError("release construction opened a connection")

    def begin(self) -> NoReturn:
        raise AssertionError("release construction opened a transaction")

    def raw_connection(self) -> NoReturn:
        raise AssertionError("release construction opened a raw connection")

    def dispose(self) -> None:
        assert self.factory._closed
        self.events.append("engine")


@dataclass
class _Harness:
    composition: composition_module.ReleaseCeremonyComposition
    engine: _UnopenedEngine
    factory: _UnopenedFactory
    keys: Task1IdentityKeyBundle
    events: list[str]
    engine_requests: list[str]
    factory_requests: list[tuple[object, Task1IdentityKeyBundle]]


def _harness(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    database_kind: str,
    registration_error: RuntimeError | None = None,
) -> _Harness:
    database_path = tmp_path / "unopened.db"
    database_path.touch()
    keys = task1_test_identity_keys()
    provider = InMemorySecretProvider()
    for service, material in (
        ("tuntun.identity.profile", keys.profile),
        ("tuntun.identity.receipts", keys.receipt),
        ("tuntun.identity.action-parameters", keys.action_parameters),
        ("tuntun.identity.audit-chain", keys.audit_chain),
        ("tuntun.identity.audit-payload", keys.audit_payload),
    ):
        provider.set(service, "root-v1", material.root_key)
        provider.set(service, "key-id-v1", material.key_id.encode("ascii"))
    database_key = bytes(range(32))
    provider.set("tuntun.database", "root-v1", database_key)
    monkeypatch.setattr(composition_module, "_load_secret_provider", lambda *_args: provider)

    events: list[str] = []
    factory = _UnopenedFactory(events, registration_error)
    engine = _UnopenedEngine(factory, events)
    engine_requests: list[str] = []
    factory_requests: list[tuple[object, Task1IdentityKeyBundle]] = []
    build_factory = composition_module.build_task1_sqlcipher_uow_factory

    def acquire_sqlite(url: str, *, future: bool) -> Engine:
        assert database_kind == "sqlite"
        assert url == f"sqlite+pysqlite:///{database_path}"
        assert future is True
        engine_requests.append("sqlite")
        return cast(Engine, engine)

    def acquire_sqlcipher(path: Path, key: bytes) -> Engine:
        assert database_kind == "sqlcipher"
        assert path == database_path
        assert key == database_key
        engine_requests.append("sqlcipher")
        return cast(Engine, engine)

    def allocate_factory(actual_engine: Engine) -> AsyncUnitOfWorkFactory:
        assert actual_engine is engine
        return cast(AsyncUnitOfWorkFactory, factory)

    def acquire_factory(
        actual_engine: Engine,
        clock: composition_module._MutableClock,
        loaded_keys: Task1IdentityKeyBundle,
    ) -> AsyncUnitOfWorkFactory:
        assert actual_engine is engine
        factory_requests.append((clock, loaded_keys))
        return build_factory(actual_engine, clock, loaded_keys)

    def forbidden_full_composition(*_args: object, **_kwargs: object) -> NoReturn:
        raise AssertionError("release construction requested full family/memory composition")

    monkeypatch.setattr(composition_module.sa, "create_engine", acquire_sqlite)
    monkeypatch.setattr(engine_module, "create_sqlcipher_engine", acquire_sqlcipher)
    monkeypatch.setattr(container_module, "AsyncUnitOfWorkFactory", allocate_factory)
    monkeypatch.setattr(composition_module, "build_task1_sqlcipher_uow_factory", acquire_factory)
    monkeypatch.setattr(
        composition_module,
        "build_task1_identity_services_container",
        forbidden_full_composition,
        raising=False,
    )
    monkeypatch.setattr(
        action_memory,
        "build_sqlcipher_action_memory_runtime",
        forbidden_full_composition,
    )
    composition = composition_module.ReleaseCeremonyComposition(
        tmp_path / "config.json",
        {
            "secret_provider": {},
            "signer_registry_schema": "unused-schema.json",
            "signer_registry": "unused-registry.json",
            "family_review_approval": {
                "kind": "local_passkey_sqlite",
                "database": {"kind": database_kind, "path": str(database_path)},
            },
        },
    )
    return _Harness(composition, engine, factory, keys, events, engine_requests, factory_requests)


@pytest.mark.parametrize("database_kind", ["sqlite", "sqlcipher"])
def test_release_constructor_uses_real_narrow_capabilities_without_original(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    database_kind: str,
) -> None:
    harness = _harness(tmp_path, monkeypatch, database_kind=database_kind)
    composition, factory, keys = harness.composition, harness.factory, harness.keys
    try:
        runtime = composition._release_runtime("family_review_approval")
        assert type(runtime) is composition_module._ReleaseRuntime
        assert runtime.engine is harness.engine
        assert runtime.factory is factory
        assert runtime.keys == keys
        assert harness.engine_requests == [database_kind]
        assert harness.factory_requests == [(runtime.clock, keys)]
        assert composition._runtimes == [runtime]
        assert harness.events == []
        assert not runtime.closed and not factory._closed
        assert factory.original_calls == 0
        assert [tuple(item) for item in factory.registrations] == [
            *_BASE_FACADES,
            ("action_proposals",),
            ("action_receipts",),
            ("action_execution_claims",),
        ]

        auth = runtime.authentication
        assert type(auth) is LocalAuthenticationService
        auth.require_uow_factory(factory)
        assert auth._clock is runtime.clock
        assert auth._secret_root == keys.receipt.root_key
        assert auth._secret_key_id == keys.receipt.key_id
        assert auth._binding_root == keys.action_parameters.root_key
        assert auth._binding_key_id == keys.action_parameters.key_id
        assert type(runtime.action_memory) is action_memory.ActionEvidenceRuntime
        assert runtime.action_memory.authentication is auth
        assert runtime.action_memory.action_proposals._uow_factory is factory
        assert runtime.action_memory.provider_response_receipts._uow_factory is factory
        budget = runtime.action_memory.provider_response_receipts._usage_evidence
        assert type(budget) is BudgetEvidenceService
        assert budget._root == keys.receipt.root_key
        assert budget._key_id == keys.receipt.key_id
        assert budget._clock is runtime.clock
        for name in ("action_provider_registry", "action_mutations", "memory_proposals"):
            assert not hasattr(runtime.action_memory, name)

        assert type(runtime.consents) is ConsentReadService
        assert runtime.consents._uow_factory is factory
        signer = runtime.consents._signer
        assert type(signer) is HmacReceiptSigner
        fields = ("release-construction-probe",)
        key_id, mac = HmacReceiptSigner(
            keys.receipt.root_key, key_id=keys.receipt.key_id
        ).sign_fields("release_construction_probe", fields)
        assert signer.verify_fields("release_construction_probe", key_id, fields, mac)
        assert not signer.verify_fields(
            "release_construction_probe", keys.audit_payload.key_id, fields, mac
        )
        assert not hasattr(runtime.consents, "grant")
        assert not hasattr(runtime.consents, "revoke")
        assert factory.original_calls == 0
    finally:
        composition.close()
    assert runtime.closed and factory._closed
    assert composition._runtimes == []
    assert harness.events == ["factory", "engine"]
    composition.close()
    assert harness.events == ["factory", "engine"]


@pytest.mark.asyncio
async def test_release_real_evidence_failure_retains_partial_until_owned_cleanup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    primary = RuntimeError("synthetic action receipt facade registration failure")
    harness = _harness(
        tmp_path,
        monkeypatch,
        database_kind="sqlite",
        registration_error=primary,
    )
    composition, factory = harness.composition, harness.factory
    try:
        with pytest.raises(RuntimeError) as caught:
            composition._release_runtime("family_review_approval")
        assert caught.value is primary
        assert harness.engine_requests == ["sqlite"]
        assert len(harness.factory_requests) == 1
        assert factory.original_calls == 0
        assert [tuple(item) for item in factory.registrations] == [
            *_BASE_FACADES,
            ("action_proposals",),
        ]
        assert harness.events == []
        assert not factory._closed
        assert len(composition._runtimes) == 1
        partial = composition._runtimes[0]
        assert type(partial) is composition_module._PartialReleaseRuntime
        assert partial.engine is harness.engine
        assert partial.factory is factory
        assert partial.construction_error is primary
        assert not partial.closed

        await composition.aclose()
        assert partial.closed and factory._closed
        assert composition._runtimes == []
        assert harness.events == ["factory", "engine"]
        await composition.aclose()
        assert harness.events == ["factory", "engine"]
    finally:
        await composition.aclose()
