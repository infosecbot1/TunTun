# Owner recovery runtime composition report

Date: 2026-09-20  
Worktree: `live-cloud-production-composition`  
HEAD supplied by the task: `f779ee813929fdcf142d4adc681d2704c83f3a09`

## Outcome

The bounded internal production composition is implemented. The production
identity bundle now exposes the existing concrete `LocalPresenceService` and
`RecoveryService`. Recovery reuses the exact composed authentication instance,
identity UoW factory, runtime clock wrapper, and `AsyncAuditLedger`; container
construction performs no native observation, OS verification, or secret-provider
load.

This change does not add a route, DTO, OpenAPI path, browser/CLI ceremony,
configuration switch, secret slot, listener activation, or owner-app dependency.
It does not make the public owner-recovery workflow complete.

## Implementation

- Added a pure `build_local_presence_service` bootstrap builder using the existing
  receipt signing root/key id and audit payload root/key id.
- Kept the backup `_build_local_presence_service` wrapper signature and its native
  observation closure timing unchanged while delegating only dependency
  construction to the shared builder.
- Composed local presence immediately after the existing local authentication
  service and composed recovery from those exact instances and the existing UoW,
  clock, and audit dependencies.
- Added required concrete `local_presence` and `recovery` fields to
  `Task1IdentityMutationServices`.
- Added real head-migrated SQLCipher integration coverage for dependency identity,
  construction side-effect absence, atomic factor consumption, replay rejection,
  exact binding, persisted audits/state, and recovery assurance remaining
  insufficient for a passkey-only local admin session.

## Files changed by this task

1. `apps/core/src/tuntun_core/bootstrap/local_presence.py` (created)
2. `apps/core/src/tuntun_core/bootstrap/action_memory.py` (only local-presence
   import/delegated construction)
3. `apps/core/src/tuntun_core/bootstrap/container.py` (imports and
   `_build_task1_identity_services` composition)
4. `apps/core/src/tuntun_core/services/identity/runtime.py` (concrete imports and
   required bundle fields)
5. `tests/integration/storage/test_owner_recovery_runtime.py` (created)
6. `.superpowers/sdd/owner-recovery-runtime-report.md` (this report)

The three existing production files were compared directly with the
read-only copies in `/private/tmp/tuntun-recovery-runtime-before.PFfcpJ`; their
other dirty edits remain intact. `container.py` and `action_memory.py` were already
dirty before this task; `services/identity/runtime.py` was previously clean.

## TDD evidence

### RED

Command:

```text
.venv/bin/python -m pytest tests/integration/storage/test_owner_recovery_runtime.py -q --tb=short
```

Actual output summary:

```text
FFF                                                                      [100%]
FAILED ...::test_production_container_composes_recovery_without_native_side_effects
  AttributeError: 'Task1IdentityMutationServices' object has no attribute 'recovery'
FAILED ...::test_composed_recovery_is_atomic_single_use_and_not_passkey_authority
  AttributeError: 'Task1IdentityMutationServices' object has no attribute 'local_presence'
FAILED ...::test_composed_recovery_preserves_exact_binding_until_auth_consumption
  AttributeError: 'Task1IdentityMutationServices' object has no attribute 'local_presence'
3 failed, 1 warning in 4.60s
```

The only warning was the existing `LangChainPendingDeprecationWarning` from
`langgraph/checkpoint/base/__init__.py:17` concerning the future default of
`allowed_objects`.

### Focused GREEN

Command:

```text
.venv/bin/python -m pytest tests/integration/storage/test_owner_recovery_runtime.py -q --tb=short
```

Actual output summary:

```text
...                                                                      [100%]
3 passed, 1 warning in 6.13s
```

The warning was the same existing LangChain pending-deprecation warning.

### Final prescribed GREEN

Command:

```text
.venv/bin/python -m pytest tests/integration/storage/test_owner_recovery_runtime.py tests/security/test_recovery.py tests/security/test_local_presence.py tests/integration/identity/test_production_container_wiring.py tests/contract/test_owner_api_contract.py tests/contract/test_owner_api_openapi.py tests/integration/api/test_owner_app_composition.py -q --tb=short
```

Fresh final output summary:

```text
........................................................................ [ 34%]
........................................................................ [ 69%]
................................................................         [100%]
208 passed, 1 warning in 44.38s
```

The sole warning was again the existing LangChain pending-deprecation warning.
The accepted route/OpenAPI/owner-app contract tests stayed green without public
recovery ceremony changes.

## Static verification

Commands and fresh final results:

```text
.venv/bin/python -m ruff check apps/core/src/tuntun_core/bootstrap/local_presence.py apps/core/src/tuntun_core/bootstrap/action_memory.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/identity/runtime.py tests/integration/storage/test_owner_recovery_runtime.py
All checks passed!

.venv/bin/python -m ruff format --check apps/core/src/tuntun_core/bootstrap/local_presence.py apps/core/src/tuntun_core/bootstrap/action_memory.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/identity/runtime.py tests/integration/storage/test_owner_recovery_runtime.py
5 files already formatted

.venv/bin/python -m mypy --strict apps/core/src/tuntun_core/bootstrap/local_presence.py apps/core/src/tuntun_core/bootstrap/action_memory.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/identity/runtime.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 4 source files

git diff --check
[no output; exit 0]
```

The first static pass, before the final pass above, identified an import-order
issue and the existing recovery audit protocol's narrower annotation. The import
was ordered and a type-only `cast(Any, audit_ledger)` was added at the recovery
constructor. Runtime identity remains exact and is asserted by the integration
test (`services.recovery._audit is services.audit_ledger._ledger`). The fresh final
static pass above is clean.

## Self-review

- The production recovery service receives no duplicate authentication, clock,
  UoW, presence, or audit instance.
- The clock identity assertion compares the composed service clocks to one another,
  not to the raw `FakeClock`, because the production container supplies its runtime
  wrapper.
- Presence signing authority and audit key/root assertions bind directly to the
  supplied `Task1IdentityKeyBundle`.
- Positive paths provision real PIN/recovery factors and use the real KDF; no grant,
  auth context, or credential verifier is fabricated and no KDF is patched.
- Failed mismatched-binding recovery leaves PIN, presence, and recovery credential
  unconsumed; the valid recovery grant remains exact-bound through authentication
  consumption.
- The refused passkey-only admin-session attempt rolls back recovery-grant
  consumption and creates no admin session.
- Replay leaves exactly one recovery challenge/grant pair and canonical audit bodies
  contain both recovery events without the synthetic PIN or recovery code.
- Backup receipt observation still occurs only inside the existing receipt-source
  closure; only its dependency construction is shared.
- No file outside the five authorized production/test files and this report was
  edited by this task. No install, network, real secret, native prompt, hardware,
  staging, commit, or deployment action was performed.

## Warnings and concerns

- Warning: the test suite emits one pre-existing LangChain pending-deprecation
  warning about `allowed_objects`.
- Static note: mypy reports an existing unused `LocalAuthentication` configuration
  section in `pyproject.toml`; strict checking otherwise succeeds.
- Scope limitation: internal dependency composition is complete, but a usable
  public recovery entry/outcome and OS ceremony remain intentionally unresolved and
  out of scope.
- No concerns were found within the bounded implementation.

## Code-review finding resolution

The two Minor findings in
`.superpowers/sdd/owner-recovery-runtime-review-report.md` were resolved without
changing runtime behavior or widening scope:

1. `container.py` now casts the existing `AsyncAuditLedger` to the existing
   recovery `AuditPort`, imported as `RecoveryAuditPort`, instead of erasing the
   constructor boundary with `Any`. The exact ledger object remains unchanged.
2. The test's three factor-state queries now live in one connection-taking helper.
   The engine-taking `factor_state` wrapper reuses it for the binding test, while
   the atomic/replay test calls it through the same connection used for recovery
   credential, challenge/grant, admin-session, and audit-row reads. All prior
   assertions remain.

### Review-fix focused tests

Command:

```text
.venv/bin/python -m pytest tests/integration/storage/test_owner_recovery_runtime.py tests/integration/identity/test_production_container_wiring.py -q --tb=short
```

Actual output summary:

```text
......................................                                   [100%]
38 passed, 1 warning in 15.04s
```

The warning is the same existing LangChain pending-deprecation warning documented
above. Per the review-fix instruction, no broader suite was rerun here; the root
owner will run the final aggregate suite.

### Review-fix static and compile checks

```text
.venv/bin/python -m ruff check apps/core/src/tuntun_core/bootstrap/container.py tests/integration/storage/test_owner_recovery_runtime.py
All checks passed!

.venv/bin/python -m ruff format --check apps/core/src/tuntun_core/bootstrap/container.py tests/integration/storage/test_owner_recovery_runtime.py
2 files already formatted

.venv/bin/python -m mypy --strict apps/core/src/tuntun_core/bootstrap/container.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 1 source file

.venv/bin/python -m compileall -q apps/core/src/tuntun_core/bootstrap/container.py tests/integration/storage/test_owner_recovery_runtime.py
[no output; exit 0]

git diff --check -- apps/core/src/tuntun_core/bootstrap/container.py tests/integration/storage/test_owner_recovery_runtime.py
[no output; exit 0]
```

An exploratory strict-mypy invocation that also named the integration test was not
used as the production typing gate: mypy recursively checked
`tests/identity_support.py` and reported its two pre-existing strict errors, plus
static non-overlap warnings for deliberate private identity assertions in the
test. The task's established strict-mypy surface is production code; the changed
production container passes that gate as shown above. Ruff, formatting, runtime
tests, byte-compilation, and diff checks cover the changed test file directly.
