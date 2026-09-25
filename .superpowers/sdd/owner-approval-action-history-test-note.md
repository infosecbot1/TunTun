# Action semantic-writer test authoring checkpoint

Scope: ONLY new `tests/integration/actions/test_owner_approval_action_history.py`
and this note. Read formal plan Task3, action-event-hooks root adjudication, and
enrollment-result-hook report. Used test-driven-development skill: authored tests
first; execution/RED remains explicitly withheld. No production, existing fixture,
C2, schema, plan, import/collection, SQL, pytest or static execution occurred.
Read-only shell source inspections and apply_patch writes only.

## Authored actual paths (12 parametrized cases, not collected)

- Existing private SQLCipher `test_external_execution.head_sqlcipher_engine`,
  `_seed_owner_authority`, `_build_environment`, `_stage_reachy_gesture_test`, and
  `_confirmed_grant` provide real staging/provenance/auth/coordinator/repositories.
  The existing external provider is synthetic hardware I/O, not fake authorization.
  Fixture owns/awaits its actual factory cleanup.
- Actual `coordinator.execute_in_uow` inside existing caller-owned mutation scope:
  inspect signed event in the transaction, commit, then prove pending claim,
  consumed original grant, no receipt and zero provider calls. Real
  `complete_post_commit` dispatch/finalize and a different-grant succeeded retry
  must preserve exact original payload/key/MAC; receipt stays absent in the signed
  initial external event. Pending same-grant replay also preserves it.
- Issued-only actual grant creates no decision. Explicit rollback and cancellation
  after actual acceptance/before commit leave no claim/event/consumption. Cancellation
  owns both task and barrier waiter under try/finally, propagates early task errors,
  cancels/joins exact tasks, and uses no task enumeration or sleeps.
- Source format0 with absent request evidence must execute without backfill;
  format1 missing/malformed request fails without consumption/provider I/O/events.
  Pending and succeeded format1 replay with missing/bad-MAC original decision fails
  without replacing damaged evidence or invoking provider I/O. Corruption operates
  only on private per-test rows through real UoWs; no constraint/trigger disabling.
- Real `_owner_memory_runtime` + `_prepare` + `_verify` + owner mutation execute
  proves local child-memory action acceptance binds the actual receipt, proposal,
  original passkey grant/consumed time, with no claim/enrollment. This is the actual
  registered memory provider, not an injected receipt-success provider.

Tests authenticate events through actual frozen `ApprovalEvidenceCommitments`
using fixture keys; they do not call `put_decision*` themselves or synthesize
decision evidence. Existing helper fixtures must receive any mandatory new
constructor injection when their owning implementation is released; this file
does not patch private coordinator fields or bypass that wiring.

## Concrete missing production work before GREEN

`executor.py:804–940` currently has no accepted-action evidence call. Add the
mandatory semantic dependency at actual coordinator construction, with local
write after exact receipt persistence/mark_executed and external write after new
pending-claim validation, before caller commit. Existing receipt, claim-resume,
and finalization paths must require the original format1 event rather than sign
retry grants. Current public `execute_in_uow`, `execute`, and
`complete_post_commit` signatures already suffice for these tests; no new public
execution API is requested. Repository event storage is available, but semantic
writer construction/record/require interfaces remain the implementation owner's
explicit task, not a guessed test stub.

Actual `_build_environment` constructs coordinator at
`test_external_execution.py:609–625`; actual runtime constructs it in
`bootstrap/action_memory.py:662–669`. Both currently lack the mandatory writer.
The local fixture already builds that real runtime. Existing fixture edits are
outside this authoring authority and must be separately assigned before running.

## Enrollment feasibility / explicit limits

No enrollment positive/rollback test is pretended complete. Source-backed adopted
report identifies no production identity local provider; executor currently accepts
only ActionReceipt, which cannot carry the exact repository-generated enrollment ID.
Required bridge: real provider calls existing EnrollmentService.request_in_uow,
returns exact session.id through adopted LocalActionExecution, and real composition
registers it. Neither the provider nor result carrier currently exists in the
inspected runtime. A test importing an invented class or returning a made-up ID
would not be behavioral RED. After exact source/API release, add actual identity
proposal/passkey execution and failing-event-insert atomic rollback with enrollment,
grant, receipt, proposal and audit assertions, using the real returned session ID.
No inferred grant/subject association is acceptable.

This checkpoint also does not claim actor-revocation, ambiguous external provider
failure, local replay/rollback, prepared-row HTTP persistence, or enrollment support
selector coverage. Those remaining writer integration boundaries need their own
actual source/fixture authority. The current external pre-dispatch witness is the
actual coordinator+grant+claim transaction, not the separate HTTP prepared-row
coordinator. No component, endpoint or Phase1 completion claim is made.

All runtime/static results pending root release; no running task-owned handles.

## Subsequently authorized one-file static pass

Only the new action-history test was formatted/parsed; no imports, collection,
pytest or SQL. All complete exec responses were printed, terminal exit0 with no
session handles:

- `.venv/bin/ruff format tests/integration/actions/test_owner_approval_action_history.py`
  —42c6a5: `1 file reformatted`.
- `.venv/bin/ruff check tests/integration/actions/test_owner_approval_action_history.py`
  —fa60d7: `All checks passed!`.
- `.venv/bin/ruff format --check tests/integration/actions/test_owner_approval_action_history.py`
  —01de3f: `1 file already formatted`.
- `shasum -a 256 tests/integration/actions/test_owner_approval_action_history.py`
  —5ad9cc: `ce36f4c69b2a0bfdbfbf379ac8ecd45f556fe784f05ec6107a2b3f727fe91f16`.

The test is frozen again. This is static evidence only, not behavioral RED/GREEN.
