# Shared shell fault repair — ROOT verification

Accepted bounded checkpoint on 2026-09-24, before the subsequent receipt
integration edits. This is not full Phase 1 or home-play readiness.

## Result and scope

- Target eleven child-contained cases: 3f2847/session6507 exit0, **11 passed**,
  one existing dependency warning, 32.13s.
- Four complete modules (budget shell, route shell, validation transitions, new
  shared-shell parent): 55f825/session97673 exit0, **123 passed**, one existing
  dependency warning, 131.11s. No deselections. This replaces baseline36b425
  (113 passed, 10 failed, 11 teardown errors; eleven unique problematic cases).
- Prior nine complete modules: e43b36/session24045 exit0, **196 passed**, one
  existing dependency warning, 141.69s. No deselections.
- Together the disjoint full-module runs cover **319 cases across 13 modules**.
  The focused eleven are included in the 123 and are not added a second time.
- Formatting7d6899, final no-cache format-check d4794e (five already formatted),
  no-cache lint8b0dc8 PASS. Independent source Spec/Quality PASS; ROOT read full
  reviewbb72f5, full probe/parent and all three beforeimage diffs.
- Exact post-run manifests a761ef and9d35fb matched all paths and immutable
  capture/owner guards. Raw outputs and final five-path patch are saved.

The two full regression runs briefly overlapped in separate process groups and
unique synthetic database roots. ROOT owned both; each was bounded at180s with
512MiB guard, no bytecode and no pytest cache. All runtime sessions are terminal.
No installed data, credentials, robot, VPN, network, dependencies or Git were changed.

## Native behavior preserved

The four UNKNOWN cases retain logical unresolved ownership after physical close,
with actual DONE/None status settlement and pending-original capture refusal.
The six deliberate cleanup failures retain genuine cleanup owner/result/error,
PENDING cleanup settlement, exact SafetyBlocked finish task, required error order,
and real database-finalizer refusal. The postcondition preserves its original
AssertionError and exact note without adding an acknowledgment. Normal siblings,
native claim ordering, source/SQL/cursor assertions, original inventories and
finally drains are preserved. Exact normal child exit contains the deliberately
retained resources; no successful cleanup was invented. No production code change
belongs to this repair.

## Evidence and continuation

- search-shared-shell-fault-terminal.json: focused eleven and complete four.
- search-shared-shell-prior-regression-terminal.json: complete prior nine.
- search-shared-shell-fault-source.sha256 and
  search-current-checkpoint-source.sha256: accepted frozen source.
- search-shared-shell-fault-review.patch: complete final five-path delta.
- search-shared-shell-fault-independent-review.md: source verdict and reasoning.
- shared-shell-fault-before/: exact three beforeimages.

After this checkpoint, receipt integration was released across eight test/helper
paths. Its seven existing beforeimages are preserved in
receipt-series-integration-before/ (six verified2bd6f1, parent042525; new probe
absentdecef4). ROOT owns five optional factory-plumbing files. The implementer
owns bridge transactions, the new source-linked fault probe and existing series
fault parent extension. The staged final _assert_bound read intentionally remains
unretained until the authentic pre-entry RED is observed. These later changes are
NOT covered by the319 checkpoint and need new verification.

Receipt custody/weak caller/eight cases, other real cleanup and connected deletion
work, major GateB choices, broader integration, installed/home and release checks
remain. Goal remains active; no dependable delivery ETA is established.
