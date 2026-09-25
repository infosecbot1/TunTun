# ROOT production process-binding baseline refresh

2026-09-24. Production unchanged; root still owns all runtime.

The fixture teardown now closes its actual factory and disposes the engine before releasing the original process lease. This is lifetime cleanup only; no durable search cleanup/readiness claim.

Fresh bounded command: `.venv/bin/pytest -q tests/integration/search/test_search_process_binding_baseline.py`.

- Launch `a3089c`, session91761; terminal `1760b7`, exit1.
- Exact outcomes: held-control PASS; released-denied and wrong-database-denied each fail `DID NOT RAISE` at the denial assertion.
- Summary:2 failed,1 passed,1 preexisting LangChainPendingDeprecationWarning in1.47s.
- No fixture setup or cleanup error observed. Session terminal; no runtime handle retained.
- Scoped Ruff and format check pass `90fd25`.
- Final baseline SHA256 `89ce25eda0d88b56f4151a5bb9e54931837416b6654024311e87c95583eed9c8`.

Earlier full raw outputs remain in `search-process-binding-root-baseline-terminal.json`. This file records terminal refresh provenance, not a substitute purported full raw dump.

The two assertions and positive control are unchanged. Both regressions remain intentionally RED pending the mandatory process-start guard. Root approved a smaller independent process-first implementation slice; full durable binding/deletion and Phase1 goal remain unfinished.
