# Owner Privacy Observation: Existing Regression Map

Scope: read-only source/test mapping for a process-local current-authority privacy observation source. This document records existing seams, tests, fixtures, and compatibility risks only; it does not select a design or propose a schema/UI change.

## 1. Native close / authority event

The real close seam is `PrivacySupervisor.activate()`: it calls `authority.close_and_capture()` before its first `await`, then reads `native_close.seed` and `native_close.closed_monotonic` (`apps/core/src/tuntun_core/services/privacy/supervisor.py:139-145`). If the native tick is absent or the authority monotonic read is invalid, activation returns the last-resort receipt (`supervisor.py:143-159`). A close observation therefore has to respect the returned seed even on the degraded post-CAS paths; a timestamp is not guaranteed.

Existing regressions:

- `tests/unit/privacy/test_authority_store.py:100-123` proves a successful close returns the new generation, derived receipt/job IDs, native monotonic tick, and performs no DB/filesystem I/O.
- `tests/unit/privacy/test_authority_store.py:134-161` covers reopen-first and close-first ordering.
- `tests/unit/privacy/test_authority_store.py:198-221` proves native tick-return and post-CAS-return faults still leave the incremented generation closed, while the returned monotonic value is `None` and a failure code is present.
- `tests/unit/privacy/test_authority_store.py:224-259` covers consecutive/reused post-CAS exceptions.
- `tests/unit/privacy/test_native_atomic.py:56-86` proves the native CAS/tick order and the reopen/close linearization.
- `tests/unit/privacy/test_native_atomic.py:116-159` proves capture/return failures occur after close and never reopen or roll back the generation.
- `tests/unit/privacy/test_post_response_worker_supervisor.py:2749-2768` uses `NativeDomainAuthority` (`:2145-2160`) to prove supervisor deadlines use the authority's native monotonic domain, not the event-loop/worker clock.
- `tests/security/test_privacy_end_to_end.py:148-186` proves real authority closure precedes successful component acknowledgements and the complete edge receipt.
- `tests/security/test_privacy_end_to_end.py:190-216` covers 16 concurrent activations and a failed finish registry while preserving one component fanout per authority generation.
- `tests/integration/faults/test_scenario_gate.py:224-285` and `packages/testing/src/tuntun_testing/privacy_supervisor_probe.py:464-530,663-712,783-829` exercise the production supervisor with real SQLCipher composition and assert at least one native close.

Fixture/compatibility risks:

- `StaticAuthority` and `NativeDomainAuthority` are structural test doubles, not real `PrivacyAuthorityStore`s (`test_post_response_worker_supervisor.py:2114-2160`). A new method required directly on the authority would break these fixtures.
- There are 11 direct `PrivacySupervisor(...)` constructions in `test_post_response_worker_supervisor.py:2755-3177`, plus constructors in `tests/e2e/test_privacy_interrupt.py:700-706`, `tests/security/test_privacy_end_to_end.py:159-165,194-200`, and `tests/integration/faults/state_boundary_support.py:788-794`. A new required supervisor constructor argument must be threaded through all of them or remain compatible.
- The production probe pins `privacy_process_epoch` to a deterministic UUID (`privacy_supervisor_probe.py:523-526`) and caches one harness per event loop/mode (`:644-660`). Observation tests must not infer a fresh epoch merely because a new activation is run within that harness.
- The CAS-first fault path is the key ordering trap: observing before `close_and_capture()` could report an uncommitted generation; refusing to observe because `closed_monotonic` is absent would lose a close that the native word already committed.

## 2. Component request and validated receipt

The central validated-receipt seam is `PrivacyComponentReconciler.reconcile()`: it validates the exact request, awaits the selected port, calls `require_component_receipt_matches_request`, and only then returns (`apps/core/src/tuntun_core/services/privacy/component_reconciliation.py:248-260`). The supervisor creates per-component requests and tasks at `supervisor.py:278-290`; completed immediate receipts are validated again before being counted at `:299-307`; unfinished tasks are adopted at `:308-317` and again in the `finally` fallback at `:363-376`.

The worker has two late/global validation paths:

- A late adopted ACK is used by job processing and marked once only after validation; `tests/unit/privacy/test_post_response_worker_supervisor.py:2269-2299` proves no duplicate stop and one durable component marker.
- Global component results are validated before the ACK task is forgotten (`apps/core/src/tuntun_core/workers/privacy_post_response_worker.py:968-995`). Invalid results are converted into partial errors, not successful component observations.

Existing regressions:

- `test_post_response_worker_supervisor.py:2364-2429` provides `SupervisorAckPort` and `component_reconciler_with`, supporting `ok`, `hang`, wrong-generation, generic-object, and incomplete-Reachy receipts.
- `:2433-2480` proves hostile exact-looking objects and incomplete Reachy receipts are rejected centrally.
- `:2484-2700` covers malformed request/receipt contracts and incomplete safety receipts.
- `:2772-2795` proves a deadline-tail ACK remains live, uncancelled, and is adopted by the worker.
- `:3076-3107` covers partial ACK-task creation failure while preserving already-started adoption.
- `:3111-3137` covers failed queue offer and eventual pruning of an adopted terminal task.
- `:3141-3160` proves wrong/generic/incomplete Reachy results never count as `edge_acknowledged`.
- `:3163-3188` covers caller cancellation while the finish remains queryable and produces one job.
- `:1001-1075` covers replacement/pruning of adopted tasks and rejection of corrupt adopted receipts without publishing a component marker.
- `:1698-1729` covers corrupt adopted receipts during global reconciliation.
- `:2201-2300` covers global retry reuse, repeated retry without waiter growth, and late job-ACK harvesting.
- `tests/integration/privacy/test_global_reconciliation_runtime.py:124-161,254-290` supplies immediate and gated real component ports in a runtime with real authority/reconciliation boundaries; `:615-711` covers stale-generation completion and concurrent attempts.

Fixture/compatibility risks:

- `worker_with()` is the main unit factory (`test_post_response_worker_supervisor.py:775-805`); a required worker constructor argument breaks almost every worker test unless added there.
- `ScriptedComponents` is a higher-level reconciler double, while `component_reconciler_with()` exercises the real central validator. A regression that only records calls from `ScriptedComponents` cannot prove “validated receipt” semantics.
- Immediate supervisor ACKs and late worker ACKs share the real `PrivacyComponentReconciler`, but they complete in different owners. Tests need both surfaces; otherwise a source placed only after the supervisor wait misses adopted completions, and one placed only in the worker misses immediate completions.
- `tests/e2e/test_privacy_interrupt.py:656-706` is the reusable real-SQL supervisor harness. It owns a `FakeClock`, real authority, real reconciler, real repository, worker, and supervisor; any new required worker/supervisor dependency must be added there. The activation path at `:787-812` proves the job persisted against the activation receipt.
- `tests/integration/faults/state_boundary_support.py:757-803` has another structural runtime clock plus direct worker/supervisor construction used by fault scenarios.

## 3. Startup and periodic global recovery

`global_reconcile_once()` binds an attempt to `(source, process_epoch, generation, raw_word)` and reuses only that exact attempt (`apps/core/src/tuntun_core/workers/privacy_post_response_worker.py:866-911`). It creates component/effect operations at `:919-949`, validates all results at `:968-995`, rejects any partial set at `:996-998`, rechecks current authority scope before credit at `:999-1006`, and increments success counters only after that check at `:1007-1011`.

Startup calls the same method with source `startup_recovery`, then drains durable jobs (`worker.py:1013-1033`). Periodic recovery first recovers stale jobs, persists accepted drafts, and drains jobs; only a requested sweep under a closed authority calls global recovery with source `periodic_recovery` (`:1035-1063`). `PrivacyPostResponseLifecycle.start()` runs startup recovery before spawning the periodic task (`apps/core/src/tuntun_core/bootstrap/lifecycle.py:593-625`). Production starts privacy after the foundation and before timer/offline runtimes (`apps/core/src/tuntun_core/bootstrap/container.py:3061-3075`).

Existing regressions:

- `test_post_response_worker_supervisor.py:1185-1291` covers global guards, mismatched receipts, stale reopen/reclose, and duplicate concurrent invocations.
- `:1469-1495` covers malformed and foreign authority observations; `:1496` onward covers retaining the exact global observation/four-part key.
- `:1698-1796` covers corrupt adopted global ACKs, open/failed/partial/success periodic sweep state, and fatal/corrupt periodic behavior.
- `:1800-1817` covers periodic cancellation versus unexpected cancellation with `BlockingClock`.
- `:2164-2177` proves startup requires an authority and always attempts the closed global sweep.
- `:2181-2265` covers prior-generation attempt eviction and non-cancelable Reachy reuse across global retries.
- `:3205-3332` provides lifecycle structural workers and verifies recovery-before-ready, deferral polling, periodic shutdown ordering, corruption, and shutdown drain.
- `tests/integration/privacy/test_global_reconciliation_runtime.py:262-291` builds a real native runtime with an injected `_WorkerClock` (`:66-81`); `:615-711` covers stale scope and same-attempt concurrency.
- `tests/integration/privacy/test_global_reconciliation_sql_lifetime.py:713-780` gates a real SQL commit, cancels the global caller, and proves the page commit owner and old scope stay live with zero completion credit.
- `tests/integration/identity/test_production_container_wiring.py:691-764` proves exactly one production native privacy graph and a real periodic global reconciliation; `:2277-2398` verifies privacy lifecycle startup order and `:2402-2501` cleanup after a later timer-start failure.

Fixture/compatibility risks:

- `ManualClock` carries independently controlled UTC and monotonic values (`test_post_response_worker_supervisor.py:80-103`); `BlockingClock` gates sleeps (`:105-114`). `_WorkerClock` in the connected runtime intentionally delegates wall time but uses loop monotonic and blocks heartbeat sleeps (`test_global_reconciliation_runtime.py:66-81`). A process-local source that timestamps events must preserve clock injection and must not silently switch tests to real wall time.
- `LifecycleWorker` only implements the current structural worker protocol (`test_post_response_worker_supervisor.py:3205-3240`). Requiring lifecycle to call a new worker method will break these lifecycle-only tests unless their doubles are extended.
- The disabled production path returns `None` before requiring adapters (`apps/core/src/tuntun_core/bootstrap/container.py:2951-2973`). `tests/integration/identity/test_production_container_wiring.py:659-688` asserts no privacy runtime/authority exists. A source added to composition must not make disabled composition construct privacy state or require privacy adapters.
- `PrivacyPostResponseProductionRuntime` has seven required fields (`container.py:1355-1363`). Two tests instantiate it manually (`test_production_container_wiring.py:2344-2352,2466-2474`); adding a required runtime field breaks both.
- Global completion is credited only after all component/effect validation and the final current-scope check. Partial/error paths are deliberately retryable and must not be asserted as complete observations.

## 4. Focused commands

These are the repository's existing `.venv/bin/pytest` style (also recorded in `docs/superpowers/plans/2026-09-21-global-privacy-reconciliation.md:423,494,560,624`):

```sh
.venv/bin/pytest -q tests/unit/privacy/test_authority_store.py tests/unit/privacy/test_native_atomic.py
.venv/bin/pytest -q tests/unit/privacy/test_post_response_worker_supervisor.py -k 'supervisor or component or adoption or late or startup or periodic or global or lifecycle'
.venv/bin/pytest -q tests/security/test_privacy_end_to_end.py tests/e2e/test_privacy_interrupt.py
.venv/bin/pytest -q tests/integration/privacy/test_global_reconciliation_runtime.py tests/integration/privacy/test_global_reconciliation_sql_lifetime.py
.venv/bin/pytest -q tests/integration/identity/test_production_container_wiring.py -k 'privacy'
.venv/bin/pytest -q tests/integration/faults/test_scenario_gate.py -k 'privacy_probe'
```

No tests were run for this source-map task; the commands above are regression targets, not execution claims.

## 5. Concrete test gaps relevant to the source

The current suite proves close ordering, validation, late adoption, durable markers, and global-sweep credit independently, but it has no process-local observation-source fixture or assertions for emitted observation ordering/timestamps. In particular, no existing test asserts:

- one close event for a native post-CAS/tick fault with a missing timestamp;
- request emission followed only by a centrally validated component completion event;
- one component completion across immediate-supervisor and late-adopted worker ownership;
- startup versus periodic source attribution in emitted observations;
- disabled composition creates no observation source;
- injected wall/monotonic clocks, rather than ambient system time, determine observation timestamps.

Those are the actual regression holes; existing tests provide the surrounding fault and lifecycle scaffolding.
