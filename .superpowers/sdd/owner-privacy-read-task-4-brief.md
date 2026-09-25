# Current-process Owner Privacy GET Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete a truthful, current-process owner Privacy GET with exact production binding, terminal owner/source validation and localized seven-effect diagnostics.

**Architecture:** Project the accepted immutable producer snapshot into the unchanged PrivacyView. Prepare an internal one-shot read result, retain ordinary route authentication, then perform a final rollback-only combined owner/exclusivity check and synchronous source validation after all transaction-exit awaits. ProductionContainer supplies the exact installed graph; the existing admin effect list displays bounded localized explanations.

**Tech Stack:** Existing Python 3.12, FastAPI, Pydantic, native privacy atomic extension, SQLCipher adapters and pytest; existing TypeScript, React, react-intl and Vitest. No dependency changes.

## Global Constraints

- Main-agent design/plan self-review completed; implement only assigned tasks after root dispatch.
- Working directory: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition.
- Use docs/superpowers/specs/2026-09-21-owner-privacy-read-design.md; .superpowers/sdd/owner-privacy-final-auth-design.md supplies checked transaction evidence.
- No new public DTO fields, route, schema, dependency, capability or authentication authority.
- Preserve public generation bounds 0..9_007_199_254_740_991 and all accepted validation rules/order/bounds.
- Healthy exact current source only; telemetry faults mean unavailable, never failed_local_authority or invented inactive.
- updated_at comes from producer observed_at; no GET-time observation fabrication, physical/deadline inference or durable history reconstruction.
- Preserve seven canonical CLOSED rows. P1 acknowledged iff all nine valid winning ACK records share the captured current native token; otherwise unverified. All six absent rows are unverified/controller core.
- All reader SQL is rollback-only. Existing request proof/nonce writes and ordinary route authentication commits remain unchanged.
- Finalization runs after rollback AND async UoW exit, with no further await before exact model reconstruction/return.
- Privacy sources are mandatory and issued by actual ProductionContainer accessor; fixture compatibility never weakens exact graph/factory guards.
- Capture new beforecopies for every assigned file; accepted producer container.py is an explicitly authorized overlap with a new baseline.
- Existing dirty changes belong to the user. apply_patch edits only; no Git writes, installs, network, live service, browser or OS-process actions.
- Each task records behavioral RED, GREEN, self-review and separate specification/compliance and code-quality review gates. No tests are claimed by this draft.
- Task 1 and Task 4 may overlap on disjoint files. After interface review, Task 2 and fixture preparation for Task 3 may overlap, but no test reads an actively edited shared file. Task 3 owns container/builders/all shared fixture modules. Root owns final integration.
- Installed create_owner_app caller assembly remains separate unfinished project work; passing these gates does not declare all Phase 1 complete.

---


### Task 4: Bounded English/Hindi diagnostic rendering

**Files:**

- Create apps/admin/src/privacy-effect-messages.ts.
- Create apps/admin/src/privacy-effect-messages.test.ts.
- Modify apps/admin/src/app.tsx, apps/admin/src/i18n.ts, apps/admin/src/i18n.test.ts and apps/admin/src/app.test.tsx.
- Modify apps/admin/src/admin-root.test.tsx only to repair real-client transport fixtures for the new baseline Privacy read, preserving existing assertions. Root authorized this bounded fixture expansion after four concrete full-suite failures and captured its exact baseline beforecopy.

**Interfaces:** privacyEffectMessageKey(effect: PrivacyView['privacy_effects'][number])
-> MessageKey. Registry requires exact effect_id/reason_code/safe_message_id match;
all ten codes and translations are normative in the design. Unknown triples map
to privacyEffect.detailsUnavailable. No backend code becomes a translation key.

- [ ] Add RED rendering startup incomplete and six absent rows in each locale; assert explanatory copy is present beside existing label/state. Add hostile/unknown/mismatched server string witness and assert it is absent from localized copy and the fallback appears.
- [ ] From apps/admin, run `node ../../node_modules/vitest/vitest.mjs run src/privacy-effect-messages.test.ts src/app.test.tsx src/i18n.test.ts`; record missing explanatory-copy behavior.
- [ ] Implement finite lookup keyed by validated triple. Add ten translation keys with the exact English/Hindi text from the design plus common current-process/global-denial disclosure and fallback. Keep existing effect labels and state translations.

```typescript
export function privacyEffectMessageKey(effect: PrivacyView["privacy_effects"][number]): MessageKey {
  const entry = privacyMessages.find((candidate) =>
    candidate.effectId === effect.effect_id &&
    candidate.code === effect.reason_code &&
    candidate.code === effect.safe_message_id);
  return entry?.key ?? "privacyEffect.detailsUnavailable";
}
```

- [ ] Extend privacyPlaneRows entries with optional detail; effect entries use t(privacyEffectMessageKey(effect)). Render detail as a paragraph within existing system-list row, retaining label/strong state. Add common disclosure and translate top-level state via an explicit four-state mapping. Do not feed raw state strings into t(). Keep other timer/summary rows unchanged and controls governed by existing authority logic.
- [ ] Add deduplicated Privacy baseline read to the existing authenticated management-read effect in app.tsx; retain existing initialManagementViews, invalidation and current()/abort guards:

```typescript
const requestedKeys = new Set<ManagementKey>(["privacy", ...routeManagementResourceKeys[route]]);
for (const key of requestedKeys) {
  // Execute the existing guarded resource-read body unchanged.
}
```

  Preserve current preemptive activation eligibility on unknown telemetry;
  successful known-OPEN GET is not a prerequisite. Known active/degraded CLOSED
  disables activation using existing privacyAuthorityRevoked. Loading/unavailable
  remains unconfirmed and does not become inactive. Do not change mutation ports.
- [ ] Add Home/global-rail tests with unloaded, deferred, ready active, ready degraded, ready inactive and rejected Privacy reads. Assert known CLOSED disables Activate without visiting Privacy; unknown/rejected read retains the existing authenticated/capability/pending activation eligibility; uninstalled capability still disables. Assert one privacy request per effect despite privacy-route membership, existing initial view handling, logout/read-generation stale response rejection and no unauthenticated fetch. Repair affected exact-call-count fixtures to account for the authorized extra baseline read.
- [ ] Special-case inactive with an empty registry before the existing effects-unavailable fallback; render its normal state/timestamp without missing-telemetry wording. Assert startup origin remains visible even for acknowledged; edge_keyword activation never says owner activation; incomplete does not say failed safety; six different independent-continuation messages render, including prior egress/writes, recorder/exports, physical/vendor controls, music, VPN/rendered results and disconnected pixels; advanced-robot absence never says Phase 1 Reachy is absent. Unknown reason or mismatched safe_message_id receives neutral fallback; no physical or deadline claim; inactive empty effect registry stays empty; existing malformed registry guard remains effective. Add key parity coverage for English/Hindi.
- [ ] From apps/admin run `node ../../node_modules/vitest/vitest.mjs run`; from repository root run `node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json` and `node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0`. Expect all existing/new tests and statics pass. For the build, from apps/admin create an output directory with `tuntun_privacy_build_dir="$(mktemp -d /private/tmp/tuntun-owner-privacy-read.XXXXXX)"`, then run `node ../../node_modules/vite/bin/vite.js build --outDir "$tuntun_privacy_build_dir/admin-build"`; report exact results and returned output path. No browser/live tests are authorized by this plan.
- [ ] Keep deactivation disabled unless privacyAuthorityRevoked(data) and existing action freshness/capability checks permit it; cover failed_local_authority with fresh action authority and advertised deactivation capability. Do not alter backend mutation authority.
- [ ] Submit Task 4 independently for spec/copy and code-quality review. No CSS redesign or generated wire schema change.


Read full formal design: docs/superpowers/specs/2026-09-21-owner-privacy-read-design.md.
Only the files assigned to this task are writable. Report: .superpowers/sdd/owner-privacy-read-task-4-report.md. No commits. Record commands/output, behavioral RED/GREEN, hashes, terminal handles and concerns.
