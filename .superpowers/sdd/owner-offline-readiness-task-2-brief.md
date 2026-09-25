### Task 2: Owned bounded-age lifecycle and observation tokens

**Files:** create `apps/core/src/tuntun_core/offline/readiness.py` and
`tests/unit/offline/test_readiness.py`. Do not edit container in this task.

**Consumes:** Task 1 exact inspection. **Produces:**
```python
type OfflineAsrInitializationState = Literal[
    "not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped"
]
class OfflineAsrStatusSnapshot:
    state: OfflineAsrInitializationState
    asr_observed_at: datetime
class OfflineAsrStatusLifecycle:
    def __init__(self, clock: ClockPort) -> None: ...
    def bind(self, recognizer: object | None) -> None: ...
    async def start(self) -> None: ...
    async def stop(self) -> None: ...
    def snapshot(self) -> OfflineAsrStatusSnapshot: ...
    def revalidate(self, snapshot: OfflineAsrStatusSnapshot) -> None: ...
```

- [ ] RED: fake UTC/monotonic clock and real owned thread coordinated by events, not sleeps. Test pre-start/late bind, unbound/unsupported, checking→ready, 240 refresh/300 expiry, refresh failure, no concurrent probe, rebind late-result suppression, duplicate start, stop-before-start/idempotence/repeated cancellation drain, cross-thread/loop bind rejection, foreign/equal-looking/tampered/expired tokens, wall/monotonic rollback/nonfinite. Bound every test wait and always release thread events in finally.

```python
source = OfflineAsrStatusLifecycle(clock)
unbound = source.snapshot()
assert unbound.state == "not_configured"
source.revalidate(unbound)
source.bind(object())
with pytest.raises((RuntimeError, PermissionError)):
    source.revalidate(unbound)
assert source.snapshot().state == "unverified"
```

- [ ] Implement one coordinator and at most one shielded retained executor future. Bind changes private observation authority and signals the existing event, never creates work. Only exact LocalAsrRecognizer is inspected. Worker publishes checking, awaits cleanup-complete result, validates generation, publishes ready/unverified/unavailable, then waits 240 seconds or binding event. New binding preempts wait, not native work. Snapshot is frozen/redacted with private source+observation provenance and strict shape validation. Stale derives without rewriting ASR time; revalidation compares current derived state/provenance, not public equality. Stop publishes stopped first and drains through caller cancellation; no unobserved future/task errors.
- [ ] Run `.venv/bin/pytest tests/unit/offline/test_readiness.py tests/unit/offline/test_local_asr_readiness.py -q --tb=short`, Ruff/format/strict mypy. Write Task 2 report with RED/GREEN and ownership proof; freeze for independent review.

