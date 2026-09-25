# UNKNOWN entry containment — independent source review

Spec verdict: PASS (source gate only).

Quality verdict: PASS (source gate only).

No blocking or nonblocking source defect found in the authoritative two-file patch. This is not runtime acceptance, successful cleanup proof, or authorization to change native behavior.

## Scope and frozen evidence

Read both released briefs, ROOT source report and fixture report, and the entire 577-line source-review patch. Independently checked:

- Patch SHA-256: `02ebf8974a9dfc4554ef3d705f13d4a0a6bb69e3592c4dc5bff4843cb72e7692`.
- Caller SHA-256: `267829776a8c5ef427d2e62dc307f15ef951f577a8abd793509876b97d3f7a20`.
- Fixture SHA-256: `0a51a97dfb01bbab36c6c6d9e06b4f7f7dfd34cb8618a7f3f4b2a2cc3be297f0`.
- Manifest SHA-256: `d1a0ba1d7cfd691715831d93acd4dcb0910239acd5535692bc759df7a6d2cece`; all 58 listed source checks returned OK.
- Saved beforeimage and existing reconstructed caller both hash to `234265dec686be50c6c0e8e6c5cda53caf52a792e42f356ca2f5afed5b1d1b8a`. Read the three-edit inverse map and reconstruction function; their scope matches the three caller diff hunks. Did not execute the reconstruction script.

The fixture report's earlier `92dbbf...` hash describes its pre-format transcription. This review binds the final `0a51a97...` bytes reported by ROOT and independently verified above, not that earlier version. The prior plan review's approval was not treated as evidence of source correctness.

## Spec assessment

1. **Original UNKNOWN body retained.** `tests/integration/search/test_search_owned_route_entry_faults.py:43-45` adds the dedicated launcher import, `615-629` adds the public child wrapper/private body and optional evidence connection, and `702-772` adds the final guarded passive snapshot. The original commit injection, transaction assertions, pending-owner probe and read-only SQL checks remain at `630-701`. The patch removes no original body assertion or SQL statement. The evidence block reads already-terminal results and existing identities; it does not acknowledge/replay UNKNOWN or alter the attempt.

2. **Dedicated child and bounded existing launcher.** `tests/fixtures/search_route_entry_unknown_capture_probe.py:17-21` selects only `unknown_commit` through the accepted launcher. The module's runtime dependencies remain local to `_probe` (`24-46`), including `_same_items`. The shared launcher and generic probe are unchanged. The existing launcher checks child exit status, exact scenario/PID/process-group JSON and preserved database path; the child emits its receipt only after `_probe` completes (`398-404`).

3. **C, cancellation and E remain distinct.** Fixture `86-117` binds the actual cleanup owner and settlement to the same native `_Result`, whose error is the body `_EntryFault` C. The producer cancellation has its exact separate identity and one opaque note. Fixture `343-348` proves error inventories empty before invoking the saved genuine close. Fixture `373-384` requires the outward E to be exactly the expected RuntimeError and the sole object in both close/database error inventories; E cannot be C or the producer cancellation. No fixture path inserts C, fabricates E, or creates a manager error/task.

4. **UNKNOWN custody and inventory semantics are explicit.** Fixture `123-175` requires the same original, native UNKNOWN outcome, nonzero matching UUIDs, all six attempt flags, retained proof identities, revision-4 closing candidate and separate settled route-removal future. Fixture `177-222` preserves lease/cleanup/producer, CLEANING phase, no finish/retirement/acknowledgment and the revision-3 reserved installed cursor. Fixture `224-256` checks distinct owner/adapter/setup lists, disjoint native originals and the correct `(committed, unknown)`, `(committed,)`, `(committed, rolled_back)` outcomes. The separate read original is checked as rolled back and terminal. UNKNOWN is never passed through a generic committed/rolled-back-only predicate.

5. **Genuine normal-close refusal and genuine finalizer.** Fixture `302-348` forwards the normal `primary=None` close once after body/harness completion. Fixture `350-371` catches only to retain evidence and restores the patched close; `386-395` invokes the actual database context's normal-exit finalizer once outside that catch, requires it to raise the identical E, and repeats all domain/root/error checks. This respects the accepted refusal boundary rather than claiming session/database cleanup.

6. **Custody remains checked after both refusals.** Fixture `258-300` retains graph identities, active admission, held process/database roots, absent finish task, no additional cleanup tasks/shutdowns, no body/session release, and unchanged actual registration-closed value. Strong references are retained in `_PROBE_ROOTS` (`48-61`, `371`, `394`). No destructive recovery, attempt clearing, release, replay or replacement task is added.

## Independent quality checks against unchanged source

- `_entry_case` (`test_search_owned_route_entry_faults.py:199-269`) calls the original factory, retains the actual cleanup task, unwinds local patches before capture close and records harness completion. `_real_route` (`test_search_route_persistence.py:1201-1221`) retains distinct owner/adapter inventories and closes those originals before the owner's outer capture unwinds. `search_status_owned.py:166-169` confirms the lifecycle original is also appended to the owner's inventory, explaining the intended alias without list aliasing.
- `search_subject_capture.py:304-330` checks pending route removal before body release or task construction (`332-359`). Its real exception handler appends the same error to both inventories and rethrows for `primary=None` (`366-375`). The unchanged context manager defaults `primary` to None and invokes the current close function (`389-396`). Thus the observer's delegation reaches the actual refusal and the expected error cannot merely stand in for a suppressed body error.
- `_database_at` (`test_search_status_budget_writes.py:121-164`) checks additional cleanup errors before any factory close coroutine/task, engine disposal, unlink or lease release. Since the new probe invokes normal `__aexit__(None, None, None)` after leaving the close catch, its finalizer must surface E rather than suppress it under an already-active exception. Repeated `_database_roots` checks (`search_capture_fault_probe.py:39-51`) include original pool/factory/lease identity, no shutdown, open factory state, path existence and held lease.
- Native `operation_handoff.py:608-620` suspends the producer body and settles the producer signal; `_clean` at `778-843` resumes the lease, sets CLEANING, faults and attempts finish. `finish` at `578-588` returns immediately on a pending status before mutation/release (`589-605`). Native `status_writes.py:1824-1839` returns the retained route-removal settlement even when it is done. These paths support the probe's distinct native-cleanup-versus-capture-close expectations without modifying them.
- Native `async_unit_of_work.py:675-678` closes registration on factory allocation. The probe correctly snapshots and compares the actual flag instead of assuming it was initially open. Setup originals are supported by `search_subject_capture.py:205-240,253-290`; reservation ownership is supported by `guard.py:564-579` and `search_status_owned.py:166-169`.
- The proof/graph/outcome identity checks use the existing pure `_same_items` (`search_answer_direct_capture_probe.py:73-75`). Broad BaseException catches cannot convert an arbitrary error into a pass: completion flags, exact error type/message, cross-inventory identity, native state and the second finalizer refusal all remain mandatory afterward.

## Runtime requirements still unverified

The supplied actual RED is `.superpowers/sdd/search-route-entry-unknown-baseline-terminal.json`, SHA-256 `4054e56f65b9db37766f04728c1a966ebd17deaddb34237154b1d848b0dcfa54` (reported exit 1, one failure and one teardown error). This review does not reinterpret it as a positive result. Ruff/format success and prior control acceptance are ROOT-reported, not rerun here.

ROOT still needs the frozen-source UNKNOWN singleton GREEN, followed by the specified ten positive control groups totaling 72, with terminal results and unchanged source checks. The target is 73; no such result is asserted by this report. Child completion/timing, SQLCipher transaction behavior, exact native error identity/order, all fixture predicates, preserved scratch custody and absence of unintended runtime side effects require those executions. Even passing containment tests would not establish successful session/database cleanup or broader production/home/phase acceptance.

Review actions were limited to source/artifact reads, line inspection and hashes. No imports, runtime, test execution/collection, lint/format, Git, installation, network, native/installed database operation, authentication, robot, VPN or deletion was performed. Only this report was written.
