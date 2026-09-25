# Owner operational read next-work audit

Date: 2026-09-20  
Scope: `overview`, `provider_list`, `budget`, `reachy`, `offline_capability`, `privacy`, and `access_config` only.

## Recommendation

Do **not** bind any of the seven currently unavailable owner readers. No candidate has both a complete authoritative production source and accepted field-level projection semantics using only the dependencies already supplied to `build_owner_read_ports`. Keep all seven fail-closed as `owner_read_source_unavailable`.

`access_config` is the closest bounded candidate, but it is still not implementable honestly: the current request context and owner boundary prove only `access_mode="loopback"` and `lan_https=None`; there is no authoritative access-configuration `updated_at` or configuration generation. Authentication time, process start time, and `clock.now()` are not configuration-update times. `OwnerAppDependencies` also rejects every non-loopback composition, so no current runtime can truthfully exercise the other contract branch.

The highest-impact eventual cohesive slice is `provider_list` + `budget`, because real production price/review/usage authorities exist. It is **not** a current implementation slice: those authorities are not dependencies of the owner runtime, provider enabled/availability-state projection is undecided, and `BudgetView.updated_at` plus degraded-ledger totals have no accepted mapping. Root clarification: passing those existing production authorities into the owner runtime is ordinary integration within the user's small-design authority, not itself a new-package or major-design approval gate. The substantive blockers are the absent authoritative facts and unsettled projection semantics, not a frozen constructor signature.

## Candidate audit

| Reader | Concrete source fields that exist | Why it is not bindable now |
|---|---|---|
| `overview` | `clock.now()` could supply `generated_at`; SQL `subjects` and `action_proposals` contain candidate profile and pending-proposal facts. | No accepted definition says whether revoked/inactive subjects count in `profile_count`, which proposal/job classes count as a pending "operation", or how all consent purposes reduce to `ok`, `needs_attention`, or `unavailable`. The existing metadata projection deliberately emits `consent_health="unavailable"`; replacing the unavailable overview with guessed counts/default health would not be an exact production projection. |
| `provider_list` | `runtime_settings['provider.review.openai']` contains a canonical `ProviderReviewV1`; its row `updated_at`, `expires_at`, `source_sha256`, and `provider_hard_limit` can support review/hard-limit fields. `PriceCatalog` contains pricing/FX versions, intervals, and source digests. Provider defaults state Qwen disabled. | `build_owner_read_ports` receives neither runtime provider identity validation nor `PriceCatalog`/provider defaults/Qwen activation. `ProviderReviewStore.require_current` collapses missing, stale, drifted, identity mismatch, and malformed evidence to one denial, so it cannot populate the DTO's exact distinct states. No accepted source defines provider `enabled`, parent `availability`, per-route availability, or a rejected-review record. |
| `budget` | `OperationalViews.usage.view()` produces `generated_at`, `month_key`, exact integer actual/reserved/projected totals, and soft/hard caps from the SQL ledger. These map nominally to `spent_micros_sgd`, `reserved_micros_sgd`, `projected_micros_sgd`, and limits. | `OperationalViews` is not a dependency of the owner runtime. `BudgetView` additionally requires provider-review state, pricing state, and `updated_at`, none of which `UsageView` supplies. A degraded usage view intentionally returns empty buckets and zero totals; publishing those as actual spend would be false even with `state="unavailable"`. The exact hard-stop/warning mapping is valid only after authoritative provider/pricing gates are available. |
| `reachy` | Operational health can expose the `edge_daemon` component status/evidence time; `ReachyTransportSupervisorState` and `CurrentReachySessionChannel` have `require_ready`; `REACHY_GESTURE_TEST_REGISTRY` is an accepted static option registry. | The owner runtime receives none of the process-local Reachy authorities. Health readiness does not distinguish `not_configured`, `unavailable`, `degraded`, and `privacy_blocked`; it also cannot prove the DTO's privacy flag. The production runtime signal deliberately reports unknown activity. Mapping generic health statuses to `ReachyState` would be a new product decision. |
| `offline_capability` | The installed guest stack can construct a real `LocalAsrRecognizer`; the prompt catalog/version and `OFFLINE_PROMPT_TEST_REGISTRY` are exact static data. | Offline construction occurs when the guest application is installed and is not retained as an owner-readable readiness port. The owner runtime cannot prove activated English/Hindi model availability, decoder availability, or privacy-blocked state, and it has no authoritative `updated_at`. Static prompts alone do not establish capability readiness. |
| `privacy` | `PrivacyAuthorityStore.state_snapshot()` proves process-local open/closed generation; activation produces a `PrivacyActivationReceipt`; the worker exposes durable backlog/corruption/stall health. | The owner runtime receives none of these objects. `OperationalViews.runtime_status` is composed with `privacy_state="authority_unknown"`; worker health does not expose current acknowledgement state. Activation receipts are not a retained unified read model. Most importantly, there is no production source for the DTO's complete ordered seven-effect registry and its per-effect timestamps/controller/reason/message fields. |
| `access_config` | `OwnerRequestContext.principal.access_mode` and `OwnerApiBoundaryConfig.access_mode` exactly prove the active mode; current owner application composition proves loopback and therefore `lan_https=None`. | No authoritative `updated_at`/configuration generation exists. The context's `authenticated_at` is a session fact, not an access-config mutation time. `OwnerAppDependencies` allows loopback only, while the DTO also models LAN HTTPS. Returning `clock.now()` or auth time would fabricate a required field. |

## Authentication, UoW, and composition constraints

- The existing production owner source pattern is `SqlOwnerMetadataReader`: validate exact `OwnerRequestContext`, enforce the configured household, call the same `ProductionOwnerPasskeyAuthService.require_current_in_uow` inside the read transaction, read one snapshot, and roll back. Any future SQL reader must preserve that same-UoW authorization/snapshot boundary.
- The route layer rejects query/body authority for these GETs, requires an exact DTO type, and revalidates the owner session again after the reader returns and before publication. A new reader must not replace either revalidation.
- `build_owner_read_ports` currently receives only household ID, SQLCipher UoW factory, clock, identity keys, and the single shared owner-auth service. Process-local operational, Reachy, offline, privacy, provider-identity, catalog, and boundary-config authorities are absent.
- `OperationalViews` is genuinely composed in the production core container, but it is not connected to `OwnerProfileMutationRuntime` or `OwnerReadPorts`. Its runtime signal intentionally yields unknown microphone/camera/cloud activity and unknown privacy state; it must not be treated as a hidden ready owner projection.
- No production owner listener/server composition currently joins `CoreContainer.require_operational_views()` to `OwnerAppDependencies`; this audit does not authorize adding one.

## Missing accepted decisions / authoritative sources

1. An access-config record or immutable configured-at/version fact is required before `access_config` can be bound.
2. A provider projection specification must define enabled/availability/review-state distinctions and identify the validated runtime-identity/catalog/Qwen sources.
3. A budget projection must define `updated_at`, provider/pricing gate coupling, and behavior when the usage ledger degrades without misreporting zero spend.
4. Reachy and offline need explicit owner-readable capability snapshots with observation times and privacy coupling, not health-status inference.
5. Privacy needs one authoritative current snapshot covering authority, acknowledgements, and all seven independent effect records.
6. Overview needs accepted counting and consent-health reduction semantics before direct SQL counts are safe.

## Existing safe test surfaces (not run)

- `tests/unit/api/test_owner_read_composition.py`: exact shared authority, dependency capture, household mismatch, and fail-closed unavailable readers.
- `tests/integration/storage/test_owner_read_runtime.py`: real SQLCipher owner auth, same-UoW reads, rollback-only behavior, post-change authority rejection, and current unavailable-reader assertions.
- `tests/integration/api/test_owner_app_composition.py`: exact-context delegation, no body/query authority, exact result types, and post-read session revalidation.
- `tests/contract/test_owner_profile_consent_dtos.py`, `tests/contract/test_owner_admin_dtos.py`, and `tests/contract/test_owner_operational_dtos.py`: DTO field/state invariants.
- `tests/integration/test_operational_runtime_composition.py`, `tests/integration/test_usage_view.py`, `tests/integration/test_operational_sql_views.py`, and `tests/integration/test_health_status.py`: real operational composition, usage/ledger validation, and deliberate unknown/fail-closed runtime signals.

## Primary source paths

- `docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md`
- `docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md`
- `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`
- `apps/core/src/tuntun_core/bootstrap/owner_mutations.py`
- `apps/core/src/tuntun_core/bootstrap/operational_views.py`
- `apps/core/src/tuntun_core/bootstrap/container.py`
- `apps/core/src/tuntun_core/api/owner_reads.py`
- `apps/core/src/tuntun_core/api/routes/owner_reads.py`
- `apps/core/src/tuntun_core/api/owner_app.py`
- `apps/core/src/tuntun_core/api/profile_consent_dtos.py`
- `apps/core/src/tuntun_core/api/owner_admin_dtos.py`
- `apps/core/src/tuntun_core/api/operational_dtos.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/operational_views.py`
- `apps/core/src/tuntun_core/services/usage.py`
- `apps/core/src/tuntun_core/services/health.py`
- `apps/core/src/tuntun_core/services/runtime_status.py`
- `apps/core/src/tuntun_core/services/providers/review.py`
- `apps/core/src/tuntun_core/services/budget/catalog.py`
- `apps/core/src/tuntun_core/services/privacy/authority_store.py`
- `apps/core/src/tuntun_core/services/privacy/supervisor.py`
- `apps/core/src/tuntun_core/workers/privacy_post_response_worker.py`
- `apps/core/src/tuntun_core/adapters/reachy/session.py`
- `apps/core/src/tuntun_core/adapters/reachy/current_session.py`
- `apps/core/src/tuntun_core/offline/local_asr.py`
- `apps/core/src/tuntun_core/offline/prompts.py`

No tests, live services, network, robot, SSH/VPN, Keychain, installed data, providers, installs, or commits were used.
