# Borrowed-session capture Task 1 — final independent source review

## Spec verdict: PASS for the bounded record-free Task 1 source contract

Re-read the entire current helper append and all three new qualification files against the R1 plan, Task 1 brief, saved helper beforeimage, and native manager/coordinator seams. Both initial findings are closed; no new actionable source finding.

- **R1 closed:** `tests/fixtures/search_borrowed_capture_fault_probe.py:208-249` now wraps the installed sole allocation observer, delegates first, inserts exactly one duplicate of the real returned original, and returns it without raising the expected error. The unchanged helper entry witness at `tests/fixtures/search_subject_capture.py:1105-1110` detects multiplicity two. The test checks the actual caught AssertionError's type/args and identity in setup/database custody, both retained occurrences, and no native entry/outcome. Removing that helper witness would no longer satisfy this test. The scoped MonkeyPatch installation interception changes only this deliberately isolated allocation path, not SQL or cleanup results.
- **R2 closed:** helper lines `1462-1467` require the explicit context session's native ended and notified markers before custody removal. No lifecycle action is introduced. Probe lines `266-298` genuinely cancels the caller's turn, releases preparation, omits explicit end, and requires the actual helper refusal with exact first-error custody. It then calls real native end inside the still-active observation scope, checks True and both markers, and proves late completion cannot clear that first hold. The separate parent selector at `test_search_borrowed_capture_fixture_faults.py:76-77` adds this case without replacing the original six or either constructor-fallback case.

Native `SessionManager.end_context_session` marks ended in its finally block and notification marks notified before invoking handlers. Accordingly, the accepted caller contract still requires observation through native end and propagation of its result/error; markers are not standalone proof after swallowed errors. The positive caller and new child retain that scope. Task 1 does not authorize callers to swallow lifecycle errors or synthesize markers.

The complete append retains strict correlated native roots and preflight affinity without ownership replacement; sole synchronous pre-entry setup insertion; separate setup/operation inventories; real encrypted SQL and source/provider preparation; explicit producer-only release; actual returned task registration at native manager/barrier/reconciliation seams before waits/removal; native auxiliary/body outcomes; and sticky original/error/database custody. The real direct-Task fallback is retained, while inline cancellation after both constructor failures retains both errors and refuses missing manager-task evidence. Close remains record-free and cannot infer authenticated status completion from an idle session.

## Quality verdict: PASS for the reviewed scope

No outstanding actionable quality findings. The fixes are narrow and preserve prior assertions. The child protocol still requires actual database finalizer refusal with the identical first error, unchanged inventories/roots, exact JSON PID/PGID, normal zero exit and completed reap; timeout/forced termination is failure. No stubbed manager, fabricated finalizer result, deduplication, reset, source replacement, or cleanup success claim was added. Primary preservation and exact native error/result handling remain unchanged.

## Evidence and limits

Source-only review; no runtime/import/test/lint/format/Git/network action by this reviewer. Read ROOT's raw `.superpowers/sdd/search-borrowed-review-red-terminal.json`: `914407` shows corrected duplicate PASS and omitted-end FAIL at the expected close (`DID NOT RAISE RuntimeError`), not import/collection failure. ROOT reports no-cache Ruff/format `1088d0` passing. The final 20-case matrix was ROOT-owned and pending when this source report was written; this verdict does not invent its outcome or waive regression gates.

Task 1 acceptance does not activate the five native callers, implement non-None record/slot terminal proof, or approve Gate B. Those remain separate releases. The accepted helper prefix is byte-identical: its first 39,098 bytes and saved beforeimage both hash to `a80e9f94b55926692d0b05f18d44e9b1ea7e3fe47535c4d0853d1489f4d6182b`; the beforeimage comparison contains only an append.

Independently checked reviewed SHA-256 values:

| Path | SHA-256 |
| --- | --- |
| `tests/fixtures/search_subject_capture.py` | `ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759` |
| `tests/integration/search/test_search_borrowed_subject_capture_fixture.py` | `2c8d05fdad128bd9452d41aa4bd9f0a27335a75404f3c3b15f7e48b0d9f05f42` |
| `tests/fixtures/search_borrowed_capture_fault_probe.py` | `eed8a83602e0ce9a27aecbb77e7f59c83457f5112b75095d2a1e279d7bbbf447` |
| `tests/integration/search/test_search_borrowed_capture_fixture_faults.py` | `bdccb5c08e79e28772e8acc6921b2e74031ef9e52d34da9c98f12adce7244d29` |
