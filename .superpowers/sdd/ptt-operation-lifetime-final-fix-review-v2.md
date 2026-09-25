# PTT operation lifetime — final fix review v2

## Verdicts

**Spec: pass for the bounded fix-v2 delta. Quality: pass for the bounded fix-v2 delta.**

The sole Important issue in final-fix-review-v1 is resolved on the exact reviewed
hashes. No Critical, Important, or Minor finding remains in this bounded scalar
precedence change. The other three files retain their reviewed fix-v1 hashes, so
the prior no-finding transport and nested-disposition assessments remain applicable
within their recorded scope.

This is not acceptance of the entire connected increment. The separate bridge
Task6 and installed teardown race are outside this review. Root retains the full
gate, original-914-ID audit, immutable405 preservation audit, and final integrated
acceptance. Nothing here qualifies full Phase 1, global privacy, or home/live use.

## Resolution and preservation

`deadlines.py:1042` adds an optional private `primary_error` argument to `_discard`.
The initial-clock handler passes the exact `admission_error` at `:1279`. When
actual discard task creation fails, `:1120–1125` first preserves an already-claimed
owner cancellation, then preserves the original scalar error, then propagates
the factory exception when neither precedence rule applies. The original
unstarted-operation disposal occurs in the existing helper failure path before
this selection. There is no retry, factory bypass, extra task, or changed
non-scalar/successful-disposal policy.

The new regression at `tests/unit/poc/test_session_deadlines.py:339` uses the real
guard, tracker and rejecting loop factory. Its six cases combine ordinary,
scalar and `CancelledError` factory rejection with and without actual owner
cancellation. Assertions require exact scalar identity or the genuine owner
cancellation message, one factory call, closed original frame, no coverage fault,
and a qualified drain after sealing and body closure. Cleanup restores the real
factory and the cancellation count. These cancellation controls specifically
exercise cancellation requested by the initial clock before `_discard` claims it.

Independent reconstruction and comparison against fix-v1 found:

- Only `deadlines.py` and its unit test change in the five-path manifest.
- The production delta is four added lines: parameter, two-line precedence
  selection, and exact caller forwarding.
- The test-file delta is one insertion of 59 lines. No prior byte sequence was
  removed or replaced; an AST comparison also found zero changed or removed
  existing top-level definitions. One parametrized test adds six cases.
- `operation_tasks.py`, the real OpenAI transport/factory, and its unit test retain
  exactly the fix-v1 hashes. No scope or assertion relaxation was identified.

## Independent verification

Workdir:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

Read the complete appended scalar-fix report, the current source/test delta, the
v1 finding and its required disposition, and both fix manifests/packets. The
separate unfinished Task6 was not re-reviewed. A second read-only review of the
bounded delta found no new regression and confirmed the test oracle checks
substantive outcomes.

1. Independently verified every current fix-v2 manifest entry:

   ```sh
   jq -r '.[] | "\(.sha256)  \(.path)"' .superpowers/sdd/ptt-operation-lifetime-final-fix-v2-hashes.json | shasum -a 256 -c
   ```

   **All five OK; exit 0.**

2. Reconstructed fix-v1 `deadlines.py` from its frozen unified packet and immutable
   review-before file, then asserted its exact SHA-256
   `6ae6e567798d1f3dc39df6fe636acba51a9ff8f146b8be23d647e12e68f22be3`.
   An in-memory import finder loaded only that prior module; current production
   and test files were not replaced. Ran `pytest.main` with these arguments:

   ```text
   -q tests/unit/poc/test_session_deadlines.py -k initial_scalar_clock_error_precedes_discard_factory_rejection --tb=short -p no:cacheprovider
   ```

   **Independent RED: 3 failed, 3 passed, 211 deselected; exit 1.** The three
   no-owner-cancellation cases failed because the exact secondary factory error
   escaped. All three actual-owner-cancellation controls already passed. This
   independently confirms the reported RED cause against authentic fix-v1 code.

3. Ran current sources with the new six cases and three prior precedence controls:

   ```sh
   .venv/bin/python -m pytest -q tests/unit/poc/test_session_deadlines.py -k 'initial_scalar_clock_error_precedes_discard_factory_rejection or initial_clock_scalar_fatal_precedes_operation_disposal or guard_discard_factory_rejection_preserves_original_cancellation' --tb=short -p no:cacheprovider
   ```

   **Independent GREEN: 9 passed, 208 deselected; exit 0.**

4. Independently inspected the saved covering-suite JUnit at
   `/private/tmp/ptt-operation-lifetime-final-fix-scalar-precedence-20260921.xml`:
   **474 tests, 0 failures, 0 errors, 0 skipped.** The fix worker reports the
   corresponding four-suite command as 474 passed, one inherited warning, exit 0.
   This reviewer inspected that saved evidence and did not rerun the covering
   suites, installed suites, or full gate.

5. Fresh independent statics:

   ```sh
   .venv/bin/ruff check apps/core/src/tuntun_core/services/poc/deadlines.py tests/unit/poc/test_session_deadlines.py
   .venv/bin/ruff format --check apps/core/src/tuntun_core/services/poc/deadlines.py tests/unit/poc/test_session_deadlines.py
   .venv/bin/mypy --strict apps/core/src/tuntun_core/services/poc/deadlines.py
   ```

   **All exit 0:** `All checks passed!`, `2 files already formatted`, and
   `Success: no issues found in 1 source file`.

The inherited LangChain pending-deprecation warning and unused macOS mypy override
note remain disclosed. No production/test edit, Git write, install, network,
provider/device/SSH/browser, credentials/Keychain, or installed database action
was performed. This uniquely named report is the only authored file in this
review. Existing venv tools and private synthetic fixtures were used.

## Reviewed SHA-256

```text
eee912a80b9f02e57946d27901ec5cbd6f6235fa7b6ee1b427b206de830d4cdf  apps/core/src/tuntun_core/services/poc/deadlines.py
3a95288342b523d32c87ea19686903124d7e6387ab2ba17dea24e512b9515663  apps/core/src/tuntun_core/services/poc/operation_tasks.py
56a6cc063a4849b6d45b6704b5fe91afac91ab38e5e4bd5132d9461f39a87094  apps/core/src/tuntun_core/adapters/openai/poc_voice.py
189b7f35bcb5010e7433e3a58001255926a6efa79f44efbcc811c07fd196a4d7  tests/unit/poc/test_session_deadlines.py
32bb7b7f96f88fc05a001cbf2f75db25bc6976a489c530ee54ac4c1ded41d061  tests/unit/poc/test_openai_poc_voice.py
aed3633005d7b9b2bb6b9fe985e0c197135ec8f1f81dc386b74922179f05b689  .superpowers/sdd/ptt-operation-lifetime-final-fix-v2-diff.md
1bd99a4c321e703e51f4c616f29207388022e95ff26be43e09d1c00eea190e3b  .superpowers/sdd/ptt-operation-lifetime-final-fix-v2-hashes.json
```
