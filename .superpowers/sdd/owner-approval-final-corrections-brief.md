# Owner approval final review corrections — bounded implementation release

2026-09-22. REQUIRED workflow: systematic-debugging, test-driven-development,
subagent-driven-development. This is one correction wave for the existing accepted
design/implementation plan, not a new public feature or a Phase 1 scope reduction.

## Goal and authority
Close writer review I1/I2 and reader review I1, preserving all existing guarantees.
Small internal design choices are delegated by the user. No major new decision.
Use ONLY the existing linked checkout /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition.
NO Git writes, installs/downloads, network/browser/listener/SSH/VPN/Reachy/provider
calls, real installed database/Keychain/credentials/native capture/commissioning.
Existing venv/Node and private synthetic SQLCipher fixtures only. apply_patch for edits.
Do not suppress warnings, remove assertions, weaken history verification, or infer
home/installed/Phase1 completion. Historical 2844-case gate is not new-byte proof.

## Inputs, baseline and source ownership
Read these complete findings before editing:
- .superpowers/sdd/owner-approval-final-writer-review.md (ae3f10aa).
- .superpowers/sdd/owner-approval-final-read-review.md (576b7d1a).
Root read both in full (814b0c,7725f4); I1/I2 source facts and original three REDs
are accepted. New three-case root diagnostic is already real RED, session76297
terminal ea7839:3 failed,1 inherited warning,2.65s. Do not rerun merely to rediscover.

Exact pre-correction copies are in
.superpowers/sdd/owner-approval-final-corrections-before/ (18 paths).
Root copied using apply_patch; all18 cmp checks terminal9f60e5 identical.
Hash listing7e9739. Older95 before-map/packets/manifests stay immutable historical
evidence. These copies are the correction diff base, not HEAD.

Released existing source/test files (nothing else without root scope extension):
- apps/core/src/tuntun_core/services/identity/enrollment.py
- apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py
- apps/core/src/tuntun_core/bootstrap/container.py
- apps/core/src/tuntun_core/services/actions/approval_history.py
- apps/core/src/tuntun_core/services/actions/executor.py
- apps/core/src/tuntun_core/api/mutations.py
- tests/identity_support.py
- tests/unit/identity/test_enrollment.py
- tests/unit/api/test_owner_mutation_coordinator.py
- tests/unit/actions/test_coordinator.py
- tests/unit/actions/test_external_coordinator.py
- tests/unit/actions/test_approval_history_coordinator.py
- tests/unit/actions/test_approval_history.py
- tests/integration/actions/test_owner_approval_final_boundaries.py
- tests/integration/actions/test_owner_approval_action_history.py
- tests/integration/actions/test_owner_approval_identity_history.py
- tests/integration/storage/test_owner_overview_snapshots.py
- tests/integration/storage/test_owner_approval_views.py
One report also released:
.superpowers/sdd/owner-approval-final-corrections-report.md
No migration/public DTO/contract/frontend edits. No new source files necessary.
Ask root with concrete need before expanding file ownership.

Implementer owns sole Python/SQL execution until frozen handoff; root and parallel
reviewers are shell-text-only. Report each exact live handle promptly, then its
terminal outcome; do not restart because quiet. No test execution overlaps edits
to its consumed source. At final handoff list all handles and release the lane.

## Design adjudication
I1: reject the alternate direct entry for an existing persisted action proposal ID
in the same owning transaction, BEFORE grant consumption or mutation. This keeps
canonical action-backed enrollment as the sole staged execution path and preserves
genuinely unstaged legacy requests. Full alternate-path action execution would
introduce a bootstrap cycle (identity built before action runtime) and is unnecessary.
Do not fabricate receipt/evidence or backfill a consumed grant.

Use a narrow EnrollmentActionOwnershipPort.require_unstaged_in_uow(uow,binding)
in services/identity/enrollment.py, backed by a stateless SQL adapter in the existing
action_repositories.py. Table-absence compatibility may apply only to genuinely
legacy identity schema; query the exact proposal ID without body decryption.
Existing-row rejection must not rely solely on a downgradeable format marker.
Inject through container and faithful identity test construction, not optional no-op
default. Guard both coordinator.request and coordinator.cancel before consume.
Also guard the public EnrollmentService.request wrapper inside both its already-
active and newly-opened UoW branches. Canonical request_in_uow/cancel_in_uow are
trusted action-internal operations and must continue unchanged. A coordinator-only
guard would leave the public wrapper bypass. Use shared service boundary method
to avoid duplicating SQL or circular service dependencies.

I2: expose a narrow read-only ActionMutationCoordinatorPort method:
async def require_durable_acceptance_in_uow(
    self, uow, *, proposal_id: UUID, grant_id: UUID,
    claim_id: UUID | None, provider_name: str | None, receipt: ActionReceipt,
) -> None
Validate exact durable proposal/status/receipt and, for external actions, the exact
succeeded claim plus original grant, retained prepared provider name and receipt link.
Local claim/provider fields are both None; external claim/provider fields are both
present. Pass stored.provider_name at each API site and compare the retained claim
name, not today's provider registry. This is the existing retained-support invariant
also enforced at owner_approval_history.py:982-987. Add a schema-valid mismatched
external provider-name RED before the comparison. Require authenticated original
decision with exact request, original grant, and local receipt OR external claim.
Reuse AcceptedActionApprovalHistory semantics rather than duplicating evidence
crypto in api/mutations.py. A new history method/optional exact grant argument may
supply that comparison; no effect dispatch, consume, write, reauthorize, or overwrite.

IMPORTANT compatibility correction to the preflight: ApprovalEvidenceRepository's
require_existing_decision_in_uow returns None ONLY for the verified legacy no-request
branch, while format1 missing/bad decision already raises. Preserve explicit marker0
legacy behavior as the review requires. Do NOT unconditionally reject None and
silently turn this into a legacy-incompatibility change. If the chosen new method
is strict for format1, its legacy routing must still use actual verified source facts.

Call the new coordinator method at all three sites:
1 executed prepared replay before successful return;
2 external_pending + durable receipt before mark_executed and commit;
3 _finalize_external after exact durable receipt validation, before either executed
return or mark_executed/commit.
API scalar and intent checks remain; expired historical replay remains read-only
and must not acquire new authority. Protocol fakes/decorators must faithfully
implement/forward the added method, including _PauseAfterExternalDispatch.

Reader I1: fix both pre-exit gate wrappers in test_owner_approval_views.py so that
their saved real __aexit__ always runs in the SAME task on cancellation/gate error.
Preserve the primary exception and add a cleanup-error note if needed. No production
async UoW changes. Event.set plus a yield is not the fix. Reuse a small shared test
helper only if it keeps both actual race tests connected to the tested behavior;
do not add a duplicate toy helper that the original wrappers never call.
A generic pattern for the gate+exit portion is:
    try:
        await gate.wait()
    except BaseException as primary:
        try:
            await real_exit(uow, *args)
        except BaseException as cleanup:
            primary.add_note(f"exit cleanup raised {type(cleanup).__name__}: {cleanup}")
        raise
    return await real_exit(uow, *args)
The queued-contender's post-exit publication gate remains AFTER actual exit and
its synchronization semantics must be preserved.

## Ordered TDD and verification plan

Final covering execution is shared, not duplicated: after all focused behavioral
GREENs, author static gates and self-review, freeze exact bytes and release the sole
Python/SQL lane to root. Root will run the complete70-module final union (which
contains every14-module covering path below) on those same frozen bytes while
independent review runs. Author may omit a duplicate14-module aggregate and must
label its full-covering status ROOT PENDING rather than claim it passed. Root's
literal final outputs and source hashes become the covering evidence for both.
No required path/assertion/gate is removed and acceptance still waits terminal
full coverage and independent review.

Root preliminary source adjudication (2026-09-22): missing action_proposals table
must not by itself establish genuine legacy schema. Migration0004 creates this
table, and the existing real identity fixture applies0004. Verify any actual
pre0004 compatibility requirement; absent such a requirement, fail closed on
missing table while preserving absent-row unstaged enrollment. Add a private
synthetic-schema damage witness before the correction (rename/restore after the
owned scope exits, not destructive deletion). Existing test_enrollment_sql.py
directly exercises the modified public service and belongs in final coverage.
- [ ] I1: extend real connected diagnostic for direct create, staged cancellation,
  and public service request (real consumed context, both own/active scope as useful).
  Demonstrate RED on actual missing boundary before implementation; original create
  RED may be reused. Snapshot grant, prepared/action/history/enrollment/audit state.
  After rejection before consume, canonical same-grant path succeeds and records
  exact immutable decision. Preserve unstaged unit/integration compatibility.
- [ ] Implement I1 minimal port/adapter/wiring and caller fixtures, run focused GREEN.
- [ ] I2: extend real prepared-path tests: healthy replay leaves evidence byte-identical;
  missing/bad evidence reject without writes; original grant mismatch rejects even
  with validly signed wrong-grant evidence; local and external durable/finalization
  branches. New branch behavior must have real RED before code, not only fake-call
  counters. Existing unit calls can separately assert all three mandatory delegations.
- [ ] Implement I2 read-only method plus three callers and faithful fakes/decorator;
  run focused GREEN and explicit marker0 compatibility witness.
- [ ] Reader I1: first add behavioral RED for cancellation or primary abort while
  each real pre-exit wrapper is parked. Prevent a known buggy fixture from hanging:
  keep a rescue in the SAME owning task that delegates real exit if the wrapper
  skipped it; capture "exit was skipped" before rescue, then assert after cleanup.
  The RED must be an assertion failure, not an unbounded teardown hang. A shared
  wrapper extraction preserving old behavior is allowed before its behavioral fix.
- [ ] Fix both wrappers; prove forced cancel/abort, original primary preservation,
  cleanup-error note, same-factory reacquisition/closure, and original race assertions.
- [ ] Freeze exact changed paths. Run full covering modules once, not repeated full
  suite during each edit. Minimum covering union:
  tests/unit/identity/test_enrollment.py
  tests/unit/api/test_owner_mutation_coordinator.py
  tests/unit/actions/test_coordinator.py
  tests/unit/actions/test_external_coordinator.py
  tests/unit/actions/test_approval_history_coordinator.py
  tests/unit/actions/test_approval_history.py
  tests/integration/actions/test_owner_approval_final_boundaries.py
  tests/integration/actions/test_owner_approval_action_history.py
  tests/integration/actions/test_owner_approval_identity_history.py
  tests/integration/identity/test_production_container_wiring.py
  tests/integration/identity/test_enrollment_sql.py
  tests/integration/storage/test_owner_overview_snapshots.py
  tests/integration/storage/test_owner_approval_views.py
  tests/contract/test_dependency_direction.py
  Run with .venv/bin/python -m pytest <literal paths> -q --tb=short.
  Preserve all tests; report collection diagnostics if any rather than hiding paths.
- [ ] Ruff check and format --check exact changed Python paths; strict mypy six
  production files with fresh /private/tmp cache; report warnings/notes literally.
- [ ] Self-review requirements and smallest scope; frozen before-relative diff,
  full literal commands/results/TDD/final hashes and all handles in report.
  Report DONE or concerns, then root independent review and expanded final gate.
  No commit. No acceptance claim before independent correction review.

Root self-review: all three findings covered, legacy compatibility explicit,
no circular bootstrap, no source-body/history inference, old scope preserved.
Full Phase1 remains ACTIVE and incomplete; owner reads remain15/19 until acceptance.
