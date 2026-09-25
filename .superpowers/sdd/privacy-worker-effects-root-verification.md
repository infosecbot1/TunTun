# Privacy worker audit replay root verification

## Final acceptance — 2026-09-21

Accepted SOURCE/OFFLINE only, uncommitted. Corrected root30228 terminated exit0:
278 passed,3 inherited warnings,29.96s across14 suites. Root read terminal output
and independently parsed JUnit:278 tests,zero failures/errors/skips. No root process
remains live; never restart17243/30228. Final command:

```text
.venv/bin/pytest tests/unit/audit/test_privacy_receipts.py tests/integration/privacy/test_post_response_audit_replay.py tests/unit/privacy/test_post_response_job_repository.py tests/unit/privacy/test_post_response_worker_supervisor.py tests/unit/privacy/test_component_ack_adapters.py tests/unit/privacy/test_authority_store.py tests/unit/budget/test_privacy_reconciliation.py tests/unit/audit/test_chain.py tests/integration/audit/test_concurrency.py tests/integration/test_usage_view.py tests/integration/test_operational_sql_views.py tests/security/test_audit_tamper.py tests/security/test_privacy_gate.py tests/security/test_privacy_end_to_end.py -q --tb=short --junitxml=.superpowers/sdd/privacy-worker-effects-root-final-v2.xml
```

Root Ruff check/format all5 source/test files passed; strict mypy both production
files passed with inherited unused platform-override notes. Warnings are LangGraph
pending deprecation, preimported provider_routes pytest assertion-rewrite warning,
and audioop deprecation. They were neither introduced nor suppressed by this task.

Task1 and Task2 independent Spec/Quality Approved,no Critical/Important findings.
The source review's legacy immutable-mutation coverage suggestion was addressed
test-only with9 negative cases and1 explicit original-v1-created_at compatibility
case,44 unit passes. Final fresh reviewer privacy_audit_final_review approved the
whole final-v2 increment with no remaining findings. It checked unchanged worker,
repository,ledger,UoW and retention consumer boundaries. All cross-task obligations
are resolved for the audit-only prerequisite.

All7 final-v2 hashes matched after terminal gate. Preservation:all366prior dirty
paths byte-unchanged;7 newly dirty paths,total373; HEAD remains
f779ee813929fdcf142d4adc681d2704c83f3a09,index empty,diffcheck clean.
Final-v3 changes only14 acceptance checkboxes in2 spec/plan documents; all5
source/test hashes are identical to the reviewed/tested final-v2,all7current hashes
verified. No source edits followed the final test or review.

The actual worker now calls the genuine audit row API and can recover after audit
commit but before its own fenced marker. New immutable request records and exact
bounded old-record replay preserve history. This does not implement budget drains,
global reconciliation, transport completion, production enablement, privacy GET
or home acceptance. Owner reads remain13/19.

Next concrete repair has root-reproduced coordinator ordering and failed-empty-
join bugs; read privacy-quiescence-root-reproduction.md and main-read
privacy-turn-drain-repair-plan-input.md. No coordinator source has changed.
Full Phase1 goal remains active. Previous goal turn yielded terminal verification
evidence; this continuation closed prior acceptance and implemented/reviewed/tested
this actual prerequisite. No Git/install/live authority.

LATEST root17243 TERMINAL exit0:14suite combinedgate268pass3inheritedwarnings
24.70s. JUnit independently parsed0fail/errors/skips;7final-v1 hashes checked.
RootRuff/format5 and strictmypy2 pass. Task1/2independentSpec/QualityApproved/noC/I.
Minor legacy immutable-mutation test matrix being added test-only by sameTask1
owner; no production edits. Finalwholeincrement acceptance/review stillpending.
Rootno process live. PreviousLIVEentries are historical; do notrestart17243.

Post-gate verification while the authorized test-only follow-up was being edited
found6of7final-v1paths unchanged and only the owned unit test changed. This is not
a final hash match for the amended packet; fresh final-v2 packet/gate is required.

In progress,2026-09-21. No increment acceptance yet.

## Current-state and baseline

Main reread audit adapter, mutable payload commitment, worker concurrent effects
and marking, actual repository claim/recovery/fencing, existing audit fixtures.
Root79664 used real private migrated SQLCipher and existing adapter:
initial claim had transport/budget false/None; first audit committed; same
immutable job then advanced both true/exact UUIDs; second append raised
PermissionError privacy_audit_receipt_binding in _require_audit_body_matches_claim.
Terminal exit1. This establishes source-reported retry hazard with actual I/O,
not installed data or a fabricated successful receipt.

Root40807 baseline: .venv/bin/pytest tests/unit/audit/test_privacy_receipts.py
tests/unit/budget/test_privacy_reconciliation.py
tests/unit/privacy/test_post_response_worker_supervisor.py -q --tb=short
Terminal63passed1inheritedLangGraphwarning3.81s.

Unique privacy-worker-effects baseline contains366prior dirty paths. Linked
worktree(no superproject) reverified; no AGENTS.md found in workspace. Prior native
admission increment accepted, allsource unchanged from its reviewed finalv2.

## Task2 test-first

Root owns only new tests/integration/privacy/test_post_response_audit_replay.py.
Actual worker/repository/audit ledger/UoW; other effect ports explicitly synthetic,
no pending hardware components. These tests establish audit replay/lease ownership,
not production budget or transport completion. Worker heartbeat uses event-blocked
test clock; test time advances explicitly for lease recovery.

Root97290 initial integration gate:3failed1passed1inheritedwarning1.54s.
Failures show missing append_privacy_once(row,key) prevents audit creation and
recovered-claim processing. Direct row call gives AttributeError. This is interface
RED, not new replay proof; behavioral replay RED is root79664 and Task1's new
regression. The immutable-mismatch test happened to pass before row API existed;
it is not accepted as worker integration evidence until the repaired full suite.
Ruff format applied, one latent test helper call corrected to pass required now
to repository.has_outstanding_jobs. Added direct immutable-binding denial assertion.

Task1 implementer active. Root tests/statics/fullreview/preservation pending.
