# Independent owner-approval correction review

2026-09-22. Senior source review, bounded to the final correction wave in
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
All source references below are relative to that checkout.

## Verdict

**Spec Compliance: PASS for the bounded correction wave.**
The three original findings and the missed fixture construction identified during
this review are resolved in the reviewed source.

**Quality: PASS for the bounded correction wave.**

Open actionable findings: **Critical 0 / Important 0 / Minor 0**.

This is a source-review verdict. The root-owned frozen-byte full covering test and
static gates remain separate acceptance requirements; this report does not claim
they passed, or claim owner-approval, installed/home, or full Phase 1 acceptance.

## Resolved review finding — required enrollment dependency in privacy fixture

`apps/core/src/tuntun_core/services/identity/enrollment.py:96` adds mandatory
`action_ownership` to `EnrollmentService.__init__`. Production construction at
`bootstrap/container.py:3805` and the ordinary in-memory fixture at
`tests/identity_support.py:457` supply it. However,
`tests/e2e/test_privacy_interrupt.py:758` initially still constructed the same
service with only the former seven positional arguments and
`privacy_authority=authority`.

The existing
`test_privacy_supervisor_interrupt_cancels_enrollment_and_blocks_continuation`
at `tests/e2e/test_privacy_interrupt.py:858` invokes that helper at line 867.
It therefore raised `TypeError` for the missing required argument before the
enrollment, privacy cancellation, and continuation-blocking assertions executed.
This was directly introduced by the correction's constructor change, rather than
an unrelated E2E expansion. A search of actual `EnrollmentService(` construction
sites identifies this as the one omitted caller.

Root corrected only that fixture: import `FakeEnrollmentActionOwnership` from
`tests.identity_support` at line 108 and inject it at line 766, retaining the
required production dependency. I read the complete two-hunk before-relative diff
and verified both hashes:

```text
1aae2c6c63f1b707744e8d974599a164cba45fb552d3b7f191a1606e2f694e94  .superpowers/sdd/owner-approval-e2e-correction-before/tests/e2e/test_privacy_interrupt.py
9cbdc6b242df8ca7c9cb5ba1646bffbaca6f9054b6b1eff511da547aee239c6b  tests/e2e/test_privacy_interrupt.py
```

This is faithful to the same in-memory identity store used by the test; no production
admission path becomes optional. Root reported the exact-selector RED at session
87201 / terminal 4791bb, exit 1, `1 failed, 1 warning in 1.11s`, specifically the
missing required argument. Root then ran
`.venv/bin/python -m pytest tests/e2e/test_privacy_interrupt.py -q --tb=short`:
session 21665 / terminal 2c263e, exit 0, `12 passed, 1 warning in 9.63s`.
The inherited warning was retained. Root also reported Ruff at 4540 / fe9bfa and
format check at 61474 / 91d569 passing. These are root-run results, not executions
by this reviewer. The original 18-file manifest was rechecked after this bounded
fix and all entries still matched. This Important finding is closed.

## Original writer I1: alternate enrollment entries — resolved in source

- `services/identity/enrollment.py:430` and `:438` invoke the shared boundary
  before `consume_in_uow`, in the owning transaction. `:113` covers both active
  and newly opened public `request` scopes; `:126` checks the exact active UoW.
- `adapters/sqlcipher/action_repositories.py:52` reads only exact proposal ID
  existence. Any retained row is rejected independent of the downgradeable format
  marker. Missing mandatory `action_proposals` storage raises at `:65`; actual
  row absence remains compatible. Migration 0004 creates both action proposals
  and authentication grants, supporting the brief's modern-schema adjudication.
- `bootstrap/container.py:3813` injects the stateless SQL boundary without needing
  the later action runtime. Canonical `request_in_uow` and `cancel_in_uow` remain
  unchanged; `services/actions/providers/identity.py:56` and `:70` still use them.
- The real production-built SQLCipher fixture in
  `tests/integration/actions/test_owner_approval_final_boundaries.py:41`, `:80`,
  `:121`, `:159`, and `:184` exercises direct create/cancel, both public wrapper
  scopes, missing-table damage with restoration, and table-present/row-absent
  enrollment. Direct rejection preserves observed grant/enrollment/receipt/history/
  audit state; canonical reuse of the same grant succeeds and authenticates its
  decision. The checks use real staged actions and grants, not authorization mocks.

## Original writer I2: durable prepared replay proof — resolved in source

- `services/actions/executor.py:619` reloads the exact persisted proposal and
  authenticated receipt, requires executed status and the proposal receipt link,
  compares the supplied receipt, and enforces local absence of claim/provider or
  the exact external succeeded claim, original grant, retained provider name and
  receipt link. `action_claim_repositories.py:185` authenticates the stored claim;
  `action_repositories.py:577` obtains the authenticated receipt. Proposal reload
  at `services/actions/proposals.py:558` decrypts/verifies persisted evidence
  without granting current authority.
- The proof delegates to `services/actions/approval_history.py:139`. The added
  optional exact grant check at `:173` supplements existing exact request,
  actor/action, original decision, receipt/claim, chronology and commitment checks.
  No evidence cryptography is duplicated in the API.
- All three required API points call the proof with retained `stored.provider_name`:
  executed replay at `api/mutations.py:409`; durable external-pending completion
  at `:443` before marking/committing; and external finalization at `:581` before
  either its executed return or transition. Existing scalar/intent checks remain.
  The proof performs reads and validation only: no grant consumption, effect
  dispatch, evidence replacement, policy lookup or current-provider selection.
- Legacy `None` is still explicit and checked. `approval_evidence.py:84` only
  returns it after `_checked_events`; `:253` requires marker 0 with no request,
  and `:405` also requires no events. Format 1 missing decision fails at `:90`;
  request/event MACs are opened and matched at `:259` and `:423`. Thus the return
  at `approval_history.py:156` preserves the established legacy branch without
  permitting missing/bad format-1 decision evidence.
- The real local prepared tests at `test_owner_approval_final_boundaries.py:225`,
  `:261`, and `:297` cover healthy byte-preserving replay, missing/bad evidence,
  a validly signed wrong original grant, and actual repository-checked marker 0.
  Unit API assertions retain expired replay without new authority or dispatch.
- `tests/integration/storage/test_owner_overview_snapshots.py:398` exercises the
  real external action coordinator, authenticated SQL claims/receipts, and both
  damage windows after one provider dispatch. The forwarding decorator at `:134`
  delegates the new proof. The provider mismatch witness at `:531` first finishes
  execution, then re-seals a schema-valid retained claim with another provider
  and calls ordinary replay; it does not mutate inside a trusted verifier hook.
  The existing pending transition guard at
  `owner_auth_repositories.py:1353`/`:1430` already rejected that mismatch while
  marking executed. The new executed-replay check closes the actual earlier
  return gap. These distinct behaviors match the author's RED adjudication.

## Original reader I1: canceled pre-exit gates — resolved in source

`tests/integration/storage/test_owner_approval_views.py:241` invokes the saved real
exit directly in the owning task on gate cancellation/error, preserves the primary
exception, and adds cleanup-error notes. Both actual original race wrappers use it
at `:1080` and `:1644`. The contender's publication gate remains after real exit.

The connected cancellation witness at `:279` uses the real reader/factory and the
same helper for deadline/contender/cleanup-error shapes. It preserves the primary
cancellation message, verifies notes and real exit, reacquires the same factory,
and asserts that emergency rescue was unnecessary. Rescue remains in the owning
task so a regression fails an assertion after cleanup instead of hanging teardown.
Real `AsyncUnitOfWork.__aexit__` at `async_unit_of_work.py:433` enforces task
ownership; terminal ownership releases at `:258`. Thus the successful real exit
and reacquisition checks meaningfully exercise the original failure, rather than
an unrelated toy helper. Production async UoW code was not changed.

## Evidence, baseline and review limits

Read in full: correction brief, author correction report, original writer and
reader findings, and all 1691 physical lines of the correction review diff,
including its appended complete new boundary regression from `/dev/null`.
Inspected surrounding production callers/repositories and connected fixtures only
for the three corrections and constructor compatibility. The bounded rereview also
covered the entire two-hunk E2E fixture correction described above.

The comparison base is the exact 18 files under
`.superpowers/sdd/owner-approval-final-corrections-before/`, not HEAD. Independent
`cmp` checks found 16 changed files and the two documented unchanged files.
All 18 live SHA-256 hashes match the author's manifest. HEAD remains
`f779ee813929fdcf142d4adc681d2704c83f3a09`.

Verified artifact SHA-256 values:

```text
a1ebe44bd0546cb66ddb461f687f8f81c0365cf74c891ca65b2824a062ca1491  owner-approval-final-corrections-report.md
6ddd739839ed387afe37589cf65a5e5d31d91296ffbae36fa636ac2d59beef0c  owner-approval-final-correction-review.diff
f6e80648c7cfa10dbaa333eb71e8115a490f2a7caa0f641ae29e74a905ec4289  owner-approval-final-corrections-brief.md
ae3f10aa02f23b3dbdd90d2a0853be143569b35b984cc1fa0af2e9b2072a275c  owner-approval-final-writer-review.md
576b7d1a7a27fdf7f9f3a07462b1cd2739d1b6901e81a097c7876cafa15e0bff  owner-approval-final-read-review.md
```

The author report distinguishes fixture failures/artificial provider experiments
from accepted behavioral REDs and records focused GREENs, Ruff/format, strict
mypy, the inherited warning and mypy note. Those are attributed author results;
they were not rerun by this reviewer. Historical 2844-case evidence was not used
as a passing gate for corrected bytes. Root owns the final expanded coverage,
now 71 modules (69-module aggregate plus the separately partitioned module and
this E2E module), 95 static paths, 39 strict source paths and OpenAPI. The aggregate
was still live at the final bounded rereview, so no full-gate pass is claimed here.

This review used shell text/search/hash/cmp reads only. It performed no Python,
imports, collection, tests, SQL, runtime, network, browser, credential access,
install, Git write or product edit. Only this review report was written.
