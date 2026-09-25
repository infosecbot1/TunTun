# Minimal shared PTT bridge cleanup contract

2026-09-21. Source-only followup to the frozen installed-failure diagnostic.
No additional executions, tests, source changes, fixture changes, or acceptance.
References below use current repository-relative paths and verified source lines.

## Recommendation and scope

Use one cached bridge cleanup owner and one stable completion result. Distinguish
closed admission from completed cleanup. Every public close and fail-closed path
must observe the same terminal cleanup, even after repeated cancellation of that
waiter. This addresses the demonstrated reader-EOF / supervisor-cancellation race
without changing protocol, deadlines, receipt policy, or adding attachment binding.

Normal shared-owner strict joining is enough for the existing operation tracker,
subject to the error/setup conditions below. It is not a claim that arbitrary
detached children or interrupted fallback cleanup are automatically retained.

Production scope: primarily ssh_ptt.py and its unit tests, plus root's actual
installed regression. Scalar containment may require a small authority close-owner
adjustment in production_ptt.py if preserving raw scalar identity at public close
is chosen. Do not silently expand to SSH transport redesign or tracker APIs.

## Minimal state and joining rules

- `_closed` remains the synchronous admission fence for send/receive. It must no
  longer mean that a concurrent close may return without observing settlement.
  Replace the current early returns at ssh_ptt.py:226–242 with shared observation.
- The first cleanup requester selects the cleanup reason. Publish one owner/result
  identity before cleanup can run, including with an eager task factory. A short
  creation lock or synchronous publish/start gate is sufficient; do not hold a
  lock while awaiting cleanup. Later reasons must not replay protocol cleanup.
- Cleanup runs the existing `_cleanup_protocol` once and attempts process.close
  once on the normal path, including if protocol cleanup fails. Preserve retained
  receipt reuse, decoder finalization, whole-batch validation, ACK admission ties,
  and sticky failure (ssh_ptt.py:244–366). Do not cancel the shared owner in response
  to waiter cancellation or an outer guard timeout.
- The owner's top-level coroutine catches BaseException and returns a benign
  private result. No raw SystemExit/KeyboardInterrupt may escape this new Task.
  Keep per-waiter primary error/cancellation out of that shared result: cancelling
  a reader waiter is not an internal cleanup failure and must not change a healthy
  shared receipt/outcome to CLEANUP_INCOMPLETE.
- Each waiter loops on shielded observation until actual owner completion; remember
  its first caller cancellation and restore it only after cleanup settles. Repeated
  cancel calls must neither cancel the owner nor release the retained caller early.
  Observe actual Task/Future terminal state/result, not an overridable `__await__`.
- `_fail_closed(primary_error=...)` performs the same join and preserves the primary
  under the existing call-site contract; connect/receive/send raise or commit as
  they currently specify (ssh_ptt.py:119–124, :139–191, :215–224). Additional waiter
  cancellation must not replace an earlier primary. Diagnostic notes are best
  effort via BaseException.add_note, never an overridable hook that can skip close.
- A waiter cancelled before it has entered bridge code cannot have created bridge
  work. Once a waiter creates/adopts cleanup, it must not finish before that cleanup
  is terminal. Check cancellation received at the terminal-completion tie as well
  as cancellation during an ordinary shield await.

## Why existing tracker coverage is sufficient on this path

The actual reader is created by `_spawn` and `_create_captured_task`; its real Task
is retained through the guard before startup, with separately retained completion
processing (session_supervisor.py:393, :574–579, :620–676, :682–754;
deadlines.py:433–451; operation_tasks.py:71–117). The dedicated bridge-close caller
is also retained and has `_register_source_close` installed before startup
(session_supervisor.py:2112–2164). Its source-close callback faults on a terminal
error or captured error and retains its own completion ticket (:601–609, :634–642).

Therefore: shared cleanup pending implies at least its initiating retained reader
or dedicated bridge-close caller remains pending, provided strict joining holds.
No direct attachment of the nested bridge cleanup Task is needed for that bounded
lifetime proof. Nested work does not need a registry capability unless it starts
new independently retained provider/operation descendants, which this fix must not
do. Bridge connect precedes the actual live factory/phase (production_ptt.py:400–422);
pre-phase connect cleanup remains that caller's existing lifetime, not a fictional
attached operation.

The outer close guard remains bounded: `_observe_task_until` times out, cancels its
caller Task and returns false (session_supervisor.py:2034–2075). The caller now
continues joining the shared cleanup despite that cancellation, so its existing
retention remains alive after the supervisor returns. Phase body closure cannot
erase that retained child. Existing coordinator drain timeout/restart-required
behavior must remain authoritative; late completion must not reopen a blocked
session. Do not lengthen `_BRIDGE_CLOSE_SECONDS`, cleanup or drain deadlines.

## Failure publication is part of the coverage contract

Internal protocol/process error, internal owner cancellation, failed owner setup,
or unproven fallback close makes bridge failure sticky. A later positive ACK must
not overwrite it. Ordinary waiter cancellation alone is not that failure.

All later bridge-close observers must still learn a cached cleanup failure without
replaying close. Otherwise the reader may consume failure while the supervisor's
registered source-close Task returns None and its fault callback misses unproven
close. Recommend cached-error replay using a content-free bridge error for ordinary
cleanup failures. Distinguish protocol-negative/missing proof (existing outcome
semantics may return normally) from an actual cleanup exception/setup failure.

This deliberately refines tests/unit/poc/test_ssh_ptt.py:941–973, which currently
expects the second close call not to raise after the first process-close failure.
Its sticky final-outcome assertion must remain; any changed repeat-call assertion
must be explicit and supported by no-replay and actual source-close-fault tests.
Receipt/ACK cancellation tests at:605–629 and late-ACK negatives at:632–670 remain
valid: cancellation raised by the cleanup operation itself is not waiter cancellation.

## Creation failure and cancellation before owner startup

Publish setup state before releasing startup. Close only locally owned unstarted
coroutines when task creation rejects; do not close a live coroutine or retry via
direct asyncio.Task construction to bypass the task factory. Track whether cleanup
actually began so cancellation of a newly created Task before its first execution
cannot look like successful cleanup or leak an unstarted nested coroutine.

On creation failure or genuinely unstarted-owner cancellation, allow exactly one
same-caller fallback attempt using the existing cleanup/process contract. Cache the
setup failure immediately, keep admission closed, and let concurrent observers join
a shared settlement Future while that fallback runs. Settlement is benign data;
set it in finally on every fallback exit. Do not expose the caller Task itself as
the shared owner: that can create recursive joins and wrong cancellation ownership.

This fallback must not be described as equivalent to a cancellation-isolated Task.
An inline awaited coroutine can be interrupted; blindly re-awaiting a consumed
coroutine or marking its wrapper done does not prove resource closure. If fallback
is interrupted or terminal close cannot be proved, cache unproven failure and deny
healthy completion; the existing dedicated supervisor source-close callback must
observe that failure and latch SOURCE_CLOSE_UNPROVEN. No healthy zero is justified
by terminal fallback *wrapper* state alone. Actual process.close's shared shielded
owner (ssh_forced.py:1155–1167) can continue independently after waiter interruption;
do not claim it settled without evidence. A stricter all-resources-terminal fallback
would require additional process-owner handling and is outside this minimal claim.

## Scalar containment and circular-wait checks

Capturing errors inside the new owner prevents scalar escape from that owner only.
ReachyLivePttSafetyAuthority._create_close_task creates a raw Task from bridge.close
(production_ptt.py:191–211), not a captured result wrapper. Re-raising a cached
SystemExit/KeyboardInterrupt in that public close can still stop the loop there.
Choose explicitly: map internal cleanup scalar failures to content-free bridge
failure at public close, preserving caller-owned primary/cancel separately; or use
a benign captured close-owner result in the authority too, then surface failure
through its existing ReachyLivePttSafetyError boundary. The first is smaller if
acceptable to the intended exception contract; the second preserves public scalar
identity for caller contexts that already contain it. Test the actual authority
Task composition, not just a directly awaited bridge coroutine.

The shared owner may call only private protocol cleanup and process I/O/close; it
must not invoke public bridge.close/_fail_closed or await a caller/authority task.
Private cleanup currently has that shape (ssh_ptt.py:244–366). The fixture Edge
task and actual SSH close task do not await Core reader or supervisor. Keep that
direction. Release any publish lock before joining; reject an explicit self-join
if one becomes reachable. Reentry by receive's cancellation handler after its first
join is safe only when it observes the same already-terminal cached result.

## Alternatives and required narrow evidence

A lock-only fix serializes callers but leaves cleanup in the cancellable reader;
holding the lock across cleanup also strands observers until that reader unwinds.
Fixture-only shielding changes Edge cancellation behavior but leaves the production
bridge's early `_closed` return and cancelled-close failure publication untouched.
Neither establishes the required shared terminal completion contract.

Require focused actual-owner tests for reader EOF plus concurrent explicit close,
repeated waiter cancellation, cancellation/completion ties, two simultaneous callers,
one protocol/process close, cached failed-close replay, internal cancellation,
scalar containment through authority, rejected creation and prestart cancellation.
The installed Event-gated regression must show Edge ACK consumed, Edge completed,
one receipt/ACK/process close, actual owner release and healthy registry. A held
cleanup negative must show pending operation drain or sticky coverage fault after
the outer bridge-close deadline, never healthy zero. Preserve all accepted malformed
batch/truncated decoder/receipt reuse/sticky ACK negatives. Root owns implementation,
checks, review, frozen hashes and acceptance; this document proposes a contract only.
