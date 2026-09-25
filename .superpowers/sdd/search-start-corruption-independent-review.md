# Independent start corruption oracle review

Spec verdict: PASS. Quality verdict: PASS. No actionable findings in the narrow source delta.

Reviewed the exact patch, saved beforeimage, current caller and actual repository/subject-binding precedence. The actual diff changes only the expected exception for `kind in {"turn", "admitted"}` in `test_independent_corruption_rejects_exact_replay_without_repair` and adds exact type/args checks. All seven parameter IDs, corruption writes, read-only tripwires, SQL assertions, full snapshot equality and cursor equality remain. The five other corruption kinds keep their original conflict/source-unavailable exception gate. No production change is present in this patch.

The distinction is supported by native code: `SqlSearchStatusRepository.verify_started_in_uow` calls `_household` before comparing the retained admission tuple. `_household` invokes `_require_subject_binding` on the parsed current row; `SqlSearchSubjectBindings.require` authenticates the sidecar and checks both its turn and admission time against that row. Changing either current-row field therefore reaches exact `PermissionError("search_operation_subject_unavailable")` before the later replay tuple-mismatch check. This is a specific earlier rejection, not weakened acceptance of arbitrary errors.

At `tests/integration/search/test_search_status_start_replay.py:580`, the conditional expected class remains narrowly tied to those two corruptions. At line 593, assertions outside the expected-exception scope require exact `PermissionError` and exact args. The scope itself contains only the real read; proof assertions cannot be swallowed.

Verified SHA-256 values:

- Current start module: `b93b2ddaf9813ab17f01372f2fd05f00e0aedf67f34e1308a54ba255c1c056d2`.
- `.superpowers/sdd/start-corruption-before/test_search_status_start_replay.py`: `d7c0ec6509ae32f0ddfbaad16a36feaf262c0485755d981ef05bfbd82babc5d6`.

ROOT reports full-start baseline `6d7a29`, session `94056`: 32 passed, two failures (`turn`, `admitted`), one known UNKNOWN deselection; both failures expose this authentic binding error and native cleanup succeeds. Those are supplied ROOT results. Verification session `77092` was live at assignment; no outcome is inferred. The separate UNKNOWN containment proposal and prior closing repair are unchanged by this review.

Only read-only source/diff/hash checks and this report write were performed. No Python execution/import, runtime/test, lint, format, Git, network, installed-state, or subagent action.
