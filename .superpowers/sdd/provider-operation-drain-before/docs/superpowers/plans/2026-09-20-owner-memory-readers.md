# Owner Memory Readers Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Root reviews this plan before dispatch. This document authorizes no implementation before the prerequisite gate.

**Goal:** Wire actual current-owner memory list/detail reads to the existing memory authority, returning metadata-only lists and complete authorized bodies or opaque administration for exact detail handles.

**Architecture:** Extend the existing canonical memory projector and consent service; preserve their ownership of all child/receipt/current-owner authority. Separate authenticated tokens, scalar SQL snapshots/pending facts, transaction choreography/content conversion, and production composition. Detail uses fresh metadata/body/final transactions; list uses two complete metadata selections with temporal guards and exact eligible lookahead.

**Tech Stack:** Python 3.12, strict Pydantic contracts, immutable dataclasses, existing SQLCipher/SQLAlchemy async UoWs, cryptography AES-GCM/HKDF/HMAC, pytest/pytest-asyncio, local P256 WebAuthn test authenticators.

## Global Constraints

- Authoritative design: `docs/superpowers/specs/2026-09-20-owner-memory-readers-design.md`, including its normative consent-time addendum and Root decisions. Read it in full before implementing any task.
- Prerequisite: root completes and records the current child-memory-approved-path final gate and baseline preservation; do not redispatch or change that writer work.
- No Git writes, dependency installation/download, real listeners, browser/service processes, SSH, VPN changes, robot/provider/recording, installed DB, Keychain or credentials. Existing local tools, in-process tests/fake transport, private synthetic SQLCipher and ephemeral test P256 authenticators only.
- Preserve all dirty work and exact existing worker-facade restrictions. Use apply_patch for source/docs/tests; generators/formatters are allowed. No schema or wire contract change is required.
- All commands below run from this worktree root using existing `.venv/bin` executables; never run dependency synchronization. The explicit no-Git boundary overrides skill commit boilerplate.
- No approval-list discovery, historical inactive/revoked administration, new mutation ceremonies, public browser/listener delivery, installed/home acceptance, or full Phase1 completion claim.
- No fake successful unavailable-reader replacement, permanent opaque fallback for eligible child bodies, private query-field access, second consent authority, body-based metadata inference, or guessed review/storage/count facts.
- Owner scope comes from a current exact loopback `OwnerRequestContext`; `MemoryReadContext` is constructed internally and is not a session credential. Every read UoW rolls back, including failure paths; reads do not refresh sessions or write consent.
- Source/integrity/representation failures and invalid/stale/hidden handles preserve endpoint `503 owner_read_unavailable`. No existence oracle or plaintext body/IDs/tokens/authority material in logs.
- Versions remain positive exact integers at most `2**53-1`; reject booleans and overflow. Internal temporal fields never become new wire fields.

## Ownership and dependency map

Root review completed against the full design and current named source seams.
The consent-time dependency, fixed filter order, exact pending version fields,
current-owner composition and existing async transaction test path were verified.
The plan is ready, but implementation remains gated on child-writer acceptance.
Before dispatch, root captures a fresh owner-memory-readers dirty baseline and
records accepted prerequisite hashes; no earlier baseline is overwritten.

Only the assigned owner edits a file. Test harnesses imported from another task are read-only; do not refactor shared fixtures to make a local task easier.

Scheduling refinement under the user's parallel-work authorization: Task3 may
prepare its independent pending-action fixture/tests while Task2 review runs.
Production snapshot implementation and consumption of the token boundary types
still wait for Task2 approval. This changes no interface, policy or source ownership.

Task4 may likewise prepare its owned reader/race test fixtures and intended RED
cases while Tasks1/3 review or implementation proceeds. Its production reader
and consumption of unfinished interfaces remain gated on reviewed Tasks1–3.
This is independent test preparation, not Task4 implementation acceptance.

| Task | Exclusive source files | Exclusive test files | Starts after |
|---|---|---|---|
| 1: canonical authority/time | `apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py`; `apps/core/src/tuntun_core/services/identity/consent.py` | Existing `tests/integration/memory/test_child_memory_projection.py`; existing `tests/unit/identity/test_consent.py`; new `tests/unit/identity/test_consent_current_assessment.py`; new `tests/integration/memory/test_owner_memory_projection.py` | Child-writer gate |
| 2: tokens | New `apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py` | New `tests/unit/api/test_owner_memory_tokens.py` | Child-writer gate; independent of Task 1 |
| 3: scalar snapshots/pending | New `apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py`; narrow existing `action_repositories.py` lock row handoff | New `tests/integration/storage/test_owner_memory_snapshots.py`; existing `tests/integration/actions/test_action_repository.py` | Task 2 boundary types available |
| 4: reader | New `apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py` | New `tests/integration/storage/test_owner_memory_views.py`; new `tests/integration/storage/test_owner_memory_read_races.py` | Reviewed Tasks 1–3 |
| 5: composition/route acceptance | Existing `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`; existing `apps/core/src/tuntun_core/bootstrap/owner_mutations.py` | Existing `tests/unit/api/test_owner_read_composition.py`; existing `tests/integration/storage/test_owner_read_runtime.py`; new `tests/integration/storage/test_owner_memory_read_runtime.py` | Task 4 public interface; independent test preparation may start earlier |

No task changes `local_memory.py`, DTOs, migrations, worker-facade allowlists, writer implementation, or another owner's tests. `LocalMemoryQueryService` inherits the canonical public methods, so new owner code can import the new decision types from `memory_projection.py` without re-export edits. If actual implementation requires another file, root resolves ownership explicitly before an edit.

## Task 1: Canonical owner visibility and authoritative consent time

**Read:** both owned source files; `tests/integration/memory/test_child_memory_projection.py`; `tests/integration/memory/test_child_memory_decisions.py`; `tests/integration/memory/test_child_memory_proposal_authority.py`; `tests/identity_support.py`. Keep existing recall/export consumers as regression anchors.

**Produces:** the following exact public interface in the existing modules. Definitions below are the interface contract, with validation added by the steps that follow.

```python
# services/identity/consent.py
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

# adapters/sqlcipher/memory_projection.py
MemoryProjectionPurpose = Literal[
    "recall", "profile_export", "single_export", "owner_browser"
]
MemoryVisibility = Literal["body", "opaque", "none"]

@dataclass(frozen=True, slots=True)
class MemoryConsentAssessment:
    state: Literal["current", "blocked", "unavailable"]
    reason: Literal[
        "verified_child_authority", "missing_child_authority", "stale_child_binding",
        "current_child_consent_required", "invalid_child_audience",
        "no_applicable_summary_source", "not_visible",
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
    next_change_at: datetime | None

    @property
    def may_read_body(self) -> bool:
        return self.visibility == "body"

    @property
    def current_child_consent_receipt_id(self) -> UUID | None:
        return self.consent.receipt_id

async def load_metadata_in_uow(
    self, uow: IdentityUnitOfWork, memory_id: UUID,
) -> MemoryReadMetadata | None: ...

async def authorize_metadata_in_uow(
    self, uow: IdentityUnitOfWork, metadata: MemoryReadMetadata,
    context: MemoryReadContext, *, purpose: MemoryProjectionPurpose, now: datetime,
) -> MemoryProjectionAuthorization: ...

async def read_authorized_body_in_uow(
    self, uow: IdentityUnitOfWork, authorization: MemoryProjectionAuthorization,
    *, now: datetime,
) -> MemoryRecord | None: ...
```

- [x] Add typed assessment tests in `test_consent_current_assessment.py` using existing identity fixtures: missing, non-granted, expired/equality, current bounded/unbounded, future-created latest granted receipt, fixed guardian mismatch, wrong purpose/class, wrong household, bad HMAC, and constructed invalid receipt/result fields. Verify latest future receipt blocks without falling back to an older current receipt. Use real signed receipt construction/service fixtures for authenticity assertions.

  Assert current: `assessment.current_receipt == receipt`, `assessment.denial_reason is None`, `assessment.next_change_at == receipt.expires_at`. Assert eligible future: no current receipt, `current_consent_required`, exact future creation boundary. Assert missing/revoked/expired/fixed mismatch: documented denial, null boundary. Corrupt future receipt must raise `ConsentDenied("consent_receipt_hmac_invalid")`; legacy `require_current_in_uow` must still raise `current_consent_required` first for that same temporal case.

- [x] Run `.venv/bin/pytest tests/unit/identity/test_consent_current_assessment.py -q`; expect failure because the typed API is absent, not because imports/fixtures are broken.

- [x] Implement the dataclass validation and `ConsentService.assess_current_in_uow`; share private subject/purpose and receipt-authenticity/guardian helpers with `require_current_in_uow`. Preserve require-current's existing order (absent/non-granted/future/expired before authenticity) and exact return/error behavior. The assessment authenticates every receipt whose facts it reports, including negative temporal cases. Enforce exclusive current receipt versus documented denial, exact immutable fields/UTC, matching subject/purpose/household, no writes; unexpected authority/service errors propagate. Current boundary is future expiry; otherwise-current future receipt boundary is creation; time-stable denials have null boundary. Revalidate returned objects after awaits.

- [x] Add `assess_current_in_uow` with the exact signature above to `ChildMemoryConsentVerifierPort` in `memory_projection.py`. Add owner-browser decision tests and exact dataclass validation tests. Reject bool generations/versions, non-UTC decision dates, invalid literals, receipt fields on blocked/unavailable, current without complete exact binding, zero subject generation outside pre-active NONE, invalid purpose/visibility combinations, and constructed invalid context/authority/result objects. Keep all strict source fields checked at public method boundaries, not only construction.

- [x] Run `.venv/bin/pytest tests/integration/memory/test_owner_memory_projection.py -q`; expect missing owner-browser decision support. Then implement tri-state evaluation and derived compatibility properties. Require current actual owner generation for owner-browser before visible output; require active same-household target; child working is NONE. Adult private-self/shared/policy is BODY, other-private/invalid ordinary audience OPAQUE; adult summary is unavailable. Child missing legacy proof/stale binding/known consent denial/unsigned invalid audience is OPAQUE blocked; complete child binding outside guardian-child audience is OPAQUE current; permitted guardian-child/explicit child-safe household-all/child policy with actual owner is BODY current. All child checks precede policy override; historical child binding never becomes an adult bypass. Contradictory signed metadata or missing required child-safe evidence is an error.

- [x] Combine authoritative consent `next_change_at` with future metadata/binding creation/update boundaries even for currently NONE/nonmatching candidates. Do not call consent merely to speculate about time when fixed missing/stale authority independently blocks the record. For owner-browser require the typed assessment method with no denial fallback. For other purposes preserve require-current behavior and BODY/NONE outcomes.

- [x] Make expiry purpose-specific in both metadata and exact-body SQL. Owner-browser permits retained expired rows; recall/profile/single export retain their existing `valid_until IS NULL OR valid_until > now` guards and candidate restrictions. Body reload/re-authorize/check exact row/parse full content/verify final claim remain mandatory. Revalidate supplied authorizations before consuming them; no fabricated BODY result is a bearer capability.

  Pattern for the existing real writer fixture (`_approve`, `_make_current_owner`, `_statements`):

  ```python
  _make_current_owner(child_runtime)
  memory_id = await _approve(child_runtime)
  queries = child_runtime.runtime.memory_queries
  async with child_runtime.factory() as uow:
      metadata = await queries.load_metadata_in_uow(uow, memory_id)
      assert metadata is not None
      decision = await queries.authorize_metadata_in_uow(
          uow, metadata,
          MemoryReadContext(household_id=child_runtime.household_id,
                            actor_subject_id=child_runtime.guardian_id),
          purpose="owner_browser", now=child_runtime.clock.now(),
      )
      assert decision.visibility == "body"
      assert decision.consent.state == "current"
      assert decision.current_owner_generation is not None
      await uow.rollback()
  ```

- [x] Update existing `replace(auth, may_read_body=True)` coverage in `test_child_memory_projection.py` for the now-derived property: fabricate `visibility="body"` only where the snapshot remains structurally valid, otherwise construct invalid objects explicitly and assert rejection. Preserve the intent: both fabricated and stale snapshots cannot trigger unauthorized body SQL. Add actual SQL observation for NONE/OPAQUE/known denial/HMAC failure; assert no selected `content_json`, not merely that a mock body function was untouched.

- [x] Run `.venv/bin/pytest tests/unit/identity/test_consent.py tests/unit/identity/test_consent_current_assessment.py tests/integration/memory/test_child_memory_projection.py tests/integration/memory/test_owner_memory_projection.py tests/integration/memory/test_child_memory_consent_revocation.py tests/integration/data_lifecycle/test_memory_export_projection.py tests/integration/data_lifecycle/test_profile_export_authority_gate.py -q`. Expect all pass, including receipt replacement, expiry equality, final claim corruption, owner/guardian/subject generation changes, actual six-kind writer-produced records, and unchanged non-browser expiry exclusions. Review Task 1 before Task 4 consumes its decisions.

Task1 root gate accepted on frozenv2 after independent Spec/Quality PASS and both
Important corrections. Implementer322 covering pass; root15 correction/compatibility
pass, prior74 complementary pass; counts overlap. Sixv2 hashes stable, statics clean.
See owner-memory-readers-task-1-review-v2.md and root-verification.md. No full
owner-reader/runtime/home acceptance follows; Tasks3–5 remain incomplete.

## Task 2: Authenticated memory tokens and references

**Read:** `owner_profile_cursor.py`, `tests/unit/api/test_owner_profile_cursor.py`, `identity_memory_dtos.py`, `storage_time.py`. **Consumes:** existing exact `OwnerRequestContext`, `AdminSessionPrincipal`, `MemoryFilter`; no Task 1 dependency.

**Produces:** `owner_memory_tokens.py` exports `MemoryHandleTarget(memory_id: UUID, subject_id: UUID, version: int)` and `MemoryPageBoundary(created_at: datetime, memory_id: UUID)` as strict frozen/slotted dataclasses, plus:

```python
class OwnerMemoryTokenCipher:
    def __init__(self, source_root: bytes, *, source_key_id: str,
                 household_id: UUID) -> None: ...
    def seal_memory(self, context: OwnerRequestContext,
                    target: MemoryHandleTarget) -> str: ...
    def open_memory(self, context: OwnerRequestContext,
                    handle: str) -> MemoryHandleTarget: ...
    def seal_cursor(self, context: OwnerRequestContext, filters: MemoryFilter,
                    boundary: MemoryPageBoundary) -> str: ...
    def open_cursor(self, context: OwnerRequestContext, filters: MemoryFilter,
                    cursor: str) -> MemoryPageBoundary: ...
    def profile_ref(self, context: OwnerRequestContext, parent: MemoryHandleTarget,
                    profile_id: UUID) -> str: ...
    def participant_ref(self, context: OwnerRequestContext, parent: MemoryHandleTarget,
                        participant_id: UUID) -> str: ...
```

- [x] Add token tests for round-trip/exact lengths/alphabet/canonical bytes; tampering, truncation, padding, wrong version, noncanonical Base32 tail bits, wrong root/key ID/purpose/household/session/owner/profile version/session version, invalid constructed context/filter/target, bool/overflow version, LAN, and naive dates. Cursor tests change each actual filter field independently and accept reordered set-like tuples/equivalent aware timezone representations.

  Core assertions using test-local `context`, `cipher`, `target`, `filters`, and `boundary` fixtures:

  ```python
  handle = cipher.seal_memory(context, target)
  assert len(handle) == 119
  assert re.fullmatch(r"memh_v1_[A-Z2-7]{111}", handle)
  assert cipher.open_memory(context, handle) == target
  assert cipher.seal_memory(context, target) != handle
  cursor = cipher.seal_cursor(context, filters, boundary)
  assert len(cursor) == 96
  assert cipher.open_cursor(context, filters, cursor) == boundary
  assert len(cipher.profile_ref(context, target, target.subject_id)) == 73
  assert cipher.profile_ref(context, target, target.subject_id) != (
      cipher.participant_ref(context, target, target.subject_id)
  )
  ```

- [x] Run `.venv/bin/pytest tests/unit/api/test_owner_memory_tokens.py -q`; expect missing token module/API.

- [x] Implement exact 32-byte root/source-key-ID validation (`^[A-Za-z0-9][A-Za-z0-9_.:-]{7,127}$`). HKDF-SHA256 salt is `b"TunTun/owner-memory/key-split/v1"`; use four separate info values and purposes:

  | Function | Info | Purpose |
  |---|---|---|
  | Handle | `b"TunTun/owner-memory-handle-aead"` | `owner.memory.detail.handle.v1` |
  | Cursor | `b"TunTun/owner-memory-cursor-aead"` | `owner.memory-list.cursor.v1` |
  | Profile ref | `b"TunTun/owner-memory-profile-ref-hmac"` | `owner.memory.content.profile-ref.v1` |
  | Participant ref | `b"TunTun/owner-memory-participant-ref-hmac"` | `owner.memory.content.participant-ref.v1` |

  Handle plaintext is `b"\x01" + target.memory_id.bytes + target.subject_id.bytes + target.version.to_bytes(8, "big")`; version is an exact integer in `1..2**53-1`. AES-256-GCM uses a fresh 12-byte nonce, 16-byte tag, 69-byte raw envelope and canonical unpadded uppercase Base32 with `memh_v1_`. Cursor plaintext is `b"\x01" + utc_storage(boundary.created_at).encode("ascii") + boundary.memory_id.bytes`, exactly 44 bytes; its 72-byte envelope is canonical unpadded 96-character Base64URL. Reject malformed decoded lengths/version and any re-encoding difference.

- [x] Use canonical AAD with purpose/source key ID/household/actual owner subject/admin session/owner generation/profile version/session version/UTC authenticated and absolute-expiry times/access mode/LAN generation. Do not bind moving idle expiry; the reader validates its fresh session window. Cursor AAD also binds `profile_id`, sorted `kinds`, `states`, `sensitivity_bands`, `consent_health`, normalized/null `created_after`, `created_before`, `review_before`, `expires_before`, and `limit`, plus fixed `order="created_at,memory_id:asc:v1"`. There is no request sort field. Exclude only cursor. Use exact 27-byte canonical UTC round-tripping.

- [x] Implement non-resolving full HMAC-SHA256 hex profile/participant refs over common scope plus parent memory ID/subject/version and referenced ID. Prefixes `profh_v1_`/`parth_v1_`; deterministic in the same parent/session, different across parent/session/purpose. No labels, raw IDs, route resolver, token table, mutation grant, or approval-locator reuse.

- [x] Run `.venv/bin/pytest tests/unit/api/test_owner_memory_tokens.py tests/unit/api/test_owner_profile_cursor.py -q`; expect pass. Validate token strings through existing DTOs as well as regex assertions. Review the two exported boundary types before Task 3 starts.

Task2 accepted: independent Spec Compliant/Quality Approved, no Critical/Important;
root137 covering pass, Ruff/format2/strict1 pass, both v1 hashes match. Retain known
third-party warning and unused mypy configuration notes. Task3 may consume types.

## Task 3: Body-free candidates and exact pending facts

**Source-proven refinement:** normative design's action-row handoff correction
authorizes this task alone to edit existing action_repositories.py and its focused
test_action_repository.py. Read .superpowers/sdd/owner-memory-action-handoff-brief.md
for exact added TDD steps and covering command. Do not retain the experimental
memory-only repository/UoW shim, change retention/allowlists or modify other sources.

**Read:** `local_memory.py` scalar schema columns, `services/actions/proposals.py` (`reload_validated_in_uow`), `tuntun_contracts/actions.py:MemoryActionDraft`, existing async SQL facade and transaction tests. **Consumes:** Task 2 `MemoryPageBoundary`; existing public `MemoryReadMetadata`, `ActionProposalService`. Does not consume Task 1's new decisions.

**Produces:**

```python
@dataclass(frozen=True, slots=True)
class MemoryPendingFacts:
    pending_erasure: bool
    pending_lifecycle_actions: int
    next_change_at: datetime | None

def select_memory_candidate_rows(
    tx: UnitOfWorkProtocol, household_id: UUID, filters: MemoryFilter,
    boundary: MemoryPageBoundary | None, *, batch_size: int = 128,
) -> tuple[tuple[str, str], ...]: ...

async def load_memory_pending_facts_in_uow(
    uow: AsyncUnitOfWork, metadata: MemoryReadMetadata, *, now: datetime,
    action_proposals: ActionProposalService,
) -> MemoryPendingFacts: ...
```

- [x] Add real SQL tests in `test_owner_memory_snapshots.py` for 128-row batching, equal creation timestamps ordered by UUID text, strict keyset boundary, household/active/unrevoked/nondeleted joins, and immutable scalar worker results. Validate `type(result) is tuple`, each row exactly two strings; reconstruct strict UUID/time outside `run_sync`. Observe SELECT projections to prove no `content_json`/reason/claim or hidden receipt fields are selected by scalar queries.

- [x] Add pending tests: zero/64/65 exact distinct counts; replace versus delete; create excluded; old version/wrong target/wrong household/nonpending/expired excluded; equality at creation included and at expiry excluded; future creation boundary captured without counting. Two namespaces with the same UUID count twice. More than 128 stale/direct candidates before a qualifying one must not truncate the count. Use real authenticated staged direct-action envelopes, including an actor different from target, and persisted indexed/envelope contradiction failures.

- [x] Run `.venv/bin/pytest tests/integration/storage/test_owner_memory_snapshots.py -q`; expect the absent snapshot module/functions.

- [x] Implement body-free candidate SQL with only `(memory_id, created_at)`, same-household target join, `m.deleted_at IS NULL`, `s.active=1`, `s.revoked_at IS NULL`, ascending canonical `m.created_at,m.memory_id`. Apply strict keyset parameters; push down only safe stable filters (profile/kind/creation/expiry/sensitivity band). Do not exclude future-created/updated records in SQL in a way that loses their future eligibility boundaries; the canonical authorization handles those candidates. Candidate SQL is not an authority evaluator.

  Keyset SQL shape:

  ```sql
  SELECT m.memory_id,m.created_at
  FROM memory_records m JOIN subjects s
    ON s.id=m.subject_id AND s.household_id=m.household_id
  WHERE m.household_id=? AND m.deleted_at IS NULL
    AND s.active=1 AND s.revoked_at IS NULL
    AND (m.created_at>? OR (m.created_at=? AND m.memory_id>?))
  ORDER BY m.created_at ASC,m.memory_id ASC LIMIT ?
  ```

  Omit the final keyset predicate for a null boundary. Bind safe filter values, never interpolate request values into SQL.

- [x] Implement exact pending memory-proposal scalar queries using `proposal_id,household_id,subject_id,target_memory_id,expected_memory_version,status,operation,created_at,expires_at`; require exact record household/subject/ID/version, pending replace/delete, and non-expired. Validate selected fields strictly. Count only `created_at <= now < expires_at`; future-created otherwise matching rows contribute creation boundaries. Counted rows contribute expiry boundaries. Do not read content/reason/provenance, and do not infer pending work from the record body.

- [x] Select IDs of pending non-expired direct `memory.delete` actions for exact household/resource type `memory`/resource ID, in bounded batches including future-created rows. Call the injected service's `reload_validated_in_uow` for each ID; revalidate exact returned typed fields after await. `StagedActionProposal.validated.draft` is the draft; its fields are `subject_id`, `memory_id`, and **`expected_version`**, whereas the memory-proposal SQL column is **`expected_memory_version`**. Require exact delete shape and authenticated/indexed scope consistency. Different valid draft target subject/version is excluded; indexed `subject_id` is the actor and must not be compared to target. Reload authenticates the encrypted deletion draft; it may read its encrypted envelope, but never memory/proposal `content_json`.

- [x] Accumulate exact distinct namespace/ID pairs, pending erasure from either deletion source, and earliest future creation/expiry. Fail on the 65th qualifying distinct item; never saturate or substitute zero. Do not count approve/edit-approve/reject ceremonies, pre-materialization `memory.propose`, exports, or current proposal-targeting `memory.expire` a second time. Keep one transaction consistent and no arbitrary raw-row cap. Return only strict immutable safe facts; caller must have obtained BODY/OPAQUE before invoking this function.

- [x] Run `.venv/bin/pytest tests/integration/storage/test_owner_memory_snapshots.py tests/integration/storage/test_async_transactions.py -q`; expect pass. Verify rollback/no DML and existing worker allowlist behavior. Review pending authenticity/count/time evidence before Task 4 consumes it.

Task3 root gate accepted on frozenv2: independent Spec Compliance PASS/Quality
Approved, no Critical/Important. Required220 covering pass; root focused subjectless
regression1pass, prior45 complementary mutation tests on unchanged shared repository,
Ruff/format4 and strict2 pass. All4v2 hashes match. Keep inherited warning/config
notes. Task4 consumer scalar reconstruction, authorized-only pending and time guards
remain its explicit acceptance requirements; no reader/runtime completion claimed.

## Task 4: Owner reader, closed conversion, complete paging, race guards

**Read:** `owner_metadata_views.py` for `OwnerMetadataAuthority`, owner backup/profile reader conventions, existing owner DTO validation and `require_exact_owner_memory_read`, the three reviewed task interfaces. **Consumes:** injected canonical query service and proposal service; Task 1 decision/consent/time API; Task 2 tokens; Task 3 candidate/pending API. This module must never call query private helpers/fields or consent receipt repositories.

**Produces:**

```python
class SqlOwnerMemoryReader:
    def __init__(self, *, household_id: UUID,
                 async_uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort,
                 keys: Task1IdentityKeyBundle, authority: OwnerMetadataAuthority,
                 memory_queries: LocalMemoryQueryService,
                 action_proposals: ActionProposalService) -> None: ...
    async def memory(self, context: OwnerRequestContext,
                     memory_handle: str) -> MemoryView: ...
    async def memories(self, context: OwnerRequestContext,
                       filters: MemoryFilter) -> MemoryListView: ...
```

- [x] In `test_owner_memory_views.py`, build a local reader fixture from read-only `_owner_memory_runtime` in `test_owner_memory_mutations.py`, injecting `h.owner.auth.sessions`, `h.actions.memory_queries`, and `h.actions.action_proposals`. Approve initial child proposals through its actual `_prepare`, `_verify`, and mutation execution path; use the all-kind real writer helpers in `test_child_memory_projection.py`/`test_child_memory_decisions.py` for durable variant cases. Do not seed signed child authorities by hand or use a mock successful query result.

- [x] Add failing list/detail tests: opaque list even for BODY decisions; exact supplied handle on detail; actual owner self/other-adult/guardian/non-guardian; blocked legacy and current-but-outside-audience child; all six durable child bodies and adult working; retained expiry; inactive/revoked/cross-household/child-working hidden; corrupted evidence unavailable. Under SQLAlchemy `before_cursor_execute` observation, list and opaque/denied detail must select zero memory/proposal `content_json` fields. Successful BODY detail must select its exact body only after canonical authority checks.

- [x] Run `.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py -q`; expect missing reader/API. Implement strict constructor dependency/context/filter validation, exact Pydantic revalidation (including constructed objects), configured household, loopback/LAN restriction, exact positive principal generations/versions, and UTC times. Freshly call `authority.require_current_in_uow(uow, context, now)` each phase; require exact returned context equality and `authenticated_at <= now < min(idle_expires_at, absolute_expires_at)`. Revalidate after the await and sample a fresh clock for final window checks.

- [x] Implement detail phase 1: session-check, authenticate locator, load canonical metadata, compare exact ID/subject/version, authorize trusted `purpose="owner_browser"`, reject NONE uniformly, then load pending safe facts. Roll back. Phase 2 only for BODY: new session-checked UoW, invoke canonical exact body read with fresh time, reject missing/stale body, and convert the entire body; roll back. Phase 3 for both outcomes: fresh session-checked UoW, repeat exact metadata/full decision/pending snapshot and compare all fields except decision `checked_at`. Recheck session/time at end, ensure captured receipt/pending/metadata transition bounds remain future, construct final lifecycle fields at that time, roll back before return. A failed phase or conversion never falls back to OPAQUE.

- [x] Use explicit closed DTO construction. Common fields: exact input handle, stored kind/creation/expiry, `review_at=None`, storage `unavailable`, related count `unavailable`, exact pending facts, consent state from canonical assessment, `next_review_at=None`. State is pending_delete if erasure, else expired if `valid_until <= final_now`, else active. Opaque sensitivity is public/household→low, personal→personal, sensitive/restricted→high. BODY adds exact audience and sensitivity; OPAQUE never does. Expiry before creation fails DTO validation and the whole read; no date repair or silent omission.

- [x] Implement exact content dispatch preserving full ordered values:

  | Exact stored class | Exact existing DTO class and mapping |
  |---|---|
  | `WorkingContent` | `WorkingMemoryContentView(kind="working", state_summary=content.state_summary, unresolved_intents=content.unresolved_intents)` |
  | `EpisodicContent` | `EpisodicMemoryContentView`; event_summary/occurred_at unchanged; every ordered `participant_ids` entry through `participant_ref` into `participant_handles` |
  | `SemanticContent` | `SemanticMemoryContentView`; subject/predicate/object unchanged |
  | `PreferenceContent` | `PreferenceMemoryContentView`; category/key/value/strength_micros unchanged |
  | `ProceduralContent` | `ProceduralMemoryContentView`; name/all ordered steps/nullable tool_label unchanged |
  | `RelationalContent` | `RelationalMemoryContentView`; `subject_id`→`subject_profile_handle`, `object_subject_id`→`object_profile_handle` through profile_ref; relation/note unchanged |
  | `PolicyContent` | `PolicyMemoryContentView`; key and exact string/bool/int value unchanged |

  Assert full fidelity including maximum permitted text/steps/participants and bool-versus-int. Duplicate working intents, empty/control-bearing/over-limit text, invalid UUIDs/types, and DTO-incompatible policy values fail unavailable, never truncate/coerce/drop/replace. No profile-label lookup or raw model dump becomes the wire body.

- [x] Add paging/filter red cases then implement a private metadata selection returning immutable fingerprints and earliest future change, keeping at most one 128-row candidate batch plus `limit+1` safe fingerprints. Open cursor against the entire exact filter before scanning. For each scalar row advance an internal scan boundary; public-load metadata and canonical-authorize; capture canonical decision time boundary even for NONE/nonmatching candidates. For BODY/OPAQUE collect pending facts, lifecycle expiry and future pending boundaries before applying projected metadata filters. NONE never receives pending reads or tokens.

  Filter tests: empty tuples unrestricted; OR within field/AND across fields; strict created-after/before and nonnull expires-before; UTC instants; projected state/sensitivity/consent including unavailable; strict equality boundaries; review_before and suspended-only valid empty; unknown/inactive/cross-household profile empty. Scan through long denied/nonmatching runs and across equal timestamps until `limit+1` eligible matches or true exhaustion. No raw scan cap; interrupted/budget-exceeded selection raises unavailable.

- [x] End the first selection with a fresh session/time check and reject any crossed earliest boundary. Perform a new selection from the **original request cursor boundary**, then compare all safe returned fingerprints **and eligible lookahead**, metadata, full canonical decision except checked_at, and pending facts. Capture boundaries from candidates that currently fail consent/state filters as well as returned rows. Reject any changed selection or crossed time boundary at the final fresh check. Mint handles only for final returned items, never NONE or lookahead. Cursor iff extra eligible row exists; seal boundary of last returned row. Empty or final eligible page has null cursor, including when only denied/nonmatching rows remain.

- [x] Add deterministic race tests in `test_owner_memory_read_races.py` with committed DB changes between UoWs and controllable clock advances during scans. Cover session revoke/idle/absolute expiry/version, owner handover, subject deactivate/revoke/class/generation, guardian change, consent replacement/revoke/expiry/future-created activation, record replacement/delete, signed metadata corruption, pending creation/expiry/count/erasure changes, future record creation/update becoming eligible, and lifecycle state-filter expiry crossing. Target phase 1→2, 2→3, final detail check, first→second list selection, and within final scan. Include previously filtered/denied rows becoming eligible, changes to lookahead, and unchanged visibility with changed exact receipt/generation. All must fail uniformly for retry; never partial/truncated successful pages.

- [x] Observe read-only guarantees using real engine rollback and DML events, scoped after writer fixture setup. Success has three rolled-back detail phases for BODY, two for OPAQUE, two for list; failures roll back every opened phase. Compare relevant DB tables before/after for no writes/session refresh. SQL assertions inspect SELECT projection columns (`content_json` or wildcard access to memory/proposal body tables), not just output absence.

  Positive list/detail assertion pattern after a writer-produced child approval:

  ```python
  listed = await reader.memories(h.context, MemoryFilter(profile_id=h.child_id))
  assert len(listed.items) == 1
  assert listed.items[0].projection_kind == "opaque_admin"
  assert listed.next_cursor is None
  handle = listed.items[0].memory_handle
  detailed = await reader.memory(h.context, handle)
  assert detailed.projection_kind == "authorized_body"
  assert detailed.memory_handle == handle
  assert detailed.content.kind == "preference"
  assert detailed.content.value == "brief"
  assert detailed.consent_health.state == "current"
  ```

- [x] Run `.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py tests/integration/storage/test_owner_memory_snapshots.py tests/integration/memory/test_owner_memory_projection.py -q`; expect pass. Review complete authority/race/body-SQL matrix before composition is accepted.

## Task 5: Bind existing runtime and accept actual production-session routes

**Source-checked refinement:** root reviewed the missing strict validation of
exact-class memory DTO results. This task also owns existing api/owner_reads.py
and tests/integration/api/test_owner_app_composition.py for the bounded memory-only
result reconstruction, TDD and covering gate in
.superpowers/sdd/owner-memory-route-boundary-fix-brief.md. Preserve all pre-existing
dirty changes; no global model/wire/other-route/auth/request behavior changes.
Include the added source/test in final Ruff/format and source mypy; run the full
existing composition route test file in addition to this task's planned suites.

**Consumes:** Task 4 exact reader constructor/methods; existing `ActionMemoryRuntime.memory_queries` and `.action_proposals`; production `auth.sessions`. **Produces:** actual `OwnerReadPorts.memory_reader`/`.memory_list_reader` on the existing owner runtime. Approval-list stays unavailable.

- [x] Add composition red tests in `test_owner_read_composition.py`: exact required `memory_queries: LocalMemoryQueryService` and `action_proposals: ActionProposalService` keyword arguments; constructor validation rejects missing/wrong types; both memory ports share one reader; factory receives identity-equal original runtime dependencies and existing `auth.sessions`; all five auth slots still share the real `ProductionOwnerPasskeyAuthService`. Update existing explicit composition fixture arguments and the synthetic `ActionMemoryRuntime` object's `memory_queries` field; do not construct a runtime fallback. Spies may test constructor wiring, but cannot stand in for successful read acceptance.

- [x] Run `.venv/bin/pytest tests/unit/api/test_owner_read_composition.py -q`; expect missing dependency/port-binding assertions.

- [x] Add constructor imports/required arguments and exact type checks in `bootstrap/owner_read_views.py`; instantiate one reader and bind its methods. In `bootstrap/owner_mutations.py`, pass `memory_queries=action_memory.memory_queries` and `action_proposals=action_memory.action_proposals` into the existing `build_owner_read_ports` call. No constructor reads private fields from the query service; no new consent/commitment/auth service is constructed.

  Binding content:

  ```python
  memories = SqlOwnerMemoryReader(
      household_id=household_id, async_uow_factory=async_uow_factory,
      clock=clock, keys=keys, authority=service,
      memory_queries=memory_queries, action_proposals=action_proposals,
  )
  # Existing OwnerReadPorts constructor fields:
  memory_reader=memories.memory,
  memory_list_reader=memories.memories,
  ```

- [x] Update existing `test_owner_read_runtime.py` unsupported-read expectations: remove the two memory entries and change count from 14 to 12, while retaining approval-list/unrelated unavailable checks. Add real shared reader/runtime dependency identity assertions by constructor observation or test inspection; private-field access is never production dependency acquisition.

- [x] Add `test_owner_memory_read_runtime.py` using `_owner_memory_runtime`, `_prepare`, `_verify` from `test_owner_memory_mutations.py` and the actual ASGI/P256 login/loopback proof pattern in `test_owner_read_runtime.py`. Prepare, sign with ephemeral P256, and execute the child decision to produce the record before reads. Exercise actual production owner session authority through `create_owner_app`/`httpx.ASGITransport`; no sockets. Obtain a handle from that authenticated list response and use it unchanged for detail in the same session. Direct reader tokens minted under another session must fail.

- [x] Assert actual list returns only opaque metadata, actual exact detail returns complete writer-approved child body, and non-guardian permitted metadata is opaque where required. Cover malformed/tampered/cross-session/wrong-scope/stale-version/unknown/deleted handles, corrupted authority/source exceptions, and malformed successful DTO substitutions: all route behavior matches existing exact-result validation and `503 owner_read_unavailable` without existence/body leakage. Confirm route-level fresh owner-context check still executes after reader phases. Test real session/credential revocation and owner generation change, including changes at route's final check.

- [x] Observe zero memory/proposal body SQL for runtime list/opaque/denied paths and rollback/no session refresh for read UoWs. Login/proof and writer setup may legitimately write; keep read-phase observation separate so authentication ceremonies are not mistaken for reader mutations. Assert original query/consent/commitment/runtime object identity is preserved; prove current authority with successful writer-produced data, not a permanently unavailable adapter.

- [x] Run `.venv/bin/pytest tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_memory_read_runtime.py tests/integration/storage/test_owner_memory_mutations.py -q`; expect pass, preserving actual P256 writer/grant/replay coverage. Report this as in-process current-owner memory list/detail acceptance only.

## Final verification and root handoff

- [x] Include the source-proven Task3 canonical repository refinement in the final
  review package and preservation audit. Its additional paths are
  `apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py` and
  `tests/integration/actions/test_action_repository.py`. Run the following alongside
  the original combined/static scope below; no retention/facade file changes:

  ```sh
  .venv/bin/pytest tests/integration/actions/test_action_repository.py tests/security/test_action_proposal_boundary.py -q
  .venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py tests/integration/actions/test_action_repository.py
  .venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py tests/integration/actions/test_action_repository.py
  .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py
  ```

- [x] Run the combined focused suites once after integration, avoiding repeated broad runs without a new failure:

  ```sh
  .venv/bin/pytest tests/unit/identity/test_consent.py tests/unit/identity/test_consent_current_assessment.py tests/unit/api/test_owner_memory_tokens.py tests/unit/api/test_owner_profile_cursor.py tests/unit/api/test_owner_read_composition.py tests/integration/memory/test_child_memory_projection.py tests/integration/memory/test_owner_memory_projection.py tests/integration/memory/test_child_memory_consent_revocation.py tests/integration/storage/test_owner_memory_snapshots.py tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py tests/integration/storage/test_owner_memory_read_runtime.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_async_transactions.py tests/integration/data_lifecycle/test_memory_export_projection.py tests/integration/data_lifecycle/test_profile_export_authority_gate.py tests/integration/data_lifecycle/test_profile_export_source_bounds.py -q
  ```

- [x] Run focused static/format checks on all owned files; every new test file must be included in Ruff. Existing repository-wide unrelated failures remain documented baseline evidence, never edited under this slice.

  ```sh
  .venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py apps/core/src/tuntun_core/services/identity/consent.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py tests/unit/identity/test_consent.py tests/unit/identity/test_consent_current_assessment.py tests/unit/api/test_owner_memory_tokens.py tests/unit/api/test_owner_read_composition.py tests/integration/memory/test_child_memory_projection.py tests/integration/memory/test_owner_memory_projection.py tests/integration/storage/test_owner_memory_snapshots.py tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py tests/integration/storage/test_owner_memory_read_runtime.py tests/integration/storage/test_owner_read_runtime.py
  .venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py apps/core/src/tuntun_core/services/identity/consent.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py tests/unit/identity/test_consent.py tests/unit/identity/test_consent_current_assessment.py tests/unit/api/test_owner_memory_tokens.py tests/unit/api/test_owner_read_composition.py tests/integration/memory/test_child_memory_projection.py tests/integration/memory/test_owner_memory_projection.py tests/integration/storage/test_owner_memory_snapshots.py tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py tests/integration/storage/test_owner_memory_read_runtime.py tests/integration/storage/test_owner_read_runtime.py
  .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py apps/core/src/tuntun_core/services/identity/consent.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py
  ```

- [x] Review source with `rg` for private canonical-reader access, owner-side consent lookups, writes/commits, hidden/raw wire IDs, body conversion fallbacks, duplicate auth service construction, fixed scan caps, count saturation, and new request sort/schema fields. Inspect query projections directly; regex scans supplement, not replace, SQL execution evidence.
- [x] Root reviews per-task diffs and the spec coverage below, then records actual command results and any preserved baseline failures. No Git writes or release/deployment. No task is complete while its permitted BODY path always falls back to opaque/unavailable, its paging has speculative continuation, or its temporal guard omits nonmatching candidates.

## Plan self-review: source and spec coverage

| Required property | Implementation/test location |
|---|---|
| Existing consent authority; new authenticated negative assessment; legacy error ordering | Task 1 consent implementation and dedicated assessment tests |
| Child-before-policy, historical child binding, owner relation, retained browser expiry | Task 1 real writer projection matrix and export regressions |
| Strict immutable decisions/context validation and after-await revalidation | Tasks 1–4 boundary tests |
| Four separated keys/purposes; exact token encodings and every actual filter field | Task 2 token tests; fixed order, no request sort |
| Actor-versus-target pending semantics, true versions, future boundaries, 64/65 | Task 3 authenticated direct-action and SQL tests |
| Opaque list, exact complete seven-kind detail, truthful summary fields | Task 4 matrix/conversion tests |
| Fresh session, full final fingerprints, denied/nonmatching/lookahead transitions | Task 4 detail/list race suite |
| SQL body non-access and rollback, unchanged worker restrictions | Tasks 1, 3, 4, 5 real SQL/transaction tests |
| Shared production dependencies, P256 session, writer-produced child records, uniform routes | Task 5 actual runtime/ASGI acceptance |
| Current-only scope and child-writer dependency, no installs/Git/listeners | Global constraints and final handoff |

Source checks completed during planning: `MemoryFilter` has exactly the ten non-cursor fields listed in Task 2 and no sort; `MemoryListView.items` contains `OpaqueAdminMemoryView`; detail variants are `opaque_admin` and `authorized_body`; `StagedActionProposal.validated.draft` carries `MemoryActionDraft.expected_version`; SQL memory proposals carry `expected_memory_version`; the existing fabricated authorization test needs updating because `may_read_body` becomes derived; the runtime unsupported tuple currently includes both memory ports and totals 14. The existing `.venv/bin/python`, pytest, Ruff, and mypy executables are present. No implementation or test execution occurred during plan preparation.
