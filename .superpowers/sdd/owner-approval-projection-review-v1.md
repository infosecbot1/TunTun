# Task5B Owner Approval Projection — Independent Review v1

## Review basis

Read in full:

- `.superpowers/sdd/owner-approval-projection-task-brief.md`
- `.superpowers/sdd/owner-approval-projection-task-report.md`
- `apps/core/src/tuntun_core/api/owner_approval_projection.py`
- `tests/unit/api/test_owner_approval_projection.py`

I also traced the frozen `ApprovalRequestEvidence`, `VerifiedApprovalHistory`, producer action-kind mapping, and C2 relationship checks needed to evaluate the named risks. At review time the frozen hashes matched:

```text
f2d88e971f2368ddf87e54bafdd414dffbdc6fb6f9404ecbc46074572acc0e9a  apps/core/src/tuntun_core/api/owner_approval_projection.py
12a125deac440e6eb232bada34573f4c790bc6f0b654643d7059eef527644d79  tests/unit/api/test_owner_approval_projection.py
```

This was source-only review. I did not import or execute the graph, tests, or SQL.

## Verdict

**Spec Compliance: Needs fixes.**

**Task Quality: Needs fixes.**

The lifecycle, ordering, finite copy, and ordinary fold implementation are otherwise coherent, but the adopted full-draft commitment rule is not fully enforced and two required regression claims lack faithful witnesses.

## Findings

### I1 — Intended-stage full-draft equality is neither constant-time nor bound to the known evidence key

`owner_approval_projection.py:110-112` compares two `CommitmentValue` dataclasses with ordinary `==`. That compares algorithm/key/value content, but the MAC string comparison is not constant-time. More importantly, this layer has no key material and therefore cannot enforce the formal requirement that the commitment use the exact known key. A bypassed/mutated `VerifiedApprovalHistory` can give both the intention and underlying request the same well-shaped commitment under an unknown key and pass this fold.

The dependency boundary has the same substantive hole: `owner_approval_history.py:697-720` uses the same dataclass equality after authenticating the outer request envelopes. Outer authentication proves that the unknown inner commitment was signed into each request; it does not prove that the inner commitment was produced by `commit_memory_draft` with the configured key/purpose. This is a real authenticated synthetic input, not merely an unauthenticated forged container.

The formal contract at `.superpowers/sdd/owner-approval-read-plan-draft.md:257-266` requires complete algorithm/key/value comparison, constant-time MAC comparison, and the exact known key. The projection brief also requires the exact full-draft relationship and whole-input rejection.

Required corrective scope after the active SQL gate is clear:

1. Add an exact purpose/key-aware comparison boundary owned by the frozen pure evidence service (or an equivalently narrow helper using its configured commitment service), comparing the digest with `hmac.compare_digest`.
2. Use it in C2 relationship verification, where `ApprovalHistoryVerificationKeys` is actually available, so an unknown-key pair is rejected before `VerifiedApprovalHistory` is returned.
3. Replace the projection's ordinary digest equality with a constant-time complete comparison for its mandatory bypass/mutation revalidation. The projection must not gain raw keys or recompute a private draft; known-key authentication remains C2's responsibility under the adopted interface.
4. Add paired authenticated-history regressions for matching unknown-key commitments and mismatched algorithm/key/value, plus a projection-level witness that the constant-time comparison boundary is used. Do not reopen SQL selection or private-body loading.

This is Important rather than Critical because accepted production producers currently create both commitments with the configured service and the outer envelopes are authenticated; the defect is nevertheless a direct miss of a mandatory integrity rule and admits a formally invalid authenticated history.

### I2 — The multi-support regression never exercises an approved or elapsed supporting action

`test_owner_approval_projection.py:301-311` creates four supporting actions but gives none a decision and observes all at `NOW`, before their deadline. It proves only that several **pending** support actions fold into one pending underlying row. It does not establish the report's and brief's stronger invariant that an independently approved support action or an elapsed/expired support action cannot invent or override the underlying memory request's own verified state.

The implementation at `owner_approval_projection.py:95-145` appears to have the intended behavior because all facts are validated before folding and the emitted state is selected only from the underlying request's fact. That source inspection is not a substitute for the specifically required valid-history witness: C2 might reject a supposedly valid decided/elapsed support shape before projection, or a later projection change could accidentally borrow the support state.

Add real-signer/C2 positive cases in which:

- an accepted `memory.approve`/`memory.edit_approve`/`memory.reject` support action coexists with a different valid underlying memory lifecycle fact, and the underlying fact wins; and
- an undecided support action is observed exactly at/after its deadline while the underlying has its own valid state, and expiry of the support remains folded without changing that state.

These must cross the existing `_verified` authentication/C2 path rather than manufacture `VerifiedDecisionFacts` directly.

### M1 — The duplicated finite action partition has no exhaustive parity witness

The source's `_SENSITIVE_ACTIONS` and `_ACTION_COPY` tables (`owner_approval_projection.py:20-60`) match the current producer mapping in `services/actions/proposals.py:43-96` by inspection. However, `test_all_action_kinds_keep_signed_metadata_and_finite_copy` covers only `timer.create` from the large `sensitive_change` cohort and the handful of specially copied actions (`test_owner_approval_projection.py:222-241`). The negative unknown-action case proves closure, but nothing fails if a current producer action is accidentally omitted from or misclassified by the duplicated projection table.

Add an exhaustive parity regression over the current producer action cohort, asserting every producer-supported action maps to exactly one expected projection partition and that no extra projection action exists. This is Minor because the present sets do match and current behavior is correct; the gap is regression fidelity at a deliberately duplicated closed vocabulary.

## Confirmed behavior

- Exact input containers, request/fact identities, duplicate/dangling facts, household consistency, and all facts before folding are validated at `owner_approval_projection.py:75-112`; malformed folded rows therefore cannot yield a successful prefix.
- Human decisions retain the original nullable `reviewed_at` and outrank elapsed deadlines. Closed facts require a known exact UTC `closed_at`; strict-before-deadline closes, while equality/after remains expired (`owner_approval_projection.py:125-145`, `160-173`). This matches the root clarification for `terminal_unknown` and the boundary tests at `test_owner_approval_projection.py:262-298` and `436-452`.
- Reference actions require the exact underlying key/version through dictionary lookup and then exact household, resource, and target agreement. `memory.propose` remains independent only when the underlying is absent; if present, it is folded only after the commitment relationship check (`owner_approval_projection.py:95-112`). Independent record delete/export and identity enroll/cancel are not prefix-folded (`test_owner_approval_projection.py:314-335`).
- Result ordering is deterministic over creation time, ASCII namespace, UUID bytes, and version, and projection applies no page cap (`owner_approval_projection.py:113-146`; `test_owner_approval_projection.py:338-351`, `525-533`).
- Closed summary codes, underlying memory operation codes, special identity/budget/provider codes, and the current sensitive-action fallback form a finite partition; unsupported or mismatched kind/action pairs fail rather than receiving success copy (`owner_approval_projection.py:176-188`). No guardian hint or private text is constructed.
- Ordinary positive fixtures use the real signer and actual C2 verifier (`test_owner_approval_projection.py:98-208`). The report correctly limits these to authenticated synthetic metadata and does not claim producer/executor integration.

## Cannot verify / task boundary

- Root's fresh verification gate was intentionally separate and not available as evidence for this source-only review; author evidence reports 555 pure tests plus statics passing.
- This component does not prove SQL selection, writer placement, endpoint authorization, DTO/token assembly, filtering, pagination, or current mutation eligibility. None is required for Task5B.
