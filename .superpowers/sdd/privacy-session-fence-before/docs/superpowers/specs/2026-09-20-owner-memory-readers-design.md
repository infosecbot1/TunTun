# Owner memory reader integration design

2026-09-20. Authoritative bounded implementation design, reviewed against current source by root. The user's standing small-internal-design authorization applies; existing privacy policy is unchanged. Implementation starts after the child-memory approved-path final gate. This is not full Phase1 or installed/home acceptance.

## Scope and governing intent

Deliver actual owner memory reads for current active profiles: an opaque metadata-only list and exact-handle detail returning authorized body or opaque administration, using the existing shared record authority. Expired retained records remain browser-accessible under the same authority matrix; recall and exports remain non-expired. Production composition must use the current real owner session and the already-constructed memory query service.

Historical source notes live under `.superpowers/sdd/`. Read order and precedence: `owner-memory-post-authority-seam.md`; `child-memory-approved-path-spec.md` (especially Accepted-policy interpretation); `owner-memory-visibility-design-audit.md`; `memory-read-contract-checkpoint.md`. The older audit's owner-before-child policy shortcut is superseded: child policy requires BOTH current child record/guardian/exact receipt authority AND actual current owner authority. No permanent opaque-only child implementation is a completion substitute.

Excluded: approval-list discovery, inactive/revoked historical administration, new reapproval/delete ceremonies, non-owner browser sessions, public listener/browser/UI delivery, and physical deployment. Wiring list/detail cannot be reported as any of these.

## Current seams and recommendation

The actual canonical boundary is `LocalMemoryQueryService(MemoryProjectionReader)` in `adapters/sqlcipher/local_memory.py`; its metadata, authorization, and body methods live in `adapters/sqlcipher/memory_projection.py`. `ActionMemoryRuntime.memory_queries` already carries the real consent verifier and record commitments. `bootstrap/owner_read_views.py:build_owner_read_ports` currently binds both memory ports to unavailable. `bootstrap/owner_mutations.py:build_owner_profile_mutation_runtime` already owns the required runtime.

Two coherent options were considered:

1. **Extend the existing canonical reader** with one owner-browser purpose and a richer immutable decision. Keep its exact metadata reload, child authority, consent, current owner relation, final claim verification, and body SQL together. Put only browser tokens, supplemental metadata, paging, and DTO conversion in focused owner adapter files. Recommended: the reader is already the extracted common authority boundary, and this preserves all existing consumers with a derived `may_read_body` property.
2. Extract another shared authority evaluator from `MemoryProjectionReader`, then have both query/export and owner adapters call it. This can be useful if independently reusable evaluation emerges, but today it duplicates the facade/lifecycle boundary and makes consent/commitment ownership harder to follow. A pure local helper inside `memory_projection.py` is acceptable; a separately instantiated authority service is unnecessary.

Do not call private query fields/helpers from the owner reader, duplicate child consent checks in owner code, construct another consent/commitment/auth service, or treat `MemoryReadContext` as a browser session credential.

There is one source-grounded addition to the earlier seam note: exact direct-action pending counts require the existing `ActionMemoryRuntime.action_proposals` as well as `memory_queries`. The indexed `action_proposals.subject_id` is the actor, and the direct delete target version is inside its authenticated encrypted draft. Counting its SQL rows by resource ID alone is not exact.

## Shared authorization API

Keep the three public in-UoW signatures and add only the purpose/result vocabulary:

```python
MemoryProjectionPurpose = Literal[
    "recall", "profile_export", "single_export", "owner_browser"
]
MemoryVisibility = Literal["body", "opaque", "none"]

@dataclass(frozen=True, slots=True)
class MemoryConsentAssessment:
    state: Literal["current", "blocked", "unavailable"]
    reason: Literal[
        "verified_child_authority", "missing_child_authority",
        "stale_child_binding", "current_child_consent_required",
        "invalid_child_audience", "no_applicable_summary_source",
        "not_visible",
    ]
    receipt_id: UUID | None
    receipt_expires_at: datetime | None

@dataclass(frozen=True, slots=True)
class MemoryProjectionAuthorization:
    visibility: MemoryVisibility
    metadata: MemoryReadMetadata
    context: MemoryReadContext
    purpose: MemoryProjectionPurpose
    checked_at: datetime
    consent: MemoryConsentAssessment
    current_subject_authority_generation: int
    current_guardian_generation: int | None
    current_owner_generation: int | None
    # Derived read-only properties:
    # may_read_body -> visibility == "body"
    # current_child_consent_receipt_id -> consent.receipt_id

async def load_metadata_in_uow(
    self, uow: IdentityUnitOfWork, memory_id: UUID
) -> MemoryReadMetadata | None: ...

async def authorize_metadata_in_uow(
    self, uow: IdentityUnitOfWork, metadata: MemoryReadMetadata,
    context: MemoryReadContext, *, purpose: MemoryProjectionPurpose,
    now: datetime,
) -> MemoryProjectionAuthorization: ...

async def read_authorized_body_in_uow(
    self, uow: IdentityUnitOfWork,
    authorization: MemoryProjectionAuthorization, *, now: datetime,
) -> MemoryRecord | None: ...
```

These are internal dataclasses, not registered wire contracts. Add exact-type/closed-value/UTC validation, including rejection of booleans as integers, invalid purpose/outcome combinations, impossible consent state/reason/receipt combinations, and invalid generations. Zero subject generation is permitted only for NONE before an active target is established. A current assessment requires an exact verified receipt and complete current record binding; its expiry is the exact receipt expiry, including null for an unbounded receipt. Blocked/unavailable carries neither receipt field and makes no claim of current receipt authority. Existing `MemoryReadContext` and signed authority models are frozen contracts; nevertheless revalidate them strictly at public boundaries to reject constructed invalid objects. Decisions are expected snapshots and convey no bearer authorization.

Owner-browser evaluation first requires the real current owner relation through `current_memory_owner_generation`, in addition to the owner adapter's passkey session checks. The purpose is selected in trusted code, never from filters, token plaintext controlled by the caller, or a request field. Other purposes continue to return only BODY/NONE.

Within the household and current-active-target gate, the owner matrix is:

| Record case | Owner-browser result | Consent summary |
|---|---|---|
| Own adult private; eligible adult shared; adult policy | BODY | unavailable: no applicable summary source |
| Another adult private or an invalid adult ordinary audience | OPAQUE | unavailable |
| Child with exact current authority, owner is current guardian, guardian_child | BODY | current |
| Child with exact current authority and explicit child-safe household_all | BODY | current |
| Child policy with exact current authority and actual current owner | BODY | current |
| Child with current full authority but owner outside its guardian_child body audience | OPAQUE | current |
| Child missing legacy proof, known missing/revoked/expired consent, stale guardian/generation/receipt binding, invalid unsigned legacy child audience | OPAQUE | blocked |
| Child working; missing/deleted/cross-household row; inactive/revoked target | NONE | internal only |
| Record/receipt HMAC fault, contradictory signed metadata/evidence, malformed persisted values, missing required verifier, unexpected service error | raise unavailable | no returned object |

Treat historically child-bound records as child-governed even if the current profile class changed. A changed class outside current eligible K2/N1 membership never creates an adult bypass. Child-safe evidence absent from an otherwise present malformed signed authority is an integrity error, not an opaque downgrade; a legacy missing authority row remains the documented blocked opaque case. For child policy, all child checks precede the owner-only policy branch. Adult policy retains its established audience override.

Reuse the existing exact receipt service and its narrow known-denial handling. Its known `current_consent_required` and `current_primary_guardian_consent_required` failures map to blocked. `consent_receipt_hmac_invalid`, unexpected denials, and service failures propagate as unavailable. Do not use the older catch-all consent helper. Do not synthesize adult `current`, annual review dates, `review_due`, or `stale` without a persisted authoritative source. The DTO's unavailable state is the truthful adult summary, not a BODY denial.

Expiry checks become purpose-specific in BOTH metadata authorization and exact-body SQL: `owner_browser` accepts retained expired rows; every recall/export candidate query and metadata/body guard retains `valid_until IS NULL OR valid_until > now`. Future creation/update timestamps remain ineligible. The body method still fresh-reloads the exact metadata and authority, checks body eligibility, selects the exact bound row, parses all typed content, and checks the final claim. A supplied authorization object cannot bypass any of these steps.

## Reader, dependency ownership, and transaction phases

New focused adapter files:

- `adapters/sqlcipher/owner_memory_views.py`: owner context validation, UoW choreography, list/detail entry points, calls to the canonical reader, final revalidation, closed DTO conversion.
- `adapters/sqlcipher/owner_memory_tokens.py`: authenticated detail locator, filter-bound cursor, and non-resolving opaque content references.
- `adapters/sqlcipher/owner_memory_snapshots.py`: body-free candidate SQL and exact pending-work facts. SQL callbacks return immutable scalar tuples/JSON; strict models are reconstructed outside the SQL worker, preserving the existing facade allowlists.

Use the existing `OwnerMetadataAuthority` protocol (the real production implementation is `ProductionOwnerPasskeyAuthService`) and existing exact validation conventions. Small private helpers may avoid repeated validation within this reader without changing unrelated profile/backup readers.

```python
class SqlOwnerMemoryReader:
    def __init__(
        self, *, household_id: UUID,
        async_uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort,
        keys: Task1IdentityKeyBundle, authority: OwnerMetadataAuthority,
        memory_queries: LocalMemoryQueryService,
        action_proposals: ActionProposalService,
    ) -> None: ...

    async def memory(
        self, context: OwnerRequestContext, memory_handle: str
    ) -> MemoryView: ...

    async def memories(
        self, context: OwnerRequestContext, filters: MemoryFilter
    ) -> MemoryListView: ...
```

Each phase requires the exact `OwnerRequestContext`/`AdminSessionPrincipal`, strict principal fields, configured household, loopback-only mode, and equality of `authority.require_current_in_uow(uow, context, now)` to the supplied context. Also enforce `authenticated_at <= now < min(idle_expires_at, absolute_expires_at)` using a fresh clock value. The authenticated actor IDs are then used to construct `MemoryReadContext`; they are never accepted directly from browser fields. Every read UoW rolls back and performs no writes or session refresh.

Detail phases:

1. Fresh session-checked metadata UoW: open locator; load exact ID/version/subject metadata; authorize `owner_browser`; collect safe pending facts for BODY/OPAQUE. NONE fails uniformly. Do not select any memory/proposal `content_json` on NONE/OPAQUE paths.
2. BODY only: a new session-checked UoW invokes `read_authorized_body_in_uow` with fresh time. It reauthorizes before selecting the body. Missing/stale body is unavailable. Convert the complete allowed content; never use conversion failure as an opaque fallback.
3. Fresh final UoW for both outcomes: recheck session, exact metadata, full decision/consent/generations (excluding `checked_at`), and supplemental facts. Any changed authority/metadata/pending facts invalidates this attempt. Recheck session at the end with current time, require the assessed current receipt and counted pending proposals still within their captured time bounds, and construct the final common DTO fields (including active/expired state) using that time. Return only after rollback. Preserve the input handle byte-for-byte in the detail result, as required by `require_exact_owner_memory_read`. Existing route wrapper performs its additional fresh owner-context check.

The immutable fields compared at phase 3 include visibility, exact current receipt, guardian generation, subject authority generation, and owner generation, not just `may_read_body`. No body is retained across requests. As with existing export boundaries, database-backed final revalidation establishes the final read snapshot; it does not promise cancellation after a response has been serialized or sent.

List never calls the body method, even when the decision is BODY. Its selection produces only OPAQUE DTOs. Read one metadata snapshot with fresh session checks at start/end; then perform a fresh final selection from the original request boundary and compare the returned metadata/decision/pending fingerprints and the extra eligible row establishing continuation. If the final result differs, fail uniformly for retry; do not return a truncated page or a cursor whose lookahead became hidden. This second metadata selection also catches rows that change from filtered/denied to eligible between phases. Use final fresh time for lifecycle/consent; expiry crossing a filter boundary must be detected. During a selection capture the earliest future time at which an assessed candidate's consent, pending work, or lifecycle/filter result can change, including candidates that currently do not match. If that boundary passes before the phase's final fresh session/time check, fail for retry rather than return stale matching/count/cursor facts. This also prevents a long scan from treating a receipt checked near its start as indefinitely current.

## Opaque token design

Use local stateless cryptography following `owner_profile_cursor.py`, so reads require no token table, migration, or write. Do not repurpose the approval locator table or an approval handle.

`OwnerMemoryTokenCipher(source_root: bytes, *, source_key_id: str, household_id: UUID)` is constructed from `keys.profile.root_key/key_id`, matching the existing owner profile-cursor root ownership. Require an exact 32-byte root and the existing source-key-ID grammar. Derive separate 32-byte keys with HKDF-SHA256, salt `b"TunTun/owner-memory/key-split/v1"`, and four distinct info values:

| Function | HKDF info | Authenticated purpose |
|---|---|---|
| Detail locator AEAD | `b"TunTun/owner-memory-handle-aead"` | `owner.memory.detail.handle.v1` |
| List cursor AEAD | `b"TunTun/owner-memory-cursor-aead"` | `owner.memory-list.cursor.v1` |
| Related profile HMAC | `b"TunTun/owner-memory-profile-ref-hmac"` | `owner.memory.content.profile-ref.v1` |
| Participant HMAC | `b"TunTun/owner-memory-participant-ref-hmac"` | `owner.memory.content.participant-ref.v1` |

Common canonical authenticated scope: purpose, source key ID, household ID, actual owner subject ID, admin session ID, owner generation, profile version, session version, authenticated_at, absolute_expires_at, access_mode, and lan_origin_generation. Preserve the existing cursor decision not to bind a moving idle-expiry timestamp: require fresh current-session equality/window instead. Never accept LAN context in this slice. Key change, session change, owner handover, profile/session version change, or purpose substitution invalidates tokens. There is no token grace window beyond the current session.

```python
@dataclass(frozen=True, slots=True)
class MemoryHandleTarget:
    memory_id: UUID
    subject_id: UUID
    version: int

@dataclass(frozen=True, slots=True)
class MemoryPageBoundary:
    created_at: datetime
    memory_id: UUID

def seal_memory(context: OwnerRequestContext, target: MemoryHandleTarget) -> str: ...
def open_memory(context: OwnerRequestContext, handle: str) -> MemoryHandleTarget: ...
def seal_cursor(context: OwnerRequestContext, filters: MemoryFilter,
                boundary: MemoryPageBoundary) -> str: ...
def open_cursor(context: OwnerRequestContext, filters: MemoryFilter,
                cursor: str) -> MemoryPageBoundary: ...
def profile_ref(context: OwnerRequestContext, parent: MemoryHandleTarget,
                profile_id: UUID) -> str: ...
def participant_ref(context: OwnerRequestContext, parent: MemoryHandleTarget,
                    participant_id: UUID) -> str: ...
```

The above are methods of `OwnerMemoryTokenCipher`; syntax illustrates signatures, not an implementation.

Memory handle encoding: AES-256-GCM, fresh 12-byte random nonce, 16-byte tag; plaintext is version byte 1 + memory UUID bytes (16) + target subject UUID bytes (16) + positive 8-byte big-endian memory version. Use `memh_v1_` followed by canonical unpadded uppercase Base32 of nonce+ciphertext+tag. The 41-byte plaintext produces 69 raw bytes/111 Base32 characters, total 119 characters: inside the current 128 bound and its alphabet. Ordinary URL-safe Base64 is unsuitable for memory handles because their regex forbids `-`. Enforce exact length, grammar, decoded lengths, version, canonical re-encoding (including unused tail bits), and valid version domain on open. No canonical UUID is exposed by encoding without encryption.

Cursor: same AEAD shape with its separate key and purpose, 44-byte plaintext (version byte + 27-byte canonical UTC creation time + 16-byte UUID), yielding the existing 96-character unpadded URL-safe Base64 shape. Its AAD additionally binds normalized COMPLETE `MemoryFilter` except cursor and order `created_at,memory_id:asc:v1`. Normalize set-like tuples by sorting; preserve nulls; normalize every datetime to UTC; bind profile, kinds, states, sensitivity bands, consent health, all four time bounds, limit, and sort. Changing limit or any meaningful filter rejects the cursor; equivalent order/timezone representations have the same scope. Do not reuse profile cursors.

Related reference tokens are non-resolving pseudonyms: prefix `profh_v1_` or `parth_v1_` plus the full 32-byte HMAC-SHA256 hex digest over canonical common scope, parent memory ID/subject/version, and referenced UUID. This is 73 characters and fits the DTO alphabet/bounds. They carry no route authority and need no resolver. Separate keys/purposes prevent a participant token from becoming a profile token; parent/session binding prevents cross-record or cross-session correlation. Same input within the exact parent/session has the same ref. Never expose labels or raw related IDs as a conversion convenience.

All invalid/tampered/wrong-scope/stale handles, stale versions, unknown/hidden/deleted targets, and genuine source failures retain the existing uniform `503 owner_read_unavailable` endpoint behavior. Do not introduce a 404-vs-503 existence oracle. Internal errors may be classified without logging plaintext IDs, body, token, or authority material.

## Exact metadata facts and pending work

`MemoryReadMetadata` already supplies kind, creation/update/expiry, sensitivity, and exact scope/version. Do not infer storage from ciphertext length, related count from body structure, or review date from `default_memory_lifecycle`; the latter contains annual intentions not persisted review evidence.

```python
@dataclass(frozen=True, slots=True)
class MemoryPendingFacts:
    pending_erasure: bool
    pending_lifecycle_actions: int  # exact 0..64, never saturated
    next_change_at: datetime | None  # earliest relevant future start/expiry, internal only

async def load_memory_pending_facts_in_uow(
    uow: AsyncUnitOfWork, metadata: MemoryReadMetadata, *, now: datetime,
    action_proposals: ActionProposalService,
) -> MemoryPendingFacts: ...
```

Call this only after a BODY/OPAQUE decision and inside its owner-authorized UoW. It returns immutable safe facts, never proposal content/reason/provenance. Pending means persisted open work bound to this current version; it is not a claim that a grant exists or that the operation would execute under today's mutation policy. This distinction avoids adding another approval engine.

Existing sources and exact query semantics:

1. `memory_proposals`: select only scalar identity/scope/status/operation/target/version/time columns, for exact `household_id`, `subject_id`, `target_memory_id`, `expected_memory_version = metadata.version`, `status = 'pending'`, `created_at <= now < expires_at`, and operation `replace` or `delete`. These are current open proposals affecting this record, keyed as `('memory_proposal', proposal_id)`. Their stored subject is the target subject. Create proposals have no current record target and do not count. Delete contributes pending erasure; replace contributes only pending count. No `content_json`, reason, commitments, or receipt IDs are selected. Known out-of-scope/old-version/expired rows do not contribute; malformed selected metadata makes the source unavailable.
2. Direct `action_proposals` for `action_name = 'memory.delete'`, `resource_type = 'memory'`, resource ID equal to the memory ID, household equal, pending status, created/not-expired bounds: retrieve candidate IDs only, then call the EXISTING `ActionProposalService.reload_validated_in_uow`. This reuses authenticated envelope opening, binding comparison, and persisted provenance checks. Require exact `MemoryActionDraft`, exact delete-only shape, exact draft target subject/memory/version, exact household/resource binding, and the same current pending/time facts. This draft has no claim/content field populated; no memory/proposal body is loaded. A valid candidate targeting a different subject/version is excluded; contradiction between authenticated draft and persisted indexed projection is unavailable. Do not compare the indexed action actor to the memory target subject. Qualifying direct delete contributes one `('action_proposal', action_id)` and pending erasure.
3. `memory.approve/edit_approve/reject` acts on the memory proposal, not directly on the record. Do not count its ceremony again: the open underlying replace/delete proposal is counted once. `memory.propose` does not count before its open memory proposal exists. `memory.export` is not lifecycle work. In current `MemoryActionDraft`, `memory.expire` targets `proposal_id_ref` and its proposal version; it is NOT evidence of expiry of an approved record, so it is not treated as a direct memory expiry action.

Compute exact distinct count across the two disjoint namespaces. It is valid to stop with failure upon finding the 65th qualifying distinct item; returning 64 or zero would be untruthful. Do not truncate candidates before exact version/subject filtering, since many unrelated/stale direct actions may precede a qualifying one. Use bounded SQL batches and one consistent read transaction. The count is an administrative pending-work fact, not the result of executing or reauthorizing those mutations. Future record-edit/expiry action formats must explicitly extend this source when they exist; their UI names are not a source today.

The predicates above define count eligibility. To populate internal `next_change_at`, also inspect otherwise matching non-expired pending rows whose creation time is in the future, and retain their earliest future creation boundary as well as counted rows' earliest expiry. They do not yet contribute a count or pending erasure. Candidate memory metadata similarly contributes any future creation/update eligibility boundary to the selection's time guard. These guards never appear on the wire.

Projection: `state = pending_delete` if pending_erasure, otherwise expired if stored `valid_until <= now`, otherwise active. Never emit suspended absent evidence. Expired/pending-delete combinations use pending_delete precedence and retain the exact past expires_at. Emit `review_at = None`, `storage_band = unavailable`, `related_count_band = unavailable`, exact pending facts, consent assessment mapping, and `next_review_at = None`. Sensitivity bands are public/household→low, personal→personal, sensitive/restricted→high. A stored expiry preceding creation cannot satisfy the present DTO: report unavailable, do not repair/crop history or silently omit the row.

## Safe filters and exact pagination

Order ascending by `(created_at, memory_id)` using canonical stored UTC strings and UUID text. A cursor boundary is always the last RETURNED eligible item, never the last scanned or denied row. Treat pagination as a live keyset view: it does not freeze an old authorization/time snapshot across requests. Replacements do not change creation ordering; newly inserted records behind the boundary are naturally outside a later page.

Select body-free candidate IDs in batches of 128 using household + non-deleted + active/unrevoked target JOIN and the strict keyset predicate `created_at > boundary.created_at OR (created_at = boundary.created_at AND memory_id > boundary.memory_id)`. Stable safe predicates (profile, kind, stored creation/expiry bounds, sensitivity band mapping) may be pushed into SQL. Reload metadata through the public canonical API and authorize each candidate; do not turn the candidate SELECT into another authority policy.

The snapshot helper's exact worker boundary is `select_memory_candidate_rows(tx: UnitOfWorkProtocol, household_id: UUID, filters: MemoryFilter, boundary: MemoryPageBoundary | None, *, batch_size: int = 128) -> tuple[tuple[str, str], ...]`, returning `(memory_id, created_at)` canonical scalar pairs. The adapter reconstructs UUID/time values after worker handoff and advances an internal scan boundary from those rows. This internal boundary never becomes a response cursor unless that exact row is the last returned eligible item.

Filter semantics are explicit internal choices consistent with field names: empty tuple means no restriction; tuples are OR within one field, fields are AND; `created_after` is `created_at > x`, `created_before` is `< x`, `expires_before` is non-null expiry `< x`, `review_before` requires an authoritative non-null review `< x` (none exist today). All times compare UTC instants. State and consent filters apply to the exact projected safe metadata, not raw audience, precise sensitivity, body text, reason, or hidden authority IDs. An unavailable summary can match only the unavailable filter. `suspended` alone and `review_before` yield a valid empty result with no cursor in the current schema. Unknown/inactive/cross-household profile filters likewise cannot reveal records.

Scan until finding `limit + 1` eligible, filter-matching items, or true candidate exhaustion. NONE rows and nonmatching rows do not contribute to count, output handle, cursor boundary, or has-more. Do not stop merely after `limit + 1` raw rows. Emit the first limit opaque rows; emit next_cursor iff the extra eligible row exists, sealing the last returned row's boundary. Zero eligible rows means empty tuple and no cursor. With only denied/nonmatching rows after the last returned item, next_cursor must be null. Do not mint tokens for NONE or the extra lookahead item.

Keep at most one candidate batch and limit+1 safe fingerprints in memory. There is no correctness-preserving fixed raw-row scan cap; if a resource/time budget interrupts selection, return unavailable, never a partial success or speculative cursor. No total-count field is added. Final re-selection follows the same algorithm and original request boundary so authority/filter changes among earlier denied rows cannot be missed. Ordinary keyset changes across separate requests remain live-view behavior, not snapshot isolation.

## Full content conversion

After BODY authority, exact-dispatch the parsed `MemoryRecord.content` type to the existing closed `MemoryContentView` variant in `api/identity_memory_dtos.py`; instantiate the strict variant and let its current constraints enforce compatibility. Do not use generic raw model dumps as a wire projection.

| Stored variant | Authorized body conversion |
|---|---|
| WorkingContent | state_summary and complete ordered unresolved_intents |
| EpisodicContent | complete event_summary, occurred_at, ordered participant IDs mapped through participant_ref |
| SemanticContent | subject, predicate, object unchanged |
| PreferenceContent | category, key, full value, strength_micros unchanged |
| ProceduralContent | complete name, all steps in order, nullable tool_label |
| RelationalContent | subject_id and object_subject_id through profile_ref; exact relation and nullable note |
| PolicyContent | key and complete strict string/bool/int value; preserve bool versus int |

The API models are narrower than stored contracts in several places: non-empty/control-free text, duplicate working intents, and bounded policy string length. Empty/unsupported/control-bearing or over-limit values make detail unavailable, with no truncation, coercion, dropping of participants/steps, replacement labels, or opaque fallback. Missing labels for related IDs do not matter: their authorized content references become opaque pseudonyms without loading profile names. Invalid UUID/content types fail parsing. Six durable kinds must succeed for valid child body authority; adult working adds the seventh. Opaque list/detail never uses this conversion or accesses content.

## Composition and independently reviewable boundaries

`build_owner_read_ports` gains exact `memory_queries: LocalMemoryQueryService` and `action_proposals: ActionProposalService` keyword dependencies. Validate both, construct one `SqlOwnerMemoryReader` with `auth.sessions`, and bind `memory_reader=reader.memory`, `memory_list_reader=reader.memories`. Its caller supplies `action_memory.memory_queries` and `action_memory.action_proposals`. Existing auth composition still requires all five auth slots to be the same real `ProductionOwnerPasskeyAuthService`. Leave approval_list_reader unchanged. Update composition fixtures explicitly rather than constructing a fake fallback reader when these dependencies are missing.

The implementation plan assigns these independently reviewable boundaries:

1. **Canonical decision/expiry owner:** `memory_projection.py` and its existing integration tests. Deliver one tri-state/typed-consent API with complete child and current-owner authority, specific browser expiry, and unchanged recall/profile/single-export behavior. Tests reject constructed decisions, child policy bypass, stale receipt/generation, signed corruption, and any body SQL on denied paths. Existing `tests/integration/memory/test_child_memory_projection.py` and export suites are regression anchors.
2. **Token and safe supplemental metadata owner:** the new token/snapshot modules. Verify exact token lengths/alphabet/round-trip, AEAD/HMAC purpose and session isolation, canonical filters, unknown/stale token behavior, exact current-version pending queries, actor-versus-target distinction, no ceremony double count, zero/64/65 boundaries, and absence of `content_json`/reason selection. Pending direct-delete tests must use actual authenticated stored action proposals, not hand-asserted action projection fields.
3. **Owner reader owner:** the new view module and focused integration tests. Test all valid content variants; current owner self/other-adult/guardian/non-guardian child cases; metadata-only list; expired retained detail; body conversion failure; all filters including unavailable and strict time equality; long denied runs; equal timestamps; exact final-page/no-cursor behavior; altered filters; count overflow; and every phase race. Use real SQL statement observation for memory and proposal bodies, and introduce session/owner/target/consent/guardian/version/delete/pending changes between UoWs. Test final selection changes in formerly denied rows as well as returned/lookahead rows.
4. **Composition and route acceptance owner:** `bootstrap/owner_read_views.py`, `bootstrap/owner_mutations.py`, existing unit composition and `tests/integration/storage/test_owner_read_runtime.py` patterns, with a focused production-memory read integration. Use a private synthetic SQLCipher DB, actual production owner session authority, and valid writer-produced child record authority. Prove runtime identity sharing and route result validation/uniform failures in process. This does not require or authorize a listener, installed DB, real credentials, or browser release.

Use the focused tests and real-session/child-writer harnesses named in the companion implementation plan. The final source gate and baseline preservation must precede implementation.

## Genuine unresolved policy and explicit limitations

No new privacy decision is required for this bounded current-active-profile slice. Historical inactive/revoked-profile administration, quarantine/recovery disclosure, new per-record sensitivity policy, and new guardian access to an old claim during reapproval remain separate decisions outside it. Existing supplied-new-claim reapproval work is not replaced by this reader.

Technical gaps now made concrete are the tri-state/consent result, browser-only expiry, exact authenticated tokens, exact pending-action source, safe paging, all-kind DTO conversion, and the two production read bindings. The current DTO cannot express unavailable pending counts or an expiry earlier than creation; this draft chooses uniform unavailable for those representability failures, preserving the accepted closed wire contract. Performance of two exact metadata selections over many denied rows is a measurable implementation tradeoff; optimize only with evidence while preserving complete filtering/lookahead and final authority checks.

The list has no profile ID in each opaque DTO; filtering by profile remains a caller-supplied scope, not permission to add a profile identifier to opaque rows. Reference pseudonyms are display references only. Memory handles are read locators only, not mutation grants or authorization to export expired records. Future mutation/export consumers must perform their own exact current authority checks under their own purpose.

## Narrow source-check addendum — consent time guards and token scope

This addendum corrects the earlier draft's assumption that every candidate's next consent transition can already be obtained from the current consent API.

**Consent negative results have no transition evidence today.** `ConsentService.require_current_in_uow` (`services/identity/consent.py:381`) returns a full `ConsentReceipt` only on success. `ConsentDenied` is an empty `RuntimeError` subclass (`:58`). Missing, revoked, future-created, and expired receipts all raise the same `current_consent_required` before receipt HMAC validation. The shared projection catches that reason and receives no receipt or timestamps. Consequently, neither its current result nor the proposed `MemoryConsentAssessment.receipt_expires_at` supplies `next_change_at` for an initially blocked future-created receipt. Repeating a final selection can detect a transition between selections but cannot establish that a blocked candidate will remain blocked during the final scan. An adult unavailable summary is time-stable under this slice's absent summary source; missing verifier/service evidence must raise unavailable, not pretend to be a stable empty temporal result.

The underlying facts do exist: `ConsentReceipt.created_at`, `expires_at`, `granted`, identity/scope/purpose, guardian fields, and receipt HMAC (`domain/profile.py:95`). `SqlConsentReceiptRepository.latest` (`adapters/sqlcipher/identity_repositories.py:882`) selects the greatest `created_at` without an as-of-time filter. A future latest receipt therefore blocks currentness until that creation time; the service does not fall back to an older receipt. The owner adapter must not query `latest` itself to reconstruct this authority or infer a trusted transition from unverified negative-receipt metadata.

If the authoritative spec retains the complete elapsed-scan guard, a real typed API must first be added to the EXISTING `ConsentService` and its shared verifier protocol, with shared verification internals, for example:

```python
@dataclass(frozen=True, slots=True)
class ConsentCurrentAssessment:
    current_receipt: ConsentReceipt | None
    denial_reason: Literal[
        "current_consent_required", "current_primary_guardian_consent_required"
    ] | None
    next_change_at: datetime | None

async def assess_current_in_uow(
    self, uow: IdentityUnitOfWork, subject_id: UUID,
    purpose: ConsentPurpose, now: datetime,
) -> ConsentCurrentAssessment: ...
```

This is a proposed API, not an existing callable. Keep subject/purpose eligibility, receipt authenticity, household/guardian validation, and failure classification inside the one consent authority. A successful assessment contains the exact receipt and its future expiry, if any. An authentic, otherwise eligible latest granted receipt whose creation is future supplies that creation time as the conservative next change, without claiming it is current. Missing, non-granted, already-expired, or fixed guardian mismatch has no time-only transition in the current DB snapshot. Integrity/unavailable/unexpected failures raise; null must mean no known time-only transition after complete assessment, never “the source was not consulted.” Existing `require_current_in_uow` must retain its public behavior; share the verification logic rather than implementing another verifier in the projector.

The shared memory decision also needs an internal `next_change_at: datetime | None` independent of whether it returns BODY/OPAQUE/NONE. It combines the consent assessment with metadata/current-binding time boundaries and carries it for nonmatching candidates. The owner scan consumes this field; it cannot manufacture it from a blocked summary or current-receipt expiry alone. A metadata-authority failure that remains blocked regardless of consent time needs no consent call merely to populate a speculative transition. This is a real additional internal API dependency if the full guard is required; the earlier draft did not make that dependency explicit.

**Filter sort correction.** `MemoryFilter` (`api/identity_memory_dtos.py:177`) has NO sort/order field. Bind every actual non-cursor filter field plus the fixed server constant `order = "created_at,memory_id:asc:v1"` in cursor AAD. Earlier references to binding/changing “sort” mean that constant's versioned scope; they do not authorize adding a request sort field. Its four time filters are exactly created_after, created_before, review_before, and expires_before.

**Token arithmetic confirmed.** Memory plaintext 1+16+16+8 = 41 bytes; nonce+plaintext+GCM tag = 12+41+16 = 69; unpadded Base32 is 111 characters, plus the 8-character memh_v1_ prefix = 119. Cursor plaintext 1+27+16 = 44 bytes; envelope 12+44+16 = 72; unpadded Base64URL = 96 characters. Profile/participant references use a 9-character prefix plus 64 hex characters = 73. Canonical decoding/re-encoding and unused Base32 tail-bit checks remain necessary. Encode memory version as a positive integer within the existing contract safe-integer domain (at most 2**53-1), rejecting bool and overflow rather than introducing a larger wire domain.

`storage_time.utc_storage` converts aware timestamps to UTC and formats `%Y-%m-%dT%H:%M:%S.%fZ`; `parse_utc_storage` rejects representations that do not round-trip. Require the cursor boundary encoding to be exactly 27 ASCII bytes, as the existing profile cursor does. Normalize all four filter timestamps and principal authenticated/absolute-expiry timestamps through the same function before canonical AAD serialization, retain explicit nulls, and reject non-round-trippable representations. Fixed UTC-normalized AAD makes equivalent timezone representations share scope; it does not permit local-time or floating timestamps.

## Root decisions and binding implementation constraints

The source-check addendum above is normative and overrides the earlier omission:
implement ConsentCurrentAssessment and ConsentService.assess_current_in_uow as part
of the canonical reader task. Add next_change_at to MemoryProjectionAuthorization.
Keep one consent authority and shared private subject/receipt verification helpers.
For owner-browser evaluation, require the new typed assessment method; no fallback
to assumed time-stable denial. Other purposes retain their existing require-current
behavior. Existing require_current_in_uow error ordering/return behavior remains
compatible, including current_consent_required for absent/non-granted/future/expired
receipts before its existing authenticity check. The new assessment authenticates
any receipt whose facts it reports, including blocked future receipts, and rejects
integrity errors; ordinary temporal blocking never masks corrupt assessment data.
Share validation code without broadening current-consent acceptance.

Assessment exact invariants: current_receipt and denial_reason are exclusive;
current means the exact eligible receipt at now, next_change_at its future expiry
or null; blocked has one of the two documented denial reasons and no current receipt.
An authentic otherwise-current future-created granted latest receipt has creation
as its next change. Missing, revoked/non-granted, already-expired or fixed guardian
mismatch cannot become current through time alone in the snapshot. Their boundary
is null. Unexpected purpose/profile/authority failures still raise. The public
assessment result and every derived snapshot use strict immutable fields; each
consumer revalidates after await. No read performs consent/session writes.

The cursor binds every ACTUAL non-cursor MemoryFilter field and the fixed server
order; there is no request sort field and none is added. Versions remain positive
exact integers <= 2**53-1. Token encodings/lengths above are verified against the
existing DTO grammar. Storage/pending/consent facts are never guessed.

No Git writes, dependency installation/download, real listeners, browser/service
processes, SSH, VPN changes, robot/provider/recording, installed DB, Keychain or
credentials. Existing local tools, in-process tests/fake transport, private synthetic
SQLCipher and ephemeral test P256 authenticators only. Preserve all dirty work and
exact existing worker-facade restrictions. Use apply_patch for source/docs/tests;
generators/formatters are allowed. No schema or wire contract change is required.

Root design self-review: source assumptions checked against current projection,
ConsentService, MemoryFilter, opaque DTOs, profile-cursor implementation and actual
owner composition. The completed child-writer gate is a dependency, not a reason
to redispatch its tasks. Current-active-profile-only scope does not retire remaining
historical administration, approval discovery, mutations, UI, identified recall,
installed owner transport or physical acceptance requirements from the full goal.

## Source-proven action row handoff correction

The real Task3 regression with129 authenticated stale direct deletes before a
qualifying row exposed captured-source retention exhaustion: the registered
SqlActionProposalRepository.lock returned a mutable mapping through run_sync,
which retains its keys/values until transaction unlock. The existing4096 limit
is intentional and must not be raised, bypassed or reset. Exact bytes is already
an atomic permitted worker value; this correction changes transport, not trust.

Root compared two implementations with an independent source review. A local
memory-only repository/UoW shim proved scalar transport solves the problem, but
introduces an incomplete casted protocol and private row-parser coupling. The
selected implementation instead changes the existing registered repository's
lock handoff to bounded bytes-or-None, with strict tagged JSON packing/unpacking
colocated with _proposal_from_row. The exact existing SELECT, missing-row KeyError,
row validator, real AsyncUnitOfWork and canonical action reload/authentication stay
in place. No second repository, verifier, new public API, schema or wire contract.

The codec permits exact null/string/integer and bytes-like database scalar inputs;
reject Boolean-as-integer and unsupported objects. Its ASCII JSON representation
uses unique string keys, closed tags and validated base64, with a1,000,000-byte
maximum. Decode rejects malformed/truncated/empty/oversized values, duplicate keys,
unknown tags and wrong exact field types. Existing _proposal_from_row still owns
UUID/time/blob/scope/commitment reconstruction and validation. Do not deserialize
pickle or general objects. Only lock needs the changed handoff; unrelated repository
operations and facade/retention rules remain untouched.

Task3 ownership expands only to action_repositories.py and its existing focused
tests/integration/actions/test_action_repository.py. Keep codec/repeated-lock tests
there, and retain the real authenticated >128-stale pending test through the actual
registered facade and injected ActionProposalService. Both memory-proposal and
direct-action SQL scan in128-row keyset batches to true exhaustion or exact65th
qualifier failure; future matching rows still contribute transition boundaries.
No task accepts partial counts or relaxes any current authorization requirement.

This is a small internal correction under the user's standing authorization.
Root source/independent review found no new product/privacy/authority decision.
The experimental owner-memory repository/UoW shim must be removed before review.

## Source-checked memory result boundary correction

The existing owner memory wrappers check exact top-level/list-item types and
handle binding, but these checks do not guarantee nested DTO validation for an
already-constructed Pydantic instance. ContractModel does not request instance
revalidation; FastAPI response validation is therefore not the required complete
malformed-successful-result boundary. The source check is recorded in
.superpowers/sdd/owner-memory-route-validation-check.md.

Task5 adds memory-only strict reconstruction after the existing structural
allowlists and before the existing final owner-context check: dump Python values
with serializer warnings as errors, reconstruct the exact expected memory DTO
strictly, require equality without silent repair, recheck locator/list structure,
and return the reconstructed object. Ordinary conversion/access/validation errors
map to503 owner_read_unavailable without result/error leakage. Final auth rejection
retains401; syntactically invalid request paths retain422. Other read routes and
global model/schema settings remain unchanged. The additional two-file ownership
and TDD/covering instructions are in owner-memory-route-boundary-fix-brief.md.

This is an internal completion of the accepted result-validation requirement under
the user's small-change authorization; it does not add a privacy or product policy.
