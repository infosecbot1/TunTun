# Closed-global operation observation contract — design input only

2026-09-21. Source-grounded recommendation; no implementation/enablement/reopen.
Read requested inputs and actual sources using systematic-debugging; paths are relative.

## Recommended minimal tracker API

```python
PrivacyOperationTracker.observe_closed(
    observed: PrivacyAuthorityObservation,
) -> ClosedOperationDrain

ClosedOperationDrain.require_current() -> None
ClosedOperationDrain.require_not_joining(requester: asyncio.Task[object] | None) -> None
async ClosedOperationDrain.wait(*, deadline: float) -> ClosedOperationProof

ClosedOperationProof.require_current(*, tracker: PrivacyOperationTracker) -> None
```

Both handles use the existing private-constructor-key convention, exact types,
tracker object identity, owning loop/thread, authority object identity and an
immutable copy of the complete observation. Proof is minted only by `wait` after
the checks below. No bool success cache, public constructor, permit or turn ID.
The proof means **all entries in this tracker have drained under this observation**;
it does not mean all process Tasks, safety acknowledgements or budget rows settled.

1. Require exact bound `PrivacyAuthorityStore`; reject the explicit unbound tracker
   mode for this API. Exact observation/field types: UUID epoch, `closed is True`,
   int generation/raw word (bool rejected). Compare all fields to one fresh
   `authority.state_snapshot()`. Bind the handle to that exact authority object.
2. Use `state_snapshot`, not `observe_closed_for_verified_owner`: observation for
   cleanup must work at native exhausted/sticky-closed state, which cannot reopen.
   This adds no authority-store method and changes no native CAS contract.
3. `_healthy()` must pass even if entries are empty. Existing sticky coverage faults
   invalidate both waiting handles and previously returned proofs permanently.
4. Scope is the whole live `_entries` registry, never `SessionManager.active`, a
   turn UUID query, or a frozen list of retained Futures. All bodies, suspended
   bodies, retained records and pending completion tickets count. Completion may
   attach further descendants after close/seal; existing entry lifetime covers them.
5. A proof check repeats affinity, identity, current observation, health and global
   emptiness, then rechecks native observation before returning. A pending check
   does not require emptiness. The final native load is an observation boundary,
   not a lock that prevents a concurrent native transition immediately afterwards.
6. Do not call `admit_turn`, `enter`, `seal_turn`, `retire_turn`, or mutate permit
   state from this API. Existing coordinator seal/retire remains the sole turn owner.
   Closed native permits already reject new admitted bodies; no permanent seal.
7. Waiting succeeds with an empty registry even if admitted bindings remain sealed
   or unsealed: the unchanged closed native word prevents new bodies. Retirement
   while waiting is valid; do not dereference stale `TurnDrain`/binding afterwards.
   A same-UUID replacement requires fresh admission after reopen; the old native
   observation then fails. Fresh handles can observe later scopes independently.
8. Check self-join against every live entry's `task` and every unfinished retained
   Future that is the requester, including sealed bindings. Perform this on the
   original caller BEFORE creating/joining any shared wrapper Task, and inside wait.
   Suspended owner tasks are intentionally unbound; never infer task ownership from
   an earlier owner after `suspend_body`. Their body still prevents emptiness.
9. Reuse `_waiters` and `_max_waiters` globally with per-turn drains. No per-scope
   history or copied task set, no additional retained handle registry. Each active
   wait consumes one existing bounded slot; handles themselves retain constant state.
   Timeout/cancellation releases its waiter only, never cancels work or retires data.
10. Use the caller's existing finite absolute deadline; no reset after wake/retry.
    Validate scope/health before each wait, after every wake, on error/timeout and
    before issuing proof. Native transitions alone do not currently notify tracker
    waiters; rejection may be observed on the next wake or deadline, not instantly.
    Adding polling or native notification is unnecessary for bounded correctness.

`require_current` on a proof is deliberately stronger than observation equality:
it also rejects newly pending entries and sticky faults. A foreign tracker cannot
consume it merely because its authority epoch/generation happen to match.
Failures: stale scope, unbound authority, coverage unproven, pending, self-join,
affinity, waiter capacity; preserve existing codes/exceptions where applicable.

## Actual cancellation coverage and missing ownership

`services/sessions/manager.py:278` deduplicates/shields `(turn, cancel)` and preserves
the actual owner if a caller stops waiting. `turn_coordinator.py:485` seals the
binding and joins one barrier; SAFETY_BLOCKED refuses automatic retry/recovery.
The barrier starts Reachy safety, delivers exact PTT cleanup, cancels `_tasks`, joins
them, drains operations, then performs existing per-turn budget reconciliation.

PTT is connected: `ptt_execution.py:127` retains the first cleanup timestamp and
delivers it to `session_supervisor.py:1852`, including pre-supervisor requests.
The supervisor wakes its interrupt/cleanup path; transport close and descendants
remain in the operation entry (`ptt_execution.py:178`). No separate PTT canceller.
Search is connected through the installed tracked workflow task:
`workflows/contract_workflow.py:112` registers `execute`; cancellation reaches
`conversation.py:502` search close before finish. Existing engine-handoff tests
cover cancellation at the real decision/answer handoff boundaries.

However `sessions.cancel(active.turn_id, "privacy")` is NOT a universal cleanup
request for all registry entries. `test_provider_operation_drain.py:49` explicitly
admits an unregistered lexical operation, starts real cancellation, and asserts
the body stays live until an independent release event. Its precise missing
request edge is `_Entry.task` -> existing cancellation owner registration; tracker
is passive. Similarly a standalone `_OperationHandoff` PENDING_PLAN has a suspended
lease and needs its actual caller's `close_turn`; no tracker cancel hook exists.
These remain pending/fail closed. Do not cancel arbitrary `_Entry.task`, fabricate
another admission, or silently claim all direct provider/search callers are owned.

Separate retained owners are outside the tracker proof:

- Coordinator `_background` (`turn_coordinator.py:628`) retains safety attempts,
  joins, reconciliations and stubborn tracked tasks. `_retry_reachy_safety:886`
  cancels a timed-out attempt without joining its terminal state; a later attempt
  can succeed. `_release_turn:935` can clear active while that old attempt remains.
  Exact uncovered retained owner: the existing `reachy_attempt:<turn>` Task in
  coordinator `_background`; `cancel` of an absent turn is a no-op, not its join.
- `_reconciliation_tasks` can remain live after timeout and SAFETY_BLOCKED; ordinary
  cancel refuses recovery. SessionManager `_operations` separately retains finalizers
  that await context leases/end callbacks (`manager.py:307`, `:518`, `:586`).
  A cancel owner returning does not necessarily join a simultaneous finish owner.
- No active turn therefore proves neither global entries-empty nor retained-owner
  completion. All checks must still run on that path. Orphan bindings/entries do
  not grant permission to manufacture a coordinator/session owner for them.

Minimal transport-side seam, if root wants full owner completion credited:
`SessionManager.require_closed_cleanup_idle(observed: PrivacyAuthorityObservation)
 -> None`, delegating a synchronous owner-state check to its exact coordinator.
It checks exact current closed scope, no live manager finish/cancel finalizers or
context leases/ending work, no coordinator active/blocked state, no live background,
tracked, cancellation or reconciliation tasks; rechecks the observation at return.
This is an observation, not a new cancel/cleanup implementation. Pending retained
owners cause a retryable transport failure under current effect deadlines; no new
timeout extension or owner recovery. Identity/base-Future terminal checks avoid
crediting a subclass's misleading `done`. Do not expose internal Task collections.

## Effect independence and native transition limit

Keep C11 independent component/transport/budget/audit startup. Budget can wait for
its own closed operation proof while transport invokes/joins existing cancellation.
Do not make budget await a successful transport receipt or full safety barrier.
Reachy failure can leave SAFETY_BLOCKED with healthy empty operations; coordinator
already allows reconciliation before checking safety success (`:725` vs `:774`).
Coverage failure or live producers block budget; failed unrelated acknowledgements
alone do not. If cancellation initiation hangs before requesting a producer's
cleanup, that producer remains pending; unrelated component/audit work still runs.

Capture the exact observation once for an effect attempt and share/pass that scope,
not only generation. Each consumer validates proof before work, after every await,
and immediately before accepting its receipt. Concurrent consumers can have their
own bounded waits; any deduplicated wrapper must retain original-caller self-join
checks and preserve the manager's existing shielded owner on waiter cancellation.
The current worker ports carry only generation; they need explicit scope plumbing
or a shared exact-observation context, never silent recapture of a newer generation.

Reopen changes the raw word; reopen/reclose or repeated ordinary close advances
generation. Both invalidate the old handle even when closed again. At exhausted
generation repeated closes retain the same raw state and reopening is impossible.
Authority-store tests `test_authority_store.py:134` use actual concurrent threaded
close/reopen; no Python-loop-affinity or pre-CAS bool check supplies exclusion.

An observation proof does NOT lock native authority across SQL awaits/commit.
Postcommit rejection prevents stale success attribution but cannot undo a commit.
Concrete hazard: reopen permits a fresh producer while an all-open scan, selected
after an earlier proof check, includes its live reservation. A safe SQL design must
prove fresh rows cannot enter the settled set (e.g. transaction/row-lock ordering
and existing durable evidence), or reject the batch before that unsafe selection.
Historical partial settlement followed by stale-scope rejection is a different
case and can remain valid if accounting evidence permits it. No stronger native
fence is proposed without that actual SQL ordering proof; root/budget work owns it.

## Focused implementation witnesses, not executed here

Use existing synthetic native authority and real tracker/manager/coordinator tests:
hold lexical body; suspended PTT/search body; retained Future after body exit;
completion ticket that creates a late child; sealed fault with empty entries;
original-caller/retained-task self-join; shared waiter capacity/cancel/timeout;
retire while observer sleeps; same UUID replaced after reopen; foreign epoch/store,
edited generation/raw word; threaded reopen/reclose across await and before receipt;
exhausted authority cleanup; no-active with retained entry and with old safety task.
Add transport failure + healthy drained operations -> budget still starts; sticky
coverage failure -> budget cannot start; cancelled waiter -> real owner continues.
Gate old Reachy attempt independently, let retry succeed, and verify tracker proof
does not falsely imply transport-owner success. Keep actual deadline defaults.

Only this report was written with apply_patch. No diagnostic/test process launched;
no native state changed, Git writes, dependency/network/listener/provider/robot/
credentials/installed-DB use. Read commands completed; discovery `rg` no-match and
one unmatched shell glob produced nonzero exits, followed by targeted reads.
