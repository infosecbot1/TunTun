# Privacy view validation task 2 report

## Status

Implemented the browser Privacy evidence decoder parity increment in the assigned
client file and added the dedicated real-facade validation suite. This remains a
consumer validation increment within the unfinished owner Privacy GET; it does
not claim delivery of the remaining Privacy view/runtime work.

## TDD evidence

RED was recorded before the production decoder edit:

```text
cd apps/admin
node ../../node_modules/vitest/vitest.mjs run src/api/privacy-evidence-validation.test.ts --reporter=dot
```

Result: exit 1; 1 file failed, 9 tests failed and 4 passed. The failures were
behavioral and covered the intended missing rules: the active-state core witness,
positive-state presence masks, reversed/fractional ordering and early deadlines,
timestamp syntax, actual-string enums, DisplayText, ACK canonicalization,
shield-state contradictions, and aware `updated_at` validation.

Initial GREEN:

```text
cd apps/admin
node ../../node_modules/vitest/vitest.mjs run src/api/privacy-evidence-validation.test.ts --reporter=dot
```

Result: exit 0; 1 file passed, 13 tests passed.

Combined focused regression immediately after GREEN:

```text
cd apps/admin
node ../../node_modules/vitest/vitest.mjs run src/api/privacy-evidence-validation.test.ts src/api/owner-console-client.test.ts --reporter=dot
```

Result: exit 0; 2 files passed, 77 tests passed.

The suite was then extended with explicit DST fall-back absolute-instant witnesses,
late acknowledgement after deadline, and exact seven-effect registry cases. No
production timestamp helper rewrite was needed because the existing comparator
already preserves fractions and normalizes offsets.

Independent-review remediation also followed behavioral RED. First, adding a
seven-hole `Array(7)` witness to the registry test and running:

```text
cd apps/admin
node ../../node_modules/vitest/vitest.mjs run src/api/privacy-evidence-validation.test.ts --reporter=dot
```

returned exit 1 with 1 failed and 13 passed: the exported guard incorrectly
returned true for the sparse registry. After changing iteration to cover every
canonical slot, the stronger inherited-index witness was added before the final
own-item check. The same command again returned exit 1 with 1 failed and 13
passed: an inherited row still substituted for the missing own row. Production
then added `Object.hasOwn(value, index)` before reading each canonical slot.

## Implementation summary

- Effect enum checks use actual strings through `enumHas`; generation remains a
  safe integer in the public `0..9007199254740991` range.
- Every present effect time is a real aware RFC3339 timestamp. Present transition
  evidence is ordered by absolute instant with equality allowed. A present
  deadline is checked only against authority revocation, so it does not cap a
  real late acknowledgement or verification.
- Positive effect states require their exact optional-time presence patterns;
  `unverified` retains any chronological observed subset.
- Privacy-only DisplayText is 1..256 Unicode code points, canonically spaced,
  without Unicode category C or non-ASCII-space whitespace.
- Missing acknowledgements must be an exact ordered unique subset of the canonical
  nine names. Inactive, failed, active, and degraded flag/effect relationships
  match the Python `PrivacyView` branches, including both Reachy degraded cases.
- `updated_at` is validated as aware RFC3339 but is not related to effect times.
- Public generated types, routes, `createAdminApiClient`, and
  `isCanonicalPrivacyEffectRegistry` exports were preserved.

## Verification evidence

Focused after adding the offset/registry witnesses and resolving review findings:

```text
cd apps/admin
node ../../node_modules/vitest/vitest.mjs run src/api/privacy-evidence-validation.test.ts src/api/owner-console-client.test.ts --reporter=dot
```

Result: exit 0; 2 files passed, 78 tests passed.

Full admin Vitest (run once as requested):

```text
cd apps/admin
node ../../node_modules/vitest/vitest.mjs run --reporter=dot
```

Result: exit 0; 16 files passed, 443 tests passed.

Whole admin TypeScript check:

```text
cd apps/admin
node ../../node_modules/typescript/bin/tsc --noEmit
```

The first run found one local narrowing error at
`owner-console-client.ts(2629,29)` (`unknown` used as an index). The state lookup
was explicitly narrowed without changing runtime policy. The fresh rerun exited
0 with no diagnostics.

Scoped ESLint through the installed local JS executable:

```text
cd apps/admin
node node_modules/eslint/bin/eslint.js --config eslint.config.js src/api/owner-console-client.ts src/api/privacy-evidence-validation.test.ts --max-warnings 0
```

Result: exit 0 with no output/warnings.

Final simultaneous focused/static run after review remediation used the focused
Vitest, TypeScript, and scoped ESLint commands above. Results: 78/78 focused tests
passed; TypeScript and ESLint both exited 0 without output.

No terminal handles remain: every command completed synchronously and returned an
exit code; no listener or background process was started.

## Self-review

- Re-read the task brief and design against the production branches and dedicated
  cases. Exact keys, enum values, generation maximum, all positive presence masks,
  every unverified subset, equal/reversed/fractional/offset/DST ordering, deadline
  semantics, malformed times, ACK ordering/duplicates/unknowns, all four shield
  states, Unicode bounds, both public decoders, and exact registry membership are
  covered.
- Confirmed the deadline comparison is only deadline versus revocation; the test
  suite explicitly accepts acknowledgement/verification later than the deadline.
- Confirmed `updated_at` has no chronology relation and that inactive/failed do not
  validate or accept effect evidence.
- `git diff --check -- apps/admin/src/api/owner-console-client.ts` returned clean.
- Concern: the worktree and `owner-console-client.ts` contained substantial
  pre-existing user changes. Edits were confined to the Privacy registry/decoder
  sections with `apply_patch`; those unrelated changes were preserved. No existing
  test file was edited.

## Independent review

Independent review evidence is preserved in
`.superpowers/sdd/privacy-view-validation-task-2-review-v1.md` (SHA-256
`10f5d5675803306e695ea2b433242920e3252ec7643e80fc155fb465db1e48e2`).
Review v1 found no critical or minor findings and requested two important
changes:

1. The exported registry predicate used input-array `.every`, which skipped
   sparse holes. Resolved with canonical-index iteration plus an own-item check;
   tests now reject `Array(7)`, a deleted slot, and an inherited-index substitute.
2. The negative DST-fold fixture also contained stale August ACK, verification,
   and deadline values. Resolved by moving those fields to valid later November
   instants so the revocation-to-request absolute ordering is the sole rejection.
   The neighboring positive fold case remains the converse absolute ordering.

The explicit generation-zero positive was added alongside the review regression
cases to pin the preserved public lower bound. Fresh focused tests and both
statics passed after all resolutions. Root is coordinating the same-reviewer
rereview and fresh full-admin/build final gate after this code freeze.

## Final file hashes after review remediation

```text
3870508f6ebf4324763cc8423ace822d33f7e8f9b494fe798def7ad241eb1efa  apps/admin/src/api/owner-console-client.ts
6b0e2d92fa76d8001b380fd8515d300d44e2dca89348a1af51aaf2fe8477d7f6  apps/admin/src/api/privacy-evidence-validation.test.ts
```

No Git write, commit, branch, install, network, browser, listener, process
discovery, hardware/provider, installed-database, key, or credential action was
performed.
