# Task 1 accounting selector report

## Scope

Implemented the canonical monthly accounting selector and current-month
snapshot in `apps/core/src/tuntun_core/services/budget/accounting.py`, with
real in-memory SQLite coverage in `tests/unit/budget/test_accounting.py`.
No guard, migration, integration, dependency, transaction, provider, or
network changes were made.

## TDD evidence

The required initial RED run was performed before the implementation existed:

```text
$ .venv/bin/pytest tests/unit/budget/test_accounting.py -q --tb=short
F                                                                        [100%]
=================================== FAILURES ===================================
________________________ test_accounting_module_exists _________________________
tests/unit/budget/test_accounting.py:7: in test_accounting_module_exists
    assert importlib.util.find_spec("tuntun_core.services.budget.accounting") is not None
E   AssertionError: assert None is not None
E    +  where None = <function find_spec at 0x108cd5e40>('tuntun_core.services.budget.accounting')
E    +    where <function find_spec at 0x108cd5e40> = <module 'importlib.util' (frozen)>.find_spec
E    +      where <function find_spec at 0x108cd5e40> = <module 'importlib.util' (frozen)>.find_spec
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., `allowed_objects='messages' or allowed_objects='core'`).
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
1 failed, 1 warning in 0.28s
```

The failure was the intended `find_spec("tuntun_core.services.budget.accounting")`
assertion, not test collection or an import error. After adding the module, the
minimal test passed (`1 passed, 1 warning`). The full behavior suite was then
expanded and finished green.

## Final verification

```text
$ .venv/bin/pytest tests/unit/budget/test_accounting.py -q --tb=short
................................                                         [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., `allowed_objects='messages' or allowed_objects='core'`).
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
32 passed, 1 warning in 0.46s
```

The one warning is the pre-existing dependency warning:
`langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning`
about the future `allowed_objects` default.

```text
$ .venv/bin/ruff format --check apps/core/src/tuntun_core/services/budget/accounting.py tests/unit/budget/test_accounting.py
2 files already formatted

$ .venv/bin/ruff check apps/core/src/tuntun_core/services/budget/accounting.py tests/unit/budget/test_accounting.py
All checks passed!

$ .venv/bin/mypy --strict apps/core/src/tuntun_core/services/budget/accounting.py tests/unit/budget/test_accounting.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 2 source files
```

The mypy note is configuration-only and unrelated to these files.

## Coverage and self-review

The tests cover empty/zero values, all contributing and noncontributing states,
multiple months, exact UUID exclusion, 257 and 5,001 rows, the exact 9e15 cap
with 9,000 maximum-size contributions followed by the 9,001st overflow,
missing and malformed amounts, strict dataclass boundaries, canonical
month/year validation, exact UTC validation, Singapore rollover, malformed
freeze payload presence, month-specific freeze markers, and caller-owned
transaction/no-write behavior. Real SQLite statement observers prove that
invalid month, excluded UUID, and observation-time inputs execute zero SQL.

The selector source closes result resources in `finally` blocks on success and
error paths. The tests exercise those paths against real SQLite but do not
instrument the driver cursor's `close()` method; cursor closure is therefore a
source-inspected guarantee rather than a separately instrumented runtime claim.

SQLite INTEGER affinity can normalize a persisted Python `bool` to `int`; the
tests therefore verify strict boolean rejection at the dataclass boundary, as
required by the brief, rather than making an impossible persisted-bool claim.
The selector intentionally does not parse freeze payloads or open/end a
transaction. No running handle remains.

Owned files are frozen for independent review; no commit was created.

## Post-review correction verification

After adding the zero-SQL observers, exact-cap assertion, and this report
clarification, the required focused checks were rerun:

```text
$ .venv/bin/pytest tests/unit/budget/test_accounting.py -q --tb=short
................................                                         [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
32 passed, 1 warning in 0.55s

$ .venv/bin/ruff format --check apps/core/src/tuntun_core/services/budget/accounting.py tests/unit/budget/test_accounting.py
2 files already formatted

$ .venv/bin/ruff check apps/core/src/tuntun_core/services/budget/accounting.py tests/unit/budget/test_accounting.py
All checks passed!

$ .venv/bin/mypy --strict apps/core/src/tuntun_core/services/budget/accounting.py tests/unit/budget/test_accounting.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 2 source files
```

The pytest warning remains the same pre-existing LangGraph pending-deprecation
warning documented above. No running handle remains.
