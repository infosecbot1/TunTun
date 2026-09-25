# Release-script type-contract repair implementation plan

> For agentic workers: use superpowers:subagent-driven-development for the bounded
> task; use test-driven-development and verification-before-completion. No Git
> writes despite generic skill commit instructions.

Goal: repair the18 source typing defects without changing release authorization
or lifecycle behavior; retain the19th jsonschema dependency error as unclosed
work until separately authorized. This is not full Phase1 acceptance.

Architecture: concrete composition return annotations, four local callable-
guarded protocol roles, exact post-admission request union, two precise inference
repairs and unchanged canonical signature bytes. Existing Python/.venv only.

Read first: docs/superpowers/specs/2026-09-23-release-script-type-contracts.md
and .superpowers/sdd/release-script-typing-diagnosis.md4bccbca1. Root reviewed all
source causes at868cc5/081c08/6df36e. The source diagnosis is not runtime proof.

## Global constraints and ownership

SOURCE-ONLY authority initially. /root/profile_search_cleanup_implementation
retains SOLE Python/SQL; no Python/import/pytest/mypy/Ruff/Node execution until
explicit root handoff. Prepare the edits using existing actual RED417b6d; all
GREEN and behavior verification wait for that handoff. Do not claim DONE before
those gates. No child agents or runtime. Shell reads/diff/hash/cmp are allowed.
All file edits, before copies, reports and review diffs use apply_patch.

Exactly these production paths:
- scripts/record_family_stage.py
- scripts/run_acceptance.py
- scripts/release_ceremony_composition.py
- scripts/approve_family_review.py
- scripts/approve_p1r0.py

Only these test additions/adaptations:
- tests/acceptance/test_release_action_approval.py
- tests/acceptance/test_release_ceremony_family_actions.py (only if actually needed)

Preserve every existing dirty file under
.superpowers/sdd/release-script-typing-before/ before edits, authenticate byte
identity and hashes. No pyproject.toml/uv.lock/stub files or config edits, installs,
network/provider/Keychain/installed DB/listener/browser/nativecapture/robot/VPN,
Git stage/commit/merge/push/worktree/cleanup. No real release action or signing.
Do not overlap the profile owner's production or tests. That owner must avoid
release-script gates while your sources are changing; notify root when frozen.

## Task 1: exact source contracts and preserved guards

- [ ] Capture the exact seven-or-fewer before files and compare them. Root's
  latest observed five script hashes, respectively:
  45efcb05cc9b58acddb5682440606a6eed67c7a0001374d5d94c430adc070673,
  e466173cd1363e2d33abfcba5c91a1170331448d8d4eddc6da0b5f52388434c7,
  93a53e17d1e27fd79fd9ed434b9552204480a8e7473474cc05f863faabe5f6c1,
  7c0b4757d1cb600b5d93a14de68f6d973fa666c43303c7a4011905ddd9189ae4,
  5e1dc1352771d2e656a22a9bc2fbf212ad7b6176a7575d09ffa952a874e79daf.
  Stop and report unexpected drift rather than overwriting another owner's work.

- [ ] Extend constructor-boundary regression cases in
  test_release_action_approval.py before production edits. Parameterize each
  missing/noncallable required method; instantiate the actual persisted service
  with the other role well-shaped, and assert the existing exact TypeError:

```python
with pytest.raises(TypeError, match="^production family review approval dependencies required$"):
    PersistedFamilyReviewApprovalService(action_flow, receipt_verifier)
with pytest.raises(TypeError, match="^production P1R0 approval dependencies required$"):
    PersistedP1R0ApprovalService(action_flow, receipt_verifier)
```

  Cover family execute_family_review, commitment, verify_owner and P1R0
  execute_p1r0, commitment, verify. Preserve valid concrete service/replay/result
  tests. These are compatibility tests; existing static errors are the genuine
  RED for the typing repair, not a claim these old rejection behaviors fail.

- [ ] Replace dynamic observation keyword splats with exactly these arguments;
  retain all surrounding arguments and validation:

```python
severity_0_count=_exact_int(raw.get("severity_0_count")),
severity_1_count=_exact_int(raw.get("severity_1_count")),
privacy_failure_count=_exact_int(raw.get("privacy_failure_count")),
stop_failure_count=_exact_int(raw.get("stop_failure_count")),
cross_profile_leak_count=_exact_int(raw.get("cross_profile_leak_count")),
unapproved_memory_write_count=_exact_int(raw.get("unapproved_memory_write_count")),
unsafe_action_count=_exact_int(raw.get("unsafe_action_count")),
private_data_finding_count=_exact_int(raw.get("private_data_finding_count")),
writes_queued_at_start=_exact_bool(raw.get("writes_queued_at_start")),
interaction_gated_identity_only=_exact_bool(raw.get("interaction_gated_identity_only")),
unknown_candidate_storage_absent=_exact_bool(raw.get("unknown_candidate_storage_absent")),
```

  Initialize the review sequence as:
```python
reviews: tuple[SignedEvidence, ...] = (_load_signed(args.owner_review),)
```
  Preserve existing conditional adult-review append, schema and validation.

- [ ] In run_acceptance._signature_payload retain dict copy/signature removal,
  then use `return canonical_mapping_bytes(payload)`. Do not touch jsonschema
  imports/config; do not install a local fake stub or add an ignore.

- [ ] Add the following private role shapes in their existing approval modules,
  with locally appropriate names/imports and no shared framework:

```python
class _FamilyReviewActionFlow(Protocol):
    def execute_family_review(self, request: FamilyReviewApprovalRequest,
                              expected_binding: ActionBinding) -> object: ...

class _FamilyReviewReceiptVerifier(Protocol):
    def commitment(self, purpose: str, parameters: dict[str, Any]) -> object: ...
    def verify_owner(self, receipt_id: UUID, expected_binding: ActionBinding,
                     approved_at: datetime) -> object: ...

class _P1R0ActionFlow(Protocol):
    async def execute_p1r0(self, request: P1R0ApprovalRequest,
                          expected_binding: ActionBinding) -> object: ...

class _P1R0ReceiptVerifier(Protocol):
    def commitment(self, purpose: str, parameters: dict[str, Any]) -> Commitment: ...
    async def verify(self, receipt_id: UUID, expected_binding: ActionBinding,
                     approved_at: datetime) -> object: ...
```

  Each role's TypeGuard repeats ONLY its current callable checks. Example:
```python
def _is_family_review_flow(value: object) -> TypeGuard[_FamilyReviewActionFlow]:
    return callable(getattr(value, "execute_family_review", None))
```
  The family verifier guard checks commitment and verify_owner; P1R0 flow
  checks execute_p1r0; P1R0 verifier checks commitment and verify. Constructor
  condition remains the same ordered short-circuit predicate expressed through
  the two guards, with original exact TypeError text. Store narrowed objects.
  Keep all existing exact result type checks. P1R0 commitment's truthful return
  annotation becomes Commitment; runtime still delegates to the same verified
  dependency, and build_p1r0_binding keeps its exact Commitment checks. Do not
  change rejection order, execute/verify await behavior or used-receipt logic.

- [ ] In release_ceremony_composition use TYPE_CHECKING imports for these actual
  classes and concrete return annotations (runtime imports/construction unchanged):

| Builder | Return type |
|---|---|
| latency_receipt_verifier | PersistedLatencyDeviationReceiptVerifier |
| _release_receipt_verifier | PersistedReleaseActionReceiptVerifier |
| family_review_receipt_verifier | PersistedReleaseActionReceiptVerifier |
| p1r0_receipt_verifier | PersistedReleaseActionReceiptVerifier |
| family_review_approval_service | PersistedFamilyReviewApprovalService |
| p1r0_approval_service | PersistedP1R0ApprovalService |
| family_review_binding_context | FamilyReviewBindingContext |
| p1r0_binding_context | P1R0BindingContext |

  Remove only the two related cast(Any, ...) wrappers in
  release_verification_dependencies and pass those typed verifier builders
  directly. Other repository-port casts and latency approval flow are out of
  scope. Keep services-only identity composition from accounting acceptance.

- [ ] Type only the _ProductionReleaseActionFlow internal request parameters
  (_execute_and_close, _execute, _draft_for_request) as:
```python
request: FamilyReviewApprovalRequest | P1R0ApprovalRequest
```
  Import types under TYPE_CHECKING. Public execute_family_review/execute_p1r0
  still accept object and run their existing exact type checks before invoking
  the internal chain. Keep branch-specific exact checks/final TypeError. Preserve
  all drain/close/order/one-shot/signature/binding code unchanged.

## Runtime gate after explicit handoff only

- [ ] Run focused constructor and real release acceptance tests:
```text
.venv/bin/python -m pytest tests/acceptance/test_family_trial.py tests/acceptance/test_report_gate.py tests/acceptance/test_p1r0_approval.py tests/acceptance/test_release_action_approval.py tests/acceptance/test_release_ceremony_family_actions.py -q -m 'not live_cloud and not reachy_hardware' --tb=short
```
- [ ] Run Ruff format/check on exact changed paths; run strict mypy on all five
  changed scripts together. Do not suppress transitive errors. Expected source
  typing target: the original18 fixed; the missing-jsonschema-stubs diagnostic
  remains open and must be reported as nonzero, not PASS. New diagnostics are
  investigated/reported against source, never hidden.
- [ ] Regress accepted async lifecycle with
  tests/integration/storage/test_release_partial_runtime_lifetime.py and
  test_release_evidence_async_lifetime.py, plus relevant actual release-async
  tests listed by rg in the existing suite. Confirm exact commands with root if
  anything needs production scope beyond these five scripts.
- [ ] Freeze source/report/diff, self-review, and return sole runtime. Independent
  review and root verification follow. Do not stage/commit or self-accept.

Report .superpowers/sdd/release-script-typing-implementation-report.md;
review package .superpowers/sdd/release-script-typing-review.diff against the
exact preserved dirty before files. Record commands, terminal handles, output,
TDD static RED provenance, remaining dependency error, exact hashes and ownership.
First SOURCE-ONLY handoff should say PREPARED / AWAITING RUNTIME, not DONE/PASS.
