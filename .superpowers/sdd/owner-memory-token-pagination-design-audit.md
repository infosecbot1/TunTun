# Owner memory token and pagination design audit

Date: 2026-09-20  
Scope: private implementation design for owner memory list/detail tokens, cursor binding, request bounds, and SQL pagination/indexes. No production source, tests, dependencies, Git state, or external systems were changed.

## Decision

Use the already-installed owner session authority and identity key bundle. Add a private `OwnerMemoryTokenCipher` patterned on `owner_backup_tokens.py` and `owner_profile_cursor.py`; do **not** add a token authority, token table, key provider, or public identifier registry.

The exact authority remains the same `ProductionOwnerPasskeyAuthService` instance already retained by `build_owner_read_ports()`. Every list/detail transaction must call `require_current_in_uow(uow, context, now)`, require the returned `OwnerRequestContext` to equal the input, and check current idle/absolute expiry. Tokens only carry opaque routing state after that authorization; possession never grants row or body access.

Use `Task1IdentityKeyBundle.profile.root_key` and `.profile.key_id`, as the accepted backup handle/cursor and profile cursor codecs already do. Derive four independent AEAD keys with one memory-token HKDF salt and four purpose-specific infos. AES-GCM uses a random 12-byte nonce and a 16-byte tag. Encode the complete `nonce || ciphertext || tag` as canonical, unpadded RFC 4648 base32. Base32 is intentional: every proposed token fits the existing handle regexes, which exclude `-` and therefore do not safely admit arbitrary base64url output.

This design is independent of the unresolved body-visibility prerequisite. The current generic memory query/consent path does not prove the required per-record child consent, current-guardian generation, and child-safe approval binding. The reader must not mint body profile/participant handles until that real record authority exists and passes. Opaque child output is not a permanent substitute for the required authorized child path.

## Exact private interface

```python
@dataclass(frozen=True, slots=True)
class MemoryPageBoundary:
    created_at: datetime
    memory_id: UUID


@dataclass(frozen=True, slots=True)
class MemoryDetailRef:
    memory_id: UUID
    record_version: int  # 1 <= value <= 2**63 - 1


class OwnerMemoryTokenCipher:
    def __init__(
        self,
        source_root: bytes,
        *,
        source_key_id: str,
        household_id: UUID,
    ) -> None: ...

    def seal_cursor(
        self,
        context: OwnerRequestContext,
        filters: MemoryFilter,
        effective_subject_id: UUID,
        boundary: MemoryPageBoundary,
    ) -> str: ...

    def open_cursor(
        self,
        context: OwnerRequestContext,
        filters: MemoryFilter,
        effective_subject_id: UUID,
        cursor: str,
    ) -> MemoryPageBoundary: ...

    def seal_memory_handle(
        self,
        context: OwnerRequestContext,
        reference: MemoryDetailRef,
    ) -> str: ...

    def open_memory_handle(
        self,
        context: OwnerRequestContext,
        handle: str,
    ) -> MemoryDetailRef: ...

    def seal_profile_handle(
        self,
        context: OwnerRequestContext,
        *,
        containing_memory: MemoryDetailRef,
        subject_id: UUID,
    ) -> str: ...

    def seal_participant_handle(
        self,
        context: OwnerRequestContext,
        *,
        containing_memory: MemoryDetailRef,
        participant_id: UUID,
    ) -> str: ...
```

No current route resolves `profh_v1_...` or `parth_v1_...`, so no public or internal `open_*` capability should be added for them now. They are response aliases, not authorities. If a later contract makes either resolvable, it needs a separately reviewed resolver that repeats current owner, household, profile, row, and body authorization.

The detail reader must return the exact input `memory_handle`, not reseal it: the route already requires `result.memory_handle == memory_handle`, and randomized AEAD intentionally produces a different token on every seal. A list item seals `MemoryDetailRef(memory_id, version)`; detail opens it, scopes the exact row by household/ID/version, repeats current visibility/consent checks, and fails closed if the row changed. Invalid, noncanonical, tampered, expired-session, wrong-key, wrong-household, wrong-purpose, missing, or stale handles all collapse to the same private unavailable failure; do not create a UUID/existence oracle.

## Purpose and key labels

Use these exact labels:

| Use | Prefix | HKDF info | AAD `purpose` |
|---|---|---|---|
| list cursor | `memcur_v1_` | `TunTun/owner-memory-list-cursor-aead` | `owner.memory-list.cursor.v1` |
| detail handle | `memh_v1_` | `TunTun/owner-memory-detail-handle-aead` | `owner.memory-detail.handle.v1` |
| relational body profile alias | `profh_v1_` | `TunTun/owner-memory-body-profile-handle-aead` | `owner.memory-body.profile-handle.v1` |
| episodic body participant alias | `parth_v1_` | `TunTun/owner-memory-body-participant-handle-aead` | `owner.memory-body.participant-handle.v1` |

HKDF salt: `TunTun/owner-memory-token/key-split/v1`; algorithm SHA-256; output 32 bytes. The purpose strings are also in AAD. Separate keys plus AAD purposes prevent cross-type substitution even if a caller rewrites a prefix.

All four AAD mappings contain these real installed-session values, encoded through `canonical_mapping_bytes`:

- `purpose`, `source_key_id`, and a literal layout/order version;
- configured `household_id` and the equal principal household;
- `admin_session_id`, owner `subject_id`, `owner_generation`, `profile_version`, and `session_version`;
- `access_mode`, `authenticated_at`, and `absolute_expires_at`;
- `lan_origin_generation` (currently exactly `None`).

As in both accepted codecs, do not bind mutable `idle_expires_at`; validate it from the current session authority on every use. Require exact `OwnerRequestContext`/`AdminSessionPrincipal`, current loopback mode, `lan_origin_generation is None`, exact UUIDs, positive epochs, canonical UTC timestamps, and configured-household equality before seal or open.

Cursor AAD additionally binds:

- `order = "created_at,memory_id:desc:v1"`;
- `effective_subject_id` (the explicit `profile_id`, or the owner principal subject when absent);
- `limit`;
- normalized `kinds`, `states`, `sensitivity_bands`, and `consent_health`;
- canonical UTC or null values for `created_after`, `created_before`, `review_before`, and `expires_before`.

Normalize set-like tuple filters into a fixed enum order before AAD construction. Do not bind caller query ordering: the owner client already canonicalizes list values, and semantically identical requests in a different order must open the same cursor. Bind the resolved subject UUID rather than a future randomized profile-handle spelling; if the public filter later changes from `profile_id` to an opaque handle, open and authorize that handle first and then use the resolved subject in cursor AAD.

Profile/participant alias AAD additionally binds the containing `memory_id` and record version. This keeps a response alias scoped to the body in which it appeared. A relational `subject_id`/`object_subject_id` must resolve to real same-household profile rows before it is truthfully emitted as `profh_v1_...`; otherwise the row is incompatible and the read is unavailable. `EpisodicContent.participant_ids` has no contract saying each UUID is a stored profile, so `parth_v1_...` deliberately asserts only “participant alias from this authorized memory body,” not profile existence.

## Payloads and length proof

Integers are unsigned big-endian. The first plaintext byte is codec version `0x01`.

| Token | Plaintext | Plaintext bytes | Nonce + plaintext + tag | Base32 suffix | Total text | Existing bound |
|---|---|---:|---:|---:|---:|---|
| cursor | version + canonical UTC `created_at` (27 ASCII) + UUID (16) | 44 | 72 | 116 | 126 | `OwnerApiCursor` 1..512; client cursor 1..512 |
| memory detail | version + UUID (16) + record version uint64 (8) | 25 | 53 | 85 | 93 | `OpaqueMemoryHandle` 16..128 |
| profile alias | version + UUID (16) | 17 | 45 | 72 | 81 | `OpaqueProfileHandle` 16..128 |
| participant alias | version + UUID (16) | 17 | 45 | 72 | 81 | `OpaqueParticipantHandle` 16..128 |

Every suffix uses only `A-Z2-7`, a subset of each existing `[A-Za-z0-9_]+` handle pattern. The cursor prefix and suffix are also accepted by `OwnerApiCursor`. Decode must require the exact prefix, exact total/suffix/raw lengths, alphabet, padding-free canonical re-encoding, payload version, and UUID/integer bounds before returning a typed value.

The 126-character cursor is far below both the server DTO's 512-character cursor maximum and the client cursor maximum. Even the full `MemoryFilter` cardinalities (7 kinds, 4 states, 3 sensitivity bands, 4 consent states, four timestamps, subject, limit, and cursor) remain well below the client's 8 KiB proof-URL bound; the proposed alphabet is unreserved and incurs no percent-encoding expansion. Handles are also below the 128-character path/body caps. No DTO-length expansion is needed.

One separate bound must be respected in implementation: `limit <= 100` means SQL may return 101 lookahead rows, while `AsyncUnitOfWork` retains at most 64 caller record sources. Follow the accepted profile-list solution: validate rows inside the worker and return fixed primitive tuples/dataclasses that do not retain SQLAlchemy rows, cursors, or mappings. Do not raise the shared UoW retention bound.

## Indexed keyset pagination

The effective target is always one subject: `filters.profile_id` when present, otherwise `context.principal.subject_id`. There is no owner-wide hidden-value scan in this contract.

Use one stable order for first and subsequent pages:

```sql
ORDER BY created_at DESC, memory_id DESC
```

For a cursor page add:

```sql
AND (created_at, memory_id) < (?, ?)
```

after canonicalizing the boundary timestamp and UUID. Fetch `limit + 1`, return at most `limit`, and mint `next_cursor` from the final returned row only when the lookahead exists. Validate every returned row is strictly below the prior boundary and strictly descending. This is keyset traversal, not a cross-request database snapshot: inserts, updates, expiry, consent changes, and pending proposals between requests may change later pages. The cursor prevents filter/order/session substitution; it does not claim snapshot isolation.

Push all accepted filters into the metadata SQL/same-snapshot derived predicates before `LIMIT`. In particular, do not fetch 101 unfiltered rows, discard nonmatches in Python, and incorrectly conclude the page is exhausted. If a source-backed filter cannot be expressed in the same bounded metadata scan, advance through indexed chunks inside the same read-only UoW until `limit + 1` matches or true exhaustion; only primitive validated snapshots cross `run_sync`.

Strict filter meanings should be fixed as follows:

- `created_after`: `created_at > value`; `created_before`: `created_at < value`;
- `expires_before`: `valid_until IS NOT NULL AND valid_until < value`;
- sensitivity bands: `public|household -> low`, `personal -> personal`, `sensitive|restricted -> high`;
- `active`: no current pending delete and `valid_until IS NULL OR valid_until > now`;
- `expired`: no current pending delete and `valid_until <= now`;
- `pending_delete`: a same-household/subject/target pending delete proposal whose expiry is after `now`;
- `suspended`: no current durable producer. Treating it as a reserved state that returns no rows is a product-contract decision, not a fact the reader may silently infer;
- `review_before` and consent-health filters must use their repaired persisted/per-record authorities, not `default_memory_lifecycle()` or a generic profile consent guess.

Resolve one `now` at transaction start and use it for all state/proposal/consent predicates and projection validation in that request. Do not put `now` in AAD: accepted cursors do not promise a multi-request snapshot, and a timestamp anchor would not freeze row/proposal/consent mutations anyway.

## Required indexes versus current schema

Add this partial ordered index for the actual subject-scoped keyset path:

```sql
CREATE INDEX ix_memory_records_owner_subject_created_id
ON memory_records (
  household_id,
  subject_id,
  created_at DESC,
  memory_id DESC
)
WHERE deleted_at IS NULL;
```

Neither existing memory index is a substitute:

- `ix_memory_records_subject_kind_updated` ends in `updated_at`, not the contract's `created_at, memory_id` order, and puts `kind` before the order key;
- `ix_memory_records_subject_valid_until` is useful for lifecycle work but cannot provide the global creation/keyset order.

Do not create a combinatorial index for every multi-select filter. Scan the ordered subject index and apply kind/sensitivity/time/resolved lifecycle predicates as residual filters; this preserves one globally correct order for arbitrary IN sets. A later measured single-kind optimization may add `(household_id, subject_id, kind, created_at DESC, memory_id DESC) WHERE deleted_at IS NULL`, but it is not required for correctness and should not be part of this bounded slice without query-plan evidence.

If `pending_delete` state or `pending_lifecycle_actions` is projected/filtered from `memory_proposals`, add:

```sql
CREATE INDEX ix_memory_proposals_owner_pending_target
ON memory_proposals (
  household_id,
  subject_id,
  target_memory_id,
  operation,
  expires_at,
  proposal_id
)
WHERE status = 'pending' AND target_memory_id IS NOT NULL;
```

The current `ix_memory_proposals_subject_status(household_id, subject_id, status, created_at)` cannot efficiently answer the per-target correlated existence/count check. The existing consent index `(subject_id, purpose, created_at)` is adequate for its current exact-subject/latest-purpose lookup; any new per-record child approval/guardian binding needs its own schema and index chosen with that authority, not an invented token-side join.

Run `EXPLAIN QUERY PLAN` in the eventual migration/integration tests for first page and cursor page, both with and without kind/expiry filters. The required property is use of `ix_memory_records_owner_subject_created_id` without a temporary B-tree for the final order. For pending-delete cases, the correlated lookup must use `ix_memory_proposals_owner_pending_target`.

## Real incompatible contracts and privacy choices

1. **Body authority is incomplete today.** A session-bound token cannot replace the missing per-record child consent/current-guardian/child-safe approval binding. Profile/participant aliases are minted only after the body is independently authorized.
2. **Several public filters lack current durable facts.** `review_before` has no stored `review_at`; consent health lacks the required record binding; `suspended` has no producer. Implementing token/cursor code does not make these filters truthful. The cohesive reader must wait for, or include, those source repairs.
3. **The current filter exposes `profile_id: UUID`.** This is already public contract/OpenAPI/client behavior and is distinct from body content, where UUIDs must never be emitted. If product privacy now requires opaque person selection too, that is an explicit DTO/OpenAPI/client migration to `profile_handle`; do not silently accept both or place an unverified handle string in cursor AAD.
4. **List/detail body policy must stay distinct from token resolution.** `memh_v1_...` opens only an exact ID/version. Detail must repeat row scope and the full current visibility oracle. `profh_v1_...` and `parth_v1_...` are randomized, memory-scoped labels and intentionally do not create navigable profile/participant APIs.
5. **List response size needs an explicit policy if lists include bodies.** The client accepts at most 1 MiB, while 100 maximum-sized procedural body DTOs can exceed that. The clean privacy/performance choice is metadata-only `OpaqueAdminMemoryView` items in the list and body projection on detail. If product requires body-bearing list items, the reader needs a conservative serialized-byte page budget and may return fewer than `limit`; `limit + 1` rows alone is not a response-size proof.

## Implementation acceptance points

- one installed owner authority instance, one installed profile root/key ID, four purpose-separated derived keys;
- exact token lengths: cursor 126, memory 93, profile 81, participant 81;
- wrong prefix, alphabet, length, canonical encoding, key, purpose, household, session, generation, filter, target, order, or record version fails closed;
- cursor reuse with a reordered but semantically identical tuple filter succeeds after normalization; any changed filter/limit/effective subject fails;
- cursor query uses strict descending tuple keyset order and `limit + 1`, with primitive snapshots across the worker boundary;
- detail preserves the input randomized handle and repeats exact household/version/body authority checks;
- body content never emits UUIDs; relational references become validated `profh_v1_...`, episodic participants become `parth_v1_...` only after body authorization;
- new ordered memory and pending-target proposal indexes are present and selected by query plans;
- token work does not claim to solve the missing child record authority, lifecycle/review source, consent-health source, or list response-size policy.
