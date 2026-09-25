# Task 1 report: shared read-only unsent-budget proof

Status: **DONE_WITH_CONCERNS** only because the two explicitly inherited lifecycle
index failures remain visible and unresolved, as required. This task introduced
no new failure.

## Scope and result

- Added private `_prove_unsent_search_route_budget_in_transaction(db, route)`.
- Extracted the release helper's existing SELECT, route binding checks,
  already-released checks, budget-row check, and classifier calls without changing
  predicates or error codes.
- Preserved release signature and clock validation as the first operation.
- Preserved the exact provider-call UPDATE, reservation UPDATE, CAS predicates,
  row-count checks, and return behavior.
- Added native SQLCipher regression coverage using `_real_route`; no fabricated
  positive accounting row or result was used.
- Did not change the bulk deletion helper, status repository, handoff, caller,
  schema, consent, identity, signing, or public API.

## TDD evidence

Initial RED, before production edits:

```text
.venv/bin/pytest -q tests/integration/search/test_search_unsent_budget_proof.py --tb=short -m 'not live_cloud and not reachy_hardware'
FFFF
4 failed, 1 warning in 1.41s
```

All four nodes failed at the explicit availability assertion with
`AssertionError: read-only unsent proof is missing`; collection succeeded. The
warning was the inherited `LangChainPendingDeprecationWarning` for
`allowed_objects`.

Minimal extraction GREEN:

```text
.venv/bin/pytest -q tests/integration/search/test_search_unsent_budget_proof.py --tb=short -m 'not live_cloud and not reachy_hardware'
....
4 passed, 1 warning in 2.92s
```

While extending the matrix, one test-only native-boundary defect was observed:

```text
.venv/bin/pytest -q tests/integration/search/test_search_unsent_budget_proof.py --tb=short -m 'not live_cloud and not reachy_hardware'
...........FF.
2 failed, 12 passed, 1 warning in 8.60s
```

Both failures were `_RejectedDeferredResult: unit-of-work operations must return
a synchronous data value` because trigger installation returned SQLAlchemy's
cursor result. The callback was corrected to execute the DDL and return `None`;
no production change was involved. The next run was `14 passed, 1 warning in
9.09s`.

## Final verification

Focused module after final formatting:

```text
.venv/bin/pytest -q tests/integration/search/test_search_unsent_budget_proof.py --tb=short -m 'not live_cloud and not reachy_hardware'
..............
14 passed, 1 warning in 8.54s
```

Affected integration set after final formatting:

```text
.venv/bin/pytest -q tests/integration/search/test_search_unsent_budget_proof.py tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_status_route_writes.py --tb=short -m 'not live_cloud and not reachy_hardware'
2 failed, 85 passed, 1 warning in 47.03s
```

The only failures are the required inherited nodes, both still asserting that
the retained lifecycle index count is `1` rather than the required `0`:

```text
tests/integration/search/test_search_route_persistence.py::test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity[False]
tests/integration/search/test_search_route_persistence.py::test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity[True]
```

Statics:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/services/search/route_authorization.py tests/integration/search/test_search_unsent_budget_proof.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/services/search/route_authorization.py tests/integration/search/test_search_unsent_budget_proof.py
2 files already formatted

MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/services/search/route_authorization.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 1 source file
```

Before mechanical formatting, Ruff reported only the new test's import ordering
and formatting. `.venv/bin/ruff check --fix` fixed one import error and
`.venv/bin/ruff format` reformatted that owned test; the fresh checks above are
the terminal results.

## Native regression contract covered

- Read-only proof for consumed/unconsumed and reserved/released routes, with
  provider-call UUID encoded as bytes across the native callback boundary.
- Actual `mark_sent` rejection.
- Missing consume marker, crossed provider authorization ID, crossed budget
  request ID, and released-consumed missing-marker rejection.
- No proof writes and complete snapshot stability after negative preparation.
- Genuine release effects for consumed and unconsumed routes at the supplied
  canonical boundary time; route, index, and consume marker remain unchanged.
- Real SQLite `RAISE(IGNORE)` trigger faults for call and budget CAS updates,
  including rollback of an earlier call update when the budget CAS fails.
- Naive `datetime(2026, 9, 23)` rejection with zero callback SQL and unchanged
  database snapshot.

## Frozen review evidence and hashes

The before-copy was created with `apply_patch` before production edits:

```text
5433ab318e4cee33811437e9a9d149cc14b1c05f36c23b52f47a885da065dcba  .superpowers/sdd/search-unsent-budget-proof-task-1-route_authorization.before.py
```

Final owned implementation files and complete before-relative review diff:

```text
cb472add1a498afa1fcaead73dc6751ed04b934afe0ca1046a262716bc4f9a27  apps/core/src/tuntun_core/services/search/route_authorization.py
4bce3e5e8254b06e4b8a2a4c9b06fa26f46244400c73e7c0e209d96893e17a30  tests/integration/search/test_search_unsent_budget_proof.py
61ad8b93f8ab442f86cff3794a5978a475e3b60af7877de7605756d3718f126e  .superpowers/sdd/search-unsent-budget-proof-task-1.diff
```

The diff contains the complete production delta and the entire 304-line new test
file. Self-review found no predicate, ordering, error-code, signature, caller, or
public-behavior drift. Existing dirty bytes outside the owned files were not
modified. The only task-created review files are the before-copy, diff, and this
report. No Git write/commit, installation, sync, download, network, installed
state, Keychain, provider, capture, VPN, or Reachy action occurred.

## Handback

All pytest and static-analysis processes are terminal. No session, transaction,
UoW, database engine, task, or other live runtime handle remains owned by this
task. Exclusive source and runtime authority is explicitly handed back to root.
