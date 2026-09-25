### Task 1: Enforce the existing OverviewView wire contract

**Files:** Modify only apps/admin/src/api/owner-console-client.ts and
apps/admin/src/api/owner-console-client.test.ts.

**Interfaces:** Existing createAdminApiClient(...).read("overview") ->
Promise<AdminReadViews["overview"]>. Preserve its signature and unchanged error.
Use existing isBoundedSafeInteger(value, minimum, maximum) and
isAwareRfc3339Timestamp(value); do not modify these shared helpers.

- [ ] Add table-driven behavioral client tests using existing canonical JSON,
  jsonResponse, session and fetch boundary helpers. Every invalid fixture has all
  other fields valid, except dedicated missing/extra-key cases. For example:

```ts
const payload = {
  active_profile_count: 1,
  consent_health: "ok",
  generated_at: "2026-09-21T08:00:00Z",
  pending_operation_count: 0,
  profile_count: 1,
  ...overrides,
};
Object.defineProperty(window, "location", {
  configurable: true,
  value: new URL("http://127.0.0.1:4173/"),
});
vi.spyOn(globalThis, "fetch").mockResolvedValue(
  jsonResponse(200, payload, secondNonce),
);
const client = createAdminApiClient({
  baseOrigin: "http://127.0.0.1:4173",
  initialSession: session(),
  signProof: async () => "proof.signature",
});
await expect(client.read("overview")).rejects.toThrow("overview response is invalid");
```

  Cover each count -1/maximum+1, active>total, fractional and unsafe numbers,
  numeric strings, booleans, null, invalid health, empty/invalid/unaware/impossible
  dates, missing and extra keys.
  For numeric values rejected by the existing canonical-JSON boundary before
  overview validation, assert the existing protocol rejection instead of forcing
  the later overview error. These are retained guard checks, not new RED evidence.
  Positive tests use this same real client path and assert exact response equality
  for zero/max counts, each health enum,
  valid Z/+08:00/-05:30 offsets, a leap day and fractional seconds. The public
  DTO accepts zero counts; do not import the production reader's nonzero rule.

- [ ] Run behavioral RED before implementation from apps/admin:
  `node ../../node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts`.
  Retain output proving new currently-accepted invalid values fail assertions.
  Existing malformed JSON/key failures may already pass; distinguish them from RED.

- [ ] Replace only the overview predicate after hasExactKeys:

```ts
isBoundedSafeInteger(value.active_profile_count, 0, 16) &&
isBoundedSafeInteger(value.profile_count, 0, 16) &&
Number(value.active_profile_count) <= Number(value.profile_count) &&
isBoundedSafeInteger(value.pending_operation_count, 0, 128) &&
["ok", "needs_attention", "unavailable"].includes(value.consent_health as string) &&
isAwareRfc3339Timestamp(value.generated_at)
```

  The integer helper rejects coercible nonnumbers before the relation comparison;
  the enum check compares exact values without coercion. No production refactor.

- [ ] Run the full client module GREEN, then TypeScript and scoped lint from root:
  `node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json`;
  `node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src/api/owner-console-client.ts apps/admin/src/api/owner-console-client.test.ts --max-warnings 0`.
  Record exact commands, results and any warnings. Root runs full admin/build once.

- [ ] Self-review; write .superpowers/sdd/overview-client-validation-task-1-report.md
  with RED/GREEN, file scope, hashes and concerns. Freeze both files for review.
  Do not commit: standing no-Git-write authority overrides skill commit steps.

- [ ] Root compares against exact before-images, independently verifies full admin
  tests/typecheck/lint/build, and gets independent spec+quality/final review before
  acceptance. Fix any Critical/Important findings and rerun covering tests.
