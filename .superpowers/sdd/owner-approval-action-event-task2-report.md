# Action-event Task2 implementation report

Status: nine root-authorized source/test files FROZEN for independent review. Full compatibility gate session **26819 TERMINAL: 151 passed, one assembly expectation failure**; the subsequently authorized ninth-path correction passes both affected assembly tests (73026 → ce9a82). This is not Task3 identity SQL acceptance or whole approval-read completion.

## Implemented scope

- Mandatory typed history collaborator on all eleven coordinator constructor sites (inventory rechecked, output 138de0); production and SQL fixture use the actual accepted repository and commitment signer.
- Initial request/event-state preflight before new grant consumption; local decision after persisted receipt and mark-executed, before audit; external decision after exact pending claim creation, before prepared audit/commit.
- Original immutable decision checks on existing receipt/claim replay, completion entry, finalization, and fresh ambiguous cleanup. Cleanup preserves primary cancellation/error and its established cleanup-error note/chaining behavior; no event replacement or finalizer record.
- Local executor normalizes exact plain provider receipts to the accepted carrier and validates carrier/enrollment shape; coordinator requires the carrier and exposes only public receipts. Identity create is local, exact IdentityActionDraft with a real returned UUID; all other local actions require null enrollment.
- Accepted identity provider registered with the actual enrollment service and receipt factory before registry sealing. Actual generated enrollment/rollback integration remains Task3.
- Added real-SQL closure-before-consumption denial and missing/bad-original cleanup witnesses; unit completion/finalizer/cleanup ordering and carrier bypass checks. Scripted history collaborators verify supplied relationships rather than granting authority. Real SQL witnesses use the real signer, repository, auth service, and private synthetic fixture.

## TDD evidence and fixture qualifications

Commands below ran from the authoritative worktree with `.venv/bin/python -m pytest`; no real-system operation or dependency installation.

1. Production-path RED before implementation:
   `.venv/bin/python -m pytest tests/integration/actions/test_owner_approval_action_history.py::test_external_acceptance_is_signed_before_any_dispatch_and_never_replaced -q --tb=short`
   Session 74951 → a4912d: exit 1, one failure, 1.95s. Actual expected decision row absent (zero versus one); not an import/fixture failure.
2. Minimal mandatory-constructor scaffold ordering run:
   `.venv/bin/python -m pytest --noconftest tests/unit/actions/test_approval_history_coordinator.py -q --tb=short`
   69364 → d584ea: eleven failures. Nine behavioral hook/carrier failures; two invalid pre-existing ambiguous-claim fixtures lacked required finished_at and **are not counted as RED**. Corrected only the owned fixture to provide finished_at for ambiguous/succeeded states.
3. Genuine corrected ordering/carrier RED:
   `.venv/bin/python -m pytest --noconftest tests/unit/actions/test_approval_history_coordinator.py tests/unit/actions/test_executor.py::test_action_executor_runs_local_provider_in_exact_caller_uow -q --tb=short`
   78896 → 2cde21: exit 1, twelve behavioral failures, 1.13s. Missing/misordered history and unsupported carrier, including actual executor returning plain receipt instead of carrier; no constructor errors.
4. Initial four-module GREEN: executor/coordinator/external-coordinator/ordering module, 23645 → 709693: 70 passed, 1.19s.
5. Initial real action-history module GREEN, 59580 → 354c0c: 12 passed, 11.61s.
6. Expanded unit GREEN:
   `.venv/bin/python -m pytest --noconftest tests/unit/actions/test_executor.py tests/unit/actions/test_coordinator.py tests/unit/actions/test_external_coordinator.py tests/unit/actions/test_approval_history_coordinator.py -q --tb=short`
   26083 → d98f3d: exit 0, 84 passed, 2.44s.
7. Expanded real SQL GREEN:
   `.venv/bin/python -m pytest tests/integration/actions/test_owner_approval_action_history.py -q --tb=short`
   18705 → 798036: exit 0, 16 passed, 25.35s. Includes valid/bad retained closure causing zero consume/dispatch, and missing/bad original event during fresh cleanup preserving the primary cause and sent claim. Existing LangGraph warning retained.

Supplemental negative tests added after initial implementation are regression coverage, not separately claimed test-first RED. Original normalized AuthContext value semantics preserved; no allocation-identity demand added.

## Current final gates

Frozen full gate command:
```sh
.venv/bin/python -m pytest tests/unit/actions/test_executor.py tests/unit/actions/test_coordinator.py tests/unit/actions/test_external_coordinator.py tests/unit/actions/test_approval_history_coordinator.py tests/integration/actions/test_owner_approval_action_history.py tests/integration/actions/test_external_execution.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_read_runtime.py tests/integration/identity/test_production_container_wiring.py::test_production_container_exposes_action_memory_runtime_and_facades tests/contract/test_dependency_direction.py -q --tb=short
```
Started b43273, session 26819 → 6103a1 exit 1: **151 passed, one failed, one existing LangGraph warning, 83.14s**. Sole failure is the unchanged assembly test at test_production_container_wiring.py:1476: its exact provider-set expectation omits the now-required identity.enroll and identity.enrollment.cancel registrations. No edit to that unowned module; reported to root for exact scope handoff. All other selected tests, including dependency direction, passed. Root explicitly confirmed both owner runtime modules and the unchanged exact assembly test. No live handles remain.

Strict command:
```sh
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-owner-approval-action-event-task2-mypy apps/core/src/tuntun_core/services/actions/executor.py apps/core/src/tuntun_core/bootstrap/action_memory.py
```
Initial 25271 → 1271e7 pass; final frozen run 97777 → fc6520 exit 0, two source files clean. Existing unused LocalAuthentication configuration note remains.

Final exact eight-file Ruff check and `ruff format --check` (paths below): b9c5ab exit 0, all checks passed, eight already formatted. Earlier import/style diagnostics were mechanically corrected; initial output 7d5410 was truncated and is not a complete diagnostic transcript. Final two long SQL literals were split into identical adjacent strings before freeze.

Self-review: read complete before-relative executor diff (50adc6), checked every hook and preserved exception handling; constructor inventory confirms all eleven actual calls. No edits outside eight released paths plus this report. Accepted dependency sources remain unchanged. Beforecopies are preserved, not overwritten.

## Frozen SHA256 manifest

```text
7ef333ec1ef0e84440cd540bd21c01e43036341e9b0b5cc6f5626443733fd57f  apps/core/src/tuntun_core/services/actions/executor.py
26b46d96918d1185e6571ef876d7041b848cb70db5791a1b3cc414d3b9ddc760  apps/core/src/tuntun_core/bootstrap/action_memory.py
18c5db2ab5a85eb99a0ef826a036d6f288f049aab4859e658e615ce867ab16a9  tests/unit/actions/test_coordinator.py
7e785af3dc4eef5f3eb1157fb71a6ca16f200d5e124c4f27bb8b394bbc898c58  tests/unit/actions/test_external_coordinator.py
435055e561dffa66e458783c3023a204c47942ea256a2508d4986e49d7bf2493  tests/unit/actions/test_executor.py
94b3e5f0c552a89f9b7207faf58391c69d247fe5bc2cfae639e03abcb1d9c930  tests/integration/actions/test_external_execution.py
20cb7c5c135402fa1ec4ce5d28597a54c6cb424775fbbd553209296fc29c1f4f  tests/integration/actions/test_owner_approval_action_history.py
90dfc59d05ea10faa66ae5b5730cf6556a893abf72c0af32f84b9a216e2b2b64  tests/unit/actions/test_approval_history_coordinator.py
```

Remaining concrete gate issue: exact assembly provider-set expectation requires a scoped update outside the eight owned paths. Independent review and a green corrected assembly gate remain required. Actor-revocation closures, Task3 real enrollment evidence/rollback, and remaining approval reader integration are separate unfinished tasks.

## Authorized ninth-path correction — terminal and refrozen

Root expanded ownership only to `tests/integration/identity/test_production_container_wiring.py`, preserving beforecopy 4ca98e1d… and verifying all nine beforecopies (root 07e336). Updated its shared expected provider set with identity.enroll and identity.enrollment.cancel. Added narrow assembly assertions for exact accepted IdentityLocalActionProvider, database-local/not-applicable registration, actual identity_services.enrollments identity, and actual production action_receipts identity. No production change; all original eight hashes remain identical (053ebc). The inherited expectation issue above is now resolved.

Exact commands:
```sh
.venv/bin/ruff check tests/integration/identity/test_production_container_wiring.py
.venv/bin/ruff format --check tests/integration/identity/test_production_container_wiring.py
.venv/bin/python -m pytest tests/integration/identity/test_production_container_wiring.py::test_production_container_exposes_action_memory_runtime_and_facades tests/integration/identity/test_production_container_wiring.py::test_production_container_build_registers_timer_provider_once_on_action_registry -q --tb=short
```
27ad14: Ruff passed, one file already formatted; pytest session 73026 → ce9a82 exit 0: **2 passed, one existing LangGraph warning, 6.17s**. All handles terminal. Per root instruction no author repetition of full 152-case gate after this test-only correction; root owns fresh broader verification.

Ninth final hash (in addition to the unchanged eight above):
```text
4bd875dae4324f53f97d25a163dd9f6b1f8efc3328dca4a2edb7143b95595131  tests/integration/identity/test_production_container_wiring.py
```
All nine files frozen. No known remaining Task2 implementation defect; independent review/root final verification pending. Original eight beforecopies independently rechecked with `shasum -a 256 -c .superpowers/sdd/owner-approval-action-event-task2-before.sha256` (38c2c9, all OK before manifest expansion).

## Independent-review M1/M2 test-only correction

Root reported its full post-assembly gate 31167 → 9bb0ab terminal: 153 passed, one inherited warning, 114.70s. Independent Task2 review approved production/spec with two minor evidence corrections. Root released only `tests/integration/actions/test_owner_approval_action_history.py` for them; all other eight paths remain frozen and unchanged.

Exact corrective diff: removed the two stale authoring-only docstring lines (now a one-line behavioral module description); added eight assertions/operations to the existing canonical-format-0 `legacy` branch. It issues a distinct real confirmed retry grant, proves initially unconsumed then consumed, executes through retained-receipt replay, requires the same receipt, retains exactly one total provider invocation, and asserts zero event rows after replay. No production change or new authority fixture. This extends an existing positive witness; it is not claimed as a new source-failure RED.

```sh
.venv/bin/ruff check tests/integration/actions/test_owner_approval_action_history.py
.venv/bin/ruff format --check tests/integration/actions/test_owner_approval_action_history.py
.venv/bin/python -m pytest tests/integration/actions/test_owner_approval_action_history.py -q --tb=short
```
797cbd: Ruff passed, one file already formatted; session 16434 → 3cc1b7 exit 0: **16 passed, one existing LangGraph warning, 18.40s**. No live handles. Corrected test frozen; reviewer rereview remains required.

Replacement manifest entry (supersedes the earlier 20cb7c5c… entry only):
```text
90a48efb957e95309594196fae67f8dfa59209db48ae50c0ab83f4c3a0234f41  tests/integration/actions/test_owner_approval_action_history.py
```
