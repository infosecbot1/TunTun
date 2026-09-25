# Approval evidence pure component — Task2A implementation authority

Root has fully read/self-reviewed and promoted docs/superpowers/plans/2026-09-21-owner-approval-read.md.
Read this entire brief first; it extracts the exact pure-component requirements.
This is an internal Task2 gate, NOT acceptance of called producers or the endpoint.

## Exact ownership and boundaries

Create ONLY:
- apps/core/src/tuntun_core/services/actions/approval_evidence.py
- tests/unit/actions/test_approval_evidence.py

Both paths are absent at authorization. You may write this task's report and
bounded evidence artifacts under .superpowers/sdd/. apply_patch for all edits;
normal formatting is allowed. No existing source/test/init, schema, repository,
staging, validator, composition or API DTO edits. Do not import validator/API DTOs
or an actively edited test module. No Git writes, install/download/network,
listener/browser/provider/native/realDB/credentials/Keychain/VPN/Reachy/process scans.
Workdir: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

All existing modules remain frozen during this task and Task1's root gates/review.
Your two new files are not imported by the existing production graph. Keep them
isolated until root hands off Task2B. Use existing venv/dependencies and synthetic
key material only. Ask root for actual interface ambiguity or ownership conflict;
ordinary local implementation choices are delegated.

## Scope

Implement frozen/slotted exact scalar types, canonical sealed envelope signing and
opening, pure ActionRule digest, full-memory-draft commitment helper and their
behavioral unit tests. No request/decision storage or projection. No uncalled
legacy verification adapter. Existing PrivateCommitmentService is the real keyed
primitive; never access its private root or supply an always-success verifier.

Existing source interfaces verified by root:
- tuntun_contracts.actions.ValidatedActionProposal and .ActionBinding.
- tuntun_contracts.policy.AssuranceLevel.
- tuntun_contracts.memory.MemoryProposalDraft.
- tuntun_contracts.base.canonical_mapping_bytes.
- tuntun_core.services.policy.action_registry.ActionRule.
- tuntun_core.services.identity.runtime.PrivateCommitmentService and Task1IdentityKeyMaterial.
- tuntun_core.services.storage_time.utc_storage.

Use explicit internal Literal aliases below, not public enum changes.
ValidatedApprovalFacts stores the actual immutable rule and validated result plus
matching rule digest. The validated required assurance can include a stronger
existing floor than rule.assurance; do not introduce a weaker/different policy
check. Actual validation and source mappings remain Task2B.

Constructors reject bool-as-int, nonexact scalar/model types, unknown literals,
invalid canonical commitments, non-UTC times, malformed bounded strings, invalid
namespace/link/generation combinations, contradictory descriptive absences and
request created>=expires. Exact cross-event owning-request identity/household/
chronology checks require the signed request and are Task2B storage/Task3 history
checks; these standalone event types do not invent request fields or a DB lookup.
Use actual frozen contract bounds for identifiers; version/count maximum2**53-1.
Memory request actor/target and fixed absence/link invariants follow below;
action actor generation is positive iff actor exists. No policy risk guessed from
assurance or sensitivity.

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

Action evidence actor is validated.binding.subject_id (nullable under actual ActionBinding); actor_authority_generation is candidate.subject_authority_generation captured by the actual staging writer. Require its exact positive integer when an action actor exists, and None when no actor exists; do not resample current generation later. Underlying memory evidence uses actor_authority_generation=None because it has no action binding generation. Resource fields are exactly the validated draft/binding, and target_subject_id only a validated closed-draft subject field where applicable; no actor fallback. A finite adapter per exact draft class supplies the latter. Token action target remains resource_id, not target_subject_id. Memory evidence actor/target come from exact ProposalContext.actor_subject_id/draft.subject_id; resource_id is the optional draft.target_memory_id, resource_type='memory', resource_scope=None. Memory self-key identifies the proposed request even when create has no existing resource. Existing stage requires actor==subject; record that verified value, not a new assumption.

Action required_assurance is the actual validated value. **Underlying memory staging has no action assurance result:** set required_assurance=None, parameter_commitment=None, origin=None and original policy fields=None; do not invent a domain-assurance string. Record its actual sensitivity mapping and direct_target_count=1; storage/risk unavailable where unrecorded. Its action code is memory.create/replace/delete. Exact memory links follow the closed rules below, including expire references and a non-causal memory.propose intended-stage commitment. No new provider or execution path is introduced. Other action counts/sensitivity stay unavailable unless their closed producer mapping has demonstrated safe facts.

## Canonical encoding and signing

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



## TDD and verification

Write tests first; use a minimal importable callable seam raising NotImplementedError
if needed to observe behavioral RED for a new module rather than collection errors.
Then implement real behavior and remove every stub. No implementation before the
relevant failing assertion. Test actual cryptography/canonical payload bytes.

Required positive/negative cases:
- Roundtrip each record kind; deterministic seal; frozen shapes; exact nulls/fields.
- UUID zero allowed; version/count bounds, booleans, awareness/UTC and chronology.
- Action actor generation vs actor absence; underlying memory no action generation.
- All three memory-link shapes: reference including expire, intended_stage/full
  draft commitment, actual memory full commitment; independent actions no links.
- Real full-draft HMAC changes with content/reason/deadline/session/subject; no
  private draft or length retained in the public evidence payload.
- Wrong keys/IDs/algorithm/purpose, altered payload/MAC, missing/extra/duplicate
  fields, noncanonical JSON/time/UUID/base64, oversized payload >8192 all reject.
- ActionRule digest independent of frozenset iteration and changes for every
  signed rule field; exact policy facts, no new registry read.
- All seal/open purposes are distinct. No secret-bearing exception messages.
- No source acceptance claim from a unit-only gate.

Run:
```sh
.venv/bin/pytest tests/unit/actions/test_approval_evidence.py -q --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/services/actions/approval_evidence.py tests/unit/actions/test_approval_evidence.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/actions/approval_evidence.py tests/unit/actions/test_approval_evidence.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/services/actions/approval_evidence.py
```

Report to .superpowers/sdd/owner-approval-evidence-pure-task-report.md:
exact RED/GREEN/final commands/results/warnings, paths/hashes, no remaining stubs,
self-review/concerns, all terminal handles. No outside-manifest changes.
Return DONE/DONE_WITH_CONCERNS/NEEDS_CONTEXT/BLOCKED and short test/report summary.
Root independently reviews spec+quality and runs fresh covering verification.

