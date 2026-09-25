# Face worker input lifetime diagnostic — 2026-09-20

Status: confirmed offline synthetic regression, **not repaired**. No model, camera,
production activation, real database, or external resource was used.

## Root observation

Command, from the authoritative linked worktree:

```sh
.venv/bin/python -m pytest /private/tmp/tuntun-face-ownership-check.9ALQgG/test_worker_frame_lifetime.py -q --tb=short
```

Result: **1 failed in 0.25 seconds**, at the assertion that the native worker's
second read of its input equals its first read. The second read was zero bytes.
The fixture uses only a synthetic marker, real `BoundedFrameHandle`, real
`YuNetSFaceAdapter`, real `BoundedIdentityWorker`, and two threading events.
It waits until the backend has read a frame, cancels and awaits the coroutine,
then permits the backend to read the same view again. Cleanup releases and joins
the worker before the assertion; no process or thread is left running.

## Cause and existing test tension

`face_yunet_sface.py:78-86` passes views of the original handles to the worker.
Its coroutine `finally` at lines93–100 clears those handles as soon as cancellation
returns, even if the native worker still owns the views. `worker.py:38-52` retains
the slot and late-result cleanup, but has no owned-input cleanup contract.

The current `test_frames_are_wiped_when_match_is_cancelled` in
`tests/security/test_face_retention.py:227-260` explicitly asserts original-handle
clearing before releasing its blocked backend. That test does not read the views
after cancellation and therefore does not expose the concurrent mutation. The
repair must reconcile original-handle and worker-owned-buffer lifetime honestly;
it must not claim universal zeroization or native cancellation before completion.

See `face-worker-ownership-design.md` for the bounded follow-up design when complete.
The diagnostic is deliberately outside normal test discovery. Its expected failure
is a tracked open defect, not a green-suite result or an accepted implementation.
