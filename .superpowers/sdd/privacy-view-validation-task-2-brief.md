# Privacy view validation task 2

## Global Constraints

- Public fields, enum values, routes and generation range 0..9007199254740991 stay unchanged.
- Present transition times are chronological as absolute UTC instants, including timezone folds; equal instants are valid.
- Positive states require exact presence patterns; unverified retains any chronological subset.
- A present deadline is at or after revocation; it does not cap a real late acknowledgement.
- Browser state/ACK invariants match existing Python PrivacyView exactly.
- Browser aware timestamp ordering preserves fractions and timezone offsets.
- DisplayText is 1..256 Unicode code points, canonical spacing, no category C.
- No new updated_at meaning, physical-verification inference, or absent-capability policy.
- Preserve dirty user work; edits only via apply_patch. No Git writes or worktree creation.
- No network, installs, listeners, browser, hardware, production DB, keys or credentials.
- Existing offline runtimes and synthetic fixtures only. Record RED before production changes.
- Tasks 1 and 2 may run in parallel under user-requested parallelism: their files are disjoint.


### Task 2: Browser decoder parity and exact time handling

**Files:**
- Modify: apps/admin/src/api/owner-console-client.ts
- Create: apps/admin/src/api/privacy-evidence-validation.test.ts

**Interfaces:** Preserve createAdminApiClient and isCanonicalPrivacyEffectRegistry
exports and generated public types. Reuse isAwareRfc3339Timestamp and
compareAwareRfc3339Timestamps; do not alter unrelated timestamp helpers.

- [ ] Write failing tests against the real client read("privacy"), real
  activatePrivacyShield(), and exported isCanonicalPrivacyEffectRegistry.
  Reuse session/proof/response setup patterns from owner-console-client.test.ts
  with no listener. Test all design acceptance/rejection cases. Core witness:

```typescript
const value = canonicalActivePrivacy();
value.edge_acknowledged = false;
await expect(clientReturning(value).read("privacy")).rejects.toThrow(
  "privacy response is invalid",
);
```

  Define canonicalActivePrivacy() and clientReturning() locally in the new test;
  do not import another test module. Exercise activation rejection too.
- [ ] Run RED from apps/admin:
  node ../../node_modules/vitest/vitest.mjs run src/api/privacy-evidence-validation.test.ts --reporter=dot.
- [ ] Implement locally scoped helpers and decoder checks. Required algorithm:

```typescript
const present = [
  value.stop_requested_at !== null,
  value.acknowledged_at !== null,
  value.physically_verified_at !== null,
];
const patterns: Record<string, readonly boolean[]> = {
  authority_revoked: [false, false, false],
  stop_requested: [true, false, false],
  acknowledged: [true, true, false],
  physically_verified: [true, true, true],
};
const required = patterns[String(value.state)];
if (required && present.some((item, index) => item !== required[index])) return false;
// After all non-null times have passed isAwareRfc3339Timestamp:
const ordered = [
  value.authority_revoked_at, value.stop_requested_at,
  value.acknowledged_at, value.physically_verified_at,
].filter((item): item is string => typeof item === "string");
if (ordered.some((item, index) => index > 0 &&
  compareAwareRfc3339Timestamps(ordered[index - 1], item) > 0)) return false;
if (typeof value.deadline_at === "string" &&
  compareAwareRfc3339Timestamps(value.deadline_at, ordered[0]) < 0) return false;
```

  Use enumHas on actual string values, not String coercion. Privacy-only text
  helper checks Array.from(value).length, value.trim() equality, Unicode
  category C and non-ASCII-space Unicode whitespace.
  Add canonical nine-ACK tuple in existing registry section; require exact
  canonical subset with no unknowns or duplicates. Implement four shield-state
  branches exactly as the design/current Python model specifies. Validate
  updated_at as aware RFC3339 but do not relate it to effect times.
- [ ] Run GREEN plus owner-console-client.test.ts; run all admin Vitest once,
  whole admin tsc, and scoped ESLint with existing local executable JS paths.
  Report any pre-existing issue without suppressing it or broad rewrites.
- [ ] Self-review and report to .superpowers/sdd/privacy-view-validation-task-2-report.md;
  include exact RED/GREEN commands, results, final file hashes and concerns. No commit.
- [ ] Independent spec/quality review; resolve findings and preserve review evidence.
