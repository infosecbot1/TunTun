# Task 4 — Production composition and connected observation proof

Date: 2026-09-21

## Scope

- Modified only `apps/core/src/tuntun_core/bootstrap/container.py`.
- Added only `tests/integration/privacy/test_runtime_observation_composition.py`.
- Added this report. No Git writes, commit, install, network, listener, provider, hardware,
  credential, process-discovery, or installed-database action was performed.
- Preserved the accepted dirty container baseline (SHA-256
  `978eeb348d8dbbadd97e8d23a5810483cc2be3bdcb5e0df083bb41aac378a5c5`)
  and applied only the specified authority-clock and four-way shared-source wiring.

## TDD evidence

RED, before production edits:

` .venv/bin/pytest tests/integration/privacy/test_runtime_observation_composition.py -q `

- chunk `4b4c83`, exit 1: `2 failed, 1 passed, 3 warnings in 6.80s`.
- Both enabled/real-flow cases failed at `assert source is not None`; disabled composition
  already passed. This proved the missing constructor-time source and shared wiring.

GREEN, final bytes:

` .venv/bin/pytest tests/integration/privacy/test_runtime_observation_composition.py -q `

- chunks `f3da8a` / `135457`, exit 0: `3 passed, 3 warnings in 31.70s`.
- Proves prospective `initial_closed`, disabled absence, exact shared object identity,
  unchanged seven-field runtime, and real supervisor/startup/periodic flows with canonical
  activation/startup/periodic job identities and 3 coherent nine-request batches.
- Tests explicitly release every production process lease and cancel/gather any remaining
  named privacy task; fixture teardown owns async factory close and SQL engine/file cleanup.

## Connected gates

` .venv/bin/pytest tests/unit/privacy/test_runtime_observations.py tests/unit/privacy/test_supervisor_observations.py tests/unit/privacy/test_worker_observations.py tests/unit/privacy/test_authority_store.py tests/unit/privacy/test_native_atomic.py tests/unit/privacy/test_post_response_worker_supervisor.py tests/integration/privacy/test_runtime_observation_composition.py tests/integration/privacy/test_global_reconciliation_runtime.py tests/integration/privacy/test_global_reconciliation_sql_lifetime.py tests/security/test_privacy_end_to_end.py tests/e2e/test_privacy_interrupt.py -q `

- chunks `941ba4` / `39652`: exit 0, `173 passed, 4 warnings in 35.15s`.

` .venv/bin/pytest tests/integration/identity/test_production_container_wiring.py -k privacy tests/integration/test_operational_runtime_composition.py -q `

- chunks `d8cc1f` / `baea34` / `d9f663`: exit 0,
  `11 passed, 40 deselected, 2 warnings in 68.74s`.

Final static gates:

- Ruff check, chunk `910834`: exit 0, `All checks passed!`.
- Ruff format check for both owned source/test files, chunk `566687`: exit 0,
  `2 files already formatted`.
- Strict mypy container, chunk `20cafd`: exit 0, `Success: no issues found in 1 source file`;
  inherited note: unused config section `LocalAuthentication`.

## Final hashes and exact production delta

- `container.py`: `29bd56f188e7e757ba52509c7af780c0e26c61d99bf6fbed279dc990bde6fc56`
- `test_runtime_observation_composition.py`:
  `1729c4bd0eb2d6695fef8e31de31d8231c19092696ec6fca2a200c6e44091c8a`
- Before-relative container diff contains only `observation_clock=clock`, local
  `observations = authority.observations`, and the `observations` / two
  `observation_store` constructor keywords. No runtime field or public accessor was added.

## Qualifications / acceptance state

- The installed LangGraph deprecation warning and fixture assert-rewrite warnings are
  inherited diagnostics.
- The concrete SQL audit adapter is used for actual queued-job audit. Its production type
  has no global-recovery method, so the test uses the established minimal scope-free global
  receipt wrapper authorized by root. This does not prove durable global audit and does not
  alter production semantics.
- Task 2 is independently accepted/frozen. Task 3 final review/gate and root's all-file
  connected acceptance remain prerequisites; this report does not claim Task 4 acceptance.

## Review-v1 isolation correction

Root accepted the Important finding in
`.superpowers/sdd/privacy-observations-task-4-review-v1.md`: the first test version's
loop-global `asyncio.all_tasks()` prefix scan could cancel unrelated work and conceal an
owned-task failure.

Diagnostic RED added an unrelated test-owned task named
`privacy-unrelated-test-sentinel` and required production cleanup to leave it running:

` .venv/bin/pytest tests/integration/privacy/test_runtime_observation_composition.py::test_real_supervisor_then_startup_and_periodic_global_flows_update_shared_source -q `

- chunks `9e3076` / `2080b0`, exit 1: `1 failed, 3 warnings in 9.10s`.
- It failed exactly at `assert not sentinel.done()` because the old prefix scan cancelled
  the sentinel. The sentinel itself was drained only through its explicit test handle.

The correction removes all task/process scans. It awaits the exact activation finish-registry
barrier, checks the published receipt and absence of unobserved barrier errors, calls the
production-owned `runtime.lifecycle.stop()` (therefore `worker.shutdown_drain()`), and checks
zero owned backlog after cleanup. Lease release is in a nested `finally`; body, cleanup, and
lease errors are retained individually or combined so none masks another. The sentinel remains
running through production cleanup and is then cancelled/awaited by its explicit outer handle.

GREEN and review gates on final corrected bytes:

- Focused corrected test, chunk `c141fa`: exit 0, `1 passed, 3 warnings in 2.38s`.
- Full composition module, chunk `68779e`: exit 0, `3 passed, 3 warnings in 10.50s`.
- Production privacy/runtime selection, chunk `19b521`: exit 0,
  `11 passed, 40 deselected, 2 warnings in 7.33s`.
- Ruff, chunk `e31a96`: exit 0, `All checks passed!`.
- Ruff format for both source/test files, chunk `39d133`: exit 0,
  `2 files already formatted`.
- Strict mypy container, chunk `392787`: exit 0,
  `Success: no issues found in 1 source file`; inherited unused-config note unchanged.

Post-correction hashes:

- Frozen `container.py` unchanged:
  `29bd56f188e7e757ba52509c7af780c0e26c61d99bf6fbed279dc990bde6fc56`.
- Corrected `test_runtime_observation_composition.py`:
  `54307e02acef08e86dc4a204f791e0e78eea791e724ae793f599b0dc16d52fa1`.
- No production source/API change, Git write, commit, or live action occurred during the fix.
  Task 4 rereview/root acceptance remains outstanding.
