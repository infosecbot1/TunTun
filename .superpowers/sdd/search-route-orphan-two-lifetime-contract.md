# Orphan-receipt two: strict native lifetime contract

Source-only investigation, not implementation release. Only the two `test_owned_no_cursor_orphan_receipt_rejects_empty_capture[never_started/rolled_back_start]` cases are in scope. No Python edits/imports/runtime/tests/lint/format/Git/network/native operations. Empty-three and current already-released pair/probe remain untouched.

## Measured evidence versus additional contract

ROOT baseline `9eac58` / session `39581`: unchanged original module 7 FAIL + 7 ERROR, 5.05s; raw `search-route-empty-next-baseline-terminal.json` SHA-256 `fb93b0c74b35514027d638e4ef33e4d0d8ddf82435c759658248bda67b482a65`. ROOT read the raw and confirms all original bodies return normally, then native manager SafetyBlockedError("turn_safety_blocked:provider_operations_unproven") caused by RuntimeError("operation_coverage_unproven"). This establishes that the two orphan bodies' existing rejection/rollback/no-write/final assertions returned, not detailed future observer custody order.

Current formatted caller SHA-256 is `a55ba67cd67149e5bca352132e7c36817818994312b78993da9321e15401961e`; orphan source now occupies :232–438. A read-only complete text comparison against the original beforeimage verified the orphan decorator, signature and entire body byte-identical. The earlier caller handoff hash e0163… was preformat and is not the current guard.

The body already asserts exact rejection identity across repository/route/cleanup, native rollback and both settlement completion facts. Proposed extra args/phase/start-future/native-manager/task/DB custody checks below are source-derived requirements awaiting explicit qualification; no agent runtime evidence is claimed.

## Exact original body that must remain

Both cases install the real legacy index and prove cursor None. `rolled_back_start` additionally performs the real start write, native rollback/full release and actual rolled_back acknowledgment. A real transaction then inserts the orphan `runtime_settings` row at `search.receipt.<actual turn UUID>` with JSON `{}`; guards assert no current/index/previous receipt. The row is deliberately invalid source data and is included in the genuine pre-cleanup snapshot. Never delete/repair it, install a completion source, fabricate a cursor or replace it with a mock error.

The existing observers delegate to the real factory, repository capture, route-original acknowledgment and owned lifecycle. They retain actual originals, attempts, factory/route tasks, errors, capture flags and acknowledgment values. The actual capture runs while its transaction is active; `_trace_sql` requires `_writes(statements) == []`. After cleanup the full snapshot must be unchanged, so the original orphan remains present. The snapshot assertion is not the final checkpoint: all later exact rejection/attempt/state assertions through `network_calls == []` must also return.

## Why C is the actual source rejection, not pending recovery

1. `search_status_repository.py:2115–2170` inspects the real no-cursor/no-route source set. Current/index absence is not enough: the receipt-key read must also return absent. The existing orphan causes `_require(..., "coverage_mismatch")` to raise the actual C. `SearchStatusSourceUnavailable:109–125` is an exact PermissionError subclass with `.reason == "coverage_mismatch"` and `.args == ("coverage_mismatch",)`.
2. `status_writes.py:2222–2254` sets capture_started when the real worker read begins, before repository validation. Rejection prevents capture storage/sealing/claim/candidate construction. Therefore the original recorded flags remain exactly `(True, False, False, False, None)`.
3. `route_authorization.py:630–713` stores this exact C as primary_error. Its genuine native `__aexit__` rolls back the original and releases ownership. Actual `_ack_route_original` runs afterward. Because no capture was stored/sealed, the rolled-back native outcome produces **rolled_back**, not checked_empty (`status_writes.py:2380–2483`). The function then raises its retained C before its later generic pending-recovery branch. The source rejection is never replaced merely because acknowledgment was not committed/checked_empty.
4. `operation_handoff.py:655–672` preserves C through `_direct_owned`; the actual fresh citation manager closes with no network/registry work. `_clean:778–839` records C as primary, leaves applied_scopes empty and calls `finish(..., "CLEANUP_FAILED")`. It does **not** create PermissionError("search_status_pending_recovery"), since that fallback requires primary None. `_capture:714–725` returns `_Result(C)`; `_wait:727–775` places that exact owner result in cleanup settlement and raises C; `failed:609–621` adds only the opaque subtype note to body P.

The cancellation request/failed handoff has no intervening await before the producer signal is set under normal default task-factory behavior. One actual cleanup owner applies the one failing route scope, with no retry/replacement owner. The original two task lists already require `[cleanup.owner]` each.

## Fixed P/C/result, native attempt and state

**P:** exact intentionally raised/caught `CancelledError("orphan receipt producer cancellation")`. Its single existing note is `additional search cleanup failure: SearchStatusSourceUnavailable`. This does not authorize cancelling the body task or substituting another CancelledError.

**C and cleanup:** `capture_errors == [C]`, `route_errors == [C]`, capture_returns/route_returns empty; exact type SearchStatusSourceUnavailable, reason and args coverage_mismatch. Actual cleanup owner done/noncancelled, task exception None; owner.result is settlement.result is the same native `_Result`, and result.error is C. Cleanup settlement DONE/noncancelled. No setup_error, fallback owner/driver or secondary accepted error. Causes `{cancel}`, scopes `{False: cancel}`, generation 1/acknowledged 0, applied_scopes empty. Most identity/completion assertions are already in the original body; exact args/no-fallback/scope/phase predicates are additional source-derived qualification checks.

**Original and route attempt:** exactly one native original/attempt, same transaction UUID (nonzero), native outcome rolled_back/full exit/terminal release, task/sync references released; factory_tasks and route_tasks both the exact cleanup owner. Actual acknowledgment list `["rolled_back"]`. Attempt remains a passive retained object but native slot route_removal is None. Its own settlement is DONE/noncancelled/None; original/capture/candidate/ownership/source_fence/expected_sources None; cursor None; entry_settled/bound/capture_started True, capture_stored/sealed/claimed False. Slot route_removal_ack is `(same attempt.token, "rolled_back")`. No new acknowledgment call may be used to produce these facts.

**Final record:** CLEANUP_FAILED (not empty-success CLOSED), closing, lease/plan/cleanup/producer_quiescent None. Real retained producer signal is DONE/noncancelled/None. Slot body_task/attempt/route_removal/finish_permit absent, finish_attempted True, unretired; causes generation 1/acknowledged generation 0; cursor remains None. Sticky tracker fault is CLEANUP_REQUEST_FAILED. These follow the actual failed-resource finish path, without granting terminal-source authority.

### Stage-specific ordinary start state

| Stage | Ordinary status acknowledgment | Initial start attempt/future, if passively retained |
| --- | --- | --- |
| never_started | None / unclaimed throughout | Real unbound initial attempt is revoked/removed by native close, original/candidate absent; its unrelated future remains pending/noncancelled. |
| rolled_back_start | Exact actual start permit / rolled_back throughout | Genuine rollback acknowledgment clears original/candidate and settles the initial future DONE/None; preserve real transaction outcome/release. |

The pending unbound never-started future is not the route-attempt future, cleanup settlement or a capture-blocking bound original. Do not settle it or equate “some future pending” with pending-original capture refusal.

## Separate manager M and database custody

All original body assertions already return in ROOT's fresh baseline. Capture subsequently sees no physical or status-bound pending original, performs its real provider-body release and real session finish. Measured M is exact SafetyBlockedError with args `("turn_safety_blocked:provider_operations_unproven",)`, cause RuntimeError args `("operation_coverage_unproven",)`. It is distinct from P and C.

Additional strict observation would retain actual capture.finish_task, manager finish operation and coordinator outer barrier before native registry removal; these terminal noncancelled tasks must propagate the identical M. Retain actual three safety/stop/join background tasks/results, no reconciliation or task-construction fallback. Capture body_released True, session_finished False, cleanup_errors `[M]`, global custody held; same admission/TurnBinding, coordinator SAFETY_BLOCKED with sealed native drain, sticky tracker fault. These exact task/root identities are not independently measured by the baseline summary.

The existing orphan body does not append C or cleanup.owner to database error/task lists. Do not report a baseline `[C, M]` list as measured. A future explicit passive observation convention could retain the actual C/owner only after final body completion, immediately before calling the genuine capture close once in the same task, producing database errors `[C, M]` and tasks `[cleanup.owner, capture.finish_task]`. No replacement errors or simulated finish. Actual database finalization outside M's catch must then raise the identical first C—not M or a new PermissionError—before shutdown/disposal/scratch deletion/process-lease release. Hold all real roots/tasks/errors until exact normal child exit. This is proposed custody, not an implemented or qualified fact.

## Minimal passive seams and reuse constraints

The inline body already exposes nearly everything needed. A later scoped private-body/evidence proposal could:

- Retain initial owner/record/slot/start-attempt/future immediately after real owner yield, before any setup await.
- Retain actual lifecycle/citations/native_factory, existing originals/attempts/task/error/return/state/acknowledgment/network lists, pre-snapshot, receipt key, ordinary acknowledgment/cursor and lease/producer before cleanup. Do not add a second trace/factory/ack observer: use the existing lists and exact delegates.
- Retain actual cleanup/owner/settlement/P immediately after request/P creation and before first await.
- Publish final result/rejection/phase/futures and body_complete only after **every** original assertion through :438. Preserve the original snapshot equality and later checks; do not move completion to :409's earlier snapshot check or add another read. Retain exact existing data/error objects, not inferred substitute results.

Local lifecycle originals is an overlapping owner-originals subset, not a new disjoint custodian. There is no route adapter inventory. Owner and capture-setup inventories remain separate; direct lexical install/start/orphan-insert/snapshot UoWs must not be fabricated into an observed owner list. Never append a native original twice or deduplicate evidence to hide custody errors.

A future observer of the actual capture-close binding can preserve normal/primary propagation, require full body completion before inserting C, and delegate the saved close once unchanged. Narrow native task/identity/DB-root utilities are reusable. Persistence/pair probes assume a committed route-removal original, nonempty cursor and PermissionError/CLOSED; the empty-three contract assumes sealed checked_empty and successful applied scope. Neither is compatible with this **unsealed rolled_back source rejection/CLEANUP_FAILED** contract. Do not broaden either via generic error classes or alternative acknowledgment/phase predicates. Any shared extraction or new probe needs independent scope/review; none is released here.

## Read-only source witnesses

Under `apps/core/src/tuntun_core/`:

- `services/search/operation_handoff.py`: `14bc25e723e5e322ac0d8f804359b5f5f6c4351eaa02b9e1ddbf0a396dfb39fc`
- `services/search/route_authorization.py`: `18f2e2fbf61252405435e76674abdb3aafe6a7674c38e70b0fe55c95f182bb35`
- `services/search/status_writes.py`: `b20942e10acda979dbeb2190eeeb7285f1ad3c5696757c707366f45e87879242`
- `adapters/sqlcipher/search_status_repository.py`: `bea4b00823d68edf04bdd1160d5a0d59842b8de4b693da0153b1dfa22f7cc2b2`

Accepted `tests/fixtures/search_subject_capture.py`: `ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759`, real close :304–376. These are source witnesses only, not edit targets. No change to orphan data/authority, cleanup semantics, already-released pair, empty-three or Gate B/D is implied.
