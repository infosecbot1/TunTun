# Memory read contract — consolidated final review fix

## Scope

Only edit `apps/admin/src/api/owner-console-client.test.ts`, plus append your report to `memory-read-contract-task-1-report.md`. Production is already correct and tested; do not edit it or weaken validation. The task review is Approved; integrated final review requires the two coverage corrections below before acceptance. Root has197 Python +151 JS tests and static gates passing on the v1 snapshot.

Read `.superpowers/sdd/memory-read-contract-final-review.md` for exact finding evidence. Use existing real `createAdminApiClient().read("memories")` test harness; no validator mocks. Preserve previous tests and all200 prior dirty paths. Use apply_patch. No commits/staging, installs, app/listener/browser/robot/provider/credentials/live DB/VPN operations.

## Required fixes (complete list)

1. Add a complete, actually valid authorized-body DTO as a rejected memory-list item. It must have `projection_kind: "authorized_body"`, a valid memory handle, matching `kind` and typed `content`, `audience`, exact `sensitivity`, valid lifecycle/impact/consent fields, and **no** `sensitivity_band`. Choose one existing body kind and include every field it requires. A generated-type-checked explicit fixture is useful to prevent accidentally testing malformed body shape again; do not cast an invalid fixture into validity. Require the existing generic memory response-validation error from the actual browser client. The old body-union validator would accept this fixture, so the test genuinely protects the narrowed list boundary.
2. Separately reject each otherwise-valid opaque item with top-level `content`, `audience`, or exact `sensitivity` added. Keep `projection_kind: "opaque_admin"` and the valid opaque fields; the sole violation should be the extra private field. Assert through the same actual client response boundary. Preserve existing nested-extra-key tests.
3. Add a successful otherwise-valid opaque page with `pending_lifecycle_actions: 64`. Retain existing0/1 positives and-1/65/fraction negatives; the64 case proves inclusive upper bound, not clamping or coercion.

These are test-only coverage additions to correct existing implementation. Report that honestly; do not manufacture a RED run or temporarily weaken production to obtain one. Explain why the complete body fixture would have passed the former union and why the extra-field fixtures isolate opaque shape checking.

## Verification and report contract

From apps/admin run:

```sh
node node_modules/vitest/vitest.mjs run --pool=threads --maxWorkers=1 src/api/owner-console-client.test.ts
node node_modules/typescript/bin/tsc --noEmit
```

From worktree root run:

```sh
node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src/api/owner-console-client.test.ts --max-warnings 0
git diff --check
```

Append an explicit final-review-fix section with changed cases, exact commands, pass counts/output and concerns to `.superpowers/sdd/memory-read-contract-task-1-report.md`. Return DONE/concerns plus report path, no commits. Root regenerates exact diff/hash packages, reruns integrated JS checks and obtains re-review. Do not mark independent acceptance complete.
