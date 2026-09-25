# Task 6 reader production v2 — independent source review

### Spec Compliance

- ❌ **Issues found.** Four of the five production-v1 findings are fully resolved,
  and the fifth's specific `authority_generation` defect is resolved. One adjacent
  fail-closed classification gap remains: a valid stored child
  `guardian_generation` above `2**53 - 1` is still rejected as corrupt before the
  reader can classify the row as unsupported ordinary history.
- ⚠️ **Production-only qualification.** This review covers only the immutable
  three-production-file packet. It does not accept the mutable test files, four
  direct caller migrations, unchanged compatibility gate, cancellation/cleanup or
  SQL traces, final statics, complete nine-module run, or Task 6 as a whole.

### Strengths

- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py:102-109,
  447-476,602-757` now retains the exact normalized proposal, child, guardian,
  consent receipt assessment, and captured authority consulted for each row. It
  repeats and compares the complete immutable assessments rather than only the
  rendered summary. Legitimate early ordinary-history branches retain every fact
  consulted before that branch, without loading proposal bodies.
- `owner_approval_views.py:403-446` preserves the required authenticated two-stage
  same-UoW pipeline: real first owner admission, cursor authentication, full
  stage-one envelope authentication before support selection, same-UoW support
  loading, full verification, then projection. Filtering still occurs only after
  whole-source verification.
- `owner_approval_views.py:477-498,535-543` chains every sampled time against its
  immediate predecessor (`observed_at -> reauthenticated_at -> issue_at ->
  final_now`) while retaining UTC, session, full pending-deadline, and consent
  boundary checks.
- `owner_approval_views.py:512-542,545-587` precomputes each handle and cursor
  expiry, includes the pending request deadline only for pending handles, and
  strictly rejects equality or later at the final publication sample. Empty
  tokenless results acquire no invented token bound.
- `owner_approval_views.py:644-653,706-749` now fails the whole read for immutable
  proposal/captured-request contradictions while treating current
  profile/guardian/consent/status drift as ordinary read-only history. The captured
  authority's exact Pydantic type also constrains `audience` to the two allowed
  literals (`services/memory/child_authority.py:21-42`); removing the redundant v1
  membership predicate does not broaden the accepted audience set.
- `owner_approval_views.py:233-244` removes the invented upper bound from raw
  `authority_generation` while keeping its actual positive-integer contract.
- `owner_approval_views.py:492-543` explicitly rolls back and completes the real
  async context exit before any DTO/token construction, then performs only
  synchronous reconstruction and final fences. No commit, second UoW, body read,
  locator mutation, evidence mutation, or public object escape appears before
  transaction ownership is released.
- `apps/core/src/tuntun_core/bootstrap/owner_read_views.py:36-71,160-201` retains
  exact installed history-material identity, constructs the concrete reader from
  the real authority/consent/factory/key dependencies, binds only approvals, and
  leaves search/status/audit unavailable. `bootstrap/owner_mutations.py:120-148`
  derives history keys from the installed action-parameter object and keeps the
  locator cipher separately constructed.

### Issues

#### Critical (Must Fix)

None.

#### Important (Should Fix)

1. **The scalar profile preflight still treats a valid but consent-unsupported raw
   guardian generation as whole-page corruption.**
   `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py:233-244`
   requires `guardian_generation <= 2**53 - 1` for every selected current profile
   and raises `ValueError` otherwise. The actual `Profile` contract requires only
   `guardian_generation >= 0` (`domain/profile.py:188-215`), and the subjects schema
   requires `>= 1` for a child and `0` for an adult without imposing that upper
   bound (`migrations/versions/0002_profiles_consent_enrollment.py:35-63`). A child
   row with a valid SQLite integer above the JSON-safe bound is therefore
   well-formed persisted history, not malformed metadata. The later real
   `ConsentService.assess_latest_in_uow` deliberately rejects such a value at its
   own consent boundary (`services/identity/consent.py:590-617`), so the reader must
   withhold consent health/hint and preserve the finite ordinary summary rather
   than reject the entire history page. This is exactly the distinction required by
   the brief's unsupported-history rule
   (`owner-approval-reader-implementation-brief.md:281-283`) and the correction's
   instruction to respect the consent bound separately
   (`owner-approval-reader-v1-correction-handoff.md:31-35`). Remove the raw-storage
   upper bound, then branch to ordinary history before invoking the consent service
   when the exact guardian generation cannot satisfy the consent/signed-child
   contract; do not widen those downstream contracts.

#### Minor (Nice to Have)

None.

### Five-finding reconciliation

1. **Exact current-fact revalidation — resolved.** `_Assessment` contains the exact
   normalized rows actually consulted, and the second pass compares the complete
   tuple before reauthentication (`owner_approval_views.py:102-109,447-476,
   602-757`).
2. **Immediate-predecessor clock monotonicity — resolved.** Every retained sample is
   chained through `_window` (`owner_approval_views.py:477-495,535-538`).
3. **Minted-token expiry at final publication — resolved.** Handle and cursor
   expiries are accumulated and checked strictly at the final sample
   (`owner_approval_views.py:512-542`).
4. **Immutable corruption versus stale current authority — resolved.** Proposal and
   captured request identity/operation/target contradictions raise, while supported
   current-authority drift returns ordinary presentation
   (`owner_approval_views.py:644-653,696-749`).
5. **Valid large raw authority generation — resolved as originally scoped, with the
   separate guardian-generation defect above still outstanding.** Raw
   `authority_generation` now accepts every positive storage integer
   (`owner_approval_views.py:233-244`), without changing signed child-authority or
   consent validation.

### Code Quality

**Verdict: Needs one focused fix.** The correction is cohesive and keeps the
rollback-only reader, immutable scalar snapshots, body-free boundary, and exact
composition identities readable. The new `_Assessment` and explicit token-expiry
return make the safety invariants materially auditable. The remaining Important
issue is a localized classification error, not an architectural rewrite.

### Runtime and acceptance evidence not verified here

- The immutable packet header reports seven focused correction regressions GREEN
  (`40515 -> 959516`) and the cancellation ownership node GREEN
  (`38975 -> eeb005`). The current
  `.superpowers/sdd/owner-approval-reader-report.md` visible to this review ends at
  the seven-case RED on lines 436-450 and does not yet contain those GREEN command
  transcripts. Accordingly, this report treats the GREEN claims as packet metadata,
  not independently reconciled final-report evidence.
- The author storage handle `90869` was live during this read-only review. Its
  terminal result, complete storage/HTTP matrix, caller compatibility, warnings,
  final hashes/statics, and full nine-module gate remain unverified.
- No test, import, SQL, mypy, Git, network, installation, live-system action, source
  edit, or test edit was performed.

Review basis: implementation brief SHA-256 `790931b7f6b98634b56fe56fef6e140f2181731ef07d9e31e2e5157f4ac3c33b`,
full release SHA-256 `3c52d035`, correction handoff SHA-256 `b95d76ba`, previous
review SHA-256 `65fed9e5`, and immutable production-v2 packet SHA-256
`079ab252e770df335999e9da8155f62713ee772b3e81a7adc3d1f3a351e16c1e`.
