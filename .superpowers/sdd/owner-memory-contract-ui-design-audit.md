# Owner memory contract and UI integration audit

Date: 2026-09-20  
Scope: owner-console memory list and detail only. Read-only design audit; no product source or test files were changed and no tests, browsers, listeners, or application subprocesses were run.

## Verdict

The routes and generated client surface already exist, but the feature is not usable in production:

- `GET /api/v1/memories` is reachable from `#/memory`, but production composition binds `memory_list_reader` to `owner_read_source_unavailable`, so the page receives a fail-closed error rather than data.
- `GET /api/v1/memories/{memory_id}` exists and is typed in OpenAPI, but the admin wrapper and UI never call it.
- the current list renderer treats every item as body-hidden even though `MemoryListView` presently permits body-bearing items, ignores `next_cursor`, has no person selector or filters, and uses the same “Not scheduled” text for two materially different null facts.

The smallest truthful integration is an adult/owner person-scoped, metadata-only paged list plus explicit on-demand detail. It requires the contract repair below and a production memory projection. It must not include child rows yet: current memory rows do not bind the exact consent receipt/generation, guardian generation, and child-safe proposal approval/version required by the accepted identity-memory plan. The current generic query/export audience check is useful implementation evidence, but it is not that missing row authority.

`unavailable` is appropriate only for a missing safe summary fact on an otherwise valid and visible row. It is not authority to expose a child row, and it must not be used to mask a corrupt receipt, stale guardian generation, invalid token, incompatible authorized body, or failed source query.

## Corrections and refinements to the source-readiness lead

This audit uses `.superpowers/sdd/owner-memory-sources-next-audit.md` as its lead, with two worktree-specific corrections:

1. The worktree already contains an uncommitted lifecycle writer repair in `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py`: episodic creates take the `default_memory_lifecycle()` expiry, and replacement preserves the stored finite expiry. That removes the lead's blanket statement that every approved create/replace writes `valid_until=None`. It does not create an authoritative `review_at`, and it does not close working-memory expiry or legacy-row/backfill semantics.
2. The accepted product design requires every child memory row to bind exact subject, audience, guardian, consent, and applicable child-safe-approval generations (`docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md`, especially the contract rule near line 48 and durable-child decision rules near lines 140-144). Those bindings are absent from current memory records. Consequently, neither `LocalMemoryQueryService` nor its export path is sufficient authority for the owner list/detail projection of child records. A writer/schema/projection prerequisite must land before child rows enter these reads.

The lead's remaining findings stand: `review_at`, storage band, and related-count band lack truthful sources; non-child consents may be valid without expiry; and canonical body content is wider than the public owner body DTO.

## Current reachability

| Layer | List | Detail | Result now |
|---|---|---|---|
| Core route | `GET /api/v1/memories`, exact query reconstruction in `apps/core/src/tuntun_core/api/routes/owner_reads.py` | `GET /api/v1/memories/{memory_id}`, exact handle/path check | Both registered and fail closed on reader errors |
| Production composition | `memory_list_reader=unavailable` | `memory_reader=unavailable` in `apps/core/src/tuntun_core/bootstrap/owner_read_views.py` | Both return source-unavailable |
| Generated TypeScript | typed query and `MemoryListView` | typed path and `MemoryView` | Both generated, but only low-level access is possible |
| Admin wrapper | generic `read("memories")`, no query | no detail method | Cannot transport filters/cursor or detail handles |
| Admin UI | `#/memory` loads `memories` | no selection/detail state | Route is visible but not useful against production |
| Tests | one opaque static row and list mocks | no list-to-detail interaction | Existing invalid fixture handles pass because validators are too weak |

## Exact public contract repair

### Enum and lifecycle changes

In `apps/core/src/tuntun_core/api/identity_memory_dtos.py`:

```python
MemoryConsentHealthState = Literal[
    "current", "review_due", "stale", "blocked", "unavailable"
]
MemoryStorageBand = Literal["none", "low", "moderate", "high", "unavailable"]
MemoryCountBand = Literal["none", "single", "few", "many", "unavailable"]
```

Change `MemoryFilter.consent_health` from `max_length=4` to `max_length=5`. Storage and count bands are not filter fields, so adding `unavailable` to them changes response validation only; it must not create new query parameters.

The consent/timestamp invariant must be exactly:

| `consent_health.state` | `next_review_at` |
|---|---|
| `current` | nullable; null is the truthful result for a verified non-expiring receipt |
| `review_due` | required, aware, and not before `created_at` |
| `stale` | required, aware, and not before `created_at` |
| `blocked` | must be null |
| `unavailable` | must be null |

The DTO can only validate the shape. The source is responsible for proving that `current/null` came from a verified non-expiring receipt. `review_due` and `stale` remain unused until a real cadence source exists.

`review_at` remains nullable on both projections. Null means no persisted, writer-enforced review fact is available. It must not be filled from `created_at`, `updated_at`, consent expiry, `valid_until`, or `default_memory_lifecycle()`.

`expires_at` remains the exact stored `valid_until`. Null is a known fact—this stored record has no expiry—not an unknown review state.

### Exact meaning of unavailable values

- `storage_band="unavailable"`: no authoritative safe storage summary exists. Never derive it from plaintext/ciphertext/content length.
- `related_count_band="unavailable"`: no defined grouping/count authority exists. Never turn a single returned row into `single`.
- `consent_health.state="unavailable"`: consent health is not applicable or has no authoritative mapping for an otherwise independently authorized adult/owner row.
- `pending_erasure` and `pending_lifecycle_actions` are separate exact facts. They must not be defaulted to false/zero when their proposal query failed. Count with a bounded query of 65 and fail the read if the DTO maximum of 64 is exceeded; do not clamp.
- verified missing, revoked, or expired required consent maps to `blocked`; HMAC/corruption/service failure makes the read unavailable.
- a child row without the exact per-row child authority bindings is not a row with `consent_health="unavailable"`; it is outside this slice and must not be projected.

### List is opaque; detail is reveal-on-demand

Narrow `MemoryListView.items` to `tuple[OpaqueAdminMemoryView, ...]`. The current union allows a list request to decode and transmit authorized bodies, contrary to the accepted no-prefetch/reveal-on-demand behavior. The route's exact result guard should likewise accept only `OpaqueAdminMemoryView` items for list responses.

Keep `MemoryView = OpaqueAdminMemoryView | MemoryBodyView` for detail:

- list: safe metadata only for every row, even where the actor could later reveal the body;
- detail: repeat current session, row/version, profile, audience, and consent/approval checks, then return `authorized_body` or `opaque_admin`;
- never downgrade an otherwise body-authorized row to opaque because its canonical body cannot satisfy the public Body DTO. That is a protocol/source incompatibility and the detail read must fail unavailable;
- never coerce, truncate, strip controls, replace invalid handles, or emit generic JSON to make canonical content fit the public DTO.

This isolates body incompatibility to the explicitly selected detail and preserves a useful metadata list.

### Generated artifacts and validators

Regenerate `packages/contracts/openapi/admin-v1.yaml` and `apps/admin/src/api/generated/admin-v1.ts`. The resulting schema must show:

- `unavailable` in every generated memory consent/storage/count enum occurrence;
- `MemoryFilter.consent_health.maxItems: 5`;
- list `items` referencing only `OpaqueAdminMemoryView`;
- detail retaining the discriminated `MemoryView` union.

In `apps/admin/src/api/client.ts`, change only the memory `consent_health.maximumItems` from 4 to 5. Its existing canonical encoder is already correct: it sorts query keys and list values, emits each list item as a repeated parameter, omits null/undefined, and treats the cursor as opaque.

In `apps/admin/src/api/owner-console-client.ts`, do not add `unavailable` to the shared `storageImpactBands` or `countImpactBands`. Those sets also validate approval DTOs, whose enums do not include `unavailable`. Split them:

```ts
const approvalStorageImpactBands = new Set(["high", "low", "moderate", "none"]);
const approvalCountImpactBands = new Set(["few", "many", "none", "single"]);
const memoryStorageImpactBands = new Set([
  "high", "low", "moderate", "none", "unavailable",
]);
const memoryCountImpactBands = new Set([
  "few", "many", "none", "single", "unavailable",
]);
const memoryConsentStates = new Set([
  "blocked", "current", "review_due", "stale", "unavailable",
]);
```

Memory runtime validation must match the generated/Pydantic contract rather than merely check `string`:

- exact `memh_v1_...`, participant/profile handle grammar and bounds;
- aware RFC 3339 timestamps and the lifecycle/consent ordering/null invariants above;
- `pending_lifecycle_actions` integer range 0..64;
- content text lengths, control-character exclusions, array sizes/uniqueness, integer ranges, discriminators, and `content.kind === view.kind`;
- exact object keys and opaque/body field separation;
- list validates opaque projection only; detail validates the union;
- response handle must equal the requested detail handle.

Fixture handles such as `memory_opaque_test` must be replaced with valid `memh_v1_...` values rather than relaxing the validator.

## Client interfaces and transport

Derive types from generated OpenAPI, not duplicated hand-written enums:

```ts
type MemoryFilterQuery = NonNullable<
  paths["/api/v1/memories"]["get"]["parameters"]["query"]
>;

type MemoryListPage = JsonGetResponse<"/api/v1/memories">;
type MemoryDetail = JsonGetResponse<"/api/v1/memories/{memory_id}">;

export type AdminApiClient = {
  // existing members
  memoryPage: (query?: MemoryFilterQuery) => Promise<MemoryListPage>;
  memoryDetail: (memoryHandle: string) => Promise<MemoryDetail>;
};
```

Wrapper behavior:

```ts
memoryPage(query) -> client.read(
  "/api/v1/memories",
  query with no undefined/null entries, or no options when empty,
)

memoryDetail(handle) -> client.read(
  "/api/v1/memories/{memory_id}",
  {path: {memory_id: handle}},
)
```

Both methods capture the concrete authenticated client and session revision, validate the response, then reject if the client/session changed while awaiting the response. `memoryDetail` additionally rejects a mismatched response handle. Use the existing `backupPage` implementation as the concurrency pattern, not as a reason to share its cursor grammar.

Filter/cursor rules:

- omit `profile_id` for the signed-in owner's default scope; send an explicit UUID for another adult;
- arrays use repeated query parameters, never comma-separated strings;
- preserve all normalized non-cursor filters and `limit` when requesting `next_cursor`;
- cursor is returned by Core and replayed unchanged; the UI never parses or edits it;
- changing person or any filter clears selected detail, page history, and cursor before loading page one;
- keep a bounded stack of previous request queries (the backup controller's 32-page cap is sufficient) so Previous replays the prior exact query without decoding a cursor;
- `next_cursor=null` disables Next;
- a failed/late next-page or detail response must not replace the current page after route, filter, session revision, or client changes.

The existing exact route parsing in `apps/core/src/tuntun_core/api/owner_reads.py` and `apps/core/src/tuntun_core/api/routes/owner_reads.py` remains the server boundary: unknown keys, duplicate singleton parameters, duplicate enum values, comma-packed arrays, malformed timestamps/UUID/cursors, and inverted creation windows fail closed.

Keep paging/detail orchestration in a focused `apps/admin/src/memory-browser.tsx`, parallel to the existing `backup-paging.tsx`, with this state boundary:

```ts
type MemoryBrowserState = {
  filters: Omit<MemoryFilterQuery, "cursor">;
  page: MemoryListPage | null;
  currentQuery: MemoryFilterQuery;
  previousQueries: MemoryFilterQuery[];
  pageStatus: "loading" | "ready" | "unavailable";
  selectedHandle: string | null;
  detail: MemoryDetail | null;
  detailStatus: "idle" | "loading" | "ready" | "unavailable";
};
```

The controller, not `MemoryView`, owns request generations, session subscription, 32-entry previous-query history, retries, and reset rules. `MemoryView` remains a presentational renderer receiving this state and callbacks. Do not reuse `BackupPagingController` directly: memory navigation must preserve a complete filter query and has an independent detail request lifecycle.

## Minimal owner-console UI

Use the current `owner-page`, `management-stack`, `management-card`, `detail-grid`, `form-strip`, `toolbar-row`, state-pill, button, and unavailable-state styles. This is integration work, not a redesign. Extend the existing form control rule to `select` if necessary; add no dependency.

### Page loading and person scope

Change `routeManagementResourceKeys.memory` from `['memories']` to `['profiles']`. Memory pages must be loaded through `memoryPage`, because the generic management loader cannot express query/cursor state. Reuse the already-loaded active `ProfileListView` as the person selector source:

- first option: the active owner profile from the server-provided list, labeled by its `display_label`; selecting it represents the default scope and omits `profile_id`;
- further enabled options: active `adult` profiles, labeled only by their server-provided `display_label` and sent by explicit `profile_id`;
- K2/N1 profiles remain visible as disabled options with a localized “Child memory unavailable until exact guardian approval bindings are supported” explanation. Do not issue a memory request for them in this slice;
- inactive/revoked profiles are not offered by the bounded active-profile list.

This produces a useful person-scoped adult/owner experience without implying that child authority is complete. Once the writer/schema projection stores and rechecks the exact child bindings, the disabled state can be removed under its own oracle tests.

### Filters and pagination

The first UI slice should expose these closed filters:

- kind: All plus the seven generated kinds;
- lifecycle: All plus `active`, `expired`, and `pending_delete`; keep `suspended` in the transport contract but do not offer a UI filter until the source can emit it;
- sensitivity: All plus `low`, `personal`, `high`;
- consent: All plus `current`, `review_due`, `stale`, `blocked`, `unavailable`.

Each non-All choice is sent as a one-element generated array. The transport supports the full API shape, including multiple array values and the four date predicates, even though the minimal UI does not expose multi-select or date controls. This avoids inventing date semantics and still proves every query field at the client boundary.

Show Previous and Next buttons plus a page number derived from local history only. Do not show or log cursors. Keep the existing cards for list metadata, but replace the unconditional “Body hidden” row with a neutral localized “View details” button. The opaque list does not know whether detail will be authorized.

### Detail

Clicking View details calls `memoryDetail(memory_handle)`; do not prefetch on page load or hover. Render the result in the same page below or beside the selected card using existing card/detail styles:

- `opaque_admin`: show its safe metadata and the localized body-hidden explanation;
- `authorized_body`: show audience and exact sensitivity, then an explicit renderer for each of the seven content discriminators;
- never use `JSON.stringify`, a generic object table, raw source/provenance, body length, commitment, or hidden-value counts;
- failed detail leaves the list intact and renders a localized unavailable state for the selection;
- selection clears on person/filter/page/session/client change.

Lifecycle mutation buttons remain outside this read-only slice. Existing controls may remain where capabilities already expose them, but adding list/detail must neither broaden mutation capability nor infer fresh authority from a successful read.

### Truthful labels

Add paired English and Hindi keys and keep the exact-key parity test:

| Fact | UI text/behavior |
|---|---|
| `review_at=null` | `Unavailable`; not “Not scheduled” |
| `expires_at=null` | `Does not expire`; this is the exact stored null fact |
| `consent=current`, `next_review_at=null` | `Current` and next review `Does not expire` |
| consent/storage/count enum `unavailable` | localized `Unavailable`; never `None`, `Low`, `Single`, or `Blocked` |
| list row | `View details`; never unconditional `Body hidden` |
| opaque detail | `Body hidden — subject access required` |
| disabled K2/N1 option | exact-child-authority support explanation, not an empty list |

Use separate formatters for optional review and expiry; the current shared `formatOptionalTimestamp()` is semantically wrong for at least one of them.

## Production source boundary

Wire a real adult/owner memory reader and list reader into `build_owner_read_ports()` using the existing `ActionMemoryRuntime`/UoW/auth dependencies. Do not reach through private service fields.

Within one read-only UoW, the source must authenticate the exact owner context; resolve an active target in the same household; select metadata before any body; derive lifecycle only from stored/proposal facts; produce unavailable summary enums as defined above; mint session/purpose/filter-bound handles and cursors; and, only on detail after repeated authorization, load/decode body content.

The bounded source supports active owner/adult targets. Any request that resolves to K2/N1 must fail closed with source unavailable until all of the following are persisted and atomically rechecked for the exact memory row/version:

- subject and audience;
- durable-child consent receipt identity and consent generation;
- current primary guardian identity and guardian generation;
- exact child-memory proposal approval/decision identity, approved memory version/content commitment, and child-safe approval generation where applicable.

The accepted semantics cannot be reconstructed from current profile guardian fields plus a current general consent lookup. Generic audience authorization is not a substitute for historical row-bound approval. No UI or source default may fabricate these facts.

## Exact change inventory

### Contract and generated files

- `apps/core/src/tuntun_core/api/identity_memory_dtos.py`
- `apps/core/src/tuntun_core/api/owner_reads.py`
- `packages/contracts/openapi/admin-v1.yaml` (generated)
- `apps/admin/src/api/generated/admin-v1.ts` (generated)
- `apps/admin/src/api/client.ts`

### Production source/composition

- `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`
- `apps/core/src/tuntun_core/bootstrap/owner_mutations.py`
- a new focused SQLCipher owner-memory projection/token module under `apps/core/src/tuntun_core/adapters/sqlcipher/`, rather than adding body projection to the route
- migration/writer/projection files required for exact child row bindings are a prerequisite follow-on; child support must not be silently folded into the adult/owner reader

### Admin integration

- `apps/admin/src/api/owner-console-client.ts`
- `apps/admin/src/app.tsx`
- new `apps/admin/src/memory-browser.tsx`
- `apps/admin/src/i18n.ts`
- `apps/admin/src/styles/global.css` only for matching existing `select` styling if needed

### Tests

- `tests/contract/test_owner_api_identity_memory_dtos.py`
- `tests/contract/test_owner_api_openapi.py`
- `tests/integration/api/test_owner_app_composition.py`
- `tests/unit/api/test_owner_read_composition.py`
- new `tests/unit/adapters/sqlcipher/test_owner_memory_tokens.py`
- new `tests/integration/storage/test_owner_memory_views.py`
- new `tests/integration/api/test_owner_memory_reads.py`
- `apps/admin/src/api/owner-console-client.test.ts`
- new `apps/admin/src/memory-browser.test.tsx`
- `tests/unit/admin/client.test.ts`
- `tests/unit/admin/client-types.ts`
- `tests/unit/admin/owner-console-client-types.ts`
- `apps/admin/src/app.test.tsx`
- `apps/admin/src/i18n.test.ts`
- `tests/e2e/memory.spec.ts` is affected, but its browser run is intentionally outside the no-browser verification gate for this task

## Closed test matrix

| Boundary | Required cases | Closed outcome |
|---|---|---|
| DTO enums | every old value plus `unavailable`; unknown values rejected | response vocabulary is exact |
| consent invariant | current/date, current/null accepted; review_due/stale require valid date; blocked/unavailable require null; date before creation rejected | non-expiring current is representable without weakening other states |
| lifecycle invariant | nullable review accepted; expired requires expiry; review/expiry ordering; pending-delete consistency | no inferred dates or contradictory state |
| list contract | zero/one/100 opaque items accepted; body item and 101 items rejected | no list body prefetch |
| OpenAPI generation | enum occurrences, consent `maxItems=5`, opaque-only list, union detail, generated TS drift | published schema matches DTO |
| query encoder | all fields, sorted repeated arrays including consent `unavailable`, explicit profile, limit, opaque cursor; comma-packed/duplicate/invalid values rejected server-side | one canonical transport |
| wrapper list | empty query, full query, next-cursor query preserves filters; malformed response; late response after session/client change | safe paged method |
| wrapper detail | valid opaque and body; malformed/mismatched handle; invalid discriminator/content/timestamp/invariants; late response | exact reveal boundary |
| validator enum split | memory unavailable bands accepted; same values rejected in approval response | no collateral approval widening |
| source adult/owner | default owner, explicit adult, household mismatch, inactive/revoked/guest, every audience/body matrix case | bounded useful scope |
| source child prerequisite | K2/N1 with no row bindings, stale guardian, mismatched consent/approval/version/generation | no projection, not an unavailable-summary row |
| source failures | corrupt enum/timestamp/receipt/HMAC; proposal count >64; storage/count query failure | whole read unavailable; no defaults/clamps |
| token/cursor | tamper, wrong household/session/generation/purpose/profile/filter/limit/order, stale row version; stable two-page ordering with equal timestamps | no replay or hidden-value oracle |
| body compatibility | list succeeds without decoding incompatible canonical body; selected authorized detail fails unavailable; opaque detail never selects body | no coercion or false authorization denial |
| page UI | profile dependency, owner default, adult switch, disabled child explanation, empty/error/loading, filter reset | truthful person scope |
| pagination UI | next/previous, terminal page, failure retains current page, filter/session/client/route stale responses ignored | deterministic navigation |
| detail UI | explicit reveal, no prefetch, opaque explanation, seven typed bodies, failure retains list, reset on scope change | privacy-preserving detail |
| display facts | review null=Unavailable; expiry null=Does not expire; current consent null review=Does not expire; all unavailable labels localized | missing facts are not fabricated |
| i18n/accessibility | EN/HI exact keys; select labels; button accessible names; focus; status/error announcements; narrow viewport unit rendering | existing console baseline retained |
| leak regression | no body/source/provenance/commitment/length/exact sensitivity/audience in list DOM or list network response | opaque contract preserved |

## Safe generation and verification commands

These commands do not start a browser, listener, or application server. They are commands for the eventual implementation; none were run during this audit.

```sh
uv run python scripts/generate_openapi.py
pnpm --filter @tuntun/admin generate:openapi

.venv/bin/pytest -q \
  tests/contract/test_owner_api_identity_memory_dtos.py \
  tests/contract/test_owner_api_openapi.py \
  tests/integration/api/test_owner_app_composition.py \
  tests/unit/api/test_owner_read_composition.py \
  tests/unit/adapters/sqlcipher/test_owner_memory_tokens.py \
  tests/integration/storage/test_owner_memory_views.py \
  tests/integration/api/test_owner_memory_reads.py \
  --tb=short

pnpm --filter @tuntun/admin exec vitest run \
  apps/admin/src/api/owner-console-client.test.ts \
  apps/admin/src/memory-browser.test.tsx \
  tests/unit/admin/client.test.ts \
  apps/admin/src/app.test.tsx \
  apps/admin/src/i18n.test.ts

pnpm --filter @tuntun/admin typecheck
pnpm --filter @tuntun/admin lint
pnpm --filter @tuntun/admin build
uv run python scripts/verify_private_data.py apps/admin/dist
```

After generation, review the diff rather than assuming generation success proves semantic correctness:

```sh
git diff -- packages/contracts/openapi/admin-v1.yaml apps/admin/src/api/generated/admin-v1.ts
```

`scripts/generate_openapi_client.sh` is also safe after the YAML has been regenerated; it regenerates the TypeScript client and checks its diff, but it does not generate the YAML itself. Do not run `tests/e2e/memory.spec.ts` in this no-browser gate; update it to valid handles and the list-to-detail mocks, then run it only in the repository's normal browser-enabled verification stage.

## Completion boundary

The adult/owner read-only list/detail slice is complete only when production composition no longer uses the unavailable ports for these reads, the list is opaque and cursor-driven, explicit detail is validated and reveal-on-demand, null/unavailable facts render distinctly, and the closed matrix above passes. Child rows remain deliberately unsupported until exact row-bound child authority is persisted and verified; presenting them before that prerequisite would be a privacy contract violation, not a partial UI feature.
