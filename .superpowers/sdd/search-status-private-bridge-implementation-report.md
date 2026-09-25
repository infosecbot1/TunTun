# Search Status private bridge implementation — final staged handback

## Current final state

2026-09-23. Bounded bridge/handoff mechanics IMPLEMENTED and frozen for independent
review; full Task3/Phase1 and production composition remain INCOMPLETE.

- Final combined gate46747:108 passed/1 inherited warning, TERMINAL exit0.
- Unchanged facade gate4973:39 failed/4 passed/1 warning, TERMINAL exit1. All39
  fail at workflow.py:795 because required `status` composition is not wired.
  Baseline before edits was43 passed. No facade skip/xfail/fake dependency.
- Ruff/checkformat:5 files clean. Source-aware mypy:2 files clean with inherited
  unused platform-config notes. No installs or ignore flags.
- Frozen manifest4a3f2c21 and scoped.patch0788a93b unchanged; final hash check
  at6e0a9c matched all five source/test files. Production21962398/571bc988;
  unit23a08b9e; bridge integrationc80758a5; unchanged facadeea06d4f9.
- All retained runtime handles TERMINAL. Sole Python/SQL runtime is explicitly
  RETURNED TO ROOT. This worker is now source-only unless root releases it again.
- Independent review/root verification remain required. Actual repository CAS,
  source writers, workflow/bootstrap, authorized lifecycle/restart, Gate B and
  remaining full Phase1 work remain mandatory. Synthetic candidate tests prove
  mechanics only; this package is not deployable production composition.

Complete final gate details and runtime handle list are in the last section.
Everything below until the frozen-review/final-gate sections is preserved
HISTORICAL checkpoint evidence. Old LIVE, PARTIAL and preparation-only statements
describe their recorded moment and are superseded by this current summary.

## Historical source-only preparation checkpoint

At that original checkpoint full implementation and runtime had not been
released; no completion, passing-test, readiness or Task3 acceptance was claimed.

## Authority and exact unchanged baseline

Read implementation brief `307149a8ac2c83cf046c8ccdca4b046942d87d10cef447d221246a409226081f`,
accepted executable contract `ae4caf2b74c78d1baea2657fee4daedba2202651b0f0905ace6ebac91677952f`,
acceptance `f495da8ab8ea81843b37aad827ad9cd67141d2ba886b49c3f96e8ac7da2a437c`,
and rereview `2e98c8a0fac48e5da12c175b12f6822878df038f9f05397848ebe809508a11d0`.
Hashes matched source. Read accepted repository blueprint sections 4/10,
writer source map (its missing-outcome claims are superseded), actual handoff,
privacy lease/tracker, publication lifecycle, original transaction protocols,
sync/async adapters, accepted outcome contract/acceptance and reference tests.

Captured exact before-images with apply_patch:

- `search-status-private-bridge-implementation-operation_handoff.py.before`:
  `e6907c696612d41dc72df0ee2b5b4b28f0f37fc9bb47998af89f260e9af9f0d3`.
- `search-status-private-bridge-implementation-test_search_operation_handoff.py.before`:
  `ea06d4f98218938476f59ae28944ed5d960e3ae7c3e3c0cddd5756084608f0e8`.

Both actual existing files remain unchanged at those hashes. The dirty-before
scoped patch is empty: both existing scoped paths had no diff on inspection.
No `status_writes.py` has been authored and no production/existing test edited.

## New tests prepared, not executed

Only the two authorized new test files were authored. Initial cases cover exact
opaque value fields; real begin, one token/time, wrong task/copied record;
unclaimed acknowledgment; missing terminal proof and replacement fencing;
lease unwind on clock failure; restricted worker facet; actual bounded cause
capture; actual real SQLCipher outer/worker mismatch and copied-token rejection;
one-shot claim plus repository continuation; candidate storage before None
return; original commit AND exit; same-token rollback retry and wrong-owner
denial; actual cancellation after candidate capture and after driver commit;
real close failure/same-owner recovery; unknown driver result and missing
committed candidate; genuine finish, one-shot completion, completion rollback
retry and replacement gating; stale public publication; actual cross-task
answer; and unmodified actual `_clean` drain-before-resource-UoW ordering.

These are initial TDD source drafts. Missing module/API is a prerequisite error,
not behavioral RED. Runtime will first record the unchanged handoff suite
baseline; then stage a minimal closed callable surface and observe behavioral
RED before each mechanics implementation group. No tests/imports/collection,
Python/SQL/Node, process discovery, installations, external or installed actions
have run in this lane. There are no live or terminal Python/SQL handles owned
by this worker. Read-only shell commands are terminal.

## Reviewed internal seam and remaining work

Root approved `_SearchStatusBridge._worker_facet()` as the private repository
accessor. It must expose only `claim`, `require_claim`, `_record_candidate`, with
no issuance or slot mutation surface. The future repository uses that same facet.
`LegacySearchRouteKey` references must avoid a future repository/permit import
cycle; the core protocol/UoW/facade remain unchanged.

Root allows a test-only `_clean` subclass solely for isolated existing
cleanup-owner/candidate interleavings. Such tests cannot establish production
`_clean` sequencing. Unmodified actual `_clean` tests must cover drain, fencing,
resources/scopes/fallback/failure and absent terminal proof. No production
callback, bypass, or test-only proof source is authorized. Remaining detailed
cause-generation/claim ordering, weak finishing-owner death, turnover and
validation cases will be added before their respective implementation groups.

The fixture's `bridge_probe` writes and explicitly constructed candidates are
mechanics evidence only, never authentic search/receipt/accounting/Gate B proof.
Actual repository CAS/source writers, mandatory workflow constructor and
start/decision/finish/completion awaits, process epoch composition, separately
authorized lifecycle/restart preflight and Gate B sources remain required.
Existing incompatible facade tests must be run and disclosed after implementation;
no bypass, exclusion, skip or fake production dependency may hide that staging.

Awaiting explicit sole-runtime and full implementation release from root.
Final RED/GREEN commands, handles, exact final delta/hashes, static checks and
independent-review handback have not occurred and are not claimed here.

## Active implementation checkpoint (supersedes preparation-only state)

Full implementation/sole-runtime release received from root under brief882e6424.
Actual baseline hashes e6907c69/ea06d4f9 and preserved before-images matched.
Existing handoff baseline: `.venv/bin/pytest -q tests/integration/search/test_search_operation_handoff.py --tb=short`,
handle50710 terminal exit0:43 passed/1 inherited LangChain warning.

Minimal closed callable boundary staged (opaque records and denying methods).
Ownership RED: unit `-k 'real_begin or record_possession or equal_copied_record or unbound_ack or failed_slot'`,
handle88021 terminal exit1:5 failed. Includes copied-record check failing to
raise and trusted-clock failure failing to unwind; not import/collection failure.
After admission/identity implementation, identical selection handle50100 terminal
exit0:5 passed. Actual transaction RED selection `candidate_is_captured or
equal_token or bound_original or worker_claim or proven_rollback or
actual_cancellation or known_commit or unknown_or`, handle19566 terminal
exit1:11 failed at the deliberately denied bind boundary; the two cancellation
barrier timeouts are prerequisite failures, not cancellation mechanics evidence.
After transaction machinery, gate handle46753 terminal exit0:25 passed,
including candidate shape/source/event cases added before that implementation.
The latter cases have GREEN coverage but no individually isolated behavioral RED.
Exact GREEN selection: `candidate_is_captured or equal_token or bound_original
or worker_claim or proven_rollback or actual_cancellation or known_commit or
start_candidate or body_rejects` in the new bridge transaction suite.

Cause-generation/pre-post-claim, weak finishing-owner and actual finish failure
cases added before their production group. Close/finish RED selection across
both new suites: `actual_request or unknown_close or private_disposition or
real_finish or weak_finish or cause_generation or suspension or unknown_or or
actual_clean`. Handle80407 remains LIVE after `.FF`; this is not completion.
Source diagnosis: unknown-close RED unexpectedly creates the real cleanup,
then its test finalizer releases the lease without signaling producer_quiescent.
Pytest cancellation cannot settle the cancellation-preserving cleanup join of
that unsignaled future. No runner restart/process discovery/kill performed.
Root notified. Future test teardown corrected with apply_patch to cancel and
join the unexpectedly-created cleanup wrapper before it can start. This edit
does not repair or claim termination of the already-running original handle.
Read-only capacity atd0d221 showed29Gi available; no I/O failure or cleanup.

Current production is PARTIAL: admission/transaction machinery only; actual
close/finish/suspension integration remains unimplemented. No final broad gate,
statics, freeze or independent review yet. Runtime has NOT been handed back.

## Frozen source review package (supersedes partial checkpoint above)

Source/test freeze captured after all planned mechanics implementation and
focused tests; the final broad gate is about to run, not yet claimed passing.
`search-status-private-bridge-implementation-frozen.sha256` records the five
scoped files. `search-status-private-bridge-implementation-final-scoped.patch`
contains the exact handoff before-image delta and three new files. Existing
handoff integration suite remains byte-identical ea06d4f9; no facade expectations
were weakened. The Git diff for the two existing paths unexpectedly produced
empty output, so the scoped artifact deliberately uses read-only no-index diff
against the already-verified e6907c69 before-image. No Git state was changed.

Freeze hashes: production status_writes21962398, handoff571bc988,
unit23a08b9e, bridge integrationc80758a5, unchanged facade suiteea06d4f9.
All source/test/artifact writes used apply_patch, including Ruff format diffs.
No files outside the five owned paths and implementation-prefixed artifacts
were changed by this worker. No repository read-foundation or UoW edits.

Completed evidence since checkpoint:

-80407 exact-session interrupt was separately authorized by root after source
  diagnosis of a test-owned unsignaled future; one Ctrl-C returned exit2 at34aa27:
  2 failed/1 passed/34 deselected, one inherited warning. No OS process discovery
  or kills. Future teardown was corrected before a new runtime.
-99348 terminal exit1:16 failed/2 passed. Genuine finish None and post-suspension
  ownership failures; cleanup denial still prerequisite, not distinct ordering RED.
-3192 full focused gate interrupted once on separately authorized exact-session
  Ctrl-C after its actual-clean test failed to run failed() on assertion failure.
  Terminal exit2 confirmed atb93f3d:1 failed/16 passed. Existing
  _SearchOperationClosed was correct; test now expects it. Pending-task teardown
  warning was emitted on this interrupted run and is not hidden.
-All cleanup/barrier tests were source-audited: producer failed/suspend/quiescence
  executes in finally, worker release events settle in finally or bounded waits,
  callback exceptions propagate to their owning script. No production bypass.
-15242 terminal exit0:57 passed/1 warning. Includes actual callback claim order,
  committed/rollback/unknown paths, weak finishing-owner death, finish failure,
  cross-task answer, cancellation, actual _clean transaction drain.
-21929 terminal exit1:4 passed/5 failed. Retirement-reference assertion is genuine
  RED; four failures were fixtures trying to admit after a real coverage fault.
  They now assert the existing coverage fence rather than bypassing it.
-81986 terminal exit1:1 failed, fresh mutation after rollback DID NOT RAISE.
  Fixed: only same-token retry; plan suspension also refuses rollback rescue.
-25050 terminal exit1:66 passed/1 failed in55.80s; turnover fixture lacked the
  existing seal_turn prerequisite. Fixed with seal_turn(...).require_drained()
  before actual retire_turn. No tracker internals cleared. Startup was slow;
  df934425 showed41Gi free and no I/O error. No restart while live.
-38400 terminal exit1:1 failed/1 passed; arbitrary candidate.effect equality
  invoked caller code. Fixed exact primitive validation before slot lock.
-12381 terminal exit0 at769385:69 passed/1 warning in13.96s.
-72644 terminal exit1:1 failed; body binding after actual turn sealing DID NOT
  RAISE. Fixed by real handoff.check/lease validation before body binding.
-58052 terminal exit1:1 failed/1 passed. The latter proves sealed-turn fix;
  terminal cleanup selection before applied resources DID NOT RAISE. Fixed
  actual cleanup scope/setup-error check; interleaving tests now actually apply
  old scopes before terminal selection and newly required scopes before retry.
-Ruff check + format --check at92c5fa terminal exit0: all checks passed and five
  files already formatted. Source-aware mypy52714 terminal exit0 at3f7836:
  two source files clean; inherited unused config sections LocalAuthentication,
  Quartz and Security remain visible. Initial static failures were formatting,
  import ordering, loop-variable capture and union narrowing, all corrected.

### Implemented ownership and transaction mechanics

Required constructor dependency; one bridge slot and exact real admission/body
identity; opaque identity permits; one outstanding original-bound attempt;
actual worker transaction ID check before source writes; one claim with explicit
continuation; candidate captured before None return; actual retained original
outcome reread outside lock and attempt identity revalidated within lock.
Only known commit AND full original exit installs a method-free cursor; rollback
preserves it and permits only immutable same-token retry. Unknown/missing candidate
and incomplete exit remain bounded pending recovery. No caller outcome DTO.

Exact six-cause capture/two resource buckets; atomic generation/event claim;
pre-claim revocation; post-claim saved-generation candidate/ack; terminal-preserving
close acknowledgment for later generations. All scopes plus acknowledged generation
and source-tagged terminal cursor precede real finish_body. One successful real
finish seals one completion token, weak exact finishing-task witness; completion
rollback retries that token without refinish. Retirement clears candidate, original,
start/cursor/ack/finish references. No history/task/lease registry added.

### Candidate/source limitations and mandatory next work

The test bridge_probe writer is ONLY ownership/transaction mechanics evidence.
It returns None through real run_sync; no key, candidate, permit, source accessor
or outcome DTO crosses result quarantine. The private worker accessor for next
repository integration is `_SearchStatusBridge._worker_facet()`, exposing only
claim, require_claim and _record_candidate. Method-free source/candidate values
are validated at trusted use boundaries. Lifecycle/source-fence discriminants
exist as exact value fields but lifecycle/restart/removal issuance stays closed;
no unauthorized owner/preflight or projection deletion path was invented.

Root explicitly permitted synthetic approved_audit-tagged candidates ONLY in
mechanics tests so failure/interruption claim order can be tested. Production
repository must authenticate actual sources; no production code fabricates an
audit, infers source proof from disposition, or provides a boolean completion
bypass. Gate B remains absent. The _ScriptedCleanup subclass exercises actual
existing cleanup task ownership but is NOT production _clean orchestration proof.
Unmodified _clean tests separately cover original-drain-before-resource-entry,
fallback, self-join, added scopes, resource failure and no completion from resources.

Mandatory next integration: actual repository start/CAS/source verification;
reservation/route/receipt source writers; required workflow/bootstrap process-epoch
composition and awaited start/terminal/completion; genuine authorized lifecycle
outer preflight before mutation UoW, exact target revalidation/removal; held-process
restart owner/recovery; Gate B decision/failure/interruption sources and readiness;
remaining owner/API/UI/full Task3/full Phase1 work. Existing facade construction
still lacks the required status dependency and must fail until genuinely wired.

Committed-start token rebinding/claim remains rejected. The retained original
start identity can support only a separately integrated read-only verification
path, never another allocation; root confirmed initial next repository tests do
not rebind committed start. This package adds no permissive replay mode.

No final broad-gate/facade regression output or independent acceptance yet.
All known worker runtime handles are currently terminal; sole runtime is retained
for final serial gates and has NOT yet been returned to root.

## Final gate and explicit runtime handback

Final frozen combined command:
`.venv/bin/pytest -q tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/storage/test_transaction_outcomes.py --tb=short`
Handle46747 TERMINAL exit0 at93dffe: **108 passed,1 warning in11.48s**.
This is71 new ownership/bridge tests plus37 accepted transaction-outcome tests.

Exact unchanged facade regression:
`.venv/bin/pytest -q tests/integration/search/test_search_operation_handoff.py --tb=short`
Handle4973 TERMINAL exit1 at6a6ac5: **39 failed,4 passed,1 warning in1.08s**.
All39 failures are the same intentional staged constructor prerequisite at
workflow.py:795: `_OperationHandoff.__init__() missing 1 required keyword-only
argument: 'status'`. Full exact failure names/tracebacks are preserved in
`search-status-private-bridge-implementation-facade-regression.txt`.
Baseline before edits was43 passed. No skips/xfails/exclusions or fake dependency
were added; existing test file remains unchanged. This package is nondeployable
until the mandatory real repository/writer/workflow composition is completed.

The final source/test files match the review freeze. Ruff/checkformat5 and
source-aware mypy2 results above apply to this exact same frozen source. The
only warnings/notes are inherited LangChainPendingDeprecationWarning and mypy's
unused platform module sections, kept visible. No dependency install or ignore
flag was used; no current held dependency gap appeared in these scoped statics.

Explicitly RETURNING sole Python/SQL runtime to root now. Known retained
handles50710,88021,50100,19566,46753,80407,99348,3192,15242,21929,81986,25050,
38400,95950,12381,72644,58052,84692,52714,46747,4973 were all observed TERMINAL.
No live worker process/SQL handle remains; no process discovery or shell/PID
kill occurred. Only the two specifically authorized exact-session Ctrl-C
interruptions occurred, with their teardown faults disclosed above.

Independent source/spec/quality review and proportional root verification remain
required before narrow acceptance. This report claims implemented and tested
bounded mechanics only, not full Task3, Phase1, authentic source integration,
Gate B approval, readiness, or deployment. All standing Git/install/external/
installed/credential/robot/major-policy holds remain in force.
