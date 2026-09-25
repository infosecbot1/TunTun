# Child memory persistence: implementation design

2026-09-20. Read-only source analysis, followed by this design-file write only. No application, test, dependency, git, installed-system, credential, or live-system changes and no test runs were made by this design task.

## Deliverable and independently shippable first increment

Implement **pending proposal authority capture in the existing production path first**. Add one forward migration, `0019_child_memory_proposal_auth`, descending from the verified current head `0018_owner_backup_page_index`. Add only `memory_proposal_child_authorities` in that increment. Do not create an unused record-authority table or claim child approval/read support from capture alone.

The first increment consists of production `AssistantProposalStager.stage` → existing `LocalMemoryProposalService.stage_in_uow` → exact current consent/guardian capture → immutable server-keyed proposal envelope → transaction commit; retries must validate the original envelope and current authority without rebinding it. Reject unsupported child durable writes through direct repository and legacy decision entry points. Adult compatibility remains as described below. The already verified provider receipt and actual mapper in this production path are sufficient to implement pending capture without a separate action-style mapper-provenance subsystem.

Subsequent increments add the action-backed approved writer and its record-authority table, then shared query/export authorization and revocation cancellation. These are necessary dependencies for the complete child-memory outcome. Owner memory list/detail UI is not a prerequisite for the pending capture increment.

## Verified sources and current behavior

All paths below are repository-relative to the worktree containing this document.

| Source | Verified symbol / consequence |
|---|---|
| `apps/core/src/tuntun_core/services/providers/proposal_staging.py:222` | `AssistantProposalStager.stage` verifies `require_exact_turn_in_uow`, reloads the current profile via mapper factory, maps memory, invokes `stage_in_uow` in the same UoW, then commits. |
| `apps/core/src/tuntun_core/services/providers/output_validator.py:129` | `ProposalMapper.map_memory` chooses `guardian_child` for child preference creates; provider intent cannot select an audience. Expiry is verified receipt production time + 15 minutes. |
| `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:90` | `LocalMemoryProposalService` presently has no consent or proposal-authority dependency. `stage_in_uow` checks active subject, compares a reconstructed draft for idempotency, and inserts the base proposal. |
| `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:187` | `decide` owns a separate committing UoW and accepts an `AuthContext`; unsuitable as the action provider's in-UoW approval boundary. |
| `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:1020` | `_apply_approved_memory_decision` uses final approved kind for episodic create expiry and `preserve_valid_until=True` for replacement. Preserve both. |
| `apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py:198` | `_insert_memory_record` and `_replace_memory_record` currently accept `ApprovedMemory` without child approval proof. Public `SqlMemoryRepository.create/replace` call them directly. |
| `apps/core/src/tuntun_core/services/identity/consent.py:372` | `ConsentService.require_current_in_uow` returns `ConsentReceipt`, verifies latest receipt HMAC, grant/expiry, active subject, exact guardian ID/relation generation, actor, household, and child-only purpose. |
| `apps/core/src/tuntun_core/services/identity/runtime.py:59` | Existing `Task1IdentityKeyMaterial`, `Task1IdentityKeyBundle`, `Task1IdentityKeyProviderPort.current_keys`, `SecretProviderTask1IdentityKeyProvider`, and `PrivateCommitmentService`. Reuse; no new secret slot. |
| `packages/contracts/src/tuntun_contracts/commitments.py` | `commit_private` already applies purpose-separated HKDF and framed HMAC-SHA-256. Do not implement another derivation scheme. |
| `packages/contracts/src/tuntun_contracts/base.py:352` | `canonical_mapping_bytes` performs UTC timestamp, UUID, enum, NFC, byte/base64 normalization and RFC8785 canonicalization. |
| `apps/core/src/tuntun_core/bootstrap/action_memory.py:663` | Real memory service composition point; `identity_services.consents` and `keys.action_parameters` are already available. |
| `apps/core/src/tuntun_core/services/auth/local.py:659` | Real grant consumption, and `require_consumed_context_in_uow` at 695; latter must not be confused with consuming again. |
| `apps/core/src/tuntun_core/services/identity/consent.py:171` | Existing fresh passkey boundary rejects negative age and age greater than 120 seconds. |
| `apps/core/migrations/versions/0005_memory.py` | Base proposal has `proposal_version=1`, globally unique proposal ID, unique `(household_id,subject_id,idempotency_key)`, and no historical child authority. |

Accepted semantics come from `docs/superpowers/plans/2026-08-27-tuntun-phase1-identity-memory-execution.md:6239`, the capture code near 6720, and approval code near 6790: freeze the exact child durable receipt, primary guardian ID/relation generation before persistence; compare again at approval; child working/private/adults audiences fail; reapproval creates a new approved revision; `household_all` additionally records the exact approving grant. Plan-era migration names and unimplemented service filenames are not the current implementation.

## First migration: exact schema

New file: `apps/core/migrations/versions/0019_child_memory_proposal_auth.py`.

`revision = "0019_child_memory_proposal_auth"`; `down_revision = "0018_owner_backup_page_index"`; `branch_labels = depends_on = None`. Freeze its definitions in the migration; do not rewrite `0005_memory` or import mutable future application metadata.

Create unique index `uq_memory_proposal_identity_version` on existing `memory_proposals(proposal_id, proposal_version)` for the composite foreign key below. Its redundancy with the current single-column PK is intentional: SQLite needs an exact unique parent key, and the child envelope explicitly names the proposal version. This migration does not relax the existing version=1 constraint.

Create `memory_proposal_child_authorities` with these exact columns. All are NOT NULL unless explicitly marked nullable:

| Column | SQLite type / additional constraint |
|---|---|
| `proposal_id` | TEXT, UUID |
| `proposal_version` | INTEGER, exact integer, =1 |
| `envelope_version` | TEXT, ='child-memory-proposal-authority-v1' |
| `household_id` | TEXT, UUID; FK `households.id` |
| `child_subject_id` | TEXT, UUID; FK `subjects.id` |
| `child_profile_class` | TEXT, IN ('k2','n1'); verified `ProfileClass` serialized values |
| `subject_authority_generation` | INTEGER, exact integer >=1 |
| `guardian_id` | TEXT, UUID; FK `subjects.id` |
| `guardian_generation` | INTEGER, exact integer >=1; this is the child's guardian relationship generation |
| `child_consent_receipt_id` | TEXT, UUID; FK `consent_receipts.id` |
| `operation` | TEXT, IN ('create','replace') |
| `kind` | TEXT, IN ('episodic','semantic','preference','procedural','relational','policy') |
| `audience` | TEXT, IN ('guardian_child','household_all') |
| `sensitivity` | TEXT, same five values as base memory proposal |
| `target_memory_id` | nullable TEXT, UUID; FK `memory_records.memory_id` |
| `expected_memory_version` | nullable INTEGER, exact integer >=1 |
| `target_valid_until` | nullable TEXT, canonical 27-character UTC time; replacement's captured deadline, not a proposed extension |
| `idempotency_key` | TEXT, UUID |
| `session_id` | TEXT, UUID |
| `turn_id` | TEXT, UUID |
| `captured_at` | TEXT, canonical 27-character UTC time |
| `frozen_key_id` | TEXT, length 8..128; validate the existing key-ID grammar in Python |
| `frozen_hmac` | BLOB; `typeof(...)='blob' AND length(...)=32` |

PK `(proposal_id, proposal_version)`; composite FK `(proposal_id,proposal_version)` → `memory_proposals(proposal_id,proposal_version)`; every FK uses NO ACTION, with no cascading delete. Add `UNIQUE(household_id,child_subject_id,idempotency_key)` to mirror existing exact idempotency scope. Add `CHECK(guardian_id <> child_subject_id)`. Operation shape check: create requires both target fields and `target_valid_until` NULL; replace requires non-null target ID/version, with nullable target deadline. An existing NULL deadline is a valid frozen value.

Use migration-local UUID and UTC shape constraints following `0005_memory`, plus explicit `typeof(value)='integer'` checks for versions/generations. Typed parser performs canonical UUID, timezone and commitment decoding validation; SQL shape checks alone are not proof of authenticity.

Indexes: `ix_memory_proposal_child_consent(household_id,child_subject_id,child_consent_receipt_id)` and `ix_memory_proposal_child_guardian(household_id,guardian_id,guardian_generation)`. The PK and existing `memory_proposals` status index serve exact lookup and pending cancellation; do not index any content or reason.

Triggers:

- `memory_proposal_child_authorities_no_update` and `_no_delete`: unconditional BEFORE UPDATE/DELETE `RAISE(ABORT,...)`. These are immutable historical capture evidence.
- `memory_proposal_child_authorities_scope_insert`: BEFORE INSERT requires the referenced base proposal's household, subject, actor, proposal version, operation, kind, audience, sensitivity, target/version, session, turn, idempotency key to match this row. For this assistant-origin first increment actor must equal child; later trusted guardian-origin reapproval must have its explicit typed context rule, not a loosened arbitrary actor check. Require base status pending at initial insertion. Receipt referenced must match household/child/purpose='child_durable_memory_v1'/guardian/relation generation/actor=guardian/granted=1; service verifies HMAC/currentness.
- `memory_proposals_child_frozen_no_update`: prohibit changes to **any frozen base draft field or actor** whenever a child authority row exists; allow only status and decision metadata transitions. Include household/subject/session/turn/idempotency/operation/target/version/kind/audience/sensitivity/content/confidence/reason/claim/source IDs/expiry/created_at/proposal ID/proposal version. A NULL-safe `OLD.field IS NOT NEW.field` predicate permits harmless assignments and rejects real changes.

No SQL trigger can establish HMAC authenticity or consume a grant; service boundaries remain required. An empty new table is intentional on upgrade: **never insert inferred authority for historical child proposals or records**. Missing evidence is ineligible. Downgrade drops these triggers, indexes and table in dependency order; it discards the new evidence, so production rollback must use the normal backup/restore process rather than pretend old binaries enforce this authorization model.

No separate pending-lifecycle deadline is added in this bounded migration. The current base `expires_at` remains the exact frozen draft expiry. The accepted 30-day pending lifecycle is separate from draft validity; implementing that distinct lifecycle field belongs to a later lifecycle change and must not silently extend existing approval validity.

## Internal types and HMAC API

Create `apps/core/src/tuntun_core/services/memory/child_authority.py` (and package initializer if absent). These are strict frozen internal models, not additions to `MemoryProposalDraft`, provider intent schemas, browser DTOs, or public `ApprovedMemory`. Use `ContractModel` for canonical serialization, or equivalently exact frozen Pydantic models with an explicit canonical mapping. Never trust `model_copy(update=...)` as validation: revalidate at the service/storage boundary.

`ChildMemoryProposalAuthority` has the scalar columns above except `frozen_key_id/frozen_hmac`, represented as `frozen_commitment: Commitment`; typed UUIDs, aware UTC datetimes, constrained integers, `ProfileClass` limited to child classes, non-working `MemoryKind`, restricted `MemoryAudience`, and `Literal['create','replace']`. The `child_profile_class` value records the capture class; current authorization requires child-class membership and the same child authority generation, not an invented K2→N1 reapproval policy.

`FrozenChildMemoryProposal` contains `draft: MemoryProposalDraft`, `context: ProposalContext`, `authority: ChildMemoryProposalAuthority`. It is created only inside the staging service after current authority checks. A caller-created instance is untrusted input until `require_proposal` reconstructs and validates it against persisted rows/current service evidence. A dataclass or Python object identity is not an authorization capability.

Exact dependency/API surface:

```python
class MemoryCommitmentPort(Protocol):
    key_id: str
    def commit_private(self, purpose: str, payload: bytes) -> Commitment: ...

class ChildMemoryConsentVerifierPort(Protocol):
    async def require_current_in_uow(
        self, uow: IdentityUnitOfWork, subject_id: UUID,
        purpose: ConsentPurpose, now: datetime,
    ) -> ConsentReceipt: ...

class MemoryChildAuthorityCommitments:
    def __init__(self, commitments: MemoryCommitmentPort) -> None: ...
    def commit_proposal(
        self, draft: MemoryProposalDraft, context: ProposalContext,
        authority: ChildMemoryProposalAuthorityFields,
    ) -> Commitment: ...
    def require_proposal(self, proposal: FrozenChildMemoryProposal) -> None: ...
```

For construction, use a separate `ChildMemoryProposalAuthorityFields` model containing all authority fields except the commitment, then produce the signed final model; do not seed a fake zero commitment. Accordingly `commit_proposal` accepts that fields model, and `require_proposal` derives it by excluding only `frozen_commitment`. This avoids circular signing inputs.

Reuse `Task1IdentityKeyProviderPort.current_keys()` and `PrivateCommitmentService(keys.action_parameters)` directly. No memory-specific root, random runtime fallback, environment secret, secret provisioning or second KDF. New HMAC purpose is `memory.proposal.child-authority.v1`. `commit_private` already derives the purpose key. Verify exact algorithm, exact known key ID, and constant-time `hmac.compare_digest` on decoded 32-byte MAC. Wrong/unknown key fails closed; the existing key provider exposes current keys, not a historical keyring. Do not claim key rotation/rekey support this interface does not implement.

Canonical proposal preimage is exactly:

```text
{
  "envelope_version": "child-memory-proposal-authority-v1",
  "draft": <ALL MemoryProposalDraft fields, mode="python">,
  "context": <ALL ProposalContext fields, mode="python">,
  "authority": <ALL ChildMemoryProposalAuthorityFields fields>
}
```

Serialize with `canonical_mapping_bytes`. Include schema/proposal/household/subject/session/turn/idempotency identifiers, operation, typed content or target/version, audience, sensitivity, confidence, reason, original claim commitment, ordered source-receipt tuple and draft expiry through the full draft. Include captured_at and replacement target deadline through authority. No body/reason or digest goes to audit/logging. The HMAC is a server persistence integrity commitment; it does **not** retroactively make arbitrary source receipt IDs a signed mapper attestation or confer approval authority.

Proposed constructor extension:

```python
LocalMemoryProposalService(
    uow_factory, repository, clock, *,
    decision_parameter_verifier=None,
    child_memory_consents: ChildMemoryConsentVerifierPort | None = None,
    child_authority_commitments: MemoryChildAuthorityCommitments | None = None,
)
```

Optional arguments retain adult-only fixtures, but children require both dependencies and fail closed otherwise. Production always injects both. Keep the three positional arguments of public `stage_in_uow(uow,draft,context)` and its `MemoryProposal` return to avoid changing the existing stager protocol. Add internal `_load_child_authority_in_uow(...)`/`_insert_child_authority_in_tx(...)` typed helpers; use the same passed UoW, with no nested service transaction or commit.

## Capture transaction, including immutable retry

1. Revalidate exact draft/context shape and current existing self/household/session/turn scope checks. Load `uow.profiles.get_scoped(draft.household_id,draft.subject_id)`. Active means `active=True` and `revoked_at is None`.
2. If current profile is child, require configured verifier/commitments, non-working content, operation create/replace, and audience guardian_child or household_all. Load guardian with the same household scope; require active, unrevoked owner/adult, and guardian != child. A guardian subject authority-generation snapshot is **not** needed; do not add a new historical invalidation policy. Freeze child.authority_generation and child.guardian_generation instead.
3. Require `ConsentPurpose.CHILD_DURABLE_MEMORY` through `ConsentService.require_current_in_uow` at this operation's clock time. Require exact typed `ConsentReceipt` and recheck household/child/guardian/relation generation/actor/purpose against loaded profile. Consent verifier owns latest/HMAC/validity. Do not use today's consent to upgrade an existing capture.
4. Load existing proposal by the actual unique scope `(household_id,subject_id,idempotency_key)`. For a child retry, require exactly one matching proposal-version authority row, reconstruct complete frozen draft/context, verify HMAC, then compare incoming draft and context against the original. Compare captured child authority generation/guardian/relation generation/receipt ID with current values. Reject any discrepancy. Return existing persisted draft/status without changing captured_at, HMAC, receipt, guardian, target deadline, expiry, or proposal identity. Missing legacy snapshot fails closed. Do not INSERT OR REPLACE.
5. For a new proposal, reject an already-expired draft using the existing nonpersisted expired result behavior; do not create an authority orphan. For replace, fetch only target household/subject/version/deleted_at/valid_until and require exact target scope/version and no deletion; freeze nullable deadline. Do not decode target content or disclose stale body.
6. Build typed fields and full-draft commitment. Insert base pending proposal, then its authority row, in the passed UoW. Stager commits only after all memory/action staging succeeds. Any failure rolls both inserts back. The standalone `stage` wrapper commits its own UoW only after this method succeeds.

The SQLCipher UoW uses `BEGIN IMMEDIATE` (`adapters/sqlcipher/unit_of_work.py:71`); current profiles, receipt lookup, retry and inserts share that serialized transaction. Do not perform authority checks in an independently opened consent UoW or after commit. Subsequent consent/guardian changes are detected again at approval and read time.

The production mapper can currently create only child guardian_child preferences; its resolver rejects stored-memory references. This schema permitting household_all/replacement is not a new provider capability or browser endpoint. Trusted explicit guardian reapproval staging later needs a separate exact context/source rule and final guardian approval; it cannot be obtained by accepting a browser-supplied authority snapshot.

## Bypass closure in the first increment

Until the action-backed writer exists, child `LocalMemoryProposalService.decide` must raise `memory_child_decision_requires_coordinator` before mutation, even with a synthetically convincing AuthContext. Pending capture alone must not allow the existing subject=self/claim-only decision helper to approve a child record.

Public `SqlMemoryRepository.create/replace` reject a currently child subject. Enforce the guard also in `_insert_memory_record`/`_replace_memory_record` so callers cannot bypass by invoking those helpers. For replacement, check the stored target's actual scoped subject and whether it has historical child evidence, in addition to supplied subject/profile; do not let a changed profile class or supplied adult subject strip governed history. Existing adult self behavior, including direct repository explicit finite/NULL expiry updates, remains supported. Application raw SQL is not an authorization boundary; invalid legacy/raw rows stay unreadable until the later shared evidence-aware reader is installed.

First-increment tests that currently seed child rows through the direct public writer need to distinguish setup for deliberate legacy fixtures from authorized writes. Raw SQL fixture setup can deliberately model legacy invalid rows; tests must not treat it as successful child approval. Do not retain a production test-only bypass flag.

## Later approved-version persistence contract

Add the second table only together with the action-backed writer, in a new linear forward revision, e.g. `0020_child_memory_record_auth` if still next at that time. Exact name must be rebased if another accepted migration lands.

`memory_record_child_authorities` columns (NOT NULL except marked):

| Columns | Types / constraints |
|---|---|
| `memory_id`, `memory_version` | UUID TEXT, integer >=1; composite PK; FK memory_id→memory_records.memory_id only |
| `envelope_version` | TEXT ='child-memory-record-authority-v1' |
| `memory_proposal_id`, `memory_proposal_version` | UUID TEXT, integer=1; composite FK→proposal authority PK; UNIQUE pair |
| `household_id`, `child_subject_id`, `guardian_id` | UUID TEXT with households/subjects FKs |
| `child_profile_class`, `subject_authority_generation`, `guardian_generation` | child class snapshot, positive integer generations |
| `child_consent_receipt_id` | UUID TEXT FK consent_receipts.id |
| `kind`, `audience`, `sensitivity` | final approved non-working kind, permitted child audience, valid sensitivity |
| `action_proposal_id` | UUID TEXT FK action_proposals.id; UNIQUE |
| `approval_grant_id` | UUID TEXT FK authentication_grants.id; UNIQUE |
| `child_safe_audience_approval_grant_id` | nullable UUID TEXT FK authentication_grants.id |
| `decision_kind` | TEXT IN ('approve','edit_approve') |
| `decision_policy_version` | TEXT length 1..128, copied from exact action binding |
| `approved_at` | canonical UTC TEXT |
| `valid_until` | nullable canonical UTC TEXT; final effective record deadline |
| `final_claim_key_id`, `final_claim_hmac` | bounded key TEXT, BLOB32 |
| `authority_key_id`, `authority_hmac` | bounded key TEXT, BLOB32 |

Child-safe CHECK: `(audience='household_all' AND child_safe_audience_approval_grant_id IS NOT NULL AND child_safe_audience_approval_grant_id=approval_grant_id) OR (audience='guardian_child' AND child_safe_audience_approval_grant_id IS NULL)`. Explicit NOT NULL is necessary because SQLite CHECK permits NULL outcomes. Add UUID/time/integer checks as above, guardian != child, no-update/no-delete triggers, and indexes `(household_id,child_subject_id,child_consent_receipt_id)` and `(household_id,guardian_id,guardian_generation)`. All references use NO ACTION.

Do **not** FK `(memory_id,memory_version)` to the current `memory_records(memory_id,version)`: replacing the current row would invalidate historical evidence. The side table is the immutable version history of approval authority, not a full old-body reconstruction service. Its FK to memory_id retains row identity; its own PK preserves historical version identity. Soft deletion preserves this evidence. No historical body copies are needed for this bounded authority design.

`ChildMemoryRecordAuthority` is the strict internal typed representation. Extend `MemoryChildAuthorityCommitments` with `commit_final_claim`, `require_final_claim`, `commit_record`, `require_record`. Final claim purpose `memory.record.final-claim.v1`, canonical preimage `{envelope_version,household_id,child_subject_id,memory_proposal_id,memory_proposal_version,content:<exact finally approved typed content>,audience,sensitivity,source_receipt_ids}`. Record authority purpose `memory.record.child-authority.v1`, preimage `{envelope_version,authority:<ALL record fields except authority commitment>,proposal_frozen_commitment:<exact referenced proposal commitment>}`. Include final claim commitment, output memory ID/version, approving action/grant, guardian/receipt snapshot, policy, audience grant and effective deadline. Verify record authority without reading the body, then verify final claim after authorized body load. Both checks use the shared encoder/verifier.

Exact approved-writer call boundary can be:

```python
async def decide_in_uow(
    self, uow: IdentityUnitOfWork, command: DecideMemoryProposal,
    auth: AuthContext, *, action: ValidatedActionProposal,
) -> MemoryProposal: ...
```

Approval provider design owns the action draft's closed decision snapshot and canonical parameter function. Required relationships: action binding subject=guardian actor; action draft child subject=target child; action binding proposal ID=separate action proposal ID; action resource ID=memory proposal ID; memory proposal version=command expected version; target record/version matches frozen draft. Do not rewrite AuthContext to make IDs or actor appear equal.

In that same already-consuming coordinator UoW: reload pending/frozen proposal; verify original HMAC; reload current child, active same-household adult guardian and exact current receipt; verify original capture equals current; verify final edited content/audience/target/version against exact action parameter binding; call real `require_consumed_context_in_uow` and require returned context equals supplied auth; require non-null grant, assurance exactly PASSKEY_VERIFIED, source='passkey', actor=current guardian and age within [0,120s]. The coordinator consumes the grant once; the memory provider does not consume again.

Then compute resulting content, version and deadline; mutate record, append record-authority evidence, set proposal approved, append decision audit and coordinator action receipt/status in the **same transaction**, with no intermediate commit. Any failing CAS, evidence insert, audit or receipt rolls back record, proposal, record evidence and consumption. The private child write helper must verify database-backed approved proposal/action/consumed-grant evidence and the exact internal projection, not accept a caller-constructed ApprovedMemory or a bare signed DTO as proof of same-UoW approval. Refactor shared helpers to separate adult calls from this verified child path; direct public child writer remains denied.

Preserve `default_memory_lifecycle('episodic',created_at=approval_time).expires_at` for final episodic creates. Preserve target's exact nullable valid_until for replacements, including past deadlines and changed content kind. Store the resulting deadline in the new record authority. An expired replacement remains expired; a replacement is not a retention extension. Reject decision and expired proposal create no record authority. New reapproval uses a new proposal ID (currently proposal version 1) and target memory version N, resulting in record version N+1; never update an old authority row.

## Compatibility, packaging and verification plan

First increment introduces no public contracts/schema fixture changes. Add new internal service module packaging through the existing Python package layout and add the migration force-include entry to `apps/core/pyproject.toml`. Keep old frozen migration files unchanged. Update exact head/table/trigger expectations and installed wheel smoke; no live installation is required.

Verified head-sensitive files:

- `tests/integration/storage/test_migrations.py` (head graph, head table/trigger sets, upgrade/downgrade, lifecycle verifier results).
- `tests/unit/test_package_smoke.py`; `tests/security/test_scenario_guard.py`; root `Makefile` isolated core wheel smoke.
- `tests/integration/storage/test_durable_face_liveness.py`, `test_enrolled_face_templates.py`, `test_owner_action_sessions.py`.
- `tests/integration/deploy/test_core_macos_lifecycle.py`; `tests/security/test_identity_negative_reachability.py`.
- `tests/integration/storage/test_owner_backup_page_index.py` intentionally tests revision 0018 as the feature revision: preserve its historical NEW_REVISION constant; change only assertions that actually mean current head.

First-capture integration tests use private synthetic SQLCipher and real composition, not only a mocked unreachable staging service: signed provider receipt → actual AssistantProposalStager/current profile mapper → base+authority persisted in its UoW. Extend `tests/unit/providers/test_proposal_staging.py` for call/rollback shape; add `tests/integration/memory/test_child_memory_authority.py` for real persistence and `tests/integration/storage/test_child_memory_authority_migration.py` for schema integrity.

Required capture cases: K2 and N1; exact receipt/generation persisted; guardian active/current/same household adult; no consent/wrong purpose/expired/revoked/nonlatest/HMAC-invalid receipt; missing guardian/inactive/other household; child working/private/adults audience; expiry; exact retry; changed proposal ID/content/reason/confidence/source receipt order/scope/expiry/target under same idempotency key; changed guardian relation/child authority generation/receipt before retry; missing legacy evidence; corrupt HMAC/key/snapshot; failure after base insert rolls both inserts back; immutable update/delete and FK/partial-null constraints; restart/reopen preserves exact evidence. Prove no grant consumption or child durable record writes occur in capture-only delivery.

Preserve existing adult and expiry regressions in `tests/integration/memory/test_sql_memory.py`, especially replacement future/past/NULL, edited kind and episodic final-content cases near lines 879–1228. Keep `tests/property/test_memory_proposal_fuzz.py`, provider output/staging and key/commitment tests passing. Direct child repo create/replace and legacy decide must fail rather than retain synthetic compatibility.

Later writer tests must use real persisted consumed grants through coordinator, exact action-vs-memory IDs, edited content, atomic rollback, no PIN/recovery/self-child/other-adult substitutes, target/version race, consent renewal without reapproval, and append-only record-version evidence. Query/export tests must join `(memory_id, record.version)` to the exact authority version before body access; capture alone cannot change current read authorization claims. Revocation cancellation can use exact `action_proposals.resource_type='memory'` and resource_id→memory proposal ID plus approved memory decision action names; load/verify the frozen action snapshot when cancellation needs its detailed authority. No extra prepared-action link table is required.

## Deliberately unclaimed / genuinely unresolved

There is no new policy choice needed to capture current child/guardian/consent, reject legacy missing proof, require current real guardian passkey, retain immutable approved version evidence, or preserve accepted expiry behavior. Separate guardian subject-generation capture is omitted because accepted authority binds the child's relationship generation; current active guardian and real grant-currentness checks already cover the relevant boundary.

First capture does not implement full-draft mapper attestation, proposal-DEK encryption/reason key destruction, same-turn claim suppression, the 30-day pending lifecycle, broader adult write-policy work, or new owner memory readers described in the larger accepted plan. Existing SQLCipher encrypted-file storage remains. These are not fabricated by the new HMAC. If a new untrusted/browser staging route is later introduced, give it a real authenticated mapper/source-verification boundary before granting authority; do not expose the internal envelope as a client-supplied claim.

The accepted plan distinguishes draft validity from pending lifecycle; do not infer that a 30-day pending row extends the current 15-minute draft's approval validity. The missing approval-only disclosure rule for showing an old guardian-generation body to a new guardian remains unresolved; an explicitly supplied replacement claim can be approved without that disclosure. Non-owner guardian browser authentication is also not delivered by the current owner-only passkey surface. These gaps do not block the independently testable capture increment.
