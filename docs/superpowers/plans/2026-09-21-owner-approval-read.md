# Owner Approval Requests Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development for task-by-task execution with independent review.

2026-09-21. Overview is now source/offline accepted; future builder baseline is
`32df2db92123f3839ad3ca8d368f9b66b6e411f071463a278e8f47b42392a2ca`.
Root fully read/self-reviewed the final 997-line draft and reconciled the adopted
design. This is the promoted plan; source authority remains limited to each
explicit root-issued task brief. Task2A only may overlap the frozen Task1 graph.
Controlling adopted design: `docs/superpowers/specs/2026-09-21-owner-approval-read-design.md`.
Task1 is independently source-authorized under the formal plan
`docs/superpowers/plans/2026-09-21-owner-approval-display.md`; its finite vocabulary,
exact code and tests control that lane and the later producer/reader summaries.

> Execution: use superpowers:subagent-driven-development for approved independent
> tasks, or superpowers:executing-plans for sequential execution. Each task requires
> behavioral RED, minimal GREEN, author self-review, independent spec and quality
> review, and root acceptance on frozen bytes. Do not commit or modify Git state.

**Goal:** replace only the owner approval-list unavailable binding with a real,
body-free, owner-authorized view of one logical request and immutable version,
including all five kinds and every retained state for which mandatory evidence is
verifiable. Display absence compatibility does not repair missing integrity.

**Architecture:** called transactional producers retain signed scalar request and
decision evidence; a pure integrity-only verifier plus a bounded metadata
selector construct immutable snapshots; pure projection deduplicates and filters;
the rollback-only reader performs real owner/consent checks; stateless opaque
locators integrate with the existing memory decision resolver. Public compatibility
changes are restricted to the adopted display literals and nullable review time.

**Stack:** existing Python/Pydantic, SQLCipher/SQLAlchemy/Alembic, existing
cryptography/HKDF/AESGCM and key bundle, FastAPI in-process ASGI tests, React/TS,
existing OpenAPI generator and Vitest. No dependencies or installed/live operations.

## Binding global constraints

- Root adjudication and corrected design control: all five kinds; one request/version;
  no workflow union, active-subject-only visibility, child-only implementation,
  inferred lineage, guessed historical facts or silently successful subsets.
- Add display `unavailable` to risk, storage impact, count impact **and sensitivity**;
  add `closed`; approved/rejected may have absent original review time only when
  the decision itself is independently proved. No policy/assurance/domain enum change.
- Private bodies, labels, titles, claim/reason/audience, ciphertext length and private
  provenance must not be decrypted, disclosed or used as hidden read filters/counts.
  Existing mutation-time body loading after admission is unchanged.
- New evidence is written by actual existing staging/decision transactions and read
  by this endpoint. No uncalled helper, retrospective policy backfill, archive or
  retention extension. Rollback rolls back the operation and its evidence together.
- Historical verification checks retained integrity, not current authorization.
  Owner visibility grants no new right to decide another adult's or non-guardian
  child's request. Preserve passkey, consent, guardian, immutable version and state
  admission in the actual resolver.
- Reader SQL is rollback-only. Ordinary route authentication/proof/nonce writes are
  unchanged. Recheck through rollback and actual async worker exit; synchronously
  reconstruct the exact model after the last await. Do not claim atomicity across
  subsequent ordinary route authentication or the whole HTTP response interval.
- Do not change installed owner-app assembly, routes, unrelated read bindings,
  capabilities, recovery, provider/native/Reachy/VPN behavior or retention policy.
- Overview/shared files remain frozen until root accepts Overview and explicitly
  releases ownership. No imports of another task's actively edited test module.
- Use private head-migrated test databases and synthetic signed identities. No
  network/listener/install/download/browser/live credentials/installed database.

## Fixed internal contracts and bounds

The proposed names below are implementation interfaces, not new public DTOs.

1. `ApprovalRequestKey(namespace, request_id, version)`: namespace `action` or
   `memory`; canonical UUID (zero is not categorically forbidden); exact integer
   version 1..2**53-1. Action schema 1.0 currently has one immutable draft per ID:
   explicitly record request version 1, do not parse a schema string as a version.
2. `ApprovalRequestEvidence` is frozen scalar metadata: key, household, actor,
   target, created/deadline, action/operation, kind, actual required assurance,
   policy rule digest/risk when recorded, sensitivity/impact values or explicit
   absence, optional authenticated underlying memory key, evidence format/key ID
   and commitment. Canonical payload maximum 8192 bytes; reject oversized values.
   No body, ciphertext, arbitrary text summary or private provenance in payload.
3. `ApprovalDecisionEvidence` binds the exact key and approved/rejected decision;
   separate `ApprovalClosureEvidence` binds actual invalidation. Both retain
   original grant/action/receipt/claim identifiers where applicable, actual accepted
   time when present, and evidence commitment. First accepted decision is immutable;
   retry grants never replace it. Invalidation is separate from accepted decision.
4. Use two request-evidence tables: action FK→`action_proposals.id` plus
   CHECK(request_version=1), and memory composite FK→existing
   `memory_proposals(proposal_id,proposal_version)`, both `ON DELETE CASCADE`.
   Do not add a source action-version column or pretend a composite action parent
   key exists. Corresponding event-evidence tables reference request evidence and
   have one decision slot (approved OR rejected) plus one independent closure slot.
   Add source evidence-format markers defaulting to 0
   for existing rows; called new writers set 1 atomically. Format 1 without exact
   evidence fails, never downgrades to legacy. Migration does not mint signatures
   or change legacy facts. Preserve existing body/history purge behavior; evidence
   must disappear no later than its source request and must not prevent deletion.
5. New `ApprovalEvidenceCommitments` uses `PrivateCommitmentService` over existing
   action-parameter key material, distinct request/decision/closure purpose strings and
   canonical scalar encoding. Constant-time verification; household/source IDs,
   version, key ID and format are signed. Existing key-rotation limitations remain
   explicit; unknown historical key fails unavailable, not unchecked acceptance.
6. Projection uses fixed server descriptions of action/operation, never private
   free text. Count impact means **direct logical target count**, not affected
   people, cascade cardinality or bytes: 0=none, 1=single, 2..9=few, >=10=many.
   Only a producer with a proven exact direct-target count records it. Memory
   create/replace/delete has one logical target; broad exports/cascades have no
   established exact count and explicitly record absence. Storage impact remains
   unavailable absent an actual supported estimate; structural count is not a
   storage estimate. No fabricated low/none default.
7. New action risk is the actual validated rule's risk, bound to its canonical rule
   digest in the same staging call. New memory requests without an original policy
   risk explicitly record absence. Memory sensitivity maps its exact domain scalar
   through the explicit descriptive mapping public→low, household/personal→moderate,
   sensitive→high, restricted→restricted; generic actions record absence unless
   an existing validated scalar provides the fact. Absence never masks unknown
   action names, malformed source values or missing mandatory identity/integrity.
8. Selector batches 128 physical candidate requests, hard inspection ceiling 4096
   per read; one extra candidate detects overflow, which fails the whole page.
   Bounded support queries likewise reject >4096 rows, including dangling links.
   No truncation success. Authenticate and deduplicate the bounded scoped set
   before applying kind/state/risk filters and the page limit. Default 50, max 100;
   order `(created_at, namespace, UUID.bytes, version)`, exclusive keyset cursor.
   This deliberately trades large-history availability for a documented bounded
   complete scan; raising the ceiling is a later measured internal change.
9. `OwnerApprovalTokenCipher(source_root, *, source_key_id, household_id)` uses
   existing AESGCM/HKDF with distinct handle/cursor purposes. Read handles prefix
   `appr_r1_`; binary payload format1 + namespace1 + flags1 + request UUID16 +
   target UUID16 + version8 + expiry-microseconds8 =51 bytes; nonce12+tag16 gives
   79 encrypted bytes, 106 unpadded URL-safe base64 characters, total114 <=128.
   Flag bit0 means target present (absent requires all-zero target bytes; a real
   zero UUID has bit0 set), bit1 means pending at issuance; reject other bits.
   A history-at-issuance token can never become mutation-admissible by reopening
   its source. Memory target is exact proposal subject; action target is the exact
   nullable resource_id, never an invented actor/subject fallback.
   AAD binds household, owner, session, owner/profile/session generations, LAN
   origin generation and purpose; bind access_mode=loopback and exact LAN None,
   matching the current OwnerRequestContext rather than implying LAN issuance.
   TTL <=5 minutes and session idle/absolute limit;
   pending actionability also respects request deadline. Historical handle expiry
   is not the historical request deadline. Cursor adds canonical filter including
   limit and last ordering key; enforce existing512-character bound before decrypt.
   Unsupported namespaces/formats and tampering fail; never try legacy fallback
   for malformed `appr_r1_` handles. Old issued `appr_` database handles still work.
10. `ApprovalHistoryData` consists solely of primitives/tuples across `run_sync`.
    `approval_history_snapshot_from_data` validates outside the worker; no domain
    models cross that boundary. `ApprovalHistorySnapshot` and entries are immutable.
    UTC exact datetimes, finite enums, coherent IDs/times and representation checks
    precede token creation/publication. No newly tightened unrelated public ranges.

### Frozen evidence encoding and storage interface (Tasks 2/3)

The following incorporates the independently checked request-interface proposal.
It is the exact producer/storage contract consumed by the tasks below.

## Frozen types

All dataclasses below are frozen/slotted and validate exact types at construction and decoding. UUID zero remains valid. Integers reject bool; UTC datetime means exact datetime with zero offset. Existing ApprovalKind, display bands and AssuranceLevel literals are reused, not new policy enums. `CommitmentValue` is frozen `(algorithm: Literal['HMAC-SHA-256'], key_id: str, value_b64: str)` with canonical 32-byte MAC validation.

The pure module must not import the actively edited API DTO or validator. Define
internal aliases with these exact values, kept in parity by Task1/2 contract tests:
```python
type ApprovalKind = Literal["memory", "identity_enrollment", "sensitive_change", "budget", "provider"]
type ApprovalRisk = Literal["low", "medium", "high", "critical", "unavailable"]
type ApprovalSensitivityBand = Literal["low", "moderate", "high", "restricted", "unavailable"]
type ApprovalStorageImpact = Literal["none", "low", "moderate", "high", "unavailable"]
```
AssuranceLevel and ValidatedActionProposal come from existing contract modules;
ActionRule comes from the frozen policy module. No existing package-init change.

```python
class ApprovalRequestKey:
    namespace: Literal["action", "memory"]
    request_id: UUID
    version: int  # current action and memory producers: exactly 1

class ApprovalRequestEvidence:
    key: ApprovalRequestKey
    household_id: UUID
    actor_subject_id: UUID | None
    actor_authority_generation: int | None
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
    memory_link_kind: Literal["reference", "intended_stage"] | None
    memory_draft_commitment: CommitmentValue | None
    memory_target_version: int | None
    memory_source_sensitivity: Literal["public", "household", "personal", "sensitive", "restricted"] | None

class ApprovalDecisionEvidence:
    key: ApprovalRequestKey
    household_id: UUID
    request_commitment: CommitmentValue
    decision: Literal["approved", "rejected"]
    cause: Literal["accepted_action", "memory_decision", "direct_memory_decision"]
    actor_subject_id: UUID | None
    reviewed_at: datetime
    grant_consumed_at: datetime
    grant_id: UUID
    decision_action_id: UUID | None  # None ONLY for direct_memory_decision
    claim_id: UUID | None
    receipt_id: UUID | None
    enrollment_id: UUID | None  # actual result ONLY for accepted identity.enroll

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

Action evidence actor is validated.binding.subject_id (nullable under actual ActionBinding); actor_authority_generation is candidate.subject_authority_generation captured by the actual staging writer. Require its exact positive integer when an action actor exists, and None when no actor exists; do not resample current generation later. Underlying memory evidence uses actor_authority_generation=None because it has no action binding generation. Resource fields are exactly the validated draft/binding, and target_subject_id only a validated closed-draft subject field where applicable; no actor fallback. A finite adapter per exact draft class supplies the latter. Token action target remains resource_id, not target_subject_id. Memory evidence actor/target come from exact ProposalContext.actor_subject_id/draft.subject_id; resource_id is the optional draft.target_memory_id, resource_type='memory', resource_scope=None. Memory self-key identifies the proposed request even when create has no existing resource. Existing stage requires actor==subject; record that verified value, not a new assumption.

Action required_assurance is the actual validated value. **Underlying memory staging has no action assurance result:** set required_assurance=None, parameter_commitment=None, origin=None and original policy fields=None; do not invent a domain-assurance string. Record its actual sensitivity mapping and direct_target_count=1; storage/risk unavailable where unrecorded. Its action code is memory.create/replace/delete. Exact memory links follow the closed rules below, including expire references and a non-causal memory.propose intended-stage commitment. No new provider or execution path is introduced. Other action counts/sensitivity stay unavailable unless their closed producer mapping has demonstrated safe facts.

## Canonical encoding and signing

Root integration correction: actor_authority_generation preserves the existing
source's exact positive-int domain, not the version/count JS-safe upper bound.
For this field only, values1..2**53-1 retain JSON integers; larger values use
canonical positive ASCII decimal strings. Decode only strings strictly above
that safe range, rejecting alternate representations. None remains null. This
preserves old valid bytes while allowing exact retained SQL generations without
RFC8785 loss; payload bounds/MAC-before-parse/canonical re-encoding are unchanged.

### Exact memory intention/reference contract

- approve/edit_approve/reject/**expire**: memory_request is the signed memory key
  `(proposal_id_ref, expected_version)`, memory_link_kind='reference',
  memory_draft_commitment=None; target_subject_id is exact draft.subject_id and
  resource_id must equal proposal_id_ref. Expire is a closure intention, not proof
  a deadline elapsed or a human reviewed the request.
- memory.propose: memory_request is `(nested.proposal_id,1)`,
  memory_link_kind='intended_stage', and memory_draft_commitment is produced from
  the exact validated nested MemoryProposalDraft. Verify nested household and
  target subject agree with the signed action scope. This records intention, not
  causal execution or successful creation; no new propose/expire provider exists.
- Actual underlying memory: memory_request=None, memory_link_kind=None, with its
  memory_draft_commitment produced by the same helper over the actual inserted
  draft. An expired-without-insert return produces no evidence row.
- Other actions, including independent memory.delete/export on existing records:
  all three link fields are None. Never collapse by action prefix or subject/time.

Add pure `commit_memory_draft(draft: MemoryProposalDraft) -> CommitmentValue` to
ApprovalEvidenceCommitments. Require the exact validated draft and sign
`canonical_mapping_bytes({"format": 1, "proposal_version": 1,
"draft": draft.model_dump(mode="json")})` using purpose
`owner.approval.memory-draft.identity.v1` and existing action_parameters material.
Only the bounded commitment enters request evidence; never persist input bytes,
their length or a private draft there. GET never recomputes it from a body. Compare
complete algorithm/key/value with constant-time MAC comparison and exact known key.
Existing claim/action/child-authority commitments cover different payloads and must
not substitute for this full immutable-draft commitment.

Verify both complete request envelopes and exact namespace/ID/version/household/
target first. Intended-stage plus independently present matching draft commitment
collapses into the underlying memory request, without borrowing the intention's
authorization/decision as the memory decision. Multiple exact intentions still
produce one row. Absent underlying request leaves the valid pending action intention
as its own read-only memory-action row, never a synthetic underlying request or
guardian hint. Same-key missing/bad/different commitment fails whole-page; deleted
source is not reconstructed. Unsupported executed staging claim still fails absent
actual execution evidence. Reference actions require independently verified exact
underlying identity/version; missing mandatory reference fails, not silent omission.

Payload is canonical_mapping_bytes of exactly `{format: 1, key_id: signer.key_id, record_kind: 'request'|'decision'|'closure', payload: <all declared fields>}`. Dataclass fields are encoded as named dictionaries; nested keys/commitments likewise. UUID→canonical lowercase string; time→utc_storage (27-character UTC microseconds); enum→value; optional→explicit null. No floats, aliases, unknown/duplicate fields or omitted nulls. Enforce ≤8192 bytes, exact re-encode equality and closed field sets. Counts 0..2**53-1; identifiers/strings use existing domain bounds, with action-name maximum128 and resource-scope maximum256. created<expires; decision created≤reviewed<original deadline. Closure time≥creation, not constrained below the deadline. A known accepted decision survives any later closure.

Pure `approval_rule_digest(rule: ActionRule) -> str` returns lowercase SHA256 hex over canonical_mapping_bytes of exactly ActionRule's action_name, risk, assurance, version, sorted allowed_profile_classes, mode, schema_version, maximum_uncertainty_micros. Sort profile-class strings explicitly; do not serialize frozenset iteration. Digest and recorded risk come from the same immutable rule used by validation.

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

`ApprovalEvidenceRepository(*, commitments: ApprovalEvidenceCommitments)` exposes synchronous `put_request_in_tx(tx: UnitOfWorkProtocol, value: ApprovalRequestEvidence)->None`, `put_decision_in_tx(tx: UnitOfWorkProtocol, value: ApprovalDecisionEvidence)->None`, `put_closure_in_tx(tx: UnitOfWorkProtocol, value: ApprovalClosureEvidence)->None`; corresponding `put_*_in_uow(uow: AsyncUnitOfWorkProtocol, value)->None` perform exactly one run_sync call. No factory argument or nested transaction/commit. `load_request_data_in_tx(tx, key)->tuple[bytes,str,str]|None` and async `load_request_data_in_uow(uow,key)` return only payload/key-id/base64-MAC primitives; reconstruct/open outside the worker. Do not return custom evidence models through run_sync.

Request insertion verifies parent metadata and marker, inserts sealed evidence, then sets parent approval_evidence_format=1 in that **same** transaction. Parent source insertion begins with default0; its existing UoW remains uncommitted until evidence+marker succeed. Identical retry opens/verifies existing evidence; a conflicting payload fails. Marker1 without exact evidence fails. Marker0 with existing evidence is contradictory, not legacy. For a preexisting legacy row, verify only the explicitly supported legacy behavior and return existing operation without retrospective signing; the new read may remain unavailable. Failures must roll back, not commit marker0 new requests.

Events require marker1 and verified owning request commitment; insert-only decision slot permits one approved **or** rejected decision, never both. Identical retries return; different first-decision identity fails. Closure has its own immutable slot; an existing accepted decision is not replaced. Invalidation hooks write only for their exact affected pending request set, including the actor-generation hook whose source status remains pending. Repeated/no-op invalidation preserves an existing first closure and does not mint a new event. No restrictive FK to grant/claim/receipt/actor or target support rows.

`ActionValidator.validate_with_approval_facts(draft: object, context: object)->ValidatedApprovalFacts` contains the current validate algorithm and single registry.get lookup; existing validate returns `.validated`. `ActionRule` already is a frozen dataclass with frozenset profile classes (`action_registry.py:26–35`). `ActionProposalService.stage_in_uow` uses this wrapper once, retains existing validation/provenance/current-subject checks, inserts candidate at its current new-row branch (`proposals.py:311–365`), and awaits put_request_in_uow before its existing audit/return. Use candidate.created_at/expires_at, not another clock sample. Its idempotent existing-row branch checks marker/evidence without signing today's rule onto history.

`LocalMemoryProposalService.stage_in_uow` calls put_request_in_tx from its existing `stage_in_tx`, immediately after actual INSERT and child-authority insert (`local_memory.py:206–275`). Use the captured now and exact draft/context. Its expired-without-insert return creates no evidence. Inject repository at actual `apps/core/src/tuntun_core/bootstrap/action_memory.py` construction for ActionProposalService and LocalMemoryProposalService; Task3 injects a repository into ActionMutationCoordinator and the real invalidation owners. Identity composition precedes action_memory: construct separate stateless repositories in the existing identity builders and action_memory builder from the same exact keys.action_parameters material. Do not require the later action_memory repository to exist during identity construction. Every repository has the same canonical signing purpose/key ID/root and no private factory/transaction state; existing factory ownership is unchanged.

## Realizable DDL (four tables)

Add checked INTEGER source markers default0 to action_proposals and memory_proposals; require typeof='integer' and value IN(0,1). Create `action_approval_request_evidence(request_id TEXT PRIMARY KEY REFERENCES action_proposals(id) ON DELETE CASCADE, request_version INTEGER NOT NULL CHECK(typeof(request_version)='integer' AND request_version=1), payload BLOB NOT NULL, key_id TEXT NOT NULL, mac TEXT NOT NULL, UNIQUE(request_id,request_version))`.

Create `memory_approval_request_evidence` with the same payload/key/MAC columns and PRIMARY KEY(request_id,request_version), CHECK exact integer version=1 under the current source constraint, and FOREIGN KEY(request_id,request_version) REFERENCES memory_proposals(proposal_id,proposal_version) ON DELETE CASCADE. The parent unique index already exists from migration0019. Do not add an unused action-version source column.

Create `action_approval_event_evidence` and `memory_approval_event_evidence`, each with request_id, request_version, record_kind TEXT CHECK(record_kind IN('decision','closure')), payload/key_id/mac and PRIMARY KEY(request_id,request_version,record_kind); composite FK to its corresponding request evidence table ON DELETE CASCADE. This enforces exactly one immutable decision slot regardless of approved/rejected subtype and one separate closure slot. Enforce payload typeof blob and length1..8192, key_id text length8..128, MAC text length44, canonical UUID-length/type checks in every table; parser/repository additionally enforce canonical UUID/base64, signed column equality and timestamp rules. No invented SQL guarantee that JSON-in-BLOB timestamps are independently checked by SQLite.

Add no-update triggers for all four evidence tables; deletion remains allowed for cascade. Migration downgrades drop evidence triggers/events/requests before checked marker columns, preserving source data and unrelated triggers/indexes. Markers are written only by the repository, not caller-visible defaults. Test raw marker/evidence mismatches, real previous-head default0 rows, exact memory-version FK, action version1 check, event-slot uniqueness, tamper, source deletion cascade and actual profile soft-closure separately. Source absent means no reconstructed history. No new production purge subsystem.

## Positive transaction recipe

Use the actual `proposals` service of `tests/integration/actions/test_external_execution.py::_build_environment` with its exact draft/provenance staging setup, without dispatching its synthetic provider. Do not treat `test_action_repository.py::_proposal_authority_service` as a proposal service: it returns claim authority. The connected final HTTP fixture separately uses actual ProductionContainer and real owner authentication. Inject the evidence repository through its real constructor. Within one factory UoW: `staged = await proposals.stage_in_uow(uow,draft,context)`; `raw = await evidence.load_request_data_in_uow(uow, ApprovalRequestKey('action', staged.proposal_id,1))`; reconstruct SealedApprovalEvidence, open_request and assert exact identity/rule facts; await uow.rollback(). A second UoW must find neither proposal nor evidence. Repeat with commit and real idempotent staging; assert identical sealed bytes and no overwrite. For memory use the actual stage_in_uow draft/context fixture and assert source+evidence+marker rollback together. No always-success signatures, new return wrapper or real provider execution is required.


## Task 1 — display contract, generated parity and UI (independent lane)

This task is now separately source-authorized and fully specified in
`docs/superpowers/plans/2026-09-21-owner-approval-display.md` and its exact twelve-file
brief. That formal plan is incorporated here without duplicating or changing its
finite English/Hindi summary table, rendering predicates, lifecycle code, fixtures
or generator commands. Root corrected Python test construction to
`model_validate_json(json.dumps(payload), strict=True)` and explicit filter coverage
to the existing low-level TuntunClient query API; AdminApiClient.read has no filter
overload. Do not introduce a filtering UI or reopen that assigned lane.

- [x] Task1 author records behavioral RED/GREEN, full contract/client parity and all
  twelve final hashes; independent spec/quality review and root acceptance complete.
  See owner-approval-display-root-final.md; endpoint remains later work.
- [ ] Other tasks preserve its frozen DTO/import graph during generator, contract
  collection and client gates; do not begin core edits without root's release.
- [ ] Later projection uses exactly the formal summary vocabulary; only Task6 current
  reader may emit approval.memory.guardian_review after metadata preflight. UI
  checks memory+pending+that exact code+existing capability+freshness. All other
  rows read-only, unknown/mismatched codes neutral fallback, no risk/step-up authority.
- [ ] Backend acceptance retains all newly adopted literals (four unavailable
  bands, closed, nullable historical review), aware timestamp ordering, existing
  handle bounds and unchanged public fields/routes.

## Task 2 — authenticated request evidence and called staging writers

Execution status: Task2A pure v3, Task2B schema and Task2C called request producers
are source/offline ACCEPTED under their exact root-final records and manifests.
Task2C root final288covering/112compatibility/static gates pass. Cross-stage
producer-to-reader/dedup and actual profile soft-closure obligations below remain
open for Tasks3/5/6; component acceptance does not close those or this endpoint.

**Internal Task2A gate, requiring its separate root authorization brief:** only NEW
`apps/core/src/tuntun_core/services/actions/approval_evidence.py` and
`tests/unit/actions/test_approval_evidence.py` may be authored/tested while UI's
public import graph is frozen. Implement the pure types, closed canonical encoding,
signing/opening and memory-draft HMAC only. Do not import validator/API DTOs, edit
package init, schema, constructors, staging or composition. Use the frozen contracts,
ActionRule and key APIs. Its test/signature review can finish independently but
does not complete Task2 or claim any called producer evidence. Remaining Task2
ownership below waits explicit root release of UI's transitive import freeze.

Once separately authorized, Task2A's bounded gate is:
```sh
.venv/bin/pytest tests/unit/actions/test_approval_evidence.py -q --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/services/actions/approval_evidence.py tests/unit/actions/test_approval_evidence.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/actions/approval_evidence.py tests/unit/actions/test_approval_evidence.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/services/actions/approval_evidence.py
```
Tests cover exact fields/absences, generation/source namespace invariants, all
three record kinds, canonical re-encoding, wrong keys/purposes, immutable first
decision/closure shapes and full-memory-draft commitment changes. This gate runs
no mutable DTO/generator/producer imports and claims no called-writer acceptance.

Root execution partition: independent Task2B schema-only gate is now authorized
by owner-approval-evidence-schema-task-brief.md: new0022 migration, its new test,
and bounded existing test_migrations.py expectations. Root verified Task1's five
contract modules do not use Alembic/DB fixtures and Task2A has no migration
dependency. No existing production imports change. Called repository/staging/
composition work is Task2C and still waits accepted interfaces and root release.

**New:** `apps/core/src/tuntun_core/services/actions/approval_evidence.py`,
`apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py` under core package;
`apps/core/src/tuntun_core/services/actions/approval_evidence_port.py` supplies the
shared staging port without service-to-adapter imports. Both staging constructors
also receive the actual pure ApprovalEvidenceCommitments instance separately;
bootstrap passes the same instance to both and the repository. Read
owner-approval-producer-port-note.md for exact adopted retry/call signatures.
For Task2C implement request insertion/load/retry only; decision/closure insertion
methods remain Task3 with their actual called writers, not unused Task2 helpers.
`apps/core/migrations/versions/0022_owner_approval_evidence.py` (current predecessor
0021_child_memory_locators; root resolves any newly assigned migration before work);
`tests/unit/actions/test_approval_evidence.py`,
`tests/integration/storage/test_owner_approval_evidence_migration.py`,
`tests/integration/storage/test_owner_approval_evidence_producers.py`.
**Modify:** `apps/core/src/tuntun_core/services/actions/validator.py`, `apps/core/src/tuntun_core/services/actions/proposals.py`,
`apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py`, `apps/core/src/tuntun_core/bootstrap/action_memory.py`,
`apps/core/src/tuntun_core/bootstrap/container.py` and their existing
construction fixtures as required. Exact current construction fixture owners are
`tests/integration/actions/test_action_repository.py`,
`tests/integration/actions/test_external_execution.py`,
`tests/integration/memory/test_sql_memory.py`, and
`tests/security/test_action_proposal_boundary.py`; Task2 owns their bounded
constructor/real evidence-fixture changes and reports each delta. Task3 takes
external_execution only after Task2 freezes/releases it. Existing fake-UoW unit
fixtures may expose a recording evidence port, but real integration fixtures use
actual commitments/SQL; never weaken production mandatory evidence injection.
Add keyword `approval_evidence` to actual ActionProposalService and
LocalMemoryProposalService constructors; `build_sqlcipher_action_memory_runtime`
constructs one exact repository and passes it to both, preserving factory ownership.

- [ ] RED real stage→SQL evidence assertion before adding writer; migration RED
  proves new private table absent, not an import failure. No source write before RED.
- [ ] `ActionValidator.validate_with_approval_facts(draft, context)` returns existing
  validated proposal plus frozen actual rule facts from **that validation**;
  existing `validate` delegates and returns only its old result. Do not perform a
  second registry lookup that can disagree or change public contract dataclasses.
- [ ] Extend `ActionProposalService.stage_in_uow` at its actual new insert to call
  `ApprovalEvidenceRepository.put_request_in_uow`. Sign exact valid draft
  metadata while the legitimate staging writer already has it. Record actual
  memory target ID **and version** from MemoryActionDraft, not resource ID alone.
  Existing idempotent retry verifies existing evidence or documented legacy shape;
  never signs historical display facts using today's rule.
- [ ] `LocalMemoryProposalService.stage_in_uow(uow, draft, context)` writes exact
  proposal evidence only after actual insertion in `stage_in_tx`, not its early
  expired-without-insertion return. Record explicit safe absences. Its arguments
  carry no initiating action ID, and `MemoryLocalActionProvider` implements only
  approve/edit_approve/reject. Do not invent a memory.propose/expire provider.
  Capture signed reference links for approve/edit_approve/reject/expire and the
  exact intended_stage/full-draft HMAC for propose at its real action staging.
  Actual underlying staging independently signs the same draft identity; only
  verified equality allows dedup, never an assertion that the action executed.
- [ ] Producer→read tests independently stage an intended action and actual memory
  through their existing writers; exact draft matches collapse without GET body
  loading. Same ID/version with changed content, reason, deadline, session or target
  fails whole-page. Cover intended-only action, duplicate intentions, missing/
  foreign/malformed underlying proof, expired-without-insert memory return and
  accepted request followed by an expire intention. Do not dispatch a new provider.
- [ ] Add exact injected `ApprovalEvidenceCommitments`/repository to production
  composition using existing key material. No optional production fallback that
  silently omits evidence. Existing narrow fixtures supply honest dependencies.
- [ ] Migration tests upgrade a real previous-head DB with legacy rows, preserve
  source facts/default0, enforce source/version/FK/size/time constraints, cascade
  source deletion, and fail missing/tampered format1 evidence. Test actual profile
  soft-closure in its real transaction; separately test explicit fixture parent
  DELETE/FK cascades as schema compatibility, not a deployed purge subsystem.
- [ ] Enumerate `PHASE1_ACTION_PROVIDER_ACTIONS` exhaustively for kind mapping;
  provider.review/configure→provider, budget.change→budget, enroll/cancel→identity,
  independent memory actions→memory, remaining approval-bearing changes→sensitive.
  Preemptive/read-only actions never get synthetic requests. Tests fail on a new
  registry name until its classification is explicitly assigned.

Critical transaction test shape (the new producer fixture supplies real factory,
proposals, draft and context; no fake signatures). Read actual primitive SQL bytes,
not an undefined evidence repository loader:
```python
async with factory() as uow:
    staged = await proposals.stage_in_uow(uow, draft, context)
    row = await uow.run_sync(lambda tx: tuple(tx.exec_driver_sql(
        "SELECT payload,key_id,mac FROM action_approval_request_evidence WHERE request_id=?",
        (str(staged.proposal_id),),
    ).one()))
    sealed = SealedApprovalEvidence(
        payload=row[0],
        commitment=CommitmentValue("HMAC-SHA-256", row[1], row[2]),
    )
    evidence = evidence_commitments.open_request(sealed)
    assert evidence.key.request_id == staged.proposal_id
    await uow.rollback()
async with factory() as uow:
    count = await uow.run_sync(lambda tx: tx.exec_driver_sql(
        "SELECT count(*) FROM action_approval_request_evidence WHERE request_id=?",
        (str(draft.proposal_id),),
    ).scalar_one())
    assert count == 0
    await uow.rollback()
```
`StagedActionProposal.proposal_id` is the existing property; do not introduce a
new result wrapper to satisfy this test.

Runnable pure Task2 test (new unit module; all imports shown) pins canonical bytes
and tamper failure independently of SQL fixtures:
```python
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from tuntun_contracts.base import Sensitivity
from tuntun_contracts.memory import MemoryProposalDraft
from tuntun_core.services.actions.approval_evidence import (
    ApprovalEvidenceCommitments, ApprovalRequestEvidence, ApprovalRequestKey,
)
from tuntun_core.services.identity.runtime import (
    PrivateCommitmentService, Task1IdentityKeyMaterial,
)

def test_request_evidence_is_exact_and_tamper_evident() -> None:
    commitments = PrivateCommitmentService(
        Task1IdentityKeyMaterial(bytes(range(32)), "approval-test-key"),
    )
    signer = ApprovalEvidenceCommitments(commitments)
    now = datetime(2026, 9, 21, tzinfo=UTC)
    uid = UUID(int=1)
    draft = MemoryProposalDraft(
        proposal_id=uid, schema_version="1.0", operation="delete",
        household_id=UUID(int=2), subject_id=UUID(int=3), session_id=UUID(int=4),
        turn_id=UUID(int=5), idempotency_key=UUID(int=6), content=None,
        audience=None, target_memory_id=UUID(int=7), expected_version=1,
        sensitivity=Sensitivity.PERSONAL, confidence_micros=1_000_000,
        reason="synthetic test", claim_commitment=commitments.commit_private(
            "approval.test.claim", b"synthetic test claim",
        ), source_receipt_ids=(UUID(int=8),), expires_at=now + timedelta(minutes=5),
    )
    request = ApprovalRequestEvidence(
        key=ApprovalRequestKey("memory", uid, 1), household_id=UUID(int=2),
        actor_subject_id=UUID(int=3), actor_authority_generation=None,
        target_subject_id=UUID(int=3),
        resource_type="memory", resource_id=UUID(int=7), resource_scope=None,
        session_id=UUID(int=4), turn_id=UUID(int=5), idempotency_key=UUID(int=6),
        origin=None, created_at=now, expires_at=now + timedelta(minutes=5),
        action="memory.delete", kind="memory", required_assurance=None,
        parameter_commitment=None, policy_version=None, policy_digest=None,
        risk="unavailable", sensitivity="moderate", storage_impact="unavailable",
        direct_target_count=1, memory_request=None, memory_link_kind=None,
        memory_draft_commitment=signer.commit_memory_draft(draft),
    )
    sealed = signer.seal_request(request)
    assert signer.open_request(sealed) == request
    assert signer.seal_request(request) == sealed
    changed = draft.model_copy(update={"reason": "changed synthetic reason"})
    assert signer.commit_memory_draft(changed) != request.memory_draft_commitment
    with pytest.raises(PermissionError):
        signer.open_request(replace(sealed, payload=sealed.payload + b" "))
```
Model enum aliases must accept the exact specified literals or normalize before
construction consistently; no coercion of malformed scalars. Expected initial
behavioral RED comes from an unimplemented callable raising NotImplementedError,
not a missing import; then replace the seam with actual signing/verification.

Gate:
```sh
.venv/bin/pytest tests/unit/actions/test_approval_evidence.py tests/integration/storage/test_owner_approval_evidence_migration.py tests/integration/storage/test_owner_approval_evidence_producers.py tests/integration/storage/test_migrations.py tests/security/test_action_proposal_boundary.py tests/security/test_action_proposal_crypto.py tests/unit/providers/test_proposal_staging.py tests/integration/memory/test_child_memory_proposal_authority.py -q --tb=short
.venv/bin/pytest tests/integration/actions/test_action_repository.py tests/integration/actions/test_external_execution.py tests/integration/memory/test_sql_memory.py -q --tb=short
```
Independent review must trace real calls and deletion lifecycle, not just schema tests.

## Task 3 — original decision writers and pure signed-history verification

Wait for Task 2 accepted interfaces; own its evidence modules only after explicit
handoff. **Modify:** `apps/core/src/tuntun_core/services/actions/executor.py`,
`apps/core/src/tuntun_core/services/auth/local.py` (real revocation writer only),
`apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py`, `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py`,
`apps/core/src/tuntun_core/services/identity/subject_revocation.py`, `apps/core/src/tuntun_core/services/identity/revocation_handlers.py`,
`apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py`; actual composition injection in
`apps/core/src/tuntun_core/bootstrap/action_memory.py` and `apps/core/src/tuntun_core/bootstrap/container.py` is serial with Task 2. **New:**
`apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py`,
`tests/integration/storage/test_owner_approval_history.py`.

Add mandatory evidence-writer constructor injection at actual
ActionMutationCoordinator, SqlChildMemoryDecisionService,
MemorySubjectAuthorityRevocationHandler, ChildMemoryConsentRevocationHandler,
ActionAuthoritySubjectRevocationHandler and SqlProfileDataDestroyer; their existing
methods keep current authorization inputs.
Pass that writer into `_close_profile_deletion_inventories` as a keyword in the
existing owned transaction. Container's identity builders precede action_memory
and construct stateless repositories from their exact keys.action_parameters
material; the later action_memory builder constructs its own equivalent repository
for coordinator/child decisions/profile destroyer. No early graph depends on the
later instance. Task3 owns
these exact construction sites and corresponding bounded fixtures, including
`tests/unit/actions/test_coordinator.py`,
`tests/unit/actions/test_external_coordinator.py` and the released
`tests/integration/actions/test_external_execution.py`. No default successful
writer; format0 existing rows continue ordinary mutation/invalidation behavior
without retrospective signing, and their GET remains unavailable.

- [ ] RED actual execution→retained original grant/time; retry with a different
  grant must not replace the first committed evidence. Rollback/cancellation must
  not leave decision evidence or mark an uncommitted operation approved.
- [ ] In `ActionMutationCoordinator.execute_in_uow`, call decision writer only after actual
  original grant consumption/current binding and successful accepted transition
  within the same transaction; local receipt path and external claim path both
  covered. Existing receipt replay path must verify original evidence, not write
  the retry grant as original. Merely issued or revocation-consumed grants do not
  create decisions. Preserve all existing audits and commits.
  Exact external acceptance point is newly created pending claim validation in
  execute_in_uow, before its caller commits prepared external_pending and begins
  post-commit dispatch. Bind claim_id and receipt_id=None with original consumed
  grant/time. Later ambiguous/failure/cancellation/finalization verifies/preserves
  this immutable approval; do not defer first signing to successful finalization.
  Existing external claim resumes and succeeded replay require original format1
  decision. Local first receipt uses receipt_id and claim_id=None. For action
  namespace decision_action_id is that exact proposal_id. Root source rationale:
  .superpowers/sdd/owner-approval-action-event-hooks-root-adjudication.md.
- [ ] Called memory decision/invalidation writers record exact request/version and
  cause. Human reject != execution failure; early subject invalidation != elapsed
  deadline; accepted request remains approved after later workflow failure.
  A direct memory expiry transition at/after its signed deadline writes no human
  decision merely because existing SQL records decided_at/grant. Signed request
  deadline proves expiry; keep reviewed_at=None and preserve existing domain writes.
- [ ] Wire both omitted real invalidation paths: `ChildMemoryConsentRevocationHandler.
  apply_in_uow` in revocation_handlers.py:103–120 and profile-deletion closure in
  data_lifecycle.py:1971–2003. Sign the exact affected pending request set inside
  the same existing transaction, preserving original decisions. Supporting memory
  decision-action closure remains evidence, not a second canonical memory decision.
  Actual subject/consent/profile-deletion tests cover rollback and already-accepted
  evidence preservation. Scalar lifecycle changes without required format1 evidence
  fail the read; do not infer the cause from a bare expired status.
  Carry schema component review M1 explicitly: exercise the actual profile
  soft-closure writer preserving retained sources/request/decision evidence and
  adding closure where appropriate. Parent DELETE cascade tests do not cover it.
- [ ] Add the actual actor-generation hook in
  `ActionAuthoritySubjectRevocationHandler.revoke_in_uow` (auth/local.py:195–219).
  Retain `_revoke_local_auth_authorities`' existing credential/challenge/grant/session
  changes. In the **same run_sync transaction**, also select format1 action sources
  with household_id/subject_id matching the revoked actor, status='pending', and
  subject_authority_generation <= through_generation. Verify each signed request's
  actor and captured actor_authority_generation equal its source; write signed
  ApprovalClosureEvidence(cause='subject_revoked', closed_at=now), referencing that exact
  request commitment. The callback supplies no initiating actor, so closure actor
  is None rather than fabricated from the revoked target. Validate through_generation
  using existing generation bounds; stop discarding it in the handler.
  Do not update action status, change proposal current-generation admission, alter
  consumed-context methods or turn grant consumption into decision evidence.
- [ ] Preserve first closure and any earlier decision: if a subsequent legitimate
  invalidation encounters the same request with existing verified closure, retain
  that first closure rather than overwriting it or failing solely because the new
  cause/time differs. A contradictory same-event replay still fails; no source
  state change or new decision follows from this read-evidence hook.
- [ ] Test actor revocation through the actual handler: a captured generation <=
  threshold yields closed before deadline while its SQL action remains pending;
  actual require_pending_current_in_uow still rejects it on current generation.
  Newer generation, different actor/household, actorless and format0 requests get
  no fabricated closure; malformed signed/source generation fails atomically.
  Rollback leaves both original revocation mutations and evidence uncommitted;
  accepted external decision stays approved despite later actor closure. Repeated
  cascade/closure does not replace first event. Do not invoke fake grant authority.
- [ ] Implement only complete signed format1 history verification. There is no
  currently established complete legacy request proof. Do not build uncalled grant,
  audit or child-subproof adapters that still cannot admit a request. Existing
  `_load_grant` authenticates ActionBinding, not grant ID/assurance/timestamps;
  require_record authenticates child decision subfacts but not original request
  created/deadline; claim-prepared audit likewise lacks those request facts. Keep
  these finite limitations documented/tested as whole-page failures. No speculative
  historical auth/local API or audit encoder is added; its only assigned change
  is the actual actor-authority revocation writer described below.
- [ ] New signed decision payload authenticates original grant/time in the actual
  transaction. Compare present retained prepared/claim/receipt/enrollment support
  to its signed identifiers; contradictory rows fail. Missing independently purged
  support is not reconstructed and does not invent facts: the complete signed
  request/decision is the proof, not scalar grant timestamps. A test mutates
  consumed_at with unchanged binding MAC: never replace signed reviewed_at with
  it, and reject a contradictory retained original-grant row rather than publish
  the changed value. Existing action/child admission remains unchanged. The
  retained direct nonchild API additionally uses the actual consumed-context
  verifier with exact returned-context equality in its existing UoW, as adopted
  in owner-approval-history-next-boundaries.md; synthetic field-only contexts no
  longer qualify. No reconsumption or new freshness/creation-order policy.
- [ ] Bare legacy pending action attestation cannot be verified body-free by
  `ActionProvenance.require_persisted_attestation` (it requires canonical full draft).
  Legacy memory resource ID does not establish hidden expected version. Fail these
  legacy rows whole-page. Generic local receipt alone proves neither a complete
  request nor closed/approved. Add a legacy path only after a complete positive
  request proof is demonstrated and tested, never as an uncalled speculative helper.
- [ ] Missing original review time may be null only after decision proof. Missing
  risk/impact/sensitivity maps unavailable only after mandatory integrity proof.
  Present-but-bad evidence is corruption, not historical absence.

Gate:
```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_history.py tests/integration/storage/test_owner_approval_evidence_producers.py tests/unit/actions/test_executor.py tests/integration/memory/test_child_memory_decisions.py tests/integration/memory/test_child_memory_consent_revocation.py tests/integration/memory/test_child_memory_end_to_end.py -q --tb=short
.venv/bin/pytest tests/unit/actions/test_coordinator.py tests/unit/actions/test_external_coordinator.py tests/integration/actions/test_external_execution.py -q --tb=short
```
Review artifact includes format1 positive proof/tests and exact unsupported
reason. Unrecoverable mandatory legacy facts are a documented availability limit,
not a reason to guess, skip rows, demand a new product policy or claim every old DB
will successfully display. Root reviews concrete exceptions before acceptance.

### Frozen pure history boundary (Task3 output; Task5/6 input)

Read the design's Internal metadata completeness correction and
.superpowers/sdd/owner-approval-history-metadata-correction-brief.md before the
full verifier. Accepted C1 is the bounded original reconstruction baseline; the
next increment adds exact action commitment fields below. Signed memory requests
also carry memory_target_version/raw memory_source_sensitivity, and signed decisions
carry original grant_consumed_at separately from reviewed_at. These are actual
source-backed metadata, not facts inferred from hidden HMACs or optional support.

`owner_approval_history.py` owns the following frozen slots values and functions.
No repository/UoW/callback/AuthContext/clock is accepted by its verifier.

```python
type HistoryScalar = None | bool | int | str | bytes | UUID | datetime
type HistoryFields = tuple[tuple[str, HistoryScalar], ...]
type ApprovalHistoryData = tuple[
    UUID, datetime, tuple[tuple[str, HistoryFields], ...],
]

@dataclass(frozen=True, slots=True)
class ApprovalSourceRow:
    table: Literal["action", "memory", "prepared", "claim", "receipt", "grant",
                   "enrollment", "request_evidence", "event_evidence"]
    fields: HistoryFields

@dataclass(frozen=True, slots=True)
class ApprovalHistorySnapshot:
    household_id: UUID
    observed_at: datetime
    rows: tuple[ApprovalSourceRow, ...]

@dataclass(frozen=True, slots=True)
class ApprovalHistoryVerificationKeys:
    request_decision_material: Task1IdentityKeyMaterial

@dataclass(frozen=True, slots=True)
class VerifiedDecisionFacts:
    key: ApprovalRequestKey
    decision: Literal["approved", "rejected", "closed"]
    reviewed_at: datetime | None
    closed_at: datetime | None  # private signed closure time, never public DTO
    cause: Literal["human", "invalidated", "terminal_unknown"]

@dataclass(frozen=True, slots=True)
class VerifiedApprovalHistory:
    requests: tuple[ApprovalRequestEvidence, ...]
    decisions: tuple[VerifiedDecisionFacts, ...]
```

Exact functions: `approval_history_snapshot_from_data(data: ApprovalHistoryData)
-> ApprovalHistorySnapshot`; `verify_approval_history(snapshot:
ApprovalHistorySnapshot, *, keys: ApprovalHistoryVerificationKeys)
-> VerifiedApprovalHistory`. The reader uses two bounded `run_sync` selection
stages inside the SAME authorized owned UoW: evidence/source selection, pure
authenticated association derivation, then support selection and FULL verification.
Read .superpowers/sdd/owner-approval-history-next-boundaries.md for the exact
ApprovalSupportSelectionData and approval_history_support_selection interfaces.
Zero SQL/await in pure reconstruction/authentication/verification. Keys contain the exact
installed action_parameters material object; no unused audit/binding/child keys or
always-success verifier injections. Unknown signing key fails closed.

Each normalized row has exact closed field names, not arbitrary SQL dictionaries:

The primitive transfer boundary uses exact UUID objects for UUID fields and exact
aware zero-offset datetime objects for time fields, including nullable variants;
strings are only text/enums/key IDs/MACs, not a second UUID/time grammar. This
matches the accepted Overview worker-transfer pattern. Task5's selector must
parse stored UUID/time strings strictly and check canonical round-trip equality
before transfer; Task3's pure reconstruction revalidates exact typed values and
does not coerce strings. No ORM/domain object crosses run_sync. This internal
grammar clarification changes no SQL/public format or history authority.

- action: request_id, version(1), household_id, actor_subject_id,
  actor_authority_generation (SQL subject_authority_generation), resource_type,
  resource_id, resource_scope, session_id, turn_id, idempotency_key, origin,
  action, required_assurance, parameter_commitment_key_id,
  parameter_commitment_hmac (exact32bytes), policy_version, created_at, expires_at, status,
  execution_receipt_id, approval_evidence_format.
- memory: request_id, version, household_id, actor_subject_id, target_subject_id,
  session_id, turn_id, idempotency_key, operation, target_memory_id,
  expected_memory_version, sensitivity, created_at, expires_at, status,
  decided_at, decided_by_subject_id, decision_grant_id, approval_evidence_format.
- prepared: id, proposal_id, grant_id, claim_id, receipt_id, state,
  provider_name (nullable exact string), idempotency_key (exact UUID),
  admin_session_id, created_at, expires_at, executed_at.
- claim: the exact scalar `ActionExecutionClaim` fields; reconstruct that existing
  type outside worker for its six-state timestamp/receipt coherence, not a partial
  duplicated validator. Add no private payload columns.
- receipt: id, proposal_id, household_id, action_name, resource_scope, resource_id,
  idempotency_key, outcome, occurred_at. Grant: id, household_id, subject_id,
  consumed_at. Enrollment: id, household_id, subject_id, auth_receipt_id.
  Receipt crosschecks use actual resource_scope against signed action scope;
  neither ActionReceipt nor its SQL row has resource_type. Do not invent it.
- request_evidence: namespace, request_id, request_version, payload, key_id, mac.
  event_evidence additionally has record_kind=decision|closure. Payload is bounded
  canonical signed metadata bytes, not private body ciphertext.

UUID/int/date/null/enums are parsed against the corresponding source contract;
reject duplicate/missing/extra fields, identities and conflicting rows. Exact
ActionExecutionClaim scalar names come from its existing dataclass, not SQL
aliases inferred as version fields. Limit4096 candidates and4096 support total;
both queries fetch limit+1 to prove bounded completeness. Format0 candidates fail
whole-page with no attempted partial proof. Format1 requires full signed request;
terminal state requires its signed decision/closure except deadline expiration
from the signed undecided deadline. Reconcile all present support rows against
signed IDs; a missing source is never restored from event/evidence alone.

Projection consumes only VerifiedApprovalHistory, never raw snapshot or a partial
legacy subproof. A verified approved/rejected decision survives later closure. Without a decision,
first signed closure strictly before the signed request deadline projects closed;
a first closure at or after that deadline preserves expired. No closure + elapsed
signed deadline also projects expired; otherwise pending. Closure/expiry always
have reviewed_at=None. A memory.expire intention or its scalar decided_at/grant is
not human rejection/approval proof and never overrides an accepted decision.
VerifiedDecisionFacts.closed_at is nonnull only for the chosen signed closure;
approved/rejected have closed_at=None and retain reviewed_at. Add deterministic
just-before/equal/after deadline tests with reviewed_at=None for closed/expired,
plus approved/rejected followed by each closure boundary. No extra public field.
Rejection needs signed memory rejection, never failed execution. This pure layer
never emits the guardian-review presentation hint or asserts current executability.

## Task 4 — stateless tokens and actual memory resolver compatibility

Can author against frozen Task 2 interfaces independently of Task 3; do not import
actively edited tests. **New:** `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_tokens.py`,
`tests/unit/api/test_owner_approval_tokens.py`,
`tests/integration/storage/test_owner_approval_locator_compatibility.py`.
**Modify:** `apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py`
and only its existing mandatory codec construction/injection in
`apps/core/src/tuntun_core/bootstrap/owner_mutations.py`. Task6 owns all later
reader/history-key composition. Task4 defines and actually supplies the injected
`approval_tokens: OwnerApprovalTokenCipher` dependency without an optional fallback;
this keeps the sole real constructor and existing integration gate working.
Source composition does not claim installed composition. Do not edit owner_memory_tokens.py.

Root execution partition: Task4A may overlap Task2C only on the new codec and
self-contained unit module, with --noconftest to avoid the root conftest's import
of changing bootstrap.action_memory. Its exact brief is
.superpowers/sdd/owner-approval-token-task-brief.md. Task4B retains all actual
resolver/storage integration and waits a stable production graph. No Task4
whole-component acceptance from the isolated codec gate.

Frozen token values: `ApprovalHandleTarget(key: ApprovalRequestKey,
target_id: UUID | None, pending_at_issuance: bool, expires_at: datetime)` and
`ApprovalCursorTarget(created_at: datetime, key: ApprovalRequestKey,
expires_at: datetime)` are frozen/slotted/exact. Codec methods are
`seal_request(context: OwnerRequestContext, target: ApprovalHandleTarget) -> str`,
`open_request(context: OwnerRequestContext, token: str, *, now: datetime)
-> ApprovalHandleTarget`, `seal_cursor(context, filters: ApprovalFilter,
target: ApprovalCursorTarget) -> str`, and
`open_cursor(context, filters: ApprovalFilter, token: str, *, now: datetime)
-> ApprovalCursorTarget`. Cursor filter binding excludes its own cursor text and
includes exact nullable state/kind/risk and limit; namespace order action then
memory is fixed ASCII. Epoch-microsecond expiry is unsigned big-endian uint64,
UTC years1970 onward for issuance; future unsupported expiry fails, never wraps.
Use prefix `aprc_r1_` for cursor tokens, the existing opaque-cursor character/size
contract and separate AEAD purpose; no new route/query parameter.

Real resolver critical change: the new branch supplies
`expected_subject_id=target.target_id` to `_load_current` and refuses None before
that call. The metadata helper compares it with its actual proposal subject before
calling `_load_exact_scoped_profile`, `_load_current_active_guardian` or body load.
Legacy callers supply None and keep all old checks. The prefix is not authority;
only successful AEAD/context/state/current admission can resolve the target.

- [ ] RED tamper/context/filter mismatch/length/expiry cases and actual child-memory
  resolver failing a correctly sealed read token before the resolver extension.
- [ ] Implement the fixed codec; canonical versions/times, no floats/bools as ints,
  strict base64, bounded pre-decrypt input, exact payload and unknown-format reject.
  Bind cursor to session and all filters; stale deleted cursor anchor is a keyset
  position, not permission to restore the row. Do not promise repeatable snapshot
  pagination across mutations; each page revalidates current retained evidence.
- [ ] Extend `SqlMemoryApprovalLocatorService.resolve_in_uow` with explicit new
  prefix branch before legacy digest/DB lookup. Authenticate token and require
  memory namespace/pending-at-issuance/exact version. Add keyword
  `expected_subject_id: UUID | None = None` to private `_load_current`; new branch
  supplies authenticated nonnull target, legacy leaves None. Compare expected
  target against admission metadata before profile or private body loading.
  Recheck token expiry and return it as CurrentMemoryApproval.locator_expires_at.
  Keep old DB digest/scope-HMAC path and `_load_current` guardian, CHILD_DURABLE_MEMORY
  consent, child class, current state/version and captured authority unchanged.
  No GET call to `issue`, no locator insertion/cleanup writes from read path.
- [ ] Positive real current guardian token→existing approve/reject preparation;
  old issued handle still resolves; non-guardian owner visibility does not resolve;
  another adult, action namespace, closed/approved/expired, replaced version,
  revoked consent/guardian/session and key change all fail mutation admission.
- [ ] Instrument actual locator storage and assertion counts so zero GET writes
  cannot be accidentally satisfied by stubbing the write-issuing service.

Gate:
```sh
.venv/bin/pytest tests/unit/api/test_owner_approval_tokens.py tests/integration/storage/test_owner_approval_locator_compatibility.py tests/integration/storage/test_child_memory_approval_locator_migration.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/memory/test_child_memory_end_to_end.py -q --tb=short
```
Independent review explicitly reads the actual resolver branch and unchanged
admission, not only the new cipher tests.

## Task 5 — bounded source snapshot and pure decision projection

Depends on Tasks 2/3 frozen evidence and Task 1 DTO contract. **New:**
`apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_snapshots.py`,
`apps/core/src/tuntun_core/api/owner_approval_projection.py`,
`tests/integration/storage/test_owner_approval_snapshots.py`,
`tests/unit/api/test_owner_approval_projection.py`.

Interfaces: `load_approval_evidence_data(tx: UnitOfWorkProtocol,
household_id: UUID, observed_at: datetime) -> ApprovalHistoryData` selects the
candidate/source and evidence rows only. Task3's pure authenticated
`approval_history_support_selection` derives the exact primitive selectors;
`load_approval_support_data(tx: UnitOfWorkProtocol,
selection: ApprovalSupportSelectionData) -> tuple[tuple[str, HistoryFields], ...]`
loads reached support in the SAME owned UoW. Combine with the unchanged first
household/time and enforce cumulative support bounds before full verification.
The adopted exact boundary and query completeness rules are in
.superpowers/sdd/owner-approval-history-next-boundaries.md. The superseded keyless
single-pass load_approval_history_data is not implementable and must not be used.
Task3's `approval_history_snapshot_from_data` and
`verify_approval_history` produce the verified input for
`project_approval_requests(history: VerifiedApprovalHistory, *, now: datetime)
-> tuple[ProjectedApprovalRequest, ...]`.
`ProjectedApprovalRequest` is frozen/slotted with exact fields
`request: ApprovalRequestEvidence`, `state: ApprovalState`,
`reviewed_at: datetime | None`, `summary: str` (only formal display-plan codes).
All public bands/identity/deadline derive from its verified request; no private
body/value is carried through projection. No current eligibility is asserted here.
The synchronous selector accepts the real worker transaction type already used by
owner snapshots. Both selectors use parameterized scalar queries, not action
draft/repository body loaders. Association authentication and full verification run outside worker on returned
primitives, using Task 3's pure verifier. The public reader supplies tokens
after sorting/filtering; pure projection does not mint mutation authority.

- [ ] RED every kind and state, actor/target distinction, idempotent retries,
  decision actions folded by signed exact version, independent delete/export and
  enrollment.cancel preserved. Enrollment workflow status never replaces decision.
- [ ] Cover intended-stage HMAC dedup and actor-generation closure together with
  the exact source states: a pending SQL action can be logically closed by signed
  permanent generation invalidation. Retained accepted decisions outrank closures;
  no decision + first closure at/after deadline stays expired. Expire intention
  does not override these independently verified facts.
- [ ] Scoped selection excludes foreign household rows but rejects contradictory
  cross-household joins on an in-scope request. No active-only filter. Include
  dangling source/evidence joins; no inner join quietly dropping unsupported rows.
- [ ] All metadata parsed exactly; impossible/future time, wrong source ID/version,
  invalid commitments, overflow or unsupported mandatory cohort fails entire read.
  Poison body-load/decrypt methods and SQL trace forbidden body columns.
- [ ] Real-clock chronology: prepared.created_at may precede action proposal time
  because prepare samples before awaiting staging. Validate actual writer ordering,
  not `proposal.created_at <= prepared.created_at`. Decision must precede actual
  request deadline when recorded; retention deadline is not approval validity.
- [ ] Dedup before filtering/limit; several supporting actions for one memory
  version produce one row. Missing mandatory dedup relation fails, not duplicate or
  dropped action. Scan validates malformed candidates even beyond first page100.
- [ ] Cursor boundary equal timestamps/namespaces/UUID/version; limit1 and100;
  unavailable risk explicit filter, known-risk exclusion; no duplicate pages in a
  stable snapshot; new/deleted data between reads is documented current-page behavior.
- [ ] Verify storage/count definitions only from recorded safe facts; absent values
  do not become zero through arithmetic. Summary closed vocabulary keyed by kind,
  operation and verified invalidation/ambiguous closure, without private parameters.

Gate:
```sh
.venv/bin/pytest tests/unit/api/test_owner_approval_projection.py tests/integration/storage/test_owner_approval_snapshots.py tests/integration/storage/test_owner_approval_history.py tests/integration/storage/test_owner_approval_evidence_producers.py -q --tb=short
```
Independent review traces each successful cohort from a called producer or exact
historical proof through dedup and projection, and checks failure is whole-page.

## Task 6 — real owner reader, composition and signed HTTP

Depends on Tasks 1–5 accepted/frozen. **New:**
`apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py`,
`tests/integration/storage/test_owner_approval_views.py`,
`tests/integration/test_owner_approval_http.py`.
**Modify:** `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`, `apps/core/src/tuntun_core/bootstrap/owner_mutations.py`,
`tests/unit/api/test_owner_read_composition.py`,
`tests/integration/storage/test_owner_read_runtime.py`; adjust only bounded existing
approval fixtures in `tests/integration/api/test_owner_app_composition.py` if needed.
No new route/envelope unless concrete existing strict route boundary requires it;
`OwnerReadPorts.approvals(context, ApprovalFilter)->ApprovalListView` stays unchanged.

`SqlOwnerApprovalReader(*, household_id, async_uow_factory, clock, keys, authority,
consents, history_keys: ApprovalHistoryVerificationKeys)` exposes
`async approvals(context, filters)->ApprovalListView`.
Exact production auth service and same factory are composed by existing builder;
history_keys must be bound to the same production key bundle, not a
caller-supplied successful arbitrary snapshot. Builder creates token codec from
the installed key bundle. `build_owner_read_ports` takes mandatory
`approval_history_keys: ApprovalHistoryVerificationKeys`; verify every material
identity against its existing `keys` argument. Task6 updates all exact builder
fixtures and the real `owner_mutations.py` caller; it constructs the locator's
codec directly from keys.action_parameters.root_key/key_id, not private fields of
PrivateCommitmentService. Retain all existing Privacy/Reachy/offline exact guards.

- [ ] RED builder still returns unavailable on real healthy signed request. Use
  actual ProductionContainer, real passkey login/DPoP, private SQLCipher and existing
  source accessors. Do not import a private fixture from a concurrently edited test.
- [ ] Copy original exact OwnerRequestContext/principal/filter scalar representation
  before awaits. Require current real owner in the same rollback-only UoW before
  source selection; current owner/household/session/generations/assessments again
  before rollback. Current applicable consent health comes from real ConsentService,
  not current consent as historical authority. No current status relabels decisions.
- [ ] Only the current reader may replace an underlying memory pending summary
  with `approval.memory.guardian_review`: body-free admission metadata must prove
  exact current child class/subject/version/pending deadline, current owner is its
  actual guardian, applicable current signed CHILD_DURABLE_MEMORY consent and
  captured authority generations/receipt agree. Use existing locator admission
  metadata checks as the reference, never call its private-body loader to mint a
  hint. Unsupported/not-current cases retain an ordinary read-only summary; corrupt
  mandatory evidence fails. Actual resolver still performs full current authority
  and body-integrity checks. Test a stale issued hint denied after consent/guardian/
  version change; it never grants a mutation capability. Guardian hint requires
  step-up=true (existing child passkey floor); other pending action rows report
  actual recorded elevated assurance, not display risk. History and non-actionable
  underlying memory rows do not claim a new actionable step-up route.
- [ ] Recheck original context/filter equality and clock/session/earliest relevant
  request/consent deadline after actual async `__aexit__`; no await before final
  exact public reconstruction. Deadline crossing must fail unavailable, not return
  stale pending. Do not pretend postexit time checks atomically prevent another
  later household write or replace ordinary final route authentication.
- [ ] Compute token expiry at actual reader issuance as min(captured now+5minutes,
  current idle expiry, absolute expiry, and pending request deadline for pending
  handles). Historical handles/cursors omit the historical request deadline.
  The stateless codec receives this precomputed expiry without a clock; prove
  five-minute/deadline clamping here, then recheck publication time after exit.
- [ ] Reader tests prove true stages: initial auth, scalar worker completion,
  second auth, rollback, worker exit, final publication. Gate actual `__aexit__`,
  not an auth method named exit. Queue a contender on the actual factory lock;
  cleanup must release it before publication. Worker/rollback/exit exceptions,
  cancellation and context mutation never produce a success model.
- [ ] Owned async tasks created inside protecting try/finally with nullable handles;
  cancel/join all children. Always call real UoW exit even if the test gate times out;
  preserve primary failure and attach cleanup failures rather than replacing it.
- [ ] Signed HTTP covers all five kinds from actual staging/evidence writers;
  original grant vs issued/retry/revocation; memory folded requests and old/new
  resolver handles; independent enroll cancellation; available/unavailable facts;
  inactive historical owner-visible subject; filters/cursors; corrupt/dangling
  source and 4097 overflow503; no-store, unauthenticated401, ordinary final auth401.
- [ ] Separate reader rollback traces from ordinary nonce/auth commits; assert no
  approval locator/evidence writes from GET. Existing source fixture with unsupported
  legacy integrity must remain truthful503, with concrete reader binding asserted;
  do not forge evidence just to turn an intentionally corrupt fixture into200.
- [ ] Fixture preservation: only approval removed from unavailable inventories;
  preserve every accepted Overview/Privacy and unrelated read assertion. Release
  Core lease and close test factory on all failures. No actual providers/listener.

Gate:
```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_views.py tests/integration/test_owner_approval_http.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/api/test_owner_app_composition.py tests/integration/test_owner_overview_http.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_reachy_access_http.py -q --tb=short
```
Independent review must verify producer→retained evidence→historical verifier→
projection→reader→builder→signed HTTP→actual memory resolver, not disconnected
successful port fixtures. Installed create_owner_app caller remains separate work.

## Task 7 — whole increment acceptance, not deployment

- [ ] Root freezes exact manifest/before-relative changes after each task review.
  Migration/shared files get one owner at a time; Task1's source graph is presently
  frozen for its generators/tests. Tasks2/3 may not edit/import that graph until
  root releases the freeze. Later overlap is authoring-only when transitive imports
  would race; generators/collection require an explicit dependency-hash handshake.
  Task4 may overlap Task3 after shared container handoff; Task5 consumes frozen
  evidence; Task6 runs only when dependencies/test imports are frozen. No concurrent
  shared-file editing or tests against changing imported fixtures.
- [ ] Run the union of every explicit Python gate above once on final bytes;
  deduplicate paths. Run full admin `node ../../node_modules/vitest/vitest.mjs run`
  from apps/admin, the exact TS/eslint commands from the formal display plan, OpenAPI --check and isolated Vite build
  from apps/admin via `node ../../node_modules/vite/bin/vite.js build --config vite.config.ts
  --outDir /private/tmp/owner-approval-build` only after choosing a fresh owned
  directory (do not empty an existing directory). Record external-outDir warning.
- [ ] Run `.venv/bin/ruff check` and `.venv/bin/ruff format --check` with the exact
  final Python manifest; `.venv/bin/mypy --strict` with new production modules and
  modified production modules. Report exact commands, terminal results, warnings,
  hashes, beforecopy preservation and no live owned test handles. Do not claim
  pass from collection, an unfinished session or an earlier byte version.
- [ ] Final independent reviewer checks spec and quality, called evidence,
  legacy admission limits, schema/client lifecycle parity, mutation-authority
  preservation, worker exit fences and retention. Root reads findings, runs fresh
  covering gates, accepts or assigns corrections. No source goal-complete claim
  before this review, and no installed/home/live completion claim afterward.

## Concrete residual evidence limitations and self-review

This plan includes the root's sensitivity-unavailable correction. No remaining
display compatibility needs major approval. Current policy lookup, consumed_at
alone, plain memory resource IDs and generic receipt success remain insufficient
historical proof. Existing code cannot reconstruct missing canonical private draft
bytes without prohibited decryption; such legacy shapes stay whole-page unavailable
unless a complete additional request proof is separately demonstrated and tested; Task3 does not build presently unusable legacy subproofs. This is not repaired by
the new migration and is not a silent subset. Any proposed expansion to admission,
private access or retention must return to root; ordinary codec/mapping/test choices
above do not require a new product decision.

Revision self-check against both independent reviews and root adjudication: actual ActionMutationCoordinator/action_memory/owner_mutations owners are named; memory-subject, consent, profile and actor-generation invalidation writers are included; source ID/version FKs and immutable event slots are realizable; nullable action targets and underlying memory assurance are explicit; no unused legacy subproof implementation remains; current hint and 114-character codec match the formal display design; import-freeze ownership is explicit. Author self-check: every new evidence path has an actual writer and reader task;
both action and memory producers are included; original decision versus retry and
invalidation are separate; actual memory resolver is changed and regression-tested;
all four display absences, closed and nullable review cover DTO/generator/client/UI;
all five kinds and supported history have connected acceptance cases; no body-free
claim is based on calling a private-draft verifier; source fault cannot produce a
successful subset. This is a plan, not proof that the implementation or all legacy
cohorts already work. No source/tests/schema were changed or tests run to draft it.
