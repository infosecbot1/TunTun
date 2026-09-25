# Closed Operation Observation Design

## Purpose and authority

Implement the bounded global operation-drain proof required by the remaining
privacy worker/transport/all-open budget integration. Existing per-turn drains
cannot prove the whole registry empty after turn retirement. This is an internal
observation API, covered by the user's small-design-change approval. It does not
complete global reconciliation, authorize reopening, enable the installed worker,
or qualify Phase 1/home use.

The preceding turn was status-only. Current source still has only per-turn
TurnDrain; the worker/concrete budget interface mismatch is separately reproduced
in privacy-global-budget-trace.md. Main read both global design inputs and actual
tracker/native authority source before selecting this prerequisite.

## Alternatives and selected approach

1. Selected: opaque revocable handles tied to the existing tracker, exact native
   authority object and full closed observation; wait on existing registry events.
   This covers late children without changing admission or cancellation ownership.
2. Checking SessionManager.active or a frozen task list is insufficient: retired
   turns, suspended bodies, completion tickets and retained physical owners differ.
3. A native lock/lease preventing reopen changes the atomic authority contract and
   is unnecessary for this observation. SQL must instead check exact scope inside
   its existing BEGIN IMMEDIATE transaction before selecting rows, then revalidate.

## Interface

In services/privacy/operation_lifetime.py:

```python
PrivacyOperationTracker.observe_closed(
    observed: PrivacyAuthorityObservation,
) -> ClosedOperationDrain
ClosedOperationDrain.require_current() -> None
ClosedOperationDrain.require_not_joining(requester: asyncio.Task[object] | None) -> None
async ClosedOperationDrain.wait(*, deadline: float) -> ClosedOperationProof
ClosedOperationProof.require_current(*, tracker: PrivacyOperationTracker) -> None
```

Both handles use the existing private-constructor key, exact runtime types and
slots; their state is constant-sized. The proof retains its issuer and immutable
observation, not a copied task list. No externally mintable bool/UUID/token proves
quiescence. No serialization, public DTO, authority-store or native API changes.

## Invariants

- Only a tracker bound to an exact PrivacyAuthorityStore can observe closure.
  Reject unbound mode. Require exact PrivacyAuthorityObservation with UUID epoch,
  closed exactly True, integer generation/raw_word (not bool), equal to one fresh
  native state_snapshot in every field. A plain object/subclass is not accepted.
- Capture with state_snapshot, so exhausted sticky closure remains observable.
  Do not use the verified-owner reopen observation API to acquire cleanup proof.
- Every check enforces loop/thread affinity, exact handle/tracker identity,
  current native observation and sticky tracker health. A proof additionally
  requires the whole live _entries registry empty, then rereads native state.
- Bodies, suspended bodies, retained Futures and pending completion tickets all
  remain obligations. Retiring a drained turn during a wait is valid; do not
  dereference an old binding as the basis of global observation.
- Empty healthy entries may succeed while admitted sealed/unsealed turns remain;
  the unchanged closed word denies new bodies. This does not certify robot safety,
  coordinator background tasks, manager finalizers, database rows or all process IO.
- Never admit, enter, seal, retire, cancel producers, discover process tasks or
  change a permit. Existing cancellation owners continue to do that work.
- Self-join checks inspect every current entry's body task and unfinished retained
  Future by identity, using base asyncio.Future terminal inspection. The caller
  must check before spawning a wrapper; wait checks the actual caller itself.
  A suspended body's former owner is not an inferred execution owner.
- Reuse existing _waiters and _max_waiters with per-turn waits. No new history,
  polling loop, per-scope waiter registry or cached success. Timeout/cancellation
  releases only its waiter, never erases or cancels tracked obligations.
- Deadlines are finite absolute loop deadlines, rejecting bool/non-numeric values.
  Pending waits never refresh them. Match existing TurnDrain semantics: already
  empty healthy scope may return synchronously without a timed await.
- Validate scope/health before each wait, after each wake and on exceptional exit;
  proof creation repeats all checks. Native-only transitions need not wake waits;
  the next tracker wake or original deadline observes invalidation.
- Reopen, reopen/reclose, a later ordinary close, epoch mismatch, wrong raw word,
  foreign issuer, later coverage fault or newly pending registry state invalidate
  old proof. Cleanup does not stop future correctly authorized admissions after a
  genuine reopen. Exhausted repeated closure may be the same observation.

## Tests and completion evidence

Use actual native authority and real tracker, no provider/hardware calls. Test
healthy empty and admitted-empty closure; open/stale/foreign/malformed/unbound
observations; lexical and suspended bodies; retained Future and completion ticket
attaching a late child; empty sticky fault; exact caller and retained-task self-join;
mixed global/per-turn waiter capacity, timeout and cancellation; retirement while
waiting; reopen/reclose and same-UUID replacement; threaded transition; exhausted
authority; foreign loop/thread; bounded repeated scopes. Every started task must
be joined, including negative tests. No arbitrary sleep establishes causality.

Behavioral RED must demonstrate absent API before source implementation. Later
tests that are green on first run are controls, not fabricated historical REDs.
Independent task and final reviews plus fresh covering/static gates are required.

An integration witness uses actual SessionManager/TurnCoordinator/AttemptRunner,
native authority and a private migrated SQLCipher factory. Hold the real reserve
commit in its existing worker thread, close native authority and cancel the
unregistered runner: global proof must remain pending until the real SQL worker
and operation body terminate. A resulting orphaned open reservation is evidence
for the later all-open reconciliation, not proof that accounting already finished.
After observing it, use existing per-turn cleanup and verify release/idempotency.
Use default coordinator deadlines and join all workers in finally.

- [ ] Real global proof and invalidation behavior implemented and reviewed.
- [ ] Existing per-turn/PTT/search ownership and native CAS tests remain passing.
- [ ] Real late SQL reserve/worker termination and post-proof cleanup are covered.
- [ ] Dirty baseline preserved outside assigned source; no Git or live operations.

## Remaining integration after this prerequisite

The next design connects the same exact scope to worker effects, keeps budget
operation drain independent of failed physical acknowledgements, checks existing
manager/coordinator retained owners for transport completion, and reuses the
actual Guard/reconciler for reservation-driven all-open transactions. Source
coverage audit must confirm every composed reservation/provider-call producer
uses this tracker and the same UoW. No empty tracker implies household provenance.
Those integrations remain requirements of the active full Phase 1 goal, not
optional work or satisfied acceptance items for this prerequisite.
