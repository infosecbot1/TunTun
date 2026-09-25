# Overview client contract validation implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the existing browser overview decoder enforce the unchanged backend DTO.

**Architecture:** Reuse the real authenticated client read and existing scalar
validation helpers. Table-driven synthetic HTTP responses exercise real decoding;
no endpoint or backend policy changes.

**Tech Stack:** Existing TypeScript, Vitest, ESLint, Vite and generated owner DTOs.

## Global Constraints

- Profile and active counts are integers in 0..16; active <= total.
- Pending count is an integer in 0..128.
- Consent health is exactly ok|needs_attention|unavailable.
- generated_at accepts valid aware RFC3339, not only UTC; zero counts remain valid.
- Preserve exact five keys, canonical JSON, auth, no-store and session fencing.
- No shared helper/schema/dependency/backend/UI-layout changes.
- No Git writes, installs, downloads, listeners, browser/robot/provider/real-data actions.
- Preserve all existing dirty-tree changes; apply_patch is the only editing mechanism.

## Baseline and preservation

Existing linked worktree feat/live-cloud-production-composition, HEAD
f779ee813929fdcf142d4adc681d2704c83f3a09, empty index.
480 prior paths captured in .superpowers/sdd/overview-client-validation-baseline.sha256.
Two exact before-images in .superpowers/sdd/overview-client-validation-before/.
Baseline client: 64 passed, session58714 terminal0 (3cbc60).
Initial guessed .bin command was unavailable (exit127); no install attempted.
Use the verified existing Node module entrypoints below.

### Task 1: Enforce the existing OverviewView wire contract

**Files:** Modify only apps/admin/src/api/owner-console-client.ts and
apps/admin/src/api/owner-console-client.test.ts.

**Interfaces:** Existing createAdminApiClient(...).read("overview") ->
Promise<AdminReadViews["overview"]>. Preserve its signature and unchanged error.
Use existing isBoundedSafeInteger(value, minimum, maximum) and
isAwareRfc3339Timestamp(value); do not modify these shared helpers.

- [x] Add table-driven behavioral client tests using existing canonical JSON,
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

- [x] Run behavioral RED before implementation from apps/admin:
  `node ../../node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts`.
  Retain output proving new currently-accepted invalid values fail assertions.
  Existing malformed JSON/key failures may already pass; distinguish them from RED.

- [x] Replace only the overview predicate after hasExactKeys:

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

- [x] Run the full client module GREEN, then TypeScript and scoped lint from root:
  `node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json`;
  `node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src/api/owner-console-client.ts apps/admin/src/api/owner-console-client.test.ts --max-warnings 0`.
  Record exact commands, results and any warnings. Root runs full admin/build once.

- [x] Self-review; write .superpowers/sdd/overview-client-validation-task-1-report.md
  with RED/GREEN, file scope, hashes and concerns. Freeze both files for review.
  Do not commit: standing no-Git-write authority overrides skill commit steps.

- [x] Root compares against exact before-images, independently verifies full admin
  tests/typecheck/lint/build, and gets independent spec+quality/final review before
  acceptance. Fix any Critical/Important findings and rerun covering tests.

## Acceptance evidence

Accepted source/offline only; see `.superpowers/sdd/overview-client-validation-root-final.md`.
All six checks are supported by actual RED/GREEN, independent Spec/Quality and
bounded-increment review, root478 final admin tests, TypeScript/full lint, the
retained production-identical build, and exact preservation verification.
Minor M1 is closed: active=17,total=16 leaves the total scalar valid but necessarily
also violates active<=total. Independent isolation of the active upper bound is
logically impossible under the other two invariants; no such coverage is claimed.
No backend availability or accepted owner-read count change follows.
