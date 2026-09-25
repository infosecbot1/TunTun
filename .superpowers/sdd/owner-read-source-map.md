# Owner read source map

Latest status override (2026-09-20): the bounded internal #8/#9/#11/#14 slice is
now connected and accepted; read owner-reads-checkpoint.md. Root510 tests and all
task/final reviews pass.15 sources remain unavailable; inactive/revoked visibility
and child365-day schedule compatibility remain open, so fullGroup1 is not complete.
The child-trial SQL-purpose persistence prerequisite was also accepted earlier.
Descriptions below are source-discovery history, not instructions to redo those
accepted implementations or a current claim that only passkeys are implemented.

2026-09-20. Bounded, read-only source mapping for the nineteen callables in
`apps/core/src/tuntun_core/api/owner_reads.py`. This report does not design the
installed listener or a new public API. No runtime, provider, Keychain, hardware,
network, real-database, or dependency operation was used.

## Decision summary

Only the passkey reader already has the exact authorized DTO projection. The
remaining eighteen ports are not safely satisfied by returning successful empty
views. Some have strong SQL/runtime sources, but still need a private owner-read
projection that binds the current household/session, maps exact DTO semantics,
and (where applicable) revalidates authority before decryption.

The most useful first implementation slice is passkeys plus household-scoped
profile/profile-list/enrollment metadata. A second slice can add verified budget,
backup, and audit projections. Memory, approvals, privacy, provider status,
search/status, and the aggregate views should remain unavailable until the
specific authority or semantic gaps below are resolved.

Status meanings:

- **Ready**: an existing callable already returns the exact route DTO under current authority.
- **Projectable**: authoritative source data exists, but a private DTO/scoping adapter is missing.
- **Blocked**: a required authority, stable handle, snapshot, or product-policy definition is absent.

## Nineteen-port map

| # | `OwnerReadPorts` callable signature | Existing concrete source / projection | Readiness and exact gap |
|---:|---|---|---|
| 1 | `overview_reader(context) -> OverviewView` | `subjects`, `consent_receipts`, `action_proposals`, `memory_proposals`, and prepared/action-result tables are possible SQL inputs; no existing service projects this aggregate. | **Blocked.** `profile_count` is straightforward, but “consent health” and “pending operation” have no authoritative inclusion/state policy. Do not count an arbitrary subset or return zero. |
| 2 | `provider_list_reader(context) -> ProviderListView` | `ProviderReviewStore.require_current(...)` / `SqlcipherCurrentProviderReviews.require_current(...)`; `PriceCatalog.prices` and `.fx`; `ProviderDefaultsDocumentV1`; Qwen activation/runtime gates in `CoreContainer`. No `ProviderListView` projector exists. | **Blocked.** `require_current` only proves a current OpenAI route; it does not distinguish missing/stale/drifted/rejected, expose `reviewed_at`, or define provider-level `enabled`/availability. Qwen is explicitly uncommissioned by the DTO. A raw-settings projection and one canonical gate-state policy are required. |
| 3 | `budget_reader(context) -> BudgetView` | `OperationalViews.usage.view(UsageQuery(...))` returns verified SQL-backed totals, limits, month, status, and generated time via `SqlProviderUsageLedger`; `PriceCatalog` and provider-review storage carry gate evidence. | **Projectable after provider-gate projection.** Usage totals map directly (`actual` -> spent, reserved, projected). `BudgetView` additionally requires exact provider-review/pricing states and a truthful `updated_at`; these are not exposed by `UsageView`. A degraded usage view must map to `state="unavailable"`, never to zero spend with an OK state. |
| 4 | `reachy_reader(context) -> ReachyView` | `ProductionContainer.reachy_transport_supervisor` (`ready`, `require_ready()`), the accepted immutable `CurrentReachySessionChannel.snapshot()/revalidate()` authority in `adapters/reachy/current_session.py`, privacy authority state, and `REACHY_GESTURE_TEST_REGISTRY`. `OperationalViews.health` also probes the edge dependencies. | **Projectable; session-snapshot prerequisite is complete.** Component presence can distinguish not-configured, and the accepted identity-only snapshot can be revalidated after awaits. The remaining owner-read gap is the canonical mapping across transport/session/privacy states and a truthful `updated_at` source; health alone cannot distinguish authenticated-session absence from transport degradation. |
| 5 | `offline_capability_reader(context) -> OfflineCapabilityView` | `_default_offline_model_registry()`, `ModelRegistry`, `LocalAsrRecognizer`, and `OFFLINE_PROMPT_TEST_REGISTRY`; privacy authority can block use. | **Blocked.** The production container does not retain a verified offline-ASR availability snapshot, and `OperationalViews` deliberately wires the wake/model probe as degraded because wake readiness is absent. Loading a manifest is not proof that model files/runtime are usable. Do not report ready from the static prompt registry. |
| 6 | `privacy_reader(context) -> PrivacyView` | `PrivacyAuthorityStore.state_snapshot()`, `PrivacyPostResponseWorker.health_snapshot()`, the durable privacy job/effect repository, `PrivacyFinishRegistry.query(receipt_id)`, and activation receipts from `PrivacySupervisor`. | **Blocked.** There is no “current activation”/latest receipt lookup and no existing projection of the complete canonical effect registry with request/ack/physical-verification timestamps. Authority closed plus worker healthy is insufficient to fabricate `privacy_effects`. |
| 7 | `access_config_reader(context) -> AccessConfigView` | Installed owner composition is constrained to `OwnerApiBoundaryConfig.access_mode == "loopback"`; the authenticated principal is also loopback-only. | **Blocked on timestamp/config authority, not mode.** Loopback is authoritative, and LAN HTTPS is intentionally unavailable, but no persisted access-config version or `updated_at` source exists. `context.principal.authenticated_at` is a session time, not a configuration update time. |
| 8 | `passkey_list_reader(context) -> PasskeyListView` | `ProductionOwnerPasskeyAuthService.passkeys(context)` revalidates the principal in the same UoW, calls `webauthn_credentials.list_active_for_subject_in_uow(...)`, and returns exact `PasskeyListView`/`PasskeyView` DTOs. It is exposed as `OwnerAuthPorts.credentials`. | **Ready.** Delegate to the exact `ProductionOwnerPasskeyAuthService` instance already used for owner sessions/credentials; do not create a second authority service. |
| 9 | `profile_reader(context, profile_id) -> ProfileView` | `SqlProfileRepository.get_scoped(household_id, profile_id)` returns the durable `Profile`; `ProfileCrypto.open_display_label(...)` is the established label projection. `ProfileLifecycleActionMapper.map_in_uow(...)` demonstrates the required same-UoW authority, scoped load, validation, then decrypt sequence. | **Projectable.** Missing exact `ProfileView` mapper and consent-health policy. A first safe mapper may report `consent_health="unavailable"` if it has not evaluated the authoritative receipt set; it must not infer OK. Revoked/inactive records remain readable only if the intended owner-console policy says so. |
| 10 | `consent_list_reader(context, profile_id) -> ConsentListView` | `SqlConsentReceiptRepository.latest(profile_id, purpose)` and `ConsentService.require_current[_in_uow](...)` validate individual purposes/receipts. The DTO/OpenAPI item enum accepts all nine domain purposes, while the list is capped at eight. Current policy makes `web_search` adult-only and `child_durable_memory_v1` child-only, so no legitimate profile needs both; the release plan uses `private_beta_child_trial` for guardian-consented child trials. | **Blocked on projection/persistence policy, not a proven 9-vs-8 cardinality conflict.** A profile-class-specific applicable-purpose list can represent every accepted purpose while staying at eight items. There is no canonical display/applicability registry or state mapping, however, and the SQL `consent_receipts` check constraint still accepts only the original eight purposes, excluding `private_beta_child_trial`. The owner surface must not invent a global “choose eight” rule or claim the ninth is durable until that drift is resolved. |
| 11 | `enrollment_reader(context, enrollment_id) -> EnrollmentView` | `SqlEnrollmentRepository._select_enrollment(...)` already joins subject household/class and child reminder/template expiry; `_enrollment_from_row(...)` supplies every `EnrollmentView` field. Public method `require_for_update(...)` returns that domain projection. | **Projectable.** Add a read-only, household-scoped lookup; do not call the unscoped, mutation-named `require_for_update` directly from the owner API. Validate `session.household_id == context.principal.household_id` before DTO construction. |
| 12 | `memory_reader(context, memory_handle) -> MemoryView` | `ActionMemoryRuntime.memory_queries` is `LocalMemoryQueryService`; its `query(MemoryQuery, MemoryReadContext)` is the public body-read boundary and evaluates actor/target/audience/child consent before returning bodies. `default_memory_lifecycle(...)` defines retention timing by kind. | **Blocked.** The route has an opaque handle, but no authenticated handle codec/resolver exists. `MemoryRecord` omits stored `created_at`/`updated_at`; filters/lifecycle fields require more metadata. Most importantly, a general owner session is not private-body authority: owner-not-subject must receive only an opaque admin projection, and subject/current-guardian/stored-audience authorization must occur before `content_json` is decoded. |
| 13 | `backup_list_reader(context) -> BackupListView` | `SqlManagedBackupCatalog.list_backups()` / `BackupService.list()` return durable `ManagedBackup` values with lifecycle, integrity, timestamps, confirmation label, and manifest evidence. | **Projectable after scoping/handle policy.** Current `list_backups()` is not household-scoped even though rows contain `household_id`; it must not be used directly. No stable `backh_v1_...` codec, page cursor, size-band/chunk-band mapper, or expiry policy exists. Manifest parsing can supply size/chunk evidence only after the household filter. |
| 14 | `profile_list_reader(context, filters) -> ProfileListView` | `subjects` is the authoritative table and `ProfileCrypto.open_display_label(...)` is the label projector. Existing repository methods only get one profile or list children due for reenrollment. | **Projectable.** Add a bounded household-scoped SQL query with exact class/active filters and a signed/opaque stable cursor; decrypt labels only after current-owner authority and row scope are established. Consent-health remains unavailable until #10 policy is settled. |
| 15 | `memory_list_reader(context, filters) -> MemoryListView` | `LocalMemoryQueryService.query(...)` can return authorized body-bearing records for one target profile; SQL memory storage contains lifecycle metadata not exposed by `MemoryRecord`. | **Blocked.** `MemoryFilter.profile_id` is optional and contains lifecycle/consent/time filters unsupported by `MemoryQuery`; owner-wide opaque administration and subject-authorized body views need different pre-decryption paths. No opaque handle/cursor codec or storage/count/consent-health projector exists. |
| 16 | `approval_list_reader(context, filters) -> ApprovalListView` | Durable candidates live in `action_proposals` and `memory_proposals`; `SqlActionProposalRepository` only supports idempotency lookup/lock, and drafts are encrypted. | **Blocked.** No bounded list reader, unified lifecycle mapper, risk/sensitivity/storage/count impact policy, safe summary, or approval handle exists. Filtering and owner-visible administrative fields must be selected before decrypting any proposal; memory-proposal bodies may not be opened merely because the caller is owner. |
| 17 | `owner_search_reader(context, filters) -> OwnerSearchView` | No owner-console search index or projection exists. Potential records are route metadata, household profiles, and devices, but there is no authorized unified service. | **Blocked.** Define the searchable record registry, result IDs, label/description minimization, and per-kind authority before implementation. Do not reinterpret the controlled web-search workflow as owner-console search. |
| 18 | `search_status_reader(context) -> SearchStatusV1` | Turn-scoped `WebModePolicy.decide(...)`, capability probes, controlled-search receipts, budget evidence, and citation registries hold pieces. `ProductionContainer.controlled_search` exposes workflow and citation inspection only. | **Blocked.** No fresh, content-minimal status snapshot combines current mode, health, review age/version, pricing/tool versions, latest receipt/citation state, costs, and validity. Running a turn policy to answer a status read would mutate/reserve budget and is not authorized. |
| 19 | `audit_list_reader(context, filters) -> AuditListView` | `OperationalViews.audit_retention.view(...)` uses `SqlAuditRetentionReader.list_records(...)` plus `AuditVerifier`; storage has receipt UUID, ordinal, public hash, canonical body, and occurrence time. | **Projectable.** The safe retention view proves chain health and bounds rows, but drops receipt UUID/public hash and uses retention classes rather than owner categories. Add a verified SQL projection with an explicit action-code -> category registry, outcome normalization (`allow` is not DTO `allowed`), opaque `audh_v1_...`/cursor codecs, and exact time/category/outcome filtering. Never return rows when chain verification fails. |

## Recommended implementation groups

### Group 1: credential and scoped identity metadata

Implement #8, #9, #11, and #14 first. This group can be completed without a
new public contract:

- Delegate #8 to the existing `OwnerAuthPorts.credentials` object after requiring
  it to be the same `ProductionOwnerPasskeyAuthService` used by the owner session.
- Add a private SQL owner-read adapter for household-scoped profile detail/list and
  enrollment detail. Use the `ProfileLifecycleActionMapper` ordering as the model:
  current-owner check in the UoW, scope the row, validate exact domain shape, then
  decrypt the display label.
- Set profile consent health to `unavailable` until the consent exposure policy is
  resolved; that is a truthful field value, unlike an empty consent list or `ok`.

Do not include #10 or #1 in this group until the per-profile purpose/display matrix,
the child-trial persistence drift, and the pending-operation definition are settled.

### Group 2: verified lifecycle/evidence views

Implement #3, #13, and #19 as one evidence-oriented adapter after adding the
private projections described above:

- Budget starts from `OperationalViews.usage`, but must join a non-mutating
  provider-review/pricing status snapshot and fail to `unavailable` when either
  evidence source is not current.
- Backup reads must add `WHERE household_id = ?` before manifest-derived bands or
  handle projection.
- Audit reads must verify the chain first and project receipt ID/hash from the same
  snapshot; category/outcome registries must be closed sets.

This group should not silently absorb provider-list (#2): provider enablement and
review-state taxonomy are a separate unresolved policy decision.

### Group 3: authority-sensitive/runtime aggregates (hold)

Keep #1, #2, #4-#7, #10, #12, #15-#18 unavailable until their named gaps are
resolved. In particular, build the memory and approval projection policy before
any body/draft decryption, and build a read-only persisted search-status snapshot
rather than invoking turn execution. Reachy/offline/privacy/access need genuine
state timestamps/snapshots rather than `clock.now()` relabeled as `updated_at`.

## Exact implementation surfaces and tests

Preferred private implementation surface (no route/DTO changes):

- Create `apps/core/src/tuntun_core/adapters/sqlcipher/owner_read_views.py` for
  bounded, household-scoped SQL snapshots, opaque handle/cursor codecs, and the
  verified audit/backup projections. Keep SQL rows private; do not add methods to
  the public identity mutation repository protocols just to serve the console.
- Create `apps/core/src/tuntun_core/bootstrap/owner_read_views.py` for exact DTO
  projection and `OwnerReadPorts` construction from explicit existing sources:
  owner authority/auth ports, SQLCipher UoW, clock/keys, `OperationalViews`,
  runtime components, `PriceCatalog`, provider review source, provider defaults,
  and `ActionMemoryRuntime`.
- Modify `apps/core/src/tuntun_core/bootstrap/container.py` only at the composition
  boundary to retain/pass those explicit sources. Do not reach into private
  attributes of `BudgetGuard`, external action providers, or services after build.
- Leave `apps/core/src/tuntun_core/api/owner_reads.py` and its accepted exact-type,
  argument-binding, filter, and post-await revalidation checks unchanged.

Test surfaces:

- Add `tests/integration/storage/test_owner_read_views.py` with a migrated synthetic
  SQLCipher database: cross-household denial, authority drift, stable pagination,
  exact DTO types, corrupt-row failure, profile decrypt-after-authority ordering,
  backup household filtering, and audit-chain failure returning an exception (so
  the route becomes 503), not a successful empty page.
- Add `tests/integration/test_owner_read_runtime_composition.py` to assert exact
  source identity: passkeys share the installed owner-auth service; operational
  views/UoW/clock/keys are the production-held instances; all nineteen callables
  are present only when their real source is installed.
- Preserve `tests/integration/api/test_owner_app_composition.py` as the route/DTO
  contract baseline. Its `_Reads` object is a test double, not a production source.
- Reuse focused evidence tests when implementing Group 2:
  `tests/integration/test_operational_runtime_composition.py`,
  `tests/integration/data_lifecycle/test_backup_restore.py`, and the audit-retention
  tests around `SqlAuditRetentionReader`.
- Before any memory/approval work, extend
  `tests/integration/memory/test_sql_memory.py` with explicit assertions that an
  owner-not-subject path does not decode `content_json`, plus swapped-handle,
  stale-guardian, revoked-consent, and cross-household cases.

## Authority pitfalls and unresolved choices

1. Route-level post-await revalidation does not authorize pre-return decryption.
   Profile labels, memory bodies, and proposal drafts need source-side authority
   before decode, ideally in the same SQL snapshot/UoW.
2. A household-scoped product does not make an unscoped repository method safe.
   `SqlManagedBackupCatalog.list_backups()` and enrollment lookup must be wrapped
   or replaced with explicit household predicates.
3. Opaque handles/cursors need a stable authenticated codec and cross-route policy;
   string-prefixing raw UUIDs is not an acceptable implementation.
4. Define the profile-class-specific consent display/applicability matrix and whether
   `private_beta_child_trial` is owner-console-visible or release-ceremony-only; the
   accepted list cap can remain eight because web search and durable child memory are
   mutually exclusive by subject class. Separately reconcile the ninth purpose with
   the eight-purpose durable SQL constraint, and define exact consent-health inputs.
5. Define “pending operation” for `OverviewView` across prepared mutations, action
   proposals, memory proposals, external jobs, and one-time results.
6. Define whether inactive/revoked profiles remain owner-readable and pageable.
7. Define provider enablement/review-state taxonomy and access/runtime
   `updated_at` semantics. Until then, do not substitute observation time.
8. Decide whether audit visibility is process-wide by installed single-household
   authority or requires household tagging. Current audit receipts carry
   pseudonyms but no household column.

These choices are the minimum remaining decisions; none require changing the
nineteen public callable signatures.

## Follow-up corrections (2026-09-20)

Two statements above were narrowed after additional accepted/current evidence:

- The Reachy session-snapshot prerequisite is already accepted in
  `.superpowers/sdd/current-session-snapshot-checkpoint.md`; only the owner DTO
  state/timestamp projection remains open.
- The earlier wording that the product must select one global eight-purpose subset
  was too strong. All nine literals are accepted by `ConsentView`; the eight-item
  cap is compatible with a per-profile applicable subset. The unresolved issue is
  the explicit display policy plus the independent SQL persistence drift, documented
  in `.superpowers/sdd/owner-consent-surface-audit.md`.
