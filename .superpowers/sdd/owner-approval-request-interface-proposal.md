# Approval evidence — concrete Task 2 contract

2026-09-21. Integrates `owner-approval-read-plan-root-adjudication.md`; proposal only, no implementation. Four tables suffice: two request tables and two event tables with distinct immutable decision/closure slots. No speculative legacy verifier or new memory.propose execution.

## Frozen types

All dataclasses below are frozen/slotted and validate exact types at construction and decoding. UUID zero remains valid. Integers reject bool; UTC datetime means exact datetime with zero offset. Existing ApprovalKind, display bands and AssuranceLevel literals are reused, not new policy enums. `CommitmentValue` is frozen `(algorithm: Literal['HMAC-SHA-256'], key_id: str, value_b64: str)` with canonical 32-byte MAC validation.

```python
class ApprovalRequestKey:
    namespace: Literal["action", "memory"]
    request_id: UUID
    version: int  # current action and memory producers: exactly 1

class ApprovalRequestEvidence:
    key: ApprovalRequestKey
    household_id: UUID
    actor_subject_id: UUID | None
    target_subject_id: UUID | None
    resource_type: str
    resource_id: UUID | None
    resource_scope: str | None
    session_id: UUID
    turn_id: UUID
    idempotency_key: UUID
    origin: Literal["admin", "local", "provider"] | None
    created_at: datetime
    expires_at: datetime
    action: str
    kind: ApprovalKind
    required_assurance: AssuranceLevel | None
    parameter_commitment: CommitmentValue | None
    policy_version: str | None
    policy_digest: str | None
    risk: ApprovalRisk
    sensitivity: ApprovalSensitivityBand
    storage_impact: ApprovalStorageImpact
    direct_target_count: int | None
    memory_request: ApprovalRequestKey | None

class ApprovalDecisionEvidence:
    key: ApprovalRequestKey
    household_id: UUID
    request_commitment: CommitmentValue
    decision: Literal["approved", "rejected"]
    cause: Literal["accepted_action", "memory_decision"]
    actor_subject_id: UUID | None
    reviewed_at: datetime
    grant_id: UUID
    decision_action_id: UUID
    claim_id: UUID | None
    receipt_id: UUID | None

class ApprovalClosureEvidence:
    key: ApprovalRequestKey
    household_id: UUID
    request_commitment: CommitmentValue
    cause: Literal["subject_revoked", "consent_revoked", "profile_deleted"]
    actor_subject_id: UUID | None
    closed_at: datetime

class SealedApprovalEvidence:
    payload: bytes
    commitment: CommitmentValue

class ValidatedApprovalFacts:
    validated: ValidatedActionProposal
    rule: ActionRule
    policy_digest: str
```

`closed_at` is private signed evidence, **not a new public DTO field**. New decisions always have a real review time; historical nullable display is not permission for new writers to omit it. Closure actor can be absent when the called invalidation hook genuinely has no initiating actor; never substitute the target. Source key, household and request commitment must match before event insertion.

Action evidence actor is validated.binding.subject_id (nullable under actual ActionBinding), resource fields exactly the validated draft/binding, and target_subject_id only a validated closed-draft subject field where applicable; no actor fallback. A finite adapter per exact draft class supplies the latter. Token action target remains resource_id, not target_subject_id. Memory evidence actor/target come from exact ProposalContext.actor_subject_id/draft.subject_id; resource_id is the optional draft.target_memory_id, resource_type='memory', resource_scope=None. Memory self-key identifies the proposed request even when create has no existing resource. Existing stage requires actor==subject; record that verified value, not a new assumption.

Action required_assurance is the actual validated value. **Underlying memory staging has no action assurance result:** set required_assurance=None, parameter_commitment=None, origin=None and original policy fields=None; do not invent a domain-assurance string. Record its actual sensitivity mapping and direct_target_count=1; storage/risk unavailable where unrecorded. Its action code is memory.create/replace/delete. `memory_request` is set only for actual memory.approve/edit_approve/reject drafts carrying proposal_id_ref+expected_version; record target_subject_id from that exact draft. No fabricated memory.propose lineage. Other action counts/sensitivity stay unavailable unless their closed producer mapping has demonstrated safe facts.

## Canonical encoding and signing

Payload is canonical_mapping_bytes of exactly `{format: 1, key_id: signer.key_id, record_kind: 'request'|'decision'|'closure', payload: <all declared fields>}`. Dataclass fields are encoded as named dictionaries; nested keys/commitments likewise. UUID→canonical lowercase string; time→utc_storage (27-character UTC microseconds); enum→value; optional→explicit null. No floats, aliases, unknown/duplicate fields or omitted nulls. Enforce ≤8192 bytes, exact re-encode equality and closed field sets. Counts 0..2**53-1; identifiers/strings use existing domain bounds, with action-name maximum128 and resource-scope maximum256. created<expires; decision created≤reviewed<original deadline. Closure time≥creation, not constrained below the deadline. A known accepted decision survives any later closure.

Rule digest is lowercase SHA256 hex over canonical_mapping_bytes of exactly ActionRule's action_name, risk, assurance, version, sorted allowed_profile_classes, mode, schema_version, maximum_uncertainty_micros. Sort profile-class strings explicitly; do not serialize frozenset iteration. Digest and recorded risk come from the same immutable rule used by validation.

`ApprovalEvidenceCommitments(commitments: PrivateCommitmentService)` requires the exact production service, created from `keys.action_parameters`; existing API is `commit_private(purpose, payload)->Commitment` (`identity/runtime.py:137–145`). No extraction of its private root. Expose:

```python
seal_request(value: ApprovalRequestEvidence) -> SealedApprovalEvidence
seal_decision(value: ApprovalDecisionEvidence) -> SealedApprovalEvidence
seal_closure(value: ApprovalClosureEvidence) -> SealedApprovalEvidence
open_request(value: SealedApprovalEvidence) -> ApprovalRequestEvidence
open_decision(value: SealedApprovalEvidence) -> ApprovalDecisionEvidence
open_closure(value: SealedApprovalEvidence) -> ApprovalClosureEvidence
```

Purposes are owner.approval.request.evidence.v1, owner.approval.decision.evidence.v1, owner.approval.closure.evidence.v1. Open verifies current exact key ID/algorithm/canonical MAC and constant-time comparison against recomputed commitment before returning the exact model. Unknown historical key fails. These are pure operations and introduce no auth capability.

## Repository and same-transaction calls

`ApprovalEvidenceRepository(*, commitments: ApprovalEvidenceCommitments)` exposes synchronous `put_request_in_tx(tx: UnitOfWorkProtocol, value: ApprovalRequestEvidence)->None`, `put_decision_in_tx(...ApprovalDecisionEvidence)->None`, `put_closure_in_tx(...ApprovalClosureEvidence)->None`; corresponding `put_*_in_uow(uow: AsyncUnitOfWorkProtocol, value)->None` perform exactly one run_sync call. No factory argument or nested transaction/commit. `load_request_data_in_tx(tx, key)->tuple[bytes,str,str]|None` and async `load_request_data_in_uow(uow,key)` return only payload/key-id/base64-MAC primitives; reconstruct/open outside the worker. Do not return custom evidence models through run_sync.

Request insertion verifies parent metadata and marker, inserts sealed evidence, then sets parent approval_evidence_format=1 in that **same** transaction. Parent source insertion begins with default0; its existing UoW remains uncommitted until evidence+marker succeed. Identical retry opens/verifies existing evidence; a conflicting payload fails. Marker1 without exact evidence fails. Marker0 with existing evidence is contradictory, not legacy. For a preexisting legacy row, verify only the explicitly supported legacy behavior and return existing operation without retrospective signing; the new read may remain unavailable. Failures must roll back, not commit marker0 new requests.

Events require marker1 and verified owning request commitment; insert-only decision slot permits one approved **or** rejected decision, never both. Identical retries return; different first-decision identity fails. Closure has its own immutable slot; an existing accepted decision is not replaced. Invalidation hooks write only for the rows their real pending-state transition affects; repeated/no-op invalidation does not mint a new event. No restrictive FK to grant/claim/receipt/actor or target support rows.

`ActionValidator.validate_with_approval_facts(draft: object, context: object)->ValidatedApprovalFacts` contains the current validate algorithm and single registry.get lookup; existing validate returns `.validated`. `ActionRule` already is a frozen dataclass with frozenset profile classes (`action_registry.py:26–35`). `ActionProposalService.stage_in_uow` uses this wrapper once, retains existing validation/provenance/current-subject checks, inserts candidate at its current new-row branch (`proposals.py:311–365`), and awaits put_request_in_uow before its existing audit/return. Use candidate.created_at/expires_at, not another clock sample. Its idempotent existing-row branch checks marker/evidence without signing today's rule onto history.

`LocalMemoryProposalService.stage_in_uow` calls put_request_in_tx from its existing `stage_in_tx`, immediately after actual INSERT and child-authority insert (`local_memory.py:206–275`). Use the captured now and exact draft/context. Its expired-without-insert return creates no evidence. Inject repository at actual `bootstrap/action_memory.py` construction for ActionProposalService and LocalMemoryProposalService; Task 3 later injects the same repository into ActionMutationCoordinator and the real invalidation owners. Existing factory ownership is unchanged.

## Realizable DDL (four tables)

Add checked INTEGER source markers default0 to action_proposals and memory_proposals; require typeof='integer' and value IN(0,1). Create `action_approval_request_evidence(request_id TEXT PRIMARY KEY REFERENCES action_proposals(id) ON DELETE CASCADE, request_version INTEGER NOT NULL CHECK(typeof(request_version)='integer' AND request_version=1), payload BLOB NOT NULL, key_id TEXT NOT NULL, mac TEXT NOT NULL, UNIQUE(request_id,request_version))`.

Create `memory_approval_request_evidence` with the same payload/key/MAC columns and PRIMARY KEY(request_id,request_version), CHECK exact integer version=1 under the current source constraint, and FOREIGN KEY(request_id,request_version) REFERENCES memory_proposals(proposal_id,proposal_version) ON DELETE CASCADE. The parent unique index already exists from migration0019. Do not add an unused action-version source column.

Create `action_approval_event_evidence` and `memory_approval_event_evidence`, each with request_id, request_version, record_kind TEXT CHECK(record_kind IN('decision','closure')), payload/key_id/mac and PRIMARY KEY(request_id,request_version,record_kind); composite FK to its corresponding request evidence table ON DELETE CASCADE. This enforces exactly one immutable decision slot regardless of approved/rejected subtype and one separate closure slot. Enforce payload typeof blob and length1..8192, key_id text length8..128, MAC text length44, canonical UUID-length/type checks in every table; parser/repository additionally enforce canonical UUID/base64, signed column equality and timestamp rules. No invented SQL guarantee that JSON-in-BLOB timestamps are independently checked by SQLite.

Add no-update triggers for all four evidence tables; deletion remains allowed for cascade. Migration downgrades drop evidence triggers/events/requests before checked marker columns, preserving source data and unrelated triggers/indexes. Markers are written only by the repository, not caller-visible defaults. Test raw marker/evidence mismatches, real previous-head default0 rows, exact memory-version FK, action version1 check, event-slot uniqueness, tamper, source deletion cascade and actual profile soft-closure separately. Source absent means no reconstructed history. No new production purge subsystem.

## Positive transaction recipe

Use existing real `_proposal_authority_service(factory, clock, provider)` fixture service/proposals, actual draft/provenance/source-receipt setup and real validator. Inject the evidence repository through its real constructor. Within one factory UoW: `staged = await proposals.stage_in_uow(uow,draft,context)`; `raw = await evidence.load_request_data_in_uow(uow, ApprovalRequestKey('action', staged.proposal_id,1))`; reconstruct SealedApprovalEvidence, open_request and assert exact identity/rule facts; await uow.rollback(). A second UoW must find neither proposal nor evidence. Repeat with commit and real idempotent staging; assert identical sealed bytes and no overwrite. For memory use the actual stage_in_uow draft/context fixture and assert source+evidence+marker rollback together. No always-success signatures, new return wrapper or real provider execution is required.

Task 3 first-decision calls belong to ActionMutationCoordinator.execute_in_uow, not ActionExecutor. This report defines the storage/signing contract only; it neither implements those calls nor authorizes new legacy admission. All source references were narrowly checked; no tests or broad inventory were run.
