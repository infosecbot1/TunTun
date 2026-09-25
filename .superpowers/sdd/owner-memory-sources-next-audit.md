# Owner memory/approval read-source readiness audit

> Superseded findings (2026-09-20): the expiry-create/replacement defects described below are now independently accepted as repaired; see `memory-retention-checkpoint.md`. This report's assertion that body-visibility authority is already sufficient is incorrect. `owner-memory-visibility-design-audit.md` and `child-memory-authority-integration-design.md` identify absent immutable child consent/guardian/exact-approval bindings, guest/policy differences and the real atomic approval/provider integration prerequisite. Its child household-all and child-working table is not authoritative. Read those reports before implementing a reader. The memory-only unavailable DTO/opaque-list contract repair is independently accepted in `memory-read-contract-checkpoint.md`; source wiring and child authority remain outstanding.

Date: 2026-09-20  
Scope: `memory_reader`, `memory_list_reader`, and `approval_list_reader` only. Read-only audit; no implementation or tests were run.

## Verdict

Do **not** bind the current memory DTOs to production data yet. The body-visibility policy and most row identity/content sources are sufficient, but four safe metadata fields have no truthful current representation:

1. `review_at` is not stored or writer-enforced. `default_memory_lifecycle()` is policy guidance, not evidence about a persisted row.
2. `consent_health` cannot express “not applicable / no authoritative mapping / unavailable”; it also requires a review timestamp for `current`, although real non-expiring consent receipts have none.
3. `storage_band` has no authoritative source, and deriving it from `content_json`/ciphertext size would violate the opaque projection contract.
4. `related_count_band` has no defined source or grouping semantics. Mapping every returned record to `single` would manufacture a fact.

There is also a production writer defect: every approved create/replace writes `valid_until=None`, so episodic and working records do not acquire their specified finite lifetime and replacement can erase an existing finite expiry (`apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:1039-1049`). No production use of `default_memory_lifecycle()` exists; its working/episodic/annual formulas at `apps/core/src/tuntun_core/services/data_lifecycle/retention.py:162-188` must not be retroactively inferred by a reader.

The highest-impact bounded next slice is therefore:

1. repair memory lifecycle persistence at the approval/write boundary (including preserving or explicitly changing finite expiry on replace), and persist a review timestamp/source if the owner API is meant to report one;
2. make the three unavailable safe summaries explicit in the DTO (`consent_health`, `storage_band`, `related_count_band`) and permit `current` consent with `next_review_at=None` for a verified non-expiring receipt; then
3. implement production `memory_reader` + `memory_list_reader` together using the exact projection and visibility rules below.

These are bounded source/contract repairs, not a change to body privacy. `approval_list_reader` should remain a subsequent slice because it needs a closed action-to-summary registry across two proposal systems.

## Why current sources are insufficient as-is

The canonical table proves only memory identity/scope/version, kind, audience, precise sensitivity, content JSON, approval/source identifiers, nullable `valid_until`, creation/update time, and deletion facts (`apps/core/migrations/versions/0005_memory.py:28-83`). It does **not** store lifecycle state, review time, storage/count impact, or consent-health state.

The owner DTO requires all three summary objects for both opaque and body projections (`apps/core/src/tuntun_core/api/identity_memory_dtos.py:382-434`). Its validator also requires a non-null consent review time for every `current`, `review_due`, or `stale` value (`apps/core/src/tuntun_core/api/identity_memory_dtos.py:349-379`). That contradicts real consent storage: only `CHILD_DURABLE_MEMORY` grants expire at 365 days; other grants are intentionally non-expiring (`apps/core/src/tuntun_core/services/identity/consent.py:224-227`). The memory consent enum has no unavailable value (`apps/core/src/tuntun_core/api/identity_memory_dtos.py:36-40`), even though the already-accepted general consent summary uses `unavailable` (`apps/core/src/tuntun_core/api/profile_consent_dtos.py:29-31`) and the current production profile projection uses it rather than inventing health (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py:129-145`).

The accepted design explicitly forbids exposing ciphertext size or other body-derived hints in an opaque projection (`docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md:386-391`). Therefore the repository’s 65,536-byte content cap (`apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py:41-44`) is not a valid `storage_band` formula.

Finally, the canonical content contracts are wider than the owner body DTOs: canonical strings generally permit empty/control characters and policy string values have no 2,000-character ceiling (`packages/contracts/src/tuntun_contracts/memory.py:30-103`), while owner content requires non-empty control-free bounded text (`apps/core/src/tuntun_core/api/identity_memory_dtos.py:41-60,253-345`). Existing canonical rows can therefore fail owner DTO validation. A reader must fail unavailable on such a row; it must not silently change an otherwise body-authorized item into an opaque item.

## Minimal truthful DTO/source repair

Use an explicit unavailable state; do not overload `blocked`, `none`, `low`, or `single`:

- extend `MemoryConsentHealthState` with `unavailable`;
- extend `MemoryStorageBand` and `MemoryCountBand` with `unavailable`;
- update `_validate_memory_lifecycle` so `review_due` and `stale` require `next_review_at`, `blocked` and `unavailable` require it to be null, and `current` permits null only for a verified non-expiring receipt;
- keep `review_at` nullable. Populate it only from a persisted, writer-enforced lifecycle value; legacy/no-source rows remain `None`;
- retain `expires_at = memory_records.valid_until` exactly. Null means the stored record currently has no expiry; do not synthesize one in the reader.

After the writer repair, new writes should persist the lifecycle decision produced at creation/replace/session-close. A migration must not assert that old rows followed defaults unless it deliberately adopts a new lifecycle for them; until then, their missing review source stays unavailable/null.

## Exact memory projection after the repair

### Field/source map

| DTO field | Exact source/formula | Failure behavior |
|---|---|---|
| `projection_kind` | visibility matrix below, evaluated before selecting/decoding `content_json` | whole read unavailable on policy/source error |
| `memory_handle` | purpose-separated AEAD token containing `memory_id` and version; bind household, current admin session identity/generations/expiry, key id, and handle purpose | malformed/stale/wrong-session handle unavailable; never reveal UUID |
| `kind` | `memory_records.kind` | invalid enum = unavailable |
| `state` | `pending_delete` iff a same-household/subject/target current `memory_proposals` delete is `pending` and `expires_at > now`; else `expired` iff stored `valid_until <= now`; else `active` | do not emit `suspended` because no source exists |
| `sensitivity_band` | closed display mapping: `public|household -> low`, `personal -> personal`, `sensitive|restricted -> high` | this is a small presentation choice; never expose the precise value on opaque rows |
| `audience`, `sensitivity` | exact stored values, body-authorized projection only | never select/project for opaque output |
| `created_at` | `memory_records.created_at` | corrupt timestamp = unavailable |
| `review_at` | persisted writer-enforced review timestamp after lifecycle repair; `None` for a row with no such source | never call `default_memory_lifecycle()` in the reader |
| `expires_at` | stored `memory_records.valid_until` | no inferred expiry |
| `storage_impact.storage_band` | persisted/authoritative summary when one exists; otherwise `unavailable` | never derive from body/ciphertext length |
| `storage_impact.pending_erasure` | current unexpired pending delete proposal for exact target memory | query in same snapshot |
| `count_impact.related_count_band` | persisted/defined grouping authority when one exists; otherwise `unavailable` | never equate page item with “single” |
| `count_impact.pending_lifecycle_actions` | count current unexpired pending `replace`/`delete` proposals for exact target; select at most 65 and fail unavailable if over DTO max 64 | no truncation |
| `consent_health` | child durable rows only: exact `ConsentService.require_current_in_uow(..., CHILD_DURABLE_MEMORY, now)` success -> `current` with receipt expiry; verified missing/revoked/expired -> `blocked`; adult, working-child, policy, or otherwise unmapped -> `unavailable` | HMAC/corruption/service failures make the read unavailable, not `blocked` |
| `content` | canonical discriminated content after authorization; episodic participant UUIDs -> purpose-separated `parth_v1_...`; relational subject/object UUIDs -> purpose-separated `profh_v1_...`; other fields direct | owner DTO incompatibility = unavailable, not coercion/redaction |

`review_due` and `stale` currently have no authoritative memory-consent cadence source. They remain unused until one is persisted. Retention `review_at` and consent `next_review_at` are separate facts and must not be copied into each other.

### Filters and pagination

- If `MemoryFilter.profile_id` is absent, use the current owner principal’s `subject_id`; this implements the accepted person-scoped default (`docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md:254-258`).
- Apply `kinds`, derived `states`, display sensitivity bands, source-backed consent health, and strict time predicates only to their corresponding safe projected fields. The current filter deliberately offers no audience, title, source, provenance, exact-sensitivity, or body predicate (`apps/core/src/tuntun_core/api/identity_memory_dtos.py:171-205`).
- Stable order: `(created_at DESC, memory_id DESC)`. Fetch `limit + 1`; return at most `limit`.
- The opaque cursor must bind the effective profile ID, every normalized filter, limit, order, household, current admin session identity/generations/expiry, source key id, and cursor purpose. The accepted backup implementation is the concrete pattern (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py:52-105,178-210`).
- Detail handles are session/purpose bound and resolve only an ID/version. Detail repeats current owner/profile/visibility/consent/row checks; it never trusts authorization from the list that minted the handle.

## Exact visibility and transaction order

The accepted body policy is already specific enough; no new privacy decision is needed for current active profiles. The design says owner administration is not a universal read key and lists the adult/guardian/guest cases (`docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md:263-278`); policy bodies are owner-only (`docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md:379-391`). Existing `LocalMemoryQueryService` already requires active actor/target and evaluates audience plus child consent before returning bodies (`apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:241-338`), with the audience formula at `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:1182-1211`.

Within one read-only UoW:

1. Call `ProductionOwnerPasskeyAuthService.require_current_in_uow(uow, context, now)` and require the unchanged context. This is the same accepted owner-read authority pattern (`apps/core/src/tuntun_core/services/auth/owner_passkeys.py:353-375`; `apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_views.py:116-131`).
2. Resolve the effective target profile in the session household and require actor and target active/non-revoked, matching `LocalMemoryQueryService`.
3. Select only safe row metadata and proposal/consent facts. Do not select `content_json` yet.
4. Choose projection:

| Active target/record | Body outcome |
|---|---|
| policy kind | body only for the current owner; this exception overrides stored audience |
| owner’s own record | body for `subject_private`, `household_adults`, and `household_all` |
| another adult | body for `household_adults`/`household_all`; `subject_private` remains opaque |
| child, owner is exact current guardian and durable consent is current | body for `guardian_child`/`household_all`; otherwise opaque |
| child, owner is not exact current guardian or consent is not current | opaque for every row |
| guest/unrelated/inactive/revoked target | no projection; fail unavailable for an explicit target/detail rather than manufacture an empty successful data source |

5. Only for a body-authorized row, recheck the exact row version/audience/current consent in the same UoW, then select/decode `content_json` and construct the typed body DTO.
6. Roll back the read-only UoW. The route already performs post-await request-context revalidation and exact result-type checks (`apps/core/src/tuntun_core/api/owner_reads.py:325-368`).

Revoked-profile historical-memory administration is not specified by the current implementation. A future historical view needs an explicit privacy/retention decision; the bounded active-profile implementation should not guess it.

## Production composition seam and safe tests

`build_owner_read_ports()` already owns the household, SQLCipher UoW factory, clock, keys, and exact owner authority, but leaves both memory ports unavailable (`apps/core/src/tuntun_core/bootstrap/owner_read_views.py:17-55,64-88`). Its only production-code caller already has `ActionMemoryRuntime`, which exposes `memory_queries` (`apps/core/src/tuntun_core/bootstrap/owner_mutations.py:63-109`; `apps/core/src/tuntun_core/bootstrap/action_memory.py:251-265`). Passing that existing authority/runtime into `build_owner_read_ports()` is ordinary constructor wiring.

Do not reach into `LocalMemoryQueryService` private fields. Add an in-UoW metadata-first projection method (or pass its existing consent authority explicitly) so the owner reader can reuse the named current rules: `ProductionOwnerPasskeyAuthService.require_current_in_uow`, `ConsentService.require_current_in_uow`, the `LocalMemoryQueryService` actor/target/audience policy, and exact row-current recheck. Token codecs should follow the existing backup/profile cursor implementations with distinct HKDF labels for memory cursor, memory handle, profile handle, and participant handle.

Safe synthetic test locations for the eventual slice:

- `tests/contract/test_owner_api_identity_memory_dtos.py` — unavailable bands/consent and non-expiring current consent invariants;
- `tests/unit/api/test_owner_read_composition.py` — exact memory authority wiring, no fallback reader;
- `tests/unit/adapters/sqlcipher/test_owner_memory_tokens.py` — purpose/session/filter binding and tamper cases;
- `tests/integration/storage/test_owner_memory_views.py` — field formulas, cursor paging, corrupt/incompatible row failures, no body selection on opaque paths;
- `tests/integration/memory/test_sql_memory.py` — lifecycle writer persistence/preservation;
- `tests/integration/api/test_owner_memory_reads.py` — full adult/guardian/policy/guest oracle matrix and post-await invalidation.

## Approval-list follow-on

`approval_list_reader` should not be implemented as a memory-only list. `memory_proposals` contains memory decision state and timestamps (`apps/core/migrations/versions/0005_memory.py:97-184`), while `action_proposals` contains the broader encrypted action queue, policy/assurance, state, and expiry (`apps/core/migrations/versions/0004_authentication.py:158-243`); executed action time comes from `action_receipts.occurred_at` (`apps/core/migrations/versions/0004_authentication.py:246-284`). `ActionRegistry` is the exact closed authority for action risk and assurance (`apps/core/src/tuntun_core/services/policy/action_registry.py:26-35,59-123,158-165`).

A cohesive approval reader therefore needs one closed projection registry that:

- unifies/deduplicates memory decisions and generic action proposals;
- maps each action to `ApprovalKind`, safe sensitivity/storage/count summaries, and a server-generated safe summary without decrypting arbitrary draft text for list display;
- maps executed action names/outcomes to approved versus rejected rather than treating every `executed` proposal as approved;
- uses the already-supported general `ConsentHealth="unavailable"` when no exact consent mapping exists; and
- rejects unmapped durable mutation actions instead of silently omitting them.

That registry is a larger but internal design task, not evidence that an empty/OK approval page is safe. Complete the memory lifecycle/source repair and memory list/detail slice first.
