# Child memory record authority canonical UTC correction

Status: **DONE**

## Root cause and correction

`0020_child_memory_record_auth._utc_shape` previously enforced only text length,
digit positions, separators, and the trailing `Z`. SQLite therefore accepted
impossible calendar and clock values for both `approved_at` and `valid_until`.

The bounded correction keeps the exact 27-character, six-microsecond canonical UTC
shape and adds:

- an explicit `0001` through `9999` year domain;
- a `strftime(..., '+0 seconds')` round-trip comparison for the whole-seconds portion;
- `COALESCE(..., 0)` so failed SQLite parsing is false rather than a NULL CHECK bypass.

No revision ID, table relationship, trigger, downgrade behavior, deletion behavior,
or lifetime ordering rule changed.

## TDD evidence

Focused RED command, before the source correction:

```text
.venv/bin/pytest -q tests/integration/storage/test_child_memory_record_authority_migration.py -k 'invalid_calendar_and_clock_domains or canonical_calendar_extremes_and_leap_day or preserves_null_past_and_future_validity'
```

Expected RED result:

```text
18 failed, 9 passed, 29 deselected, 1 warning in 4.84s
```

All 18 failures were `Failed: DID NOT RAISE IntegrityError`: every invalid year,
month, day, non-leap day, hour, minute, and second value was accepted for both time
columns. The nine positive cases already passed.

Focused GREEN command after the correction:

```text
.venv/bin/pytest -q tests/integration/storage/test_child_memory_record_authority_migration.py -k 'invalid_calendar_and_clock_domains or canonical_calendar_extremes_and_leap_day or preserves_null_past_and_future_validity'
```

Result:

```text
27 passed, 29 deselected, 1 warning in 4.29s
```

## Covering verification

Complete record-authority migration, locator migration, and child decision regression:

```text
.venv/bin/pytest -q tests/integration/storage/test_child_memory_record_authority_migration.py tests/integration/storage/test_child_memory_approval_locator_migration.py tests/integration/memory/test_child_memory_decisions.py
```

```text
182 passed, 1 warning in 63.73s
```

The sole pytest warning is the pre-existing `LangChainPendingDeprecationWarning` from
`langgraph/checkpoint/base/__init__.py`.

Static verification:

```text
.venv/bin/ruff check apps/core/migrations/versions/0020_child_memory_record_auth.py tests/integration/storage/test_child_memory_record_authority_migration.py
All checks passed!

.venv/bin/ruff format --check apps/core/migrations/versions/0020_child_memory_record_auth.py tests/integration/storage/test_child_memory_record_authority_migration.py
2 files already formatted

.venv/bin/mypy apps/core/migrations/versions/0020_child_memory_record_auth.py
Success: no issues found in 1 source file

git diff --check -- apps/core/migrations/versions/0020_child_memory_record_auth.py tests/integration/storage/test_child_memory_record_authority_migration.py
(exit 0, no output)
```

## Preservation semantics

- Both timestamp columns reject invalid year/month/day/leap-day/hour/minute/second
  domains using the real encrypted migration schema.
- Exact six-digit microseconds are retained byte-for-byte.
- Valid leap day and extreme canonical years `0001` and `9999` remain accepted.
- `valid_until` remains nullable and accepts/preserves finite past and future values.
- No `valid_until > approved_at` requirement or other lifetime policy was introduced;
  replacement retention of finite, already-past, and NULL deadlines remains possible.
- Immutable UPDATE, ID-only memory history FK, explicit deletion, no-backfill, and
  populated-downgrade refusal behavior remain covered by the complete migration suite.

## Changed files and freeze

- `apps/core/migrations/versions/0020_child_memory_record_auth.py`
  - SHA-256: `e7948fdf919b1e3df0f8d065597852d7ac8e79e14fa7b023cda6c6efce066dc5`
- `tests/integration/storage/test_child_memory_record_authority_migration.py`
  - SHA-256: `7d57377f6ae5c25fd13e11bcfd8f237677c8ae89c60c9704006cb437a67b321a`
- `.superpowers/sdd/child-memory-record-time-fix-report.md`
  - This evidence report only; excluded from the source/test freeze hash pair.

The two source/test files are frozen at the hashes above. No Git writes, installs,
network access, listeners, real systems, or non-owned source/test changes were made.
