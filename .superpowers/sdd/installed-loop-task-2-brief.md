### Task 2: Wire real supervisor and listener ownership

**Files:**
- Modify `apps/core/src/tuntun_core/deploy/runtime_control.py`.
- Create `tests/integration/deploy/test_installed_service_loop.py`.

**Interfaces:** Consume Task 1's exact `OwnedServiceApplication` interface; both tasks can be authored in parallel with this fixed boundary. Do not edit Task 1 files. Existing factory signature remains `(layout, settings, status) -> FastAPI`.

- [ ] Write a failing integration regression using the real `ProductionServiceRuntime`, monkeypatched `_storage_ready`/`_reachy_available`, private `ReleaseLayout`, a fake socket factory and an injected FastAPI factory with lifespan event recording. Drive `_handle` using fake accepted connections; do not open listeners. Before code, prove startup is absent and request loop identities differ under existing implementation.

```python
status = runtime.start()
try:
    assert events[0] == "startup"
    for listener in runtime._listeners:
        listener._handle(fake_connection(), ("127.0.0.1", 12345))
    assert len(set(observed_loop_ids)) == 1
finally:
    runtime.stop()
assert events[-1] == "shutdown"
assert status.protocol_version == "tuntun.core.phase1.service.v1"
```

- [ ] Run `.venv/bin/pytest -q tests/integration/deploy/test_installed_service_loop.py`; record the existing behavior's RED before modifying source.
- [ ] Store/start the owner before opening listeners; retain each listener before `start` acquisition; reject duplicate runtime start. Route requests as below, extending `_invoke_asgi` with optional `state` and preserving direct callers:

```python
status, headers, body = self._application.call(
    lambda: _invoke_asgi(
        self._app, raw, address, self._listener,
        state=self._application.scope_state(),
    )
)
```

- [ ] Move socket acquisition into listener start; make partial acquisition exception-safe. Add nonjoining `request_stop`, active-connection ownership lock and terminal `closed`; join to actual termination. Runtime stop ordering is close admission, request_stop all listeners, stop application, stop/join all listeners, release only terminal references. Preserve primary failures and attempt remaining cleanup. Supervise application failure from `run_forever`; signal installation/restoration must be cleanup-protected.
- [ ] Add tests for once-only shared lifecycle across both listeners, no acquisition/status write before startup succeeds, state-copy propagation, actual cancellation-finalizer completion before lifespan shutdown, partial bind/timeout/thread-start/status-write failures, accepted-socket stop race, all-resource cleanup despite one failure, duplicate start without destroying live service, health/protocol unchanged, unhealthy dispatch rejection and run-loop failure teardown. Block real storage/Reachy/Keychain boundaries explicitly in all fixtures.
- [ ] Run focused tests and the three approved safe regression nodes in `.superpowers/sdd/installed-loop-regression-inventory.md`, Ruff check/format-check and targeted strict mypy. Do not run legacy fake-socket runtime test: it reaches real Keychain. Do not commit. Write `.superpowers/sdd/installed-loop-task-2-report.md` with RED/GREEN evidence and concerns.

## Integration and acceptance checklist

- [ ] Root confirms each task's tests/source match the stable reviewed hashes and incremental 191-file baseline, then independent task reviews.
- [ ] Run both new suites plus approved safe regressions together; resolve findings with focused reruns.
- [ ] Final integrated concurrency review on the most capable model; no unresolved important findings.
- [ ] Audit prior dirty files/HEAD/index, update durable checkpoint and recovery handoff. Claim this prerequisite only; full project, owner installed transport and home hardware validation remain incomplete.
