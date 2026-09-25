# Installed Service Loop Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Repair the actual installed readiness service's event-loop and ASGI lifespan ownership, with offline proof.

**Architecture:** A focused application owner supplies one persistent loop, a strict lifespan and tracked request execution. The existing supervisor and fake-testable listeners use it directly; no alternate unused composition or Edge server is added.

**Tech Stack:** Python 3.12, asyncio, threading, concurrent.futures, existing FastAPI/pytest tooling.

## Global Constraints

The complete binding constraints and failure semantics are in `docs/superpowers/specs/2026-09-20-installed-service-loop-design.md`; read the entire spec before implementing either task.

- Python 3.12 and existing dependencies only; no installs or downloads.
- One persistent event loop and one ASGI lifespan per installed service application.
- Startup completes before listener acquisition or service-status publication.
- Every admitted HTTP request and lifespan phase executes on that same event loop.
- Closed admission or failed/terminated lifespan rejects HTTP dispatch; no healthy response can be served after known application failure.
- Stop closes admission and sockets, cancels and drains actual owned request tasks, completes lifespan shutdown, finalizes the event loop, and joins owned threads before releasing ownership.
- Cooperative cleanup has no fabricated timeout-success condition; retain ownership and wait if application cleanup does not terminate.
- Preserve the original startup/run failure while attempting every acquired resource's cleanup. Release references only after terminal cleanup.
- Preserve the existing readiness-only factory, routes, status DTO and listener configuration. Do not mount owner routes or change Edge/WSS ownership.
- Tests use in-process loops/threads, fake sockets, fake storage/Reachy boundaries, and private temporary data only. No real listeners, service/browser subprocesses, hardware, SSH, VPN, installed data, Keychain, cloud calls, or credentials.
- No commits, staging, branch changes, installs, or unrelated edits; preserve all 191 pre-existing dirty paths.

### Task 1: Owned application loop and strict lifespan

**Files:**
- Create `apps/core/src/tuntun_core/deploy/service_application.py`.
- Create `tests/unit/deploy/test_service_application.py`.

**Interfaces:** Produces the `OwnedServiceApplication` API specified below; consumes only an ASGI callable and standard library facilities. This task owns no supervisor/listener files.

```python
class OwnedServiceApplication:
    def __init__(self, app: Any) -> None: ...
    def start(self) -> None: ...
    def call(self, factory: Callable[[], Coroutine[Any, Any, T]]) -> T: ...
    def close_admission(self) -> None: ...
    def stop(self) -> None: ...
    @property
    def healthy(self) -> bool: ...
    @property
    def closed(self) -> bool: ...
    def scope_state(self) -> dict[str, Any]: ...
```

- [x] Write focused TDD tests using real in-process ASGI callables/events and no sockets. Initial behavior test creates a lifespan app recording `asyncio.get_running_loop()` at startup/shutdown and an async request factory recording the same; after two calls and stop, assert all identities equal, startup/shutdown each once, worker survives between calls, owner is closed. Add failure-state tests incrementally before implementation.

```python
owner = OwnedServiceApplication(app)
owner.start()
assert owner.healthy
assert owner.call(read_loop) is owner.call(read_loop)
owner.stop()
assert owner.closed and not owner.healthy
assert events == ["startup", "request", "request", "shutdown"]
```

- [x] Run `.venv/bin/pytest -q tests/unit/deploy/test_service_application.py`; capture the expected missing-behavior RED, not an unrelated environment error.
- [x] Implement the focused owner. Admission locking must cover queue submission and closure; no lock held while waiting for loop/thread. Invoke factories only on the owner loop after rechecking admission and lifespan liveness. Track actual asyncio tasks, settle each cross-thread waiter exactly once, cancel requests once and await finalizers before lifespan shutdown. Strictly supervise ASGI messages and the invocation task; all BaseException outcomes are owned and callers never become stranded. Single-use start, idempotent/concurrent stop, same-thread blocking-call rejection, shallow state copies and terminal `closed` are mandatory. Loop shutdown finalizes residual tasks, async generators and default executor before closure.
- [x] Cover startup-failed, wrong/duplicate events, return before/just-after startup-complete, unexpected post-start termination, shutdown-failed/return-without-message, cancellation-resistant request cleanup released by a test event, queued submissions racing stop, factory exception/BaseException, request exception/BaseException, reentrant calls, repeated/concurrent stop, and state-copy isolation. Test cleanup uses finally blocks so assertion failures cannot leave owned threads behind.
- [x] Run focused pytest, Ruff check/format-check and strict mypy with existing source roots; record exact commands/results and self-review. Do not commit. Write `.superpowers/sdd/installed-loop-task-1-report.md` with RED/GREEN evidence, files and concerns.

### Task 2: Wire real supervisor and listener ownership

**Files:**
- Modify `apps/core/src/tuntun_core/deploy/runtime_control.py`.
- Create `tests/integration/deploy/test_installed_service_loop.py`.

**Interfaces:** Consume Task 1's exact `OwnedServiceApplication` interface; both tasks can be authored in parallel with this fixed boundary. Do not edit Task 1 files. Existing factory signature remains `(layout, settings, status) -> FastAPI`.

- [x] Write a failing integration regression using the real `ProductionServiceRuntime`, monkeypatched `_storage_ready`/`_reachy_available`, private `ReleaseLayout`, a fake socket factory and an injected FastAPI factory with lifespan event recording. Drive `_handle` using fake accepted connections; do not open listeners. Before code, prove startup is absent and request loop identities differ under existing implementation.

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

- [x] Run `.venv/bin/pytest -q tests/integration/deploy/test_installed_service_loop.py`; record the existing behavior's RED before modifying source.
- [x] Store/start the owner before opening listeners; retain each listener before `start` acquisition; reject duplicate runtime start. Route requests as below, extending `_invoke_asgi` with optional `state` and preserving direct callers:

```python
status, headers, body = self._application.call(
    lambda: _invoke_asgi(
        self._app, raw, address, self._listener,
        state=self._application.scope_state(),
    )
)
```

- [x] Move socket acquisition into listener start; make partial acquisition exception-safe. Add nonjoining `request_stop`, active-connection ownership lock and terminal `closed`; join to actual termination. Runtime stop ordering is close admission, request_stop all listeners, stop application, stop/join all listeners, release only terminal references. Preserve primary failures and attempt remaining cleanup. Supervise application failure from `run_forever`; signal installation/restoration must be cleanup-protected.
- [x] Add tests for once-only shared lifecycle across both listeners, no acquisition/status write before startup succeeds, state-copy propagation, actual cancellation-finalizer completion before lifespan shutdown, partial bind/timeout/thread-start/status-write failures, accepted-socket stop race, all-resource cleanup despite one failure, duplicate start without destroying live service, health/protocol unchanged, unhealthy dispatch rejection and run-loop failure teardown. Block real storage/Reachy/Keychain boundaries explicitly in all fixtures.
- [x] Run focused tests and the three approved safe regression nodes in `.superpowers/sdd/installed-loop-regression-inventory.md`, Ruff check/format-check and targeted strict mypy. Do not run legacy fake-socket runtime test: it reaches real Keychain. Do not commit. Write `.superpowers/sdd/installed-loop-task-2-report.md` with RED/GREEN evidence and concerns.

## Integration and acceptance checklist

- [x] Root confirms each task's tests/source match the stable reviewed hashes and incremental 191-file baseline, then independent task reviews.
- [x] Run both new suites plus approved safe regressions together; resolve findings with focused reruns.
- [x] Final integrated concurrency review on the most capable model; no unresolved important findings.
- [x] Audit prior dirty files/HEAD/index, update durable checkpoint and recovery handoff. Claim this prerequisite only; full project, owner installed transport and home hardware validation remain incomplete.
