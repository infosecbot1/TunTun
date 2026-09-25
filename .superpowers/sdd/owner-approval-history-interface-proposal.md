# Approval history — concrete pure verification boundary

2026-09-21. Technical proposal for root/plan integration only. No source/schema/tests changed. No display-policy reopening.

## Fixed interfaces

Use frozen, slotted dataclasses outside run_sync; all input fields are exact immutable scalar/tuple values. No repository, UoW, callable loader, draft, AuthenticationContext or live clock enters verification.

```python
type Scalar = None | bool | int | str | bytes | UUID | datetime
type Fields = tuple[tuple[str, Scalar | tuple[Scalar, ...]], ...]

@dataclass(frozen=True, slots=True)
class ApprovalSourceRow:
    table: Literal["action", "memory", "prepared", "claim", "receipt", "grant",
                   "enrollment", "child_record", "audit", "request_evidence",
                   "decision_evidence", "closure_evidence"]
    fields: Fields

@dataclass(frozen=True, slots=True)
class ApprovalHistorySnapshot:
    household_id: UUID
    observed_at: datetime
    rows: tuple[ApprovalSourceRow, ...]

@dataclass(frozen=True, slots=True)
class VerifiedDecisionFacts:
    key: ApprovalRequestKey
    decision: Literal["approved", "rejected", "closed"]
    reviewed_at: datetime | None
    cause: Literal["human", "invalidated", "terminal_unknown"]
    proof_kind: Literal["signed_decision_v1", "signed_closure_v1",
                        "child_record_v1", "claim_prepared_audit_v1"]

@dataclass(frozen=True, slots=True)
class VerifiedApprovalHistory:
    requests: tuple[ApprovalRequestEvidence, ...]  # exact request fields verified
    decisions: tuple[VerifiedDecisionFacts, ...]

def approval_history_snapshot_from_data(data: ApprovalHistoryData) -> ApprovalHistorySnapshot: ...
def verify_approval_history(snapshot: ApprovalHistorySnapshot, *,
                            keys: ApprovalHistoryVerificationKeys) -> VerifiedApprovalHistory: ...
```

`ApprovalHistoryData` is `(household_uuid, observed_at, tuple[(table_tag, Fields), ...])`; these are primitive tuples only. `ApprovalRequestKey`/`ApprovalRequestEvidence` are the plan's frozen types, not public DTOs. `ApprovalHistoryVerificationKeys` is a frozen production-constructed bundle of exact key-id/material pairs for request/decision, auth binding, audit chain, audit payload and child authority purposes; no successful-verifier callback injection. Resolve current existing key material by purpose, not by assuming every service uses action_parameters. Unknown key fails.

Each table tag has one exhaustive field-name/type/size schema; reject extra/duplicate/missing names, duplicate source identities and contradictory rows. Enforce ≤4096 request candidates and ≤4096 total support rows, ≤8192 bytes per canonical evidence/audit payload, bounded UUID lists, exact UTC/scalars. Missing overflow sentinel is not a complete snapshot. `verify_approval_history` either returns the complete verified bounded set or raises PermissionError; no partial result or unverifiable-row skip. Private helper proof results cannot go directly to projection. Task 5 projection consumes only VerifiedApprovalHistory.

The async owner reader samples observed_at and gathers all rows using one authorized rollback-only UoW/run_sync callback; reconstruct and verify synchronously outside run_sync while that same UoW remains owned. Verification performs **zero SQL and zero awaits**. Source adapters select everything needed up front; no historical adapter opens a second transaction. Mutation admission continues to use existing current-authority services.

## Exact source material needed

- Action: id/household/subject/subject-authority-generation/session/turn/origin/schema/action/resource-type/resource-id/resource-scope/idempotency/policy-version/required-assurance/status/execution-receipt/created/expires/source-evidence-format. Memory: proposal-id/version/household/subject/actor/session/turn/operation/target-id/expected-memory-version/kind/sensitivity/status/created/expires/decided-at/decider/grant/source-format. No content, reason, titles, labels, encrypted draft or ciphertext length.
- New evidence: exact canonical scalar payload + format/key-id/MAC and exact source key; separate first-decision and invalidation payloads. No mutable last-decision replacement. Join source metadata back to its signed payload; format-1 absent/bad evidence fails.
- Prepared: proposal/grant/claim/receipt/state/session metadata. Claim: exact scalar ActionExecutionClaim fields. Receipt: id/proposal/action/resource/idempotency/outcome/occurred metadata needed for cross-checks; no private result body. Enrollment: id/household/subject/auth_receipt_id and retained initiating-link metadata. These rows alone are correlations, not authenticated original decision timestamps.
- Grant: `_load_grant` selected binding_json, binding MAC/key-id, id/household/subject/assurance/source/authority-generation/issued/expires/consumed (`auth/local.py:1515–1539`). Parse exact ActionBinding from bounded JSON without draft loading. Binding MAC authenticates canonical binding only (`:1497–1513`), not grant ID, assurance or timestamps. Retain that distinction in code.
- Child record authority: all persisted primitive fields in `0020_child_memory_record_auth.py:130–168`, including opaque nested commitments and bounded source receipt IDs. Reconstruct AuthenticatedChildMemoryRecordAuthority solely for `MemoryChildAuthorityCommitments.require_record`; never project private provenance/commitments, call require_final_claim, or load memory content.
- Claim-prepared audit: bounded audit_receipts rows with id/ordinal/previous-public-hash/public-hash/key-id/HMAC/canonical-body-json/occurred_at. Parse exact AuditDraft, require canonical bytes, recompute `compute_chain_values(previous, draft, key_id, key)` and constant-time compare hashes/MAC. This authenticates one retained event, not global completeness or an entire contiguous audit segment. Select exact action/correlation/reason/outcome for the original claim, never earliest/latest arbitrary matching grant.

## Finite proof/admission decisions

**New format-1 request:** require its signed exact request payload, coherent source key/version/metadata, and signed first-decision or closure evidence when terminal. Signed accepted time is authoritative. An elapsed still-undecided request projects expired from its signed deadline. An already approved request remains approved despite later workflow/source invalidation. Reject conflicting first decisions. Separate closure evidence never overwrites a decision.

**Legacy child approved memory:** `child_authority.py:143–165` is a real pure body-free verifier over the signed record authority; it proves exact memory request/version, guardian, decision action/grant and approved_at. It does **not** authenticate original request created_at/expires_at or the private proposal itself: proposal verification at `:175–211` requires full draft/context. Return those approved subfacts only internally. Full row admission still needs independent authenticated mandatory request fields; if none is retained, fail the page, not a synthetic request reconstructed from its workflow/result. Risk/storage may be genuine absence; decision-policy version is not original request risk.

**Legacy external original acceptance:** add a pure scalar claim-audit payload encoder matching `services/actions/claim_audit.py:245–280`; the existing mapper has only write APIs and requires StagedActionProposal/ValidatedActionProposal, so do not call it or manufacture a fake draft/AuthContext. For the retained `prepared` event, reconstruct its defined historical pending claim/proposal state (receipt/sent/finished null) and all exact committed scalar fields, including original grant/consumed_at, assurance/source and binding. Verify its private payload commitment with the actual audit-payload material as well as the audit row MAC. A valid match authenticates those original acceptance facts even if the claim later settles. Missing required reconstructible fields, unknown keys or mismatch fail; no brute-force timestamp/grant search. This payload does not sign original request creation/deadline, so it is a decision anchor, not automatically a complete legacy request certificate.

**Legacy prepared local/enrollment/plain memory terminal/generic local receipt:** scalar exact links plus binding-MAC success do not authenticate the decision timestamp or every request field. This bounded proposal admits no such cohort solely from those rows. Use separately complete signed evidence if actually retained and supported by one of the explicit proof paths above; otherwise whole-page unavailable. A successful receipt does not imply approved, nor does a bare expired status establish authenticated invalidation. Closed still requires positive terminal proof plus mandatory request proof.

`reviewed_at=None` is allowed only for an otherwise independently proved decision with genuinely absent time; it is not a fallback for a failed signature. The two supported legacy cryptographic anchors above already authenticate their decision time when verified, so neither needs a fabricated null workaround. All legacy requests lacking complete mandatory request proof remain unavailable; this is an explicit evidence limit, not a new visibility filter. Do not claim complete historical success from partial anchors. Producer-v1 supplies the missing proof prospectively, never by signing today's interpretation of old rows.

## Actual retention boundary

`SqlProfileDataDestroyer._destroy_with_subject_revocation_cascade` at data_lifecycle.py:2775–2857 calls `_close_profile_deletion_inventories` inside its owned UoW; that helper at :1971–2003 **updates** action/memory requests to expired, not physical deletion. Add signed invalidation at that actual transaction, and preserve previously accepted decisions. Cascades do not run on these status updates.

`RetentionPlanner.plan` (`services/data_lifecycle/retention.py:88–137`) emits DeleteExpiredRecord commands only. Exact symbol searches for RetentionPlanner construction, DeleteExpiredRecord and record_deletions in production core found no consumer/purge executor. Therefore name no fictitious “real proposal purge” gate. Test existing real profile closure separately, and test FK deletion/cascade compatibility using explicit private fixture parent deletes; label the latter a schema test, not deployed retention execution. Do not implement a new purge subsystem in this read increment or extend retained data. Existing child authority FKs can already constrain physical source deletion; new evidence must introduce no additional restrictive support FK. Actual future source deletion must remove its evidence via cascade, and absent source requests are never reconstructed from surviving audit/authority rows.

Root can integrate this exact pure boundary now. Remaining unsupported legacy admission is finite and explicit; discovering a genuinely additional complete retained proof would require a narrow positive proof/test before adding that cohort, not a guessed fallback or new product policy.
