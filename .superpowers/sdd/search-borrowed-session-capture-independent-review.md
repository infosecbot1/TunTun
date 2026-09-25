# Borrowed-session capture Task 1 independent review

## Spec verdict: changes required

Reviewed the complete append and three new qualification files against the frozen R1 plan (`e8a47028f77635bbd13af4192b8b080729af2c878c769f3870486e7789aaadfc`), Task 1 brief, beforeimage comparison, and named native session/coordinator/task seams. Exactly two actionable findings remain.

### R1 — P2: duplicate-original child does not exercise the helper guard

`tests/fixtures/search_borrowed_capture_fault_probe.py:204-230` creates its own assertion object and raises it from its own `__aenter__` wrapper after inserting the duplicate. The helper's actual entry witness (`tests/fixtures/search_subject_capture.py:1105-1110`) runs first, observes multiplicity one, then delegates to that wrapper. Thus deleting the helper's multiplicity check would leave this child passing. This is a qualification defect, not evidence that the present helper guard is wrong.

Inject the second reference after the installed sole factory appender returns but before the helper entry witness executes. Let the genuine helper raise its own error; assert that exact object is setup/database custody's error, two references remain, native entry never begins, and the real database finalizer refuses with the same first error. Preserve normal child termination and do not deduplicate or substitute a probe-raised success/error witness.

### R2 — P2: close accepts an explicit context session that was never ended

`tests/fixtures/search_subject_capture.py:1456-1461` proves no active turn, operation, context lease, or ending work, but never proves that the borrowed explicit context session ended. Native `SessionManager._cancel_and_finalize` only sends context-end notification for one-turn contexts (`apps/core/src/tuntun_core/services/sessions/manager.py:331-355`); native `end_context_session` is a separate caller-owned action (`:360-378`). After genuine explicit-context turn cancellation and producer release, the current close predicates can succeed without that action and remove custody at helper line 1481. This violates the plan's line 79 ordering. The positive test always calls native end at `tests/integration/search/test_search_borrowed_subject_capture_fixture.py:278-279`, so it masks the omission.

Add a contained omitted-end case that performs genuine cancellation/release and expects a real close refusal, without manufacturing an error. Then narrowly require the applicable native context-end state before custody removal. Keep observation through the caller's actual `end_context_session` call so an escaped native error is retained; native ended/notified markers alone are not success evidence if the operation raised. The helper must verify, never initiate, caller lifecycle. A later genuine end must not erase the first refusal or release sticky custody.

## Quality verdict: changes required, bounded to R1/R2

No additional actionable source finding in this four-path review. The append otherwise preserves the accepted APIs byte-for-byte; separates setup and operation inventories; retains actual originals before entry and owner roots before native awaits; uses passive identity/affinity preflight; and does not replace admission, manager, coordinator, tracker, authority, or database source. Real producer release remains separate from caller cancellation.

Cleanup observation registers actual returned native manager/barrier/reconciliation tasks at their owning seams before waits/removal, retains auxiliaries and constructor errors, observes task results, and keeps intentionally cancelled body tasks out of the database-success list. The returned direct-Task fallback and unsupported inline-after-two-failures cases are distinguished: inline success cannot invent manager-task evidence or clear either construction error. Pending originals, native failures, and late completion retain sticky errors and roots. Record/slot-bearing close is refused; no five-caller activation or Gate B acceptance is implied. Parent containment requires matching JSON PID/PGID, exit zero, and completed reap; forced termination is failure.

## Evidence and frozen scope

Source-only review: no imports, runtime, test/lint/format commands, Git mutation, or source edits. ROOT reports first focused GREEN `235e80` (1 pass) and initial full matrix `822814` (19 passes); these are ROOT-reported results, not independently executed verification, and do not discharge R1/R2. This report covers the initial four-path freeze below; ROOT's subsequent probe/parent test revisions are outside this review and require re-review.

The first 39,098 bytes of the helper match its beforeimage SHA-256 `a80e9f94b55926692d0b05f18d44e9b1ea7e3fe47535c4d0853d1489f4d6182b`; the comparison contains only an append. Independently read final reviewed SHA-256 values:

| Path | SHA-256 |
| --- | --- |
| `tests/fixtures/search_subject_capture.py` | `516619bcdbddd3f113d79c242308dfb6e58aaf1ebfffc016aee05cffaad03d97` |
| `tests/integration/search/test_search_borrowed_subject_capture_fixture.py` | `2c8d05fdad128bd9452d41aa4bd9f0a27335a75404f3c3b15f7e48b0d9f05f42` |
| `tests/fixtures/search_borrowed_capture_fault_probe.py` | `02b5099e246e96959187b5bb2e6428b40b202002ca98a95bc1051484cecb68b3` |
| `tests/integration/search/test_search_borrowed_capture_fixture_faults.py` | `0a674adece4c244a4acfece93d2977b15ee2c6ed5a62fb5c3206e48653b779e8` |
