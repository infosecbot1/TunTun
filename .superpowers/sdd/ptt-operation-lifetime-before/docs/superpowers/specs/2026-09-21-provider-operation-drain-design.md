# Connected provider operation drain

Accepted 2026-09-21, SOURCE/OFFLINE only, uncommitted. Root final-v4: 914 passed;
independent reviews, statics, exact reviewed hashes and preservation verified.
Full Phase 1, global privacy coverage and real home/robot qualification remain open.

## Scope and decision

Internal correctness repair under the user's small-design preapproval. Preserve
the full Phase1 goal, the accepted native-session/registered-task/stream repairs,
and all392 captured dirty paths except explicitly assigned overlaps. No Git writes,
installs, new dependencies, network/listener/browser/SSH/VPN/Reachy/provider calls,
installed DB/Keychain/credentials or commissioning. Existing offline tools/private
synthetic SQLCipher/native/physical/provider fixtures only.

Actual AttemptRunner starts authorization/reservation before registering a budget
pair. Actual coordinator can therefore join an empty task set and scan before an
unregistered runner's first reservation commits. Reservation counts and registering
the whole PTT finalizer cannot repair this: the former starts too late, the latter
can self-join session cancellation. Choose a bounded passive lexical registry,
consumed by the existing coordinator between task drain and budget scan. A new
cancellation controller or UUID completion receipt is unnecessary and rejected.

This increment connects registry, real runner, session owners and every production
runner factory. It is not accepted as an unused utility. It does not yet cover PTT
deadline/quarantine/late transport cleanup, search decide-to-answer ownership,
router gate/claim work outside attempts or a global closed-privacy budget sweep.
Those remain commissioned work; public global privacy stays unavailable.

## Passive registry

New `services/privacy/operation_lifetime.py` provides PrivacyOperationTracker,
opaque TurnBinding/OperationLease/TurnDrain and a closed CoverageFaultCode enum.
It neither cancels tasks nor owns provider transport, DB or native reopen.
Construction accepts exact PrivacyAuthorityStore or None; permitNone is valid
exactly for authorityNone. Bind lazily on first use to one running loop/thread,
then reject cross-loop/thread operations. Production initial bounds are1live turn,
16live lexical operations and4private waiters. These are explicit conservative
limits, not inferred from eight reservation slots. Pre-entry capacity denial starts
no work, does not evict live entries and does not itself poison coverage.

API:

```python
PrivacyOperationTracker(authority, *, max_turns=1, max_operations=16, max_waiters=4)
tracker.admit_turn(household_id=household_id, turn_id=turn_id, permit=permit)
tracker.require_active_turn(household_id=household_id, turn_id=turn_id)
tracker.enter(binding)
tracker.require_not_joining(binding, requester)
tracker.seal_turn(binding)
tracker.retire_turn(binding)
tracker.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
lease.require_active()
lease.suspend_body()
lease.resume_body()
lease.finish_body()
drain.require_not_joining(requester)
await drain.wait(deadline=loop.time() + timeout)
drain.require_drained()
```

Expose read-only `authority` for exact composition validation; no diagnostic API
whose only caller is a test. No retained-future or global-drain API until its actual
consumer is implemented. Handles are process-local, not serializable proofs.

Turn state ACTIVE -> SEALED -> RETIRED. Insert then synchronously recheck native
permit when admitting a turn/operation; rollback rejected admission. Exact tracker,
binding identity and household/turn must match; unknown IDs never auto-admit.
Native closure invalidates new entry but not cleanup of admitted work. Native
reopen allows a genuinely fresh permit/binding, never refreshes an old binding.
Retire only a sealed empty healthy turn after successful lifecycle release. Remove
its live map entry and invalidate the handle; no historical UUID tombstones.

Lexical entries use identity integer keys/strong references, not arbitrary task
hash/equality. Entry records the actual executing task, not its entire lifetime.
Use base asyncio.Future completion/callback APIs for defensive owner-exit checks.
On active body task exit before finish_body, latch OWNER_EXIT_WITH_OPEN_BODY. On
callback registration failure latch CALLBACK_REGISTRATION; on unproved source
closure latch SOURCE_CLOSE_UNPROVEN. Store only first code and saturated bounded
count, no exception/content history. A sticky fault prevents every subsequent
admission/drain qualification even at known zero; cleanup still removes terminal
records. No reset/reopen/canceller is added.

At async-generator yield, suspend the execution-task binding without removing the
entry; finally resume on the actual new driver, including aclose/athrow. Remove
old defensive callbacks and guard queued old callbacks with a binding token.
Cleanup resume does not recheck ACTIVE/native admission. New retry admission does.
finish_body is idempotent and removes the lexical entry/callback. A started,
suspended unclosed stream remains pending; never-started streams enter nothing.

Drains use bounded private notification futures and monotonic deadlines. Check
identity/sealed/fault/zero with no await gap before waiter registration. Timeout or
cancel detaches only the waiter, never work. Self-join is rejected for currently
executing selected bodies, not silently excluded. A suspended generator consumer
must close it before finalization; arbitrary dependency graphs are not inferred.

## Session owner and accounting order

Coordinator optional `operations` must pair with its exact privacy authority.
Tracked start additionally requires household_id, admits/stores a binding inside
the existing lock before ACTIVE. Manager passes real fresh/deferred household and
preserves original native permits/rejected-start cleanup. Standalone old fixtures
without tracking keep existing signatures/behavior.

Before any manager finish/cancel owned-task creation OR existing-task await, call
coordinator.require_operation_join_allowed(turn_id). Repeat for direct coordinator
finish/cancel/recovery and barrier entry. Check original requester before spawning
so requester -> managerchild -> barrier -> requester is rejected without mutation.

Seal synchronously before CANCELLING. Reuse the exact drain for recovery. Existing
Reachy first invocation and registered-task cancellation/join order stays intact.
After a successful registered-task join, wait for lexical drain using existing
tracked_join_timeout as its separate bounded window, then recheck immediately
before actual budget reconciliation task creation. Timeout/fault skips scan and
keeps SAFETY_BLOCKED with bounded content-free failure code. No locks across waits.
Successful release retires binding before publishing IDLE; no false success if
retirement fails. Preserve completion callback/accounting and recovery semantics.

## Runner ownership

Optional constructor operations is concrete exact PrivacyOperationTracker. After
pure argument validation, resolve actual template household/turn and enter before
first provider/preauthorization/reserve await. Hold one lease through all retries,
UoW termination, provider close and joined accounting. Check lease.require_active
before each retry's admission; do not create a replacement binding. Finish lexical
body in finally while the surrounding conversation may continue.

Preserve run/stream public call signatures, typed failures, retry limits and all
accepted joined-close/accounting behavior. Wrap yields with suspend/finally-resume
in the actual generator, not a bare async-for forwarding wrapper. Terminal-marker
lease may conservatively remain through final resume/close; no duplicate accounting.

Track source closure independently of accounting: mark unproven immediately after
invoke returns a source, proven only after close_streams succeeds. If an acquired
source escapes unproved, latch SOURCE_CLOSE_UNPROVEN before removing the operation.
This includes cleanup task-factory rejection before its coroutine starts. Preserve
original exception and unresolved budget. Missing aclose is legal under existing
port and proves no hidden background-task guarantee. Budget/completion failure
after proven close is not itself an unproved-source fault; genuine scan handles it.

## Production composition

Construct one tracker beside ProductionContainer's native-authority selection,
also when privacy_post_response_enabled=False. Pass through CoreContainer to its
actual detached-Qwen runner, coordinator, controlled-search reasoner runner and
installed OpenAILiveVoiceTurnFactory/per-turn runner. Expose explicit fields/slots
as needed. Production composition must not omit tracking; standalone legacy
CoreContainer/factory fixtures may explicitly omit it. No unknown detached turn
is auto-admitted. Qwen invocation provenance beyond owner-admitted sessions remains
unproved and cannot justify a new owner. No global worker enablement in this step.

## Acceptance

- [x] Actual unregistered runner plus real SQLCipher BudgetGuard regression proves
  cancellation waits for first reserve/UoW exit before scanning and discovers the
  durable row when reservation return is lost, with exact binding/no double charge.
- [x] Real manager/coordinator self-join, timeout/fault/recovery/normal finish and
  bounded repeated retirement preserve safety ordering and do not leak work.
- [x] Runner preauthorization/retry/terminal and real stream migration/suspension/
  explicit close/taskfactory failure cases establish actual lexical coverage.
- [x] Native exact authority/stale/reopen and non-native production paths preserve
  admission semantics; all actual runner factories share the same tracker.
- [x] Focused RED/GREEN, covering root gates, statics, independent task/final
  reviews and392path preservation pass before source/offline acceptance.
