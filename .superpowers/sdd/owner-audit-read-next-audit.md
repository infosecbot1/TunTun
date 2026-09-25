# Owner audit-list production-read audit

Date: 2026-09-20  
Scope: read-only source audit; no implementation or test execution; no Keychain, database, provider, hardware, SSH/VPN, network, listener, dependency, or git operation.

## Recommendation

**NOT READY to bind `audit_list_reader` as a truthful authenticated owner read without new accepted choices. Keep the production reader fail-closed as `owner_read_source_unavailable`.**

The repository has a strong lower-level source: append-only `audit_receipts`, canonical `AuditDraft` parsing, full-chain `AuditVerifier`, a bounded rollback-only SQL retention reader, and a privacy-safe operational projection. Those sources can prove an event time and public hash and can avoid returning the canonical body or identifiers. They do **not** define four owner-API authorities that the existing `AuditFilter -> AuditListView` contract requires:

1. which global audit rows the requesting household is allowed to see;
2. how raw action/outcome vocabulary maps into the public category/outcome enums;
3. how `audh_v1_...` handles and `curh_v1_...` cursors are protected, scoped, and rotated; and
4. the public ordering/window/boundary/continuation policy.

Wiring the operational view directly would also miss the accepted same-unit-of-work current-owner check. Treating a degraded/corrupt source as an empty successful list would be false; the accepted safe behavior is `503 owner_read_unavailable` until an owner projection can be produced exactly.

## What is already accepted and usable

- The route, port and exact response guard already exist. `GET /api/v1/audit` parses only exact `AuditFilter`, calls `OwnerReadPorts.audit`, requires exact `AuditListView`/`AuditEventSummaryView` instances, then revalidates request authority (`api/routes/owner_reads.py:368-383`, `api/owner_reads.py:343-368`). No route or DTO invention is needed.
- The public contract is closed and bounded: category and outcome enums, `limit=1..100` (default 50), optional time bounds and opaque cursor, at most 100 exact summary items, a versioned opaque audit handle, safe reason code, integrity state, and public SHA-256 hash (`api/lifecycle_dtos.py:16-30,58-76,100-149`). Contract tests reject nested raw payloads and raw UUID handles (`tests/contract/test_owner_api_lifecycle_dtos.py:345-389`).
- The append-only table contains exact receipt UUID, ordinal/link, public hash, HMAC evidence, canonical body and stored occurrence time (`adapters/sqlcipher/foundation_0001.py:188-207`). The ledger computes the public hash over the prior hash plus canonical body and returns the receipt UUID/ordinal/hash (`services/audit/ledger.py:110-125,135-190`).
- `AuditVerifier` can validate the complete ordinal/link/hash/HMAC/body/time chain using the existing audit-chain key. Production already constructs it from installed audit-chain material (`bootstrap/operational_views.py:380-418`); `Task1IdentityKeyBundle` already separates profile, receipt, action-parameter, audit-chain and audit-payload roots (`services/identity/runtime.py:45-85`). No new chain-verification key is needed.
- `SqlAuditRetentionReader` performs verification and bounded row loading inside one rollback-only SQLCipher UoW. It returns no records when the chain is invalid and caps filtered scanning (`adapters/sqlcipher/operational_views.py:37-191`). Canonical parsing verifies stored `occurred_at == AuditDraft.occurred_at` (`operational_views.py:538-561`).
- `AuditRetentionViewService` already has content-safety logic: a 180-day internal window, exact label allowlists/projections, unknown-value sanitization, chain-health validation, bounded records, and content-free degradation (`services/audit/retention_view.py:13-105,143-176,224-381`). Synthetic tests prove canonical body/payload omission, privacy-safe sanitization, and content-free corrupt-chain degradation (`tests/integration/test_operational_sql_views.py:265-318,427-458`; `tests/integration/test_usage_view.py:831-900,1066-1093`).
- The admin client and UI already accept and render exactly the seven public summary fields and closed enum values; the UI displays category, safe reason, integrity, outcome, time and only a 12-character public-hash prefix. It explicitly describes this as bounded lifecycle data rather than private bodies (`apps/admin/src/api/owner-console-client.ts:1194-1220,1690-1709`; `apps/admin/src/app.tsx:2503-2578`; `apps/admin/src/i18n.ts:39-40,109`). It currently loads only the default first page and has no filter/next-page controls.

## Exact source-to-public mapping audit

| Public field/status | Existing authoritative fact | Mapping possible now? | Disposition |
|---|---|---|---|
| `occurred_at` | canonical `AuditDraft.occurred_at`, checked against stored UTC text | Yes | Return exact aware timestamp only after canonical parse and chain verification. |
| `public_hash_hex` | `audit_receipts.public_hash_hex`, recomputed by verifier | Yes | Return the lowercase 64-hex public hash; never return HMAC/key ID. |
| `integrity_state` | full-chain `AuditVerification.valid/count/reason` | Partly | A returned item may truthfully be `verified` only when the same snapshot's chain verifies through it. On invalid/unavailable verification, return no list/raise unavailable. Current sources do not safely assign per-item `gap`, `tampered`, or `unavailable`; those remain verification-result semantics, not list-row mappings. |
| `reason_code` | raw `AuditDraft.reason_code` | Only through existing sanitizer | Do not expose raw arbitrary writer text. Reuse/factor the existing retention projection (`known safe code` or `unknown`), because the UI renders this field and raw `AuditDraft` strings are not bounded like `SafeLifecycleCode`. |
| `category` | raw `AuditDraft.action_code` | No accepted total mapping | A natural prefix table would be `auth/credential -> auth`, `profile/identity -> profile`, `consent/guest.consent -> consent`, `memory -> memory`, `provider -> provider`, `budget -> budget`, `privacy -> privacy`, `access -> access`, `backup -> backup`, `download/profile.export/memory.export/audit.export -> download`, fallback `system`. This is **not** an existing accepted rule; `identity.*`, export actions and system/action/timer/search/release/security actions make the choice observable and filter-significant. |
| `outcome` | raw writer outcome | No accepted total mapping | Exact overlaps (`executed`, `denied`, `failed`, `blocked`) are usable, but production also writes `allow`, `deny`, `succeeded`, `completed`, `recorded`, `staged`, `prepared`, `sent`, `ambiguous`, `active`, `degraded_local_blocked`, `duplicate`, and future/unknown values (`retention_view.py:46-61`; `ActionReceipt` also permits `duplicate`). Collapsing these into `allowed/denied/executed/failed/blocked/redacted` is product semantics, not a mechanical adapter. Outcome filters cannot be honored until this is fixed. |
| `audit_handle` | receipt UUID and ordinal | No | Raw UUID/ordinal is expressly rejected. There is no audit token codec. An approved token must say whether it opens to receipt UUID, ordinal, or both and how it remains usable by verify/export. |
| `next_cursor` | operational `after_ordinal` integer | No | Raw ordinal is not an accepted cursor. No existing audit cursor binds boundary, filters, order, household and owner/session authority. |
| list status | operational `available/degraded` plus chain health | No field in `AuditListView` | Only a fully truthful list can return 200. Degraded, malformed, unscoped or unverifiable state must raise and become the existing no-store 503; an empty list means no matching events, not source failure. |

### Private fields that must stay behind the adapter

Never place `canonical_body_json`, `payload_commitment`, actor/resource pseudonyms, `event_id`, `correlation_id`, receipt UUID, ordinal, `previous_public_hash_hex`, HMAC key ID or HMAC bytes in the public DTO, errors, logs, handles, or cursors. The public hash and sanitized public labels are the only existing audit-row facts accepted by the DTO. Contract and operational-view tests already establish this boundary.

## Real blockers requiring choices

### 1. Household/owner scope

`audit_receipts` has no `household_id`, and `AuditDraft` contains event/correlation UUIDs and an actor pseudonym but no reversible household binding (`foundation_0001.py:188-207`; `packages/contracts/src/tuntun_contracts/audit.py:12-20`). The database otherwise supports multiple households. Action receipts can sometimes be joined to household-owned records, but provider, privacy, timer, identity and system audit writers do not share one universal join key. A household-derived pseudonym is deliberately not an authorization index.

Choose one accepted rule before implementation:

- make the installed database audit ledger explicitly owner-visible as a whole and enforce/prove the single-household installation invariant in the same snapshot;
- add a durable authenticated household/scope binding to every audit receipt/writer (with migration/backfill policy); or
- define a closed subset of events with provable household joins and explicitly exclude global/unscoped events.

Returning the global ledger merely because the request has an owner principal would invent a permission rule.

### 2. Handle/cursor key authority

The DTO/tests require `audh_v1_...` and `curh_v1_...`, but the repository has no audit codec. The backup reader demonstrates an accepted pattern—separate HKDF/AEAD purposes, exact household/context AAD, and protected fixed-width boundaries—but only for backup tokens and using an explicitly chosen profile root (`owner_backup_tokens.py:35-40,52-156,158-201`). Reusing profile, audit-chain, audit-payload, receipt or action-parameter roots for audit tokens would be a new key-purpose decision. Audit-chain keys should not silently become encryption keys.

The decision must specify source root/key ID, purpose strings, rotation/history behavior, handle plaintext identity, cursor boundary, and whether handles/cursors bind to household only or the exact session/generations/filter. This matters because handles are later inputs to audit verify/export, while a session-bound token becomes invalid after session rotation.

### 3. Public action/outcome semantics

Approve a closed category table and a total raw-outcome projection, including intermediate external-claim states, privacy degraded states, duplicates, unknown/future writer labels, and the meaning of `redacted`. Decide whether unmapped rows become `system`/a conservative public outcome, are omitted, or make the page unavailable. Omission changes filter/pagination truth and therefore also needs explicit authority.

### 4. Public pagination policy

The operational reader provides an internal ascending-ordinal, inclusive-time, `after_ordinal`, 180-day-window policy and a 50,000-row filtered scan cap (`operational_views.py:123-176`; `retention_view.py:13-14,298-310`). The public API instead exposes category/outcome filters, optional `occurred_after/before`, caller limit and an opaque continuation. It does not define:

- ascending versus newest-first order;
- inclusive versus exclusive time boundaries;
- default time window when bounds are omitted;
- whether the cursor binds all filters/limit and a chain head snapshot;
- how continuation behaves across concurrent appends and unmatched filtered rows; or
- whether reaching the internal scan cap is 503 versus a resumable page.

Do not manufacture `next_cursor=None` when more matching rows may exist. Approve these semantics or explicitly adopt the operational policy as the owner policy, extended with an authenticated opaque cursor and category/outcome scan behavior.

## Accepted authentication/UoW requirement

The current authenticated route boundary (loopback token + proof, exact owner context, and post-read revalidation) remains necessary but is not sufficient. Production owner SQL readers establish the stronger pattern: validate exact context/household, open one `AsyncUnitOfWork`, call `ProductionOwnerPasskeyAuthService.require_current_in_uow` on that exact UoW, read/project the scoped snapshot, and roll back (`owner_backup_views.py:55-131,164-180`; `owner_passkeys.py:353-375`). Runtime tests instrument the authority UoWs and rollback behavior (`tests/integration/storage/test_owner_read_runtime.py:361-425`).

An accepted audit reader must do authority validation, scope proof, chain verification, page read and DTO snapshot derivation in that same rollback-only UoW. Calling the existing `AuditRetentionViewService` before or after a separate owner-authority transaction leaves a revocation/scope race and is not acceptable. Route-level revalidation after the read remains the final fence.

## Concrete module boundary after decisions

- `adapters/sqlcipher/owner_audit_snapshots.py`: synchronous exact primitive snapshot query over a caller-owned UoW; chain verification; bounded `limit+1`/filtered scan; never returns SQLAlchemy rows or canonical bodies beyond the UoW.
- `adapters/sqlcipher/owner_audit_tokens.py`: only after the key/purpose/scope decision; sealed `audh_v1_` handles and `curh_v1_` cursors with canonical fixed payload/AAD.
- `adapters/sqlcipher/owner_audit_views.py`: exact context/filter validation, same-UoW current-owner validation, approved household/global scope proof, safe action/reason/outcome projection, DTO construction, rollback.
- `services/audit/retention_view.py` (or a small shared safe-label module): expose/factor the already-tested safe reason/action sanitization rather than importing private underscore helpers or duplicating privacy policy.
- `bootstrap/owner_read_views.py`: construct one exact owner audit reader from the existing household/factory/clock/keys/shared `ProductionOwnerPasskeyAuthService`, then replace only `audit_list_reader=unavailable`. Keep the current exact shared-auth identity check (`owner_read_views.py:17-55,64-88`).
- No changes should be needed to `api/lifecycle_dtos.py`, `api/owner_reads.py`, `api/routes/owner_reads.py`, route contract, OpenAPI, generated TypeScript, low-level admin validator, or first-page audit UI unless the chosen semantics alter the public contract. Pagination/filter UI is not currently implemented.

## Safe synthetic test inventory (do not run in this audit)

Existing reusable coverage:

- DTO privacy/opaque-handle/filter bounds: `tests/contract/test_owner_api_lifecycle_dtos.py`.
- exact filtered route result, item-type rejection, 503/no-detail leakage and post-read revalidation: `tests/integration/api/test_owner_app_composition.py`.
- canonical verified SQL audit pages, bounded scans, corrupt-chain content-free degradation: `tests/integration/test_operational_sql_views.py`.
- production-label sanitization, unknown/future labels and private-identifier suppression: `tests/integration/test_usage_view.py`.
- owner composition identity and real current-authority/rollback/stale-session behavior: `tests/unit/api/test_owner_read_composition.py` and `tests/integration/storage/test_owner_read_runtime.py`. Both currently correctly freeze audit as unavailable.
- admin exact-field validator/rendering/no-browser-storage behavior: `apps/admin/src/api/owner-console-client.test.ts`, `apps/admin/src/app.test.tsx`, and `tests/e2e/phase1-management.spec.ts` (the E2E fixture's `audit_e2e_01` is only UI mock data, not a valid production handle source).

Focused tests to add only after decisions:

1. Synthetic chain rows for every approved action/category/outcome mapping, including unknown/intermediate/duplicate/privacy-degraded cases; filters operate on public mapped values before page completion.
2. Same-UoW spy proving current owner, household/scope proof, verification and page read share one `AsyncUnitOfWork`; credential/session/generation drift rejects and rolls back with no rows returned.
3. Two synthetic households plus global/system rows proving the chosen visibility rule and preventing cross-household leakage.
4. Token round trips and rejection for raw UUID/ordinal, wrong purpose, wrong household/session/generation/filter/order, tamper, truncation, rotation and expiry/history according to the chosen policy.
5. Deterministic `limit+1` pages across equal timestamps, concurrent tail append, time-bound edges, filtered gaps and scan-cap exhaustion; no duplicates/skips under the accepted cursor snapshot rule.
6. Tampered link/hash/HMAC/body/time and missing key produce 503 with no canonical body, UUID, pseudonym, key ID, HMAC or private sentinel in response/exception representation.
7. Real composed signed owner request returns exact public fields, next cursor when more rows exist, no-store response, and rejects stale authority. A 200 empty page is tested only for a verified scoped snapshot with no matches.

## Bottom line

The next safe bounded slice is **design acceptance**, not implementation: decide audit visibility scope, public action/outcome mapping, audit token key/purpose/binding, and pagination semantics. After those four choices, the existing SQLCipher ledger/verifier, owner auth service, route/DTO, and UI contract are sufficient foundations for a narrow production adapter with no raw payload exposure. Before them, any non-empty production list would either expose unscoped events or invent externally visible security/product behavior.
