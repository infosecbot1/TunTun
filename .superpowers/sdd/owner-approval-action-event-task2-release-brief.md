# Task2 — coordinator wiring and accepted local carrier

SOURCE RELEASED to spec_plan for the exact eight paths below. Task1 independent
review and root SQL96100 are terminal/accepted; production RED74951->a4912d was
observed before full implementation. Read Task2 and internal-local-result sections in
owner-approval-action-event-implementation-brief.md plus both controlling root
adjudications (v2 and task1-initial-state-adjudication). They remain requirements.

## Exact ownership

Later root scope expansion: ninth path
tests/integration/identity/test_production_container_wiring.py is released ONLY
for the required two identity-provider expected-set additions and exact real
provider/enrollment-service/receipt-factory assembly assertions. Beforecopy
4ca98e1d... is preserved; all nine manifest entries verified07e336. Original
eight files remain frozen. Full152 gate151passed/one stale expected-set failure
26819->6103a1, no live handles at handoff. Rerun both tests using that shared
expected constant; root runs the final broader gate after refreeze.

Existing beforecopies and hashes are preserved under
owner-approval-action-event-task2-before/ and its .sha256 manifest (afe983):

- apps/core/src/tuntun_core/services/actions/executor.py
- apps/core/src/tuntun_core/bootstrap/action_memory.py
- tests/unit/actions/test_coordinator.py
- tests/unit/actions/test_external_coordinator.py
- tests/unit/actions/test_executor.py
- tests/integration/actions/test_external_execution.py
- tests/integration/actions/test_owner_approval_action_history.py

Also own the NEW authored tests/unit/actions/test_approval_history_coordinator.py
after its author freezes the AuthContext normalization fixture correction.
Report in NEW owner-approval-action-event-task2-report.md.

Do not edit Task1 service/port/repository, accepted carrier/provider, auth/local,
container, schema, C2/selector, public API/DTO or other tests without exact release.
Task3 identity-history test authoring is a separate file, not yet executable or
owned by this task. It will verify real enrollment integration after wiring.

## Required behavior

Mandatory history keyword, no fallback/default/duck-typed optional hook. Use real
AcceptedActionApprovalHistory with the existing exact approval repository and
commitments in both production action-memory and external integration fixture.
Do not extract keys from repository or alter current authorization.

Implement all Task2 placements: initial preflight before new consumption;
local record after exact receipt persistence+mark_executed and before audit;
new external record with exact original pending claim before prepared audit/
commit; existing receipt/claim, completion entry and finalization all require
the original immutable decision before subsequent work. Never record in finalizer.
The service's initial API now authenticates BOTH event slots and rejects either,
and record rechecks it. A pure fake is not evidence of database authenticity.

Keep existing current-authority checks and order. The internal action UoW protocol
can extend the already imported AsyncUnitOfWorkProtocol to express history's real
worker requirement; do not widen history APIs to Any or add missing-method fallbacks.
Production caller-owned UoWs already implement that protocol.

Preserve internal LocalActionExecution exactly through executor to coordinator:
existing exact plain provider receipts are normalized by ActionExecutor only;
carriers have exact validated receipt and allowed enrollment shape. For local
identity.enroll require exact IdentityActionDraft and non-null returned ID;
all other local actions require null enrollment. Coordinator returns only the
public receipt or external-prepared object, never carrier. Unit executor fakes
must return carrier; do not leave a permissive plain-receipt coordinator path.

Source-grounded fixture correction: _require_exact_auth_context at executor.py
284–304 reconstructs a NEW equal AuthContext. Preserve that normalization.
Tests must verify full original grant/consumption/binding values and propagation,
not demand allocation identity with the pre-normalization fixture.

## Failure cleanup boundary clarification

Root read _record_ambiguous_after_send and its fresh transaction (5faac5).
The main brief requires retained ambiguous/failure paths to require original
history too. Add the same claim-bound/receipt-null require after exact claim and
proposal association in this cleanup path, BEFORE its success fast-return or
mark_ambiguous/audit/commit. Preserve current primary exception and its existing
cleanup-error note behavior; do not retry provider I/O or rewrite history.
Exercise missing/bad original history during cleanup plus normal failure
preservation in the existing external coordinator/integration tests.

## TDD and verification

First establish actual production-path RED using the already-authored
test_external_acceptance_is_signed_before_any_dispatch_and_never_replaced
in test_owner_approval_action_history.py before constructor changes. Absence of
the signed event is intended; fixture/import failures are not RED.

For new pure ordering witnesses, add only the mandatory constructor/interface
scaffold first if needed, then require behavioral missing/misordered-hook RED.
Do not count unexpected history keyword failures as behavioral RED. Add executor
carrier/shape tests before implementation, preserve existing validators.

Wire every constructor in the exact rg inventory; new authored module adds one
helper constructor to original ten locations. Rerun rg after edits; no defaults.
Register the already-accepted identity local provider with actual enrollment
service and production receipts in action_memory before registry sealing as the
Task3 composition prerequisite. This is not acceptance of Task3 SQL behavior.

Required full gates after source freeze:
- unit executor, coordinator, external coordinator and new ordering module;
- real owner-approval-action-history and external-execution integration;
- existing owner-memory mutation and owner-action runtime composition regressions;
- dependency-direction detector, exact eight-file Ruff/format and strict executor/
  action-memory source check. Record inherited diagnostics separately; do not
  suppress new errors or change unrelated code.

Use Python -m pytest so test-helper package imports resolve. Sole SQL lane only
after explicit handoff; pure work may overlap disjoint read-only review.
Report all exact commands, real RED/GREEN, warnings, hashes, beforecopy checks
and terminal handles. No Git/network/install/real DB/Keychain/Reachy operations.

This is Task2, not full action-event/approval GET/home/Phase1 completion. Remaining
Task3 real generated enrollment ID/rollback and Task4 actor revocation closure
must still be implemented and verified.
