# Owner Consent Reader Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver truthful authenticated latest-consent reads through the real owner runtime, strict wire/client boundaries and an English/Hindi read-only profile disclosure.

**Architecture:** Extend the canonical consent service without changing admission, compose a rollback-only SQL reader, validate the exact route/client response, and consume it in the existing People & identity view. No new authority service or mutation workflow.

**Tech Stack:** Existing Python3.12/Pydantic/async SQLCipher/FastAPI and React19/TypeScript/Vitest/Testing Library; offline dependencies only.

**Design:** Read `docs/superpowers/specs/2026-09-21-owner-consent-reader-design.md` completely. It is normative, including its exact state precedence, timestamps, purpose order, copy and pre-release compatibility scope.

## Global Constraints

- No Git writes, installs/downloads, listeners/browser sessions, SSH/VPN, robot, provider, recording, installed DB/Keychain/credentials or commissioning operations.
- Use existing offline dependencies and private synthetic SQLCipher/transport/DOM fixtures. Preserve all prior dirty work and accepted increments.
- Existing admission APIs and grant/revoke paths remain unchanged. No unrelated unavailable port or capability/SSE/transport is enabled.
- The maximum list size stays eight; no private actor, guardian, receipt/key IDs, signatures, policy/disclosure bodies, labels or biometric/memory bodies are added.
- User requests maximum parallelism: Tasks1/2 and Task4 isolated test/component work may overlap; Task3 production integration waits for reviewed interfaces. Exclusive file ownership overrides sequential-only workflow guidance, not reviews.
- Use apply_patch, genuine failing tests before production code, focused green tests and covering runs. Do not suppress warnings, invent fallback success or bypass authority.
- Original `owner-consent-reader` baseline captures290 dirty paths at HEAD f779ee813929fdcf142d4adc681d2704c83f3a09; never overwrite it. No commits; root packages baseline-aware diffs/hashes and records task/final review verdicts.

## Task 1: Canonical authenticated latest-decision assessment

**Files:**
- Modify `apps/core/src/tuntun_core/services/identity/consent.py`.
- Create `tests/unit/identity/test_consent_latest_assessment.py`.
- Existing covering tests: `tests/unit/identity/test_consent_current_assessment.py`, `tests/unit/identity/test_consent.py`.

**Produces:**
```python
type ConsentLatestState = Literal["granted", "revoked", "expired", "missing", "not_yet_valid", "authority_changed"]
@dataclass(frozen=True, slots=True)
class ConsentLatestAssessment:
    state: ConsentLatestState
    latest_receipt: ConsentReceipt | None
    observed_at: datetime
    next_change_at: datetime | None

def applicable_consent_purposes(profile_class: ProfileClass) -> tuple[ConsentPurpose, ...]: ...
# ConsentService method, same repository/UoW/now as current assessment
async def assess_latest_in_uow(self, uow: IdentityUnitOfWork, subject_id: UUID,
                              purpose: ConsentPurpose, now: datetime) -> ConsentLatestAssessment: ...
```

- [x] Add a missing-assessment RED with actual identity fixtures:
  ```python
  async with identity_env.uow_factory() as uow:
      result = await consent_service.assess_latest_in_uow(uow, child.id, ConsentPurpose.FACE, identity_env.clock.now())
      assert result.state == "missing" and result.latest_receipt is None
      assert result.next_change_at is None
      await uow.rollback()
  ```
  Run `.venv/bin/pytest tests/unit/identity/test_consent_latest_assessment.py -q --tb=short`;
  confirm intended absent method/result failure, not fixture/import setup failure.
- [x] Implement exact validated result and method according to spec. Reuse
  `_validate_receipt`, `_require_current_subject`, `_require_receipt_authority`;
  do not duplicate signer logic or refactor the existing current APIs. Add the
  exact applicability tuple function and test owner/adult/k2/n1 plus invalid types.
- [x] Extend RED/GREEN matrix: all six states, exact start/expiry equality,
  unbounded grant, future latest after older current, revoked latest, signed stale
  guardian ID/generation, guardian precedence over revoked/expired/future, invalid
  HMAC/scope/adult actor, bad UUID/enum/subclass/bypass-built receipt/profile,
  unsafe guardian generation/UTC, inactive/revoked subject, invalid granted interval.
  Result constructor must reject incoherent state/receipt/time/next boundary and
  preserve exact observed time. Existing legacy currentness tests must not change.
- [x] Run the three covering unit files once; Ruff/format and strict mypy on touched
  production source using existing config. Report exact commands/results/hashes,
  original RED reason, retained warning and no live sessions; freeze for review.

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

- [x] DTO RED: exact missing row with explicitly present null updated_at is valid;
  future/changed-guardian projection states accepted; impossible missing/nonmissing
  date combinations and duplicate purposes fail. Keep mutation receipt generated
  state schema unchanged using new projection-only `ConsentListState`. Existing
  tests whose old missing fixtures falsely carried timestamps must be corrected
  transparently, not deleted or weakened.
- [x] Implement DTO invariants from design and tests for complete six-state/date
  matrix, strict dates/enums/max8, safe text, no extra private fields and same mutation
  receipt schema. Required nullable updated_at has no default. No new wire fields.
- [x] Regenerate with `.venv/bin/python scripts/generate_openapi.py --write` then
  `node node_modules/openapi-typescript/bin/cli.js ../../packages/contracts/openapi/admin-v1.yaml -o src/api/generated/admin-v1.ts`
  from apps/admin. Check actual installed bin path before running; use existing
  local entry only, never install. Verify standalone and nested ConsentView shapes.
- [x] Add client-guard RED rejecting wrong profile binding, null/arrays, missing/
  extra fields, noncanonical UUID, unknown purpose/state, duplicate/9 purposes,
  bad timezone/date/state relation, non-plain objects and non-text/oversized copy.
  Validate all six valid states and one through eight entries including child trial.
  Do not duplicate server observed-time assessment in browser using its clock.
- [x] Implement focused guard module and facade method following profilePage's
  captured actual client/current-session pattern. UUID rejected before request;
  generated GET pathParams exact; payload guarded after await; old session success
  and failure cannot publish. Test actual facade with synthetic nonce/fetch flow.
  Positive expectations include:
  ```ts
  const response = await client.profileConsents(profileId);
  expect(response.profile_id).toBe(profileId);
  expect(response.consents[0].updated_at).toBeNull();
  ```
- [x] Run two contract files, guard/facade Vitest, full TypeScript and scoped ESLint,
  Ruff/format/strict DTO typing, generator --check. Record unchanged mutation schema,
  exact generator deltas/commands/RED/GREEN/covering/hashes. Freeze for review.

## Task 3: Same-transaction real owner reader, route and runtime composition

**Files (root-owned initially):**
- Create `apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py`.
- Modify `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`, `apps/core/src/tuntun_core/bootstrap/owner_mutations.py`.
- Modify `apps/core/src/tuntun_core/api/owner_reads.py`, `apps/core/src/tuntun_core/api/routes/owner_reads.py`.
- Create `tests/integration/storage/test_owner_consent_views.py`.
- Modify `tests/unit/api/test_owner_read_composition.py`, `tests/integration/storage/test_owner_read_runtime.py`, `tests/integration/api/test_owner_app_composition.py`.

**Consumes:** Task1 exact assessment/purpose function and Task2 DTO. Existing
`action_memory.child_memory_consents` is the canonical ConsentService; pass the
same object, no new runtime. Use real signed receipt fixtures, not the historical
enrollment seed's synthetic invalid HMAC. The frontend task owns all App/i18n files.

**Produces:**
```python
class SqlOwnerConsentReader:
    def __init__(self, *, household_id: UUID, async_uow_factory: AsyncUnitOfWorkFactory,
                 clock: ClockPort, authority: OwnerMetadataAuthority,
                 consents: ConsentService) -> None: ...
    async def consents(self, context: OwnerRequestContext, profile_id: UUID) -> ConsentListView: ...
# build_owner_read_ports gains required consents: ConsentService
async def require_exact_owner_consent_read(request: Request, reader: ConsentListReader,
    context: OwnerRequestContext, profile_id: UUID) -> ConsentListView: ...
```

- [x] Prepare genuine runtime RED for no-receipt adult/child: real P256 authenticated
  GET currently returns503, expected200 with exact7/8 missing rows and null times.
  Add actual SQL reader test fixture/signing helpers and route malformed-instance
  tests; run while Tasks1/2 execute, but no dependent production implementation
  before reviewed interfaces. Record any dependency-only setup failure separately.
- [x] Implement reader from spec, canonical scoped profile lookup and assessment,
  exact context reconstruction/current owner in same transaction, fixed observed
  time/fresh terminal time, min next-change rejection and explicit rollback. Safe
  copy is static closed purpose/state mapping. No profile-label decryption or writes.
- [x] Implement required dependency wiring and consent-specific guarded nested
  reconstruction. Bind same exact service; preserve all other unavailable routes,
  mutation capabilities and authority semantics. Update composition test fakes only
  where new dependency is genuinely required; no permissive fallback.
- [x] Cover real signed grants/revokes/expired/future/guardian changes, all8child
  purposes/trial, old-grant nonresurrection, corrupted latest among valid others,
  cross-household/missing/inactive targets, changed/expired/revoked owner, backward
  time and exact boundary during read. Observe SQL to prove no mutations/body reads;
  no partial success on any error. Verify closed error shape and owner revalidation
  after await, including bypass-constructed DTO/equality-raising values.
- [x] Run exact new reader, existing runtime/composition/API and child-trial/current
  assessment compatibility selections; Ruff/format/strict source typing. Freeze
  report with real-runtime positive/negative evidence and no source stub substitution.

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

- [x] Component RED: opening supported authenticated disclosure requests exact
  profile, aria-expanded changes and loading is visible; ready shows all purpose
  states/date meanings in English/Hindi. Add explicit refresh and failure/empty
  distinctions before implementation. No grants, writes or auto-retry.
- [x] Implement compact semantic disclosure per design using existing typography/
  tokens. Use plain text purpose/status mapping; null missing latest decision is
  “No decision recorded”, not “Unavailable” or current date. Nonexpiring grant is
  labeled accurately. Latest decision time must not be labeled expiry/currentness.
- [x] RED/GREEN stale request matrix: close/reopen, refresh out-of-order, changed
  profile/client, same-facade session revision/logout, unmount, unavailable method/
  capability and malformed response (through real facade test in integration).
  Clear protected state on invalidation; no stale data while refresh is pending or
  fails. No logs/storage/URL publication and no unsupported invocation.
- [x] Wire through App's optional client Pick and PeopleIdentityView, placing the
  panel in existing profile cards. Use exact read capability independently of
  unavailable mutation/SSE. Preserve profile lifecycle and other auth/navigation
  behavior. Add actual App->facade->synthetic nonce transport test and session-loss
  protection, not a mocked panel success.
- [x] Verify keyboard button semantics, aria linkage, text-only labels and wrapping
  rules; render Hindi messages in DOM tests. No browser/visual/VoiceOver claim.
  Run component/App/i18n covering tests, whole TypeScript and scoped ESLint. Report
  actual commands/RED/GREEN/hashes and inter-task dependency limits; freeze for review.

## Root integration and acceptance

- [x] Verify linked worktree/no submodule; preserve290-path baseline. Existing
  current-assessment/DTO baseline40passed with one inherited LangGraph warning.
- [x] Review every task for spec compliance and quality using unique baseline-aware
  diff/hash files. Resolve all Critical/Important findings and cross-task caveats.
- [x] Run combined affected backend selection once on frozen sources and full
  admin Vitest/TypeScript/ESLint/private production build. Run generated OpenAPI
  drift and verify mutation receipt schema unchanged. Do not sum overlapping runs.
- [x] Independent final integrated review covers same-UoW authority/time, wire/client
  coherence, real runtime and App consumption; resolve findings with covering tests.
- [x] Verify exact reviewed hashes and prior dirty-file preservation, unchanged
  HEAD/empty index. Record initial offline acceptance, retained warnings and all
  installed/browser/physical/Phase1 gates still open. No Git writes or goal completion.

## Plan self-review

Canonical states/order/date rules feed DTO/guard and actual reader; UI consumes the
same generated payload and session-fenced method. Tests cover missing and all valid
negative states without counterfeit timestamps, all authority boundaries and actual
runtime/browser-client integration. Ownership is disjoint; generated files belong
only to Task2. Frontend visual limits and pre-release compatibility are explicit.
