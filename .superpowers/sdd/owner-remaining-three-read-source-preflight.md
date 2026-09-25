# Remaining owner reads: source preflight

Date: 2026-09-22

## Scope and method

This is a read-only source inventory for the three owner read ports that remain bound to `owner_read_source_unavailable`: owner search, search status, and audit list. It records existing contracts, reusable authoritative sources, missing production seams, likely file locations, and decisions that the current source cannot answer. It is not an implementation or design specification and does not select new policy.

No Python module was imported, no SQL or test/runtime command was run, and no source, test, bootstrap, schema, generated artifact, Git state, network, credential, or live system was changed. The closure twelve remained frozen.

## Contract and composition inventory

`apps/core/src/tuntun_core/api/owner_reads.py` already declares the complete callable surface:

- `OwnerSearchReader(context, OwnerSearchFilter) -> OwnerSearchView`
- `SearchStatusReader(context) -> SearchStatusV1`
- `AuditListReader(context, AuditFilter) -> AuditListView`

`apps/core/src/tuntun_core/bootstrap/owner_read_views.py` currently binds all three to the same local `unavailable` coroutine. That coroutine raises `PermissionError("owner_read_source_unavailable")`. The builder already has the installed household UUID, SQLCipher UoW factory, clock, Task 1 identity key bundle, and the single production owner-passkey authority used by the accepted readers. No read-specific search or audit source bundle is passed today.

The API routes are already exposed:

- `GET /api/v1/search` and `GET /api/v1/audit` are registered in `apps/core/src/tuntun_core/api/routes/owner_reads.py` and preserve exact filter/result model checks plus terminal owner-context revalidation.
- `GET /api/v1/search/status` is registered in `apps/core/src/tuntun_core/api/routes/search.py` and preserves exact result checking plus terminal revalidation.
- `_COMPOSED_READ_PATHS` currently advertises all three routes, and capabilities report `owner_search_available=True`, even while production composition binds the three readers to `unavailable`. Owner-search capability advertising is therefore ahead of its production source.

The accepted owner-reader precedent is consistent across `owner_metadata_views.py`, `owner_memory_views.py`, `owner_consent_views.py`, `owner_provider_budget_views.py`, and the other installed readers: validate the exact owner context and household, revalidate current credential/session authority, take the authoritative snapshot within the appropriate bounded transaction/observation bracket, roll back, and never create a second authority or listener. The new readers can reuse that composition authority; they do not need another authentication policy.

## 1. Owner search

### Frozen public shape and current consumer

`OwnerSearchFilter` in `apps/core/src/tuntun_core/api/owner_admin_dtos.py` provides only a non-empty, control-free query of at most 64 characters and a limit of 1..20 (default 8). `OwnerSearchView` echoes the query and returns unique IDs, a `truncated` bit, and results with:

- a stable-looking result ID;
- kind `owner_record`, `device`, or `route`;
- a display label and optional description;
- one closed console route ID.

The DTO does not define a corpus, match normalization, ranking, ordering, visibility rule, result-ID derivation, or truncation rule.

`apps/admin/src/app.tsx` only calls the server when the capability advertises `/api/v1/search`; it passes limit 8, renders the returned label/description, and navigates only to the returned `target_route`. The browser does not search local management payloads or invent a target. The profile and camera rows in contract/frontend tests are synthetic shape examples, not a production corpus definition.

### Concrete reusable sources

- Profiles: `apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py` already supplies household-scoped profile snapshots. `SqlOwnerMetadataReader` in `owner_metadata_views.py` supplies the accepted visibility rule and decrypts exact stored display labels with `ProfileCrypto`. This is a real owner-record source, but the reader itself is paged and independently authorizes; a search projection should not treat a call through that public reader as an atomic cross-corpus snapshot.
- Devices: the `devices` table in `apps/core/src/tuntun_core/adapters/sqlcipher/foundation_0001.py` is household-scoped and has UUID, kind, pairing/revocation state, and key/certificate metadata. It has no owner-facing display-label column. `OwnerReachyAccessReader` projects current Reachy operational state but is not a device inventory and does not supply device labels.
- Routes: `OwnerConsoleRouteId` is a closed backend literal in `owner_admin_dtos.py`; the frontend route catalog and localized labels live in `apps/admin/src/app.tsx` and its message catalog. There is no backend route-result catalog, and `OwnerRequestContext` carries no locale.
- Opaque/stable cursor and crypto precedent exists in `apps/core/src/tuntun_core/adapters/sqlcipher/owner_profile_cursor.py`, but owner search has no cursor in its contract. Its purpose-separated key/AAD pattern is reusable precedent, not a reusable owner-search codec.

### Missing production contract/integration

- No production owner-search adapter, source bundle, corpus interface, or bootstrap binding exists.
- There is no authoritative owner-facing device-label source for `kind="device"`.
- There is no server-owned route label/description catalog or locale input.
- There is no shared snapshot contract for searching profiles, devices, and static routes under one owner-authority bracket.
- Capability composition presently claims owner search is available even though the bound reader always fails.

### Genuine product decisions still open

These are not helper-level choices; changing them changes what private state the owner can discover or how results behave:

1. Which records are in the Phase 1 corpus. The kind enum allows owner records, devices, and routes, but does not say whether all profiles, memories, approvals, backups, credentials, operational devices, or only a smaller metadata subset are searchable. The accepted critical-path note explicitly calls the search corpus/result lifecycle unspecified.
2. Visibility of inactive/revoked records. The accepted profile list hides inactive/revoked subjects, but the search contract does not say whether administrative search should mirror that rule or deliberately surface tombstones.
3. Match and ranking semantics, including Unicode/case normalization, prefix versus substring behavior, tie order, deduplication, and the exact meaning of `truncated`.
4. What constitutes a stable result ID and whether a route hit represents a static screen, a record-backed target, or both.
5. How route and device display text is sourced. Server-returned English constants, localized request context, or a durable owner label are materially different product surfaces; none is present today.

### Likely owned paths if decisions are supplied

- New adapter: `apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py`
- Possible explicit source/catalog bundle: `apps/core/src/tuntun_core/bootstrap/owner_search_sources.py`
- Binding: `apps/core/src/tuntun_core/bootstrap/owner_read_views.py` and its caller in `apps/core/src/tuntun_core/bootstrap/container.py`
- Focused evidence: `tests/integration/storage/test_owner_search_views.py` plus the existing `tests/integration/api/test_owner_app_composition.py`

The public DTO and route files do not presently require expansion merely to bind a reader; a corpus or locale decision could change that conclusion.

## 2. Search status

### Frozen public shape and current consumer

`SearchStatusV1` in `packages/contracts/src/tuntun_contracts/search.py`, re-exported as the owner API subtype in `apps/core/src/tuntun_core/api/search_dtos.py`, combines:

- cloud state;
- mode/reason plus controlled/experimental availability and source/pass caps;
- health;
- provider-review version and age;
- pricing and search-tool versions;
- reserved and actual SGD micros;
- citation status and latest receipt ID;
- observed/valid-until freshness.

Its validator only requires a positive validity interval and forces `OFFLINE_ONLY` to pair with `no_web`. It does not define which search attempt/session/profile is represented or how source failures are prioritized.

`SearchBoundaryCard` in `apps/admin/src/app.tsx` renders this as one current boundary card. It shows cloud and web modes, caps, review/pricing/tool versions, costs, citation status, reason, and freshness; it separately labels experimental search absent/available. The accepted controlled-web plan requires this browser surface to remain content-minimal: no query, page body, raw excerpt, answer, URL, redirect token, provider body, or citation registry.

### Concrete reusable sources

- Current controlled-mode decision machinery: `apps/core/src/tuntun_core/services/search/mode_policy.py` checks cloud preflight, profile eligibility, explicit no-web input, web-search consent, current provider review, policy version, citation-presentation compliance, budget reservation, and then persists a one-pass/eight-source route authorization.
- Runtime provider review: `SqlcipherCurrentProviderReviews` and `ProviderReviewStore` in `services/providers/review.py` validate the stored OpenAI review against the runtime provider identity. The current owner provider/budget source bundle already carries runtime identities and the trusted `PriceCatalog`.
- Capability registration: `SearchAdapterRegistry` in `services/providers/search_capability_probe.py` retains an in-process, expiring registration only after the capability probe, provider review, citation review, identity, and adapter contract agree. Its public `registration` property contains provider/citation review versions and capability validity.
- Citation compliance: `CitationPresentationComplianceStore` is the current in-process authoritative review store, but it is empty by default unless an accepted record is composed.
- Route and cost evidence: issued `SearchRouteAuthorization` values are persisted under `search.route.authorization.*` in `runtime_settings`; they bind household, subject/session/turn, review/policy/pricing versions, one source/pass cap, reservation ID, and expiry. `SqlSearchRouteAuthorizations` only exposes exact-ID lifecycle operations, not an owner-status listing.
- Durable result evidence: `ControlledSearchReceiptStore` stores a content-minimized `SearchReceipt` under `search.receipt.<turn_id>`. The receipt has provider-review version, counts, budget settlement IDs, actual cost, decision code, and receipt ID, but no household field of its own. The store exposes exact-turn load, not latest-household listing; household binding is recoverable only through the corresponding route.
- Budget evidence: the budget reservation and cost ledger are authoritative for reserved/charged micros, and `SqlProviderUsageLedger` in `adapters/sqlcipher/operational_views.py` can project verified usage buckets including `web_search`. The current owner provider/budget view intentionally lists only STT/reasoning/TTS routes, so it is not already a web-search status view.
- Experimental search: there is no experimental-search module, feature schema, repository, or runtime registration in the current artifact. Under the accepted negative-reachability requirement, this artifact can truthfully source `experimental_available=False` and no experimental expiry; it cannot fabricate enabled state.

### Missing production contract/integration

- No object composes the sources above into one authoritative `SearchStatusV1` snapshot, and no search-status reader is bound in production.
- The production turn authority in `bootstrap/container.py` currently constructs `CloudPreflight(cloud_state="ONLINE_ALLOWED", reason_code="online_allowed", reasoning_route_allowed=True)` and `no_web_requested=False` after its authority checks. There is no persisted selectable profile/session no-web setting and no standalone source for the status endpoint's authoritative `OFFLINE_ONLY`/reason state.
- The in-process registry and citation store used by controlled search are local variables inside controlled-search composition; they are not exported to owner-read composition.
- There is no public latest-household search route/receipt query. Exact-turn loaders cannot answer `latest_receipt_id` without selecting what “latest” means and proving the household binding.
- No current source defines `search_tool_version` as distinct from capability request/response contract versions, search policy version, or implementation/release version.
- No current source defines the status endpoint's `citation_status` lifecycle. A durable receipt can prove a terminal cited/no-source result, while `not_started`, `partial`, and rejected in-flight state require another authoritative lifecycle source.
- No current source defines the status freshness TTL or a coherent cross-source observation bracket. Individually reading SQL, runtime identity, an in-process registry, privacy/cloud state, and the clock can otherwise publish a mixed-generation card.

### Genuine product decisions still open

1. Status subject and lifecycle: current owner profile/session capability, current conversation turn, most recent household search, or aggregate household search health. The DTO and route have no target identifier, and each interpretation changes cost, receipt, citation, mode, and reason semantics.
2. Failure/reason precedence when privacy/cloud state, provider review, capability probe, citation review, pricing/budget, and the latest attempt disagree.
3. The exact definitions of `health`, `search_tool_version`, `citation_status`, and the positive validity interval.
4. Whether reserved/actual cost is for the selected attempt, the current owner session, or a bounded aggregate. Existing ledgers support several values but the contract does not select one.
5. How an explicit adult `no_web` preference is stored/scoped and reconciled with the accepted statement that `OFFLINE_ONLY` is read-only safety state. Current production hard-codes `no_web_requested=False` and online preflight.

### Likely owned paths if decisions are supplied

- New adapter/projection: `apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_status_views.py`
- New composition-only source bundle exposing the exact existing registry/compliance/cloud-state inputs: `apps/core/src/tuntun_core/bootstrap/owner_search_status_sources.py`
- Controlled-search construction/binding handoff: `apps/core/src/tuntun_core/bootstrap/container.py`
- Owner-read binding: `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`
- Focused evidence: `tests/integration/storage/test_owner_search_status_views.py` and `tests/integration/api/test_owner_app_composition.py`; existing search privacy/contract tests remain the minimization boundary.

A durable “latest” index or a new no-web preference would be broader than merely binding the existing read port and should not be inferred from this preflight.

## 3. Audit list

### Frozen public shape and current consumer

`AuditFilter` and `AuditListView` in `apps/core/src/tuntun_core/api/lifecycle_dtos.py` provide category/outcome/time filters, a limit of 1..100, an opaque cursor, content-minimized event summaries, and a next cursor. Each item has an opaque `audh_v1_...` handle, occurrence time, closed category/outcome, reason code, integrity state, and public hash.

The API DTO does not expose actor pseudonym, correlation ID, payload commitment, HMAC/key ID, canonical body, or ordinal. The current Audit screen in `apps/admin/src/app.tsx` renders category, reason, outcome, time, integrity state, and a shortened public hash. It does not currently render filters or policy/prompt/model versions, although the accepted Phase 1 UI requirement calls for filters, chain verification/export, and reason/policy/prompt/model versions while forbidding prompt, transcript, and memory bodies. The current list DTO cannot carry those version fields.

### Concrete reusable sources

- Durable ledger: `audit_receipts` and `audit_segments` in `adapters/sqlcipher/foundation_0001.py` are the real append-only chain. Each receipt stores UUID, ordinal/link, public hash, HMAC key/version, canonical `AuditDraft`, and occurrence time.
- Contract parser: `AuditDraft` in `packages/contracts/src/tuntun_contracts/audit.py` supplies event ID, time, actor pseudonym, free-form action/outcome/reason, correlation ID, and payload commitment.
- Verification: `AuditVerifier` in `services/audit/verifier.py` validates the entire ordered receipt chain, canonical bodies, stored timestamps, HMAC keys, and sealed segments. The Task 1 key bundle already supplies the current audit-chain key to owner-read composition.
- Existing bounded read: `SqlAuditRetentionReader` in `adapters/sqlcipher/operational_views.py` already opens a rollback-only SQLCipher UoW, verifies the chain before returning rows, bounds scans, parses canonical drafts, and supports an ordinal cursor plus a resolved 180-day window. `AuditRetentionViewService` in `services/audit/retention_view.py` resolves that default window and reports chain health.
- Existing projection fields: `AuditRetentionRecord` already exposes ordinal/time/action/outcome/reason and some content-minimal operational metadata. Its retention-class mapping is not the owner API's category mapping, and its `policy_version`/`config_version` are fixed Phase 1 display values rather than values extracted from the signed draft.
- Configuration: `PrivacySettings.audit_default_view_days` and `DEFAULT_AUDIT_WINDOW_DAYS` are both currently 180, matching the accepted default-view requirement.
- Opaque cursor precedent: `owner_profile_cursor.py` demonstrates a household/session/filter-bound AEAD cursor. It cannot be used directly because its payload/AAD/purpose are profile-specific. No audit handle or cursor codec exists.

### Missing production contract/integration

- No owner-authorized audit-list adapter or bootstrap binding exists. The operational retention reader does not take an `OwnerRequestContext` and therefore cannot by itself satisfy the accepted same-authority/snapshot owner-read boundary.
- The ledger's `AuditDraft.action_code` and `outcome` are unrestricted strings. There is no authoritative mapping to the owner DTO's closed ten categories and six outcomes, and no defined disposition for an unknown historic/future value.
- There is no `audh_v1_...` handle codec and no filter/context-bound owner cursor codec.
- `AuditVerifier` returns whole-chain health, while `AuditEventSummaryView` asks for per-item `verified|gap|tampered|unavailable`. The existing retention reader returns no records on a failed chain; it does not identify a safe event page with individual states.
- `audit_receipts` has no household ID. The canonical draft carries a pseudonymous actor but no household ID. The current installed container supplies one household ID, but the database schema permits multiple households. An owner-list adapter cannot infer household lineage from the actor pseudonym.
- The accepted UI request for policy/prompt/model versions is not representable in `AuditEventSummaryView`, and `AuditDraft` does not carry those fields directly. The payload is only a commitment, so the list cannot reconstruct the versions from it.
- Current Audit UI calls the list without filters and has no pagination/filter controls. Verify/export mutations are separately advertised by UI capability and are outside this read-port binding.

### Genuine product decisions still open

1. Household lineage. Either the installed database has an explicit, enforced one-household ledger invariant sufficient for this route, or future receipts/list storage need a household binding. Present global chain health is not proof of historical household lineage, as the accepted critical-path note states.
2. A closed, versioned action-code/outcome-to-owner-category mapping and behavior for unmapped historic/future codes.
3. Per-item integrity semantics: fail the entire list on any chain fault, show only a verified prefix, or expose bounded fault/tamper rows. The current verifier and DTO support different shapes and source does not choose among them.
4. Page order and cursor meaning. The operational retention reader is ordinal-ascending; the owner DTO does not say whether the screen is oldest-first or newest-first.
5. Whether 180 days is an unparameterized default view only or also the maximum owner-selected interval. The operational query currently enforces it as a maximum; `AuditFilter` permits arbitrary caller-provided endpoints without declaring a maximum span.
6. Whether policy/prompt/model versions are added to the list DTO, supplied through another content-minimal view, or deferred. Current source cannot honestly display them from the committed payload alone.

### Likely owned paths if decisions are supplied

- New adapter: `apps/core/src/tuntun_core/adapters/sqlcipher/owner_audit_views.py`
- New purpose-separated handle/cursor codec: likely `apps/core/src/tuntun_core/adapters/sqlcipher/owner_audit_cursor.py` (or an equivalently narrow owner-audit codec)
- If operational verification is shared rather than privately imported, a public bounded projection seam in `apps/core/src/tuntun_core/services/audit/` or `adapters/sqlcipher/operational_views.py`
- Binding: `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`; `container.py` only if an additional verifier/source object must be passed
- Focused evidence: `tests/integration/storage/test_owner_audit_views.py` and `tests/integration/api/test_owner_app_composition.py`

## Cross-cutting readiness summary

| Read | Reusable authoritative state | Missing minimum production seam | Decision readiness |
|---|---|---|---|
| Owner search | Profile snapshots/crypto; household device rows; closed route IDs | Corpus projection, device/route labels, atomic authority/snapshot binding, capability truthfulness | Blocked on corpus/visibility/matching/label semantics |
| Search status | Mode policy, review/pricing/capability/citation sources, persisted routes, budget ledger, content-minimal receipts | One coherent status snapshot, exported source bundle, latest-household lifecycle query, cloud/no-web authority, freshness rules | Blocked on status scope and field semantics |
| Audit list | Append-only ledger, chain verifier, 180-day retention reader, audit keys | Owner-authorized projection, category/outcome mapping, opaque handle/cursor, household lineage, per-item integrity semantics | Blocked on lineage/mapping/integrity presentation |

All three have stable DTO and HTTP plumbing. None is a safe “wire the existing reader” task: owner search has no settled corpus, search status has no single authoritative lifecycle snapshot, and audit has no household/category/per-item-integrity projection contract. The next implementation release should therefore name the selected product decisions and exact source ownership rather than infer them inside an adapter.
