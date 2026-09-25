# Pre-exit cancellation proposal: independent source review

**SPEC ACCEPT; QUALITY ACCEPT for the exact source proposal. No blocking source
finding.** Model, application/static and native gates remain separate; none has
been executed or approved by this review. Scope is only this definition's three
ordered wrapper cases, not the other pending concurrent tests or home protocol.

Reviewed proposal `3d29d282…` against current views `28a5309c…`, frozen
`deadline-before.py` `d7263540…`, and the actual shared support/custody helpers.
Read-only JavaScript text comparison confirms the complete original target and
`_exit_after_gate` are unchanged between those two source pins (4,593 characters).
The unrelated deadline migration therefore does not invalidate this target's
baseline. The proposal's entire gate/wrapper prefix is literally identical to
the original (1,932 characters), including all five events, delegated real exit,
reader-original identity, contender publication branch and rescue `finally`.

## Source semantics accepted

- Preserves ordered `deadline`, `contender`, `cleanup_error` cases and every
  original cancellation-message, cleanup-note, `exit_done` and
  `not skipped_before_rescue` oracle. The real exit runs on the reader's task;
  the public reader is not wrapped in a second original. In the cleanup-error
  case, the deliberate error still follows real exit and is noted on the actual
  cancellation by the unchanged `_exit_after_gate`.
- The unchanged two-second entered wait precedes exactly the original named
  `task.cancel`. Normal `asyncio.wait((task,))` observes completion without
  propagating controller cancellation. It completes before settlement; the
  helper cannot manufacture the intended cancellation on that normal path.
  Both reader gates are released before its single settlement attempt on all
  controller paths. Failure/interruption remains failure, not a guarantee that
  repeated cancellation always permits cleanup.
- Reader C/O/S slots, controller-only settlement primary, done-only result
  capture, retained diagnostics and inline identity-aware reduction match the
  accepted consent pattern. C wins, then unexpected O, then S. Expected reader
  cancellation remains outcome data and cannot mask S; controller cancellation
  is never mistaken for the reader's expected outcome. With C present, an
  internally suppressed helper proof error remains in custody errors plus its
  helper note, and the worker registration remains retained.
- The acquisition probe begins only after reader completion, release proof and
  cancellation assertions. Its own tracked task allocates/rolls back/closes its
  own `owner_original`; the reader-specific exit patch delegates this distinct
  probe directly to the genuine original exit. The original two-second
  `wait_for` now receives that registered task. Timeout may cancel the probe,
  not the reader. The added rolled-back/exit-complete/terminal-release assertions
  strengthen ownership proof without changing the transaction.
- Probe settlement and reduction are separate and unconditional once allocated;
  no expected-error exception is applied to probe O. Actual operation errors
  propagated by `wait_for` may occupy both C and O slots; identity-aware notes
  correctly avoid treating the same object as a distinct secondary. A later
  `result()` on an already-observed cancelled task can yield a distinct
  `CancelledError`; preserving C and retaining that O is correct, not a reason
  to fabricate identity equality.

No shared helper, import, authority, registration, cleanup policy or timeout
change is required. The canonical helper's existing ten-second wait and actual
settlement behavior remain; this is not a new hard total-lifecycle bound. No
pending gather, `_finish_pending_tasks`, foreign close or registry clearing is
introduced.

## Required source-derived model obligations

Accept the proposed model gate only if it extracts the actual proposal
controllers/reducers **and** its delegated/gated wrappers, together with actual
`_exit_after_gate`, `_tracked_worker` and `_settle_worker`. Do not validate only a
lookalike controller around a preconstructed cancellation. Native original exit
and release proof may be explicit synthetic seams; identify those limitations.

1. Exercise all three shapes with real reader/controller tasks, real events,
   real named `Task.cancel`, and the actual gate helper. Observe the same reader
   task at cancellation and delegated exit, exactly one real-exit delegation,
   unchanged cancellation args/object and cleanup-note text. The probe's
   synthetic ownership seam must check its distinct allocating/entered/closing
   task; do not claim it proves native `owner_original` cleanup.
2. Instrument gates already released and exactly one settlement per allocated
   child. On the intended path reader is done before settlement. On actual
   external controller cancellation during completion observation, prove no
   extra reader cancellation **before** settlement; distinguish any subsequent
   authorized helper cancellation. Test construction/no-child failure too.
3. Wrong/absent cancellation, unexpected return/error, failed real exit proof,
   early entered failure, controller failure before/after named cancellation,
   and settlement interruption must not pass. Exercise the rescue path as a
   negative: genuine rescue may complete, but `skipped_before_rescue` must still
   reject it. Preserve exact C/O/S identity precedence and all retained errors.
4. Probe success, error, cancellation/timeout and proof failure need separate
   coverage, including C+O+S combinations and failure-retained registrations.
   Distinguish an injected `TimeoutError` from an actual `wait_for` timeout;
   similarly distinguish synthetic settlement interruption from repeated real
   `Task.cancel`. No result read from a still-pending child.
5. Model-only release/drain occurs after the relevant failure/retention oracle;
   it must not clear failed registrations, fabricate release or count as native
   cleanup. Preserve an explicit statement that model success proves neither
   SQL/native teardown nor the complete outer canonical timeout lifecycle.

These are qualifications of the proposal's already-required model, not a new
lifecycle or an expansion to other cases. After source-derived model review,
ROOT's exact-change static gate and all three explicit native selectors still
require their own fresh source pins, terminal results and fixture teardown.

## Read-only pins

```text
3d29d282ba40ada4482d298f86bbf9cfa73c8b1bd30132ceed1264d166e81d2c  .superpowers/sdd/approval-views-pre-exit-cancellation-proposal.md
28a5309cec3ad56b6e14884edcc19a3e6758fa6d042b2cca6c511ca4b7e2e785  tests/integration/storage/test_owner_approval_views.py
d72635404d06701dafdcc5e928fc966f3f47272e2581dfdebd1da558b3468697  /private/tmp/tuntun-views-concurrency.dzudZp/deadline-before.py
17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc  tests/owner_lockout_support.py
329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97  tests/fixtures/owner_lockout_custody.py
dd5079fc550521a67303297c3296fafd36674b5aa8c2681af6e92aa83cc239d1  .superpowers/sdd/approval-views-concurrency-design.md
```

Only shell/JavaScript source/text/hash reads and this Markdown write. No source
edit, Python/import/static/model/native/test/Git/network/installed execution.
