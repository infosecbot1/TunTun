# Shared budget closing capture: source-only repair plan

Implementation update: ROOT released exactly the three Python paths below after reviewing this proposal and completing its authoritative three-case RED. The source repair is now implemented in those three paths; the rest of this document records the original proposal and baseline. Read-only source/diff review confirms the six nonclosing parameter IDs and oracles remain, while the new three-scenario parent/probe retains the actual cleanup failure and observes the genuine manager finish exception independently. Exceptions are checked by exact identity and `args`, without regex matching notes. Shared owner/capture guard hashes remain unchanged, and no common database/helper or production bodies were edited. No Python execution, tests, lint, or formatting commands were run by this task; ROOT owns GREEN and all static checks. Source completion here is not a passing-runtime claim.

Frozen implementation SHA-256 values before ROOT verification:

| File | SHA-256 |
| --- | --- |
| `tests/integration/search/test_search_status_budget_writes.py` | `21fd07141ef08c20da745bdf0fa74f4670b76815772673a500d3989b719d1ccb` |
| `tests/fixtures/search_shared_closing_capture_probe.py` | `30af11a0dd80710d9a19315f72e7d3cda552e979190983820b4eb7b3e41d9926` |
| `tests/integration/search/test_search_shared_closing_capture_faults.py` | `af128d37feae33cf4b757d005d232f489b9615f8425c93c2d5df1c5018a4b1cf` |

Status: proposal only; ROOT owns runtime verification and has not released source edits. This task read source and existing evidence and writes only this report. No Python, tests, lint, formatting, Git writes, dependency, network, robot, VPN, or installed-state commands were run. The existing `.superpowers/sdd/shared-capture-expanded-terminal.json` reports 61 passed, then failure and teardown error for `rolled_back-closing`; this is existing evidence, not a new run or a GREEN claim.

ROOT subsequently reported its fresh authoritative three-case baseline: command `dab8db`, session `88077`, exit 1, three failures plus three teardown errors in 2.23 seconds. All three reached the actual finish `SafetyBlockedError(provider_operations_unproven)`, caused by `operation_coverage_unproven`, after their original testcase oracles completed. ROOT also reports its prior frozen 103-test gate and lint passed, runtime is now idle, and source release remains pending full proposal review. These are ROOT's results; this planning task ran no runtime commands.

All paths below are relative to `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

## Scope and cause

Exactly three cases request real handoff cleanup against `_NoResources`, which deliberately raises `AssertionError("these fixtures never claim resource cleanup")`. `handoff.failed` drains the real cleanup task and adds the cleanup failure to the provided primary's notes. The tracker remains faulted. Normal `_owner` exit reaches real `close_search_subject_capture`, whose actual SessionManager/TurnCoordinator finish task raises `SafetyBlockedError("turn_safety_blocked:provider_operations_unproven")`. Capture retains that exact exception/task and custody; the database finalizer refuses shutdown. These are intentional sticky failures requiring process containment.

Move only these cases:

| Existing caller and parameter | New child scenario |
| --- | --- |
| `test_resume_requires_current_deciding_body_and_unsuperseded_ack[rolled_back-closing]` | `rolled_back_closing` |
| `test_resume_requires_current_deciding_body_and_unsuperseded_ack[committed-closing]` | `committed_closing` |
| `test_resume_rechecks_exact_committed_ack_after_read_exit[closing]` | `committed_read_exit_closing` |

Keep these six cases in their current normal owner/database fixture path, under the same names/parameter IDs:

- First caller: `rolled_back-foreign_task`, `committed-foreign_task`, `rolled_back-copied_record`, `committed-copied_record`, `committed-superseded`.
- Second caller: `superseded`.

## Exact proposed patch files and beforeimages

1. Modify `tests/integration/search/test_search_status_budget_writes.py`: remove the two closing parameter rows from the first caller and only `closing` from the second caller. Remove the now unreachable closing branches, `cleanup` variables, and closing-only `finally` blocks; preserve all remaining preparation, refresh, foreign-task drain, read-exit, exception, source, snapshot, cursor, and count assertions. Keep the one-value `fence` parametrization to preserve `[superseded]`. No modifications to `_database_at`, `_Database`, or other common helper bodies in this file.
2. Add `tests/fixtures/search_shared_closing_capture_probe.py`: the three child scenarios, native owner/capture/database lifecycle custody checks, and module entry point described below.
3. Add `tests/integration/search/test_search_shared_closing_capture_faults.py`: one synchronous parent caller, `test_shared_budget_closing_retains_database_until_exact_child_exits`, parametrized by the three scenarios above.

ROOT has already saved the first file's 1,736-line beforeimage at `.superpowers/sdd/shared-closing-before/test_search_status_budget_writes.py` and confirms it matches current SHA-256 `844056c410c358a475b7e1b54825fdc99d8a3a97db6160fda85216aa4761dc49`. Reuse that authoritative beforeimage. Record absent-before status for both proposed new files in the same beforeimage manifest; this task's read-only existence checks confirmed both absent. Recheck before source release; do not overwrite concurrent work.

No edits proposed to shared owner, shared capture, database fixture, production, or existing shell probes. Read-only guard hashes at proposal time:

| Guard file | SHA-256 |
| --- | --- |
| `tests/fixtures/search_status_owned.py` | `d00c915034c012a607822e625637e698a4047f784a1414ceb6b682c782da3fcd` |
| `tests/fixtures/search_subject_capture.py` | `1967d519e3debb8a412ae5c59e55142ca0bfcb80ecccad491eb5eb7e6db9ec45` |
| `tests/fixtures/search_workflow_shell_capture_probe.py` | `09fb39b8e88d7af82598b6cf5091aba69621880d047993f4da00e13786cf90ff` |
| `tests/integration/search/test_search_workflow_shell_capture_faults.py` | `f26a2471ea1d9dcc3226d4345b1840046454e2f2b273a21450da487557896015` |

## New child probe recipe

Reuse imports/helpers, not a copied owner or database implementation:

- Import the budget test module as `budget` for `_database_at`, `_DATABASE_CUSTODY`, `_NOW`, `_owner`, `_ready`, `_request`, `_prepare`, `_reserve`, `_rolled_back`, `_source_inserts`, `_snapshot`, `_cursor`, `_assert_bound`, and `AsyncUnitOfWork`.
- Import `tests.fixtures.search_subject_capture as support`, `catalog` from `tests.fixtures.budget`, and `_database_roots` from `tests.fixtures.search_capture_fault_probe`.
- Use actual `FakeClock(budget._NOW)`, `BudgetEvidenceService(b"e" * 32, "budget-evidence-v1", clock)`, and `catalog.__wrapped__()` as in the existing child probes.
- Import actual `CoverageFaultCode`, `_SearchOperationClosed`, `SafetyBlockedError`, `pytest`, and ordinary module-entry/process libraries. No synthetic replacements of cleanup, finish, tracker, resource, source, or transaction behavior.
- Define module-global `_PROBE_ROOTS: list[object] = []`; keep exact roots through normal interpreter exit.

Suggested helper boundaries: `_pre_resume_closing_oracle(database, owner, outcome)`, `_read_exit_closing_oracle(database, owner, monkeypatch)`, `_probe(scenario, root)`, and `main()`. Oracle helpers operate inline in `_probe`'s actual owner task. They return the actual cleanup object plus frozen rows/cursor/native-original witnesses; do not enter or finalize a replacement owner.

### Setup and exact object linkage

In `_probe`, enter `_database_at(root)` explicitly with `__aenter__`; select the unique custody item by `item["factory"] is database.factory`. Hold the context, database, custody, engine, pool, factory, and process lease in `_PROBE_ROOTS`, and call existing `_database_roots`.

Enter unchanged `budget._owner(database, clock, catalog.__wrapped__(), evidence)` explicitly in the same async task. Find its unique capture by identity in `support._CAPTURE_FIXTURE_CUSTODY`, filtering `item.database is database and item.record is owner.record and item.originals is owner.originals`. This avoids adding a capture field to the shared `_Owner` API. Assert exact capture/owner subject, originals, handoff tracker, coordinator tracker, admission/current-session, bridge subject source, context, and record relationships; retain owner context, owner, capture, record, tracker, sessions, provider, context, subject, source, and admission. Assert all setup originals are terminally released and distinct from owner originals.

### First caller's two closing oracles

Copy only the existing closing branch's behavior into `_pre_resume_closing_oracle`:

1. `await budget._ready`; create actual request. For `rolled_back`, call `_rolled_back` unchanged (its genuine post-source failure, rollback, source count/ID, native outcome/exit, snapshot and cursor checks remain active). For `committed`, `_prepare` and `_reserve` unchanged.
2. Read `_status_reservation_attempt` before closure; assert retained permit identity and exact requested outcome, as the original caller does. Retain the actual reserve original, permit, request, reservation ID, and original native outcome. Assert that original is terminally released, has `exit_complete`, and native state is the scenario's outcome.
3. Request closure using `owner.handoff._request(owner.record, "error")`. Immediately retain returned cleanup and its actual owner task in `_PROBE_ROOTS`; append that exact task once to `database.additional_cleanup_tasks` as probe-local custody bookkeeping. Do not create a substitute cleanup task or wrap `_request` globally.
4. Freeze `before = await budget._snapshot(database)`, `prior = budget._cursor(owner)`, and `original_count = len(owner.originals)` at the original location, after closure request and before resume.
5. Under unchanged `_source_inserts`, require actual `_SearchOperationClosed` from `_resume_reservation(handoff=owner.handoff, record=owner.record)`; the expected-exception scope contains only that call. Assert `inserts == []`, unchanged owner-original count, full snapshot equality, and exact cursor equality. Preserve these checks before draining cleanup.
6. Retain original `RuntimeError("test close fence")` as the cleanup-drain primary, and call actual `handoff.failed` once in the original closing `finally` position. Keep the primary and its notes in `_PROBE_ROOTS`. Never raise it as a substitute for the genuine finish failure.

### Second caller's closing read-exit oracle

Copy the existing closing branch into `_read_exit_closing_oracle`:

1. Preserve `_ready`, `_request`, `_prepare`, `_reserve`, initial `_assert_bound`, `original_count`, saved actual `AsyncUnitOfWork.__aexit__`, and `observed_exits`.
2. The scoped `fence_after_actual_exit` must first await the saved real `__aexit__`. Only for identity membership in `owner.originals[original_count:]`, assert native `exit_complete`, append the exact original, then request real closure. Immediately retain/register that exact cleanup/owner task as above. Return the real exit result unchanged. Never return a fabricated transaction result or install the fence across teardown/snapshot verification.
3. In `monkeypatch.context`, install only that exit wrapper and use unchanged `_source_inserts`; require actual `_SearchOperationClosed` from resume. After the patch exits, retain original `len(observed_exits) == 1 and inserts == []` and full `_assert_bound(..., revision=2) == source` oracle. Preserve real signed source/binding/accounting checks inside `_assert_bound`; do not replace it with a reduced row comparison.
4. Also assert `len(owner.originals) == original_count + 1` and identity `observed_exits == [owner.originals[-1]]`, with that original terminally released and natively exit-complete. This makes the existing single-read count explicit. Freeze full pre-resume rows/cursor after initial `_assert_bound` and confirm unchanged after the rejected read. `_snapshot` and `_assert_bound` use `database.factory`, so these extra observations do not alter owner-original counts or the instrumented exit list.
5. In the original closing `finally` position, call real `handoff.failed` once with retained `RuntimeError("test read-exit close fence")`; retain the primary/notes and cleanup witnesses.

### Common failure custody and genuine finalizers

After the scenario oracle drains cleanup:

1. Require `cleanup.owner` is the exact retained task, done and not cancelled. Read `cleanup_error = cleanup.owner.result().error`; require `type(cleanup_error) is AssertionError` and exact text `these fixtures never claim resource cleanup`. Assert the completed settlement's result retains that same exception. Assert the primary notes include `additional search cleanup failure: AssertionError`. Retain the native `_Result`, cleanup error, and primary, and append this actual error once to `database.additional_cleanup_errors` in the probe. This registers the genuine cleanup failure before capture's subsequent finish failure; it does not alter shared helper semantics.
2. Require tracker fault `CoverageFaultCode.CLEANUP_REQUEST_FAILED`, `record.closing`, phase `CLEANUP_FAILED`, non-retired status, unchanged rows/cursor, and native original outcome/exit/count witnesses. The handoff legitimately clears `record.cleanup` during `finish`; keep the separately retained cleanup object/task rather than requiring a false post-finish `record.cleanup is cleanup` relationship.
3. With expected-exception scope containing **only** `await owner_context.__aexit__(None, None, None)`, require genuine `SafetyBlockedError` with exact anchored message `^turn_safety_blocked:provider_operations_unproven$`. Do not pass the synthetic primary into this finalizer: normal exit must expose the actual finish failure.
4. Require `capture.finish_task` exists, is distinct from cleanup owner, done and not cancelled; `finish.exception() is caught.value`, exact type is `SafetyBlockedError`, and `finish.result()` raises that same object. Require `capture.cleanup_errors == [finish_error]`; database cleanup errors are exactly `[cleanup_error, finish_error]`, by object identity; database cleanup tasks are exactly `[cleanup_owner, finish]`. Keep both errors/tasks in `_PROBE_ROOTS`.
5. Require `capture.body_released`, `not capture.session_finished`, capture still in exact custody, active session still exact capture admission, and all captured owner/session/source/subject/context/tracker references unchanged. Confirm sticky tracker fault, failed record phase, non-retired status, full rows/cursor/native outcome/count witnesses again. Do not clear fault, retry close, remove custody, retire status, or fabricate successful resources.
6. Save factory `_registration_closed`; call `_database_roots`. With expected-exception scope containing **only** actual `database_context.__aexit__(None, None, None)`, require `AssertionError` and identity with `cleanup_error` (the first actual retained database error). The original manager finish error remains separately retained and asserted; this earlier cleanup hold is intentional probe bookkeeping, not replacement/suppression.
7. Recheck exact task/error lists, custody identities, held lease, same engine/pool/factory, zero shutdowns, no factory closing/closed/shutdown task, unchanged registration flag, database path still present, full rows/cursor/native outcome/count witnesses, and capture retained/uncompleted. Undo the local `pytest.MonkeyPatch` only after its scoped read-exit hook has already ended. No dispose, unlink, lease release, catch-all pass, or helper reset.

`main()` validates exactly one allowed scenario and absolute existing scratch root, runs `_probe` using `asyncio.run`, then prints exactly JSON `{ "scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp() }` with flush. `_PROBE_ROOTS` remains reachable through interpreter termination. Do not use `os._exit`; do not catch proof failures in main. Emitting JSON is not enough: the parent must observe exact normal child exit.

## New parent caller recipe

Mirror `test_search_workflow_shell_capture_faults.py` with the new module/scenario/caller names. Parent imports only standard process/path/JSON libraries and pytest, and accepts only `tmp_path, scenario`; it must not request `database`, clock, catalog, owner, capture, or evidence fixtures.

Set child `PYTHONDONTWRITEBYTECODE=1` and absolute-path `PYTHONPATH` from the parent `sys.path`. Spawn `[sys.executable, "-B", "-m", "tests.fixtures.search_shared_closing_capture_probe", scenario, str(tmp_path)]` with repository-root cwd, captured text stdout/stderr, and `start_new_session=False`. Communicate with the existing 40-second timeout and 5-second kill/reap fallback. Timeout/kill always calls `pytest.fail`; no killed child can count as containment success. Require `child.poll() == child.returncode == 0`, exact JSON including `child.pid` and parent's `os.getpgrp()`, then require return code 0 after the Popen context. Assert `tmp_path/owned-budget/status-budget.db` remains a file and report normal child exit plus retained hold. Preserve stderr output. No parent cleanup of retained database material.

## RED/GREEN commands for ROOT

Run commands only under ROOT's existing bounded process-group test harness and scratch-space preflight. Prefix each child pytest invocation with `PYTHONDONTWRITEBYTECODE=1 TMPDIR=/private/tmp`, use `.venv/bin/python -B`, and disable pytest cache. The current source-only task runs none of them. ROOT's fresh baseline above already supplies three-case behavioral RED; repeating it is unnecessary.

Authoritative historical RED already exists in `shared-capture-expanded-terminal.json`. If ROOT needs each untouched beforeimage selector independently reproduced, run one selector per fresh bounded child process (a deliberate sticky test must not share a continuing pytest process):

```sh
PYTHONDONTWRITEBYTECODE=1 TMPDIR=/private/tmp .venv/bin/python -B -m pytest -p no:cacheprovider -q -x 'tests/integration/search/test_search_status_budget_writes.py::test_resume_requires_current_deciding_body_and_unsuperseded_ack[rolled_back-closing]'
PYTHONDONTWRITEBYTECODE=1 TMPDIR=/private/tmp .venv/bin/python -B -m pytest -p no:cacheprovider -q -x 'tests/integration/search/test_search_status_budget_writes.py::test_resume_requires_current_deciding_body_and_unsuperseded_ack[committed-closing]'
PYTHONDONTWRITEBYTECODE=1 TMPDIR=/private/tmp .venv/bin/python -B -m pytest -p no:cacheprovider -q -x 'tests/integration/search/test_search_status_budget_writes.py::test_resume_rechecks_exact_committed_ack_after_read_exit[closing]'
```

Expected RED is actual manager finish `SafetyBlockedError` and refusing database teardown, never a synthetic failed assertion. Before patching existing callers, a test-first parent module referencing an absent probe is merely wiring RED, not behavioral RED; do not label it containment evidence.

After source release and patch, targeted GREEN (three contained negatives plus five original pre-read negatives and one original superseded read-exit case, nine total):

```sh
PYTHONDONTWRITEBYTECODE=1 TMPDIR=/private/tmp .venv/bin/python -B -m pytest -p no:cacheprovider -q -x tests/integration/search/test_search_shared_closing_capture_faults.py tests/integration/search/test_search_status_budget_writes.py::test_resume_requires_current_deciding_body_and_unsuperseded_ack tests/integration/search/test_search_status_budget_writes.py::test_resume_rechecks_exact_committed_ack_after_read_exit
```

Then proportionate regression command:

```sh
PYTHONDONTWRITEBYTECODE=1 TMPDIR=/private/tmp .venv/bin/python -B -m pytest -p no:cacheprovider -q -x tests/integration/search/test_search_status_budget_writes.py tests/integration/search/test_search_shared_closing_capture_faults.py tests/integration/search/test_search_workflow_shell_capture_faults.py tests/integration/search/test_search_subject_capture_fixture.py tests/integration/search/test_search_subject_capture_fixture_faults.py
```

ROOT should decide whether its original expanded selector set already supplies this coverage before adding redundant runs. Record exact exit status, counts, child stderr, and retained scratch artifacts. Recheck guard hashes and reviewed source diff; no shared owner/helper/database changes are part of this proposal. A new unrelated failure is separate evidence, never justification for broadening this repair or weakening these oracles.
