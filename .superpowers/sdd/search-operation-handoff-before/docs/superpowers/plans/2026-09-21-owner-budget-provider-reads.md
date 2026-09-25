# Owner Budget and Provider Reads Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox syntax. Independent handwritten scopes may run in parallel, as explicitly requested by the user; integration waits for accepted interfaces.

**Goal:** Deliver real authenticated provider/budget reads with truthful EN/HI console consumption.

**Architecture:** GET-only DTOs consume shared pure assessment, authenticated rollback-only SQL projections and a production-owned source bundle. Existing mutation results and effect-time authorities remain unchanged.

**Tech Stack:** Existing Python 3.12/SQLCipher/Pydantic, React/TypeScript, pytest/Vitest; no new dependencies.

## Global Constraints

- No Git writes, installations, dependencies, network, listener/browser launches, installed database/Keychain, provider calls, robot/VPN operations, capture, signing or release actions.
- Preserve the 306-path `owner-budget-provider` baseline and accepted accounting.
- Existing PATCH provider/budget and POST review receipt DTOs remain byte-for-byte unchanged.
- The only configured tuples are `(cloud_stt,gpt-transcribe,stt)`, `(cloud_reasoning,gpt-5.6-sol,llm)` and `(cloud_tts,tts-1,tts)`.
- Optional Qwen is omitted when absent; when configured it has its actual enabled flag and no routes. No public search route is added.
- All times are exact aware UTC datetimes. All numeric facts are exact integers, not booleans, strings or floats.
- Aggregate totals allow 0..9,000,000,000,000,000; actual limits satisfy 0 <= soft <= hard <=150,000,000.
- No blocking identity I/O under SQL ownership; no detached tasks or weakened async result boundary.
- Source bundle exposure does not start a server. Full Phase 1 and installed/home acceptance remain incomplete.

Full binding design: `docs/superpowers/specs/2026-09-21-owner-budget-provider-read-design.md`.
Use existing linked worktree at `Project_TunTun/.worktrees/live-cloud-production-composition`.
All task reports live under `.superpowers/sdd/owner-budget-provider-task-N-report.md`.

### Task 1: Pure review and catalog assessment

**Files:**
- Modify: `apps/core/src/tuntun_core/services/providers/review.py` (new assessment only; existing enforcement behavior unchanged).
- Create: `apps/core/src/tuntun_core/services/budget/catalog_assessment.py`.
- Create: `tests/unit/providers/test_owner_review_assessment.py`.
- Create: `tests/unit/budget/test_catalog_assessment.py`.

**Interfaces:**
```python
@dataclass(frozen=True, slots=True)
class ProviderReviewAssessment:
    state: Literal['current','missing','stale','not_yet_valid','invalid',
                   'unavailable','drifted','not_covered']
    review: ProviderReviewV1 | None
    reviewed_at: datetime | None
    next_change_at: datetime | None

def assess_openai_review(*, raw: object, updated_at: object, model: str,
                        purpose: str, observed_at: datetime,
                        runtime_identity: RuntimeProviderIdentity | None
                        ) -> ProviderReviewAssessment: ...

type CatalogEvidenceState = Literal['current','missing','stale','not_yet_valid',
                                   'ambiguous','invalid']
@dataclass(frozen=True, slots=True)
class PriceAssessment:
    state: CatalogEvidenceState
    records: tuple[PriceRecord, ...]
    next_change_at: datetime | None

@dataclass(frozen=True, slots=True)
class FxAssessment:
    state: Literal['current','missing','stale','not_yet_valid','invalid']
    record: FxRecord | None
    next_change_at: datetime | None

def assess_route_prices(catalog: PriceCatalog, *, provider: str, model: str,
                        category: str, observed_at: datetime) -> PriceAssessment: ...
def assess_fx(catalog: PriceCatalog, *, observed_at: datetime) -> FxAssessment: ...
```

- [x] Write failing truth-table tests using existing provider fixtures or pure canonical review creation, no real systems. Example:
  ```python
  def test_absent_review_is_not_current():
      result = assess_openai_review(raw=None, updated_at=None,
          model='gpt-transcribe', purpose='cloud_stt', observed_at=NOW,
          runtime_identity=IDENTITY)
      assert (result.state, result.review, result.reviewed_at) == ('missing', None, None)
  ```
  Assert current matches existing enforcement, one-us-before/exact expiry, future,
  malformed/noncanonical JSON/timestamp, invalid hard-limit commitment, missing
  route coverage, unavailable/malformed identity versus actual mismatch, every
  metadata/null relationship and caller type errors. For prices cover all three
  real distinct source digests, missing FX separately, current schedule reuse,
  current overlap, future overlap boundary, future/latest-expired unique choice,
  ties, strict numeric types and tampered dataclass/schedule rejection.
- [x] Run RED: `.venv/bin/pytest tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py -q --tb=short`. Use a runtime missing-interface assertion if needed to avoid mistaking import/typo errors for behavioral RED.
- [x] Implement the signatures and design's precedence. Parse review with existing
  canonical `_parse_review`/storage parser, validate structure/commitment before
  temporal classification, and call existing current enforcement for the final
  current state. Do not catch cancellation/control-flow BaseException. Catalog
  assessment validates source shape then calls actual current selection. Keep
  invalid source metadata absent, and report only actual per-route schedules.
- [x] Run GREEN and coverage:
  `.venv/bin/pytest tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py tests/security/test_provider_review_freshness.py tests/unit/budget/test_pricing.py -q --tb=short`.
  Run scoped Ruff check/format and strict mypy on the two production files.
- [x] Self-review, write RED/GREEN/output/file report; root freezes incremental
  diff/hashes and obtains independent spec/quality review. No commit.

Task1 integration follow-up accepted at v3: C1/zero-digest source assessment
now matches the strict GET representation, with real DTO RED/GREEN tests,
79 root-focused passes and independent Spec/Quality Approved. No effect-time
enforcement change. See the component review ledger for retained diagnostics.

### Task 2: GET contracts, generated schema and strict client

**Files:**
- Create: `apps/core/src/tuntun_core/api/provider_budget_read_dtos.py`.
- Modify: `api/route_contract.py`, `api/owner_dto_registry.py`, `api/owner_reads.py`, `api/routes/owner_reads.py` under `apps/core/src/tuntun_core/`.
- Modify: `packages/contracts/openapi/admin-v1.yaml`, `apps/admin/src/api/generated/admin-v1.ts` (generated only).
- Modify: `apps/admin/src/api/owner-console-client.ts`, `apps/admin/src/api/owner-console-client.test.ts`.
- Create: `tests/contract/test_owner_provider_budget_read_dtos.py`.
- Modify: `tests/contract/test_owner_api_contract.py`, `tests/contract/test_owner_admin_dtos.py` (GET row expectations only), `tests/unit/admin/client-types.ts`, `tests/unit/admin/owner-console-client-types.ts`.
- Integration fixture follow-up: `tests/integration/api/test_owner_app_composition.py` retains legacy GET result fixtures; migrate provider/budget read fixtures and preserve auth/shape rejection assertions. Root combined gate exposed the two stale cases; no production validator change.

**Interfaces:** exact public models/fields/state enums in the design table.
GET `/providers` returns OwnerProviderListView; GET `/budget` returns OwnerBudgetView.
Mutation result types remain legacy, and domain provider/budget fixtures unchanged.

- [x] Capture canonical legacy mutation schemas in tests before changing registry.
  Write failing Python and TS tests for truthful missing/invalid/unknown models,
  per-route distinct hashes, null aggregate timestamps, exact-safe aggregate
  limits, independent FX, exact frozen routes, optional absence, all state
  relationships, bool/float/unknown-key denial and preserved mutation types.
  ```python
  from tuntun_core.api.route_contract import OWNER_API_V1_ROUTES
  rows = {(row.method, row.path): row.response for row in OWNER_API_V1_ROUTES}
  assert rows['GET', '/api/v1/budget'] == 'OwnerBudgetView'
  assert rows['PATCH', '/api/v1/budget'] == 'BudgetView'
  ```
  Use actual registry helpers/test fixtures instead of adding production helpers.
- [x] Run the new focused pytest/Vitest tests and record intended RED before code.
- [x] Implement strict models and validators, register module, update only GET
  route/port models. Replace budget/provider runtime validators with exact key
  sets and cross-field checks mirroring Python; `AdminReadViews` follows generated
  paths. Do not edit legacy owner_admin_dtos.py or low-level mutation client.
- [x] Generate using `.venv/bin/python scripts/generate_openapi.py --write` and
  `node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o apps/admin/src/api/generated/admin-v1.ts`.
- [x] Verify focused contracts plus full owner-console-client tests, TypeScript
  noEmit, scoped Ruff/mypy/ESLint, and `.venv/bin/python scripts/generate_openapi.py --check`.
  Confirm legacy mutation schema snapshots unchanged. Report and obtain review.

### Task 3: Shared activation and authenticated real readers

**Files:**
- Create: `apps/core/src/tuntun_core/adapters/sqlcipher/owner_provider_budget_views.py`.
- Create: `apps/core/src/tuntun_core/services/budget/freeze_assessment.py`.
- Modify: `apps/core/src/tuntun_core/adapters/sqlcipher/cloud_activation_evidence.py`.
- Modify: `apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py`.
- Modify: `apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py` (delegate existing binding only).
- Create: `tests/integration/storage/test_owner_provider_budget_views.py`, `tests/unit/budget/test_freeze_assessment.py`.
- Modify: `tests/integration/providers/test_sql_cloud_activation_evidence_store.py`, `tests/unit/poc/test_installed_live_cloud_production.py` as required by shared helper regression.

**Interfaces:**
```python
class SqlOwnerProviderBudgetReader:
    def __init__(self, *, household_id: UUID,
                 async_uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort,
                 authority: OwnerMetadataAuthority,
                 sources: OwnerProviderBudgetReadSources) -> None: ...
    async def providers(self, context: OwnerRequestContext) -> OwnerProviderListView: ...
    async def budget(self, context: OwnerRequestContext) -> OwnerBudgetView: ...

# On SqlCloudActivationEvidenceStore; no transaction ownership changes:
def read_current_openai_speech_pair_in_uow(self, transaction: UnitOfWorkProtocol,
       *, observed_at: datetime) -> tuple[bytes, bytes]: ...

class CloudActivationEvidenceMissing(PermissionError):
    pass

def require_current_openai_speech_policy_in_transaction(
    transaction: UnitOfWorkProtocol, *, runtime_identity: RuntimeProviderIdentity,
    observed_at: datetime) -> OpenAISpeechActivationPolicySnapshot: ...
```
Move the installed current-pair class/function into the commissioning service as
`CurrentOpenAISpeechActivation` and `require_current_openai_speech_activation`;
preserve installed private aliases if tests/imports need compatibility. The new
policy helper can use a frozen no-I/O identity reader with existing ReviewStore;
do not edit Task 1's review.py or change its enforcement read/I/O ordering.
The in-UoW method raises the distinct missing error for 0/1 structurally valid
rows, ordinary PermissionError for present malformed/oversize/unverified evidence.
Use bounded presence/metadata selection so the old length-filtered selector does
not relabel malformed data as absent. Test this difference explicitly.
Freeze parser returns only the public primitive state/reason/time plus an internal
unknown-accounting bool; its SQL caller verifies reservation/binding association.
Its exact interface is `assess_budget_freeze(row: object, *, month_key: str,
observed_at: datetime) -> BudgetFreezeAssessment`, where a present row is the exact
tuple `(value_json, version, updated_at)` and absence is None. The frozen slots
result has `state: Literal['none','present','invalid']`,
`reason_code: BudgetFreezeReason | None`, `recorded_at: datetime | None`,
`unknown_accounting: bool`, and `reservation_id: UUID | None` (internal association
only; never add the reservation UUID to the public DTO).

- [x] Prepare tests against private real SQLCipher and actual owner authority;
  create missing-interface RED, then real happy projections and failure cases.
  ```python
  before = tuple(rt.statements)
  result = await reader.budget(owner_context)
  assert result.projected_micros_sgd == settled + reserved
  new_statements = rt.statements[len(before):]
  assert not any(sql.lstrip().upper().startswith(('INSERT', 'UPDATE', 'DELETE'))
                 for sql in new_statements)
  ```
  Use the fixture's real transaction sequencing, not two concurrent transactions
  on one serialized connection. Test multi-household, wrong owner, missing/
  orphan/mismatched bindings, all freeze reasons and malformed marker, below-cap
  freeze, overflow/null totals, exact cap equality, month boundary, revoked/expired
  owner across identity and terminal await, backwards time, all expiry boundaries,
  unknown liability with nonzero recorded floor, no SQL writes/commit, no nested
  UoW or Keychain under lock, cancellation and exception privacy.
  The existing metadata fixture's SQL observer is `rt.statements`; pair the
  statement assertion with before/after persisted rows to prove read-only state.
- [x] Run focused RED; implement only after Tasks 1/2 interfaces are accepted.
- [x] Implement actual assessment/activation/accounting consumption as designed.
  Reuse existing owner authorization pattern with pre-identity and same-UoW final
  checks. Keep primitive transfer and source exceptions separated from auth denial.
  Actual source unavailability must not hide independently valid budget totals.
- [x] Run focused GREEN, existing activation unit/integration suites and installed
  guest PTT rehearsal; scoped Ruff/mypy. Report, freeze and independently review.

### Task 4: Production-owned source composition and authenticated route proof

**Files:**
- Create: `apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py`.
- Create: `tests/unit/api/test_owner_provider_budget_sources.py`.
- Modify: `apps/core/src/tuntun_core/bootstrap/container.py`, `bootstrap/owner_mutations.py`, `bootstrap/owner_read_views.py`.
- Modify: `tests/unit/api/test_owner_read_composition.py`, `tests/unit/api/test_owner_profile_composition.py`, `tests/integration/providers/test_gateway_runtime_wiring.py`.
- Modify fixtures only: `tests/integration/storage/test_owner_profile_results.py`, `test_owner_memory_mutations.py`, `test_owner_profile_mutations.py`, `test_owner_read_runtime.py`.
- Create: `tests/integration/test_owner_provider_budget_http.py`.

**Interfaces:**
```python
@dataclass(frozen=True, repr=False, slots=True)
class OwnerProviderBudgetReadSources:
    provider_defaults: ProviderDefaultsDocumentV1
    price_catalog: PriceCatalog
    runtime_identities: RuntimeProviderIdentityReader
    activation_evidence: SqlCloudActivationEvidenceStore

# Both owner builders require this keyword (no unavailable default):
provider_budget_read_sources: OwnerProviderBudgetReadSources

# ProductionContainer, internally built only; no constructor override:
def require_owner_provider_budget_read_sources(self) -> OwnerProviderBudgetReadSources: ...
```
The source bundle's structural checks permit a synthetic identity reader offline;
the production construction site requires the existing exact fixed-path reader.
No household/auth/RP is part of this bundle. No production listener is introduced.

- [x] Write source identity/wiring failures first: accessor denies before real
  build, build exposes exact same catalog/defaults/identity and correct receipt
  key verifiers, no constructor injection surface, owner builders require sources
  and replace exactly two unavailable ports. No constructor performs I/O.
- [x] Add actual P256/WebAuthn session and ASGI GET tests, using current owner HTTP
  test patterns. Expected success contains real seeded data; revocation is denied;
  malformed source is explicit/unavailable; verify mutation schema/results intact.
- [x] Run RED; implement internal bundle composition and required propagation.
  This may start in parallel for tests/bundle only, but reader wiring waits for
  Task 3. Fixture updates preserve earlier memory/profile/consent assertions.
- [x] Run route/composition and affected fixture suites, production provider
  identity ownership tests and offline guest PTT; scoped statics. Report/review.

### Task 5: Independent EN/HI budget and provider cards

**Files:**
- Modify: `apps/admin/src/app.tsx`, `apps/admin/src/app.test.tsx`, `apps/admin/src/i18n.ts`, `apps/admin/src/i18n.test.ts`.
- Create: `apps/admin/src/provider-budget-cards.tsx` for read-only evidence rendering; keep mutation orchestration in App.
- Modify fixture only: `tests/e2e/providers-budget.spec.ts` to consume the new GET models; preserve mutation assertions and do not launch a browser.
- Modify fixture/reference only: `tests/e2e/admin-a11y-localization.spec.ts` and its `reference-owner-route-states-chromium-darwin.txt` snapshot; verify changed text/disabled controls with the real App in jsdom, not a browser acceptance claim.
- Create: `tests/unit/admin/provider-budget-fixtures.ts` shared by DOM and e2e tests.

**Interfaces:** consume Task 2's generated GET types and existing mutation facade.
No generated/client/backend edits. Reuse management-card/detail-grid/state-pill.

- [x] Write failing UI tests: budget failure does not hide valid providers;
  provider failure does not hide valid budget; unknown total is never SGD0; known
  floor with unknown liability has explicit copy; malformed freeze remains stopped;
  all three actual route price digests/versions and FX render; Hindi maps every
  visible state; OpenAI has no enable toggle; configured Qwen toggle still obeys
  capability gating. Add observation versus absent last-change assertions.
- [x] Run Vitest RED, then separate ResourceMessage/ready guards for each section.
  Use typed localized state maps, no raw English enum output. Show recorded
  amounts, freeze, uncertainty, configuration/activation and non-live-health
  disclaimer; keep existing budget/review mutation flow unchanged.
- [x] Run full admin Vitest, tsc noEmit, ESLint, and Vite build into a new private
  temporary directory (no dev server). Report/review; no actual browser claim.

## Integration and completion

- [x] Root checks every task's frozen hashes and original dirty-path preservation.
- [x] Root runs one combined backend selection spanning new assessment/contracts/
  SQL/HTTP/composition plus existing provider/budget/guest PTT; full admin tests,
  typing/lint/build and both generator drift checks. Retain diagnostics honestly.
- [x] Independent final review of the complete incremental package; resolve all
  Critical/Important findings in one owned fix wave and rerun covering tests.
- [x] Close only this increment's checkboxes, checkpoint and remaining-work ledger;
  leave full Phase 1 goal active. No commit/merge/cleanup/deploy.
