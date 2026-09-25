# Legacy operational fixture alignment

Test-only follow-up completed; no production or other source/test changes.

## RED

Root combined handle70409 TERMINAL exit1: 568 passed, 1 failed, 2 inherited warnings in152.50s. Sole failure was `test_operational_slice_route_rows_are_exact_and_stop_before_audit`: stale `TARGET_OPERATIONAL_ROWS` still expected legacy GET response names.

## Change

Only `tests/contract/test_owner_operational_dtos.py` changed:

- GET `/reachy` now expects `OwnerReachyStatusView`; GET `/access` expects `OwnerAccessStatusView`.
- The second test asserts the exact current route-name set separately from the unchanged exact legacy `OPERATIONAL_ROUTE_DTO_MODELS` tuple. It additionally verifies each new GET name resolves to its exact operational-read DTO in the aggregate route registry.
- Legacy mutation schema, fields, strictness, private-content checks, registry order/equality and PATCH response expectations remain unchanged. No subset weakening replaced an exact assertion.

## GREEN and static evidence

Handle19934 TERMINAL exit0:

`.venv/bin/pytest tests/contract/test_owner_operational_dtos.py tests/contract/test_owner_operational_read_dtos.py -q --tb=short`

**52 passed, 1 inherited LangGraph pending-deprecation warning in0.43s.**

All following commands exited0:

- `.venv/bin/ruff check tests/contract/test_owner_operational_dtos.py` → All checks passed.
- `.venv/bin/ruff format --check tests/contract/test_owner_operational_dtos.py` → 1 file already formatted.
- `git diff --check -- tests/contract/test_owner_operational_dtos.py` → silent.

## Frozen hash

```text
26b4c0ca56d6b535a66d3d935ad499358ee2ee59c3e37de8ed649ee5e932e6cb  tests/contract/test_owner_operational_dtos.py
```

No Git writes, dependencies, network, browser, listener, installed DB/Keychain or live service activity. No active test handles remain.
