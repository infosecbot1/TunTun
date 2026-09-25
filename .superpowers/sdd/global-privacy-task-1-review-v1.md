# Task 1 review v1

## Spec compliance

**PASS for the Task 1 implementation; the initial behavioral-RED process requirement was not met.** No blocking source defect found in the three-file diff against absence. Base and HEAD are both `f779ee813929fdcf142d4adc681d2704c83f3a09`; this is an uncommitted task review, not a Git-range or connected acceptance review.

- `apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py:1`: the new module implements the specified boundary, immutable slotted scope, and opaque immutable proof. Private keys and original-object seals deny ordinary copied scopes/proofs; exact graph validation preserves the original authority, tracker, Guard and factory. The retained `_guard` and `_uow_factory` satisfy the specified downstream composition dependency.
- `apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py:40`: local observation validation checks exact UUID/bool/int fields and decoded generation/closed/exhaustion consistency. Issuance uses tracker affinity and the running loop, validates finite unexpired deadlines, permits unusable None/OPEN job scopes, and requires a shaped CLOSED observation for recovery scopes. It does not call tracker health or require producer emptiness at issuance.
- `apps/core/src/tuntun_core/services/privacy/operation_lifetime.py:470`: the boundary delegates original-caller denial to `_require_not_joining_any(requester)`, which checks the supplied task against producing and retained owners without a CLOSED/health prerequisite. `tests/unit/privacy/test_reconciliation_boundary.py:138` exercises the actual OPEN producing caller.
- `apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py:365`: on-loop proof validation checks boundary scope and operation proof both before and after exact reconciler/Guard/factory identity validation. The drain preserves the original deadline and rechecks the scope and operation proof after waiting. The boundary explicitly checks deadline before an empty-registry proof can succeed.
- `apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py:378`: SQL-thread validation checks the proof seal and stored native observation only; no tracker affinity, health, event-loop clock, Guard, or UoW access is introduced. The exact native validator at `apps/core/src/tuntun_core/services/privacy/operation_lifetime.py:215` only validates observation fields and compares the authority snapshot.
- `tests/unit/privacy/test_reconciliation_boundary.py:172`: the quiescence test retains a real Future on a suspended operation lease, waits for the first tracker waiter, finishes the body, waits for a replacement waiter, and verifies the budget proof remains pending until the retained Future terminates. Foreign ownership, shallow copies, graph drift, malformed observations, deadlines, wrong loop/thread, and reopen/reclose rejection are also covered in this file.
- `tests/integration/privacy/global_reconciliation_support.py:22`: `NativeCase` exposes the requested graph and joins explicitly owned manager/coordinator tasks; `make_native_case` uses the existing prerequisites fake, caller-supplied validated defaults, exact Core Guard and factory, and no lifecycle or lease acquisition. The caller retains factory disposal. Test fixtures and secondary cases use `finally` cleanup; the retained proof waiter is cancelled and gathered when necessary.

## Strengths

- `apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py:365`: the proof's two validation phases keep native observation, tracker quiescence and accounting provenance tied to one scope without adding a receipt registry or independently owned accounting service.
- `tests/unit/privacy/test_reconciliation_boundary.py:172`: the replacement-waiter synchronization distinguishes actual retained-child denial from merely observing a newly scheduled task before it has run.
- `tests/integration/privacy/global_reconciliation_support.py:33`: cleanup uses explicitly retained task objects and base `asyncio.Future.done`, cancels live owned work, and awaits completion. It does not discover or terminate unrelated tasks/processes.

## Findings

### Critical

None.

### Important

None.

### Minor

- `.superpowers/sdd/global-privacy-task-1-report.md:1` (RED/GREEN chronology): the initial production absence was a collection error, and the provisional seven-case GREEN therefore did not satisfy the requested behavioral RED. The report accurately distinguishes this from the later collected `_guard` regression RED. Preserve that qualification; the later regression does not retroactively establish a behavioral RED for every initial feature. No production change is warranted solely to reconstruct historical TDD evidence.
- `.superpowers/sdd/global-privacy-task-1-report.md:1` (verification output): the inherited `LangChainPendingDeprecationWarning` means test output is not pristine. It is not introduced by this diff and is nonblocking for this task; carry it as existing dependency-warning debt without changing dependencies in this scope. The reported unused mypy configuration section is likewise existing informational noise.

## Verification and scope limits

- Read the full supplied diff once in consecutive chunks. No changed source/test file was reread, no routine suite was rerun, and no Git, dependency, network, live-system or OS-process action was performed. All reviewer command handles completed; the only reviewer write is this report.
- Named external risk: delegated health/affinity/self-join checks or the SQL-only validator might violate the boundary contract. Focused inspection of `apps/core/src/tuntun_core/services/privacy/operation_lifetime.py:215`, `:368`, `:470`, and `:482` confirms native-only comparison, lazy affinity, exact requester checking and on-loop health checking respectively.
- Named external risk: support teardown might omit the manager/coordinator ownership collections it claims to join. Focused inspection of owner retention/spawning in `apps/core/src/tuntun_core/services/sessions/manager.py:75`, `:586`, and `apps/core/src/tuntun_core/services/sessions/turn_coordinator.py:628`, `:829`, `:886` is consistent with the collections traversed by `NativeCase.aclose`. An initially overlong ownership search was truncated; the spawn/retain portion was narrowed to complete that check. This is not a claim that the helper can terminate arbitrary caller-owned or cancellation-resistant work without caller gate release.
- Implementer-reported evidence: eight boundary cases and 93 frozen tracker regression cases passed; Ruff, format and strict mypy passed; 432 baseline hashes matched. These runs were not independently repeated by the reviewer.
- Additional controller-provided evidence: 102 boundary/tracker/actual-SQL-drain cases passed with one inherited warning in 3.07 seconds, recorded in `.superpowers/sdd/global-privacy-task-1-root-v1.xml`; controller reports Ruff/format/strict mypy/full diffcheck, the 432 baseline hashes, exact three-new-file inventory and empty index also passed. These are controller-run results, not reviewer executions.
- **Cannot verify from this diff:** every AttemptRunner/Qwen/search/PTT producer's complete tracker coverage, actual ProductionContainer composition, concrete transport/accounting adapters, transaction-level whole-database scanning and native checks, worker attempt registration/final credit, and connected late-SQL/commit-before-marker behavior. Those remain Tasks 2–6 requirements. This boundary establishes graph provenance, not whole-database reconciliation by itself.
- **Cannot verify from this diff:** runtime preservation of the 120/15/1/2-second limits, disabled installed-mode behavior, and independent audit/component scheduling after downstream wiring. This task changes no existing implementation, public BudgetPort, native/reopen logic, schema, frozen tracker or prerequisite test.
- **Open separate gate:** the historical search cancellation timing failure remains unresolved. Neither this review nor the supplied 102-case controller run accepts that historical failure or completes connected/Phase 1 qualification.

## Quality verdict

**Approved for Task 1, with the two nonblocking qualifications above.** The implementation cleanly separates issuance, on-loop quiescence/accounting validation and SQL-thread native validation, and the focused tests exercise real owner lifetimes. Downstream and historical connected gates remain independent.
