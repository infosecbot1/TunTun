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

### Task 1: Pure projection and exact installed source binding

**Files:**

- Create apps/core/src/tuntun_core/api/owner_privacy_projection.py.
- Create apps/core/src/tuntun_core/bootstrap/owner_privacy_sources.py.
- Create tests/unit/privacy/test_owner_privacy_projection.py.
- Create tests/unit/api/test_owner_privacy_sources.py.

**Interfaces:**

```python
def project_owner_privacy(snapshot: PrivacyRuntimeObservation) -> PrivacyView:
    """Strict pure projection; invalid or unhealthy observation raises."""

class OwnerPrivacyReadSources:
    @classmethod
    def from_production(cls, production: ProductionContainer,
                        boundary: OwnerApiBoundaryConfig) -> OwnerPrivacyReadSources:
        """Seal the exact production/core/runtime/native/store graph."""

    def require_binding(self, *, factory: AsyncUnitOfWorkFactory,
                        clock: ClockPort, boundary: OwnerApiBoundaryConfig) -> None:
        """Check exact retained references and reconciliation graph."""

    def snapshot(self) -> PrivacyRuntimeObservation:
        """Return the exact immutable current token or fail unavailable."""

    def revalidate(self, snapshot: PrivacyRuntimeObservation) -> None:
        """Recheck graph, native word/token and store snapshot identity."""
```

- [x] Write a behavioral RED using real PrivacyAuthorityStore with observation_clock and its actual observations, not an invented DTO fixture. A healthy construction should project degraded_local_blocked, seven rows, all nine missing and startup-incomplete reason. Use existing runtime observation tests for the constructor signature and real operation/request/receipt helper pattern; the public witness is:

```python
view = project_owner_privacy(authority.observations.snapshot())
assert view.state == "degraded_local_blocked"
assert view.missing_acknowledgements == ACK_NAMES
assert tuple(row.effect_id for row in view.privacy_effects) == PRIVACY_EFFECT_IDS
assert view.privacy_effects[0].state == "unverified"
assert view.privacy_effects[0].reason_code == "privacy_initial_closed_ack_incomplete"
assert view.updated_at == authority.observations.snapshot().observed_at
```

- [x] Run `.venv/bin/pytest tests/unit/privacy/test_owner_privacy_projection.py -q`; record the specific missing behavior. An import error alone is not the behavioral RED: introduce only the callable seam first if necessary.
- [x] Implement exact field/type/chronology validation and projection. Core aggregation is:

```python
missing = tuple(name for name, valid in zip(ACK_NAMES, valid_acks, strict=True) if not valid)
all_requests = all(component is not None and component.requested_at is not None
                   for component in snapshot.components)
stop_at = max(component.requested_at for component in snapshot.components
              if component is not None and component.requested_at is not None) if all_requests else None
ack_at = max(component.acknowledged_at for component in snapshot.components
             if component is not None and component.acknowledged_at is not None) if not missing else None
p1_state = "unverified" if missing else "acknowledged"
```

  Compute valid_acks only after validating canonical slot, exact request type and
  __post_init__, current generation, exact UUID receipt and ordered real stamps.
  Missing evidence is false; contradictory present evidence raises. Select the
  four P1 and six absent codes exactly from the design table. Construct exact DTOs
  with controller core, global A, no physical/deadline, retained updated_at.
- [x] Add behavior cases: OPEN verified reopen empty registry; startup with 0/8/9 ACKs; activation 0/8/9; missing Reachy vs missing non-Reachy edge flag; all requests but missing ACK retains S/no K; missing request removes S; distinct ordered request/ACK stamps make maxima observable; winning records from different jobs within same token; startup origin retained after recovery ACKs; six independent absence rows. Include actual edge_keyword activation and assert actor-neutral code/copy, never owner attribution. Assert no physically_verified state and unchanged timestamp under repeated projection.
- [x] Add malformed exact-type/native decode/generation/range/slot/clock/time tests: bool generation, out-of-public-range native observation, invalid UTC, backward A/S/K, missing A/observed_at, unhealthy clock, mismatched origin/closed, wrong component/generation, invalid receipt type. Preserve public DTO generation-zero acceptance in existing DTO tests; native producer constraints stay distinct.
- [x] Implement opaque source issuance and centralized graph checks. Retain exact production.core/runtime, factory/clock/boundary/native word/store references and validate reconciliation boundary's same-Core graph. Disabled runtime binds the Core but snapshot raises unavailable. Do not attach a fresh observer at GET time.
- [x] Add sealed read-only properties `boundary: OwnerApiBoundaryConfig` and `privacy_authority: PrivacyAuthorityStore | None`; return retained exact references, rejecting invalid issuer/self identity. These are the composition interface used by Tasks 2 and 3, not replaceable caller data.
- [x] Test source identity independently: equal-but-different Core/factory over same engine, swapped runtime/word/store/boundary/clock, wrong authority in worker/supervisor/reconciler, invalid issuer/self identity, source revision drift with same native token, reopen/reclose and epoch change. Valid disabled source is accepted at composition but cannot snapshot successfully. Enabled runtime with consistently absent optional observations also composes, preserves unrelated reads and returns Privacy unavailable; inconsistent partial source references fail binding. Never construct a replacement observer.
- [x] Run `.venv/bin/pytest tests/unit/privacy/test_owner_privacy_projection.py tests/unit/api/test_owner_privacy_sources.py tests/unit/privacy/test_runtime_observations.py -q`; expect all pass. Run `.venv/bin/ruff check apps/core/src/tuntun_core/api/owner_privacy_projection.py apps/core/src/tuntun_core/bootstrap/owner_privacy_sources.py tests/unit/privacy/test_owner_privacy_projection.py tests/unit/api/test_owner_privacy_sources.py`.
- [x] Submit Task 1 independently for spec and quality review. Freeze interface names and finite code table before consumers proceed. No Git commit is authorized.

### Task 2: Production authorization, one-shot reader and specialized route

**Files:**

- Create apps/core/src/tuntun_core/api/owner_privacy_read.py.
- Create apps/core/src/tuntun_core/adapters/sqlcipher/owner_privacy_views.py.
- Modify apps/core/src/tuntun_core/services/auth/owner_passkeys.py.
- Modify apps/core/src/tuntun_core/api/owner_reads.py.
- Modify apps/core/src/tuntun_core/api/routes/owner_reads.py.
- Create tests/integration/storage/test_owner_privacy_views.py.
- Create tests/unit/api/test_owner_privacy_read.py.

**Interfaces:**

```python
@dataclass(frozen=True, slots=True, repr=False)
class OwnerPrivacyReadResult:
    revalidate: Callable[[], Awaitable[None]]
    finalize: Callable[[], PrivacyView]

# ProductionOwnerPasskeyAuthService additions:
def require_uow_factory(self, factory: AsyncUnitOfWorkFactory) -> None:
    if factory is not self._uow_factory:
        raise TypeError("owner_privacy_factory_mismatch")

async def require_sole_current_owner_in_uow(
    self, uow: object, context: OwnerRequestContext, now: datetime
) -> OwnerRequestContext:
    current = await self.require_current_in_uow(uow, context, now)
    if type(current) is not OwnerRequestContext or current != context:
        raise PermissionError("owner_privacy_authority_mismatch")
    owner = await cast(Any, uow).run_sync(lambda tx: _single_current_owner(tx, now))
    principal = current.principal
    if (owner.household_id, owner.subject_id, owner.owner_generation, owner.profile_version) != (
        principal.household_id, principal.subject_id, principal.owner_generation, principal.profile_version
    ):
        raise PermissionError("owner_privacy_authority_mismatch")
    return current

# Reader constructor keywords: household_id, async_uow_factory, clock,
# authority: ProductionOwnerPasskeyAuthService, sources: OwnerPrivacyReadSources.
# OwnerReadPorts PrivacyReader alias and privacy() return OwnerPrivacyReadResult.
# require_exact_owner_privacy_read(request, reader, context) -> PrivacyView.
```

- [x] Write a real-auth/synthetic-SQLCipher RED showing direct reader preparation cannot publish before last authorization and a second eligible owner inserted after preparation prevents publication. Reuse actual authentication setup from tests/integration/test_owner_offline_http.py and existing private SQLCipher fixtures; do not substitute always-success authority callbacks.
- [x] Run `.venv/bin/pytest tests/integration/storage/test_owner_privacy_views.py -q` and record behavioral failure before reader implementation.
- [x] Implement narrow service methods above and exact production service identity checks. Keep _single_current_owner private and unchanged, including its future/inactive/revoked subject eligibility semantics.
- [x] Implement reader exact context/household/UTC/session checks, sealed source checks and preparation rollback-only authorization. Capture immutable snapshot only after exit. Use a locked one-shot state with prepared -> validating -> authorized -> consumed; early finalize, replay or duplicate validation poisons the envelope. Claim validating before first await; before authorizing require the state is STILL validating under the claim lock, so duplicate validation or early finalize during the await poisons the original too. BaseException path poisons then re-raises so cancellation propagates. Validate captured observed_at <= final authorization clock; rollback that predates this GET must not publish future event evidence.
- [x] Implement final revalidate ordering:

```python
async with self._factory() as uow:
    now = self._tick(context, previous)
    current = await self._authority.require_sole_current_owner_in_uow(uow, context, now)
    if type(current) is not OwnerRequestContext or current != context:
        raise PermissionError("owner_privacy_read_unavailable")
    await uow.rollback()
previous = self._tick(context, now)
self._require_sources()
# Only here may the envelope become authorized. Finalize is outside async-with.
```

  The finalizer synchronously consumes, validates time/context/source/native token,
  projects and strictly reconstructs every exact nested row and model. Recheck
  source and time surrounding projection where needed; never await inside it.
- [x] Implement exact envelope callback validation and specialized helper; update only Privacy route and alias, leaving offline and generic reads unchanged. Required route ordering is:

```python
await revalidate_owner_request_context(request, context)
try:
    await pending.revalidate()
    result = pending.finalize()
    if inspect.iscoroutine(result):
        result.close()
    return reconstruct_exact_privacy(result)
except Exception as error:
    raise owner_read_unavailable() from error
```

  Define reconstruct_exact_privacy privately in owner_reads.py: exact PrivacyView,
  exact field set, tuple effects, exact nested PrivacyEffectStatusView/field sets,
  strict row reconstruction then strict outer reconstruction. Reader preparation
  and envelope checks have their own existing unavailable mapping. Ordinary route
  auth remains outside it. The existing route input/authority rejection runs first.
- [x] Add deterministic barriers/hooks for source/native changes during ordinary auth, final auth, rollback and awaited __aexit__ cleanup; same-token revision change; exact graph rebinding; session expiry/backward/invalid clock after lock acquisition and cleanup. Do not use sleeps. Include cancellation and rollback/close failure with no publication.
- [x] Cover zero/multiple/foreign-only eligible owner, changed owner generation/profile, session/credential revocation, future/ineligible extra row, malformed context, factory swap, all one-shot misuse states including duplicate validation/early finalize during a gated first validation, async finalizer and poisoned nested models. Assert no reader commit/write/profile decryption; do not assert absence of normal request proof writes.
- [x] Run `.venv/bin/pytest tests/integration/storage/test_owner_privacy_views.py tests/unit/api/test_owner_privacy_read.py tests/integration/storage/test_owner_offline_views.py -q`; expect all pass. Run `.venv/bin/ruff check apps/core/src/tuntun_core/api/owner_privacy_read.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_privacy_views.py apps/core/src/tuntun_core/services/auth/owner_passkeys.py apps/core/src/tuntun_core/api/owner_reads.py apps/core/src/tuntun_core/api/routes/owner_reads.py tests/integration/storage/test_owner_privacy_views.py tests/unit/api/test_owner_privacy_read.py`.
- [x] Submit Task 2 for separate spec and quality review before connected acceptance.

### Task 3: Production accessor, required builder input, fixture repair and connected HTTP

**Files:**

- Modify apps/core/src/tuntun_core/bootstrap/container.py (new baseline after accepted producer).
- Modify apps/core/src/tuntun_core/bootstrap/owner_read_views.py.
- Modify apps/core/src/tuntun_core/bootstrap/owner_mutations.py.
- Create tests/integration/test_owner_privacy_http.py.
- Create tests/owner_privacy_read_support.py for one shared honest disabled structural graph and matching source bundles bound to the caller's exact factory/clock/boundary. Root authorized this test-only extraction to avoid duplicated setup; it does not replace actual production construction in connected HTTP or enabled offline/Reachy evidence.
- Modify tests/unit/api/test_owner_read_composition.py and tests/unit/api/test_owner_profile_composition.py.
- Modify tests/integration/api/test_owner_app_composition.py.
- Modify tests/integration/test_owner_offline_http.py and tests/integration/test_owner_reachy_access_http.py.
- Modify tests/integration/test_owner_provider_budget_http.py.
- Modify tests/integration/storage/test_owner_profile_results.py, tests/integration/storage/test_owner_memory_mutations.py, tests/integration/storage/test_owner_read_runtime.py and tests/integration/storage/test_owner_profile_mutations.py.

**Interfaces:** mandatory privacy_read_sources: OwnerPrivacyReadSources in both
builders; actual ProductionContainer.owner_privacy_read_sources(boundary) accessor;
build_owner_read_ports installs OwnerPrivacyReader.privacy in the existing slot.
Task 3 owns every shared fixture module, including envelope migrations needed by
Task 2's API type change. Coordinate that migration before the full route gate.

- [x] Add RED showing actual ProductionContainer source feeds an authenticated Privacy GET instead of the current unavailable reader. Build real observed runtime with synthetic SQLCipher and actual production owner auth; use local deterministic ACK adapters already used in tests/integration/privacy/test_runtime_observation_composition.py. Initial startup response must expose real retained initial_closed evidence.
- [x] Run `.venv/bin/pytest tests/integration/test_owner_privacy_http.py -q` and record current unavailable response as the behavioral RED.
- [x] Add accessor adjacent to existing owner_offline_read_sources/owner_reachy_access_read_sources:

```python
def owner_privacy_read_sources(self, boundary: OwnerApiBoundaryConfig) -> OwnerPrivacyReadSources:
    return OwnerPrivacyReadSources.from_production(self, boundary)
```

  Use local import if bootstrap cycles require it. Add mandatory parameter/type
  validation to both builders. Check exact Core factory/clock, service factory,
  shared boundary/authority before creating OwnerPrivacyReader; forward the same
  object through owner_mutations and replace privacy_reader=unavailable.
- [x] Repair every enumerated callsite. Direct build_owner_read_ports: owner_mutations.py, both offline/reachy HTTP fixtures and all calls at unit composition. Mutation builder: provider-budget HTTP, four storage modules and both composition unit modules. Existing object.__new__ spies need _uow_factory and a valid exact structural production/Core/source graph; do not skip factory identity for spies. Production connected tests must use real construction. Disabled fixture runtime is acceptable only where Privacy is intentionally uninstalled, with explicitly bound Core/clock/factory.
- [x] Update unit/storage inventories that currently enumerate privacy_reader as universally unavailable. Keep disabled-runtime unavailable checks and add installed-reader slot assertions. Update inspect.signature mandatory-source assertions and wrong-source/mismatched boundary/factory tests.
- [x] Migrate tests/integration/api/test_owner_app_composition.py Reads.privacy from direct DTO to OwnerPrivacyReadResult with explicit async revalidate callback and sync finalizer. Update three bindings and wrong_privacy cases as necessary without changing unrelated branches. Assert route rejects direct PrivacyView, wrong envelope, failed revalidate, async finalizer, extra/subclass/model_construct/nested list corruption; preserve cancellation and ordinary auth 401. Test standalone envelope misuse with real reader in Task 2; route fixture callback tests do not replace that proof.
- [x] Connected HTTP cases: initial CLOSED incomplete, nine accepted ACKs with startup origin retained, actor-neutral activation origin including edge_keyword, partial ACK and canonical missing list, verified reopen empty registry, disabled source unavailable and enabled source with observation construction failure unavailable; second eligible owner committed during ordinary route auth rejected by final rollback transaction; revoke before ordinary auth returns 401; revoke between ordinary auth and final transaction returns unavailable; native/version/graph change during final exit returns unavailable. Assert exact finite codes and real producer times in serialized JSON.
- [x] Add final ordering witness: queue a same-factory contender during final cleanup, record cleanup completion, synchronous finalize and contender resumption. Assert finalize sees no active SQL transaction and occurs after cleanup/before queued task resumes. Do not assert rejection of arbitrary external writes after rollback or HTTP atomic delivery.
- [x] Run `.venv/bin/pytest tests/integration/test_owner_privacy_http.py tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py tests/integration/api/test_owner_app_composition.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_reachy_access_http.py tests/integration/test_owner_provider_budget_http.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/privacy/test_runtime_observation_composition.py -q`; expect all pass.
- [x] Run `.venv/bin/ruff check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py tests/owner_privacy_read_support.py tests/integration/test_owner_privacy_http.py tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py tests/integration/api/test_owner_app_composition.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_reachy_access_http.py tests/integration/test_owner_provider_budget_http.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_mutations.py`.
- [x] Submit Task 3 independently for composition/HTTP spec and quality review; report installed application caller still outstanding.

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

- [x] Add RED rendering startup incomplete and six absent rows in each locale; assert explanatory copy is present beside existing label/state. Add hostile/unknown/mismatched server string witness and assert it is absent from localized copy and the fallback appears.
- [x] From apps/admin, run `node ../../node_modules/vitest/vitest.mjs run src/privacy-effect-messages.test.ts src/app.test.tsx src/i18n.test.ts`; record missing explanatory-copy behavior.
- [x] Implement finite lookup keyed by validated triple. Add ten translation keys with the exact English/Hindi text from the design plus common current-process/global-denial disclosure and fallback. Keep existing effect labels and state translations.

```typescript
export function privacyEffectMessageKey(effect: PrivacyView["privacy_effects"][number]): MessageKey {
  const entry = privacyMessages.find((candidate) =>
    candidate.effectId === effect.effect_id &&
    candidate.code === effect.reason_code &&
    candidate.code === effect.safe_message_id);
  return entry?.key ?? "privacyEffect.detailsUnavailable";
}
```

- [x] Extend privacyPlaneRows entries with optional detail; effect entries use t(privacyEffectMessageKey(effect)). Render detail as a paragraph within existing system-list row, retaining label/strong state. Add common disclosure and translate top-level state via an explicit four-state mapping. Do not feed raw state strings into t(). Keep other timer/summary rows unchanged and controls governed by existing authority logic.
- [x] Add deduplicated Privacy baseline read to the existing authenticated management-read effect in app.tsx; retain existing initialManagementViews, invalidation and current()/abort guards:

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
- [x] Add Home/global-rail tests with unloaded, deferred, ready active, ready degraded, ready inactive and rejected Privacy reads. Assert known CLOSED disables Activate without visiting Privacy; unknown/rejected read retains the existing authenticated/capability/pending activation eligibility; uninstalled capability still disables. Assert one privacy request per effect despite privacy-route membership, existing initial view handling, logout/read-generation stale response rejection and no unauthenticated fetch. Repair affected exact-call-count fixtures to account for the authorized extra baseline read.
- [x] Special-case inactive with an empty registry before the existing effects-unavailable fallback; render its normal state/timestamp without missing-telemetry wording. Assert startup origin remains visible even for acknowledged; edge_keyword activation never says owner activation; incomplete does not say failed safety; six different independent-continuation messages render, including prior egress/writes, recorder/exports, physical/vendor controls, music, VPN/rendered results and disconnected pixels; advanced-robot absence never says Phase 1 Reachy is absent. Unknown reason or mismatched safe_message_id receives neutral fallback; no physical or deadline claim; inactive empty effect registry stays empty; existing malformed registry guard remains effective. Add key parity coverage for English/Hindi.
- [x] From apps/admin run `node ../../node_modules/vitest/vitest.mjs run`; from repository root run `node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json` and `node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0`. Expect all existing/new tests and statics pass. For the build, from apps/admin create an output directory with `tuntun_privacy_build_dir="$(mktemp -d /private/tmp/tuntun-owner-privacy-read.XXXXXX)"`, then run `node ../../node_modules/vite/bin/vite.js build --outDir "$tuntun_privacy_build_dir/admin-build"`; report exact results and returned output path. No browser/live tests are authorized by this plan.
- [x] Keep deactivation disabled unless privacyAuthorityRevoked(data) and existing action freshness/capability checks permit it; cover failed_local_authority with fresh action authority and advertised deactivation capability. Do not alter backend mutation authority.
- [x] Submit Task 4 independently for spec/copy and code-quality review. No CSS redesign or generated wire schema change.

### Root integration and acceptance

- [x] Run scoped Ruff check/format on all assigned Python source/test files; run `.venv/bin/mypy --strict apps/core/src/tuntun_core/api/owner_privacy_projection.py apps/core/src/tuntun_core/bootstrap/owner_privacy_sources.py apps/core/src/tuntun_core/api/owner_privacy_read.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_privacy_views.py apps/core/src/tuntun_core/services/auth/owner_passkeys.py apps/core/src/tuntun_core/api/owner_reads.py apps/core/src/tuntun_core/api/routes/owner_reads.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py` and `git diff --check`. Record warnings without suppression.

- [x] Check file ownership/beforecopies and all task review fixes; ensure no unassigned source changes. Re-read all three source design inputs and this design against implementation.
- [x] Run `.venv/bin/pytest tests/unit/privacy/test_owner_privacy_projection.py tests/unit/api/test_owner_privacy_sources.py tests/unit/api/test_owner_privacy_read.py tests/integration/storage/test_owner_privacy_views.py tests/integration/test_owner_privacy_http.py tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py tests/integration/api/test_owner_app_composition.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_reachy_access_http.py tests/integration/test_owner_provider_budget_http.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_mutations.py tests/unit/privacy/test_runtime_observations.py tests/unit/privacy/test_supervisor_observations.py tests/unit/privacy/test_worker_observations.py tests/integration/privacy/test_runtime_observation_composition.py -q`.
- [x] Run the direct existing-node Vitest and TypeScript commands above if integration edits occurred after Task 4 validation. Reuse unmodified task evidence otherwise; do not repeat broad tests without a change or unresolved concern.
- [x] Re-run accepted evidence-validation gates using their recorded exact commands from docs/superpowers/plans/2026-09-21-owner-privacy-evidence-validation.md if DTO/client contract files changed unexpectedly; otherwise compare their before/after hashes and retain their accepted evidence. No schema tightening is authorized.
- [x] Independent whole-increment review must approve installed graph identity, actual auth/sole-owner behavior, final-exit ordering, seven-row semantics, paired maxima, code/locale fallback and fixture preservation. Fix findings and rerun impacted tests before claiming completion.
- [x] Record final command outputs and manifest, update checkboxes only with evidence, and report the owner Privacy GET/projection/composition/UI increment complete only when every required gate passes. Keep installed create_owner_app assembly and remaining Phase 1 work explicitly open.

## Main-agent self-check

The selected design has a task for projection/binding, auth/terminal route,
production composition/fixtures/HTTP and UI translation. Consumer interface names
match throughout. No public type expansion or alternate auth path is selected.
Every inspected builder and direct Privacy reader fixture is enumerated. Root fully read this plan, checked coverage/types and corrected runtime commands,
source properties, clock bounds, one-shot races and UI gating. No major
unresolved decision was identified; root must adjudicate any newly discovered
need for durable lineage, installed application assembly or stronger atomicity.
