# Current Privacy Runtime Observations Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox syntax for tracking.

**Goal:** Retain truthful bounded current-authority events from the actual runtime for the unfinished owner Privacy page.
**Architecture:** Authority owns one immutable observation source; actual central component calls carry captured opaque operation/request handles through supervisor and worker. Composition injects one source without changing native/cancellation/accounting outcomes.
**Tech Stack:** Existing Python3.12,native atomic extension,pytest,Ruff,mypy and private synthetic SQLCipher fixtures. No new dependencies.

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

### Task 1: Bounded source and actual authority events

**Files:**
- Create: apps/core/src/tuntun_core/services/privacy/observations.py
- Modify: apps/core/src/tuntun_core/services/privacy/authority_store.py
- Create: tests/unit/privacy/test_runtime_observations.py

**Interfaces:** Implement every exact interface in the selected design. The source is optional at authority construction and owns immutable current-token observations. Runtime imports between authority/observations/reconciler must be localized or TYPE_CHECKING-only to avoid cycles.

- [x] Write behavioral RED using the real current PrivacyAuthorityStore. The first witness can instantiate the existing constructor and assert that construction-time observation support is present before adding its new keyword:

~~~python
def test_authority_exposes_optional_observation_source():
    authority = PrivacyAuthorityStore(UUID(int=1))
    assert hasattr(authority, "observations")
    assert authority.observations is None
~~~

  Then exercise actual UTC-injected construction,close,reopen and all scope/clock/bounds
  requirements with real requests/receipts. Use gated clocks/threads for contention;
  never add production test-only helpers.
- [x] Run .venv/bin/pytest tests/unit/privacy/test_runtime_observations.py -q and
  record the intended missing-behavior failure; import-only failure is insufficient.
- [x] Implement frozen snapshot/component records and opaque issuer-bound handles.
  Required data shape:

~~~python
@dataclass(frozen=True, slots=True)
class PrivacyComponentObservation:
    request: PrivacyComponentAckRequest
    requested_at: datetime | None
    acknowledged_at: datetime | None
    downstream_receipt_id: UUID | None

@dataclass(frozen=True, slots=True)
class PrivacyRuntimeObservation:
    authority: PrivacyAuthorityObservation
    origin: Literal["initial_closed", "activation_close", "verified_owner_reopen"]
    authority_observed_at: datetime | None
    observed_at: datetime | None
    revision: int
    clock_healthy: bool
    closed_monotonic_ns: int | None
    tick_failure_code: str | None
    components: tuple[PrivacyComponentObservation | None, ...]
~~~

  Store exact source identity in private opaque handles and retain accepted snapshot
  identity for revalidate. Maintain3origin slots,9canonical component positions,
  sticky per-token clock health and nonblocking publication. register_operation
  validates origin/job/turn/exact native observation and returns None on mismatch;
  activation lookup only returns a previously registered matching handle.
  request_started captures one invocation's stamp. acknowledgement_received uses
  that handle and exact matcher; first valid ACK keeps its own paired request time.
  finish_operation removes only the exact registration, retaining published facts.
- [x] Instrument actual authority lifecycle while preserving native outputs:

~~~python
def __init__(self, process_epoch, initial_generation=1, *, observation_clock=None):
    # Existing validation/native creation and lock-free check remain.
    # After existing fields are initialized, construct optional bound store.
    self._observations = None
    if observation_clock is not None:
        try:
            self._observations = PrivacyObservationStore(self, observation_clock)
            self._observations.record_authority("initial_closed", self.state_snapshot())
        except BaseException:
            self._observations = None

@property
def observations(self):
    return self._observations
~~~

  In close_and_capture record decoded resulting token and native tick/failure before
  returning existing PrivacyNativeClose. On successful reopen record the new OPEN
  token. Hook failures cannot escape or alter the policy result. Same exhausted
  token preserves first authority evidence; stale callbacks cannot replace it.
- [x] GREEN: .venv/bin/pytest tests/unit/privacy/test_runtime_observations.py tests/unit/privacy/test_authority_store.py tests/unit/privacy/test_native_atomic.py -q.
  Run Ruff/format on3files and strict mypy on2sources. Preserve inherited warnings.
- [x] Self-review/report .superpowers/sdd/privacy-observations-task-1-report.md:
  commands,RED/GREEN,hashes,bounds/concurrency reasoning,all terminal handles,concerns.
  Independent Spec+Quality review before consumers. No commit.

### Task 2: Real component/supervisor observation ownership

**Files:**
- Modify: apps/core/src/tuntun_core/services/privacy/component_reconciliation.py
- Modify: apps/core/src/tuntun_core/services/privacy/supervisor.py
- Create: tests/unit/privacy/test_supervisor_observations.py

**Consumes:** Task1 store/opaque operations. **Produces:** optional observation-enabled
central reconcile and supervisor without changing existing return values.

- [x] Write RED exercising actual central reconciler and real native supervisor:
  immediate ACK, invalid receipt, post-await stale generation, late adopted ACK,
  registry fallback,caller cancellation,clock failure. Test native outcomes as well
  as source facts. Record RED before production edits.
- [x] Central constructor takes observations=None; reconcile takes keyword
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
- [x] Supervisor optional observation_store=None; register after native close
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
- [x] GREEN new module plus test_post_response_worker_supervisor.py and
  tests/security/test_privacy_end_to_end.py. Scoped Ruff/format/strictmypy.
- [x] Self-review/report task-2-report and independent Spec+Quality review.
  No commits or unrelated fixture edits.

### Task 3: Actual worker retry/global captured scope

**Files:**
- Modify: apps/core/src/tuntun_core/workers/privacy_post_response_worker.py
- Create: tests/unit/privacy/test_worker_observations.py

**Consumes:** Task1 store/handles and Task2 optional reconcile keyword.
**Produces:** actual same-instance retry/global observation provenance.

- [x] RED real reconciler tests: current retry,unregistered historical row,DBawait
  generation race,global immediate/partial/late success,reused attempt,source
  slots and stale completion. Existing marker alone must produce no new ACK.
- [x] Add observation_store=None and optional protocol/factory keyword. Capture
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
- [x] Add optional observation_operation field to _GlobalPrivacyAttempt. Register
  only in its existing new-attempt branch from actual receipt/current observation;
  exact receipt.receipt_id is component job ID, turn=None. Reuse stored handle on
  retries, retain through partial/timeouts, retire only after existing final scope
  validation succeeds. Preserve all12operation semantics and counters.
- [x] GREEN new module plus test_post_response_worker_supervisor.py and connected
  tests/integration/privacy/test_global_reconciliation_runtime.py.
  Scoped Ruff/format/strictmypy; record any inherited fixture typing qualifications.
- [x] Self-review/report task-3-report and independent Spec+Quality review.

### Task 4: Production composition, connected proof and acceptance

**Files:**
- Modify: apps/core/src/tuntun_core/bootstrap/container.py
- Create: tests/integration/privacy/test_runtime_observation_composition.py
- Root evidence/spec/plan/checkpoint documents only.

**Consumes:** Tasks1–3 exact interfaces.
**Produces:** enabled real production graph owns one source; disabled graph none.

- [x] RED in real container tests: constructor-time initial_closed time retained;
  source same object for authority/reconciler/supervisor/worker; disabled source
  absent; actual supervisor and startup/global flows update that source.
- [x] Pass observation_clock=clock at actual authority creation near2314, not
  after construction at the later runtime builder. Later wire one shared source:

~~~python
observations = authority.observations
component_reconciler = PrivacyComponentReconciler(
    cast(Mapping[Any, Any], component_ports), observations=observations,
)
~~~

  Add this exact keyword to the existing worker and supervisor calls without
  replacing their existing arguments:

~~~python
observation_store=observations,
~~~

  Retain runtime's7required fields; no disabled-path new requirements.
- [x] GREEN connected new module, all3newunitmodules, original authority/native/
  worker/supervisor, privacy end-to-end/e2e, global runtime/SQL lifetime and
  production wiring privacy selection. No real I/O or installed probes.
- [x] Root runs scoped Ruff/format/strictmypy,fullgitdiffcheck and preservation:
 456baseline paths,exact authorized overlaps,new files,HEAD/index unchanged.
  Existing accepted validation10hashes stay unchanged.
- [x] Independent whole-increment review of frozen before-relative packet;
  resolve findings with RED/GREEN and rereview, then close proven plan items.
- [x] Keep branch/worktree uncommitted and intact. Update fullPhase1 ledger with
  producer scope only. Actual authenticated reader/projection/UI remains next.

## Self-review

All source events have one owner; optional defaults preserve existing structural
tests, and consumers never recreate provenance from durable data. Tasks2/3 can run
in parallel only after Task1 interface review; Task4 owns container alone.
Read/public state semantics are explicitly not claimed by these producer tests.
No major design approval, Git, installation or live-system authority is assumed.
