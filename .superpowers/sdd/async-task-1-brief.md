### Task 1: Serial execution primitive and persisted receipt lifetime

**Files:** Create scripts/release_async.py and tests/unit/test_release_async.py. Modify scripts/release_action_approval.py. Add tests/integration/storage/test_release_receipt_async_lifetime.py. Existing receipt tests are regression consumers.

**Interfaces:**
- Produces `async def drain(awaitable: Awaitable[T]) -> T`: retain task/future, repeated shield, retrieve terminal outcome, propagate recorded cancellation with secondary failure preserved.
- Produces `SerialWorker(finalizer: Callable[[], None])`, `call(operation: Callable[[], T]) -> T`, `async acall(operation: Callable[[], T]) -> T`, `close() -> None`, `async aclose() -> None`.
- One lazy ThreadPoolExecutor(max_workers=1). Atomically admit ordinary jobs until close seals admission; a single retained finalizer future runs after admitted jobs. Finalizer and executor shutdown attempted on every path. Reentrant worker calls reject rather than deadlock. Sync call/close reject an active event loop before submission.
- All action verifier sync and async Runner access uses its own SerialWorker, including never-used close. Keep _runner inspectable and existing authorization code unchanged.

- [ ] Write worker RED tests with threading.Event gates: repeat cancellation stays pending until release; cancellation plus worker error retrieves outcome; FIFO serialization and identical thread identity; close racing pending job waits; close seals later admission; concurrent close shares one finalizer; finalizer failure still joins executor; reentrant and active-loop sync calls reject before execution.
- [ ] Run `.venv/bin/python -m pytest -q tests/unit/test_release_async.py` and record expected missing-feature failures.
- [ ] Implement SerialWorker/drain and receipt integration; preserve Runner.close in a finally even when factory close raises, preserve primary failure.
- [ ] Promote real receipt diagnostic into pytest regressions using _executed_release_authority: actual reload delegates before event hold; cancel twice, verify task pending while transaction held, release, assert cancellation and clean transaction; concurrent verify/close; sync→async calls retain same worker/loop; denial/failure and unused close.
- [ ] Run `.venv/bin/python -m pytest -q tests/unit/test_release_async.py tests/integration/storage/test_release_receipt_async_lifetime.py tests/acceptance/test_release_action_approval.py`; Ruff/format/compile changed files. Report RED/GREEN, no commit.

Test boundary pattern:
```python
verification = asyncio.create_task(verifier.verify(receipt_id, binding, approved_at))
await entered.wait()
verification.cancel()
await asyncio.sleep(0)
verification.cancel()
await asyncio.sleep(0)
assert not verification.done()
worker_loop.call_soon_threadsafe(release.set)
with pytest.raises(asyncio.CancelledError):
    await verification
assert factory._active_owner is None
await verifier.aclose()
assert factory._closed
assert verifier._runner is None
```

