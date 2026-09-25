# Task1 — Privacy observation source and native authority events

Read this first: these are the exact requirements. Selected design:
docs/superpowers/specs/2026-09-21-privacy-runtime-observations-design.md.
Work only in the existing linked worktree. Current baseline98tests pass; no
Git/install/live actions. Global Constraints below apply, followed by your task.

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

- [ ] Write behavioral RED using the real current PrivacyAuthorityStore. The first witness can instantiate the existing constructor and assert that construction-time observation support is present before adding its new keyword:

~~~python
def test_authority_exposes_optional_observation_source():
    authority = PrivacyAuthorityStore(UUID(int=1))
    assert hasattr(authority, "observations")
    assert authority.observations is None
~~~

  Then exercise actual UTC-injected construction,close,reopen and all scope/clock/bounds
  requirements with real requests/receipts. Use gated clocks/threads for contention;
  never add production test-only helpers.
- [ ] Run .venv/bin/pytest tests/unit/privacy/test_runtime_observations.py -q and
  record the intended missing-behavior failure; import-only failure is insufficient.
- [ ] Implement frozen snapshot/component records and opaque issuer-bound handles.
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
- [ ] Instrument actual authority lifecycle while preserving native outputs:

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
- [ ] GREEN: .venv/bin/pytest tests/unit/privacy/test_runtime_observations.py tests/unit/privacy/test_authority_store.py tests/unit/privacy/test_native_atomic.py -q.
  Run Ruff/format on3files and strict mypy on2sources. Preserve inherited warnings.
- [ ] Self-review/report .superpowers/sdd/privacy-observations-task-1-report.md:
  commands,RED/GREEN,hashes,bounds/concurrency reasoning,all terminal handles,concerns.
  Independent Spec+Quality review before consumers. No commit.


Use report .superpowers/sdd/privacy-observations-task-1-report.md. Only the3ownedsource/test files and that report may be edited. Root owns spec/plan/baseline/checkpoint; raise interface concerns before changing names. Run focused tests during TDD, the stated regression once after final edits. Return under15lines with status/results/concerns/report path. No commits.

