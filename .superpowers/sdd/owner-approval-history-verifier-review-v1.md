# Task3C2 independent review

## Spec Compliance

**Issues found.** The actual authentication/two-stage interface is implemented,
but several contradictory retained histories can still produce verified output.
These are inside the explicitly pure task, not requests to implement later SQL,
event writers, current authorization or GET integration.

## Strengths

- `owner_approval_history.py:350,390,510` shares real request/event authentication
  between final verification and intermediate selection; selection is not exposed
  as verified history. Exact source/evidence set equality prevents partial pages.
- `owner_approval_history.py:472` reconstructs snapshot primitives and exact rows
  before use, while signing keys pass the actual commitment service validation.
- `approval_evidence.py:249–305` represents direct memory decisions without a
  fabricated action and preserves original grant time separately from review.
- `owner_approval_history.py:868–943` distinguishes null workflow preparation
  from accepted decisions and handles local/external execution reference shape.
- `test_owner_approval_history_verifier.py:330–523` explicitly preserves original
  acceptance through external outcomes and retains closure time for later
  projection, without converting expiry/failure to human rejection.

All unqualified code/test paths below are relative to
`apps/core/src/tuntun_core/adapters/sqlcipher/` or `tests/unit/api/` respectively.

## Important findings

### I1 — Accepted action actor is never compared with the signed staged actor

`owner_approval_history.py:606–632` checks accepted action cause/state/receipt but
does not require `event.actor_subject_id == request.actor_subject_id`.
The grant crosschecks compare a retained grant with the **event** actor only.
Therefore a request/source signed for actor A plus a validly signed decision for
B is accepted when optional grant support is absent (and also with matching B
grant support). Action-backed memory inherits this gap: it compares memory actor
to the deciding event, not the deciding action's staged actor.

The existing production action path does not admit this combination:
`services/actions/executor.py:284–305` revalidates exact auth/binding, and
`services/actions/proposals.py:693–698` binds context/provenance actors to the
action binding subject. Enforce the signed actor equality for every accepted
action, including exact nullable behavior, before deriving selection vectors.
Add paired signed actor mismatch tests with absent and present grant support,
and the retained action-backed memory pair. This is historical consistency, not
new current-actor authority.

### I2 — Undecided memory source shape/time is not validated; an early expiry
can be laundered into elapsed expiry by reading later

`owner_approval_history.py:664–679` uses only source status, closure presence and
`observed_at >= expires_at`. It ignores retained `decided_at` and
`decided_by_subject_id` for an expired source, and does not enforce the pending
all-null decision shape. The inherited normalizer's `_source_shape` contains no
memory branch; reconstruction does not repair this omission.

The new positive
`test_owner_approval_history_verifier.py:628` demonstrates the wrong assumption:
`_memory_row(... status="expired", decided=True)` stamps REVIEWED (creation+1m),
before EXPIRES (creation+5m), yet no closure exists and the test expects success
because observation is later. Actual elapsed expiry in
`adapters/sqlcipher/local_memory.py:396–398` occurs only when deadline<=now and
records that transition time at `:837–846`. Early invalidation is a different
source path requiring signed closure. Migration0005:157–161 also requires pending
decision columns null and terminal decided time/actor present.

Validate source-local memory shape and retained transition chronology, including
creation<=decided_at<=observation; without signed closure, an expired row's
retained transition must not precede its signed deadline. Keep optional grant
consumed time distinct: null/earlier consumption is not itself human proof.
Fix the elapsed-expiry positive to use a genuine at/after-deadline decided_at and
add paired earlier/future/missing-time and malformed-pending negatives for both
selection and full verification. Do not infer a human decision from these fields.

### I3 — Enrollment support validates only the first cancellation targeting it

`owner_approval_history.py:944–959` uses `next(...)` for an enrollment ID in
cancel_targets. Two retained signed cancellation requests for the same enrollment
with conflicting signed targets pass when the first request matches the retained
enrollment subject; the second request's contradictory association is ignored.
No duplicate source identity is needed: the action request IDs can differ.

Check every associated cancellation request, not one arbitrary insertion-order
representative. Add a coherent two-cancel positive followed by a second-request
target mismatch and reversed input order. This directly implements the brief's
all-reached-support rule; absence of enrollment support remains permitted.

### I4 — A retained unfinished external claim can coexist with an executed
source and completion receipt

`owner_approval_history.py:606–625,805–830` accepts an external decision with
source status executed, yet a retained claim in pending/sent/ambiguous/revoked
state with receipt_id=None is never compared back to that source completion.
Only the forward implication “claim receipt present => equals source receipt”
is checked. A validly signed original acceptance plus source executed/receipt R
and retained pending claim therefore passes, with or without retained receipt R.

Actual `services/actions/executor.py:1024–1045` stores receipt, marks that exact
claim succeeded and marks proposal executed in the same owned transaction. A
retained nonsucceeded claim cannot be explained as independently purged optional
support or delayed prepared-workflow finalization.

Crosscheck the retained source/claim terminal combination in both directions;
keep missing claim support allowed, and preserve genuine cancelled/settled
pending-or-expired paths. Add paired executed+succeeded positive, executed+
pending/sent/ambiguous/revoked negatives, and absent-claim positive. Do not tighten
later receipt timing to the original deadline or erase signed acceptance.

## Minor findings

### M1 — Prepared creation can lie after the snapshot observation

`owner_approval_history.py:868–880` validates created<expiry<=request expiry but
only checks observation for executed_at later in the function. An open/expired
preparation created after observed_at is accepted if the request expires later.
Add created_at<=observation while retaining valid preparation-before-source
ordering; pair a future-created negative with the existing positive at
`test_owner_approval_history_verifier.py:923`. No comparison equating admin session
and action session is appropriate.

### M2 — The test matrix does not substantiate several explicitly claimed edges

`test_owner_approval_history_verifier.py:1079` changes only a timer request's signed
display kind; it is useful as a no-registry-reconstruction test, not a full actual
action-family fixture matrix. There is also no intended-stage memory.propose
positive/mismatched-full-draft case in the new module, nor selection-specific
signed actor/second cancellation tests. Add the concrete missing paired cases
alongside the fixes; do not count existing normalization bounds as signed
cross-row relationship coverage.

## Named bounded outside-diff checks

- Missing memory chronology: inspected unchanged `_source_shape` in the preserved
  before-copy and migration0005's actual terminal/null constraints, then the
  actual local expiry writer and profile-deletion scalar closure (data_lifecycle
  :1999). These distinguish elapsed expiry from early invalidation.
- Staged actor meaning: checked actual executor exact-auth comparison and action
  provenance/binding admission, not current authorization or a new policy.
- External completion consistency: checked only the actual finalization block
  storing receipt/claim/proposal atomically. Prepared lag is deliberately distinct.
- No tests/imports/SQL or source edits were performed. The 1998-line before-relative
  packet was read sequentially once; symbol-only searches provided line anchors.

## Verification and scope qualifications

Author reports 469 pure tests plus Ruff/format/strict success. Root's fresh gate
is independent and was pending when this report was authored. Passing reported
tests do not cover the histories above. The existing mypy informational note
`unused section(s): module = ['LocalAuthentication']` is retained as a qualification.
The lost intermediate handle was explicitly recovered in the supplied journal
report; no approval relies on the author's earlier quiet-wait assumption.

Cannot verify here: actual transactional event writers, authenticated two-stage
SQL completeness, SQL private-body exclusion, current owner/consent fencing,
projection/tokens, route integration or installed readiness. These remain later
components and are not findings against C2.

## Assessment

**Spec: Issues found. Quality: Needs fixes.** The architecture and real signer
boundary are appropriate, but all retained relationships must be checked before
the pure result can be called verified. Fix I1–I4 and pair their regression cases
before acceptance; M1/M2 are bounded adjacent improvements, not broader scope.
