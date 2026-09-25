# Owned route writer implementation — frozen terminal handback

2026-09-23. Bounded source reviewed; author gates terminal, integrated acceptance OPEN. Full Phase1 and
the later wiring/start/receipt/lifecycle/Gate B work remain active. Sole runtime
is explicitly returned to root by the final handback below. No Git writes,
installs, network, installed DB/credentials or children used by this writer.

## Authority and captures

Read exact runtime handoff a93139ac and implementation brief 86fc641b, adopted
route retry report/adjudication, source-writer interfaces/adjudication, blueprint
4/6/10. Applied systematic-debugging, TDD and verification skills; independent
review is coordinated by root at frozen handoff, not by additional writer children.

All nine handoff source hashes independently matched in 0e8b1f. Exact byte copies
are under `search-status-route-writer-implementation-before/`; shell cp is used
only for before-image capture. Authored source/test/report edits use apply_patch.
`search-status-route-writer-implementation-dirty-before.patch` captures complete
preexisting tracked production context, not a clean-tree baseline. Five existing
test before-images were captured in c9e879 before caller migration. Unrelated
dirty work is preserved. Exact final manifests/deltas are recorded in the freeze below.

## Terminal execution ledger

Every Python/SQL command is serial; an ongoing session is polled by its exact
handle without restart. Commands use the existing worktree `.venv` only. All
pytest commands below append `--tb=short` and have the inherited LangChain
allowed_objects deprecation warning unless stated otherwise.

- 78016 / ccce65, terminal 1: `pytest -q tests/integration/search/test_search_status_route_writes.py -k 'generic_route_issuance or route_source_index_current'`:
  2 failed, 50 deselected, 1.71s. Generic unsealed bind_route is genuine RED;
  missing status_route is an interface prerequisite, not product behavior proof.
- 25214 / 1c0296, terminal 1: same command; 1 failed, 1 passed, 50 deselected,
  1.13s. Generic bypass closed; adapter status keyword still prerequisite failure.
- 43232 / 724ddc, terminal 1: `pytest -q tests/integration/search/test_search_status_route_writes.py -k 'route_source_index_current or source_insert_then_cas'`:
  2 failed, 50 deselected, 1.14s. Real owned reservation positives reach explicit
  fail-closed owned writer boundary; genuine insertion remains unimplemented.
- 14960 / d95911, terminal 1: `pytest -q tests/integration/search/test_search_status_route_writes.py`:
  import failure, not behavioral RED. New route import exposed existing
  status_writes -> conversation -> provider-route cycle; SearchCloseReason is
  annotation-only and moved under TYPE_CHECKING in the owned status module.
- 83155 / 4868db, terminal 1: same full core command; 48 passed, 4 failed, 38.37s.
  Two genuine continuation failures: decoded canonical contract tzinfo compares
  equal to UTC but is not the repository's exact UTC singleton. Normalize source
  issued_at at the repository call boundary, preserving canonical bytes/times.
  Two draft fixture defects are documented below.
- 46020 / 55c85f, terminal 0: `pytest -q tests/integration/search/test_search_status_route_shell.py`:
  40 passed, 36.81s. Includes real post-BEGIN entry failure plus one-shot native
  close fault in BOTH write and committed-read wrappers, before caller delivery.
- 36086 / f66143, terminal 0: `pytest -q tests/integration/search/test_search_status_route_writes.py tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_bridge_transactions.py`:
  127 passed, 44.93s. Core52 and migrated mechanics gates after fixture corrections.
- 11246 / a74be5, terminal 1: `pytest -q tests/unit/search/test_mode_policy.py`:
  6 failed, 24 passed, 0.57s. Genuine old policy behavior RED: one entry timestamp,
  arbitrary-ID release, unconditional fake-failure release, all three denied
  results incorrectly accepted/misclassified. Decision-only doubles do NOT prove
actual status/transaction outcomes or authorized financial release.
- 65710 / 9bae47, terminal 0: same policy unit command; 30 passed, 0.34s after
  required forwarding, exact BudgetReservation checks, denial stop and timing fix.
- Ruff initial 4d7dc7, terminal 1: 58 formatting/import/fixture re-export issues
  and explicit primary rethrow style; no claim of static success yet.

## Draft fixture corrections explicitly adjudicated by root

The accepted bridge intentionally blocks every new mutation while a completed
rollback remains the latest attempt. The draft rolled_back/superseded case tried
to issue a new refresh anyway. It now asserts that issuance rejects without SQL
or cursor changes, retains the genuine rollback token, then invokes genuine
close and proves continuation rejection. Committed supersession remains tested.

The committed post_plan case correctly rejected continuation while suspended,
then its shared lifetime finalizer incorrectly finished a suspended body. After
all rejection/snapshot/no-SQL assertions, it now resumes the exact genuine plan
only for normal lifetime teardown. No candidate/phase/owner/cleanup proof is faked.

## Scope and coverage separation

Seven production files only: immutable route payload and handoff issuance/lookup;
source factoring/atomic callback; repository bind/read verifier and route-bound
reserved refresh; lexical original write/read shells; policy forwarding, truthful
denial, post-reservation issuance and actual rollback-only abandonment; workflow
mandatory owner forwarding. No compatibility defaults or public retry added.

Pure mode-policy tests use a named decision-only subclass whose persistence seam
records ordinary route values. Opaque owner sentinels there never mint capabilities
or claim genuine transaction outcomes. Actual timing/abandonment source proof is
the separately prepared `test_search_status_route_policy.py`, transferred under
root handoff af597a0c after verifying draft43494349 and capturing its before-image.
Its original20 cases passed initially; that initial pass is NOT claimed as RED.
An added genuine release-worker cancellation case obtained RED then GREEN.

Predecessor migration0022 fixture uses the same extracted route source kernel in
its actual original transaction, before existing genuine consume/commit. No fake
status admission is introduced before the coverage barrier. Full persistence62
including both257 paging cases was rerun after this fixture migration, as recorded below.

## Additional terminal evidence (chronological)

The executable prefix for every pytest command is exactly `.venv/bin/pytest -q`.
Test filenames below are relative to `tests/integration/search/` unless qualified.
All append `--tb=short`; durations and handles are observed, not estimates.

- 29802 / 73e1e9: source-aware mypy seven files, exit1, five missing-keyword
  diagnostics: workflow handoff status (preexisting), bootstrap SearchBudgetService
  status/repository (preexisting), bootstrap route adapter status/repository (new
  mandatory caller dependency). No ignore/default/new bridge supplied.
- 57995 / 1f245f: core `-k handoff_rejects_invalid_sealed`, exit1,
  7failed4passed52deselected6.69s. Genuine malformed/noncanonical/IDs/admission
  pre-mint RED. 60254 / c6c7b1 same command exit0,11passed52deselected7.16s.
- 74938 / 4d91be: core `-k initial_route_bind`, exit0,
  3passed63deselected2.75s; genuine inversion/future/expired inputs reject.
- 90689 / 0b193b: test_search_status_route_policy.py, exit0,20passed12.43s.
- 23012 / 01f513: policy `-k 'real_release_failure and cancel'`, exit1,
  1failed20deselected2.69s. Actual owning task cancellation during genuine release
  worker after validation/update displaced ordinary route primary. Nested
  secondary lookup/release handlers now preserve first primary on BaseException;
  direct route cancellation still bypasses the ordinary-error handler.
- 2211 / d3db70: test_search_status_route_policy.py plus
  test_search_route_persistence.py, exit1,25passed3failed15.77s. All policy21 green;
  three migrated lifecycle cases lacked commit-signal registration in their
  new fixture. Registered genuine signal sink, without product behavior changes.
- 36067 / ffea36: core
  `-k 'current_unsuperseded and committed-superseded'`, exit1,
  1failed65deselected2.21s. Genuine next issuance retained old route acknowledgment.
  New body/cleanup issuance now drops only resolved acknowledged route payload;
  unresolved/pending route originals remain fenced.
- 92382 / 8d3af8: test_search_route_persistence.py plus core
  `-k 'not handoff_rejects_invalid_sealed'`, exit1,
  59passed3failed11deselected40.32s. Two genuine stale lifecycle indexes remain;
  third fixture sent-state expectation corrected to actual sent/marked_sent.
- Ruff --fix15 files 45cddc exit1:7 fixes,63 remaining; formatter dd9308 exit0:
  13 reformatted,2 unchanged. Ruff f295b8 exit1:10 line/with-style issues. Final
  manual adjacent literal/with corrections used apply_patch. Formatting exception
  is explicitly disclosed; no behavioral fix is attributed to formatting.
- 5aacdd: Ruff format15, check15, format --check15 all exit0;15 unchanged/formatted.

Here core means test_search_status_route_writes.py and policy means
 test_search_status_route_policy.py. Both shell cases with partial entry genuinely
recover the same original before primary delivery, not a replacement transaction.

## Migration and remaining callers

All direct source, adapter, policy and handoff sites are in the refreshed
`search-status-route-writer-caller-inventory.txt`. Seven production files and
exactly eight existing/transferred test files are the before→final scope.

Migrated: source-kernel predecessor fixture, mandatory adapter/core/shell/policy
recipes, immutable permit unit shape, mechanics-only bridge route issue, pure
mode-policy decisions and old route persistence suite. The private bridge primitive
in mechanics tests is explicitly not a canonical admission/financial proof.

The old route suite now uses genuine signed reservation, actual source/index/current,
original SQLCipher transactions and actual lifecycle/outbox/signal execution. Its
unsent reserved and consumed cases genuinely delete source/release finance/delete
only exact consume marker, but leave route index/current dangling. Assertions retain
that missing lifecycle invariant and fail; no fake cleanup, skips or lifecycle
implementation expansion was added. Its in-flight case proves sent/marked_sent
is not released and source/index remain. Its source re-open case is not advertised
as process restart or settlement proof. Shared older Db/Uow exports remain solely
for unmigrated caller fixtures; no new fake proof was introduced.

Deferred caller groups: route adapter authorization unit fixtures, accounting
verification, execution authority, provider execution, receipts, revocation and
revocation accounting, operation-budget-drain and full workflow composition.
Those still invoke the now-mandatory API without actual owners and require the
explicit later same-process wiring/source/lifecycle increments. Inventory is
source evidence, not a claim those unrun suites passed. Existing operation-handoff
failures will be run and recorded in the covering gate.

Full seven-file static gate remains FAILED, not waived. Root's explicit gate order
`search-status-route-workflow-gate-order.md` cef7b81e permits bounded route review
and behavioral proof before A wiring, while full static/integration acceptance
remains OPEN until A and combined rerun. No optional dependency or throwaway bridge.

## Source freeze and final gates

Source freeze 462144 covers15 files, exact before/final manifest
`search-status-route-writer-implementation-manifest.json` SHA
ec0e4dc5bf41aca513c05ef55f755c49af2963e92d5fa40f1d986cd57f451b28;
full-context before→final patch `search-status-route-writer-implementation-full-context.patch`
SHA a74f396d1bde63f7a89b1486c688b5a93065d1c33255080b6fde81477104b4a7;
caller inventory SHA46f822141d0ed2df375c22cfedc66618a1b4a0d686afa9d5a5c458288540c04a.
No code/test edit after this freeze without explicit new snapshot notification.

10769 /259b02 terminal1: `.venv/bin/pytest -q
tests/integration/search/test_search_status_route_policy.py
tests/integration/search/test_search_route_persistence.py
tests/integration/search/test_search_status_route_writes.py --tb=short`:
92passed2failed1warning79.91s. All core66/policy21 and five migrated originals pass.
Only lifecycle unsent False/True fail at line594, genuine retained index count1
expected0. Later current/closing assertion remains unmet proof, not falsely green.

33679 /b3264e covering gate is TERMINAL b66fe7 exit1:
`.venv/bin/pytest -q tests/integration/search/test_search_status_route_shell.py
tests/unit/search/test_mode_policy.py tests/unit/search/test_status_writes.py
tests/integration/search/test_search_status_bridge_transactions.py
tests/integration/search/test_search_operation_handoff.py
tests/integration/storage/test_transaction_outcomes.py
tests/integration/search/test_search_status_budget_writes.py
tests/integration/search/test_search_status_budget_shell.py tests/unit/budget
tests/integration/budget tests/integration/search/test_search_budget.py
tests/integration/search/test_search_status_mutations.py --tb=short`.

Result:679passed39failed2warnings239.34s. All39 failures are the existing
`test_search_operation_handoff.py` cases, each at workflow.py798 constructor:
`TypeError: _OperationHandoff.__init__() missing 1 required keyword-only argument: 'status'`.
This includes constructor, producing-stage drain, admission rejection, pending
identity, close/quiescence, setup fallback, repeated cancellation, cleanup failure,
terminal duplicate, replacement, admission/source binding, concurrent answer,
wide-close and two-pass tests. They remain real unmet full-workflow obligations;
none was skipped, weakened or converted to a fake owner. Other679 covering cases
pass, including route shell40, decision-policy30, budget writes/shell, both budget
directories, mutation, status/bridge and transaction-outcome gates.
Warnings: inherited LangChain allowed_objects deprecation, and pytest assertion
rewrite warning for already-imported tests.fixtures.provider_routes.

13883 /4b8e4c is TERMINAL e10e1d exit0, unfiltered mandatory persistence gate:
`.venv/bin/pytest -q tests/integration/search/test_search_status_persistence.py --tb=short`.
Both genuine257 route and receipt paging cases are included; no historical result
substitutes for this route-kernel/predecessor-fixture rerun.
Result:62passed1warning464.11s. Both257 genuine route and receipt paging tests
passed in this run. Only the inherited LangChain allowed_objects warning remains.

## Final statics, independent review and terminal handback

96238 /752727 is TERMINAL94de17 exit1 for this exact command:

```text
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/services/search/status_writes.py apps/core/src/tuntun_core/services/search/operation_handoff.py apps/core/src/tuntun_core/services/search/route_authorization.py apps/core/src/tuntun_core/services/search/mode_policy.py apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py apps/core/src/tuntun_core/bootstrap/container.py
```

All five actual errors, unchanged in classification (line numbers after formatting):

```text
workflow.py:798: Missing named argument "status" for "_OperationHandoff" [call-arg]
container.py:3098: Missing named argument "status" for "SearchBudgetService" [call-arg]
container.py:3098: Missing named argument "status_repository" for "SearchBudgetService" [call-arg]
container.py:3099: Missing named argument "status" for "_SqlSearchRoutePersistence" [call-arg]
container.py:3099: Missing named argument "status_repository" for "_SqlSearchRoutePersistence" [call-arg]
Found 5 errors in 2 files (checked 7 source files)
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
```

The first three are preexisting wiring dependencies; the last two are this route
adapter's new mandatory dependencies. Full static gate FAILED. No suppression,
compatibility default, fake bridge or integrated-ready claim was introduced.

Final51e643 terminal0 independently rechecked every captured before and frozen
final identity:15/15 unchanged. `.venv/bin/ruff check` all15 manifest paths and
`.venv/bin/ruff format --check` the same15 paths each exit0; all checks passed,
15 already formatted. Frozen manifest and task delta hashes remain ec0e4dc5 and
a74f396d respectively. No source/test edit occurred after462144 freeze.

Read the full independent review `search-status-route-writer-implementation-review.md`
SHA8e1454ddbf3a2f86a7b2cb893be64143c9ec6f8522371c25a2d357f250869b53
(writer read7ec44a; root full-read94ae6b). It approves the bounded route-source
spec/quality, with C0/I2/M1: actual production owner/writer graph missing wiring,
genuine unsent lifecycle deletion leaving source projections dangling, and warning
debt. Neither Important finding is waived or solved by this group. No route-source
correction was requested. Independent review is source-only, not fresh test proof.

All writer Python/SQL and static handles listed above are TERMINAL. No detached
task, native original, worker or blocking runtime is intentionally left alive;
the passing genuine barrier suites exercise finally-drain even on injected
assertion failures. Long13883 was polled to e10e1d without restart or process
discovery. Final96238 ended94de17; final Ruff/identity command51e643 ended0.

**Explicit handback:** the writer returns sole runtime and all seven production,
eight test and writer-report artifact ownership to root on this exact frozen
state, with no remaining writer process or intended edit. Parent must still run
fresh proportional verification before adopting bounded source contract and
explicitly releasing any later increment. Root plans core66+shell40+policy21+
oldroute7, retaining the expected two genuine lifecycle failures.

Still OPEN: fresh root proof; genuine one-process wiring and combined static/
caller reruns; authentic start/decision, lifecycle, receipt/two-pass/recovery and
full Phase1 gates; unresolved policy/external/installed/credential/Git holds.
All39 workflow behaviors remain unexecuted past their constructor despite their
test failures being recorded; two lifecycle variants still fail source projection
invariants. Full Phase1 stays ACTIVE. This is not integrated acceptance, production
readiness, permission to merge or completion of the user's objective.
