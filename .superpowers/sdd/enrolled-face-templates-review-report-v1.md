# Enrolled-face templates review v1 — needs acceptance-test fixes

Reviewer: /root/enrolled_face_templates_review. Spec Compliance Needs Fixes;
Task Quality Needs Fixes. Production changes satisfy the scoped requirements;
no production-code correctness defect found. No Critical issue.

Important: required acceptance coverage missing in
tests/integration/storage/test_enrolled_face_templates.py:381 and :532.
The consent tests cover bad HMAC, revoked consent and missing receipt membership,
but not missing current consent or replacement by another HMAC-valid current receipt.
The deadline test proves earlier consent/template clamping but never revalidates at
each shorter exact half-open deadline. Add these explicit cases, including rejection
of enrollment-era consent after valid replacement and no renewal at earlier expiry.

Strengths: bounded SQL envelope CASE projections and LIMIT65; same-UoW current
consent/profile/guardian checks; full-set revalidation with original deadline;
context-bound validated managed-buffer decryption and normal/exceptional wiping;
only the permitted immutable read-transport amendment, with no activation/migration/
observer writes/plaintext persistence.

Focused outside-diff checks: ConsentService.require_current_in_uow (HMAC and guardian);
_profile_from_row/_consent_from_row/require_current_owner_guardian_generation and
parse_utc_storage (authorization reconstruction/canonical time);
AsyncUnitOfWork.__aexit__/_finish_exit (exception cleanup and ownership release);
FaceTemplateCiphertext.__post_init__ (exact envelope checks).

Temporal finding resolution: the brief explicitly samples trusted time immediately
after UoW acquisition and rejects expiry before reload; the implementation follows
that sequence and retains original expiry. No second post-read clock requirement is
implied for this prerequisite. Later matching/consumption must sample fresh time;
that cross-task work remains unimplemented, not assumed complete.

Minor: one pre-existing LangChainPendingDeprecationWarning remains separately tracked.
Reviewer read all9 scoped diffs/reports and did not rerun suites; root875 and static
evidence accepted. Historical RED/GREEN not independently replayed.

Controller inspected cited tests: gap is real. Dispatch test-only fixes, run
covering tests, update report, generate v2 and re-review before accepting.
