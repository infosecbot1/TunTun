# Increment A — SOURCE FROZEN, all runtime terminal

2026-09-23. Sole runtime/owned-file authority: root handoff8e303ffb under
briefe1ca4917; shell transfer33c0f45f. Full workflow/Phase1 remains OPEN.
No Git, network, installed-data, credentials, downloads, children, process
discovery/kill, or external-device activity. Existing .venv/private SQLCipher only.
All commands run from the existing live-cloud-production-composition worktree.

## Scope and captured baseline

Independently matched all five production plus graph/start draft SHA256 values
in exact runtime handoff; matched shell drafta4d7d407 before activation.
Dirty-before byte copies (cp, not clean HEAD) are retained under
search-status-workflow-start-implementation-before/ with slash replaced by __.
Five production files: container.py, search/workflow.py, operation_handoff.py,
status_writes.py, adapters/sqlcipher/search_status_repository.py.
Three transferred tests: graph, start_replay, workflow_shell. Seven additional
before-captured caller files: controlled_search_workflow_composition,
search_operation_handoff, search_operation_engine_handoff,
search_operation_budget_drain, privacy/global_reconciliation_runtime,
privacy/transport_reconciliation, api/guest_bootstrap. No other existing file edited.

Authored edits use apply_patch. Ruff import sorting/formatting is a disclosed
mechanical exception; final lint/format gates are clean below. TDD and
verification-before-completion skills read and followed. No final acceptance claim.

## Frozen implementation

Production build creates/retains one lifecycle, bridge and worker repository from
the actual privacy authority snapshot epoch; no fallback epoch or coverage install.
Workflow, budget and route composition share its exact bridge/facet/repository and
the existing core factory/guard/evidence/clock. Privacy-disabled rejection remains.
Direct container storage can represent uncomposed state; composing requires graph.

Workflow has mandatory structural native-original factory/bridge/repository inputs.
Distinct lexical start/decision shells enter, bind, callback(None), commit, fully
exit/recover, acknowledge in actual owner task. Successful entry and binding are
tracked separately; same-original aclose also handles post-BEGIN failed entry.
Opaque BaseException notes preserve the first error/cancellation. No new retry.
Public decide performs both acknowledged durable events before authority prepare,
inside its existing failed-close boundary and outside narrow no_web catches.

Committed-start lookup checks exact live handoff/record/task/start and bounded
acknowledged cursor, no pending/unknown/close/retirement. It allows later genuine
acknowledgments. Exact read verifier reuses existing typed coverage/current/source
checks; it never claims, allocates, repairs, writes or changes cursor. Original
session comes from retained start, and an authentic terminal canonical route must
agree when SQL session is minimized. Terminal/replacement positive tests remain C/D.
Read shell verifies ownership again after its complete native read exit.

Repository change is additive verify_started_in_uow only. Existing allocation,
_household/_prove/source-verifier/installer/historical fixture logic is unchanged;
therefore no new full persistence62 paging rerun is presently required by brief.

## Serial terminal command ledger

Every pytest command below uses `.venv/bin/pytest -q`, listed exact paths or
selection, and `--tb=short`. All have inherited LangChain allowed_objects warning.
No silent/timeout restart. Exact live handles were polled to terminal.

- 14979 /56a0ad ->9c9d5e exit1: tests/integration/search/test_search_status_graph.py
  tests/integration/search/test_search_status_start_replay.py. 51 failed,1 passed,
  36.49s. Missing fields/APIs are prerequisite failures, not genuine behavior RED.
- 96972 /44a9c0 ->a6891e exit1: tests/integration/search/test_search_status_workflow_shell.py
  -k 'public_decide or real_start_then'. 4 failed,43 deselected,2.84s. Missing
  shell methods after actual constructor wiring; prerequisite failures.
- 57195 /458fcb ->3ea175 exit1: same shell selection. Real direct start/decision
  passes;3 public-decide failures assert authority ran before both real acks.
  This is genuine ordering RED after the actual lexical shells existed.
- 53516 /4e4645 ->96558e exit1: graph + start_replay + workflow_shell full files.
  95 passed,4 failed,57.03s. All16 graph/36 replay pass. Four draft expectations
  corrected below; no product bypass.
- 82719 /6d0c17 ->dd90ed exit2: tests/integration/search/test_controlled_search_workflow_composition.py
  tests/integration/search/test_search_operation_handoff.py. Migration introduced
  duplicated status_graph parameter at one renamed-suffix match. Corrected.
- 45899 /3435e1 ->2c6750 exit1: same two caller files. 51 setup errors due missing
  imported route_clock required by genuine budget_evidence fixture. Corrected;
  existing huge byte parameter ID amplified output, so added bounded descriptive
  IDs without changing its values/assertions. No behavior proof from these errors.
- 39364 /70b650 ->a5a3f2 exit1: same two caller files. 36 passed,15 failed,12.40s.
  Fourteen real pending cleanup/coverage failures; one existing policy wrapper
  dropped required owner kwargs, corrected to forward them. Final rerun pending.
- 73221 /5438f3 ->4333ee exit1: full workflow_shell +
  tests/integration/search/test_search_operation_engine_handoff.py +
  tests/integration/search/test_search_operation_budget_drain.py.
  51 passed,13 failed,24.70s. Shell47 all pass. Eleven engine and two budget
  failures are D cleanup/coverage blocking, including a stale budget interleaving
  corrected below. Original final successful-drain assertions remain intact.
- 51549 /31e63f ->a85ae8 exit1: source-aware mypy seven source files. One local
  structural protocol __aexit__ return mismatch; native returns bool, corrected.
- 49573 /9b9877 ->b26925 exit0: same mypy command: Success,7 files. Only unused
  LocalAuthentication config note. This resolves original five I1 diagnostics,
  not lifecycle/integrated acceptance.
- bbc448 terminal1: `.venv/bin/ruff check` all15 touched paths,91 findings
  (unformatted drafts, imports, explicit fixture exports and one unused local).
- 15711 /9f0883 ->893a76 exit1: root-authorized exact caller nodes listed below.
  5 passed,3 failed,4.21s. Both privacy nodes reach real pending cleanup/coverage
  failures. Guest first fixture omitted its new real privacy authority when
  building TurnCoordinator, corrected; the other five nodes passed.
- 4e8493 terminal1: `.venv/bin/ruff check --fix --output-format concise` all15
  touched paths. Six import-sort fixes;83 remaining findings. No static claim yet.

Exact mypy command prefix:
`MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent`
with apps/core/src/tuntun_core/ relative paths:
services/search/status_writes.py services/search/operation_handoff.py
services/search/route_authorization.py services/search/mode_policy.py
services/search/workflow.py adapters/sqlcipher/search_status_repository.py
bootstrap/container.py.

Exact scoped caller command15711 path/node list:
tests/integration/privacy/test_global_reconciliation_runtime.py::test_controlled_search_pending_handoff_is_covered_before_budget_scan
tests/integration/privacy/test_transport_reconciliation.py::test_adapter_cancellation_closes_real_controlled_search_owner
tests/integration/api/test_guest_bootstrap.py::test_production_container_composes_controlled_search_runtime_and_installs_routes
tests/integration/api/test_guest_bootstrap.py::test_controlled_search_first_pass_receives_production_web_search_breaker
tests/integration/api/test_guest_bootstrap.py::test_controlled_search_composition_rolls_back_active_canceller_on_adapter_failure
tests/integration/identity/test_production_container_wiring.py::test_production_provider_operation_tracker_is_shared_before_reservation
tests/integration/reachy/test_production_composition.py::test_production_container_builds_one_shared_core_transport_composition
(identity runs both params,8 cases total). No full modules authorized/run.

## Fixture corrections and proof limits

Root confirmed shell corrections against actual sources dda6c0: deliberately
failed resource cleanup marks tracker unhealthy, so rebegin raises exact
RuntimeError(operation_coverage_unproven) before handoff rejection. Repository
_read_mapping converts genuine DBAPIError into typed SearchStatusSourceUnavailable.
Changed those expected errors only; no success path or assertion weakened.

Old caller recipes now use actual native scratch originals, production coverage
installer and required same bridge/facet/repository. Unrelated decision/port doubles
remain limited to their old assertions; they cannot prove positive finance, route,
receipt or terminal authority. Passing isolated port tests are not full integration.

_ObservedBudget forwards actual guard preparation/codec/read and gated owned
_reserve_search, awaiting that exact native shell before terminal observation.
No fake outcome/ack/candidate. Production core guard identity remains exact.
Unregistered drain's old order tried to reach commit after sealing an unclaimed
permit, which authentic ownership rejects. It now asserts pre-reservation body
coverage, releases to the actual worker commit gate, then seals/cancels before
releasing commit. Final settlement/drain assertions remain; frozen rerun reaches
the genuine missing terminal/recovery writer, as recorded below.

Transport's unbounded entered.wait now observes producer termination under a
bounded timeout so prerequisite failure surfaces. Both privacy graphs use actual
core factory/evidence/clock and native authority epoch. Guest composition recipes
now use real synthetic privacy authority, native scratch factory/evidence/guard
and shared graph. Adapter failure uses bounded monkeypatch.context(), retaining
synthetic credential overrides through retry as required by root.

## Remaining acceptance boundaries

Final focused99, affected callers, source-aware mypy and all touched Ruff were
rerun below on the exact frozen sources. Covering status/bridge/mutation/budget/
route gate is terminal below; independent root source review remains separate.
Final hashes/full-context before-to-final delta/caller inventory are published.
All B/C/D, original39 workflow lifetime obligations, two I2 lifecycle failures,
installed/home/policy/Phase1 gates remain required and unwaived. No full-work
completion or integration acceptance is claimed by this incremental ledger.

## Source freeze and final-gate ledger

SOURCE FREEZE d42520 covers the exact15 paths in
search-status-workflow-start-implementation-manifest.json SHA256
7310d90157492b379e096c49d04d3c41e4571269362eb002958df6031d746988.
Full dirty-before-to-final context delta:
search-status-workflow-start-implementation-full-context.patch SHA256
19fff0d9050a2df8776fd14ab30d4590d69e8290ef0090a40e775676d8b9df9b.
Patch includes full surrounding context for every edited file, not a HEAD diff.
No source/test edit after this freeze without explicit snapshot/review restart.
Report/evidence additions may continue while source-only review proceeds.

- 41962d terminal0: Ruff format15,11 reformatted4 unchanged. 21ffeb terminal1:
  Ruff check15 remaining4 nested-with style findings, manually corrected.
- 90017 /284b1c ->05a238 terminal0: full graph/start/shell plus the three
  root-authorized guest nodes. 102 passed,1 warning,27.43s. Covers genuine
  shell47+graph16+replay36 and3 guest composition cases. No fake terminal proof.
- Final nonbehavioral draft-header/collection-flag cleanup and constant grouping
  preceded freeze; final covering test rerun below uses those exact sources.
- ef8831 terminal0: Ruff format15,1 reformatted14 unchanged. 3fdc12 terminal0:
  Ruff check15 all checks passed. 73cd6a terminal0: Ruff format --check15,
  all15 already formatted.
- 21374 /e9dd57 ->aa5324 terminal0: same exact source-aware7 mypy command above,
  success7 files; only preexisting unused LocalAuthentication config note.

Frozen serial gate:62800/a44777 ->8e0158 terminal1, pytest --tb=line.
145 passed,30 failed,1 warning in50.08s. Exact file/node arguments:
tests/integration/search/test_search_status_graph.py
tests/integration/search/test_search_status_start_replay.py
tests/integration/search/test_search_status_workflow_shell.py
tests/integration/search/test_controlled_search_workflow_composition.py
tests/integration/search/test_search_operation_handoff.py
tests/integration/search/test_search_operation_engine_handoff.py
tests/integration/search/test_search_operation_budget_drain.py
then the exact8 scoped caller cases (seven node arguments) listed for15711 above.
Original assertions remain active; D-dependent failures are expected observations,
not xfail/skip, acceptance, or permission to fabricate completion.

All99 graph/start/shell and the six authorized guest/identity/reachy cases pass.
The30 real remaining failures are composition1, handoff14, engine11, budget2,
and privacy2. They reach missing terminal/recovery ownership D behavior:
search_status_pending_recovery, operation coverage unproven,
provider_operations_unproven, owner_recovery_required, or retained operation
blocking replacement. The two budget cases now both reach genuine
SafetyBlocked(owner_recovery_required); no timeout or prerequisite substitute.
No source/test edits followed freeze. No runtime handle remains live at this
boundary. The separate covering bridge/route/budget/transaction gate follows.

Frozen62800 still-failing cases (test names below belong to the exact modules
already listed, parameter groups are counted individually):
- composition: first_pass_commitment_is_exact_before_web_mode_policy_decides
  closes with pending recovery.
- handoff: actual_facade_body_blocks_drain_at_producing_stage for authority_provider,
  mode_policy and adapter_authorizer; close_fences_running_producer_and_joins_quiescence;
  shared_owner_published_before_start_and_repeated_cancel for default/custom/eager;
  same_binding_terminal_duplicate_decision[failure];
  old_direct_close_cannot_mutate_admitted_replacement_and_storage_is_bounded;
  pending_body_and_rejected_admission_does_not_consume_plan;
  failure_hands_off_before_method_exit_and_external_close_coalesces;
  concurrent_wide_close_added_during_citation_await_is_not_lost;
  actual_two_pass_body_and_late_citation_cleanup[False/True].
- engine: langgraph_explicit_cancel_joins_real_prepare_before_plan;
  real_session_cancel_joins_search_at_each_handoff for prepare/pending_plan/search/
  receipt, each linear/langgraph; repeated_wrapper_cancellation_joins_independent_real_cleanup
  for linear/langgraph.
- budget: actual_wrapper_joins_search_reserve_worker_before_reconciliation and
  unregistered_search_drain_covers_late_reserve_commit, both real owner_recovery_required.
- privacy: the two authorized pending-handoff and adapter-cancellation nodes above.
The replacement handoff case now correctly reaches search_operation_already_used
because terminal ownership is missing, not the former dropped-kwargs recipe error.

Broader constructor source inventory is search-status-workflow-start-caller-inventory.txt.
It includes unrun/deferred wider source-writer callers; no blanket acceptance.

Regression gate70166/e8dbbc ->996c3e terminal1 on the frozen sources. Exact command:
```sh
.venv/bin/pytest -q tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/search/test_search_status_mutations.py tests/integration/search/test_search_status_budget_writes.py tests/integration/search/test_search_status_budget_shell.py tests/integration/search/test_search_status_route_writes.py tests/integration/search/test_search_status_route_shell.py tests/integration/search/test_search_status_route_policy.py tests/integration/search/test_search_route_persistence.py tests/integration/storage/test_transaction_outcomes.py tests/unit/search/test_mode_policy.py tests/integration/search/test_search_budget.py --tb=line
```

469 passed,2 failed,2 warnings in152.76s. Exact genuine failures:
test_search_route_persistence.py::test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity[False]
and the same[True]. Both line594 assert1==0, the existing I2 unreleased index.
No other regression failure. Warnings: LangChain allowed_objects deprecation and
pytest already-imported tests.fixtures.provider_routes rewrite warning.
These two failures remain required lifecycle work; no waiver or acceptance.

## Final freeze verification and explicit handback

afc51e terminal0 independently rehashed all15 final files plus all15 retained
dirty-before files: every byte hash matches the frozen manifest. It also verified
manifest7310d90157492b379e096c49d04d3c41e4571269362eb002958df6031d746988
and full-context delta19fff0d9050a2df8776fd14ab30d4590d69e8290ef0090a40e775676d8b9df9b.
The manifest's historical covering-pending label records freeze-time state;
this terminal ledger supersedes that label without mutating the reviewed artifact.
No source/test edits were made after freeze. No Git or external actions occurred.

All Python/SQL/test/static runtime handles are terminal. Sole runtime and the
15-file implementation ownership are explicitly returned to root. The reviewer
remains source-only; any further correction requires a new explicit writer/runtime
release and fresh source freeze/review. This is increment-A delivery evidence,
not full workflow/route integration/Phase1 completion. The30 genuine D caller
failures,2 genuine I2 route failures, B/C/D and all standing installed/home/external
gates remain OPEN and unwaived. Parent controls independent review and acceptance.

## I1 review correction — separate queued-before-claim witness

2026-09-23, exact test-only release and full evidence in
`search-status-workflow-start-I1-fix-report.md`. One test appended to
`test_search_operation_budget_drain.py`; all original431 lines and other14 A
files byte-identical. Source freeze d5db0a1024fdd1079d2fcdc01f9e1be6fd147333a0907051a4a48d99f19ea863;
before b92babd020f61b0c9f51bbd5f75eaec42ff359ecb262c6bf8030b3f0f752ed54.
Full-context patch and before/final manifest share the I1-fix prefix.

Final focused36558/7e2207 TERMINAL1: genuine preclaim sealed-drain blocking,
no scan/production, real operation_turn_sealed rejection before original creation,
and no request reservation/route/provider/ledger rows after rejection all reached.
Fails later at real cancellation provider_operations_unproven, caused by
operation_coverage_unproven. Successful D cleanup assertions remain unreached.
Initial54776/fc5358 regex-versus-exception-note observer defect is documented,
corrected using exact type/args/identity, and not claimed as production evidence.
Complete budget module22937/3567ae TERMINAL1:3failed1warning2.27s, preserving
both prior owner_recovery_required failures plus the new honest D failure.
Ruff check/format-check0734aa TERMINAL0. Shared observers/helpers unchanged,
so no conditional privacy collateral run; no broad233 run or held draft import.
Independent second hash checkb33c69 confirms before/final and all original431
lines; all14 untouched source hashes still match prior freeze. All runtime
handles terminal; one-test source and sole runtime explicitly returned to root.
Independent re-review/fresh affected proof remain root-owned; no passing
integration or whole-workflow acceptance is implied.
