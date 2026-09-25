### Spec Compliance

- ❌ Issues found: the new inactive exception also accepts malformed/absent effect registries after normalization, contrary to the explicit requirement to exempt only legitimate inactive+empty data while retaining the malformed-registry fallback (`apps/admin/src/app.tsx:2895`). Fix I1 before approval.
- ✅ The remaining reviewed Task 4 scope matches the brief: finite triple lookup (`privacy-effect-messages.ts:21`), normative English/Hindi diagnostics (`i18n.ts:313`, :821), authenticated deduplicated baseline read (`app.tsx:503`), detail/disclosure rendering (:2312), and known-CLOSED deactivation gating (:2335). No public DTO/client/schema, dependency, CSS or backend mutation-authority change is included.
- ⚠️ Cannot verify from this UI-only packet: backend exact-source projection, current owner/sole-owner authorization, post-exit finalization, installed builder/accessor integration or installed create_owner_app assembly. Those retain their separate gates. No visual browser/layout audit was authorized or performed.

### Strengths

- `apps/admin/src/privacy-effect-messages.ts:24` requires effect identity and both code strings to match one of ten bounded entries; :29 uses a fixed neutral fallback. Unknown text never becomes a translation key or raw success explanation.
- `apps/admin/src/i18n.ts:313` and :821 preserve startup versus actor-neutral activation, incomplete acknowledgement versus physical stopping, six capability absences, prior provider work and concrete independent continuations. P5 explicitly distinguishes advanced future robot control from Phase 1 Reachy.
- `apps/admin/src/app.tsx:503` adds Privacy to the existing guarded management-read loop with Set deduplication and keeps initial-view filtering. It does not introduce an OPEN-read prerequisite for preemptive activation. The loading/rejection test in `app.test.tsx:2309` exercises this important separation.
- `apps/admin/src/app.tsx:2335` limits deactivation to known CLOSED via the existing helper and fresh action authority; `app.test.tsx:2399` includes failed-authority and known-CLOSED witnesses. `admin-root.test.tsx:154` only expands the synthetic advertised/read response paths, retaining existing assertions.
- `apps/admin/src/privacy-effect-messages.test.ts:29` covers every registry entry plus unknown/mismatched triples; `i18n.test.ts:123` locks normative copy in both locales. React tests cover baseline Home status, route deduplication, stale read rejection, actor neutrality and the neutral hostile-message fallback.

### Issues

#### Critical (Must Fix)

- None found.

#### Important (Should Fix)

- **I1 — Preserve the malformed-registry guard before the inactive exception.** `apps/admin/src/app.tsx:2895`: `effects` has already replaced every noncanonical input with `[]`, so `privacy.state === "inactive" && effects.length === 0` accepts missing `privacy_effects`, null/non-array values and nonempty malformed registries as the normal inactive presentation. This exceeds the intended exception for an actual empty array and removes the prior defensive unavailable wording for malformed initial/injected view data. Inspect the original `privacyWithOptionalEffects.privacy_effects`: allow the inactive branch only when `Array.isArray(rawEffects) && rawEffects.length === 0`; leave all other malformed inputs on the fallback path. Add parameterized inactive cases for missing, null, non-array and nonempty malformed values, plus the valid empty case. The unchanged production client rejects these values, so this is a bounded UI contract regression rather than a claimed backend authorization bypass; nevertheless preserving this guard is an explicit acceptance requirement.

#### Minor (Nice to Have)

- **M1 — Make ordinary positive/control fixtures valid wire models.** `apps/admin/src/app.test.tsx:227` projectedPrivacyView uses `edge_acknowledged: complete` while its incomplete case lists only `llm` as missing; Reachy's flag must therefore stay true. The failedPrivacy witness near :2399 also uses missing_acknowledgements=["reachy"] for failed_local_authority, whereas the unchanged client requires an empty list. These bypass the actual client by injecting initial views, so passing tests do not prove those scenarios use contract-valid payloads. Set the partial fixture's edge flag from whether Reachy is missing and use an empty missing list for failed-authority; keep malformed data only in explicitly named guard tests.
- **M2 — Qualify build evidence.** `.superpowers/sdd/owner-privacy-read-task-4-report.md`, final build evidence: root's fresh validation emits Vite's external-outDir-not-emptied warning for the isolated `/private/tmp` build directory. It does not indicate a source defect or require emptying unrelated files; record it instead of presenting build output as warning-free. The implementer excerpt and root execution evidence must be distinguished.

### Checks and bounded external inspection

- Verified packet SHA-256 `9c933af429524db7103e7f6d52cb4b6c7592c81f950b966f96283804950bf8d8`; packet is the exact before-relative change on seven frozen paths with base/HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`. Read full brief/report and packet once in three non-overlapping ranges. No changed source file was separately reread, no Git command was run, and no test/build suite was repeated.
- Compared the copy with the formal design already read in this review session: ten entries, fallback and common disclosure agree. No new owner-actor attribution or physical-success copy is introduced.
- Named concrete risk: determine whether malformed inactive input reaches production through the unchanged client and whether added positive fixtures obey its invariants. Inspected only `apps/admin/src/api/owner-console-client.ts:2656` and :2713. Canonical registry requires all seven rows; inactive/failed data require an actual empty array, false authority flags and no missing ACKs; degraded edge flag must match Reachy's absence. This limits I1's reachability and substantiates M1 without broadening the audit.
- Implementer reports 470 passing tests, TypeScript/lint success and a build; root's fresh full UI/statics are underway. This review does not claim their independent execution completed. No source/code warning was reported in the supplied final test excerpts; Vite qualification is recorded above.

### Assessment

**Task quality: Needs fixes.**

The finite localization and baseline integration are appropriately bounded, but the inactive special-case loses the explicitly retained malformed-data distinction. Fix I1 and strengthen the two ordinary fixtures, then rerun the affected focused UI tests and review the small corrective diff.
