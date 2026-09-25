### Task 3: Actual AttemptRunner lexical and stream lifetime

**Files:** Modify apps/core/src/tuntun_core/services/providers/attempts.py; create
tests/integration/providers/test_attempt_operation_lifetime.py. Report
.superpowers/sdd/provider-operation-drain-task-3-report.md.

- [ ] Write deterministic actual-runner RED holding preauthorization, retry delay
  and terminal settlement, with real tracker drain. Use existing RecordingBudget/
  RecordingRouteAuthorizer only for scheduling; SQL proof belongs Task2. Preserve
  originals in actual OutputPipeline stream migration/explicit close assertions.
- [ ] Add exact optional operations constructor and private lexical context helper.
  Resolve template binding/enter after pure validation before firstawait; finally
  finish_body. Keep one lease through retries and check require_active at each
  retry entry. Indent the actual body rather than introduce unowned forwarding.

```python
with self._operation(template) as operation:
    # Existing attempt loop and joined terminal effects stay in this region.
    if operation is not None:
        operation.require_active()
```

At both real stream yields:

```python
if operation is not None:
    operation.suspend_body()
try:
    yield chunk
finally:
    if operation is not None:
        operation.resume_body()
```

Outer payload error handler stays outside this yield's finally, ensuring cleanup
is driven by the resumed real task. Mark private source close unproven immediately
after invoke returns and proven only after actual close_streams succeeds. Any
exceptional escape with unproven acquired source faults tracker before body finish,
including rejected cleanup task creation. Do not fault merely for accounted
completion callback failure after source close. Preserve all original exceptions.
- [ ] Verify actual pre-reserve, retry, settlement, caller-remains-live, stream
  driver migration, suspended unclosed stream, neverstarted generator, repeated
  cancellation, closefailure and taskfactoryrejection. All five existing provider
  runner/pipeline suites must pass. Ruff/format2 and strict attempts mypy; freeze
  and independently review, no changes to accepted helper/pipeline without evidence.

