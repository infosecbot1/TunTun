# Task2 — Privacy runtime observations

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

### Task 2: Real component/supervisor observation ownership

**Files:**
- Modify: apps/core/src/tuntun_core/services/privacy/component_reconciliation.py
- Modify: apps/core/src/tuntun_core/services/privacy/supervisor.py
- Create: tests/unit/privacy/test_supervisor_observations.py

**Consumes:** Task1 store/opaque operations. **Produces:** optional observation-enabled
central reconcile and supervisor without changing existing return values.

- [ ] Write RED exercising actual central reconciler and real native supervisor:
  immediate ACK, invalid receipt, post-await stale generation, late adopted ACK,
  registry fallback,caller cancellation,clock failure. Test native outcomes as well
  as source facts. Record RED before production edits.
- [ ] Central constructor takes observations=None; reconcile takes keyword
  observation_operation=None and preserves the actual adapter/strict matcher:

~~~python
request_handle = observations.request_started(observation_operation, request) if observations is not None else None
receipt = await port.acknowledge_privacy_component(request)
require_component_receipt_matches_request(request, receipt)
if observations is not None:
    observations.acknowledgement_received(request_handle, request, receipt)
return receipt
~~~

  The store's hooks contain failures; adapter/matcher exceptions stay outside that
  boundary. Absent handles do not disable real execution or retry an invocation.
- [ ] Supervisor optional observation_store=None; register after native close
  before await, and thread handle through finish-registry lambda,
  _finish_without_registry,_finish and _start_ack_task:

~~~python
if observation_operation is None:
    coroutine = self._components.reconcile(request)
else:
    coroutine = self._components.reconcile(request, observation_operation=observation_operation)
~~~

  Read exact call propagation in privacy-observation-integration-plan-input.md.
  Never look up a new operation after waiting for the activation lock.
- [ ] GREEN new module plus test_post_response_worker_supervisor.py and
  tests/security/test_privacy_end_to_end.py. Scoped Ruff/format/strictmypy.
- [ ] Self-review/report task-2-report and independent Spec+Quality review.
  No commits or unrelated fixture edits.


Full report .superpowers/sdd/privacy-observations-task-2-report.md. RED/GREENcommands+outputs,hashes,scope/concerns,terminalhandles required. No commit.

