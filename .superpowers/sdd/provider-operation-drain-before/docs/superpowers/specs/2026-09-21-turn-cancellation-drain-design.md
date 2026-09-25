# Turn cancellation: drain before budget reconciliation

## Intent and authority

Repair two reproduced async cancellation bugs as an internal, preapproved small
design change. Keep the existing public API and owners. No Git writes, installs,
downloads, live network, robot, VPN, provider, recording, installed database,
Keychain or credential access. Use existing offline dependencies and private test
databases only. All unrelated work is preserved.

## Evidence and alternatives

The real cancellation barrier starts budget reconciliation before registered
tasks drain (root diagnostic 80558). Late reservation commits can be missed.
Its join-exception handler also mistakes an empty original task tuple for a
successful drain (root diagnostic chunk f70b30).

Chosen: move existing reconciliation creation after verified registered-task
drain and retain an explicit join-failure flag. This keeps ownership, proof cache,
timeouts and recovery semantics. Scanning twice does not establish quiescence and
adds duplicate work. Replacing cancellation with a new global barrier would be a
larger change and would obscure this independently reproduced defect; actual
global operation-lifetime tracking remains required subsequent work.

## Required behavior

1. Initiate the real Reachy stop attempt before cancelling registered tasks.
2. Keep safety and tracked-task join running concurrently under their existing
   retained owners; preserve the current safety-then-join observation order.
3. Create/invoke budget reconciliation only after join returns successfully with
   no pending tasks. An exception is never a successful join, even for no tasks.
4. Stubborn or failed joins perform no budget scan and cannot release the turn.
   Retain tasks and latch failure using the existing recovery machinery.
5. After successful drain, accounting may still run if Reachy safety failed;
   preserve physical-safety failure precedence and never qualify physical safety
   using an accounting result.
6. Preserve exact cached reconciliation proofs across owner recovery, task names,
   task-factory fallback, shielded cancellation ownership, late-registration
   rejection, reconciliation timeout/retention and live-task recovery veto.
7. The reconciliation timeout starts after drain. Do not reduce any configured
   timeout to compensate for removal of the old overlap.
8. Real BudgetGuard must discover a late actual reservation from its canonical
   durable turn binding with empty in-memory proofs, release the proven-unsent
   reservation, and create neither a provider call nor a cost charge.

## Tests and limits

Use deterministic event gates, not arbitrary timing sleeps. Fault-injected joins
exercise the real barrier. A separate private migrated SQLCipher integration test
uses real BudgetGuard reserve/reconcile and real AsyncUnitOfWorkFactory; only
physical Reachy is synthetic. Hold admitted cleanup before reserve so the old
premature scan demonstrably completes before the real reservation commit. Release
cleanup from the observed join stage, independently of an early budget call, so
the repaired path cannot deadlock. Check the intermediate durable reservation and
binding, then final release and harmless empty-proof replay. Release gates and
boundedly join all tasks on every test exit.

This proves only the coordinator's registered-task scope. PTT, search, detached
operations, global privacy quiescence/all-open accounting, production composition,
privacy GET and home qualification are not established by this repair.

## Acceptance

- [x] Deterministic ordering and failed-empty-join regressions fail before source repair.
- [x] Real late-reservation regression fails before source repair and passes afterward.
- [x] Existing cancellation behavior, stubborn-task recovery and proof identity pass.
- [x] Focused and adjacent tests, Ruff, format and strict source mypy pass with warnings disclosed.
- [x] Independent task/final reviews accepted; original dirty paths preserved and no Git writes.

Self-review: bounded internal repair, no unresolved design choice or public
contract change; all requirements map to the implementation plan. User's small-
change preapproval replaces an additional approval pause; Git prohibition replaces
the skill's commit steps. No visual design question applies.
