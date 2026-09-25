# Consent-next-change singleton: independent source-design review

**PASS for the bounded singleton direction; no blocking source-design finding.**
This is not acceptance of an exact replacement, runtime evidence, any other C
case, or new lifecycle machinery. Reviewed concurrency design
`dd5079fc550521a67303297c3296fafd36674b5aa8c2681af6e92aa83cc239d1` only as it
applies to
`test_consent_next_change_equality_after_actual_exit_never_publishes`.

## Why this is the smallest supported next change

The current original (`tests/integration/storage/test_owner_approval_views.py`,
lines 1717–1820) has one reader task and one post-exit release gate. All five
direct SQL expressions occur before reader allocation: credential selection,
admin-session insert, credential-authority insert, fresh proposal deadline, and
the union of all request deadlines. Existing owned sync intervals can preserve
their exact SQL, parameters and commit/read boundaries without relocating a
read across a concurrent original.

The accepted harness and `_accepted_stage_preference` use the same bound
factory, real identity/consent/action graph and actual staging service. The
accepted receipt helper owns the historical receipt write and restores/verifies
foreign keys before returning. Reusing those helpers requires neither a second
authority nor an overlapping-original exception to shared observation.

The original gate must remain exactly:
real `AsyncUnitOfWork.__aexit__` completes → `entered.set()` → await `release` →
return the actual exit result. The unchanged two-second entered wait proves the
clock advances only after real rollback/exit, while publication is still paused.
Do not substitute `_exit_after_gate`, which would move this to a pre-exit test.

Production `adapters/sqlcipher/owner_approval_views.py:454–499` combines pending
request deadlines and consent `next_change_at`, then rejects
`publication_boundary <= issue_at` **after** the UoW context exits. Preserve the
365-day consent boundary, new future-bound admin session and exact credential
authority, fresh preference staging at `boundary - one minute`, nonempty live
request-deadline set, every request deadline greater than the boundary, and both
session expiries greater than it. Together those distinguish consent equality
from expired proposal/session rejection. Retain the real public reader and
original `PermissionError` oracle; no controller-created denial is evidence.

## Exact replacement review gates

1. Run setup/exercise in the existing canonical worker; register the separate
   reader with `_tracked_worker(h.factory, real_reader_coroutine)`. Do not wrap
   the reader in a second `owner_original`, allocate its original on the
   controller, or use `_finish_pending_tasks` as an additional settlement path.
2. After the unchanged entered wait, advance to the exact consent boundary and
   release the gate. Observe completion with `asyncio.wait` on that registered
   task, not `await task`/`wait_for(task, …)` on the pending reader. The checked
   CPython 3.12 `_wait` waits on its own waiter; controller cancellation does not
   propagate implicitly into the reader. Keep the existing canonical bound;
   add no shared timeout or replacement task.
3. In every exit path, release the gate before invoking `_settle_worker` once
   for the allocated reader. Normal completion must precede settlement because
   `_settle_worker` cancels unfinished tasks. On controller interruption, go
   directly to release/settlement and preserve that controller failure.
4. Capture the completed operation's actual result/error separately. Settlement
   calls `worker.exception()` only to observe it; that is not the reader oracle.
   For cancellation, capture the actual task result exception once; do not
   synthesize a cancellation or replace it with a `task.cancelled()` assertion.
5. Treat expected reader `PermissionError` as outcome data, **not** a primary
   argument that can suppress settlement failure. Invoke the outcome assertion
   only after settlement. Every settlement failure remains a failure even when
   its reader outcome matched. Global `require_owner_observation` follows all
   worker settlement, not the intermediate release event.
6. Preserve actual primary/secondary objects, not just their strings. When
   `_settle_worker` receives an existing primary, it may retain cleanup in
   `custody["errors"]` and return after annotating that primary rather than
   raising. The exact reducer must not interpret that return as clean custody
   or lose those retained objects; do not clear them or call settlement again.
   A guarded final gather is optional only for an already-done task, after the
   actual operation outcome has been captured, and any gather error is retained.

Required error precedence in the local controller:

| Observed failures | Required primary and secondary handling |
| --- | --- |
| Intended reader denial only; settlement succeeds | Original outcome assertion passes; no fabricated primary. |
| Intended reader denial plus settlement failure S | S fails the test; the expected denial does not mask it. |
| Unexpected completed operation U plus settlement failure S, no earlier controller failure | Raise the same U object; retain S and its note/diagnostic. |
| Controller failure C, then operation U and/or settlement S | Raise the same C object; retain U/S by identity. A controller cancellation is not an intended reader outcome. |
| Successful reader model or wrong error, otherwise clean settlement | Fail the original denial oracle; never return the model as success. |

Exact proposal/model evidence should cover each row, controller timeout and
interruption before/after gate release, and interruption during settlement;
count one reader registration and one settlement attempt. Do not claim model
results establish native release. Existing helpers retain failure/quarantine
when cleanup remains unproved; this singleton does not introduce a new promise
that arbitrary repeated cancellation always settles native resources.

## Pins and scope boundary

The design's full views pin `67b734df…` predates current source
`2ac4ec1704c2318c8b16d25d514493a497d0b20b7d179a3cee3eef4960b4747e`.
The singleton is still the legacy definition inspected above; the author must
pin the exact current replacement span and preserve unrelated accepted edits.
Do not treat the older full-file pin as a verified application baseline.

Other checked SHA-256 pins:

```text
63b00a84c8548df7b25f1bef03796c67987ff1f93e9269a69445a877dcc0e473  apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py
47a2d37cc92a06a3a536d53b9846c594343bb0161d6efab06c0c5113f661d810  tests/integration/storage/test_owner_approval_event_storage.py
17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc  tests/owner_lockout_support.py
329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97  tests/fixtures/owner_lockout_custody.py
```

No acceptance of deadline prefetch, contender overlap, the other cancellation
cases, or the major home protocol (`360889a6…`) is implied. That home direction
remains design-only with approval and exact independent review pending. This
review used shell source reads and this Markdown edit only; no source changes,
Python/import/static/model/native/test/Git/network/installed actions occurred.
