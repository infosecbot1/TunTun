# Owner prepared issuance checkpoint — 2026-09-20

Status: implemented, independently approved and root-verified. Phase1 goal remains active.

Authoritative worktree: live-cloud-production-composition, branch
feat/live-cloud-production-composition, HEAD f779ee813929fdcf142d4adc681d2704c83f3a09.
Preserve all existing dirty work; no staging/commits. The previous browser client /
download slice is accepted; do not redispatch it. UI recovery choice remains unanswered.

## Current task

Plan: docs/superpowers/plans/2026-09-20-owner-prepared-issuance-expiry.md.
Brief: .superpowers/sdd/owner-prepared-issuance-brief.md.
Implementer: owner_prepared_issuance_impl (gpt-6-astra, high), owns local.py,
owner_passkeys.py and their focused integration tests. Repository contract edits only
if required. Full report will be owner-prepared-issuance-report.md.

Pre-turn copies of six allowed existing files are preserved at
/private/tmp/tuntun-owner-issuance-before.uzIsJa. Generate the review delta against
these copies, not HEAD: those files already contained accepted uncommitted changes.

## Root evidence

Before new source changes, root ran:

```sh
.venv/bin/python -m pytest tests/integration/storage/test_production_owner_passkeys.py tests/integration/identity/test_local_authentication.py -q --tb=short
```

100 passed, one existing LangGraph pending-deprecation warning, 47.36 seconds.
PTY 24376 completed. No real databases, credentials, providers, hardware or network.

Root confirmed unchanged compatibility boundaries:

- Owner auth routes catch PermissionError and emit generic401 owner_auth_rejected
  with no-store. No new wire contract is needed.
- Confirmation HTTP payload is PreparedMutationConfirmationRequest, a subclass of
  BoundActionRequest; exact base-type rejection would break the route.
- SqlAdminSessionRepository.require_principal_in_uow currently rejects LAN mode and
  revalidates stored principal against current owner/subject/profile/session time.
  This repair must not enable LAN or change generic ceremony semantics.
- AsyncUnitOfWork.__aenter__ obtains the factory lock and starts BEGIN IMMEDIATE
  before returning. Final clock sampling after entry covers transaction lock delay.
- Existing prepared-action fixtures preserve a legacy conversation proposal branch;
  newer profile composition uses the explicit admin proposal branch. Prepared admin
  scope must match the principal; proposal binding.session_id must match the persisted
  proposal rather than universally equal principal.admin_session_id.

## Final verification and acceptance

- Independent review of owner-prepared-issuance-review-v1.diff: spec compliant,
  quality Approved, no Critical/Important/Minor findings. Reviewer confirmed unchanged
  repository scope/time, current-principal and snapshot checks; no outstanding caveats.
- Root reran both complete touched integration modules: **123 passed in75.81s**.
- Root adjacent selection: **204 passed in75.68s**:
  tests/integration/storage/test_owner_auth_persistence.py,
  test_owner_profile_mutations.py, test_owner_profile_results.py;
  tests/integration/api/test_owner_auth_routes.py, test_owner_profile_routes.py;
  tests/security/test_recovery.py, test_owner_auth_admission.py;
  tests/contract/test_dependency_direction.py.
- Combined final root evidence: **327 passing tests**. Each pytest selection retained
  the existing LangGraph pending-deprecation warning; no new warnings were hidden.
- Root Ruff check/format passed four files; strict mypy and compilation passed two
  changed production modules. Mypy notes existing unused platform config sections.
  Diff checks passed and index remains empty. No source changes after these checks.
- Only local.py, owner_passkeys.py and the production-owner integration test changed
  in this repair. Generic local-auth methods, repository contracts and identity tests
  retain pre-turn bytes. No commit or real-system action occurred.

The parallel budget audit completed and reproduced four cleanup_uses_task_fallback
failures in the unchanged restart runner. Its report is budget-task-factory-audit.md.
The separate restart-task-factory-fallback plan is next; do not redispatch this
accepted auth repair or the completed prepared-expiry work.
