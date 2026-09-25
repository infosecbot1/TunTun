# Provider Stream Close Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Make actual nested stream owners join provider closure and accounting
before returning or exposing a successful terminal marker.

**Architecture:** One finite joined cleanup per existing owner, with a private
shared join/close utility. Runner owns provider identities and accounting; pipeline
owns its real per-segment runner. No new detached controller.

**Tech Stack:** Existing Python/asyncio, pytest synthetic provider/budget fixtures,
Ruff and mypy. No dependencies or public API changes.

## Global Constraints

- No Git writes, dependencies, network/listeners/browser/SSH/VPN/provider/Reachy, installed database, real credentials or commissioning.
- Existing offline tools and private synthetic fixtures only; preserve the captured384 prior dirty paths.
- Keep AsyncIterator[SpeechChunk] public signatures and existing retry ceilings, authorization/budget/route rules and backpressure.
- Successful ordered completion is provider close -> budget release/settlement -> turn reservation completion -> breaker outcome -> final marker/exception/retry.
- If provider close fails, do not account/mark reservation complete, emit final, retry or record success. Surface failure and preserve original body error context.
- Repeated caller cancellation waits for the entire owned close/accounting sequence; no fire-and-forget cleanup or GC proof.
- Completion means SOURCE/OFFLINE acceptance only, not full Phase 1/global privacy/home readiness.

## Ownership and baseline

Prefix privacy-stream-close captures384 prior dirty paths before these docs/source.
Task1 worker owns attempts.py, private utility and its new regression module. Root
Task2 owns output_pipeline.py and its new actual-pipeline regression module. Task2
first writes behavioral RED while Task1 tests/refactors independently, and adds the
utility import only after its interface is present. No shared-file edits. Root
owns docs, combined verification and ledger. Use apply_patch for manual edits.

Parallel refinement: Task1B owns only new
tests/integration/providers/test_stream_protocol_cleanup.py for Task1 Step3's
validation/lookahead/acquisition/distinct-source/no-hook/injected-yield matrix.
It uses independent actual-runner fixtures; no production or shared-test edits.
Task1 retains direct-error/cancellation/factory/close-failure cases and all source.
Include this additional test module in Task1 covering and Task3 final/static gates;
the final packet is six source/test plus two docs (three source files unchanged).

### Task 1: Joined provider-attempt completion

**Files:**
- Modify: apps/core/src/tuntun_core/services/providers/attempts.py
- Create: apps/core/src/tuntun_core/services/providers/_stream_cleanup.py
- Create: tests/integration/providers/test_attempt_stream_cleanup.py

**Interfaces:**
- private `async def join_cleanup(operation: Coroutine[Any, Any, T]) -> T`
- private `async def close_streams(*sources: object) -> None`
- unchanged AttemptRunner.run/stream, RetryPolicy and provider port signatures.
- Root pipeline consumes these exact two utility functions. No public export.

- [x] **Step 1: Add deterministic behavioral RED with actual AttemptRunner.**

Use existing test_attempt_runner._tts_template, RecordingBudget,
RecordingTurnAttempts, RecordingRouteAuthorizer, FakeClock. A custom provider
iterator must not self-close on __anext__ failure. Return one valid payload, then
raise a known error; record its explicit aclose event and actual budget/completion.
The essential failure assertion is:

```python
with pytest.raises(ValueError, match="source read failed"):
    await anext(stream)
assert source.closed  # currently false: real runner did not close it
assert attempts.all_completions_after_budget_commit(budget)
```

Keep strong references; release Event gates/join tasks/close sources in finally.
Run `.venv/bin/pytest tests/integration/providers/test_attempt_stream_cleanup.py -q --tb=short`.
Expected RED is source not closed or wrong close/accounting order, not import/setup.
Before changing source record actual output in the task report.

- [x] **Step 2: Implement the private joined owner and acquisition/close boundary.**

Implement generic join using this control flow, preserving cleanup result priority:

```python
try:
    task = asyncio.create_task(operation)
except BaseException:
    operation.close()
    raise
cancellation = None
while not task.done():
    try:
        await asyncio.shield(task)
    except asyncio.CancelledError as error:
        if cancellation is None:
            cancellation = error
result = task.result()
if cancellation is not None:
    raise cancellation
return result
```

close_streams obtains each optional aclose once, requires an awaitable, and awaits
it directly; identity-deduplicate the small acquired-source tuple (not a hash set).
Attempt every distinct handle in iterator/source order even after failure; surface
the first failure, retaining later failure as exception context. No new tasks
inside close_streams. Missing hooks remain legal; noncallable hooks fail normally.

Refactor stream per-attempt ownership so acquired source is retained before aiter,
one whole terminal coroutine closes iterator/source then performs exactly the
existing error-specific financial/breaker outcome. The exact invocation shape is:

```python
terminal_result = await join_cleanup(
    self._finish_stream_attempt(state, permit, source, iterator, outcome)
)
```

Use a small private outcome representation/helper as needed; it must distinguish
validated success, typed not-sent, transient, cancellation/GeneratorExit and other
errors. Preserve validation evidence codes and stable exceptions. Returned terminal
result supplies existing released-vs-settled retry decision; no retry after payload.
The helper awaits close_streams first; close failure attempts breaker abort, leaves
budget/completion unresolved and propagates close failure with body context. Do
not flatten typed causes, confuse caller cancellation with provider close failure,
or allow an exception from final-marker lookahead to bypass this boundary.

At valid final marker, join terminal completion before yielding. Track completion
locally so resume/close after final does not reclose or reaccount. On payload yield
exceptions (including ordinary exceptions) join failure completion before rethrow.
Reuse join_cleanup in _shield_terminal to dispose rejected unstarted coroutines;
remove now-unused _aclose if no caller remains. Do not change ordinary run policy.

- [x] **Step 3: Exercise all exits and cancellation/failure ownership.**

Parameterize actual runner cases: missing terminal, invalid chunk type, mismatched
request/sequence, empty payload, final with bytes/no prior payload, extra final item,
lookahead ordinary/typed/transient/cancellation errors, injected ordinary yield
exception; invoke-time versus read-time typed/transient outcomes. Existing tests
remain the baseline for exact budget/retry behavior. Add normal final explicit
close-before-accounting assertion using a custom exhausted-but-closeable iterator.

Use two Events for close and budget settlement; after each gate starts cancel the
request twice and assert it stays pending, then release and assert one terminal
pair/completion and eventual CancelledError. Cover distinct iterator/source close
order, aiter failure source close, no hook, sync/async close failure, invalid close
return, both identities attempted when first close fails, and task-factory rejection
before scheduling. Assert no false completion/success/retry and no unawaited
coroutine warnings; do not use GC as a completion witness.

- [x] **Step 4: Cover, freeze and report.**

Run `.venv/bin/pytest tests/integration/providers/test_attempt_stream_cleanup.py tests/integration/providers/test_attempt_runner.py -q --tb=short` plus Ruff/format on allthree owned files and strict mypy on both source files.
Append exact RED/GREEN/covering/statics, changed paths and concerns to
.superpowers/sdd/privacy-stream-close-task-1-report.md. Freeze for independent
spec/quality review; no commit. Tell root when helper interface is present.

### Task 2: Real output-pipeline nested ownership

**Files:**
- Modify: apps/core/src/tuntun_core/services/providers/output_pipeline.py
- Create: tests/integration/providers/test_output_stream_cleanup.py

**Interfaces:** Import join_cleanup and close_streams from Task1 private utility;
unchanged actual AttemptRunner.stream and output_pipeline_case fixture from
tests/integration/providers/test_output_pipeline.py.

- [x] **Step 1: Convert actual strong-reference diagnostic into RED.**

Capture-only wrappers retain/return original real runner/provider generators. Use
actual fixture validation, real pipeline and runner, synthetic provider/budget.

```python
validated = await pipeline.validate(response, route)
outer = pipeline.synthesize(validated, context)
assert (await anext(outer)).pcm
await outer.aclose()
assert retained_runner.ag_frame is None
assert retained_source.ag_frame is None
assert len(budget.terminal_pairs) == len(attempts.completed) == 1
```

Assert immediately without GC/sleep; finally close all retained handles. Run
`.venv/bin/pytest tests/integration/providers/test_output_stream_cleanup.py -q --tb=short`.
Expected RED: retained real runner/source remains open after outerclose. Add gated
provider close and settlement for repeated-cancellation matrix after basic proof.

- [x] **Step 2: Join actual per-segment owner close.**

Replace only bare forwarding loop with this ownership boundary and utility import:

```python
stream = self._attempt_runner.stream(
    attempt.template,
    RetryPolicy(max_attempts=2, base_delay_ms=1),
    invoke,
    prepare_authorization=attempt.authorization_preparer,
)
try:
    async for chunk in stream:
        yield chunk
finally:
    await join_cleanup(close_streams(stream))
```

Keep all existing DLP/consent/binding behavior and synchronous segment factory
semantics. No fake runner, detached controller or new provider hook.

- [x] **Step 3: Gate early/final/failed close and preserve segment sequencing.**

Test strong-reference early close, close after final marker, full multi-segment
exhaustion, unstarted outer close, ordinary exception injected into outer yield,
and source-close failure no second segment/no false completion. For cancellation,
separately gate provider close and budget settlement in actual real-owner path,
cancel caller twice at each stage, prove pending until release and one completion.
Use Events and watchdog wait_for; robust finally cleanup. Existing tests prove
consent/DLP/backpressure; do not weaken those checks.

Run both pipeline modules and both runner modules; Ruff/format both ownedfiles and
strict output_pipeline mypy. Record exact results in
.superpowers/sdd/privacy-stream-close-task-2-report.md, freeze and review.

### Task 3: Integrated source/offline acceptance

**Files:** two specs/plans, scratch evidence/ledger and outer recovery handoff only.

- [x] Run all five runner/pipeline suites plus tests/unit/poc/test_openai_poc_voice.py,
  tests/integration/test_live_voice_sql_sessions.py,
  tests/integration/test_installed_guest_context_lifecycle.py,
  tests/integration/providers/test_native_privacy_routes.py,
  tests/integration/test_native_session_admission.py,
  tests/integration/test_native_session_admission_queue.py and
  tests/integration/budget/test_turn_cancellation_drain.py. Persist unique JUnit,
  run six-file Ruff/format and strict threesource mypy/full diff check.
- [x] Resolve independent task and fresh integrated review findings against exact
  six-source/test plus two-doc packet. Inspect all cross-task owner obligations.
- [x] Verify reviewed hashes and384-path preservation with authorized overlaps only;
  close checkboxes after acceptance, leave full Phase1 goal active. No Git writes.
