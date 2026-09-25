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

- [ ] Write focused TDD tests using real in-process ASGI callables/events and no sockets. Initial behavior test creates a lifespan app recording `asyncio.get_running_loop()` at startup/shutdown and an async request factory recording the same; after two calls and stop, assert all identities equal, startup/shutdown each once, worker survives between calls, owner is closed. Add failure-state tests incrementally before implementation.

```python
owner = OwnedServiceApplication(app)
owner.start()
assert owner.healthy
assert owner.call(read_loop) is owner.call(read_loop)
owner.stop()
assert owner.closed and not owner.healthy
assert events == ["startup", "request", "request", "shutdown"]
```

- [ ] Run `.venv/bin/pytest -q tests/unit/deploy/test_service_application.py`; capture the expected missing-behavior RED, not an unrelated environment error.
- [ ] Implement the focused owner. Admission locking must cover queue submission and closure; no lock held while waiting for loop/thread. Invoke factories only on the owner loop after rechecking admission and lifespan liveness. Track actual asyncio tasks, settle each cross-thread waiter exactly once, cancel requests once and await finalizers before lifespan shutdown. Strictly supervise ASGI messages and the invocation task; all BaseException outcomes are owned and callers never become stranded. Single-use start, idempotent/concurrent stop, same-thread blocking-call rejection, shallow state copies and terminal `closed` are mandatory. Loop shutdown finalizes residual tasks, async generators and default executor before closure.
- [ ] Cover startup-failed, wrong/duplicate events, return before/just-after startup-complete, unexpected post-start termination, shutdown-failed/return-without-message, cancellation-resistant request cleanup released by a test event, queued submissions racing stop, factory exception/BaseException, request exception/BaseException, reentrant calls, repeated/concurrent stop, and state-copy isolation. Test cleanup uses finally blocks so assertion failures cannot leave owned threads behind.
- [ ] Run focused pytest, Ruff check/format-check and strict mypy with existing source roots; record exact commands/results and self-review. Do not commit. Write `.superpowers/sdd/installed-loop-task-1-report.md` with RED/GREEN evidence, files and concerns.
