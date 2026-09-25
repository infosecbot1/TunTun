# Increment A direct caller migration inventory

2026-09-23. SOURCE ONLY. No import, collection, Python, SQL, statics, Git,
external access, process discovery, or test execution performed. This is a
bounded caller recipe inventory, not an implementation plan or acceptance
review. Governing scope: `search-status-workflow-start-implementation-brief.md`
and `search-status-workflow-start-runtime-handoff.md`: actual shared graph,
owned start, deciding, and exact committed-start read; B/C/D remain open.

## Source-race qualification

A is concurrently editing these callers. Initial reads showed no status graph
dependencies; later reads showed A adding `status_graph`, `_status_graph`, and
`_dependencies(status_graph)`. Line numbers below identify the initially read
recipe unless a new helper is explicitly named. Intermediate edit states are
not findings. Re-resolve symbols against A's final frozen source before use.
Nothing here claims a case currently fails or passes.

## Shared fixture map

| Caller and exact source entry | Initial missing dependency / signature | Bounded migration preserving assertion intent | Later proof boundary |
| --- | --- | --- | --- |
| `tests/integration/search/test_controlled_search_workflow_composition.py::_tracking_dependencies` (343), `_workflow_fixture` (356), separate closed-authority constructor (547) | No native factory, bridge, repository, or installed coverage. `_ModePolicy.decide` (221) accepts only `preflight, context`. | Supply one native scratch factory, real bridge/repository, and explicitly committed repository coverage installation. Pass `uow_factory/status/status_repository` to every constructor. Decision double may accept owner kwargs and retain commitment/context assertions. | `_ModePolicy` returns an in-memory route; `_AdapterAuthorizer` creates an in-memory consumption claim; `_OrchestratorFactory` returns an in-memory outcome; `_RouteLifecycle` only records calls. They cannot establish positive durable route/reservation/firstpass/receipt/terminal/completion authority. Closed authority and invalid wire-body cases can prove ordering/denial up to actual terminal enforcement, but cannot fabricate no-web terminal completion. |
| `tests/integration/search/test_search_operation_handoff.py::_dependencies` (26) | Same missing graph/coverage; imports composition doubles. Many tests call this common recipe. | Reuse the same real graph helper and actual native factory while preserving admission, owner task, lease/drain, cancellation and call-count assertions. Keep negative malformed admission checks and tracking-constructor checks. | Successful answer, already-terminal duplicate, completed cleanup, and replacement after prior operation need the actual corresponding status source/terminal/completion path. Narrow resource doubles remain resource observations only. |
| `tests/integration/search/test_search_operation_engine_handoff.py::harness` (139) | Already owns native `route_uow_factory`, `BudgetGuard`, tracker, sessions; lacks bridge/repository/coverage and workflow kwargs. Uses composition policy double. | Build/install real graph on this existing factory; keep same coordinator/guard and sessions. Adapt local policy stub in `test_langgraph_completed_non_search_decision_is_not_owned` (407) to mandatory owner kwargs. | `_Search`, adapter subclass, `two_pass.Reasoner` and `ReceiptWriter` simulate provider outputs/receipt writes. Actual two-pass engine success, retained citations and lifecycle completion are B/C/D proof, not obtained from graph construction. Cancellation at pre-authority/deciding entry can exercise A; later stage entry requires genuine earlier stages. |
| `tests/integration/search/test_search_operation_budget_drain.py::search_harness` (111) | Existing scratch factory and guard, but no status graph/coverage. `SearchBudgetService(budget)` and `_SqlSearchRoutePersistence(factory, routes)` omit same-facet/repository deps. | Pass real guard to the owned budget service and one facet/repository to both budget and route persistence; same bridge goes to workflow. Observe actual owned reservation entry/exit and native commit while retaining every financial/drain assertion. | Reservation/route source paths already exist; they are fixture migration work, not automatically B/C/D. Existing route lifecycle I2 remains an actual failure if encountered. No firstpass/receipt/terminal rows may be invented to make cleanup succeed. |
| `tests/integration/privacy/test_global_reconciliation_runtime.py::test_controlled_search_pending_handoff_is_covered_before_budget_scan` (827) | Same missing owned budget/route/workflow graph; reuses `_ObservedBudget` wrapper. | Construct one graph using `native.authority.state_snapshot().process_epoch`, existing `provider.factory`, clock/evidence; explicitly install coverage on that factory. Keep real native tracker/core guard, boundary and budget scan observation. | Pending-plan drain may exercise genuine owned reservation/route plus A. Its final close and empty tracker must remain genuine, and any actual I2/D prerequisite is reported rather than replaced with cleanup acknowledgement. |
| `tests/integration/privacy/test_transport_reconciliation.py::test_adapter_cancellation_closes_real_controlled_search_owner` (569) | Calls old `_dependencies()` then replaces only operations/resolver. Does not share the native case's status graph/factory/epoch. | Supply graph made for `case.core.sqlcipher_uow_factory` and `case.authority` epoch; replace dependencies consistently, install coverage, retain real native tracker/sessions/boundary. The held policy never returns and can test cancellation after A start/decision before positive route production. | A real close/terminal obligation must still be satisfied or reported. Do not credit synthetic policy/resource doubles as status completion. |

### Owned budget observation mismatch (not just constructor kwargs)

`test_search_operation_budget_drain.py::_ObservedBudget` (56–88) exposes public
`reserve`, `release_unsent`, `reconcile_turn`; it records requests and sets
`entered`, `reserve_terminal`, `scan_completed` there. The current service calls
`_budget._prepare_reservation`, `_prepared_reservation_input`, `_reserve_search`
(`services/search/consent_budget.py` 104–110). Therefore the original wrapper
cannot reach the intended reservation gate by adding status arguments alone.
The global pending-handoff caller reuses this same wrapper.

Use the actual `BudgetGuard` as service dependency and relocate observation to
its actual owned reservation shell, forwarding the actual owner/record/permit
and native original unchanged. A test instrumentation wrapper must not become
a replacement owner, fake transaction outcome, fake status producer, or private
guard imitation. Keep `_gate_commit` (182): it checks the real reservation row
for request/attempt/category before blocking `UnitOfWork.commit`, so added start
and decision commits should not satisfy that gate. Its worker-side gate already
has a five-second bound. Preserve `_assert_settled` (216) in full: released /
finished reservation, exact durable turn binding, no route, one scan after both
terminal observations, no provider entry, session/coordinator drain and
idempotent reconciliation.

### Old policy-owner forwarding

- Composition `_ModePolicy.decide(preflight, context)` needs keyword ownership
  compatibility while remaining explicitly decision-only.
- Handoff `test_close_fences_running_producer_and_joins_quiescence::held`
  initially accepted only `*args`; it must accept and forward `**kwargs`.
- Handoff `test_old_direct_close_cannot_mutate_admitted_replacement_and_storage_is_bounded::policy`
  accepted kwargs but called `original_policy(*args)`, dropping them in a later
  observed version. Forward actual kwargs; do not construct alternate owners.
- Handoff `test_prepared_and_issued_authority_matches_admission::policy` and
  transport `held_decide` already accept/forward kwargs in observed source.
- Engine `test_langgraph_completed_non_search_decision_is_not_owned::decide`
  initially accepted only `(preflight, context)`.

## Existing authentic scratch helpers

1. `tests/fixtures/provider_routes.py::route_database` (33),
   `route_uow_factory` (60): migrate head in private resolved
   `tmp_path/private/foundation.db`, deterministic synthetic 32-byte key, genuine
   `AsyncUnitOfWorkFactory`, close factory/dispose engine/remove only scratch DB
   sidecars. Existing engine/budget/privacy callers already request these.
2. `tests/integration/search/test_search_status_budget_writes.py::_database_at`
   (82), `database` (106): same genuine native pattern under private
   `owned-budget/status-budget.db`, exact factory close on teardown.
3. `tests/fixtures/search_status_owned.py::_owner` (121) documents same-task
   actual handoff creation and repository/worker facet identity; `start_deciding`
   (204) shows genuine installer, start and decision transaction/ack protocol.
   Do not copy its pre-start operation into a workflow fixture: the workflow must
   remain the actual producer. `_NoResources` deliberately refuses cleanup and
   is not a caller success shortcut. `_setting/_review` supply synthetic reviewed
   prerequisites through actual SQL, not positive status/financial rows.
4. A's newly observed composition `_status_graph` (49), `status_graph` (61)
   already reuse the native `database` helper and real repository installer.
   Native privacy callers must pass their actual authority epoch and existing
   factory rather than independently generating an epoch or a second database.
   Fixture-owned coverage installation is explicit setup; pure production graph
   construction still must perform no installer/admission/readiness action.

## Event waits and diagnostic bounds

The risk is a producer failing before it signals a gate while the test waits
forever. Bound the observation and retain the real producer task outcome; race
the gate against the producer where useful. Release all independent gates in
`finally`, then join the actual owners. A timeout is a failed test/diagnostic,
never proof of cancellation, successful close or completion.

- Handoff initially has naked observation waits in:
  `test_actual_facade_body_blocks_drain_at_producing_stage` (`entered`, 113);
  `test_close_fences_running_producer_and_joins_quiescence` (`entered/closed`,
  191/193); `test_setup_failure_fallback_waits_for_producer` (`entered`, 223);
  `test_shared_owner_published_before_start_and_repeated_cancel` (`entered`,
  308); replacement test (`entered`, 493); concurrent answer (`entered`, 595);
  failure-handoff test (`cleanup_entered/returned`, 646/658); concurrent wide
  close (`entered`, 687). Their gate-body `release.wait()` calls are intentional,
  but corresponding observation/join bounds must expose pre-gate failures.
  Actual two-pass receipt observation is already bounded by `asyncio.timeout(3)`
  (770); its later task/cleanup awaits still depend on producer cleanup.
- Transport selected owner test has naked `await entered.wait()` (610), with a
  deliberately infinite held-policy gate (595). This is the highest priority
  caller hang risk when A start fails before mode-policy entry. Its final gather
  and `facade.close_turn` are also unbounded.
- Engine `_wait` (53) and `_settle` (247) use five-second bounds. `_Gate.wait`
  is intentionally held and released by cleanup. Keep these bounds and expose
  producer failures when possible.
- Budget-drain imported `_event` is bounded in
  `tests/integration/budget/test_turn_cancellation_drain.py` (80); commit gate is
  five seconds; `_cleanup` uses ten seconds. Its old reserve wrapper's intentional
  unbounded release gate needs its existing `finally` release preserved during
  observation migration.
- Global `_event` (351), `_wait_all` (356), `_join_tasks` (363) are five-second
  bounded. Selected node still directly awaits `owner`, `facade.close_turn`,
  and `budget_task` after signals (913/922/923); do not infer these are terminal
  merely because the gate fired. `_cleanup_native` sequences cleanup actions;
  native `aclose` gathers retained real tasks without a time bound.

## Prioritized privacy invocation safety trace

Exact nodes inspected:

```
tests/integration/privacy/test_global_reconciliation_runtime.py::test_controlled_search_pending_handoff_is_covered_before_budget_scan
tests/integration/privacy/test_transport_reconciliation.py::test_adapter_cancellation_closes_real_controlled_search_owner
```

Both request only scratch route DB/factory, fake clock, synthetic catalog,
reviews/evidence, synthetic route request, and (global) monkeypatch. Transport's
`case_factory` (88) and global `_native/_runtime` (231/262) call
`global_reconciliation_support.make_native_case` (57): actual `CoreContainer`,
`PrivacyAuthorityStore`, tracker, `SessionManager`, `TurnCoordinator`, reconciler
and boundary; supplied `_SafeReachy` / `_Reachy` return synthetic receipts.
They load tracked `config/providers/default.yaml`; no production-container build
or installed state access is called by these fixture bodies. Reachy is a Python
test object, not a physical device. No socket, provider request, capture,
subprocess, process discovery, Keychain or actual credentials invocation was
found in these selected nodes and their direct fixture bodies.

Global registers the `provider_egress` plugin and imports `_reasoning_template`
through the production wiring test module, but does not request its production
provider fixtures. No `autouse` fixture declarations were found in inspected
`tests/conftest.py`, `tests/identity_support.py`, `tests/fixtures/provider_routes.py`,
`tests/fixtures/budget.py`, or `tests/fixtures/provider_egress.py`. This is a
source-based scoped recommendation for those exact nodes, not authorization of
the full privacy modules, all transitively imported production behavior, or a
claim of execution. Root retains final invocation authorization and A remains
sole runtime owner.

## Preserve versus report

Feasible A migrations are authentic graph dependencies, explicit scratch
coverage setup, exact policy owner kwargs, genuine guard observation, and bounded
gate diagnostics. Preserve all existing assertions. A failure that genuinely
reaches missing route lifecycle, firstpass/validation (B), receipts (C), or
terminal/completion/replacement (D) is reported with its actual reached
prerequisite; it is not converted into a pass, skipped, xfailed, or bypassed.
In-memory route/consumption/outcome/resource doubles remain limited test inputs
and cannot substantiate any positive status or finance transition. Constructor
progress is not lifetime behavior and none of this source inventory is runtime
evidence.
