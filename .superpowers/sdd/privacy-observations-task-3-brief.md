# Task3 — Privacy runtime observations

Read this first: exact task requirements. Selected design:
docs/superpowers/specs/2026-09-21-privacy-runtime-observations-design.md.
The task is not authorized for implementation until root explicitly dispatches it.
No Git/install/live actions. Shared accepted source API comes from Task1 review.

## Global Constraints

- One exact authority instance and exact native epoch/raw word/generation scope.
- At most3operation registrations and9canonical winning component observations; no event history.
- Prospective initial_closed capture at construction, no synthetic activation or generation increment.
- UTC timestamps are real process observations; no clamping, GET clock, historical borrowing or physical-success inference.
- Clock faults are contained and unhealthy for that token; native/adapter/worker outcomes remain unchanged.
- Nonblocking telemetry locks; no I/O,await or external callback in the publication critical section.
- No new public DTO,route,authority,dependency,durable schema or response deadline.
- Preserve existing dirty work. apply_patch only; no Git writes/worktree creation/install/network/live actions.
- Use exact baseline beforecopies and existing runtimes; record behavioral RED before production edits.
- User-requested parallelism allows Tasks2/3 and then Task4 on disjoint files after Task1 API review.
- Full Privacy reader/projection/UI and fullPhase1 remain required outside this producer increment.

### Task 3: Actual worker retry/global captured scope

**Files:**
- Modify: apps/core/src/tuntun_core/workers/privacy_post_response_worker.py
- Create: tests/unit/privacy/test_worker_observations.py

**Consumes:** Task1 store/handles and Task2 optional reconcile keyword.
**Produces:** actual same-instance retry/global observation provenance.

- [ ] RED real reconciler tests: current retry,unregistered historical row,DBawait
  generation race,global immediate/partial/late success,reused attempt,source
  slots and stale completion. Existing marker alone must produce no new ACK.
- [ ] Add observation_store=None and optional protocol/factory keyword. Capture
  lookup BEFORE pending_components await:

~~~python
job = claim.job
operation = (
    self._observation_store.operation_for_activation(
        job_id=job.job_id, generation=job.authority_generation,
        turn_id=job.activation.turn_id,
    )
    if self._observation_store is not None else None
)
pending_components = await self.repository.pending_components(claim, self._clock.now())
~~~

  Preserve the repository call signature. Thread only captured operation to fresh
  component factories. No observer call in adoption,SQL marker or harvested receipt.
- [ ] Add optional observation_operation field to _GlobalPrivacyAttempt. Register
  only in its existing new-attempt branch from actual receipt/current observation;
  exact receipt.receipt_id is component job ID, turn=None. Reuse stored handle on
  retries, retain through partial/timeouts, retire only after existing final scope
  validation succeeds. Preserve all12operation semantics and counters.
- [ ] GREEN new module plus test_post_response_worker_supervisor.py and connected
  tests/integration/privacy/test_global_reconciliation_runtime.py.
  Scoped Ruff/format/strictmypy; record any inherited fixture typing qualifications.
- [ ] Self-review/report task-3-report and independent Spec+Quality review.


Full report .superpowers/sdd/privacy-observations-task-3-report.md. RED/GREENcommands+outputs,hashes,scope/concerns,terminalhandles required. No commit.

