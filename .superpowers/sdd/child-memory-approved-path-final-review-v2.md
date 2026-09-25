# Child approved-memory path — final integrated rereview v2

## Scope and evidence

Compared the five changed sections of the supplied final-v1/final-v2 increment
packages, read the complete fix brief/report, and inspected the corresponding
current source/test boundaries. The original final review remains unchanged as
history. Independent comparison of both hash manifests confirms 76 identical
paths, exactly five changed hashes and 71 unchanged hashes. Current SHA-256 values
for all five changed files match the fix report and final-v2 manifest.

Reviewed paths: `child_memory_decisions.py`, `local_memory.py`,
`memory_approval_locators.py`, `test_child_memory_decisions.py`, and
`test_owner_memory_mutations.py`. No source/Git changes, installs, live operations,
or test suite reruns were performed by this reviewer.

The fix report records behavioral RED (12 failed/16 passed), the same focused
selection GREEN (28 passed), and a fresh covering run of all memory integration
plus owner-memory/profile mutations (395 passed). Root subsequently reported fresh
final-v2 complementary tests (267 passed), the separate guest rehearsal (1 passed),
58-file Ruff/format and 26-file strict production typing passes. Existing warning
and typing-scope limits remain. Root's graph rerun reported source-inventory drift
during concurrent checks and was not accepted as green; its quiet rerun and final
preservation audit were pending when this report was written.

## Strengths and original finding closure

- The writer now loads only proposal admission metadata, checks the exact bound
  household/subject/proposal/version, status and expiry, and validates current
  child/guardian/original-consent authority against the real consumed actor before
  selecting the pending body (`child_memory_decisions.py:203`).
- The captured proposal IDs, scope, generations, guardian, original receipt and
  commitment are compared before body access. After admission, all selected
  metadata fields are compared with the full row, followed by the original full
  proposal HMAC, canonical action parameters, target and write checks. These remain
  inside the coordinator's existing consuming unit of work.
- The shared loader (`local_memory.py:347`) returns a bounded scalar metadata
  mapping. Locator reuse preserves its independent current-owner/session checks;
  it introduces no second authority engine, plaintext body snapshot, or relaxed
  worker boundary.
- Regression instrumentation observes execution after preparation has finished.
  For affected generation/relation cases it asserts both writer entry and actual
  grant-consumption SQL before requiring zero pending-body SELECTs and rollback.
  The prepared cases continue to use real P256 assertion verification/grant issuance.
  This meaningfully closes the original child/guardian/receipt ordering defect.

## Issues

### Critical

None found.

### Important — residual of the same admission-order finding

1. **Current owner authority is still checked after reading a pending policy body.**

   Location: `apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py:261`.
   The full pending proposal is selected at line 261. Actual current-owner authority
   is checked only at lines 283–290, after loading that body, and only when
   `final_content` is non-null. The shared pre-body metadata loader at
   `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:354` does not select
   `kind`, so the admission phase cannot currently apply the owner-only policy-body
   rule.

   The direct consuming guardian path can therefore read a pending policy claim
   when the guardian is not the current owner. Approval is eventually denied by
   the later owner-only write check, but the body has already been read. A rejection
   sets `final_content` to null and skips that owner check altogether. Neither a
   valid guardian passkey nor permission to reject a claim supplies owner-only
   policy-body access. The production owner entry protects its own callers, but
   does not establish this invariant for the separately supported internal writer.

   This follows the existing spec's conjunctive child authority and actual-owner
   policy-body requirement plus its global preauthorization rule. Root confirmed
   this interpretation during rereview: it includes pending policy bodies and
   rejection. The fix brief required preserving current-owner rules, not preserving
   their post-body position.

   Required correction: include the pending claim kind in the admitted metadata,
   require actual current owner authority before selecting a policy claim body
   regardless of approve/edit/reject, and compare that kind with the loaded row.
   Preserve current child/guardian/original-receipt checks, the complete proposal
   HMAC, the single consuming transaction, and existing owner-only
   procedural/relational/policy approval checks. No new non-owner route or policy
   exception is needed.

   Add SQL-observed direct consuming-guardian regression coverage for policy
   approval and rejection by an active guardian lacking actual current ownership,
   including an old owner profile-class value with no matching current owner
   authority. Assert writer entry/consumption, zero pending-body SELECTs on denial,
   and complete rollback. Retain positive current-owner policy and ordinary
   guardian non-policy decision cases. Existing new zero-body assertions cover
   child/guardian/receipt changes but do not exercise this policy-body condition.

### Minor

No new Minor finding. The original nonblocking observations remain:

- `memory_projection.py:537`: unbenchmarked all-candidate metadata materialization
  for recall; body/output counts remain bounded. Any optimization must preserve
  later eligible candidates rather than applying a naive LIMIT 6.
- `test_owner_memory_mutations.py:62` and `:79`: broad harness/helper typing;
  production scoped strict typing is not a whole-test-suite typing claim.

## Assessment

**Verdict: With fixes — the internal source increment is not yet acceptable.**

The v2 change closes current child/guardian/original-receipt admission before pending
body access. One Important residual remains at the same boundary: actual owner
admission before pending policy-body access, including reject. No other Critical
or Important issue was identified in the five-file fix or its interaction with
the earlier integrated review. Correct this residual, supply focused regression
and covering evidence, and rereview before accepting the source increment.

Root still owns final verification/preservation gates. This review makes no merge,
built-wheel, installed delivery, browser, identified-provider recall, reapproval/
delete, non-owner guardian-session, or home/physical readiness claim; broader Phase1
work remains active.
