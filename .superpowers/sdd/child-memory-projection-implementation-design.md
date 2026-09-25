# Child memory projection and consent-revocation implementation design

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` or `superpowers:executing-plans` to implement this plan task-by-task. This is the record/provider follow-on to the independently shippable pending-proposal capture slice; it is not part of that first migration.

**Goal:** Make every existing public recall and export path prove the exact immutable child-record authority before selecting `content_json`, close direct child-write bypasses, and make child durable-memory consent revocation atomically expire the exact pending proposals and prepared decisions it invalidates.

**Architecture:** `LocalMemoryQueryService` remains the canonical projection boundary. It gains immutable metadata/authorization values and two public in-UoW operations: metadata authorization and body read with a complete fresh recheck. Query, profile export, and single-record export use those operations rather than accepting a body-bearing `MemoryRecord` as authorization input. The persistence prerequisite supplies HMAC-authenticated proposal and record authority types; current consent is verified through `ConsentService.require_current_in_uow`, then compared to the immutable record version.

**Tech stack:** Python 3.12, Pydantic contracts, frozen dataclasses, SQLAlchemy/SQLCipher, Alembic, asyncio, pytest.

## Scope and dependency boundary

This document covers existing public query/export enforcement, direct writer closure, and consent-revocation cancellation. It does **not** add the owner memory list/detail reader, browser DTOs, tokens, or UI.

The agreed persistence sequence is:

1. `0019_child_memory_proposal_authority.py` adds only `memory_proposal_child_authorities` and `MemoryChildAuthorityCommitments.commit_proposal/require_proposal`. It is an independently useful capture stage, but not completed child-memory support.
2. The immediately following record/provider slice adds `memory_record_child_authorities` in `0020_child_memory_record_authority.py` (rebase the number if another accepted head lands), the action-backed approval writer, and the projection/revocation work in this document.
3. Until step 2 is complete, public child `SqlMemoryRepository.create/replace/delete` and direct child `LocalMemoryProposalService.decide` must deny. Pending capture must not be described as durable child approval, recall, or export support. Permanently leaving child rows opaque is not an acceptable completion state.

No schema is duplicated here. This plan consumes the persistence design's exact names:

- `services/memory/child_authority.py`: frozen `ChildMemoryProposalAuthority`, `ChildMemoryRecordAuthority`, and `MemoryChildAuthorityCommitments` with `commit_proposal/require_proposal`, `commit_final_claim/require_final_claim`, and `commit_record/require_record`.
- `memory_proposal_child_authorities`, keyed by `(proposal_id, proposal_version)`.
- `memory_record_child_authorities`, keyed by `(memory_id, memory_version)`, with exact child/guardian generations, `child_consent_receipt_id`, proposal/version, action proposal, approving grant, optional exact child-safe grant, decision policy/kind, validity, final-claim HMAC, and record-authority HMAC.
- The record table is append-only via UPDATE/DELETE triggers. A replacement writes the new `(memory_id, memory_version)` binding; it never rewrites the old version's evidence.

## Verified current source map

All paths are relative to the worktree.

| Boundary | Current symbol and defect |
|---|---|
| Public recall | `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:261` `LocalMemoryQueryService.query` selects `_RECORD_COLUMNS`, including `content_json`, before per-record authority exists. |
| Profile export | `query_for_profile_export`, `_read_profile_export_record_body`, `authorize_record_body`, and `authorize_profile_export_records` span multiple UoWs and compare current consent, but metadata contains no immutable child record binding. |
| Single export | `SqlMemoryRepository.get_exact_scoped` selects a full `MemoryRecord`; `MemoryExportService.create_one` passes that body-bearing value to `SqlMemoryExportProjectionPolicy.authorize_encrypted_metadata`; `SqlMemoryBodyDecryptor` merely returns `encrypted.content`. Policy is therefore after body selection. |
| Consent verifier | `ConsentService.require_current_in_uow` loads the current profile/latest receipt, checks time, HMAC, guardian ID and guardian generation. This is the correct current-child verifier. `verify_receipt` is **not** usable here: it rejects any receipt with guardian fields and is not a latest/current-profile check. |
| Direct writes | `SqlMemoryRepository.create`, `replace`, and `delete` are public committing methods. `ApprovedMemory` has no child authority. `_insert_memory_record` and `_replace_memory_record` accept it directly. `LocalMemoryProposalService.decide` is a separate committing adult-self path. |
| Subject revocation | `MemorySubjectAuthorityRevocationHandler` expires pending `memory_proposals` for a revoked subject. Keep it and extend its exact joins when record authority is installed. |
| Consent revocation | `ConsentService._revoke_in_active_uow` knows the exact granted receipt as `current`, creates a **new-ID** revoked receipt, then calls `ConsentRevocationCascade`. The cascade currently has no `CHILD_DURABLE_MEMORY` handler in `bootstrap/container.py:3606-3616`. |
| Prepared actions | `action_proposals.status` is closed to `pending|executed|expired`; cancellation is represented as `expired`. Decision actions use `resource_type='memory'`, `resource_id=memory_proposal_id`, and guardian `subject_id`. The action proposal ID is not the memory proposal ID. |

## Exact shared projection interface

Add the following public-to-core (not wire-contract) values in `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py`. They are immutable snapshots, never bearer capabilities.

```python
MemoryProjectionPurpose = Literal["recall", "profile_export", "single_export"]

@dataclass(frozen=True, slots=True)
class MemoryReadMetadata:
    memory_id: UUID
    household_id: UUID
    subject_id: UUID
    version: int
    kind: MemoryKind
    audience: MemoryAudience
    sensitivity: Sensitivity
    valid_until: datetime | None
    child_authority: ChildMemoryRecordAuthority | None

@dataclass(frozen=True, slots=True)
class MemoryProjectionAuthorization:
    may_read_body: bool
    metadata: MemoryReadMetadata
    context: MemoryReadContext
    purpose: MemoryProjectionPurpose
    checked_at: datetime
    current_child_consent_receipt_id: UUID | None
    current_subject_authority_generation: int
    current_guardian_generation: int | None
```

`MemoryReadMetadata` contains no `content_json`, proposal reason, source wording, or content-derived value. Its SQL loader LEFT JOINs `memory_record_child_authorities` on both `memory_id` and `memory_version = memory_records.version`; a child row with no exact joined binding is ineligible. Duplicate bindings, partial fields, unknown enums, bad UTC, or invalid HMAC are corruption/unavailable, not a silent adult row.

Expose these exact methods on `LocalMemoryQueryService`:

```python
async def authorize_metadata_in_uow(
    self,
    uow: IdentityUnitOfWork,
    metadata: MemoryReadMetadata,
    context: MemoryReadContext,
    *,
    purpose: MemoryProjectionPurpose,
    now: datetime,
) -> MemoryProjectionAuthorization: ...

async def read_authorized_body_in_uow(
    self,
    uow: IdentityUnitOfWork,
    authorization: MemoryProjectionAuthorization,
    *,
    now: datetime,
) -> MemoryRecord | None: ...
```

`authorize_metadata_in_uow` validates exact types, trusted purpose, same household, active current actor/target, nonfuture row state, and the purpose's expiry rule. It calls `MemoryChildAuthorityCommitments.require_record` before using a child binding. For an ordinary child record it calls `ConsentService.require_current_in_uow(uow, child_id, CHILD_DURABLE_MEMORY, now)` and requires all of:

- returned receipt ID equals `child_consent_receipt_id` (a newer grant does not reactivate the row);
- child household/ID/class/authority generation equal the record binding and current profile;
- current `guardian_id`, `guardian_generation`, and active guardian authority generation equal the record binding;
- stored record kind/audience/sensitivity/validity equal the authenticated binding;
- proposal/version, action proposal ID, approval grant ID, decision kind/policy and final claim are complete;
- audience is `guardian_child`, or is `household_all` with `child_safe_audience_approval_grant_id == approval_grant_id`;
- kind is not `working`.

Known missing/revoked/expired consent returns `may_read_body=False`. Invalid receipt HMAC, corrupt source data, duplicate authority, or commitment failure raises source-integrity failure; do not flatten it into an empty success.

`read_authorized_body_in_uow` treats the supplied authorization only as an expected snapshot. In the caller's fresh UoW it reloads metadata and binding, exact-compares them, calls `authorize_metadata_in_uow` again with the new `now`, then performs the sole `SELECT content_json ... WHERE memory_id=? AND version=? AND ...` as the final database read. It runs `require_final_claim` over the canonical typed content plus exact metadata before returning `MemoryRecord`. A caller-constructed authorization cannot skip any check.

High-level callers deliberately use a metadata UoW and a fresh body UoW. This preserves a race point at which committed consent revocation, guardian reassignment, row replacement/deletion, or expiry becomes visible. Keeping both phases in one old SQLite read snapshot would hide a concurrent committed revocation.

## Closed visibility decision for existing paths

All three current purposes retain `valid_until IS NULL OR valid_until > now`; equality is expired. This preserves recall, profile-export, and single-export behavior. A future owner-browser purpose is separate because its accepted lifecycle rules include retained expired administration.

Evaluate decisions in this order:

1. Missing/cross-household/inactive/deleted/expired/future/corrupt is denied. Guest is denied before same-subject checks.
2. Child `working`, `subject_private`, and `household_adults` are denied. Missing legacy child binding is denied pending explicit reapproval/delete.
3. `policy` is owner-only and is evaluated before ordinary audience/guardian branches; child, guardian, other adult, and Guest never receive it.
4. For non-policy child records, first prove the exact current record authority above. Then:
   - the child may read only its own `guardian_child` or child-safe `household_all`;
   - the exact current guardian may read `guardian_child` and child-safe `household_all`;
   - any current same-household owner/adult may read only child-safe `household_all`;
   - former guardianship grants nothing.
5. For ordinary adult records: self gets `subject_private`; current owner/adult principals get `household_adults` and `household_all`; child principals do not cross into another subject namespace.

There is one real accepted-source contradiction that implementation must not hide: the example policy in `identity-memory-execution.md:5973-5979` returns current-owner policy bodies before checking child record authority, while the integration design says legacy child rows lacking proof are ineligible everywhere. No current production child mapper creates policy memory, and direct child writes will be closed. Therefore the implementation must add a focused test and obtain an explicit decision before allowing a current owner to export a legacy/stale **child-subject policy** row. The safe interim is denial/quarantine, documented as incomplete—not a permanent opaque substitute. Adult policy owner precedence is unambiguous.

## Caller rewrites

### Recall query

Modify `LocalMemoryQueryService.query` to select only `MemoryReadMetadata` candidates. Preserve query kind, sensitivity, order, limit, and expiry predicates. For each candidate, authorize metadata then open a fresh read-only UoW and call `read_authorized_body_in_uow`. Return at most `query.limit`; never widen the existing six-record bound. Do not call `_memory_row_to_record` on the candidate SELECT.

Replace `_memory_query_authorization` with one closed per-record policy function; an audience tuple computed before seeing kind/binding cannot implement Guest denial, owner-policy precedence, child-safe `household_all`, or invalid child-row quarantine.

### Profile export

Keep `SqlProfileExportSource`'s 64-record and expiry bounds. Change `query_for_profile_export` and `_read_profile_export_record_body` to the shared metadata/authorization/body methods. Remove `authorize_record_body(record: MemoryRecord, ...)`: it is both body-bearing and redundant after the canonical read.

Replace `authorize_profile_export_records(records, ...)` with:

```python
async def revalidate_profile_export_records_in_uow(
    self,
    uow: IdentityUnitOfWork,
    fingerprints: tuple[MemoryReadMetadata, ...],
    context: MemoryReadContext,
    *,
    revalidate_profile: Callable[[UnitOfWorkProtocol], None],
    now: datetime,
) -> tuple[tuple[UUID, int], ...]: ...
```

It revalidates the owner/profile export authority supplied by the existing caller and the full projection rule for every exact fingerprint in one fresh UoW immediately before serialization. `SqlProfileExportSource` keeps only bodies whose `(memory_id, version)` is returned. No body field is an authorization input.

### Single-memory export

The three-port `get_exact_scoped -> authorize_encrypted_metadata -> decrypt_exact` flow cannot be repaired while `encrypted` is a `MemoryRecord`. Collapse it to one metadata-first port in `services/data_lifecycle/export.py`:

```python
class MemoryExportProjectorPort(Protocol):
    async def project_exact(
        self,
        command: MemoryExportCommand,
        auth: AuthContext,
    ) -> MemoryRecord: ...
```

`MemoryExportService` keeps `_require_authorized` first, then calls `project_exact`; it no longer accepts `MemoryExportRepositoryPort`, `MemoryProjectionPolicyPort`, `MemoryBodyDecryptorPort`, or boolean `MemoryExportAuthorization`. Implement `SqlMemoryExportProjector` in `adapters/sqlcipher/data_lifecycle.py`: validate `memory.export` binding household/resource/actor, load exact metadata without body, authorize with purpose `single_export`, and read/recheck the body in a fresh UoW. Delete `SqlMemoryExportProjectionPolicy` and `SqlMemoryBodyDecryptor`. Update `build_lifecycle_external_action_provider` in `bootstrap/action_memory.py` to pass `SqlMemoryExportProjector(memory_queries)`.

This is smaller and safer than passing an opaque authorization token across three ports, and it makes the SQL adapter solely responsible for the metadata-before-body invariant.

## Direct writer closure

Modify `memory_repository.py` and `local_memory.py` together:

- `SqlMemoryRepository.create`, `replace`, and `delete` load the target profile class before mutation and deny K2/N1. `ApprovedMemory` and hand-built `AuthContext` are not child proof.
- `_insert_memory_record` and `_replace_memory_record` accept a keyword-only exact approved child projection from the action-backed decision path. For K2/N1 it is mandatory and must match household, child, proposal/version, action proposal, grant, final content, audience, sensitivity, target version, and resulting record version. The record row and immutable authority row are written in the same UoW. Adults reject a supplied child projection.
- `_delete_memory_from_approved_proposal`, public `SqlMemoryRepository.delete`, and direct `LocalMemoryProposalService.decide` deny child subjects until the separate guardian action provider supplies the accepted delete authority. Do not preserve a synthetic child-auth compatibility path.
- Adult create/replace/delete behavior and episodic create expiry / replace expiry preservation remain unchanged.

## Exact consent-revocation cascade

Change the handler contract in `services/identity/consent.py` so the ID being revoked is not lost:

```python
async def apply_in_uow(
    self,
    uow: IdentityUnitOfWork,
    receipt: ConsentReceipt,
    auth: AuthContext,
    now: datetime,
    *,
    replaced_receipt_id: UUID,
) -> None: ...
```

`ConsentService._revoke_in_active_uow` passes `current.id`; the newly created revoked receipt's ID is not a substitute. Existing biometric/cloud/search handlers accept and ignore the keyword after validating their purpose.

Add `ChildMemoryConsentRevocationHandler` to `services/identity/revocation_handlers.py` and register it for `ConsentPurpose.CHILD_DURABLE_MEMORY` in `_build_task1_identity_services`. It runs in the existing consent mutation UoW and, only for the exact household/child/purpose/replaced receipt:

1. Expires pending `memory_proposals` joined through `memory_proposal_child_authorities` on `(proposal_id, proposal_version)` where `child_consent_receipt_id = replaced_receipt_id`.
2. Expires pending prepared `action_proposals` with `resource_type='memory'`, `action_name IN ('memory.approve','memory.edit_approve','memory.reject')`, and `resource_id = memory_proposals.proposal_id`, additionally requiring action household equals authority household and action `subject_id = authority.guardian_id`.
3. Leaves executed actions and immutable `memory_record_child_authorities` unchanged. Immediate read denial comes from latest-receipt mismatch, not mutation of history or a background worker.

Use correlated `EXISTS`/exact joins, not subject-only `UPDATE action_proposals ... WHERE subject_id=?`: the action subject is the guardian, while the memory target is the child. Do not expire unrelated adult actions, another child under the same guardian, another consent purpose, already executed actions, or proposals captured under another receipt.

Guardian reassignment has no equivalent production command today. Projection and execution must enforce generation mismatch immediately. When a reassignment command is introduced it must call the same exact pending-proposal/action cancellation primitive with the old guardian generation; do not invent an unowned hook now.

## Staged implementation tasks and tests

### Task 1: Record authority and direct-write gate

**Files:**

- Create `apps/core/migrations/versions/0020_child_memory_record_authority.py` (number rebased if needed).
- Modify `apps/core/src/tuntun_core/services/memory/child_authority.py`.
- Modify `apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py`.
- Modify `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py`.
- Modify `tests/integration/storage/test_migrations.py` and packaging/head fixtures identified by the persistence plan.
- Modify `tests/integration/memory/test_sql_memory.py`.

**Red tests:** partial binding rejected; binding immutable; new version needs a new row; direct child create/replace/delete and direct decide denied; adult compatibility; approved internal write atomically rolls back record and binding together; target/version/content/audience/grant substitution denied.

### Task 2: Shared metadata-first projection

**Files:**

- Modify `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py`.
- Modify `apps/core/src/tuntun_core/bootstrap/action_memory.py` to inject `MemoryChildAuthorityCommitments` and the exact `ConsentService`.
- Create `tests/integration/memory/test_child_memory_projection.py`.
- Update existing cases in `tests/integration/memory/test_sql_memory.py`.

**Matrix:** actor owner/adult/current guardian/former guardian/child/Guest versus adult private/adults/all, child guardian/all/invalid audiences/working, and policy. Cover both K2 and N1. Cover absent binding, partial/corrupt binding, bad authority HMAC, absent/substituted child-safe grant, newer receipt without reapproval, revoked/expired receipt including expiry equality, invalid receipt HMAC, stale child/guardian authority generation, inactive guardian, and exact new-version reapproval.

Install a real SQLAlchemy/SQLite statement recorder. Every denied case asserts no executed statement contains `SELECT content_json`; an allowed case asserts metadata+authority SELECT occurs first and exactly one body SELECT occurs afterward. Do not satisfy this with a repository spy alone.

Stage races through the public in-UoW methods: authorize old metadata and close its UoW, mutate on a second connection, then pass the old authorization to a fresh UoW. Parameterize row replacement, audience/sensitivity change, deletion, expiry equality, new latest consent, consent revocation, guardian generation change, child/guardian authority generation change, record-binding substitution, and final-claim HMAC corruption. Every case returns no body or integrity failure, never stale content.

### Task 3: Recall and profile export integration

**Files:**

- Modify `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py`.
- Modify `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py`.
- Modify `tests/integration/data_lifecycle/test_profile_export_authority_gate.py`.
- Modify `tests/integration/data_lifecycle/test_profile_export_source_bounds.py`.
- Update profile-export cases in `tests/integration/data_lifecycle/test_export_delete.py`.

Prove recall still returns at most six and preserves kind/sensitivity/expiry/order. Prove profile export still returns at most 64 and excludes expired/deleted records. Repeat latest-receipt/generation races after candidate metadata, after a body read, and at final pre-serialization revalidation. A new consent without record reapproval remains unreadable. Valid child-safe `household_all` is visible to an independently included owner/adult; `guardian_child` is not.

### Task 4: Single export boundary repair

**Files:**

- Modify `apps/core/src/tuntun_core/services/data_lifecycle/export.py`.
- Modify `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py`.
- Modify `apps/core/src/tuntun_core/bootstrap/action_memory.py`.
- Modify `tests/integration/data_lifecycle/test_export_delete.py`.
- Modify `tests/integration/identity/test_production_container_wiring.py`.

Replace body-bearing fake repository/policy/decryptor tests with a `MemoryExportProjectorPort` fake. Add real SQL tests proving unauthorized export performs zero `content_json` reads; command household/subject/memory/version, actor, action proposal ID, and resource substitutions fail before body; expiry equality remains denied; exact adult and child-authorized exports preserve the current JSON and no-store result contract.

### Task 5: Consent revocation cancellation

**Files:**

- Modify `apps/core/src/tuntun_core/services/identity/consent.py`.
- Modify `apps/core/src/tuntun_core/services/identity/revocation_handlers.py`.
- Modify `apps/core/src/tuntun_core/bootstrap/container.py`.
- Modify `tests/unit/identity/test_consent.py`.
- Modify `tests/integration/identity/test_subject_revocation_handlers.py`.
- Modify `tests/integration/identity/test_production_container_wiring.py`.
- Modify `tests/integration/memory/test_sql_memory.py` for the immediate read gate.

Create two children under one guardian, multiple purposes/receipts, adult memory actions, executed actions, and pending approve/edit/reject actions. Revoke one child's exact durable-memory grant. In the same transaction assert only matching pending memory proposals/actions become expired; inject a later failure and prove all statuses and the consent append roll back. After commit, all old record bodies are denied immediately while immutable evidence remains byte-for-byte unchanged. Regranting consent does not revive them.

## Verification commands for the eventual implementation

Run focused tests first:

```bash
uv run pytest tests/integration/memory/test_child_memory_projection.py tests/integration/memory/test_sql_memory.py -q
uv run pytest tests/integration/data_lifecycle/test_profile_export_authority_gate.py tests/integration/data_lifecycle/test_profile_export_source_bounds.py tests/integration/data_lifecycle/test_export_delete.py -q
uv run pytest tests/unit/identity/test_consent.py tests/integration/identity/test_subject_revocation_handlers.py tests/integration/identity/test_production_container_wiring.py -q
uv run pytest tests/integration/storage/test_migrations.py -q
```

Then run formatting, lint, typing, and the complete relevant suites. Expected result is zero failures and real SQL evidence of metadata-before-body. Do not claim completion from mocked policy tests alone.

## Completion and non-goals

Completion requires: an action-backed child writer populates immutable record-version authority; all three current read/export callers use the shared metadata-first oracle; direct child bypasses fail; revocation cancels exact pending proposal/action targets in-UoW; and the race/SQL instrumentation suite passes. Pending-only capture, deny-all child reads, or owner-browser-only enforcement is not completion.

Still outside this slice and requiring separate product policy/implementation: owner list/detail DTOs and tokens, retained inactive/revoked-profile administration, arbitrary non-owner guardian browser authentication, disclosure of a stale old body to a newly assigned guardian for reapproval, and the child-subject policy-row contradiction noted above.
