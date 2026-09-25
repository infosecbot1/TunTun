# Bridge receipt callers — bounded migration preparation

2026-09-23. PREPARATION ONLY: an unapplied patch and report, no live source edits
or runtime. Full Phase 1 and every genuine cleanup/lifecycle requirement remain.

## Root scope decision

Current bridge target is
`tests/integration/search/test_search_status_bridge_transactions.py`, SHA-256
`bfcc9bd426d221e94a2aecdde8f1c97a97420c802054044a962c3ba26de2b31f`.
Writer's required related gate70912/bbba0b reported516 passed/10 failed: eight
cases stop at obsolete generic bind_receipt issuance; two are genuine unsent-route
cleanup failures. This migration addresses only those eight obsolete callers.

Root reread the complete original bridge acceptance and implementation brief
(e3f3dd), and execution contract575–695 (2b8489); hashes b2fbcf confirm acceptance
d1e39289e36dcab1dd30ac85506d7717ccb768e018cd4138c52d82acdf4ebe35 and contract
ae4caf2b74c78d1baea2657fee4daedba2202651b0f0905ace6ebac91677952f.
The original contract expressly permits a test-only acknowledged terminal
candidate, actual original-UoW probe writes and scripted cleanup for isolated
bridge ownership/finish/ack/generation/retirement mechanics. Preserve that original
bounded scope; it is not a new exception and does not prove durable cleanup.

The receipt prerequisite must now use the real owned start/decision/reservation/
route/first-pass/validation/preparation/specialized receipt transaction chain.
After that, existing probe mechanics may remain with explicit comments and
durable receipt/current/index invariance assertions. NEVER write cleanup_complete
or remove/update SQL projections to imitate probe retirement. Real production
terminal/completion/source-removal/second-admission tests remain mandatory,
including every current D failure. No production/shared-helper changes or
assertion weakening is authorized.

## Assigned preparation

The existing bridge source reviewer may read sources and create ONLY:
- `.superpowers/sdd/search-bridge-receipt-callers-prepared.patch`
- `.superpowers/sdd/search-bridge-receipt-callers-preparation-report.md`

Use apply_patch. The prepared patch targets only the bridge test module, but
do not apply it. Target is imported by the runtime owner's current gates.
No Python/import/SQL/test/static/runtime, Git write, new worktree, install,
network/credentials/Keychain/installed data/provider/native capture/Reachy/VPN,
process discovery/kill, or child agents. Existing writer is sole runtime owner.

Read current receipt retry adjudication and signing amendment, original bridge
contract and the relevant genuine helpers. Reconfirm all source hashes in the
earlier review; report drift instead of overwriting it. Follow that review's
genuine pipeline recipe, subject to these exact constraints:

1. Separate migration-backed fixture for only the eight affected cases. Reuse
   budget_writes._database_at and existing budget catalog plugin, then create
   bridge_probe. Leave lightweight database fixture/all unaffected tests intact.
2. Retain the caller's exact handoff, bridge, record, clock and task. Assemble
   passive _Owner plus genuine BudgetGuard/evidence/repository/budget services
   around them; do not invoke _owner to admit a replacement authority graph.
3. Function-local signing imports avoid the known WAIT_SECONDS import cycle.
   Use actual _validated, _stores, _prepare, _record, _outcome and _assert_bound.
   Preserve full signed receipt/source/finance binding and revision6 outcome.
4. A bounded forwarding observer may capture the exact real repository receipt
   candidate and genuine reservation permit. It must call the original method,
   restrict observation by facet identity, restore before returning and never
   change arguments/results/claim/commit/ack or construct a positive candidate.
5. Drain all retained originals in helper finalization in the owning task. No
   finish/cleanup/replacement admission. No owner/task/original/closure escapes
   in returned values; weak-task collectability remains an original assertion.
6. Snapshot genuine receipt/current/index before later isolated mechanics and
   prove unchanged afterward, each household in turnover before proceeding.
   All original six functions/eight parameterizations and assertions stay.
   No skip/xfail/filter/timeout relaxation; stale actual permits remain stale.

The six preserved test families are real_finish_seals_one_completion_permit,
dead_weak_finish_owner, real_finish_failure, receipt_preserved_and_late_close
(before/after), finish_without_all_scopes_or_cause_ack (scope/generation), and
bounded_turnover. Match full names in actual source; preserve other coverage.

## Handoff

Return frozen artifact SHA-256s, unchanged target hash, complete assertion and
source-dependency map, exact proposed whole-module test command, and limitations.
No runtime or acceptance claim. Root reviews complete patch and sources, then
explicitly transfers it to sole writer only after any consuming gate is terminal.
The final writer gates include the whole bridge module, original related12,
all affected current-byte statics and full-wave independent review/root proof.
