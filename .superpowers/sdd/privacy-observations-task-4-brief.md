# Task4 — Privacy runtime observations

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

### Task 4: Production composition, connected proof and acceptance

**Files:**
- Modify: apps/core/src/tuntun_core/bootstrap/container.py
- Create: tests/integration/privacy/test_runtime_observation_composition.py
- Root evidence/spec/plan/checkpoint documents only.

**Consumes:** Tasks1–3 exact interfaces.
**Produces:** enabled real production graph owns one source; disabled graph none.

- [ ] RED in real container tests: constructor-time initial_closed time retained;
  source same object for authority/reconciler/supervisor/worker; disabled source
  absent; actual supervisor and startup/global flows update that source.
- [ ] Pass observation_clock=clock at actual authority creation near2314, not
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
- [ ] GREEN connected new module, all3newunitmodules, original authority/native/
  worker/supervisor, privacy end-to-end/e2e, global runtime/SQL lifetime and
  production wiring privacy selection. No real I/O or installed probes.
- [ ] Root runs scoped Ruff/format/strictmypy,fullgitdiffcheck and preservation:
 456baseline paths,exact authorized overlaps,new files,HEAD/index unchanged.
  Existing accepted validation10hashes stay unchanged.
- [ ] Independent whole-increment review of frozen before-relative packet;
  resolve findings with RED/GREEN and rereview, then close proven plan items.
- [ ] Keep branch/worktree uncommitted and intact. Update fullPhase1 ledger with
  producer scope only. Actual authenticated reader/projection/UI remains next.


Full report .superpowers/sdd/privacy-observations-task-4-report.md. RED/GREENcommands+outputs,hashes,scope/concerns,terminalhandles required. No commit.

