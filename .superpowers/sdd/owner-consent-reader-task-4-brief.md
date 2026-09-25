## Task 4: Read-only English/Hindi consent disclosure in People & identity

**Files:**
- Create `apps/admin/src/profile-consents.tsx`, `apps/admin/src/profile-consents.test.tsx`.
- Modify `apps/admin/src/app.tsx`, `apps/admin/src/app.test.tsx`, `apps/admin/src/i18n.ts`, `apps/admin/src/i18n.test.ts`.
- Modify only consent-disclosure rules in `apps/admin/src/styles/global.css`.

**Consumes:** Task2 `AdminApiClient.profileConsents` and generated-derived
`ConsentListView`; method is currently absent until Task2 publishes it. Do not
edit client/DTO/generated files. Component may initially test using its explicit
Pick contract; final full TypeScript waits for Task2. All UI state is ephemeral.

**Produces:**
```ts
export type ProfileConsentClient = Pick<AdminApiClient,
  "profileConsents" | "isAuthenticated" | "sessionRevision" | "subscribeSessionChanges">;
export function ProfileConsentPanel(props: {
  client: ProfileConsentClient | null; profileId: string; locale: Locale; readAvailable: boolean;
}): React.ReactElement;
```

- [ ] Component RED: opening supported authenticated disclosure requests exact
  profile, aria-expanded changes and loading is visible; ready shows all purpose
  states/date meanings in English/Hindi. Add explicit refresh and failure/empty
  distinctions before implementation. No grants, writes or auto-retry.
- [ ] Implement compact semantic disclosure per design using existing typography/
  tokens. Use plain text purpose/status mapping; null missing latest decision is
  “No decision recorded”, not “Unavailable” or current date. Nonexpiring grant is
  labeled accurately. Latest decision time must not be labeled expiry/currentness.
- [ ] RED/GREEN stale request matrix: close/reopen, refresh out-of-order, changed
  profile/client, same-facade session revision/logout, unmount, unavailable method/
  capability and malformed response (through real facade test in integration).
  Clear protected state on invalidation; no stale data while refresh is pending or
  fails. No logs/storage/URL publication and no unsupported invocation.
- [ ] Wire through App's optional client Pick and PeopleIdentityView, placing the
  panel in existing profile cards. Use exact read capability independently of
  unavailable mutation/SSE. Preserve profile lifecycle and other auth/navigation
  behavior. Add actual App->facade->synthetic nonce transport test and session-loss
  protection, not a mocked panel success.
- [ ] Verify keyboard button semantics, aria linkage, text-only labels and wrapping
  rules; render Hindi messages in DOM tests. No browser/visual/VoiceOver claim.
  Run component/App/i18n covering tests, whole TypeScript and scoped ESLint. Report
  actual commands/RED/GREEN/hashes and inter-task dependency limits; freeze for review.

## Root integration and acceptance

- [x] Verify linked worktree/no submodule; preserve290-path baseline. Existing
  current-assessment/DTO baseline40passed with one inherited LangGraph warning.
- [ ] Review every task for spec compliance and quality using unique baseline-aware
  diff/hash files. Resolve all Critical/Important findings and cross-task caveats.
- [ ] Run combined affected backend selection once on frozen sources and full
  admin Vitest/TypeScript/ESLint/private production build. Run generated OpenAPI
  drift and verify mutation receipt schema unchanged. Do not sum overlapping runs.
- [ ] Independent final integrated review covers same-UoW authority/time, wire/client
  coherence, real runtime and App consumption; resolve findings with covering tests.
- [ ] Verify exact reviewed hashes and prior dirty-file preservation, unchanged
  HEAD/empty index. Record initial offline acceptance, retained warnings and all
  installed/browser/physical/Phase1 gates still open. No Git writes or goal completion.

## Plan self-review

Canonical states/order/date rules feed DTO/guard and actual reader; UI consumes the
same generated payload and session-fenced method. Tests cover missing and all valid
negative states without counterfeit timestamps, all authority boundaries and actual
runtime/browser-client integration. Ownership is disjoint; generated files belong
only to Task2. Frontend visual limits and pre-release compatibility are explicit.
