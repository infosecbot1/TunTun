# Child approved-memory path — final integrated rereview v3

## Scope and evidence

Read the v3 review brief, appended residual fix brief, complete residual fix report
including the corrupted-kind qualification, and the four changed sections of the
final-v2/final-v3 supplied increment packages. The prior integrated review and v2
report remain history. Inspected unchanged authority/contract code only for the
named question of whether original kind is authenticated before body access.

Independent manifest comparison confirms 76 identical paths, exactly four changed
files and 72 unchanged hashes. Current hashes of the writer, shared loader and two
test files match the frozen v3 report/manifest. No production/Git edits, suite
reruns, installs, network access or live-system actions were performed by this
reviewer; only this review report was written.

Reported verification: 28 behavioral owner-admission RED cases, two stored-kind
consistency RED cases, 67 focused GREEN cases, 424 covering memory/owner-memory/
owner-profile cases, and root's 268 complementary caller/export/P256/production/
guest cases. The focused five-file Ruff/format and three-file production typing
checks passed. These results retain the inherited warning and scoped typing limits;
they do not establish the corrupted-kind pre-read guarantee discussed below.

## Strengths and closure

- The normal stored-policy path now requires actual current-owner authority before
  pending body access for approve, edit and reject. Final owner-only approval kinds
  also gate early, and the existing post-body approval checks remain.
- Direct consuming-guardian tests cover active adults and stale owner-class values,
  observe writer entry and completed grant-consumption SQL, then assert zero pending
  body reads, the exact denial, full rollback and unchanged audit rows.
- Positive coverage retains ordinary guardian preference decisions and current-owner
  policy edit/reject. The prepared integration adds actual P256 policy rejection.
- Decoded content kind must now equal the admitted stored kind before persistence.
  Full proposal HMAC, exact parameter binding, target/version checks, history and
  single-transaction grant consumption are preserved. Locator reuse of the added
  kind metadata preserves its unconditional current-owner entry check.

## Issues

### Critical

None found.

### Important — original policy kind is not authenticated before admission

Location: `apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py:259`.
The early owner gate at lines 259–267 trusts `metadata["kind"]` loaded from
`memory_proposals`. The body is selected at line 271; decoded-kind equality and
full proposal authentication occur only at lines 277–279.

There is no independent authenticated original-kind value available to that gate.
`services/memory/child_authority.py:21` has no kind in the captured proposal
authority, and its commitment verification at `:196` requires the full draft.
`packages/contracts/src/tuntun_contracts/actions.py:165` likewise provides no
original kind in child decision evidence. The canonical parameter commitment
authenticates the complete decision but is opaque until the full original proposal
is available; replacement content identifies only the final kind.

Consequently, corrupted stored kind metadata can suppress the policy-owner gate
for a non-owner guardian and admit a pending policy-body SELECT. Later decoded-kind
comparison/HMAC checks deny and roll back, but cannot undo the body read. This is a
static source finding with a privileged storage alteration/corruption precondition;
it is not a demonstrated remotely reachable disclosure, emitted body, or successful
unauthorized write.

This remains Important under the accepted contract. The spec requires no body
before authorization, conjunctive actual-owner access to policy bodies, and
integrity/substitution handling. The pending writer is explicitly included by the
prior clarification. No accepted threat assumption says unsigned database kind
metadata may override the owner-body boundary. Final-v3 improves pre-write integrity
but does not complete authenticated pre-body admission.

The added `proposal_kind` case at
`tests/integration/memory/test_child_memory_decisions.py:619` starts with an ordinary
preference claim and verifies denial/rollback. It is deliberately absent from the
zero-body assertion at `:674`; it therefore provides no evidence that corrupted
policy-kind metadata is rejected before body access. The report correctly records
this limitation, and green results must not be described as closing it.

Required correction: obtain the exact original kind from a pre-body authenticated
source bound to the original proposal ID/version and claim authority, compare the
stored admission metadata with it, and apply current-owner policy-body admission
using that authenticated value for every decision. This may require a narrowly
designed authenticated admission envelope or an original-kind field in the already
authenticated frozen action; merely adding an unsigned database field or DTO is
insufficient. Preserve legitimate non-owner guardian non-policy decisions, the
existing proposal commitment purpose, full post-body HMAC and single consuming
transaction. Do not weaken the requirement or make all guardian decisions owner-only
as an implicit workaround.

Verification should prove that missing, mismatched or corrupt original-kind
admission evidence causes zero pending-body SELECTs for the denied policy path,
with writer/consumption observation and complete rollback, while current-owner
policy and ordinary guardian non-policy decisions still work. No additional dynamic
probe was needed to establish the source ordering defect.

### Minor

No new Minor finding. Retain the earlier nonblocking notes at
`memory_projection.py:537` (unbenchmarked metadata candidate materialization) and
`test_owner_memory_mutations.py:62`/`:79` (broad test-helper typing). Existing warning,
strict-typing scope and unavailable built-wheel evidence remain explicit limits.

## Assessment

**Verdict: With fixes — do not yet accept the internal source increment.**

Normal policy approve/edit/reject admission is corrected, but one Important residual
remains: the original kind controlling policy-body admission must be authenticated
before body selection. No other Critical or Important issue was identified in the
four-file delta or its interaction with the earlier integrated assessment.

Root owns the remaining correction and final verification/preservation gates.
This review does not authorize merge or claim full Phase1, built/installed delivery,
browser, identified-provider recall, trusted reapproval/delete, non-owner guardian
sessions, or home/physical readiness. The broader goal remains active.
