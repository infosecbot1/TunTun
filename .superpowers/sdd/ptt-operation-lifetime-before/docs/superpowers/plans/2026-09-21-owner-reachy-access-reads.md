# Owner Reachy and Access Reads Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox syntax; disjoint tasks may run in parallel under the user's explicit instruction. Shared interfaces wait for review.

**Goal:** Replace two unavailable owner-read ports with actual Reachy/access observations and independent EN/HI console views.

**Architecture:** GET-only strict DTOs, a production-owned runtime source bundle,
authenticated rollback-only readers and exact app-boundary binding. Existing
mutation receipts and operational effect-time authorities stay unchanged.

**Tech Stack:** Existing Python 3.12/Pydantic/SQLCipher and React/TypeScript;
pytest/Vitest and installed tools only.

## Global Constraints

- No Git writes, installs, new dependencies, network, listeners, browser, installed database/Keychain, provider/robot/VPN operations, capture, signing or release actions.
- Preserve the unique 331-path `owner-reachy-access` baseline, all prior accepted work and the empty Git index.
- `ReachyView`, `AccessConfigView`, gesture POST, access PATCH, privacy/offline DTOs and all mutation receipts remain unchanged.
- New observation datetimes are exact aware UTC; booleans are strict; missing evidence is explicit null, not false or ready.
- Runtime facts use the same supervisor, channel, privacy authority and app boundary owned by production composition.
- Owner authority checks use the existing passkey service; reads rollback and do not hold SQL transactions across channel-lock awaits.
- No detached work, successful stubs, live probes, physical-readiness claims, or implied installed/home acceptance.
- Full Phase 1 remains the goal; offline-ASR source lifecycle and the other remaining ports stay explicit work.

Binding spec: `docs/superpowers/specs/2026-09-21-owner-reachy-access-read-design.md`.
Reports: `.superpowers/sdd/owner-reachy-access-task-N-report.md`.
Existing linked worktree: `Project_TunTun/.worktrees/live-cloud-production-composition`.
No commit step is authorized; freeze baseline-relative diffs/hashes for review.

### Task 1: GET contracts, app-boundary metadata and strict client

**Files:**
- Create `apps/core/src/tuntun_core/api/operational_read_dtos.py`.
- Modify `apps/core/src/tuntun_core/api/owner_dto_registry.py`, `api/route_contract.py`, `api/owner_reads.py`, `api/routes/owner_reads.py`, `api/owner_app.py`.
- Generate `packages/contracts/openapi/admin-v1.yaml`, `apps/admin/src/api/generated/admin-v1.ts`.
- Modify `apps/admin/src/api/owner-console-client.ts` and its `.test.ts`.
- Create `tests/contract/test_owner_operational_read_dtos.py`.
- Modify affected GET expectations in `tests/contract/test_owner_api_contract.py`, `tests/contract/test_owner_admin_dtos.py`, `tests/contract/test_owner_operational_dtos.py`, and `tests/integration/api/test_owner_app_composition.py`.
- Modify `tests/unit/admin/client-types.ts` and `owner-console-client-types.ts` only if generated types require GET fixture migration.

**Interfaces:**
```python
class OwnerReachyStatusView(OwnerApiModel):
    state: ReachyState
    transport_configured: bool
    transport_ready: bool | None
    authenticated_session_available: bool | None
    privacy_closed: bool | None
    gesture_tests: tuple[ReachyGestureOptionView, ...]
    observed_at: UtcDatetime

class OwnerAccessStatusView(OwnerApiModel):
    access_mode: Literal["loopback"]
    lan_https: None
    observed_at: UtcDatetime

# Optional provenance metadata on the closed callable bundle:
bound_boundary: OwnerApiBoundaryConfig | None = None
```
DTO field bounds/registry equality/state derivation are those in the spec.
Use `OWNER_OPERATIONAL_READ_DTO_MODELS` to register only the two new models.
GET uses these exact types; legacy mutation models remain separately registered.
`OwnerAppDependencies` compares nonnull `reads.bound_boundary is boundary`.
No source reads occur from DTO validation or app dependency construction.

- [x] Write Python and client RED tests. Enumerate every meaningful state row
  and illegal state/fact pairing, null-versus-omitted, strict bool, UTC timezone,
  forbidden old fields, wrong gesture registry and malformed datetime cases.
  Capture legacy schemas before editing and assert unchanged afterward.
  ```python
  def test_reachy_get_does_not_reuse_mutation_era_state():
      from tuntun_core.api.route_contract import OWNER_API_V1_ROUTES
      rows = {(r.method, r.path): r.response for r in OWNER_API_V1_ROUTES}
      assert rows["GET", "/api/v1/reachy"] == "OwnerReachyStatusView"
      assert rows["GET", "/api/v1/access"] == "OwnerAccessStatusView"
      assert rows["PATCH", "/api/v1/access"] == "AccessConfigView"
  ```
  Add actual owner-app tests for matching identity, equal-but-distinct boundary
  rejection, wrong-type provenance, ordinary null metadata and no auth bypass.
- [x] Run intended RED via `.venv/bin/pytest tests/contract/test_owner_operational_read_dtos.py -q --tb=short` and focused Vitest client tests.
- [x] Implement model state validator with this decision chain:
  ```python
  if not self.transport_configured:
      expected = "not_configured"
      if self.transport_ready is not None or self.authenticated_session_available is not None:
          raise ValueError("unconfigured transport facts must be absent")
  elif self.transport_ready is False:
      expected = "degraded"
  elif self.transport_ready is not True or self.authenticated_session_available is not True or self.privacy_closed is None:
      expected = "unavailable"
  else:
      expected = "privacy_blocked" if self.privacy_closed else "ready"
  if self.state != expected:
      raise ValueError("Reachy observed state is inconsistent")
  ```
  Require exact presentation registry and UTC timestamp. Mirror the same closed
  decision chain and key sets in TS; reuse actual existing canonical UTC parser.
  Update route/port type annotations and model registry, not mutation paths.
  Adapt `OwnerReadPorts.__post_init__` to validate metadata separately, retaining
  callable validation for each actual reader. Add exact-boundary app check.
- [x] Migrate GET-only `_Reads` fixtures in owner-app composition tests and
  explicitly reject legacy results. Generate with
  `.venv/bin/python scripts/generate_openapi.py --write` and
  `node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o apps/admin/src/api/generated/admin-v1.ts`.
- [x] GREEN: new/legacy operational DTO, owner API/admin contract suites,
  owner-app composition and full owner-console-client Vitest file. Run scoped
  Ruff/format/mypy, client ESLint and generator drift. UI typing may be pending
  Task 3; name exact consumers instead of weakening new types. Freeze/report
  and obtain independent spec/quality review before Task 2 production wiring.

### Task 2: Actual runtime sources, authenticated readers and production wiring

**Files:**
- Create `apps/core/src/tuntun_core/bootstrap/owner_reachy_access_sources.py`.
- Create `apps/core/src/tuntun_core/adapters/sqlcipher/owner_reachy_access_views.py`.
- Modify `apps/core/src/tuntun_core/bootstrap/container.py`, `bootstrap/owner_read_views.py`, `bootstrap/owner_mutations.py`.
- Create `tests/unit/api/test_owner_reachy_access_sources.py`, `tests/integration/storage/test_owner_reachy_access_views.py`, `tests/integration/test_owner_reachy_access_http.py`.
- Migrate required source-bundle fixture arguments only in `tests/unit/api/test_owner_read_composition.py`, `test_owner_profile_composition.py`, `tests/integration/storage/test_owner_read_runtime.py`, `test_owner_profile_results.py`, `test_owner_profile_mutations.py`, `test_owner_memory_mutations.py`, and `tests/integration/test_owner_provider_budget_http.py`.
- Extend `tests/integration/reachy/test_production_composition.py` with no-I/O source-identity composition test if that is the existing real container seam.

**Interfaces:**
```python
@dataclass(frozen=True, slots=True, repr=False)
class OwnerReachyAccessReadSources:
    boundary: OwnerApiBoundaryConfig
    supervisor: ReachyTransportSupervisorState | None
    current_session: CurrentReachySessionChannel | None
    privacy_authority: PrivacyAuthorityStore | None

class OwnerReachyAccessReader:
    def __init__(self, *, household_id: UUID,
                 async_uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort,
                 authority: OwnerMetadataAuthority,
                 sources: OwnerReachyAccessReadSources) -> None: ...
    async def reachy(self, context: OwnerRequestContext) -> OwnerReachyStatusView: ...
    async def access(self, context: OwnerRequestContext) -> OwnerAccessStatusView: ...

# On ProductionContainer, source references from self only:
def owner_reachy_access_read_sources(self, boundary: OwnerApiBoundaryConfig
                                   ) -> OwnerReachyAccessReadSources: ...
```
Both builders gain required keyword `reachy_access_read_sources`. Production
read bundle sets `bound_boundary=sources.boundary`, `reachy_reader=reader.reachy`
and `access_config_reader=reader.access`; exactly seven other ports remain
unavailable. No placeholder defaults or injectable replacement source set on
`ProductionContainer.build`.

- [x] First write source-bundle/read integration RED tests using real channel,
  native synthetic privacy authority, synthetic DB/passkey authority and existing
  UoW fixtures. Stage tests before production implementation. Initial cases:
  ```python
  result = await reader.reachy(context)
  assert result.state == "degraded"
  assert result.transport_ready is False
  assert result.privacy_closed is True
  assert result.observed_at == clock.now()
  ```
  Cover ready, absent transport/session/privacy, partial/wrong types, exact
  boundary, unknown source errors, channel replacement/drain, privacy reopen
  raw-word change, first retry recovery and repeated-change denial. No direct
  writes to channel internals as evidence of a real transition.
- [x] RED command: `.venv/bin/pytest tests/unit/api/test_owner_reachy_access_sources.py tests/integration/storage/test_owner_reachy_access_views.py -q --tb=short`.
  A runtime interface-presence assertion can establish missing capability RED.
- [x] Implement source bundle independently. Wait for Task 1 review before
  reader/production integration. Reuse the concrete provider-reader context,
  UTC/backwards-time and rollback/auth patterns without changing that reader.
  Sequence initial owner auth; source bracket plus snapshot; terminal owner
  auth/rollback; positive-token revalidate or resnapshot absence; final matching
  privacy/raw-word/supervisor bracket and clock/expiry checks. Retry whole source
  observation once on change. Generic read failures preserve route handling;
  cancellation is never swallowed and there are no worker tasks or I/O probes.
- [x] Add auth-before-source spy tests and real SQL revoked/expired/wrong-household,
  expiry-during-rollback, non-UTC/backwards clock, cancellation, no-DML and no
  decrypt/identity-body cases. Keep source observation errors distinct from
  denied owner authority; no errors may return successful ready.
- [x] Wire exact source references through container and required builder args.
  Migrate the named fixtures only. Add actual authenticated P256/WebAuthn/DPoP
  ASGI coverage, reusing existing provider HTTP/login helpers, showing degraded
  plus privacy-closed and actual loopback configuration; revoke then require401.
  Wrong app boundary must fail at construction, and sensitive owner routes
  remain unmounted on Edge/production listeners in this increment.
- [x] GREEN: source/read/HTTP tests plus migrated composition/storage fixture
  suites and the existing synthetic installed Guest PTT regression. Run scoped
  Ruff/format/strict mypy and `git diff --check`. Freeze/report and request
  independent component review. Do not start any real services.

### Task 3: Independent EN/HI operational views and final integration

**Files:**
- Modify `apps/admin/src/app.tsx`, `app.test.tsx`, `i18n.ts`, `i18n.test.ts`.
- Create `apps/admin/src/operational-status-cards.tsx` and `.test.tsx` for the
  two focused read-only cards.
- Modify GET fixtures in `tests/e2e/phase1-management.spec.ts`,
  `tests/e2e/privacy-access.spec.ts`, `tests/e2e/admin-a11y-localization.spec.ts` and the normalized
  DOM snapshot `tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt`.

**Interfaces:** consume generated `ManagementViews["reachy"]` and `["access"]`.
Existing mutation callbacks and capability checks stay in `app.tsx`. No client or
backend changes belong to this task.

- [x] Write actual DOM RED tests: Reachy facts remain visible while offline503;
  access facts remain visible while privacy503; degraded+closed shows both;
  null session/privacy says unknown; observation time has its correct label;
  EN/HI key completeness and existing mutation freshness/capability denial hold.
- [x] Run focused Vitest RED. Render independent resource sections using existing
  ResourceMessage/style conventions. Branch each resource on its own status.
  Use localized state labels rather than raw codes, `common.unknown`-equivalent
  text for null, and observation disclaimer. Retain registry/capability/freshness
  gates for gesture/prompt/access/privacy buttons, never treating read success
  as mutation permission. Preserve privacy effect list when privacy is loaded.
- [x] Migrate GET fixtures and intentional normalized DOM snapshots. Run focused
  GREEN, full `node ../../node_modules/vitest/vitest.mjs run` from `apps/admin`,
  TypeScript `node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json`,
  full configured ESLint and private Vite build in a fresh mktemp directory.
- [x] Obtain independent Task 3 review. Root runs one combined backend regression
  gate covering Tasks1/2 and integration, final generator checks/statics and
  preservation audit; freeze exact complete increment for final review.
- [x] Final approval requires all component findings resolved, terminal tests,
  current hashes and no unexplained baseline change. Update spec/plan/ledger
  checkboxes only for proven work. Keep full Phase1/home goal active.

## Plan self-review and execution

Task1 owns contract/client/API files, Task2 owns runtime/reader/storage fixtures,
Task3 owns UI/i18n/DOM fixtures. Task2 source-bundle tests can overlap Task1; its
reader integration waits for accepted contract. Task3 waits for generated types.
There is no Git commit, new worktree, install or live-system step. The existing
linked worktree is verified; accepted prior suites are not restarted as baseline.
Continue subagent-driven execution under the user's speed/parallelism preference.
