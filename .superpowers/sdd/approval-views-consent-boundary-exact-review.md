# Exact consent-boundary singleton: independent review

**PASS — no blocking spec or code-quality finding in the exact proposal.**
Proposal SHA-256:
`f5a9532185fca56a4cf076c73ff2ffb034680331ad2e528d2025adcf8954bc8d`.
This accepts only the proposed singleton source change and its model requirements,
not an observed model/static/native result or other group C work.

## Preserved behavior

Compared the replacement with the current legacy singleton in
`tests/integration/storage/test_owner_approval_views.py` (base `2ac4ec17…`),
the accepted harness/preference helper, real production approval reader, actual
worker helpers and custody proof.

- All five direct SQL expressions, parameter values and ordering remain; the
  write interval still commits, and all read values are detached before close.
  No SQL is relocated across reader launch or an overlapping original.
- The one-year consent boundary, fresh admin session/credential authority,
  one-minute-before-boundary staging, all proposal-deadline comparisons and both
  session-expiry assertions are retained. Existing accepted receipt-backed
  staging replaces only the legacy raw helper.
- `gated_exit` still awaits the real original exit before setting `entered` and
  waiting for release. The original two-second entered wait precedes the clock
  move. Production's post-exit `publication_boundary <= issue_at` check remains
  the cause under test, not a pre-exit or session-expiry substitute.
- One canonical exercise and one separately tracked reader use the existing
  factory. The public reader still owns its own real original; no duplicate
  `owner_original`, cleanup original or authority is introduced.

## Controller and identity analysis

`asyncio.wait((task,))` observes the registered task without implicit child
cancellation when the controller is cancelled. On normal completion,
`_settle_worker` sees an already-done reader and does not manufacture a cancel.
On controller failure, `finally` releases the gate and makes exactly one actual
settlement call. No direct child cancel, extra settle, pending result inspection,
gather or `_finish_pending_tasks` call is added.

The inline reducer implements the reviewed precedence:

1. An existing controller error C wins unchanged by identity.
2. Without C, an unexpected completed operation error O wins ahead of a
   simultaneous settlement error S; S remains retained with its phase note.
3. Expected reader `PermissionError` P is retained as outcome data, never sent
   to the helper as primary. Thus P plus S fails with S, including when S itself
   is a `PermissionError`.
4. A returned model fails the final no-exception oracle only after clean
   settlement. Controller/settlement errors are raised outside that oracle.

The helper receives **only `controller_error`**, as required. With C present,
its own cleanup error may be swallowed by the unchanged helper after being
recorded in custody `errors` and noted on C. The proposal explicitly accounts
for this path: absence of `settlement_error` is not interpreted as successful
custody, and the same C still escapes. The actual S remains in custody; no
registration/error is cleared and no second cleanup attempt is introduced.

`task.result()` is called only when done and captures the actual completed error
once. The helper skips `worker.exception()` for a cancelled task, so this path
does not replace the reader's actual cancellation with a controller assertion.
Raising the retained P inside the final `pytest.raises(PermissionError)` preserves
the original oracle without allowing a controller/settlement PermissionError to
count as reader denial.

## Required evidence still pending

The proposed 16 controller-model cases cover the meaningful branches, including
expected denial versus proof failure, C/O/S identity precedence, controller
PermissionError, reader cancellation, timeout before entered, boundary-patch
failure, second settlement interruption, unresolved registration and pre-task
reader-construction failure. In particular, model cases 11–14 must use the real
helper's suppression/registry behavior rather than a simplified settling stub.

ROOT should retain the stated requirements: extract the exact controller and
actual `_tracked_worker`/`_settle_worker`; use actual asyncio tasks; count one
settlement per allocated child; prove non-propagation before helper cancellation;
check `is` identities and custody errors/notes; perform explicitly model-only
teardown for intentionally retained children. Do not count that teardown as
native proof or claim the model covers canonical outer-timeout/native ownership.

No model result was reviewed or executed here. Application remains subject to
ROOT's model acceptance, unchanged-source/application-scope check, static checks
and bounded native singleton/control verification. Failure evidence must remain
visible. Shared timeout, helpers and broader lifecycle controls stay unchanged.

## Verified pins

```text
f5a9532185fca56a4cf076c73ff2ffb034680331ad2e528d2025adcf8954bc8d  .superpowers/sdd/approval-views-consent-boundary-exact-proposal.md
2ac4ec1704c2318c8b16d25d514493a497d0b20b7d179a3cee3eef4960b4747e  tests/integration/storage/test_owner_approval_views.py
17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc  tests/owner_lockout_support.py
329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97  tests/fixtures/owner_lockout_custody.py
```

Only source reads and this Markdown edit occurred. No source/application edits,
Python/import/static/model/native/test/Git/network/installed actions. No approval
of other C cases or the design-only major home protocol is implied.
