# Memory Read Contract Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the existing memory list contract metadata-only and represent unavailable facts truthfully from DTO through existing cards.

**Architecture:** Keep the existing routes and DTOs; narrow only list items and repair memory-specific enums and invariants. Regenerate existing artifacts and align the current browser boundary and card labels. No new reader or permission mechanism is introduced.

**Tech Stack:** Python/Pydantic/FastAPI, generated OpenAPI/TypeScript, React, pytest and Vitest/jsdom using installed dependencies.

## Global Constraints

- Memory lists contain only opaque metadata; detail retains the existing body-or-opaque union.
- Add `unavailable` only to memory consent/storage/count states; approval enums are unchanged.
- `current` accepts null next review; `review_due`/`stale` require a date; `blocked`/`unavailable` require null; any present next review is not before creation.
- Null review means unavailable; null expiry means does not expire; no synthetic dates, bands, counts or authority.
- Memory handles remain `memh_v1_` plus `[A-Za-z0-9_]+`, total length 16..128; list maximum 100; pending actions 0..64; consent filter maximum five unique states.
- No new dependencies, installs, live app/listener/browser/robot/provider/credentials/installed-database access, VPN changes, git staging, commits, merges or pushes.
- Preserve the 200-path dirty baseline and all accepted prior repairs; use `apply_patch` for authored edits and existing generators for generated artifacts.

---

### Task 1: Repair memory list contract through the existing console

**Files:**
- Modify: `apps/core/src/tuntun_core/api/identity_memory_dtos.py`
- Modify: `apps/core/src/tuntun_core/api/routes/owner_reads.py`
- Generate: `packages/contracts/openapi/admin-v1.yaml`, `apps/admin/src/api/generated/admin-v1.ts`
- Modify: `apps/admin/src/api/client.ts`, `apps/admin/src/api/owner-console-client.ts`
- Modify: `apps/admin/src/app.tsx`, `apps/admin/src/i18n.ts`
- Test: `tests/contract/test_owner_api_identity_memory_dtos.py`, `tests/contract/test_owner_api_openapi.py`, `tests/integration/api/test_owner_app_composition.py`
- Test: `tests/unit/admin/client.test.ts`, `tests/unit/admin/client-types.ts`, `apps/admin/src/api/owner-console-client.test.ts`, `apps/admin/src/app.test.tsx`, `apps/admin/src/i18n.test.ts`
- Update an existing in-scope fixture only where the tightened list contract exposes an invalid memory handle/body list. Report every such file; do not weaken the contract to preserve a bad fixture.

**Interfaces:**
- Consumes: existing `MemoryListView`, `MemoryView`, `MemoryFilter`, `require_exact_owner_read_model`, generated management resource types and generic `read("memories")`.
- Produces: same route/client interfaces, with `MemoryListView.items: tuple[OpaqueAdminMemoryView, ...]` and truthful memory-only states. No new API method, source, mutation or UI flow.

- [x] **Step 1: Add focused failing DTO, route and client regression tests.** Use existing fixture builders, not an alternate DTO. The key behavioral assertions are:

```python
payload = _opaque_memory_view_payload()
payload["consent_health"] = {"state": "current", "next_review_at": None}
assert dtos.OpaqueAdminMemoryView.model_validate(payload).consent_health.next_review_at is None
payload["consent_health"] = {"state": "unavailable", "next_review_at": None}
payload["storage_impact"]["storage_band"] = "unavailable"
payload["count_impact"]["related_count_band"] = "unavailable"
assert dtos.OpaqueAdminMemoryView.model_validate(payload).consent_health.state == "unavailable"
with pytest.raises(ValidationError):
    dtos.MemoryListView.model_validate({"items": [_body_memory_view_payload()], "next_cursor": None})
```

Parameterize both opaque and body DTOs over current/null and valid date, review_due/stale null/date, blocked/unavailable null/date, and before-creation dates. Preserve explicit detail body success. For route tests use a bypass-constructed `MemoryListView` containing a real `MemoryBodyView`, assert the existing uniform unavailable response and no private value; retain a successful body detail test. Test list sizes 0,100,101 and full five-state unique filter versus duplicates/unknown/six elements.

At the existing browser `read("memories")` boundary, assert valid unavailable/current-null opaque responses succeed, body-bearing lists and each malformed invariant reject. Test the approval response still rejects unavailable storage/count. Add canonical encoder regression carrying all five consent values, sorted repeated query keys, and unchanged other filters/cursor. Add card assertions for null review versus null expiry and memory unavailable bands, in both supported locales.

Run focused new tests before implementation; record expected failure output and command in the task report. No test may succeed merely because an import or unrelated fixture fails.

- [x] **Step 2: Implement the closed DTO/route changes and regenerate published artifacts.**

```python
type MemoryConsentHealthState = Literal["current", "review_due", "stale", "blocked", "unavailable"]
type MemoryStorageBand = Literal["none", "low", "moderate", "high", "unavailable"]
type MemoryCountBand = Literal["none", "single", "few", "many", "unavailable"]
# MemoryFilter.consent_health: Field(min_length=0, max_length=5)
# MemoryListView.items:
items: Annotated[tuple[OpaqueAdminMemoryView, ...], Field(min_length=0, max_length=100)]
```

Replace only the consent block of `_validate_memory_lifecycle`, preserving its other guards:

```python
next_review_at = consent_health.next_review_at
if consent_health.state in {"review_due", "stale"} and next_review_at is None:
    raise ValueError("review-due or stale consent requires next review time")
if consent_health.state in {"blocked", "unavailable"} and next_review_at is not None:
    raise ValueError("blocked or unavailable consent cannot carry next review time")
if next_review_at is not None and next_review_at < created_at:
    raise ValueError("consent review time must not precede memory creation")
```

The memories route exact item type tuple becomes `(OpaqueAdminMemoryView,)`; keep detail handling unchanged. Update published-schema assertions to prove list items reference only the opaque DTO and the separate detail union still includes both variants. Generate with the installed runtime:

```sh
.venv/bin/python scripts/generate_openapi.py --write
pnpm --filter @tuntun/admin generate:openapi
```

- [x] **Step 3: Align browser validation and current card rendering.**

Keep the existing approval band sets narrow. Add separate memory storage/count sets containing unavailable; add unavailable to `memoryConsentStates`. Raise only the memory consent encoder maximum to five. Validate list items only as exact opaque objects (including literal `projection_kind`), not as the body-or-opaque union. Remove body-only validator helpers only if this leaves them truly unused; do not introduce an unused detail validator or detail method.

```ts
const memoryStorageImpactBands = new Set(["high", "low", "moderate", "none", "unavailable"]);
const memoryCountImpactBands = new Set(["few", "many", "none", "single", "unavailable"]);
const memoryConsentStates = new Set(["blocked", "current", "review_due", "stale", "unavailable"]);
```

Use existing `isAwareRfc3339Timestamp` for all present memory dates and exact keys for nested values. After structural validation, enforce the same lifecycle predicates as Python: review/expiry >= creation; expiry >= review when both present; expired requires expiry; pending_erasure only pending_delete; pending_delete needs pending_erasure or positive action count; consent rules in Step 2; pending actions safe integer 0..64. Validate the exact memory handle regex and length. Preserve the existing generic page cursor/size constraints.

Timestamp ordering must retain Python's microsecond precision: a review at `.000001` before creation at `.000002` must reject, even though `Date.parse` alone rounds both to the same millisecond. Normalize offset instants before comparison; equivalent `Z` and offset representations are equal. Cover both cases without changing unrelated backup timestamp behavior.

Narrow the card sensitivity helper to `memory.sensitivity_band` after list type generation, eliminating the now-unreachable body branch. Use the existing `common.unavailable` key for missing summary values and null review. Add paired `common.doesNotExpire` values `Does not expire` and `समाप्ति तिथि नहीं है` for null expiry. Replace the shared optional date formatter with direct field-specific branches or two meaningfully named formatters; no generic formatter may conflate those nulls.

```tsx
<dd>{memory.review_at === null ? t("common.unavailable") : formatTimestamp(locale, memory.review_at)}</dd>
<dd>{memory.expires_at === null ? t("common.doesNotExpire") : formatTimestamp(locale, memory.expires_at)}</dd>
<dd>{memory.storage_impact.storage_band === "unavailable" ? t("common.unavailable") : memory.storage_impact.storage_band}</dd>
```

Apply the same unavailable-only localization to count and consent. Keep existing list body-hidden text, controls, routes and permissions; this task does not add reveal or pretend the source is available.

- [x] **Step 4: Verify the complete bounded change and self-review.**

```sh
.venv/bin/python -m pytest -q tests/contract/test_owner_api_identity_memory_dtos.py tests/contract/test_owner_api_openapi.py tests/integration/api/test_owner_app_composition.py tests/unit/api/test_owner_read_composition.py --tb=short
pnpm --filter @tuntun/admin exec vitest run apps/admin/src/api/owner-console-client.test.ts tests/unit/admin/client.test.ts apps/admin/src/app.test.tsx apps/admin/src/i18n.test.ts
pnpm --filter @tuntun/admin typecheck
pnpm --filter @tuntun/admin lint
.venv/bin/python scripts/generate_openapi.py --check
git diff --check
```

Use existing generator CLI help if its check flag differs, and report the actual command. Run Ruff check/format-check on changed Python files. Do not run package installation or browser/e2e/app-server commands. Report TDD evidence, all changed files, generated drift checks and any inherited warnings precisely; do not claim full project or child memory support.

- [x] **Step 5: Independent acceptance and preservation gate (controller).** Generate unique incremental task/final review packages against `memory-read-contract-baseline.json`; obtain task spec/quality and final integrated review approval; resolve findings with covering tests. Re-run bounded integration gates, compare all untouched baseline hashes and HEAD/index, then update checkpoint/progress. No commit because user authority excludes it.
