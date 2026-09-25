# Privacy view validation Task 2 independent review v2

Frozen diff reviewed: `privacy-view-validation-task-2-diff-v2.md`, SHA-256
`bbdb9b4d51f6f937ce23e22eda8432052b4bf4bb55f32b0d903ce152ac27907e`.
The diff base is the captured dirty before-copy and `HEAD` remains
`f779ee813929fdcf142d4adc681d2704c83f3a09`. Final implementation hashes match
the rereview request and implementation report:

- `apps/admin/src/api/owner-console-client.ts`:
  `3870508f6ebf4324763cc8423ace822d33f7e8f9b494fe798def7ad241eb1efa`
- `apps/admin/src/api/privacy-evidence-validation.test.ts`:
  `6b0e2d92fa76d8001b380fd8515d300d44e2dca89348a1af51aaf2fe8477d7f6`

## Verdicts

- **Spec verdict: PASS.** The frozen v2 implementation satisfies the Task 2
  browser-decoder contract and resolves both v1 findings.
- **Quality verdict: PASS.** The implementation is localized, readable, covered
  by diagnostic contract tests, and has no remaining review finding.

## V1 finding resolution

1. **Resolved: sparse canonical registry.**
   `apps/admin/src/api/owner-console-client.ts:2656-2674` now iterates the dense
   canonical ID tuple, requires `Object.hasOwn(value, index)`, validates the row,
   and compares the row ID at every index. This rejects holes and inherited-index
   substitutes while preserving exact order and length. Regression coverage at
   `apps/admin/src/api/privacy-evidence-validation.test.ts:274-298` includes
   `Array(7)`, a deleted slot, and a prototype-inherited replacement.

2. **Resolved: non-diagnostic DST-negative witness.**
   `apps/admin/src/api/privacy-evidence-validation.test.ts:213-219` now gives the
   acknowledgement, physical verification, and deadline valid later November
   instants. Revocation `01:30-05:00` is 06:30Z while stop request
   `01:45-04:00` is 05:45Z, so that absolute reversal is the sole rejection
   reason. The converse valid fold ordering remains covered at lines 190-197.

## Strengths and requirement trace

- Public fields, enum values, routes, exports, generated types, and generation
  range are unchanged. Explicit tests now pin both generation bounds, zero and
  `9007199254740991`, and reject negative, unsafe, fractional, and string values.
- All non-null effect times use the existing aware-RFC3339 validator. The existing
  comparator preserves fractional precision and normalizes offsets; chronological
  comparison allows equality and handles DST-fold absolute ordering.
- Positive effect states enforce the exact four presence masks. `unverified`
  accepts all eight chronological observed subsets without synthesizing evidence.
- Deadline is compared only against authority revocation. A deadline before a
  later real acknowledgement remains accepted.
- The canonical nine-ACK ordered subset and inactive, failed, active, and both
  degraded state relationships match the Python `PrivacyView` authority.
- `updated_at` is checked only for aware timestamp syntax and is not related to
  effect chronology.
- Privacy DisplayText is bounded by 1..256 Unicode code points, canonically spaced,
  and rejects Unicode category C and whitespace other than ordinary space.
- Exact keys and actual string enum values are enforced. The complete ordered
  seven-effect registry now also rejects sparse and inherited-slot arrays.
- Real `read("privacy")` and `activatePrivacyShield()` response paths both call
  `isPrivacyView`; the suite covers rejection through each public facade.

## Findings

### Critical

None.

### Important

None.

### Minor

None.

## Verification evidence reviewed

- `.superpowers/sdd/privacy-view-validation-admin-gate-v2.xml` records 444 tests,
  zero failures, zero errors, and zero skipped. Its dedicated
  `privacy-evidence-validation.test.ts` suite records 14 passing tests, including
  both remediated witnesses.
- The updated implementation report records successful focused tests, whole
  TypeScript checking, scoped ESLint, and the root-coordinated build gate.
- Per the rereview constraint, no reported broad test, typecheck, lint, or build
  command was rerun. The non-XML static/build exit claims were reviewed as
  recorded evidence rather than independently reproduced.

No production or test file was changed during this rereview.
