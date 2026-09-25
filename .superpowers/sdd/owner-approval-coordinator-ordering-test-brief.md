# Task2 coordinator ordering witnesses — parallel authoring only

Create only tests/unit/actions/test_approval_history_coordinator.py and
.superpowers/sdd/owner-approval-coordinator-ordering-test-note.md.
This explicitly adds the new test path to the future Task2 manifest. Existing
test_coordinator.py/test_external_coordinator.py remain unchanged for now.
No production edit, pytest/import/collection/SQL; scoped Ruff/format allowed.

Read Task2 in owner-approval-action-event-implementation-brief.md and mandatory
preflight in owner-approval-action-event-root-adjudication-v2.md plus
owner-approval-action-event-task1-initial-state-adjudication.md. Public
AcceptedActionApprovalHistoryPort three-method interface is unchanged by the
Task1 storage correction; future coordinator requires explicit history argument.

Use real ActionMutationCoordinator with strict recorded history/auth/executor/
repository collaborators. Reuse existing pure test_coordinator helpers where
appropriate; do not duplicate whole fixtures or add permissive fallback behavior.
No fake is an authentication oracle. These tests prove coordinator call placement
only; real storage/event/rollback witnesses remain separately mandatory.

Author independent tests for:
- Initial history denial leaves zero consume, executor prepare, receipt add,
  mark_executed, audit and commit calls.
- Successful local sequence preserves exact original caller UoW/proposal/auth,
  runs preflight before consumption, records after stored receipt+mark_executed,
  and before receipt audit; only returns receipt, not internal carrier.
- Record failure prevents audit/return/commit, without pretending pure fakes
  prove rollback.
- Local receipt replay requires original receipt-bound history before consuming
  a fresh grant, never initial preflight/record/prepare.
- Existing external pending/sent/ambiguous claim requires original claim-bound,
  receipt-null history before returning, without new consumption or preparation;
  denial similarly has zero new effects.
- New external claim records exact claim and original auth before prepared audit;
  no later receipt is inserted into its initial history.

Exact ordering via shared event recorder or delegating call wrappers, not sleeps,
private production-field injection, fabricated signed evidence or success defaults.
Use existing LocalActionExecution for local executor result. Fake history methods
accept exact semantic signatures and reject unexpected calls/arguments.

Report authoring/static status and SHA256, no RED/GREEN claim before root releases
production constructor wiring and runs behavioral tests. Preserve all existing
authority/current-policy checks; the tests must not mandate reordering them.
