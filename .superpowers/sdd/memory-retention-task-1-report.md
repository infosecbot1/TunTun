# Task 1 report: repair proposal expiry selection and preservation

## Status

DONE. The bounded proposal writer repair is implemented without commits or staging.

## What changed

- `apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py`
  - Added private keyword-only `preserve_valid_until: bool = False` to
    `_replace_memory_record`.
  - Included `valid_until` in the helper's already-authorized target row read.
  - The opt-in path parses and reuses the exact existing nullable deadline for
    both SQL update and returned `MemoryRecord`.
  - The default path still uses the explicit `ApprovedMemory.valid_until`, so
    public `SqlMemoryRepository.replace` semantics and signature are unchanged.
- `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py`
  - Uses `default_memory_lifecycle("episodic", created_at=parse_utc_storage(now_text))`
    only for proposal-approved episodic creates.
  - Uses the finally approved content kind, including edit approval.
  - Proposal-approved replacements opt into exact deadline preservation.
  - Authorization, proposal-status update, CAS predicates, transaction order,
    and single commit remain unchanged.
- `tests/integration/memory/test_sql_memory.py`
  - Added the permanent ordinary/edit-approval replacement matrix across
    future, past, and null deadlines and unchanged/changed content kinds.
  - Asserted returned records plus raw durable version/content/deadline/creation
    time, and both repository/public-query exclusion at the exact deadline.
  - Added delayed-approval create cases for episodic unchanged, preference
    edited to episodic, episodic edited to preference, and preference unchanged.
  - Added direct repository null-to-finite, finite-to-null, and
    finite-to-different-finite compatibility cases.
  - Added stale target, deleted target, cross-subject target, and
    proposal-status-CAS rollback cases that inspect both memory and proposal
    rows; proposal state remains pending on failure.
  - Added reject/expiry cases proving the target deadline/content/version do not
    change.
  - Every new test owns and closes one factory in a `finally` block.

## TDD evidence

### RED

Before either source file was edited, permanent tests were added and run with:

```sh
.venv/bin/pytest -q tests/integration/memory/test_sql_memory.py -k 'expiry or deadline' --tb=short
```

The first setup run correctly exposed that ordinary approval is bound to the
draft claim commitment while only edit approval uses the decision HMAC. That
fixture setup was corrected before any source edit and the exact RED command was
rerun. The valid behavioral RED result was:

```text
10 failed, 14 passed, 32 deselected, 1 warning in 25.55s
```

The 10 expected failures were exactly:

- 8 future/past replacement combinations (ordinary/edit approval ×
  unchanged/changed kind), each observing `record.valid_until is None` instead
  of the original deadline.
- 2 finally-episodic create combinations (unchanged episodic and
  preference edited to episodic), each observing `record.valid_until is None`
  instead of approval time plus 180 days.

Null replacement, finally non-episodic create, explicit repository, failure,
reject, and expired-decision controls passed in RED.

### GREEN

After the minimal writer repair and the final compatibility assertions, the
same focused command returned:

```text
26 passed, 32 deselected, 1 warning in 11.77s
```

The assigned combined verification command was:

```sh
.venv/bin/pytest -q tests/integration/memory/test_sql_memory.py tests/unit/data_lifecycle/test_retention.py
```

Result:

```text
65 passed, 1 warning in 25.98s
```

The warning in pytest output is the existing third-party
`LangChainPendingDeprecationWarning` from
`langgraph/checkpoint/base/__init__.py`; no test emitted a project warning or
error.

Static verification:

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py tests/integration/memory/test_sql_memory.py
```

```text
All checks passed!
```

```sh
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py tests/integration/memory/test_sql_memory.py
```

```text
3 files already formatted
```

```sh
git diff --check -- apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py tests/integration/memory/test_sql_memory.py
```

Result: exit 0 with no output.

## Self-review

- Completeness: the required public proposal routes, deadline states, kind
  transitions, delayed approval anchor, query boundary, direct repository
  compatibility, and failure/no-op states are covered with real synthetic
  SQLCipher fixtures.
- Correctness: the persisted episodic deadline derives from the exact captured
  `now_text`, so creation time and retention anchor cannot drift through a
  second clock read. Replacement preservation reads and writes inside the
  existing serialized transaction.
- Transaction safety: deadline decoding occurs after target scope/version
  checks and before mutation. Any decode error stays inside the UOW. A real SQL
  trigger forces proposal-status CAS failure after the memory update attempt;
  assertions prove the transaction rolls both tables back to the pending,
  unchanged state.
- Compatibility: no contract/DTO/schema/repository-method signature changed.
  Direct episodic create with explicit null remains covered by the existing
  all-seven-kinds repository test, and explicit replacement values remain
  authoritative by default.
- Scope/YAGNI: no reader-derived default, retention-change input, review date,
  working-memory lifecycle, backfill, purge worker, UI, or installed-system
  behavior was added.
- Dirty-work preservation: edits were limited to the three authorized files
  plus this required report. No Git staging, commit, install, or external system
  access was performed.

## Concerns and boundaries

No correctness concern remains for this bounded repair. The existing
third-party pytest warning is unchanged. This work does not establish an
installed decision caller, historical backfill/pinning provenance, broader
lifecycle infrastructure, or home-play readiness; those remain explicitly out
of scope.

## Review fix: explicit-null episodic repository coverage

The final review identified that the existing all-seven-kinds repository test
supplied `valid_until=None` to an episodic create but did not directly assert
the returned or persisted expiry. Only that existing test was strengthened:

- Each create return now must equal its exact supplied expiry.
- Every reopened, non-expired result must retain its expected null deadline.
- The episodic record ID is retained, and a raw SQL `.one()` lookup must return
  exactly `(None,)`, proving both one-row presence and persisted SQL `NULL`.

No production source was changed for this review fix.

Exact covering command:

```sh
.venv/bin/pytest -q tests/integration/memory/test_sql_memory.py::test_memory_repository_persists_all_seven_kinds_and_filters_expiry --tb=short
```

Result:

```text
1 passed, 1 warning in 0.51s
```

The warning is the same existing third-party
`LangChainPendingDeprecationWarning` described above.

Ruff verification:

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py tests/integration/memory/test_sql_memory.py
```

```text
All checks passed!
```

```sh
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py tests/integration/memory/test_sql_memory.py
```

```text
3 files already formatted
```

New test-file SHA-256:

```text
ae14f2d3483e2bea755a37f1788bf6257fc6d30922e9db46ee8cc33c6b83352d  tests/integration/memory/test_sql_memory.py
```
