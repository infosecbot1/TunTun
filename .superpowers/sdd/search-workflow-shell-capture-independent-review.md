# Workflow shell — Spec Compliance

**✅ Spec compliant for the bounded 45-case checkpoint. Quality: Approved at source review.** No actionable source defect found. This is not approval of the whole workflow module, durable slice, Phase 1, deployment, or merge readiness.

## Strengths and checked contracts

- `tests/integration/search/test_search_status_workflow_shell.py:162` prepares the genuine capture inline in the owner task, with the same configured process lease/factory/database/epoch and real manager/tracker. Setup originals are separate from the observed shell originals. The actual context is passed to `begin` and deferred `decide`; no manual tracker admission, synthetic subject or positive sidecar is introduced.
- `test_search_status_workflow_shell.py:262` retains each observed native original in the owner task before caller entry/await. Its `run_sync` observer checks `None` results; the changed oracle callbacks do not export domain objects from the native worker.
- `test_search_status_workflow_shell.py:283` synchronously retains the actual `_request` result and cleanup-owner task before any caller wait. This preserves the actual task/error even when production `finish(CLEANUP_FAILED)` later clears `record.cleanup` and `record.lease`; no replacement cleanup task is invented.
- `test_search_status_workflow_shell.py:221` records errors by identity in both case and database custody. Finalization attempts original drainage and the real capture close, preserves an escaping primary, and otherwise raises the first cleanup error. Notes call `BaseException.add_note` directly under suppression, preserving the hostile primary-string/repr/note-hook oracles. No failure list is cleared and no cleanup receipt or successful completion is fabricated.
- `test_search_status_workflow_shell.py:540` correctly tests authority failure before status ownership, matching accepted `docs/superpowers/plans/2026-09-24-search-subject-binding-first.md:800`. It forbids begin/start/decision/failed entry, preserves exact context and exception identity, verifies unchanged SQL, and verifies real successful capture/session finish. The observation port returns no positive authority DTO.
- `test_search_status_workflow_shell.py:864` preserves the UNKNOWN/incomplete-commit oracles and separates the two actual UNKNOWN branches for child containment. Physical commit followed by delivery failure remains UNKNOWN; the actual original/permit stays retained, acknowledgment unresolved, and cursor unchanged. The child compares rows after the actual fault, not falsely against pre-commit rows.
- `test_search_status_workflow_shell.py:970` preserves the existing cancellation identity, original exit, lock release, read-only SQL, unchanged database/cursor and unretired closing-slot assertions. Moving the two close branches to the child probe does not remove those oracles.
- `tests/fixtures/search_workflow_shell_capture_probe.py:63` checks both UNKNOWN roots through actual case-close refusal, denied retry/mutation/read, unchanged post-fault rows and retained original identity. Its four scenarios preserve the exact database, capture, context, subject, tracker and process roots.
- `search_workflow_shell_capture_probe.py:112` checks each read-close owner's actual error object and `CLEANUP_REQUEST_FAILED`, then the actual distinct finish task's exact `SafetyBlockedError`. Both tasks/errors remain in the owning database lists in order. These are genuine task outcomes, not helper-created lookalike exceptions.
- `search_workflow_shell_capture_probe.py:163` scopes its expectation only around the actual database finalizer, then identity-checks that refusal and checks unchanged custody, engine/pool/factory/lease, no shutdown tasks, no factory closure and preserved SQL. The unchanged `_database_at` rejects sticky errors before initiating shutdown, disposal, deletion or lease release.
- `tests/integration/search/test_search_workflow_shell_capture_faults.py:19` communicates with and reaps the exact child PID, requires normal exit zero and matching PID/process-group diagnostics, treats timeout/kill as failure and checks retained scratch database evidence. A normal child exit proves containment, not successful in-process cleanup or permission to erase the retained evidence.

## Findings and limits

- **Critical:** none found.
- **Important:** none found in this bounded source scope.
- **Minor:** ROOT reports the inherited LangChain warning; this remains visible and is not a reason to suppress warnings or mutate dependencies here.
- **Explicitly unfinished:** `test_search_status_workflow_shell.py:583` keeps the two public start/decision selectors present without skip markers; this finite gate excludes them. Their old positive authority/order body is still stale and requires its separate genuine consent-bearing source rebase. The helper review below does not activate those callers automatically.
- Known failed-cleanup states remain sticky. The four child cases qualify their containment rather than claiming repair, receipt completion, answer readiness or a successful global/native cleanup barrier.

## Workflow evidence

- Read the complete proposal, SHA-256 `ea57172eeae4dbdd178d438067b1083ef3203873eddc1e3409071c55bc620603`, accepted Step 7, source diff against `.superpowers/sdd/workflow-shell-capture-before/test_search_status_workflow_shell.py`, and both new child files. The unrelated existing test-body assertions are preserved except the explicitly replaced stale authority ordering and extracted child oracle bodies.
- Focused unchanged-source checks addressed concrete risks: `_OperationHandoff._request`/`finish`/`_clean` for cleanup-object clearing and task/error ownership; `_database_roots` and `_database_at` for actual sticky refusal before disposal. No broad production review was performed.
- ROOT reports genuine missing-capture RED `23f6ff`, then ordinary gate `811c06`: **41 passed, 2 deselected, 1 inherited warning in 13.42 seconds**, exit zero. Its child gate `1fe3fa` reports **4 passed / 1 warning in 11.77 seconds**. These runtime gates preceded formatting; ROOT reports formatting `0a07ed` and Ruff on the five files `21f1ec` passed. The final combined post-format gate remains pending at this review checkpoint.

# Existing-adult helper — independent Spec Compliance

**✅ Spec compliant for the separate helper API checkpoint. Quality: Approved at source review.** This section covers the two appended APIs, four support tests and two later setup-fault child cases. It does not approve answer-fixture activation or held public workflow callers.

## Strengths and checked contracts

- `tests/fixtures/search_subject_capture.py:399` validates the caller's exact tracker/open privacy/process epoch and reads the existing scoped adult after consent setup. It performs no insert/grant, validates active adult/generation and decrypts the expected label, and retains the actual initial read original before entry.
- `search_subject_capture.py:434` registers custody before the first await. Setup exceptions are retained as the same object in the capture and database sticky list and re-raised with only a safe note. Early closed-privacy rejection happens before custody acquisition.
- `search_subject_capture.py:473` wires the exact passed profile service, consent-evidence service, privacy authority, factory and bridge into the actual production source. The exact provider context and source-produced subject are retained after identity/generation/class/household/session checks. `existing_search_subject_capture` delegates to the qualified close function and preserves primary exceptions.
- `tests/integration/search/test_search_existing_subject_capture_fixture.py:87` proves the helper rereads a current post-consent profile that differs from the stale seed object, creates no second subject/status/index row, rejects a copied provider context and retains exact process/source roots. Setup and subsequent capture-close reads leave every SQL table unchanged.
- `test_search_existing_subject_capture_fixture.py:184` calls the real source's `prepare` and validates its exact authority DTO against an actual HMAC-valid persisted cloud-reasoning receipt and the passed privacy receipt/session/turn. It does not use the answer fixture's synthetic `_Authority` as successful source evidence. The fixture's existing passkey/bootstrap and consent mutations supply those real scratch records.
- `test_search_existing_subject_capture_fixture.py:231` checks primary exception identity through real finish, while line 253 checks exact closed-privacy refusal without writes, new custody, new tasks or reset. The deliberately unused original answer-fixture admission is drained and retired before this helper opens its own new manager/session; no active captured session is borrowed or reset.
- Verified the entire original 396-line helper prefix remains byte-for-byte SHA-256 `9d7893e0021d07e3e3c4c2398810fe92876d230e50ff32fdd7e423045ce00329`, matching the saved beforeimage. Original seeding, old context manager and qualified close semantics are unchanged.

## Helper findings and evidence

- **Critical / Important / new Minor:** none found in the inspected helper source scope.
- Read only the required first 215 lines of `.superpowers/sdd/search-answer-capture-integration-proposal.md`, the complete helper delta and four-test module. Focused unchanged-source checks: actual production `prepare`/consent path to rule out fake authority, answer fixture's stored profile/grant setup to establish genuine consent provenance, and the reused terminal assertion helper to establish actual finish checks.
- ROOT reports separate missing-API RED `6fbc8c` followed by four support tests GREEN `52b091` in 3.42 seconds. Those are attributed ROOT results, not reviewer executions.

## Additional helper setup-fault review

- **✅ Spec compliant; Quality: Approved at source review.** No additional Critical, Important or Minor source finding.
- `tests/fixtures/search_existing_capture_fault_probe.py:71` causes the actual decrypted-label assertion to fail after the actual scoped profile read. Its proof checks the same read original, current encrypted adult, correct real label, no session admission and sticky retained setup exception; no expected-error helper substitutes for the failing preparation.
- `search_existing_capture_fault_probe.py:113` raises one retained sentinel only after the real profile service returns its adult projection. It checks exact sentinel identity, stored post-consent profile, actual active manager/tracker binding, source/provider identity and no completed capture. This deliberately tests a setup failure after session admission, independently from the earlier wrong-label branch.
- `search_existing_capture_fault_probe.py:38` checks the exact new custody object, terminal rolled-back initial original, empty caller-original list, absence of hidden lock/quarantine state and exact shared error identity. The `Profile` and `PersonaProjection` observations occur at their asynchronous service boundaries, not across the native `run_sync` result boundary.
- `search_existing_capture_fault_probe.py:191` executes the actual prior answer-fixture finalizer, then the actual database finalizer at line 204. Assertions outside expected-exception scopes verify exact sticky refusal, same roots, no shutdown, unchanged registration state and every SQL table unchanged. The admitted projection-failure session deliberately remains active through refusal; no teardown success is fabricated.
- `tests/integration/search/test_search_existing_capture_fixture_faults.py:17` waits for/reaps the exact normally exiting child, verifies its PID/process group, treats timeout/kill as failure and preserves the refused-finalizer database artifact. It proves only process containment of these setup holds.
- Read both complete added files and verified hashes: probe `98edc36514ce06c575eeb7cee9b9ec26036f00d2a4134f3fe0de795a50abb074`; parent test `e3a29621f2134cbe9470a97441169b61219b1e1f541c631be5528b7cb76c2cbd`. ROOT reports their formatting check `d0ec58` and Ruff `5af43b` pass. Their two child runtime outcomes remain pending at this review checkpoint.

# Review identity and execution limits

- Source hashes observed after ROOT formatting: workflow shell `ff1b2c5d690b646dcf69483a0653898295b3cb568004c29de7f9b38f3ffbf11b`; workflow child probe `e23c4c67f2c858a72b87e15f291debe6d86c9794d654257a1c2905f0b715679f`; workflow parent test `5a795184e777cba16590260552e321a7c882cc5300c55713da899a5d1d3866f9`; capture helper `1967d519e3debb8a412ae5c59e55142ca0bfcb80ecccad491eb5eb7e6db9ec45`; existing-adult support tests `a3cf2f896ed655c2684f6f8f184b34927b01a27031291d165cd5117839bd06fb`.
- No Python/project imports, tests, lint, formatting, dependencies, network, installed/native/robot actions or Git writes were run by this reviewer. Only this report was written, using `apply_patch`. Review followed requesting-code-review and the task-reviewer template; verdicts apply independently to their explicitly scoped source checkpoints.
