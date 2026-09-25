# Local mutation capture integration report

## Scope

- Changed only `tests/integration/search/test_search_status_mutations.py` plus this report.
- Consumed the existing `tests.fixtures.search_subject_capture.search_subject_capture` helper unchanged.
- Did not edit global helpers, database code, production modules, or shared-owner worker files.

## Source checkpoint

- Recorded pre-change source: `.superpowers/sdd/local-capture-before/tests/integration/search/test_search_status_mutations.py`
- Verified pre-change SHA-256: `7426eb559f661304cf2ed93f88b395b51fadce5f77f7c1ae159a20bf263b297f`
- Initial local-capture source SHA-256: `b155f2945dd2032f93ad869c73aa64da25d40b721253953862ae8c0b1838cbf6`
- ROOT-formatted source before the covering fix SHA-256: `64133e94e6b4ba5d97017f4cb599143be867764d1debffdba3ef6c078bd93928`
- Covering-fix source SHA-256: `f1dc7168de172e642e14504f0342538f60632d3b2c5a923e9a7b2a0a7cca2530`

## TDD evidence

ROOT supplied and owns the genuine pre-change RED checkpoint:

- Baseline: `23314e`
- Failure: the positive allocation test stopped at the intended `search_subject_binding_required` boundary.
- Result: `1 failed, 1 warning in 0.67s`, with no cleanup failure.

ROOT then supplied the covering RED from terminal `67514c`: the combined run reached 91 passing cases before `test_start_rejects_retained_new_index_without_valid_owner[absent]` failed. The mandatory subject-link reader correctly raised exact `PermissionError("search_operation_subject_unavailable")` before the older unbound fixture could reach its expected `SearchStatusSourceUnavailable("coverage_mismatch")` owner check.

No local runtime command was authorized for this source-edit task, so the supplied ROOT RED was used as the test-first checkpoint and no GREEN claim is made here.

## Implementation

- Converted the local owner fixture to an async context manager backed by real provider/session capture.
- Passed the captured provider context to `_OperationHandoff.begin` and retained the real captured subject.
- Retained every owner-bound native `AsyncUnitOfWork` original through `_owned_original`; standalone snapshots and adversarial SQL paths retain their native factory usage.
- Converted exactly 29 owner context statements containing 30 owner invocations to `async with`, including the nested same-household owner and the two-owner parenthesized statement.
- Added the authenticated subject-binding observer assertion, including key, turn, verified kind, subject, generation, profile class, process epoch, admission time, exact one-row cardinality, transaction completion, and no-write checks.
- Updated the positive allocation assertion to allow only the household/current/subject-binding writes, require exactly one new subject-binding row, and verify it through the authenticated repository boundary.
- Renamed the original three-case raw retained-index test to identify its unbound-link oracle and assert the exact `search_operation_subject_unavailable` `PermissionError` before owner validation.
- Added two authenticated retained-index cases. Each starts a genuine first local owner at sequence 1, verifies its sidecar, corrupts only negative retained metadata while preserving the sidecar bytes, and uses a genuine second same-household local owner to assert exact `coverage_mismatch` rejection for the behind and active-unowned states before missing-route lookup.
- Preserved the existing denied, rollback, all-table equality, financial, and adversarial checks.

## Source-only self-review

- The saved pre-change image hash matches the brief.
- Structural inspection found 30 direct `async with _owner(...)` lines plus one parenthesized `async with (...)` statement, for 31 statements and 32 owner invocations after the two new genuine-owner contexts.
- Structural inspection found no remaining synchronous `with _owner(...)` statement.
- The five explicit owner-bound allocations and the two owner-bound context allocations now use `_owned_original`.
- `Iterator` and synchronous `contextmanager` imports were removed; `AsyncUnitOfWork`, `SearchSubjectSnapshot`, and `search_subject_capture` imports were added.
- Diff review against the saved pre-change image shows only the requested local-capture integration changes in the owned test module.
- The covering fix fabricates no subject sidecar, MAC, route source, or terminal proof; the retained reserved row uses the genuine first owner key, turn, and admitted time, while current/pointer corruption is explicit and transactionally isolated.

## Gates intentionally unrun

Per the source-edit-only authorization, no imports, tests, lint, formatting, Git writes, dependency operations, network access, native/installed/robot execution, or VPN activity were run. In particular, the future 180-second bounded module gate remains unrun and belongs to ROOT after whole-plan adoption/migration activation:

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_search_status_mutations.py
```
