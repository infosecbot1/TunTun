# Settled cleanup — root behavioral RED

2026-09-22. Confirmed defect, NOT a passing gate or implemented repair.
Root fully read original report/diff740f8c and shared named-mapping correction
26619f. Current test2a503bf2, report667d5d4c, diffc44889c8; immutable beforecopy
c6ddaa1d unchanged. Only receipt tests and evidence artifacts changed.

Root independently ran:

```text
.venv/bin/python -m pytest tests/integration/search/test_search_receipts.py -q --tb=short -k completed_receipt_survives_ordinary_turn_close -m "not live_cloud and not reachy_hardware"
```

96324→cd4fab TERMINAL exit1:2failed,8deselected,2warnings,2.22s. Both actual
answered/rejected cases preserve exact receipt reload and all accounting rows,
then fail route reopening at test:425 with PermissionError
unknown_search_route_authorization from route_authorization.py:1158. This is
the real SQLCipher/receipt/settlement/cleanup boundary, not setup failure.

The disclosed warnings are inherited LangGraph allowed_objects deprecation and
pytest rewrite ordering for tests.fixtures.provider_routes. The author separately
verified final test Ruff603d9e and format2cf357. Earlier author attempt handles
63633/27586/53094 are terminal and must not be resumed; the first two were setup
construction issues, not behavioral RED. Root96324 is also terminal.

Full production repair remains required. Root adopted lifecycle supplement8d772c77:
ordinary consumed-settled evidence survives close/revocation; profile deletion
removes exact owned non-audit search dependents and proves backup absence while
preserving audit/accounting. No production/migration repair has been released.
Root owns idle Python/SQL; Node idle; no live process.
