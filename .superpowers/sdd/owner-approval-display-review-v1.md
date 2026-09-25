# Approval display Task1 independent review v1

## Spec Compliance

- **Issues found:** the new approval lifecycle guard does not fully mirror Python
  timestamp ordering for fractions beyond six decimal places (I1). All other
  inspected task-local display, enum, finite-copy and authority-presentation changes
  match the formal task scope.
- Reviewed the complete 1885-line before-relative packet once, all twelve files;
  baseline is the root's exact before-images, not HEAD. HEAD was reported unchanged
  at f779ee813929fdcf142d4adc681d2704c83f3a09. No Git inspection or writes performed.
- Cannot verify from this display diff: complete backend evidence admission,
  current-reader guardian preflight, stateless locator integrity, stale-hint denial
  by the actual resolver, or production approval-reader binding. Those are later
  tasks, not missing implementation in this standalone display unit.
- Cannot independently establish all reported process results/hash preservation
  from the diff itself. Root supplied the twelve-hash match; implementer reports
  terminal 75 contract tests and 484 admin tests plus generation/statics. No broad
  suites were rerun and no new test-pass claim is made here.

## Strengths

- `apps/core/src/tuntun_core/api/owner_admin_dtos.py:218`: explicit pending/expired,
  closed and decided branches preserve common expiry checks without fabricating
  reviewed_at. The existing ApprovalView.updated_at validator remains unchanged.
- `packages/contracts/openapi/admin-v1.yaml:23318` and
  `apps/admin/src/api/generated/admin-v1.ts:12734`: generated changes are restricted
  to the intended closed/unavailable display enums; no route, public field or
  underlying authorization enum is added.
- `apps/admin/src/api/owner-console-client.ts:1951`: an approval-specific page guard
  enforces exact keys/cursor without broadening or rewriting unrelated pagination.
  `:1882` checks handle, closed enum sets and bounded normalized display text before
  comparing lifecycle values.
- `apps/admin/src/app.tsx:1561`: typed finite translation maps cover every kind,
  state and band. Summary-code kind/state checks fall back to neutral copy rather
  than rendering raw backend text. English/Hindi additions at
  `apps/admin/src/i18n.ts:39` and `:654` match the frozen vocabulary.
- `apps/admin/src/app.tsx:1701`: only exact pending memory guardian-review hints
  present decision controls, with existing freshness and per-route capabilities.
  Risk and requires_step_up do not grant eligibility. Mutation routes/path
  parameters/payloads are unchanged. Count and original review-time rendering are
  bounded additions to the existing card, not a redesign.
- `tests/contract/test_owner_api_lifecycle_dtos.py:262` and
  `apps/admin/src/api/owner-console-client.test.ts:1333`: tests exercise new accepted
  historical shapes and malformed neighbors. The low-level query test uses the
  existing actual client interface rather than an invented read overload.

## Issues

### Critical

- None found.

### Important

- **I1 — plan-mandated comparator reuse does not provide Python lifecycle parity.**
  `apps/admin/src/api/owner-console-client.ts:1882` applies the existing
  `compareAwareRfc3339Timestamps` at `:1754` to approval creation/review/deadline
  ordering. That helper compares the complete fractional suffix, whereas Pydantic
  AwareDatetime truncates input fractions to Python's microsecond precision.
  Therefore creation `2026-09-21T01:00:00.0000001Z` and expiry
  `2026-09-21T01:00:00.0000009Z` are ordered by the client but equal to the DTO:
  a pending/closed page with those values passes the new client ordering and fails
  the server's common expiry constraint. The analogous reviewed_at/deadline pair
  can pass client strict-before while being equal and rejected by Python.
  This is a missed exact-decoder requirement, not evidence of a new mutation
  authorization bypass. Fix with approval-scoped Python-equivalent microsecond
  comparison/normalization while preserving aware offsets and valid submillisecond
  precision; do not silently change unrelated routes' shared helper or tighten the
  public timestamp schema. Add paired Python/client just-before/equal/after cases
  that differ only after digit six. The current seven-digit accepted test does not
  exercise a collision boundary. The formal instruction to reuse the helper needs
  this narrow correction; following that instruction does not make parity true.

### Minor

- **M1 — stale-result negative assertion still checks obsolete text.**
  `apps/admin/src/app.test.tsx:1090` retains
  `queryByText("Approve server-prepared unit test action")` after
  pendingApprovalViews was changed to guardian_review and the UI stopped rendering
  raw summaries. This assertion now passes regardless of whether that stale row is
  shown. The fresh-row positive assertion still provides useful coverage, so this
  is not a blocker by itself. Check absence of the actual localized stale heading
  (“Child memory request for guardian review”) after resolving the stale promise.
- **M2 — verification output is qualified, not pristine.**
  `.superpowers/sdd/owner-approval-display-task-report.md`, Final covering verification,
  records one inherited LangGraph allowed_objects pending-deprecation warning in
  the 75-test Python run. No evidence attributes it to this diff. Retain the warning
  in acceptance records; do not suppress it or broaden this task to dependency work.

## Named bounded checks

- **Timestamp precision risk:** inspected only the unchanged timestamp validator/
  comparator at owner-console-client.ts:1733–1772, because the changed approval
  guard now relies on it. A focused read-only Pydantic TypeAdapter probe confirmed
  the two fractional inputs in I1 both parse as `2026-09-21T01:00:00+00:00` and
  compare equal (terminal output2331b7, exit0). No suite was run.
- **Unicode normalization parity risk:** checked only the existing
  `packages/contracts/src/tuntun_contracts/base.py:47–65` NFC input normalization;
  it supports the new client's normalized Unicode code-point length calculation.
- **End-anchor exactness risk:** a tiny read-only Node regex probe for final-newline
  handles/cursors returned false for both new patterns (terminal outputbae4db,
  exit0). No finding from this check.
- No changed-file reread was needed for truncated hunks: the packet was read in
  contiguous chunks. Only the named unchanged helper/normalization regions and
  focused probes above were inspected outside the diff. No source/test/Git/network/
  install/live operations were performed. This report is the sole edit.

## Assessment

**Task quality: Needs fixes.**

The implementation is scoped and readable, with finite localized presentation and
unchanged mutation authority. Close I1 with parity witnesses before acceptance;
M1 is a small test correction and M2 remains an inherited warning qualification.
