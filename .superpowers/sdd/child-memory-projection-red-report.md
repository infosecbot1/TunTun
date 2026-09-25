# Child-memory projection RED report

## Frozen test scope

Added only `tests/integration/memory/test_child_memory_projection.py`; no production,
migration, generated, dependency, or Git state was changed.

Both tests reuse the accepted `child_runtime` fixture and
`test_child_memory_decisions._prepare`, then call the real
`action_mutations.execute` path to approve and persist a child memory plus its record
authority. `_prepare` deliberately seeds the approval grant at the credential
boundary; this is core writer coverage and is not claimed as WebAuthn evidence.

The query uses the composed `ActionMemoryRuntime.memory_queries`, an exact
`MemoryQuery`, the current guardian actor, and a real SQLAlchemy
`before_cursor_execute` observer installed only around the query. The assertion
requires both an empty result and zero `SELECT` statements containing
`content_json`.

Cases, each run for K2 and N1:

1. Approve the production-created record, advance the clock, and use
   `_replace_consent_through_real_service` to create a newer genuine current child
   consent. The record remains bound to the original receipt and must be ineligible
   before body selection.
2. Approve the production-created record, then ordinarily delete its exact
   `memory_record_child_authorities` row. Migration 0020 has an UPDATE immutability
   trigger but intentionally no DELETE trigger; the test confirms one deleted row.
   Missing legacy/record proof must be ineligible before body selection.

## TDD evidence

Initial execution used the same focused command but was **not counted as RED**:
the replacement helper needed a strictly newer clock tick, and the first query
actor/sensitivity inputs excluded the created guardian-child record. Those test
setup inputs were corrected without changing production code.

Valid RED command:

```text
.venv/bin/python -m pytest -q \
  tests/integration/memory/test_child_memory_projection.py --tb=short
```

Result:

```text
4 failed, 1 warning in 2.57s
```

All four failures are the intended behavioral assertion at lines 74/93, not setup
errors. In every K2/N1 case the actual value contains a full `MemoryRecord` and the
observer captures this body-bearing statement:

```text
SELECT memory_id,household_id,subject_id,version,kind,audience,sensitivity,
       content_json,valid_until
FROM memory_records ...
```

Expected was `(records, body_selects) == ((), ())`. Therefore current canonical
recall both returns the ineligible child body and selects `content_json` before
checking exact record-version authority/original receipt. The sole warning is the
inherited `LangChainPendingDeprecationWarning` from
`langgraph/checkpoint/base/__init__.py:17`.

Test-only quality checks:

```text
.venv/bin/ruff check tests/integration/memory/test_child_memory_projection.py
All checks passed!
.venv/bin/ruff format --check tests/integration/memory/test_child_memory_projection.py
1 file already formatted
```

## Freeze and handoff

`tests/integration/memory/test_child_memory_projection.py` is frozen for the Task 2
implementer. GREEN requires the canonical query boundary to reject both rows before
any body-bearing SELECT; the test must not be weakened to accept body selection,
fake policy behavior, or a newly issued receipt rebinding old record authority.
