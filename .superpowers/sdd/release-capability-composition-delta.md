# Release Capability Composition Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. ROOT alone edits Python and executes all Python/imports/tests/type checks/native operations. This source-only proposal author may read sources and edit Markdown only. The no-Git rule overrides normal commit steps.

**Goal:** Replace the release script's unused full family/memory composition with its now-real action-evidence and authenticated-consent-read dependencies.

**Architecture:** Keep the existing `_ReleaseRuntime.action_memory` field name, but populate it with `ActionEvidenceRuntime` sharing the script's exact factory, clock, keys, and real local authentication. Construct `ConsentReadService` with that same factory and the identical receipt-key mapping used by the identity builder. Leave engine/factory acquisition, partial ownership, close paths, Runner behavior, configuration, all release writers, and all receipt-verifier statements unchanged.

**Tech Stack:** Existing Python 3.12, pytest, real action-evidence/local-auth/HMAC services; no additional dependencies.

## Global Constraints

- Implement the already-approved small internal capability refactor only. No new SQLite policy, installation authority/configuration, ownership seam, authentication ceremony, or WebAuthn claim.
- ROOT alone edits Python or runs ANY Python/import/pytest/mypy/ruff/native. This author ran none.
- Runtime supervisor: 180 seconds, 512 MiB disk floor, max 2 groups; native groups alone. Existing venv only; no bytecode/cache, no Git writes/install/network/listeners/installed DB/credentials/native authentication/VPN/robot/manual cleanup/quarantine clear.
- No legacy native release fixture execution and no alternate native owners. The new tests below allocate neither an engine nor an original; all actual engine/factory acquisition functions are replaced by explicit recording boundaries that reject use.
- No changes to `bootstrap/action_memory.py`, consent policy, family guards, or full-builder authority requirements in this slice.

## Source basis and capability coverage

Inspected `scripts/release_ceremony_composition.py` SHA-256 `c6cbb869a32d8cb84f11ed25c9691ac02cf8bed687461281493fd3fbcbfb00ea` and applied `bootstrap/action_memory.py` SHA-256 `a39aa75c91df1ac856701c1e26d6d056e877cd9647088464e5db9bba7fbaeb8d`. The existing `_ReleaseRuntime` is at lines 185–204 and its construction at 1140–1207. Capture these sources before ROOT applies the patch so the unchanged portions can be compared afterwards.

The release module's complete `action_memory` member use is `action_proposals`, `local_action_sources`, `action_provenance`, and `action_parameter_commitments`; the real evidence runtime provides every one. Its same three ordered facade registrations provide proposals, authenticated receipts, and authenticated execution claims used by the existing release writer originals. The separately stored `authentication` is the same object supplied to the claim authority inside the evidence helper. No release consumer accesses general action execution, family enrollment, persona mutation, or memory providers.

The family-consent verifier continues invoking `runtime.consents.require_current` at stage start and current observation time and comparing the resulting exact receipt/guardian facts. The extracted `ConsentReadService` has the same inherited implementation already independently reviewed. The new signer uses `keys.receipt.root_key` and `keys.receipt.key_id`, exactly as `bootstrap/container.py` lines 4411–4414. Keep loading the full existing key bundle; this is not a configuration/key-requirement relaxation.

`LocalAuthenticationService` explicitly documents that it is not WebAuthn. The script's existing response-file/`PASSKEY_VERIFIED` behavior is unchanged by using its real extracted constructor; neither the patch nor the tests represents that as a new genuine WebAuthn ceremony.

## Task 1: Test the actual release constructor without resource allocation

**Files:**

- Create `tests/unit/test_release_capability_composition.py` with the complete code below.
- Later modify only `scripts/release_ceremony_composition.py` using Task 2.

**Interfaces:**

- Invoke the real `ReleaseCeremonyComposition._release_runtime("family_review_approval")`, actual `_ReleaseRuntime`/`_PartialReleaseRuntime`, and actual composition close methods.
- Use real `SecretProviderTask1IdentityKeyProvider`, `InMemorySecretProvider`, narrow authentication/evidence builders, `ConsentReadService`, `HmacReceiptSigner`, and `BudgetEvidenceService`.
- Execute the real base `build_task1_sqlcipher_uow_factory` and its two facade batches. Replace its `container.AsyncUnitOfWorkFactory` allocation symbol only; a delegating observer records the exact engine/clock/keys passed by the release script.
- Replace only external secret-provider loading and engine/factory acquisition. No original, connection, authentication operation, principal, grant, receipt success, or family qualification is faked.
- The recording factory permits facade registration and simulated close only; calling it is an immediate assertion failure. Both SQLite and SQLCipher engine acquisition are intercepted before a real engine can be allocated.

- [ ] Add the following complete test file first.

```python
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
    return _Harness(
        composition, engine, factory, keys, events, engine_requests, factory_requests
    )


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
```

- [ ] ROOT runs only this new no-allocation test file first through the existing bounded launcher, with its normal no-bytecode/no-cache controls. Expected RED on unchanged production: `release construction requested full family/memory composition`. The fault test also fails at that earlier forbidden dependency before reaching its expected genuine evidence-helper registration fault. All cleanup still uses the real composition finalizer over recording resources.

The new file imports the existing SQLCipher engine module only so its constructor can be replaced; it never invokes SQLCipher or SQLAlchemy engine creation. Native import execution belongs to ROOT as always. No new mock authentication success path exists.

## Task 2: Apply the minimal production dependency patch

**Files:** Modify only `scripts/release_ceremony_composition.py`.

**Interfaces:**

- Existing `build_sqlcipher_action_evidence_authentication(factory, clock, keys) -> LocalAuthenticationService`.
- Existing `build_sqlcipher_action_evidence_runtime(factory, clock, keys, *, authentication, budget_evidence) -> ActionEvidenceRuntime`.
- Existing `ConsentReadService(IdentityUnitOfWorkFactory, ReceiptVerifierPort)` with real `HmacReceiptSigner`.
- `_ReleaseRuntime` retains all field names and close methods. Existing verifiers, flows, and external construction remain source-compatible.

- [ ] ROOT applies this complete diff after confirming expected RED.

```diff
*** Begin Patch
*** Update File: scripts/release_ceremony_composition.py
@@
-from tuntun_core.bootstrap.action_memory import ActionMemoryRuntime
-from tuntun_core.bootstrap.container import (
-    build_task1_identity_services_container,
-    build_task1_sqlcipher_uow_factory,
-)
+from tuntun_core.bootstrap.action_memory import ActionEvidenceRuntime
+from tuntun_core.bootstrap.container import build_task1_sqlcipher_uow_factory
@@
-from tuntun_core.services.identity.consent import ConsentService
+from tuntun_core.services.identity.consent import ConsentReadService
 from tuntun_core.services.identity.runtime import (
+    HmacReceiptSigner,
     SecretProviderTask1IdentityKeyProvider,
     Task1IdentityKeyBundle,
 )
 from tuntun_core.services.policy.action_registry import ActionRegistry
+from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory
@@
-    action_memory: ActionMemoryRuntime
-    consents: ConsentService
+    action_memory: ActionEvidenceRuntime
+    consents: ConsentReadService
@@
     def _build_release_runtime(self, section: str) -> _ReleaseRuntime:
         from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
-        from tuntun_core.bootstrap.action_memory import build_sqlcipher_action_memory_runtime
+        from tuntun_core.bootstrap.action_memory import (
+            build_sqlcipher_action_evidence_authentication,
+            build_sqlcipher_action_evidence_runtime,
+        )
@@
             factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
             partial.factory = factory
-            identity = build_task1_identity_services_container(
+            authentication = build_sqlcipher_action_evidence_authentication(
                 factory,
                 clock,
                 keys,
             )
-            action_memory = build_sqlcipher_action_memory_runtime(
+            consents = ConsentReadService(
+                cast(IdentityUnitOfWorkFactory, factory),
+                HmacReceiptSigner(keys.receipt.root_key, key_id=keys.receipt.key_id),
+            )
+            action_memory = build_sqlcipher_action_evidence_runtime(
                 factory,
                 clock,
                 keys,
-                identity_services=identity.identity_services,
+                authentication=authentication,
                 budget_evidence=BudgetEvidenceService(
@@
                 engine=engine,
                 factory=factory,
-                authentication=cast(
-                    LocalAuthenticationService, identity.identity_services.authentication
-                ),
+                authentication=authentication,
                 action_memory=action_memory,
-                consents=identity.identity_services.consents,
+                consents=consents,
*** End Patch
```

- [ ] ROOT reruns the new test file: expected 3 passing cases. Run the existing no-native `tests/unit/actions/test_action_evidence_composition.py` and `tests/unit/identity/test_consent_read_service.py` only through the accepted bounded launcher as focused component regressions. The source-defined constructor tests do not establish release execution or native script-lifetime acceptance.
- [ ] ROOT performs strict production typing and focused Ruff/format checks for the changed Python and new test, using the existing bounded runtime policy. No new blanket suppressions, fallback ports, or casts hiding a fake auth implementation are appropriate.
- [ ] Independently compare unchanged `_ReleaseRuntime.aclose`, `_PartialReleaseRuntime`, all composition close/registration/Runner methods, the engine-selection/configuration prefix, and all methods after `_build_release_runtime`. They must remain byte-identical. Only the imports, two dataclass annotations, local helper import, and dependency construction shown above change.
- [ ] Request independent source/spec/quality review before advancing to native script integration. No Git action belongs to this plan.

## Existing lifecycle tests and next boundary

This proposal reuses the existing real partial-runtime/finalizer seams without reusing the old fixture's engine ownership. It mirrors the preserved partial-ownership predicate from `tests/integration/storage/test_release_partial_runtime_lifetime.py`: constructor failure retains the exact engine/factory and primary error until composition-owned factory-then-engine cleanup. The new fault is injected by the recording factory during the real action-evidence helper, not by returning a fake successful helper.

The legacy partial-runtime module currently patches `build_task1_identity_services_container` and `build_sqlcipher_action_memory_runtime`; those hooks become obsolete. ROOT explicitly requested the source-only hook adaptation in Task 3 below. Similarly, `tests/integration/storage/test_release_evidence_async_lifetime.py` lines 178–201 patches `ConsentService.require_current_in_uow`; Task 3 retargets that observer to the script's actual standalone reader. These changes do not migrate the native owners or permit execution of either legacy module.

Existing release writers remain real writes: local source issuance, authenticated staging, existing local authentication, consumed-context checks, signed claim/receipt transitions, and commit statements are unchanged. Family-consent reads remain fresh authenticated reads. Neither successful recording construction nor already-accepted component tests substitutes for eventual script lifecycle/behavior verification under an allowed native lifetime.

## Task 3: Keep legacy fault/observer hooks coherent, without running their native fixtures

**Files:**

- Modify `tests/integration/storage/test_release_partial_runtime_lifetime.py` at the stage branch lines 54–57, parametrization line 77, and cleanup-failure setup line 132.
- Modify `tests/integration/storage/test_release_evidence_async_lifetime.py` at the import line 11, saved original line 178, wrapper annotation line 181, and patch target line 199.

**Interfaces:** The old full-identity failure boundary becomes the real narrow-authentication helper, after the same factory has been acquired. The old full-action-memory boundary becomes the real action-evidence helper. The consent observer still delegates to the actual unpatched inherited read method on the same original; only the class owning that method changes.

- [ ] ROOT applies this complete minimal test-source diff in the same change as Task 2.

```diff
*** Begin Patch
*** Update File: tests/integration/storage/test_release_partial_runtime_lifetime.py
@@
-    if failure_stage == "identity":
-        monkeypatch.setattr(composition_module, "build_task1_identity_services_container", fail)
-    elif failure_stage == "action_memory":
-        monkeypatch.setattr(action_memory, "build_sqlcipher_action_memory_runtime", fail)
+    if failure_stage == "authentication":
+        monkeypatch.setattr(action_memory, "build_sqlcipher_action_evidence_authentication", fail)
+    elif failure_stage == "action_evidence":
+        monkeypatch.setattr(action_memory, "build_sqlcipher_action_evidence_runtime", fail)
@@
-@pytest.mark.parametrize("failure_stage", ["keys", "identity", "action_memory"])
+@pytest.mark.parametrize("failure_stage", ["keys", "authentication", "action_evidence"])
@@
-    composition, factories, disposals, primary = _failing_runtime(tmp_path, monkeypatch, "identity")
+    composition, factories, disposals, primary = _failing_runtime(
+        tmp_path, monkeypatch, "authentication"
+    )
*** Update File: tests/integration/storage/test_release_evidence_async_lifetime.py
@@
-from tuntun_core.services.identity.consent import ConsentService
+from tuntun_core.services.identity.consent import ConsentReadService
@@
-    original_require_current_in_uow = ConsentService.require_current_in_uow
+    original_require_current_in_uow = ConsentReadService.require_current_in_uow
@@
-        service: ConsentService,
+        service: ConsentReadService,
@@
     monkeypatch.setattr(
-        ConsentService,
+        ConsentReadService,
         "require_current_in_uow",
*** End Patch
```

- [ ] ROOT source-compares every assertion, matrix dimension, helper body outside the changed injection branch, and cleanup/cancellation body before and after. All remain unchanged. The stages still cover key loading, post-factory authentication composition, and post-factory evidence composition; no failing constructor is replaced by success.
- [ ] ROOT performs source/static checks only for these two modules. Do not collect or execute them under their existing native fixtures. Mark their lifecycle behavior **unverified after hook adaptation** until a separately accepted lifetime migration exists. In particular, the same shutdown ordering, primary/secondary-error retention, wrong-loop state, and held-original cancellation predicates are retained as obligations, not claimed green.

## Self-review

The complete production patch is confined to capability composition; every required returned field is used or supplied by the real existing helper. All constructor inputs and key slots match the applied source. The two test definitions yield exactly three no-allocation cases and use actual cryptographic/service constructors, not allow stubs. There are no unspecified production bodies, new authority defaults, configuration policy decisions, or native execution steps. ROOT implementation/review is the fixed execution path; no new task or user choice is requested by this proposal.
