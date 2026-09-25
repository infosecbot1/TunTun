# Accepted-action history semantic service — independent review

## Review scope and evidence

Reviewed the complete Task 1 semantic-service requirements in
`owner-approval-action-event-implementation-brief.md`, the mandatory preflight
corrections in `owner-approval-action-event-root-adjudication-v2.md`, the author
report, and the complete frozen source and unit-test files. The reviewed hashes
match the supplied packet:

- `apps/core/src/tuntun_core/services/actions/approval_history.py` —
  `6af21a53855f5fe5c4cf8a3b14c56c62f57831cf94ac63b6afebfef6ef7dfb91`
- `tests/unit/actions/test_approval_history.py` —
  `30b4d9bc685336d1c15ac2c6fa0c7ba4e3e070837e9cc5fa9cc04cd72d3b8bea`

This was a source-only review. I did not import modules, execute tests, run SQL,
or modify production/test source.

## Verdict

- **Spec compliance: Needs fixes.** The preflight, signed-request/staged binding,
  fixed decision fields, original grant/time preservation, constant-time request
  commitment comparison, and replay-without-current-auth design otherwise match
  this isolated slice. One action-specific workflow shape required by the adopted
  contract is not enforced.
- **Task quality: Needs fixes.** Exact-type validation and failure-before-write
  coverage are generally strong, but the tests do not exercise the invalid
  external-claim representation for `identity.enroll`, allowing the defect below.

## Finding

### I1 — `identity.enroll` accepts an external claim without the generated enrollment ID

**Severity: Important**

`_require_workflow` rejects a claim paired with an enrollment ID and enforces the
`identity.enroll`/enrollment-ID equivalence only inside the `receipt_id is not
None` branch
(`apps/core/src/tuntun_core/services/actions/approval_history.py:261-275`). Thus
this tuple is accepted:

```text
action="identity.enroll", claim_id=<UUID>, receipt_id=None, enrollment_id=None
```

`record_accepted_action_in_uow` then persists that tuple in an otherwise fixed
approved/accepted-action event
(`apps/core/src/tuntun_core/services/actions/approval_history.py:120-136`), and
`require_accepted_action_in_uow` accepts the same shape on replay
(`apps/core/src/tuntun_core/services/actions/approval_history.py:169-175`). This
contradicts the Task 1 requirement that `identity.enroll` is the local-receipt
case with a non-null generated enrollment ID, while an external claim must have
null enrollment ID. It also conflicts with the frozen history verifier, which
requires an `identity.enroll` decision to have a receipt and no claim
(`apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py:639-642`).

The existing identity test covers a local receipt with a present or missing
enrollment ID (`tests/unit/actions/test_approval_history.py:405-431`). The generic
invalid-shape matrix uses the default non-enrollment action
(`tests/unit/actions/test_approval_history.py:230-252`), so neither record nor
replay exposes the identity-plus-claim hole.

**Required correction:** make the workflow invariant action-complete: for
`identity.enroll`, require exactly a local receipt, no claim, and an exact UUID
enrollment ID; for every other action retain exactly one claim/receipt and reject
an enrollment ID. Add paired record and replay regressions proving an enrollment
proposal with claim/non-receipt/null-enrollment is rejected before a write or
successful replay. This does not require any new authority or provider behavior.

## Confirmed strengths

- All three operations use the authenticated request read rather than trusting
  caller-selected request facts, and only the canonical `None` result is treated
  as the format-0 skip.
- Request metadata and every action-binding field are compared against the exact
  staged proposal; auth is reconstructed and its binding checked with the
  existing binding verifier.
- The service constructs decision/cause/action ID itself, preserves the original
  grant and consumption time, and accepts no retry auth in replay.
- Commitment algorithm and key ID are exact, with constant-time digest comparison.
- Actor generation remains an unrestricted positive integer; no JSON-safe cap is
  introduced.

## Cannot verify in this isolated slice

- The paired repository/port implementation is not part of these new files, so
  request/decision authentication, opposite-slot rejection, one-worker primitive
  transfer, rollback behavior, and the pending shared-port typing repair remain
  integration requirements. The author accurately reports the current strict
  typing failure rather than suppressing it.
- Coordinator placement is outside this slice: initial preflight before grant
  consumption/provider I/O, accepted-branch replay before retry I/O, external
  recording at pending-claim creation, and same-UoW transaction ownership still
  require their planned integration tests.
- Actual identity provider composition and propagation of the generated
  enrollment ID through `LocalActionExecution` are not proven here.
- The author-reported 101-test result and static outputs were not rerun during
  this source-only review; root owns fresh verification.

These qualifications do not broaden this finding into a rejection of the full
action-event increment: this review covers only the new pure semantic service and
its unit tests.

## Corrective rereview

Reviewed the complete corrective source and test files at the new frozen hashes:

- `apps/core/src/tuntun_core/services/actions/approval_history.py` —
  `d61adc8ca246516761b33cd782fc1e12587411b0a2a2bfe88f2b98564c41dbaa`
- `tests/unit/actions/test_approval_history.py` —
  `0fa1ad460ef1200aa9d9eb0558f693bb90493fc9f7df4e4a427a38ed6da040ad`

### I1 disposition: Closed

`_require_workflow` now partitions the shapes directly: `identity.enroll`
requires no claim, a receipt, and an enrollment ID, while every other action
requires exactly one claim/receipt and a null enrollment ID
(`apps/core/src/tuntun_core/services/actions/approval_history.py:260-272`). The
new parameterized regression invokes both record and replay with the previously
accepted identity-plus-claim tuple and proves rejection without a write
(`tests/unit/actions/test_approval_history.py:574-604`). The author report records
two genuine behavioral RED failures followed by the full 103-test GREEN and
clean scoped Ruff/format checks.

**Corrective verdict:** the new semantic service and its unit tests are
**Spec Compliance: Approved** and **Task Quality: Approved** for this isolated
slice, subject to the previously listed integration gates and the additional
preflight boundary below. I did not rerun the reported commands.

## Separate Task 1 integration boundary — request-only preflight does not inspect events

This is not a reopened I1 finding and does not invalidate the corrected pure
workflow logic. It is a concrete integration consequence of the current storage
API used by preflight and record.

### Reachability result

- A marker-0 parent with no request row but a retained event row is **not
  reachable through the enforced schema**. Event rows have a composite foreign
  key to the request row with `ON DELETE CASCADE`
  (`apps/core/migrations/versions/0022_owner_approval_evidence.py:55-66`). With
  foreign keys enabled, an event cannot be inserted without its request, and
  deleting the request removes its events. Marker 0 with a request is possible at
  the raw SQL layer, but the existing request read already rejects it because
  marker 0 requires `sealed is None`
  (`apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py:217-225`).
- A marker-1 request with event rows **is reachable**. The schema permits one
  decision and one closure slot, and `put_closure_in_tx` explicitly permits an
  authenticated closure when no decision exists
  (`apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py:292-301`).
  Invalid-MAC or cross-bound event bytes are also states the authenticated
  repository contract must fail closed on; SQL shape/immutability alone does not
  authenticate them.

### Gap and required consequence

`require_existing_request_in_uow` snapshots only the source parent and request
row, then authenticates that request
(`apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py:87-102,217-244`).
It never selects either event slot. Both semantic preflight and record call this
request-only method
(`apps/core/src/tuntun_core/services/actions/approval_history.py:74-84,86-104`).
Consequently, a valid format-1 request accompanied by a closure-only, malformed,
cross-bound, or otherwise contradictory event can pass the mandatory initial
preflight. `put_decision_in_tx` would inspect those rows later and reject a
closure/opposite conflict (`approval_evidence.py:282-290,342-378`), but that is
after the planned provider/local execution point. Transaction rollback cannot
prove zero grant consumption or zero external/provider I/O, which is the reason
the root adjudication required preflight in the first place.

The new paired-decision read cannot simply replace preflight: it correctly
rejects a normal format-1 request with no decision, whereas that is the expected
state before first execution. Before coordinator release, Task 1 therefore needs
an authenticated **initial-request state** read (whether a narrowly added port
method or an explicitly revised repository contract) that, in one caller-owned
UoW snapshot, validates the parent and request and examines/authenticates every
event slot. Its initial-execution result must distinguish only:

1. canonical marker 0 with no request/events (legacy skip); and
2. canonical marker 1 with an authenticated request and no event rows.

Any decision, closure, malformed slot, cross-binding, or marker/request mismatch
must fail before grant consumption or provider/local I/O. Replay continues to use
the adopted authenticated request+original-decision pair read. The record hook
must recheck the same initial-state invariant in its same UoW rather than treating
the earlier preflight as transferable authorization.

This is a repository/service integration requirement, not a request to alter the
public API, current authority policy, or transaction owner. It needs real storage
tests for canonical format 0, clean format-1/no-event, closure-only, valid prior
decision, bad decision/closure MAC, and cross-bound evidence, plus coordinator
tests proving zero consume/provider calls on every rejected initial state.
