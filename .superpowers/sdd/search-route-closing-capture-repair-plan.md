# Route and start-replay closing capture repair plan

Source-only proposal. This task writes only this report; no Python/source edits, runtime, imports, tests, lint, formatting, Git operations, external services, or subagents. ROOT owns exact-case RED and source release. ROOT reports expanded gate `a77d8a`, session `24529`, exit 1: 129 passed, then `test_committed_read_exit_rechecks_exact_retained_route_attempt[closing]` failed and errored during teardown with actual capture-manager `SafetyBlockedError`. No new passing-runtime claim is made here.

Paths are relative to `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

## Complete explicit-cleanup inventory

The two source files contain four `_request` call sites expanding into five tests. Searches also covered direct `handoff.failed`/`close`, cleanup assignment, and drain helper calls; no other explicit operation-cleanup request occurs in these two modules.

| Original test selector | Trigger | Proposed child scenario |
| --- | --- | --- |
| `test_search_status_route_writes.py::test_committed_read_exit_rechecks_exact_retained_route_attempt[closing]` | Real adapter read original exits; exit wrapper calls `_request(record, "error")` | `route_committed_read_exit_closing` |
| `test_search_status_route_writes.py::test_route_lookup_requires_current_unsuperseded_deciding_body[rolled_back-superseded]` | Genuine rolled-back route forbids refresh; after proving rejection/retained rollback, explicitly requests error cleanup | `route_rolled_back_superseded` |
| Same route lookup caller `[rolled_back-closing]` | Genuine rolled-back route, then explicit error cleanup | `route_rolled_back_closing` |
| Same route lookup caller `[committed-closing]` | Genuine committed route, then explicit error cleanup | `route_committed_closing` |
| `test_search_status_start_replay.py::test_real_close_between_owner_lookups_fences_delivery_after_full_read_exit` | Actual worker verification pauses for loop-side `_request(record, "stop")`; second owner lookup rejects after actual read exit | `start_close_between_lookups` |

The route caller retains `[superseded]` for the read-exit test, and lookup retains `[rolled_back-foreign_task]`, `[committed-superseded]`, `[committed-post_plan]`, `[committed-answering]`, `[committed-foreign_task]`: six normal variants unchanged in substance and parameter identity. In particular, `[committed-superseded]` does **not** request cleanup. The rolled-back superseded case **does** request cleanup and cannot remain in normal fixture teardown merely because its ID is not `closing`.

The route `test_rolled_back_route_attempt_blocks_plan_publication` calls `_close_originals_and_drain_cleanup(..., None)`, so it closes originals only. Other route callers without an explicit request remain in normal execution. Start `_case` conditionally drains an already-existing `record.cleanup` for every caller; only the one identified start test explicitly creates one. Its `test_native_unknown_or_incomplete_start_never_grants_lookup[unknown]` has a genuine unresolved status attempt and is a distinct potential custody failure, not an explicit cleanup request; inventory it separately if expanded baseline reaches it. Do not silently fold it into these five scenarios or relax pending-original checks.

## Native lifetime semantics that differ from budget closing

Route `_close_originals_and_drain_cleanup` (lines 150–177) runs inline in the actual owner task, closes **adapter-local** originals, acknowledges the route permit when originals exist, suspends the actual body/status, releases the actual producer-quiescent signal, and bounded-waits the existing `cleanup.owner`. It reads `cleanup.owner.result().error` and requires non-None. It does **not** call `handoff.failed` or `_wait`, so it does not fill `cleanup.settlement`, does not create a synthetic primary, and does not attach budget-style primary notes.

Start `_case` (lines 98–140) also runs inline, closes **start-local** originals under the existing timeout, suspends the body/status, releases the signal, and bounded-waits the existing cleanup owner. It has the same no-`_wait`/pending-settlement semantics. Its `failures` list only records exceptions in finalization operations; a successful observation of a non-None native cleanup error does not append that error or manufacture primary notes. After this drain, unchanged `_case` exits its inner `_owner`, so real capture-manager finish happens within the **same** `_case.__aexit__` call.

Production `_capture` returns native `_Result(error)` after a failed `_clean`; only `_wait` settles `cleanup.settlement`. Therefore each new probe must retain the actual cleanup owner, native result/error, and still-pending settlement without resolving/cancelling it or asserting false settlement success. Source predicts `AssertionError` with `args == ("these fixtures never claim resource cleanup",)` from `_NoResources`; ROOT's exact-case baseline must confirm each path before hard-coding that as observed evidence. Any differing native error is a review finding, not grounds for a broad exception tuple or fabricated replacement.

The actual manager finish must still produce its own done, non-cancelled task and `SafetyBlockedError` with `args == ("turn_safety_blocked:provider_operations_unproven",)`, independently proved by exact exception identity. Existing source predicts fault `CLEANUP_REQUEST_FAILED`, closing record phase `CLEANUP_FAILED`, body released, session unfinished/active, non-retired status, and retained capture custody. Do not import budget's completed-settlement or `primary.__notes__` assertions.

## Minimal proposed file changes and beforeimages

1. `tests/integration/search/test_search_status_route_writes.py`: remove only the four inventory parameter rows across the two affected callers. Remove their now-dead cleanup branches/variables while preserving each remaining test's complete body assertions. Continue calling unchanged `_close_originals_and_drain_cleanup(..., None)` in normal callers so native originals still close. Preserve the one-value `fence=("superseded",)` parameter ID. Leave `_adapter`, `_reserved_route`, `_seal`, `_persist`, `_rolled_back`, `_assert_bound`, `_close_originals_and_drain_cleanup`, `_sql`, `_writes`, and all unrelated tests untouched.
2. `tests/integration/search/test_search_status_start_replay.py`: move only the one inventoried test body to the child probe, then remove that old normal fixture test and imports used solely by it (`_SearchOperationClosed` and `_worker_loop_action`). Keep `_case`, `_start`, `_decision`, `_read`, `_read_only`, `_sql`, `_assert_read_sql`, and every other caller unchanged.
3. Add `tests/fixtures/search_route_closing_capture_probe.py`: four route oracles plus one start oracle and the differing native finalization paths below. Reuse existing source helpers; no replacement owner, capture, database, adapter, or start case.
4. Add `tests/integration/search/test_search_route_closing_capture_faults.py`: `test_route_and_start_closing_retains_database_until_exact_child_exits(tmp_path, scenario)`, parametrized by all five scenarios. No database/owner/capture fixture in the parent.

Both new paths were absent in read-only checks. ROOT should create beforeimages of the two existing caller files, and absent-before records for both new paths, in `.superpowers/sdd/route-closing-before/` before any source release. Observed hashes:

| File | SHA-256 |
| --- | --- |
| `tests/integration/search/test_search_status_route_writes.py` (1,149 lines) | `5ed9c3a8bb3ae75847076caae80b353c551aee58d68ec81abf8a6123c6166fdc` |
| `tests/integration/search/test_search_status_start_replay.py` (749 lines) | `e9a416ff86514545d7e424ef312cb487fb86b15dc6cce9de27cdde2384ec9882` |
| Guard: `tests/fixtures/search_status_owned.py` | `d00c915034c012a607822e625637e698a4047f784a1414ceb6b682c782da3fcd` |
| Guard: `tests/fixtures/search_subject_capture.py` | `5965fb24a215ac1a7b8a542fee24f7e1d998c4cb7949c76f3bfe74e4d97b6c33` |
| Reference only: current formatted `tests/fixtures/search_shared_closing_capture_probe.py` | `c275caa66ee995699ec607fd6b7e36c37ef9baebfe85be14979a1a2ddae1c724` |

No edits proposed to those guards, existing budget child probe/parent, database fixture, common helpers, or production. Snapshot guards freshly at release if ROOT has formatted since this read.

## Probe construction and preserved route oracles

Use new module-global `_PROBE_ROOTS` and ordinary `main()`/`asyncio.run`; reuse `_database_at`, `_DATABASE_CUSTODY`, `_NOW`, real `FakeClock`, `catalog.__wrapped__()`, real `BudgetEvidenceService`, and `_database_roots` as in the budget child. Import route and start modules under aliases. Enter the database context explicitly in `_probe` and retain exact engine, pool, factory, lease, database/custody/context. All actual owner and start-case entry/body/exit calls execute inline in that same `_probe` task.

For route scenarios, enter unchanged `route._owner` explicitly. Find capture uniquely by actual database, record and `owner.originals` identities in `_CAPTURE_FIXTURE_CUSTODY`; retain/check subject, context, provider, source, bridge, admission, active session, tracker/coordinator identity, and separate setup originals. Use unchanged `route._adapter`: its `originals` list is separate from `owner.originals` and capture setup originals. Retain **all three lists and exact objects** independently; never append adapter originals into owner originals or replace the adapter's factory to make counts pass.

At every real `_request` call, immediately retain exact cleanup, owner task and settlement in `_PROBE_ROOTS`, and passively append the exact owner task once to `database.additional_cleanup_tasks`. Do not patch `_request` globally; retain its actual returned object locally. No new cleanup task or substitute result.

### `route_committed_read_exit_closing`

Copy the original closing branch, including full `_reserved_route`/`_seal`/`_adapter`/`_persist` setup. Keep captured `count`, saved genuine `AsyncUnitOfWork.__aexit__`, `read_exits`, and the identity filter against adapter `originals[count:]`. Wrapper first awaits actual exit, asserts native `exit_complete`, records original, requests real cleanup, and returns the actual exit result. Restrict this hook to the same original `monkeypatch.context` around `_resume_issued`; no wrapper around finalization or later source checks.

Preserve expected rejection, `len(read_exits) == 1`, and cursor revision exactly 3. Preserve the original raw-source SQL callback that selects `runtime_settings.value_json` using `SqlSearchRouteAuthorizations._key(route.route_authorization_id)` and compares exact `canonical_bytes(route).decode()`. Do not replace it with a source-count or equality-to-an-unverified fixture. Preserve underlying genuine signed reservation construction and actual route/index writes via the existing helper bodies. Do not invent positive consent/authority evidence.

Also retain adapter count `count + 1`, identity `read_exits[0] is originals[-1]`, native read exit and terminal release, and frozen reserve/route native outcomes. Scoped `_sql`/`_writes == []` and full pre/post snapshot/cursor equality may strengthen this closing branch; they must not replace the raw-source oracle. A source `_assert_bound` call can add verification, but never substitute for existing assertions. In the original `finally` position after patch restoration, call unchanged `_close_originals_and_drain_cleanup(owner, permit, originals, cleanup)` exactly once. Native adapter list/counts/outcomes remain checked after drain and finalizers.

### The three route lookup scenarios

Copy unchanged common setup, using `_rolled_back` for both rollback cases and `_persist` for committed. Preserve `_rolled_back`'s real after-source/CAS failure seam, exact observed canonical raw source, retained `(permit, "rolled_back")`, native rollback/exit, full snapshot equality, and cursor equality. Capture the actual permit and native original/outcome without regenerating route input.

For `route_rolled_back_superseded`, before requesting cleanup keep its whole separate pre-fence proof: snapshot/cursor, `_sql`, `pytest.raises(PermissionError)` around the actual attempted `active_phase_refresh` with `sources=prior[5]`, zero writes, unchanged snapshot/cursor, and exact retained route attempt `(permit, "rolled_back")`. Only then request cleanup. Do not simulate a successful superseding acknowledgment or collapse this case into rolled-back closing.

For all three, after real cleanup request retain original `before, prior, count`, scoped `_sql`, actual adapter `_resume_issued` rejection, zero writes **and adapter-local count unchanged**, full snapshot/cursor equality. Keep the original exception acceptance scope around only resume; source paths fence through `_SearchOperationClosed("search_operation_closed")`, which can be asserted exactly after ROOT confirms native baseline, without swallowing other failures. Finally, call unchanged route drain once with the actual permit/list/cleanup, after every fault scope unwinds. Keep actual route permit input bytes, adapter count and native outcome witnesses through all later checks. No budget-style `handoff.failed`.

### Route drain and finalizers

After unchanged route drain, require exact cleanup owner done/not cancelled, actual result/error retained with exact type/args, and `not cleanup.settlement.done()`; retain settlement pending through exit. Append the genuine cleanup error once to database error custody. Capture's real finish subsequently appends its own error, so the expected order is `[cleanup_error, finish_error]` and tasks `[cleanup_owner, finish]`. Before owner finalization, require unchanged database rows/cursor/native owner and adapter counts/outcomes, sticky tracker fault, failed record phase, non-retired status, exact custody/held lease.

The expected `SafetyBlockedError` scope must contain only `await owner_context.__aexit__(None, None, None)`. Match `capture.finish_task.exception() is caught.value`, exact `args`, and the identical exception from `finish.result()`. Require actual capture errors `[finish_error]`, body released and session still unfinished/active. No synthetic primary or notes assertion.

Scope database expected exception around only actual database-context exit; it must be the exact earlier `cleanup_error`. Recheck `_database_roots`, no shutdown/dispose/unlink/release, factory registration unchanged, exact tasks/errors/root identities, full unchanged rows/cursor, both distinct original collections/counts/native outcomes, and still-pending cleanup settlement.

## Start scenario preserves the existing combined case finalizer

Enter unchanged `start._case(...)` explicitly in `_probe`, obtaining `(owner, originals)` and retaining its context. Locate exact capture by database/record/owner-originals identities. Keep start-local `originals` separate from owner/capture originals and setup originals; retain/check every original independently and do not merge lists.

Copy the original test body exactly in substance: `_start`, `_decision`, baseline snapshot/cursor, genuine saved repository `verify_started_in_uow` and handoff `_status_committed_start`, and `lookups`, `verified`, `delivered` collections. In the actual loop-side `request_close`, capture the return of `_request(record, "stop")`, retain its real task/settlement, append task to database custody, and assert closing. Preserve `_worker_loop_action(request_close)` so close happens on the loop during actual worker verification; do not replace it with post-read close or another owner task.

Keep the wrapper calling real verify **before** `verified.append(True)` and pause. Keep second lookup's `verified == [True]` and native local-last-original `exit_complete` assertion before real lookup. Preserve all `_read_only` tripwires, SQL instrumentation, original `_SearchOperationClosed` rejection around `delivered.append(await _read(...))`, `len(lookups) == 2`, `delivered == []`, `_assert_read_sql`, and complete snapshot/cursor equality. Add exact rejection args only outside the exception scope. Retain actual start token/key/tuple, original committed-start native outcome, decision original and read original; assert local count increases by exactly one for read and all native originals release without modifying any flags.

Do **not** manually run route drain or `handoff.failed` here. With all read/worker/monkeypatch scopes restored, scope expected `SafetyBlockedError` solely around `await case_context.__aexit__(None, None, None)`. This invokes real start-local close/drain, then real owner/capture finish. Require the caught exception is exactly actual capture finish task's exception, correct type/args, done/not cancelled, and repeated `finish.result()` exposes that same object.

Only now inspect actual cleanup owner result: done/not cancelled, exact native error/args, and pending cleanup settlement. At this point genuine capture already registered `finish_error`; assert `database.additional_cleanup_errors == [finish_error]` **before** passively appending observed actual `cleanup_error`. Final order is `[finish_error, cleanup_error]` and task order remains `[cleanup_owner, finish]`. This ordering faithfully preserves unchanged `_case`; do not reorder the list, intercept manager finish, or pretend cleanup error was registered earlier. Keep both errors and exact roots in `_PROBE_ROOTS`.

Database finalizer therefore must raise the exact **finish_error** (`SafetyBlockedError`), not the cleanup error; independently retain/assert both. Recheck actual start-local and owner/setup original objects/counts/outcomes, real cleanup task/result/pending settlement, unchanged rows/cursor, failed tracker/record, active unfinished captured session and exact provider/context/source roots, held engine/pool/factory/lease, and zero shutdowns. Do not require primary notes or settlement completion. A finalizer error before genuine finish is a failed probe, never equivalent expected success.

## Exact-child parent and baseline/verification handoff

Mirror existing shared-closing/shell parent process protocol with new module name and five scenario IDs: current Python executable with `-B`, bytecode disabled, absolute inherited `PYTHONPATH`, repo-root cwd, `start_new_session=False`, text stdout/stderr, 40-second communicate bound and 5-second kill/reap failure fallback. Require exact return code 0 plus exact JSON `{scenario, pid: child.pid, pgid: os.getpgrp()}` after `asyncio.run` returns, then return code 0 after the Popen context. Preserve stderr; require scratch database file still present. Keep `_PROBE_ROOTS` reachable to normal interpreter exit. A timeout, killed child, missing/extra output, assertion failure, or wrong PID/group never passes. No `os._exit` or explicit database cleanup.

ROOT should baseline these exact five selectors against untouched source before release, using its existing bounded process-group harness, scratch preflight, `PYTHONDONTWRITEBYTECODE=1 TMPDIR=/private/tmp .venv/bin/python -B -m pytest -p no:cacheprovider -q`, and one independently bounded process per sticky selector when needed:

```text
tests/integration/search/test_search_status_route_writes.py::test_committed_read_exit_rechecks_exact_retained_route_attempt[closing]
tests/integration/search/test_search_status_route_writes.py::test_route_lookup_requires_current_unsuperseded_deciding_body[rolled_back-superseded]
tests/integration/search/test_search_status_route_writes.py::test_route_lookup_requires_current_unsuperseded_deciding_body[rolled_back-closing]
tests/integration/search/test_search_status_route_writes.py::test_route_lookup_requires_current_unsuperseded_deciding_body[committed-closing]
tests/integration/search/test_search_status_start_replay.py::test_real_close_between_owner_lookups_fences_delivery_after_full_read_exit
```

Quoted selectors are required in shell commands to protect brackets. Source predicts actual manager-finish failure for all five, but only ROOT's new exact baseline can establish their runtime behavior; existing expanded evidence proves only the first encountered case. Once ROOT releases edits and they are handed off, targeted GREEN is five child probes plus six retained normal route variants (11 total):

```sh
PYTHONDONTWRITEBYTECODE=1 TMPDIR=/private/tmp .venv/bin/python -B -m pytest -p no:cacheprovider -q -x tests/integration/search/test_search_route_closing_capture_faults.py tests/integration/search/test_search_status_route_writes.py::test_committed_read_exit_rechecks_exact_retained_route_attempt tests/integration/search/test_search_status_route_writes.py::test_route_lookup_requires_current_unsuperseded_deciding_body
```

Then ROOT's proportionate module gate should include the full route and start replay files, new parent, existing budget closing parent, and prior capture gates (or its expanded selector set if already covering these). Preserve precise failure classification if a separate UNKNOWN/pending original case fails. No runtime/static commands run by this planning task, no helper reset or exception weakening, and no source release presumed.
