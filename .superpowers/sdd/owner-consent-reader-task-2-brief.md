## Task 2: Closed read projection DTO, generated types and session-fenced facade

**Files:**
- Modify `apps/core/src/tuntun_core/api/profile_consent_dtos.py`.
- Modify `tests/contract/test_owner_profile_consent_dtos.py` and `tests/contract/test_owner_api_openapi.py`.
- Regenerate `packages/contracts/openapi/admin-v1.yaml`, `apps/admin/src/api/generated/admin-v1.ts` only.
- Create `apps/admin/src/api/consent-contract.ts`, `apps/admin/src/api/consent-contract.test.ts`.
- Modify `apps/admin/src/api/owner-console-client.ts`, `apps/admin/src/api/owner-console-client.test.ts`, `tests/unit/admin/owner-console-client-types.ts`.

**Produces:**
```ts
// consent-contract.ts, derive from generated ConsentListView, omit only $defs
export type ConsentListView = Omit<components["schemas"]["tuntun_core.api.profile_consent_dtos.ConsentListView"], "$defs">;
export function requireConsentListView(value: unknown, profileId: string): ConsentListView;
// AdminApiClient and returned facade
profileConsents(profileId: string): Promise<ConsentListView>;
```
Public TypeScript method name is `profileConsents`, not consentList. No new low-level
transport API. Task1 authority types are not needed by this independently testable task.

- [ ] DTO RED: exact missing row with explicitly present null updated_at is valid;
  future/changed-guardian projection states accepted; impossible missing/nonmissing
  date combinations and duplicate purposes fail. Keep mutation receipt generated
  state schema unchanged using new projection-only `ConsentListState`. Existing
  tests whose old missing fixtures falsely carried timestamps must be corrected
  transparently, not deleted or weakened.
- [ ] Implement DTO invariants from design and tests for complete six-state/date
  matrix, strict dates/enums/max8, safe text, no extra private fields and same mutation
  receipt schema. Required nullable updated_at has no default. No new wire fields.
- [ ] Regenerate with `.venv/bin/python scripts/generate_openapi.py --write` then
  `node node_modules/openapi-typescript/bin/cli.js ../../packages/contracts/openapi/admin-v1.yaml -o src/api/generated/admin-v1.ts`
  from apps/admin. Check actual installed bin path before running; use existing
  local entry only, never install. Verify standalone and nested ConsentView shapes.
- [ ] Add client-guard RED rejecting wrong profile binding, null/arrays, missing/
  extra fields, noncanonical UUID, unknown purpose/state, duplicate/9 purposes,
  bad timezone/date/state relation, non-plain objects and non-text/oversized copy.
  Validate all six valid states and one through eight entries including child trial.
  Do not duplicate server observed-time assessment in browser using its clock.
- [ ] Implement focused guard module and facade method following profilePage's
  captured actual client/current-session pattern. UUID rejected before request;
  generated GET pathParams exact; payload guarded after await; old session success
  and failure cannot publish. Test actual facade with synthetic nonce/fetch flow.
  Positive expectations include:
  ```ts
  const response = await client.profileConsents(profileId);
  expect(response.profile_id).toBe(profileId);
  expect(response.consents[0].updated_at).toBeNull();
  ```
- [ ] Run two contract files, guard/facade Vitest, full TypeScript and scoped ESLint,
  Ruff/format/strict DTO typing, generator --check. Record unchanged mutation schema,
  exact generator deltas/commands/RED/GREEN/covering/hashes. Freeze for review.

