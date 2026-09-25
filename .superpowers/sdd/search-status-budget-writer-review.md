# Owned budget writer — independent source review

2026-09-23. Verdict: **C0 / I1 / M0. Changes required before bounded acceptance.**
This is a source-only review of the frozen 18-file budget increment, not Task 3,
Phase 1, production composition, deployment or runtime acceptance.

## Important finding I1 — partial entry skips original cleanup recovery

Production defect and associated coverage gap. Locations:
`apps/core/src/tuntun_core/services/budget/guard.py:579` and `:713`, especially
the recovery blocks at `:593–603` and `:725–735`.

Both new wrappers set `entered = True` only after `await original.__aenter__()`
returns (`:570–571`, `:707–708`). Their outcome check and same-original `aclose()`
recovery are nested under `if entered`. A real entry failure can therefore leave
an incomplete original without either wrapper trying the permitted recovery.
This is not an invented adapter state: the unchanged real
`AsyncUnitOfWork.__aenter__` at `async_unit_of_work.py:351–359` rethrows its entry
primary after `_finish_exit`, even when that cleanup cannot close or release
ownership. The existing genuine-adapter regression
`tests/integration/storage/test_async_transactions.py:1235–1279` demonstrates
successful BEGIN followed by failed entry/cleanup, retained active sync UoW and
writer lock, then successful recovery by that same original's `aclose()`.

For example, a post-BEGIN entry failure (or owner cancellation during actual
entry) plus a transient connection-close failure leaves `entered` false here.
The guard propagates its primary while keeping the factory's writer lock/owner
held. The unbound write original is not retained by the permit slot; the ordinary
service caller has no original handle to recover. The committed-read wrapper
has the same leak while its prior committed write acknowledgment remains intact,
so a subsequent otherwise eligible read cannot proceed normally. No successful
source insert or fabricated rollback is needed to trigger this resource failure.

Minimal correction: keep `__aexit__` conditional on successful entry, but move
the original outcome check and permitted same-task `original.aclose()` recovery
outside that condition in both wrappers. Preserve the selected primary and fixed
secondary notes. Keep acknowledgment strictly conditional on actual binding;
cleaning an unbound original must not grant rollback/retry authority. Do not
change native UoW mechanics or add a replacement UoW/cleanup owner.

Add genuine budget write and committed-read cases with post-BEGIN entry failure
or deterministic entry cancellation plus a one-shot native close/release failure.
Assert recovery finishes on the same object/task before the primary propagates,
the lock is released, no source/claim/ack is invented, write eligibility stays
unclaimed, and the historical committed acknowledgment survives the read failure.
Restore seams and close the actual original in assertion-failure teardown.
Current shell entry coverage (`test_search_status_budget_shell.py:331–385`)
fails `Engine.connect`, which is already exit-complete; its fixture's final
`_close_originals` also cannot establish that the production wrapper recovered
before returning. This finding is source-derived; I ran no reproduction.

## Reviewed strengths and contract alignment

- The immutable prepared value retains complete canonical request, UUID, source
  creation/expiry and independently signed pricing/commitment bytes. The codec
  is closed/versioned, preserves exact quote/tier primitives, rejects bool-as-int,
  malformed/noncanonical envelopes and respects existing pricing byte bounds.
  The genuine signed 33-tier regression avoids an invented 32-tier limit.
- Generic web-search reserve rejects before preparation. Ordinary reserve and
  owned search use the same financial kernel with real review, trusted live
  time/month/expiry, freeze, commitments, warning and affected-row checks.
- Actual deciding-body issuance seals the authentic permit. Lookup distinguishes
  rollback's unchanged empty-source cursor from committed r+1/source, and rejects
  close, pending, wrong task/record, plan/answer, supersession and retirement.
- The write callback claims before financial mutation, then performs genuine
  source verification, repository require-claim, exact CAS and candidate capture
  in the original transaction. Allowed and denied sources each increment once.
- Apart from I1, original callback/commit-delivery loss, cancellation, exit,
  acknowledgment and same-original recovery handling match the bounded contract.
  Unknown outcomes remain fenced. Committed replay uses a separate read-only
  original, exact input/source/cursor verification and owner lookup after exit;
  it does not reprepare, claim, bind, commit, acknowledge or reclassify policy.
- Source-aware refresh retains the reservation tuple. Native production delta
  changes only the two authorized cleanup-note helper bodies. All current action
  labels are internal literals; BaseException.add_note avoids overridden hooks,
  and no secondary text/type/str/repr/args enters the added notes. The changed
  storage and budget tests inspect entire delivered note lists and genuine
  primary/cancellation/outcome/recovery behavior.
- Shared fixture enters the actual owner in the test task, uses real originals,
  signed finance and provider review; `_NoResources` explicitly fails cleanup.
  Migration 0022 fixture retains its genuine downstream route/settlement/receipt
  recipe and calls only the factored finance kernel in its predecessor UoW.

The possible released-reservation replay edge was examined and is **not a
finding**: accepted route adjudication explicitly permits authentic released
accounting with a reserved projection. Replay returns the historical ordinary
BudgetReservation, not usable route/write authority; immutable prepared fields
and authentic accounting remain checked. Later route insertion must separately
require a genuinely usable reservation, as required by that later writer scope.

## Scope, inventory and evidence limits

Read the full controlling review/implementation briefs, retry amendment and its
I1 rereview, native amendment/diagnosis, source-writer report/adjudication, relevant
accepted blueprint/bridge/outcome contracts, and route historical-read policy.
Used requesting/receiving-review instructions; using-superpowers' dispatched
subagent exclusion applies. Reviewed every changed production/test hunk against
captured before-images, complete new budget writes/shell/shared fixture and
needed surrounding native, bridge, source-verifier and financial code.

Source inventory finds only two production executions of the reserve kernel,
both inside BudgetGuard (ordinary and owned wrappers), plus the authorized
historical persistence fixture. Shell references are transparent instrumentation
or negative tripwires. SearchBudgetService is the actual preparation/owned-write
adapter. No broad predecessor bypass or fake positive owner/candidate fixture
was introduced by this increment. Existing bridge-only candidate fixtures remain
explicit mechanics tests; genuine financial tests supply source proof.

The author report reviewed in full records behavioral RED separately from absent
API/fixture mistakes; reports persistence62 including both257 paging cases
(34516/045cae), budget308, bridge/mutation184, native-storage plus shell250
(18449/3a683e), Ruff check/format18 and mypy7. It discloses inherited LangChain
deprecation, fixture rewrite warning and unused mypy sections. At this review
snapshot combined gate88228 remains explicitly PENDING. These are inspected
author-reported execution receipts, not tests rerun or terminal output independently
observed by this reviewer. Final gate/report and controller's evidence verification
remain necessary; passing existing tests would not resolve I1's missing case.

Persistence source/fixture identity is in the frozen manifest. I did not establish
historical source identity at the instant of gate34516 myself; controller/author
must preserve that evidence when using the amendment's no-repeat exception.
No Python/SQL/import/collection/static execution, production/test edit, Git,
install/external/device/credential/cleanup action or child agent was used here.
Only this report is written.

Mandatory later work remains explicit: mode policy and workflow owner forwarding,
bootstrap constructor dependencies (current container.py:2927 still lacks them),
actual route/receipt/validation/terminal/completion/lifecycle/restart writers,
committed-start recovery, owner/API/UI and migrated existing search/privacy/data
lifecycle fixtures. Those suites are unrun after this API change; they are not
green or optional. Gate B and installed/home/soak/trial/release gates persist.
Future route/receipt drafts remain held/uncollected. No whole-search or whole-goal
acceptance is inferred from this bounded source review.

## Exact reviewed artifact identity

SHA-256, paths relative to `.superpowers/sdd/`:

```text
d401ab1aa4504837fe015b4043e357e68c097e172a8338a39fd78aed3aa94ead  search-status-budget-writer-review-brief.md
ca48ae25a7f4d3516bbb1b3b337eca4f0bb93f2591ece01945b523a4d519b4d0  search-status-budget-writer-implementation-before.sha256
1c5785a658354ee973ae08ab55b216ab76e8e5585fb64eeab65d487402657538  search-status-budget-writer-implementation-final.sha256
314f804ce383a9a6929f4f7d342626cad55fc4343f0f5f2ddd7d1b2e719af438  search-status-budget-writer-implementation-full-context.patch
11f915edebdd69dc092fa3d860532f94aef46221ae9d98069999067eadb4027a  search-status-budget-writer-implementation-native-note.patch
37f139ab62b486a2468faad2e59bf720dea1d6079be6008aaa1b8cfc9999054f  search-status-budget-writer-implementation-report.md
```

All 18 final source/test entries matched on initial and final source checks
(9507ce and b7c93c). No post-freeze source change was observed. The author report
is intentionally evolving while the final gate runs; this review refers to the
exact report snapshot above. Any correction requires an identified delta and
fresh bounded review. This report grants neither runtime nor acceptance authority.
