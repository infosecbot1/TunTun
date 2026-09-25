# Approval plan — root technical adjudication

2026-09-21. Previous goal turn was a status-only turn: NO PROGRESS.
This continuation verified source owners and corrected the next implementation
boundary. Full commissioned Phase 1 remains active, owner reads 15/19.
No source implementation authorization is implied until the formal task brief.

## Evidence read and checked

Root fully read the 480-line original plan, corrected design, existing product
adjudication, evidence review, client review and pure history-interface proposal.
Root checked actual coordinator execution/replay, action_memory construction,
binding-MAC implementation, consent/profile invalidation SQL, action schema,
memory provider methods, DTO/client/UI lifecycle and actual locator admission.

Accepted Overview's 12-path manifest freshly matches; HEAD remains
f779ee813929fdcf142d4adc681d2704c83f3a09 in the existing linked worktree.
Fresh pre-edit baseline contains 489 dirty/untracked project paths, recorded in
owner-approval-read-baseline.sha256. Twelve Task 1 before-images are preserved
under owner-approval-read-before/. These are existing user/worktree bytes, not HEAD.
Root baseline: 68 contract tests pass with one inherited LangGraph warning;
177 focused admin tests pass. Both exact process handles are terminal.

## Resolved technical choices

1. First accepted action decision is written in the actual
   ActionMutationCoordinator.execute_in_uow transaction, not a nonexistent method
   on ActionExecutor. Real dependencies are constructed in bootstrap/action_memory.py.
   Replay consumes no new original-decision identity. Add same-transaction hooks
   to subject_revocation, consent revocation_handlers and profile data_lifecycle
   invalidation. Preserve prior accepted decisions independently of later closure.
2. Action evidence references action_proposals.id with CHECK(request_version=1).
   Do not call this a composite source/version FK or add an otherwise unused action
   version column. Memory uses its existing exact proposal/version parent key.
   Evidence cascades with its owning request, never restrictive support-row FKs.
3. Ordinary auth binding MAC authenticates ActionBinding, not grant ID, assurance
   or timestamps. New signed decision evidence binds actual accepted facts inside
   the real transition. Existing scalar links and consumed_at are not enough.
   Signed child-record and claim-audit anchors prove subfacts but neither currently
   supplies a complete authenticated legacy request certificate. Unsupported legacy
   requests fail the whole page; no omission, backfill or body decryption.
   Do not create uncalled legacy proof helpers which cannot admit any complete row.
   A newly discovered complete cohort requires an explicit positive proof/test.
4. Existing memory staging has no initiating action-proposal ID, and its actual
   local action provider does not implement memory.propose or memory.expire. Invent
   no called path or causal action-to-memory link. Real approve/edit/reject/expire
   actions retain exact referenced proposal ID/version. Propose records an intended
   link and full immutable-draft HMAC, independently computed by actual memory
   staging. Dedup requires complete signed identity/scope/target/HMAC equality;
   absent underlying source leaves a read-only intention, never a fabricated request.
5. Pure verification consumes bounded primitive snapshots from one authorized
   rollback-only UoW. It performs no SQL/await or successful callback injection.
   Only fully verified immutable request/decision results reach projection.
6. Handle flags have bit 0 for target presence and bit 1 for pending-at-issuance;
   all other bits reject. Absent target requires zero bytes, real zero UUID has the
   presence bit set. Payload 51 bytes, nonce/ciphertext/tag 79 bytes, base64url 106,
   prefixed handle 114 characters. Memory tokens require the exact child subject;
   generic action target is its signed resource ID, not a fabricated actor/subject.
   History-at-issuance tokens cannot resolve for mutation. Compare expected memory
   target against admission metadata before loading profiles or private body.
7. Actual token/read composition belongs to bootstrap/owner_mutations.py. The
   mandatory locator cipher injection moves to Task4B alongside its constructor;
   later reader/history composition remains serialized Task6. Use action_parameters,
   not private extraction from PrivateCommitmentService. Bind actual loopback/None
   LAN fields; no unsupported LAN issuance claim. Legacy locator branch remains.
8. Finite summary code approval.memory.guardian_review is a presentation hint,
   emitted only by current-reader metadata preflight for the existing child-memory
   guardian/consent/version/state prerequisites. Pure historical projection cannot
   assert current eligibility. UI controls require that exact code, memory kind,
   pending state, existing route capability and freshness. Other rows are read-only;
   requires_step_up never supplies eligibility. Resolver still rechecks complete
   current authority and body integrity. A stale hint must fail actual admission.
   This coordinated existing-field presentation change grants no mutation authority.
9. Exact client lifecycle mirrors aware-offset timestamps, ordering, bounded handle
   and summary validation; finite EN/HI maps never render arbitrary server text.
   Full OpenAPI/YAML/TS generation runs under a frozen public import graph. Distinct
   file ownership does not permit tests against actively edited dependencies.
10. Profile deletion currently soft-closes requests. Test its real transaction;
    test physical FK cascades via explicit private-fixture parent deletion, clearly
    labelled schema compatibility. No production proposal-purge consumer is proven;
    do not invent a deployment test or build a purge subsystem in this increment.

All choices above preserve the adopted logical request model, privacy, visibility,
retention and mutation authority. They are internal corrections under delegated
small-design authority, not new major-design approval requests.

11. Action actor generation is captured from the actual staged candidate, never
    resampled. Real auth/local.py subject revocation writes same-UoW closure for
    pending format1 action rows through that generation without changing status.
    Use equivalent stateless repositories in earlier identity/later action_memory
    builders; do not depend on a not-yet-constructed instance.
12. Verified decisions precede closure. Without a decision, first signed closure
    strictly before deadline is closed; at/after deadline is expired. Public
    reviewed_at remains None for both. Actual receipt crosscheck uses resource_scope.

Root MAINREAD all 997 lines of final draft 2a9533ea441638c668549a4a8f7d8461afa48ce1b2f57ae45715edd4fd0a5828
and reconciled the formal design. Self-review confirms all five kinds, called
staging/decision/invalidation writers, exact retained-history proof, no GET body
reads, real resolver/composition and whole-page failure gates are assigned. Task1
is frozen for independent review; pure Task2A may overlap under its own two-path
brief. Remaining source authority is still task-by-task. Baseline passes are not
implementation acceptance or installed/home readiness.
