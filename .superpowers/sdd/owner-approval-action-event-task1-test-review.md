# Action-event Task1 authored tests — independent review

**Spec: Approved as an authoring checkpoint. Quality: Approved with minor coverage
follow-ups below.** No Critical/Important finding in the inspected fixtures.
This is not RED, runtime fixture validation, source implementation or component
acceptance. No imports, tests, collection or SQL ran.

Read full implementation brief, controlling root-adjudication-v2, task1 test note,
new unit test and storage append after original802. Checked actual
StagedActionProposal, AuthContext, ValidatedActionProposal, frozen evidence helpers,
and actual storage fixture helper shapes for named validity concerns.

## Confirmed fidelity

- `_auth` now supplies exact AssuranceLevel.CONFIRMED with matching source, actor
  and binding. This matches policy.py:125–162. `_enrollment`'s remaining
  required_assurance="confirmed" is CORRECT: ValidatedActionProposal.actions.py:
  799–811 declares string Literals, not AssuranceLevel. Do not blindly replace it.
- Request/proposal helpers agree on zero UUID request identity, household, actor,
  session/turn/idempotency, parameter commitment, origin and time. Changed binding
  cases build real AuthContext; subject mismatch updates both context and binding
  to test ownership rather than an unrelated constructor error.
- The scripted storage port checks exact UoW/key/household and only expected calls.
  It models the repository contract, not current authentication. Unit contexts
  legitimately test semantic mapping only. Real authority/consumption and provider
  ordering remain Task2's connected coordinator obligation.
- Record positives assert actual fixed cause/outcome/self action ID, derived
  owning-request commitment, original grant/time and local/external exclusivity.
  Preflight has no decision prerequisite and no writes. Replay exposes no retry
  auth API and leaves original object/time untouched. Enrollment fixture constructs
  the real draft/binding and tests carried ID semantics without pretending provider
  generation; actual generation remains Task3.
- Storage positives use real staging/signing/repository/UoW in both namespaces.
  The synchronous pair is compared INSIDE worker, returning only bool. Async
  witness wraps/delegates the real run_sync, asserts exactly1 call, observes all
  three real openers on the caller thread and requires SELECT-only SQL. Listener
  removal and rollback are in finally; no successful verification is mocked.
- Corrupt/missing decision, closure-only and malformed opposite slot, signed wrong
  request commitment, source drift, canonical legacy and marker0-with-evidence
  are distinguished. Real UoW rollback restores exact request/event bytes. No
  logical-BEGIN-only restoration bug, immutable-trigger disabling or FK bypass.
  Memory source-drift changes actual personal sensitivity to household, so it is
  not an accidental no-op.

## Minor follow-ups before final Task1 GREEN

M1 — `test_approval_history.py:183–238` covers many signed/staged fields, but omits
required_assurance disagreement and forged staged/validated model-copy inputs.
Actual StagedActionProposal at proposals.py:197–210 is a frozen dataclass WITHOUT
a validating post-init; exact outer type alone does not revalidate nested models.
Add a staged wrong-type/bypass witness plus a real ValidatedActionProposal
model_copy whose draft/binding mismatch must be rejected, and signed request
required_assurance vs staged required_assurance disagreement. Parameterize the
preflight/record/replay methods where applicable and assert zero event writes.
This directly tests the brief's exact-model contract; it is not a new authority
check, registry lookup or permission expansion.

M2 — Storage rollback checks restore request/event bytes, but the source marker
and source-drift scalar themselves are not explicitly compared after exit in the
new legacy/negative cases (storage append~895–1024). Add the small source-row
restoration oracle if making further fixture edits. The actual owned UoW already
provides credible rollback ownership; this is assertion precision, not a detected
rollback implementation defect.

The task note's initial hashes/static status are historical relative to root's
subsequent assurance/format correction. Its final execution report should carry
current hashes and distinguish forthcoming fixture/setup errors from callable RED.
No need to rerun accepted storage inventories or add outside-scope semantic writers.

## M2 closure — bounded storage authoring rereview

M2 CLOSED at the authoring/static checkpoint. Read the entire append against the
exact preserved beforecopy and updated task1 note (4ae41d), then verified line
references and hashes (4e26bc); both read-only commands terminated exit0.
Storage lines892–909 add a scalar-only helper for approval_evidence_format and
action policy_version / memory sensitivity, with bound request identity and
finally-owned rollback. Lines917–948 explicitly prove marker1→0 and restore the
original marker/scalar after exit while preserving the request-envelope oracle.
Lines974–1044 snapshot the source before damage, require actual changes for
source_drift/marker0 and no source change for other cases, preserve damaged values
across the failed read, then compare the original source tuple after rollback.
The exact request/event byte snapshots and their post-cleanup comparisons remain.
No private-body selection, trigger/FK bypass or production change was introduced.

For this storage correction: **Spec Approved; Quality Approved**, with no new
finding. This does not close the separate semantic M1 or assert runtime fixture
validity, paired-read API implementation, behavioral RED/GREEN, or full Task1
acceptance. The note honestly reports only scoped static passes; I ran no imports,
collection, tests or SQL while root SQL28045 remained independently owned.
Verified full test SHA256:
`2bac229007e195e1b3a34eb8484137ba52f8cb3c692bfc1995c8494b816f80c8`.
Its original32324-byte prefix remains exactly
`50055acc1209faff27c27d30cc3307e03d73f616c42bf6ff1ecdd7bd40e7a32c`.
