# Privacy view validation Task 2 independent review v1

Frozen diff reviewed: `privacy-view-validation-task-2-diff-v1.md`, SHA-256
`ed5eb108203f24b1101ad10aa2f4992004c2b8ba4506b4210234f37239804931`.
The base is the captured pre-existing dirty file, not `HEAD`; `HEAD` remained
`f779ee8` per the review brief. Production and test file hashes still match the
implementation report:

- `owner-console-client.ts`: `6439c2f9ad9b382f000b7c9746dc299702737143ee9a993dcea6b68ed8bf26dd`
- `privacy-evidence-validation.test.ts`: `3a33c07514c147e4c12f4379d63645828ec57be263d225072754b586823a0484`

## Verdicts

- **Spec verdict: CHANGES REQUESTED.** The wire-decoder behavior satisfies the
  stated Privacy contract, but the exported canonical-registry predicate does
  not guarantee seven actual rows for sparse arrays. That violates the explicit
  complete canonical registry guarantee for the public guard.
- **Quality verdict: CHANGES REQUESTED.** The production validation is compact
  and well aligned with the Python authority, but one guard edge case and one
  non-diagnostic DST-negative witness should be corrected before acceptance.

## Strengths

- Existing fields, enum values, route behavior, generated public types, and the
  safe-integer generation range are preserved. The lower-bound check combined
  with `Number.isSafeInteger` retains exactly `0..9007199254740991`.
- All present effect timestamps pass the existing aware-RFC3339 validator. The
  existing comparator normalizes offsets at whole-second precision and then
  compares arbitrary-length fractional digits without truncation; equality is
  accepted. The ordered filtered list correctly permits any chronological
  observed subset for `unverified` while the four positive states enforce exact
  presence masks.
- The deadline is compared only with authority revocation. The positive late-ACK
  fixture demonstrates that it may precede a real acknowledgement and physical
  verification.
- The nine acknowledgement names and ordering match backend `ACK_NAMES`; unknown,
  duplicate, and out-of-order values are rejected. The inactive, failed, active,
  and both degraded branches match the Python `PrivacyView` relationships.
- `updated_at` receives aware-timestamp syntax validation only and is not added
  to transition chronology.
- Privacy-only DisplayText uses `Array.from` for Unicode code-point length and
  rejects Unicode category C and non-ordinary-space whitespace, matching the
  Python validator's intended contract.
- Both real facades use `isPrivacyView`: `read("privacy")` reaches it through the
  route response guard, and `activatePrivacyShield()` calls it directly. The new
  suite exercises rejection through both paths.

## Findings

### Critical

None.

### Important

1. **The exported canonical registry guard accepts a seven-hole sparse array.**
   `apps/admin/src/api/owner-console-client.ts:2660-2667`

   The length check accepts `Array(7)`, and `Array.prototype.every` does not invoke
   its callback for missing indices. Consequently the exported type guard returns
   true even though no effect row exists. The same predicate can admit such a
   programmatic value into active/degraded `isPrivacyView`. JSON responses cannot
   encode array holes (they serialize as `null`), so the actual fetch decoder is
   not exposed to this exact representation, but the guard is exported and the
   task explicitly requires a complete canonical seven-effect registry for UI
   values as well as wire values. Require an own/present item at every index and
   add a sparse-array rejection witness.

2. **The negative DST-fold witness can pass without detecting the intended
   offset-order defect.**
   `apps/admin/src/api/privacy-evidence-validation.test.ts:213-216`

   This case moves only revocation and stop request into November. The unchanged
   acknowledgement and physical-verification values remain in August, and the
   unchanged August deadline also precedes the November revocation. Therefore the
   fixture has multiple independent rejection reasons. A regression that accepts
   the reversed `01:30-05:00` / `01:45-04:00` pair can still leave this test green.
   Set acknowledgement, physical verification, and deadline to valid later
   November instants so the fold reversal is the sole failing invariant. The
   nearby generic reversal has multiple reversed stage relationships but still
   tests chronology itself; the microsecond reversal and early-deadline cases are
   isolated, so no comparable unrelated-validator problem was found there.

### Minor

None.

## Requirement trace

- Existing fields/enums/generation range: satisfied.
- Absolute chronological instants, offsets, fractions, equality: satisfied in
  production; positive DST/offset coverage is diagnostic, negative DST coverage
  needs the test correction above.
- Exact positive presence patterns: satisfied.
- Any ordered `unverified` subset: satisfied.
- Deadline at/after revocation and allowed before real ACK: satisfied.
- Canonical nine-ACK subset and four-state consistency: satisfied.
- `updated_at` syntax only: satisfied.
- Unicode code-point DisplayText parity: satisfied.
- Real read/activation decoding: satisfied.
- Complete canonical seven-effect registry: satisfied for dense JSON arrays, not
  for the exported guard's sparse-array input; see Important finding 1.

## Targeted unchanged-source checks

No broad test suite was rerun. The following read-only focused checks resolved
specific risks raised by the patch:

- Inspected `isAwareRfc3339Timestamp` and
  `compareAwareRfc3339Timestamps` at
  `apps/admin/src/api/owner-console-client.ts:1727-1765`: impossible dates and
  naive values are rejected, offsets are normalized, and fractional precision is
  preserved for ordering.
- Inspected the actual privacy read dispatch/response guard and activation method
  at `owner-console-client.ts:515-524`, `843-845`, and `1559-1560`: both public
  paths use the new validator.
- Compared the browser constants and branches with backend `ACK_NAMES`,
  `PrivacyEffectStatusView`, `_validate_display_text`, and `PrivacyView` in
  `apps/core/src/tuntun_core/services/privacy/component_reconciliation.py:11-34`
  and `apps/core/src/tuntun_core/api/operational_dtos.py:86-99,189-292`.
- Evaluated JavaScript sparse-array semantics directly from the source construct:
  `.every` skips holes, so the seven-hole case is a definite defect; no runtime
  test was necessary to establish it.

## Cannot verify

- The historical RED/GREEN, full 443-test Vitest run, TypeScript check, and ESLint
  results are reported evidence rather than independently reproduced evidence.
  Per the review constraint, those already reported suites were not rerun.
- No browser, network, listener, live database, hardware, key, credential, install,
  or process-discovery check was performed.

No implementation files were changed during this review.
