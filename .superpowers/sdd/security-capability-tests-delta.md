# Security suppression capability composition: non-native tests

2026-09-25. Source-only proposal for ROOT application and verification. No
Python/import/runtime/native call, Git write, network, installed-state access or
cleanup was performed while preparing it.

## Boundary

Add only `tests/unit/test_security_capability_composition.py`. Keep the analogous
release-constructor tests in their separate module; neither needs shared fixture
or production changes.

Exercise the actual `_ProductionSuppressionAuthority.__aenter__`, actual
`SecretProviderTask1IdentityKeyProvider` over `InMemorySecretProvider`, actual base
`build_task1_sqlcipher_uow_factory`, real narrow auth/evidence constructors and
the real `PersistedSuppressionReceiptVerifier` constructor. Observe the narrow
helpers only through wrappers which delegate to the saved real functions.

Replace only engine acquisition and the base builder's factory-allocation symbol
with explicitly non-native recorders. No SQLAlchemy engine, SQLCipher connection,
executor, native transaction or original is created. Engine connection methods
and the recording factory's `__call__` are negative tripwires. The actual base
repository facade builders still run; the recording registration method neither
opens nor binds an original. The success test may bind two genuine facade
constructors to an inert token to inspect their concrete collaborators; it never
calls either repository. A temporary ordinary placeholder file exercises the
existing path checks; it is not a database and never enters a native opener.

Four cases: successful composition/normal ordered cleanup; known registration
failure preservation; unexpected registration failure translation; and existing
reference retention/no engine disposal when the non-native factory-close counter
raises, followed by an explicit successful retry. The last case checks Python
sequencing and retained references only, not physical native release or safe
recovery from an actual SQLCipher close failure. It does not alter the existing
error policy, claim cancellation guarantees or test a wider fault matrix.

No test calls `verify`, supplies a fabricated auth result, or substitutes a
successful receipt validator. This is behavioral constructor evidence, not a
passing suppression ceremony, installed security gate, or native lifetime proof.

## Complete new module

```python
from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace

import pytest
from tuntun_core.adapters.keychain import macos
from tuntun_core.adapters.keychain.provider import InMemorySecretProvider
from tuntun_core.adapters.sqlcipher import engine as engine_module
from tuntun_core.adapters.sqlcipher.action_claim_repositories import (
    SqlActionExecutionClaimRepository,
)
from tuntun_core.adapters.sqlcipher.action_repositories import SqlActionReceiptRepository
from tuntun_core.bootstrap import action_memory, container
from tuntun_core.services.actions.claims import ActionExecutionClaimAuthorityService
from tuntun_core.services.actions.parameter_binding import ActionParameterBindingVerifier
from tuntun_core.services.actions.receipts import ActionReceiptAuthenticator, ActionReceiptValidator
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.policy.action_registry import ActionRegistry

from scripts import security_gate
from tests.identity_support import task1_test_identity_keys

pytestmark = pytest.mark.asyncio


class _NonNativeEngine:
    def __init__(self, events):
        self.events = events
        self.connection_attempts = 0
        self.dispose_calls = 0

    def connect(self, *args, **kwargs):
        self.connection_attempts += 1
        raise AssertionError("non-native constructor test attempted engine access")

    begin = connect
    raw_connection = connect

    def dispose(self):
        self.dispose_calls += 1
        self.events.append("engine.dispose")


class _RecordingFactory:
    def __init__(self, engine, events, registration_error):
        self._engine = engine
        self.events = events
        self.registration_error = registration_error
        self.registrations = []
        self._repository_facades = {}
        self.allocations = 0
        self.close_calls = 0
        self.close_error = None

    def __call__(self):
        self.allocations += 1
        raise AssertionError("non-native constructor test allocated an original")

    def register_repository_facades(self, facades):
        additions = dict(facades)
        names = tuple(additions)
        self.registrations.append(names)
        self.events.append(f"register:{','.join(names)}")
        if names == ("action_receipts",) and self.registration_error is not None:
            raise self.registration_error
        assert not set(additions).intersection(self._repository_facades)
        self._repository_facades.update(additions)

    async def aclose(self):
        self.close_calls += 1
        self.events.append("factory.close")
        if self.close_error is not None:
            raise self.close_error


class _UnreadClock:
    def now(self) -> datetime:
        raise AssertionError("constructor read the clock")

    def monotonic(self) -> float:
        raise AssertionError("constructor read the clock")


def _install_harness(tmp_path, monkeypatch, *, registration_error=None):
    keys = task1_test_identity_keys()
    database_key = bytes(range(32))
    provider = InMemorySecretProvider()
    provider.set("tuntun.database", "root-v1", database_key)
    for service, material in (
        ("tuntun.identity.profile", keys.profile),
        ("tuntun.identity.receipts", keys.receipt),
        ("tuntun.identity.action-parameters", keys.action_parameters),
        ("tuntun.identity.audit-chain", keys.audit_chain),
        ("tuntun.identity.audit-payload", keys.audit_payload),
    ):
        provider.set(service, "root-v1", material.root_key)
        provider.set(service, "key-id-v1", material.key_id.encode("ascii"))
    path = tmp_path / "ordinary-placeholder.txt"
    path.write_bytes(b"not a SQLCipher database")
    events, engines, factories, observed = [], [], [], {}
    clock = _UnreadClock()
    candidate = security_gate.ReleaseCandidateBinding("capability-test-v1", "a" * 40)

    def acquire_engine(actual_path, actual_key):
        assert actual_path == path.resolve(strict=True)
        assert actual_key == database_key
        events.append("engine.acquire")
        engine = _NonNativeEngine(events)
        engines.append(engine)
        return engine

    def acquire_factory(engine):
        assert engines == [engine]
        events.append("factory.acquire")
        factory = _RecordingFactory(engine, events, registration_error)
        factories.append(factory)
        return factory

    def forbidden(*args, **kwargs):
        raise AssertionError("constructor crossed the scoped non-native capability boundary")

    real_auth = action_memory.build_sqlcipher_action_evidence_authentication
    real_evidence = action_memory.build_sqlcipher_action_evidence_runtime

    def observe_auth(factory, actual_clock, actual_keys):
        assert factories == [factory] and actual_clock is clock and actual_keys == keys
        events.append("auth.begin")
        auth = real_auth(factory, actual_clock, actual_keys)
        observed["auth"] = auth
        observed["keys"] = actual_keys
        events.append("auth.ready")
        return auth

    def observe_evidence(factory, actual_clock, actual_keys, **kwargs):
        assert factories == [factory] and actual_clock is clock
        assert actual_keys is observed["keys"]
        assert kwargs["authentication"] is observed["auth"]
        events.append("evidence.begin")
        runtime = real_evidence(factory, actual_clock, actual_keys, **kwargs)
        observed["evidence"] = runtime
        events.append("evidence.ready")
        return runtime

    monkeypatch.setattr(engine_module, "create_sqlcipher_engine", acquire_engine)
    monkeypatch.setattr(engine_module, "open_sqlcipher", forbidden)
    # Keep the actual base builder; replace only its native-capable allocation seam.
    monkeypatch.setattr(container, "AsyncUnitOfWorkFactory", acquire_factory)
    monkeypatch.setattr(container, "build_task1_identity_container", forbidden)
    monkeypatch.setattr(container, "build_task1_identity_services_container", forbidden)
    monkeypatch.setattr(action_memory, "build_sqlcipher_action_memory_runtime", forbidden)
    monkeypatch.setattr(action_memory, "build_sqlcipher_action_evidence_authentication", observe_auth)
    monkeypatch.setattr(action_memory, "build_sqlcipher_action_evidence_runtime", observe_evidence)
    monkeypatch.setattr(macos, "MacOSKeychainSecretProvider", forbidden)
    monkeypatch.setattr(security_gate, "_SystemClock", lambda: clock)
    authority = security_gate._ProductionSuppressionAuthority(
        db_path=path, secret_provider=provider, current_candidate=candidate
    )
    return SimpleNamespace(
        authority=authority, keys=keys, candidate=candidate, events=events,
        engines=engines, factories=factories, observed=observed,
    )


def _assert_no_native_attempts(state):
    assert len(state.engines) == len(state.factories) == 1
    assert state.engines[0].connection_attempts == 0
    assert state.factories[0].allocations == 0


async def test_security_authority_composes_real_evidence_and_verifier_then_closes_in_order(
    tmp_path, monkeypatch
):
    state = _install_harness(tmp_path, monkeypatch)
    async with state.authority as verifier:
        engine, factory = state.engines[0], state.factories[0]
        runtime, auth = state.observed["evidence"], state.observed["auth"]
        assert type(verifier) is security_gate.PersistedSuppressionReceiptVerifier
        assert type(runtime) is action_memory.ActionEvidenceRuntime
        assert type(auth) is LocalAuthenticationService
        auth.require_uow_factory(factory)
        assert verifier._uow_factory is factory
        assert verifier._proposals is runtime.action_proposals
        assert verifier._authentication is runtime.authentication is auth
        assert verifier._current_candidate is state.candidate
        assert verifier._action_policy_version == ActionRegistry.default().version
        assert type(verifier._parameters) is ActionParameterBindingVerifier
        assert verifier._parameters._root == state.keys.action_parameters.root_key
        assert verifier._parameters.key_id == state.keys.action_parameters.key_id
        assert type(verifier._receipts) is ActionReceiptValidator
        assert auth._secret_root == state.keys.receipt.root_key
        assert auth._binding_root == state.keys.action_parameters.root_key
        assert factory.registrations[-3:] == [
            ("action_proposals",), ("action_receipts",), ("action_execution_claims",)
        ]
        assert len(factory.registrations) == 5  # Two real base groups, then evidence.
        assert {"profiles", "consent_receipts", "webauthn_credentials"} <= set(
            factory._repository_facades
        )
        assert "owner_lockout" not in factory._repository_facades
        assert "action_results" not in factory._repository_facades
        inert_token = object()
        claim_repo = factory._repository_facades["action_execution_claims"].bind(inert_token)
        receipt_repo = factory._repository_facades["action_receipts"].bind(inert_token)
        assert type(claim_repo) is SqlActionExecutionClaimRepository
        assert type(claim_repo._authority) is ActionExecutionClaimAuthorityService
        assert claim_repo._authority._proposals is runtime.action_proposals
        assert claim_repo._authority._authentication is auth
        assert type(receipt_repo) is SqlActionReceiptRepository
        assert type(receipt_repo._authenticator) is ActionReceiptAuthenticator
        assert receipt_repo._authenticator._root == state.keys.receipt.root_key
        assert receipt_repo._authenticator._key_id == state.keys.receipt.key_id
        assert state.authority._engine is engine and state.authority._uow_factory is factory
        assert engine.dispose_calls == factory.close_calls == 0
        assert state.events.index("engine.acquire") < state.events.index("factory.acquire")
        assert state.events.index("factory.acquire") < state.events.index("auth.begin")
        assert state.events.index("auth.ready") < state.events.index("evidence.begin")
        assert state.events[-1] == "evidence.ready"
        _assert_no_native_attempts(state)
    assert state.events[-2:] == ["factory.close", "engine.dispose"]
    assert factory.close_calls == engine.dispose_calls == 1
    assert state.authority._uow_factory is state.authority._engine is None
    before = tuple(state.events)
    await state.authority._close()
    assert tuple(state.events) == before
    _assert_no_native_attempts(state)


@pytest.mark.parametrize("known_error", [True, False], ids=["preserve-known", "translate-unexpected"])
async def test_security_authority_composition_failure_keeps_existing_error_and_cleanup_order(
    tmp_path, monkeypatch, known_error
):
    failure = RuntimeError("registration failed") if known_error else LookupError("registration failed")
    state = _install_harness(tmp_path, monkeypatch, registration_error=failure)
    expected = RuntimeError if known_error else PermissionError
    with pytest.raises(expected) as raised:
        await state.authority.__aenter__()
    if known_error:
        assert raised.value is failure
    else:
        assert str(raised.value) == "suppression authority database unavailable"
        assert raised.value.__cause__ is None and raised.value.__suppress_context__
    engine, factory = state.engines[0], state.factories[0]
    assert type(state.observed["auth"]) is LocalAuthenticationService
    assert "evidence" not in state.observed
    assert factory.registrations[-2:] == [("action_proposals",), ("action_receipts",)]
    assert "action_proposals" in factory._repository_facades
    assert "action_receipts" not in factory._repository_facades
    assert "action_execution_claims" not in factory._repository_facades
    assert state.events[-3:] == ["register:action_receipts", "factory.close", "engine.dispose"]
    assert factory.close_calls == engine.dispose_calls == 1
    assert state.authority._uow_factory is state.authority._engine is None
    _assert_no_native_attempts(state)


async def test_security_authority_close_error_retains_references_before_engine_disposal(
    tmp_path, monkeypatch
):
    state = _install_harness(tmp_path, monkeypatch)
    verifier = await state.authority.__aenter__()
    assert type(verifier) is security_gate.PersistedSuppressionReceiptVerifier
    engine, factory = state.engines[0], state.factories[0]
    close_error = RuntimeError("non-native close counter failure")
    factory.close_error = close_error
    with pytest.raises(RuntimeError) as raised:
        await state.authority.__aexit__(None, None, None)
    assert raised.value is close_error
    assert factory.close_calls == 1 and engine.dispose_calls == 0
    assert state.events[-1] == "factory.close"
    assert state.authority._uow_factory is factory and state.authority._engine is engine
    # Retry only the non-native bookkeeping counter, not a real/native close.
    factory.close_error = None
    await state.authority._close()
    assert factory.close_calls == 2 and engine.dispose_calls == 1
    assert state.events[-2:] == ["factory.close", "engine.dispose"]
    assert state.authority._uow_factory is state.authority._engine is None
    _assert_no_native_attempts(state)
```

## Handoff and claims

ROOT alone applies/formats this module and executes it in its allowed non-native
runtime. Exactly four cases are collected (one success, two error-policy cases,
one close-sequencing case). This source proposal is not a passing result.

No production behavior change is requested. The old whole-identity dependency
cannot satisfy the successful-construction oracle: full identity and general
action-memory builders are explicit negative tripwires. Real auth/evidence
constructor observers must continue delegating; no always-allow auth, receipt,
source, scope, consent or family substitute is acceptable. Broader security CLI
tests, legacy native fixtures, current candidate validation, real suppression
verification and installed/home outcomes remain separate obligations.
