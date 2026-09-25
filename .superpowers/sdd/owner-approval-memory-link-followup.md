# Memory request links — narrow correction

2026-09-21. Design only. No source/tests/schema/provider changes or GET body loading.

## Decision

Include **memory.expire** in exact authenticated request references. For **memory.propose**, retain an authenticated **intended-stage** reference at real action staging, but require a matching writer-produced immutable-draft commitment before collapsing it with an independently authenticated underlying request. Existence plus the same ID/version is insufficient to establish exact immutable draft equality. No new execution provider is needed or authorized.

## Primary source facts

- `contracts/actions.py:185–309` (under packages/contracts/src/tuntun_contracts): approve/edit_approve/reject **and expire** require proposal_id_ref and expected_version; the final check requires resource_id equal that typed reference. Expire is an administrative closure intention, not human rejection and not evidence that expiry happened.
- The same validator requires memory.propose to carry exact typed MemoryProposalDraft with matching subject_id and resource_id equal its nested proposal_id. It does **not** establish that the nested request exists or that another independently staged request with the same ID has identical private content/context.
- `contracts/memory.py:107–158` defines the complete nested draft, including household/session/turn/idempotency, operation/target/version, content/audience/sensitivity, reason/claim commitment/source receipt IDs and deadline. There is no proposal_version field: the actual memory source currently inserts version1.
- `services/actions/proposals.py:311–365` validates the action and stages it while the legitimate writer has the complete draft. `adapters/sqlcipher/local_memory.py:139–155,206–275` separately stages the memory request; it enforces exact draft/context equality on retry, inserts version1, and returns expired **without inserting** when already elapsed. It has no initiating action ID.
- `services/actions/providers/memory.py:24–65` implements only approve/edit_approve/reject; neither expire nor propose is thereby an executed provider path. Registry/draft validity is not execution evidence.

## Small exact evidence amendment

Retain `memory_request: ApprovalRequestKey | None`; add:

```python
memory_link_kind: Literal["reference", "intended_stage"] | None
memory_draft_commitment: CommitmentValue | None
```

All three fields are part of the signed request-evidence payload. Closed invariants:

1. Action approve/edit_approve/reject/**expire**: memory_request=('memory', proposal_id_ref, expected_version), memory_link_kind='reference', memory_draft_commitment=None. Keep exact draft.subject_id as target_subject_id; retain resource equality. These are evidence/intentions attached to that exact underlying version, not an extra human decision row. Their recorded execution/decision evidence determines outcome; the action name alone does not.
2. Action memory.propose: memory_request=('memory', nested.proposal_id,1), memory_link_kind='intended_stage', memory_draft_commitment=the canonical nested-draft HMAC below. Record exact nested household/subject through the signed relation and check household against the action's installed scope; a mismatch fails approval projection, not an inferred cross-household join. Do not label the link “created by” or “success.”
3. Actual underlying memory request: memory_request=None, memory_link_kind=None, memory_draft_commitment=the **same algorithm** over the exact draft inserted by LocalMemoryProposalService. Its own key is the actual request/version. A return without insertion produces no request evidence or commitment row.
4. Other actions: all three null. Independent memory.delete/export against a record stay separate action requests. No prefix-based collapse.

Use existing PrivateCommitmentService over the installed action_parameters material with purpose `owner.approval.memory-draft.identity.v1`. Bytes are canonical_mapping_bytes of `{format:1, proposal_version:1, draft: draft.model_dump(mode='json')}` from an exact validated MemoryProposalDraft. Capture at the two existing legitimate staging writers; never persist these bytes, their length, or the private draft in approval evidence. Persist only bounded CommitmentValue. HMAC rather than bare content hash avoids a public/offline guessing fingerprint; never expose this commitment in DTOs. Outer signed evidence authenticates its producer provenance. Constant-time compare complete canonical commitment algorithm/key/value, with unknown keys failing closed.

This is an additional immutable identity commitment because the current claim_commitment does not promise full-draft equality and action parameter commitment uses a different action-level payload/purpose. Reusing either as if equal would invent cryptographic coverage. Existing child proposal authority commits draft+context+authority (`services/memory/child_authority.py:175–192`), not the same payload either. Do not recompute any of them by decrypting/loading a body during GET.

## Read/dedup rules

- Verify both complete signed request envelopes and exact namespace/ID/version/household/target, then compare intended-stage versus underlying draft commitments. Match permits one underlying logical request row and folds the staging action as supporting evidence. Multiple exact intended references still produce one row. This proves equal intended material plus actual independent staging, **not causal execution by that action**; do not borrow its authorization/decision outcome for the memory request.
- If the intended underlying request is absent, do not fabricate it. Retain the otherwise valid action request as its own staged intention under its actual state; no guardian-review hint or new execution capability. Once a verified matching underlying request exists, collapse by the authenticated link. An unsupported executed staging claim is unavailable unless actual retained evidence establishes it; this increment supplies no such provider.
- If an underlying same-key request exists but either required envelope/identity commitment is missing, invalid or different, fail the whole page; do not silently skip, duplicate, downgrade or assume equality from time/subject. A deleted/purged underlying row is not reconstructed from an intention or commitment. Existing source retention remains authoritative.
- A reference action whose required underlying identity/version cannot be verified follows the existing fail-closed dedup rule. No legacy unsigned backfill is introduced. An expire reference does not override independently signed accepted decision or mean that a deadline elapsed.

## Focused implementation acceptance inputs

Actual action staging must sign expire's exact reference; malformed resource/ref/version fails. Stage memory.propose and the exact underlying draft independently through their real writers: matching signed commitments collapse without GET body access. Same ID/version but changed content, reason, deadline, session or target must not collapse. An elapsed memory stage returning expired with no row creates no underlying request. Test intended-only action, duplicate intended references, absent/foreign/malformed underlying evidence and retained accepted request versus later expiry intention. These are producer→read evidence tests, not a new memory.propose/expire execution test.

This supersedes the request-interface proposal's too-narrow approve/edit_approve/reject-only reference list. Also retain the plan author's fixture correction: `_proposal_authority_service` returns claim authority, not the proposal service; positive staging recipes use the actual proposal service from `_build_environment` with synthetic ports and no dispatch.
