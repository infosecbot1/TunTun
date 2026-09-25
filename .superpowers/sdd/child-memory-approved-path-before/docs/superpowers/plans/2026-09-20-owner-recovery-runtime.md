# Owner Recovery Runtime Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Compose the accepted owner recovery and local-presence services inside the production identity bundle, with real SQLCipher proof and no public recovery ceremony.

**Architecture:** Reuse the exact production authentication instance, identity UoW factory, runtime clock, and asynchronous audit ledger. Extract the existing pure local-presence construction into one bootstrap function used by both backups and identity recovery. The existing recovery service remains responsible for atomic factor consumption and restricted recovery assurance.

**Tech Stack:** Python 3.12 existing virtualenv, pytest/pytest-asyncio, SQLAlchemy/SQLCipher, existing authentication contracts.

## Global Constraints

- Work only in `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition` at existing HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`.
- Preserve all pre-existing dirty changes; no staging, commits, reset, clean, reclone, push, merge, deployment, or activation.
- Existing `.venv` only; no installs or external network.
- No real database, secrets, Keychain, native console prompts, model assets, provider, camera, or hardware access. Temporary synthetic head-migrated SQLCipher is permitted.
- No new route, DTO, OpenAPI path, browser method, CLI ceremony, owner-app dependency, secret slot, or configuration switch.
- Recovery assurance remains exact-only; it must not open passkey-only local admin sessions.
- Reuse the exact authentication instance, UoW factory, runtime clock, and AsyncAuditLedger already built for the production identity bundle.
- Required concrete service fields only; no optional defaults, success-shaped unavailable stubs, or new runtime protocol.
- Do not change the accepted recovery algorithm, authentication semantics, worker-frame retention, or pending browser recovery behavior.

---

### Task 1: Compose internal local presence and owner recovery

**Authority:** Approved master Task 20 and identity Task 7 require this internal composition. Public recovery entry/outcome and OS ceremony remain separate design decisions. Read `.superpowers/sdd/owner-recovery-integration-readiness-audit.md` and `.superpowers/sdd/recovery-composition-test-map.md` for scoped evidence, not a mandate to expand this task.

**Files:**

- Create: `apps/core/src/tuntun_core/bootstrap/local_presence.py`
- Modify: `apps/core/src/tuntun_core/bootstrap/action_memory.py` (only local-presence imports/construction)
- Modify: `apps/core/src/tuntun_core/bootstrap/container.py` (imports and `_build_task1_identity_services`)
- Modify: `apps/core/src/tuntun_core/services/identity/runtime.py` (imports and required bundle fields)
- Create: `tests/integration/storage/test_owner_recovery_runtime.py`

**Interfaces:**

- Consume `RecoveryService(uow_factory, clock, authentication, presence, audit, *, audit_root, audit_key_id)`, existing concrete `LocalAuthenticationService`, `LocalPresenceService`, and `Task1IdentityKeyBundle`.
- Produce `build_local_presence_service(*, async_uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort, keys: Task1IdentityKeyBundle, audit: AsyncAuditLedger) -> LocalPresenceService`.
- Produce required `Task1IdentityMutationServices.local_presence: LocalPresenceService` and `.recovery: RecoveryService`.
- Preserve `action_memory._build_local_presence_service` signature and backup observation closure timing.
- All global constraints above bind this task.

- [x] **Step 1: Add failing production-composition tests.**

Use the existing `migrated_database: MigratedDatabase` fixture under storage. It creates real SQLCipher at Alembic head; do not use the misleading pysqlite fixture in `tests.identity_support`. Import only public production classes and `task1_test_identity_keys`; keep small test helpers local. Obtain all three services from the container, not manual constructors.

Fixture construction and exact identity assertions:

```python
clock = FakeClock(datetime(2026, 9, 20, tzinfo=UTC))
keys = task1_test_identity_keys()
factory = build_task1_sqlcipher_uow_factory(migrated_database.engine, clock, keys)
try:
    services = build_task1_identity_container(factory, clock, keys).identity_services
    assert services.recovery._authentication is services.authentication
    assert services.recovery._presence is services.local_presence
    assert services.recovery._uow_factory is factory
    assert services.local_presence._uow_factory is factory
    assert services.recovery._clock is services.local_presence._clock
    assert services.recovery._clock is services.authentication._clock
    assert services.recovery._audit is services.local_presence._audit
    assert services.recovery._audit is services.audit_ledger._ledger
finally:
    await factory.aclose()
```

Use an async fixture with a small frozen holder to share the runtime in behavioral tests, closing the factory in `finally`. For the construction test, patch `MacOSLocalConsoleInspector.observe`, `MacOSLocalUserPresenceVerifier.verify`, and `LocalPresenceKeychainAuthority.from_secret_provider` to raise before constructing the container; none may run. Assert audit payload key/root and presence authority receipt key/root match the supplied key bundle.

Seed only the three canonical owner rows from `tests/security/test_recovery.py:_seed_owner` (household, active owner subject, current owner authority); the timestamp must use the fixture clock. Use fixed synthetic UUIDs/PIN/code. Provision one real PIN and one recovery code through this helper logic, using the composed authentication instance:

```python
bootstrap = LocalCredentialBootstrapService(authentication)
for factor, secret in (("pin", PIN), ("recovery", RECOVERY_CODE)):
    await bootstrap.provision_credential(
        household_id=HOUSEHOLD_ID,
        subject_id=OWNER_ID,
        factor=factor,
        capability="owner_admin",
        secret=secret,
    )
challenge = await authentication.start(AuthenticationRequest(
    subject_id=OWNER_ID,
    binding=binding,
    requested_assurance=AssuranceLevel.PIN_VERIFIED,
))
pin_grant = await authentication.verify(AuthenticationResponse(
    challenge_id=challenge.challenge_id,
    response=PIN,
    occurred_at=clock.now(),
))
receipt = await services.local_presence.issue(
    LocalConsoleObservation(
        interactive=True, remote=False, ssh_connection=False,
        os_user_confirmed=True, login_session_id="recovery-runtime-console",
    ),
    binding,
)
```

Use `access.change`, `resource_type="access"`, `resource_id=None`, owner subject and fixture household for a valid action binding. Its parameter commitment must be:

```python
commit_private(
    keys.action_parameters.root_key,
    keys.action_parameters.key_id,
    "action.parameters",
    canonical_mapping_bytes(access_change_parameters("loopback", 1)),
)
```

Import `access_change_parameters` from `tuntun_core.services.actions.parameter_binding`; populate proposal, turn, idempotency and session IDs with UUIDs, and `policy_version="phase1-v1"`. No pre-inserted grants, fabricated AuthContext, or patched KDF in the positive path.

The atomic/replay/not-passkey test must perform these calls and verify the persisted effects:

```python
grant = await services.recovery.consume(
    pin_grant.grant_id, RECOVERY_CODE, receipt, binding,
)
assert grant.binding == binding
assert grant.subject_id == OWNER_ID
assert grant.assurance is AssuranceLevel.RECOVERY_VERIFIED
assert grant.assurance_source == "recovery"
assert clock.now() < grant.expires_at <= clock.now() + timedelta(seconds=120)
assert not assurance_satisfies(
    AssuranceLevel.RECOVERY_VERIFIED, AssuranceLevel.PASSKEY_VERIFIED,
)
with pytest.raises(PermissionError, match="local_admin_passkey_required"):
    await services.authentication.open_local_admin_session(
        grant.grant_id, binding, access_mode="loopback",
    )
with pytest.raises(PermissionError):
    await services.recovery.consume(pin_grant.grant_id, RECOVERY_CODE, receipt, binding)
```

Read the actual SQL rows in one connection: PIN `consumed_at` and presence `consumed_at` equal current stored UTC time; the recovery credential is inactive with non-null `revoked_at`; exactly one recovery challenge/grant pair exists with `factor='recovery'`, `requested_assurance='recovery_verified'`, grant assurance/source `recovery_verified/recovery`; canonical audit bodies contain `auth.recovery.code_consumed` and `auth.recovery.grant_issued` but no plaintext synthetic PIN/code. Repeat the count after replay; it stays one. The refused admin session must not consume the recovery grant or create an admin session.

The binding test prepares real factors for A, derives B by changing only its idempotency key, and asserts:

```python
other = binding.model_copy(update={"idempotency_key": uuid4()})
with pytest.raises(PermissionError, match="auth_grant_binding_mismatch"):
    await services.recovery.consume(pin_grant.grant_id, RECOVERY_CODE, receipt, other)
assert factor_state(engine, pin_grant.grant_id, receipt.receipt_id) == (None, None, 1)
grant = await services.recovery.consume(pin_grant.grant_id, RECOVERY_CODE, receipt, binding)
with pytest.raises(PermissionError, match="auth_grant_binding_mismatch"):
    await services.authentication.consume(grant.grant_id, other)
context = await services.authentication.consume(grant.grant_id, binding)
assert context.assurance is AssuranceLevel.RECOVERY_VERIFIED
assert context.assurance_source == "recovery"
with pytest.raises(PermissionError, match="auth_grant_already_consumed"):
    await services.authentication.consume(grant.grant_id, binding)
```

Implement `factor_state` with the three direct read queries shown in `tests/security/test_recovery.py:_unconsumed_factor_state`, adapted to one recovery code. No existing security tests are moved or weakened.

- [x] **Step 2: Run the focused tests RED.**

Run `.venv/bin/python -m pytest tests/integration/storage/test_owner_recovery_runtime.py -q --tb=short`.
Expected: failures because the production bundle lacks `local_presence` / `recovery`; record actual output. Fix test-only mistakes before accepting RED evidence.

- [x] **Step 3: Add the shared pure bootstrap builder.**

```python
from __future__ import annotations

from typing import cast

from tuntun_contracts.ports import ClockPort
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.services.audit.ledger import AsyncAuditLedger
from tuntun_core.services.auth.local_presence import (
    LocalPresenceKeychainAuthority,
    LocalPresenceService,
)
from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory


def build_local_presence_service(
    *,
    async_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
    audit: AsyncAuditLedger,
) -> LocalPresenceService:
    return LocalPresenceService(
        cast(IdentityUnitOfWorkFactory, async_uow_factory),
        clock,
        LocalPresenceKeychainAuthority(keys.receipt.root_key, key_id=keys.receipt.key_id),
        audit,
        audit_root=keys.audit_payload.root_key,
        audit_key_id=keys.audit_payload.key_id,
    )
```

- [x] **Step 4: Reuse the builder from backup composition.**

Replace only `action_memory._build_local_presence_service` body with:

```python
return build_local_presence_service(
    async_uow_factory=async_uow_factory,
    clock=clock,
    keys=keys,
    audit=AsyncAuditLedger(AuditLedger(keys.audit_chain.key_id, keys.audit_chain.root_key, clock)),
)
```

Add the new builder import and remove the now-unused direct authority import. Keep the wrapper signature and all backup receipt-source/native observation code unchanged.

- [x] **Step 5: Compose and expose the existing services.**

After constructing `authentication` in `_build_task1_identity_services`:

```python
local_presence = build_local_presence_service(
    async_uow_factory=async_uow_factory,
    clock=clock,
    keys=keys,
    audit=audit_ledger,
)
recovery = RecoveryService(
    identity_uow_factory,
    clock,
    authentication,
    local_presence,
    audit_ledger,
    audit_root=keys.audit_payload.root_key,
    audit_key_id=keys.audit_payload.key_id,
)
```

Add concrete service imports in runtime.py and required dataclass fields:

```python
local_presence: LocalPresenceService
recovery: RecoveryService
```

Pass `local_presence=local_presence, recovery=recovery` to the existing bundle return in container.py. No second authentication, UoW, clock, or audit object may be constructed for recovery.

- [x] **Step 6: Verify GREEN and adjacent invariants.**

Run:

```text
.venv/bin/python -m pytest tests/integration/storage/test_owner_recovery_runtime.py tests/security/test_recovery.py tests/security/test_local_presence.py tests/integration/identity/test_production_container_wiring.py tests/contract/test_owner_api_contract.py tests/contract/test_owner_api_openapi.py tests/integration/api/test_owner_app_composition.py -q --tb=short
.venv/bin/python -m ruff check apps/core/src/tuntun_core/bootstrap/local_presence.py apps/core/src/tuntun_core/bootstrap/action_memory.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/identity/runtime.py tests/integration/storage/test_owner_recovery_runtime.py
.venv/bin/python -m ruff format --check apps/core/src/tuntun_core/bootstrap/local_presence.py apps/core/src/tuntun_core/bootstrap/action_memory.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/identity/runtime.py tests/integration/storage/test_owner_recovery_runtime.py
.venv/bin/python -m mypy --strict apps/core/src/tuntun_core/bootstrap/local_presence.py apps/core/src/tuntun_core/bootstrap/action_memory.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/identity/runtime.py
git diff --check
```

Expected: all targeted tests pass; exact 62-route inventories stay unchanged; no new static errors. Existing baseline is 78 tests passed (recovery, presence, identity composition), with one existing LangChain deprecation warning. Report all warnings rather than silently treating them as clean.

- [x] **Step 7: Self-review and report; do not commit.**

Write `.superpowers/sdd/owner-recovery-runtime-report.md` with implementation summary, exact changed files, actual RED/GREEN commands and outputs, static results, self-review and concerns. Scope ends at internal production composition; it does not make the public recovery workflow complete.
