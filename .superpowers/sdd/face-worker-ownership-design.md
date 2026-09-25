# Face worker input ownership design — 2026-09-20

Status: bounded design note only. No model format, matcher backend, runtime,
calibration rule, production activation, or production composition is proposed.

## Decision summary

There is a confirmed ownership defect. `YuNetSFaceAdapter.observe` creates views
over caller-owned `BoundedFrameHandle` buffers, submits those views, and clears the
handles in its coroutine `finally` (`face_yunet_sface.py:71-100`). Cancellation can
therefore zero memory while the one executor thread is still reading it. A bounded
synthetic diagnostic reproduced this deterministically: after cancellation, the
blocked worker observed zeroes instead of the original second read. This is an
ownership defect only, not evidence of a production model or matcher.

`require_activated` also returns a caller-owned `ActivatedModel` lease
(`registry.py:723-777`). The observation adapter discards that owner and keeps only
`model_id`/`revision` (`face_yunet_sface.py:110-128`); enrollment retains the token
but never closes it (`face_enrollment.py:373-404,462-487`). Frames and the exact
activation lease must consequently have the same real-job lifetime.

**Recommendation, subject to the approval below:** add a synchronous owned-job
submission API to `BoundedIdentityWorker` and transfer the original handles plus
activation lease into it. This is the smallest truthful lifetime: no duplicate raw
media, no blocked cancellation of the event-loop task, and the worker slot remains
occupied until native work and cleanup actually finish. Keep current `run(...)`
unchanged for compatibility; only face work uses the new API.

## Required owned-job contract

Add a synchronous API alongside, rather than replacing, `run`:

```python
def submit_owned(
    self,
    job: Callable[[], ResultT],
    *,
    close_inputs: Callable[[], None],
    cleanup: Callable[[ResultT], None] | None = None,
) -> Awaitable[ResultT]: ...
```

The synchronous call is the ownership boundary. On entry it consumes one
single-use owner containing all frame storage/views, the exact activation returned
by `require_activated`, and eventual runtime/native input objects. Once the call is
made, the caller must neither clear nor close them. Returning an awaitable keeps
ordinary call sites concise while avoiding the ambiguous “async function was
created but never entered” transfer point.

The worker should implement a private, locked, single-use job state with
`not_started`, `running`, and `closed` transitions. `close_inputs` is idempotently
claimed by exactly one path. Required behavior is:

1. **Admission rejection:** consume and close the job synchronously, then raise.
   No executor slot was acquired.
2. **Executor submit failure:** close inputs, release the admitted slot, preserve the
   submit error as primary, and attach/report any close failure.
3. **`asyncio` wrap failure:** attempt to cancel an unstarted future. If it cannot be
   canceled because it may be running, install the same completion finalizer used
   for cancellation. Keep the slot until that finalizer finishes.
4. **Normal execution or backend exception:** the executor wrapper closes inputs in
   `finally`, before its concurrent future becomes done. The activation lease is
   therefore open for every backend/native read and closed before a result or error
   becomes observable.
5. **Queued cancellation:** if propagation cancels the concurrent future before the
   wrapper starts, its done finalizer closes the not-started job. A running job is
   never closed by the event-loop cancellation path.
6. **Cancellation during execution:** return cancellation promptly to the awaiting
   coroutine, but retain the job and admission slot. On real completion, close
   inputs, clean a successful late result, then release the slot.
7. **Late result cleanup failure:** record the first cleanup failure, then release
   the slot after the cleanup attempt. Poison future admissions and surface the
   failure from `shutdown`, matching the current fail-closed intent at
   `worker.py:63-112`; do not retain the slot forever. An owned-input close failure
   must be recorded separately from an ordinary abandoned backend exception so it
   cannot be swallowed by the current `future.result()` exception path.
8. **Shutdown:** `cancel_futures=True` may cancel queued jobs, so their done
   finalizers must close inputs. Running jobs finish and close before shutdown
   returns. Each admitted job releases exactly one slot after all applicable cleanup.

This closes two holes in the current code: `asyncio.wrap_future` is outside the
submit error guard (`worker.py:36-43`), and the worker owns only late *results*, not
inputs (`worker.py:45-55,80-99`).

## Two frame-lifetime approaches

### A. Transfer original handles (recommended)

An `OwnedFaceInputs` holds the validated original handle tuple and the exact
activation lease. Its close operation attempts every frame wipe and activation
close, preserves the first error, and is idempotent. The executor job creates/uses
views only while this owner is live. Cancellation of the awaiting task does **not**
make `BoundedFrameHandle.cleared` true until the blocked native call returns.

Benefits: no second raw-media allocation; existing limits remain the actual bound
(five observation frames or five-to-ten enrollment frames, each at most 2,000,000
bytes); no hidden sensitive copy; simplest proof that neither frames nor model
descriptors are invalidated while in use.

Cost: it conflicts with the present
`test_frames_are_wiped_when_match_is_cancelled` expectation that original handles
are cleared before the native backend is released. The test must instead assert
that handles and activation remain live and bytes remain stable while blocked, then
are cleared/closed before the worker slot is released. This changes an observable
retention guarantee and needs explicit approval; it must not be weakened silently.

### B. Worker-private bounded copies

Before ownership transfer, copy each frame into a job-owned `bytearray`, create
views over the copies, and immediately clear the original handles. The job retains
and wipes the copies, plus closes the activation lease, only after real native
completion. The same owned-job state is still required for admission, submit,
queued-cancel, exception, and shutdown paths.

Benefits: preserves the current observable assertion that original input handles
clear promptly on cancellation and avoids changing the public `observe`/`enroll`
signatures.

Costs: the system still retains raw frame content after cancellation, just in a
less visible allocation. With current bounds this adds up to 10 MB per observation
job or 20 MB per enrollment job. Since `max_pending` permits four admitted jobs,
the theoretical copy-only bound is 40 MB or 80 MB respectively, despite one worker
thread. Copy creation itself needs a rollback/wipe path for partial allocation and
admission rejection. This approach is acceptable only if the approved guarantee is
specifically “clear caller handles promptly,” not “retain no raw frames after task
cancellation.” The retention documentation and tests must say that plainly.

Delaying task cancellation until the native call finishes was considered but is
not recommended: it would preserve current caller cleanup placement at the cost of
an indefinitely non-responsive cancellation path and would still contradict the
existing test's prompt-cancellation control flow.

## Exact file and API implications

- `apps/core/src/tuntun_core/adapters/identity/worker.py`
  - Add `submit_owned` and its private atomic job/finalizer state.
  - Preserve `run(fn, *args, cleanup=...)` behavior/signature for compatibility.
  - Centralize exactly-once slot release after input cleanup and any late-result
    cleanup; distinguish late input-cleanup failure from an abandoned backend error.
- `apps/core/src/tuntun_core/adapters/identity/face_yunet_sface.py`
  - Retain the exact object returned by `require_activated`; immutable
    `model_id`/`revision` metadata may still be passed to the current fake backend,
    but the lease must remain in `OwnedFaceInputs` until worker completion.
  - If validation after `require_activated` rejects the returned model metadata,
    close that newly acquired lease before raising; the current helper leaks it on
    this path.
  - Replace the coroutine-level unconditional frame clear with pre-transfer rollback
    plus owned-job cleanup. The `observe(...)` signature and consensus behavior need
    not change.
- `apps/core/src/tuntun_core/services/identity/face_enrollment.py`
  - Store the immutable accepted version before transferring the exact activation.
  - Close a newly acquired activation if model/revision validation fails before the
    ownership bundle is transferred.
  - Make the internal matcher boundary an atomic consuming submission (for example
    synchronous `submit_enrollment_observations(OwnedFaceInputs) -> Awaitable[...]`),
    because the current async port plus service `finally` cannot express who owns
    frames/lease after cancellation.
  - The service continues clearing frames/closing activation only on failures before
    transfer; the matcher-owned job handles every path after transfer. Public
    `FaceEnrollmentService.enroll(...)` and template persistence contracts stay
    unchanged.
- `apps/core/src/tuntun_core/services/models/registry.py`
  - No registry behavior change. Treat `ActivatedModel.close` as mandatory lease
    release and test exact-once effective closure; do not add a new activation form.

No other concrete production caller of `BoundedIdentityWorker` exists in the
inspected identity surface; `YuNetSFaceAdapter` is the sole direct caller.

## Test implications

Worker lifecycle tests should cover: admission overflow/closed worker, injected
submit failure, injected wrap failure, cancellation of a queued second job behind a
blocked first job, cancellation of a running job, backend exception, input-close
failure, late-result cleanup failure, and shutdown with queued plus running work.
Every case should assert exact-once close, no close while `job` is running, and slot
retention through cleanup followed by release. After a cleanup failure, the next
admission and shutdown must surface the poison rather than execute more work.

`tests/security/test_face_retention.py` should assert stable nonzero worker reads and
an open activation while blocked, then frame wipe/activation close before admission
is reusable. Under approach A, revise the immediate-original-clear assertion only
after approval. Under approach B, keep it and additionally inspect the private-copy
owner so the test proves those bytes are wiped after native completion rather than
mistaking original-handle clearing for total raw-media cleanup.

`tests/unit/identity/test_face_enrollment.py` fakes should expose a closable activation
and the consuming matcher submission boundary. Add pre-transfer failure checks
(service clears/closes) and post-transfer cancellation checks (service does not
double-close; worker/matcher closes after real completion). These are lifecycle
tests only and must use synthetic bytes/fakes.

## Approval required

Choose one retention contract before implementation:

- **Approve A (recommended):** original frame handles remain uncleared after task
  cancellation until the single worker has really stopped reading them.
- **Approve B:** original handles clear promptly, but explicitly permit one bounded
  worker-private raw copy per admitted job until native completion, including the
  40/80 MB worst-case copy bounds at `max_pending=4`.

Neither choice authorizes a matching backend, serialized template format, runtime,
calibration threshold, real assets, or production face activation/composition.
