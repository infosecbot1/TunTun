# Firstpass/validation repository tests — held source preparation

Prepare one new test file against the already-adopted B event relation while
A author runs its frozen regression gate. This is NOT production implementation
or runtime release. Root owns the draft after handback; no import/collection
is authorized by a module __test__ flag.

## Requirements

Read workflow-validation-root-adjudication.md and workflow-validation-preparation-
report.md sections3,5–7; source-writer-interface-report.md section4; repository-
blueprint.md sections4,6,10.3; actual repository.transition_in_uow, _prove/_state,
status_writes._body_event/_candidate/_ack and actual handoff issuance/resume.
Use the accepted exact signatures; invent no extra production helper/API.

Own NEW tests/integration/search/test_search_status_validation_transitions.py
ONLY plus the preparation report/manifest/new-file patch below. Verify it does
not exist before adding. No existing fixture or production/test file edits.

This bounded draft tests repository first_pass_entered, validation_entered and
their permitted active_phase_refresh relation with actual same-task owners,
original native transactions, claim/candidate/commit/exit/ack. It does not claim
workflow dispatch ordering, two_pass shells, receipt branches, terminal or cleanup
completion. Those separate B/C/D requirements remain explicitly recorded.

Use current tests/fixtures/search_status_owned.py and genuine owned route recipe
in test_search_status_route_writes.py: _reserved_route -> _seal -> _adapter ->
_persist. It uses real BudgetGuard and required owned wrappers. If resuming the
answer owner, use real publish_plan/answer and exact typed plan containing this
actual route; do not assign record.phase, cursor or permit fields directly.
Do not import the old provider_execution fixture's unowned reserve/persist recipe.
Its mark_sent, ProviderCallRepository.mark_network_invocation_starting, genuine
usage attestation, finish and BudgetGuard.settle sequence is a useful source
recipe AFTER real route persistence and genuine consume. Read every reused
helper and actual dependency; no opaque fixture assumption.

Positive source sequence: real installer/start/decision/owned reservation/owned
route, genuine consume creating claim_begun call, firstpass commit+exit+ack,
genuine mark_sent/call completion/authenticated usage/settlement, then validation
permit containing exact reservation/route/call/ledger and no receipt/audit.
Capture source IDs from genuine sources, never invent a ledger/call/terminal row.
Firstpass must accept real consumed-not-dispatched accounting, not require zero
calls. Validation requires succeeded settled finished accounting and exact
receipt absence. Unsent/failed/ambiguous/incomplete settlement negatives use
actual producer paths, not a fake VerifiedSearchAccounting DTO.

Required cases (combine sensible parameterized matrices, report exact count):
- current AND index phase/revision/v change atomically; cursor unchanged until
  actual full exit/ack; genuine validation retains all four source IDs/v=true;
- firstpass wrong prior phase, no route, wrong tuple, wrong key/revision/task/
  copied token and closed-before-claim fail without writes;
- validation fails for outstanding/claim-begun/sent-unsettled/non-success real
  accounting, wrong call/ledger/reservation/route tuple and unexpected receipt
  source; no manufactured successful receipt just to test its presence;
- real SQL zero-row/CAS/index faults roll back both projections and keep cursor;
  after affirmative rollback actual same-token retry retains exact tuple/fence;
- active refresh firstpass/validating preserves phase/v/exact sources and advances
  both revisions once; false v, altered source or phase jump rejects;
- source/current/index drift is negative SQL corruption only and never positive
  producer authority. No observer repair/revision refresh.

No terminal/receipt/completion rows seeded for positives. If a case needs an
unimplemented authentic producer, document that exact prerequisite instead of
adding a fake pass or weakening the requirement. No skip/xfail. Lifetime-only
fixture teardown must be explicitly separate from durable cleanup success;
preserve primary exceptions and drain actual retained native resources, no
exception repr/overridden add_note or new fake cleanup owner.

## Output and holds

All cases HELD/UNEXECUTED. Missing APIs and unexecuted drafts are not RED or
passing proof. No Python/SQL/import/collection/statics/runtime, no Git writes,
install/network/installedDB/Keychain/real credentials/robot/VPN/process discovery/
cleanup, no child agents. Existing A writer remains sole runtime owner. apply_patch
for authored new files. Write search-status-firstpass-validation-preparation-report.md
with helper provenance, case matrix/count, requirements not covered, missing
prerequisites, exact SHA256s. Create a full-source new-file patch and manifest
using shell read-only/hash/diff tools or apply_patch (no Python). Return source
ownership explicitly to root after completion. Do not edit held draft afterward.
