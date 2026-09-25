# Global Privacy — Task 6 Brief

## Global Constraints

- Follow `docs/superpowers/specs/2026-09-21-global-privacy-reconciliation-design.md`.
- Existing Python 3.12, asyncio, native privacy authority, SQLCipher, pytest, Ruff and mypy only.
- No Git writes, installs, new dependencies, network, browser, listeners, SSH, VPN, Reachy hardware, paid providers, recording, installed databases, Keychain, credentials or commissioning.
- All edits use apply_patch; among the existing 430 dirty paths, change only assigned task overlaps and preserve every other path and all existing baseline artifacts.
- No native/reopen semantics, public BudgetPort, durable receipt schema or database schema changes.
- No production auto-enablement; native-unbound installed mode cannot issue usable scopes/proofs.
- Job effects retain 120 seconds; global effects retain 15 seconds; coordinator joins retain 1 second and budget reconciliation retains 2 seconds.
- Frozen operation_lifetime.py and its prerequisite tests are consumed, not edited by this plan.
- Audit/components remain independently started and retain their existing interfaces.
- Existing observe_closed work is implemented/frozen/task-reviewed; overall connected acceptance is HELD for the unexplained unchanged search cancellation timeout. Root may authorize individual tasks after the separately tracked prerequisite test-cleanup correction freezes. This does not accept the historical timing failure; its risk remains open for final qualification.
- Commands below run from the worktree root using its existing `.venv`; they are future verification instructions, not results. No commits/staging/push/PR steps apply.
- Root captures fresh `.superpowers/sdd/global-privacy-baseline.sha256` after the prerequisite test-cleanup fix freezes using expanded `--untracked-files=all` inventory. 430 was the pre-design count; do not overwrite the existing 426-path manifest or infer a current count from it.


### Task 6: Root connected runtime/SQL lifetime gate and independent review

**Files:** Create `tests/integration/privacy/test_global_reconciliation_runtime.py`
and `tests/integration/privacy/test_global_reconciliation_sql_lifetime.py` only.
**Consumes:** Accepted Tasks 1–5; actual worker/concrete adapters/native owner graph;
existing migrated SQLCipher factory, Guard, repository and commit gate pattern from
`tests/integration/budget/test_closed_operation_sql_drain.py` and
`tests/integration/budget/test_provider_operation_budget_drain.py`.
**Produces:** connected proof of spec requirements plus root verification and
independent review reports; no new runtime seam/public API.

- [ ] Add RED connected assertions before claiming root acceptance. Each test must
  prove the intended gate is reached with Events, then release it in finally and
  await all exact retained handles. Do not use arbitrary sleeps as race evidence.
  Use actual `PrivacyPostResponseJobRepository` claims/markers and real audit
  adapter where its replay behavior is asserted.

| Witness | Controlled interleaving | Required durable/worker outcome |
| --- | --- | --- |
| Independence | actual coordinator Reachy stop/ACK fails and coordinator remains blocked; operations healthy/empty | budget settles real row, audit marks; transport remains pending; component ACK failure alone does not imply transport failure |
| Coverage fault | tracker sticky fault with empty entries | no budget SQL/marker; audit/components still progress |
| Fresh producer before lock | hold writer; reopen and commit fresh reserve before scan acquires lock | native check denies SELECT; fresh row untouched |
| Reopen during page commit | select old rows in BEGIN IMMEDIATE; reopen; fresh producer waits | old historical commit allowed; no success; fresh row excluded |
| Between pages | commit page 1, reopen/reclose before page 2 | page 2 denied, no final receipt or counters |
| Late producer commit | gated actual Guard.reserve/SQL commit with enclosing operation cancelled | drain cannot finish until actual SQL and retained cleanup terminate |
| Late reconciliation commit | cancel effect/worker while commit executor is gated | `_owned_tasks` remains live; old scope retained; no success after release |
| Marker failure | real all-open commit succeeds, repository marker transaction fails | reclaimed original job rescans; same downstream ID; at most one ledger row |
| Final stale scope | all adapters finish; final authority validation observes changed word | global counters unchanged and cache retryable |
| Concurrent same attempt | two global calls await one gated receipt identity | one credits; second partial failure; no duplicate increment |
| Physical orphan | no active turn, old Reachy/background owner still nonterminal | producer proof can pass, transport cannot |

  Additional coverage must hold real provider/Qwen runner, controlled-search pending
  handoff and PTT retained-close descendant before reserve/SQL completion; proof
  cannot certify a producer missing from the actual tracker. Reuse existing real
  path fixtures; do not replace the tracked producer with a single fake Future and
  call that complete coverage. Concurrent expiry/identity terminal settlement must
  leave ledger uniqueness and final absence intact.
- [ ] Run each new node before its owning correction and record intended RED. If
  accepted tasks already satisfy it, record first-run GREEN honestly; do not create
  artificial production regressions. Root returns genuine defects to task owner,
  then reruns the exact failing witness to GREEN before the connected batch.
- [ ] Run connected gate:

```sh
.venv/bin/pytest -q tests/unit/privacy/test_reconciliation_boundary.py tests/integration/privacy/test_transport_reconciliation.py tests/integration/budget/test_privacy_all_open_reconciliation.py tests/unit/privacy/test_post_response_worker_supervisor.py tests/integration/privacy/test_global_reconciliation_runtime.py tests/integration/privacy/test_global_reconciliation_sql_lifetime.py tests/integration/privacy/test_post_response_audit_replay.py tests/integration/identity/test_production_container_wiring.py tests/integration/providers/test_gateway_runtime_wiring.py tests/e2e/test_privacy_interrupt.py tests/integration/faults/test_scenario_gate.py --junitxml=.superpowers/sdd/global-privacy-connected-gate.xml
```

- [ ] Run prerequisite/producer/accounting regressions while tracking the held
  historical search timeout separately; final qualification still requires root
  evidence sufficient to explain or bound that risk, not an invented past trace:

```sh
.venv/bin/pytest -q tests/unit/privacy/test_closed_operation_observation.py tests/unit/privacy/test_operation_lifetime.py tests/integration/search/test_search_operation_handoff.py tests/integration/search/test_search_operation_engine_handoff.py tests/integration/search/test_search_operation_budget_drain.py tests/integration/test_ptt_execution_lifetime.py tests/integration/budget/test_closed_operation_sql_drain.py tests/integration/budget/test_provider_operation_budget_drain.py tests/integration/budget/test_turn_cancellation_drain.py tests/integration/budget/test_expiry_reconciliation.py --junitxml=.superpowers/sdd/global-privacy-producer-regressions.xml
```

- [ ] Independently review the actual diff and connected evidence, not reports
  alone: scope issuance provenance, original caller, clock domain, observation
  shape/epoch/raw word, factory/Guard identity, native-inside-SQL ordering, final
  unfiltered absence, quarantine/ledger semantics, cancellation ownership, final
  cache identity, production callers and every fixture. Ruff check/format-check all
  changed Python files and strict mypy changed production modules using existing
  repository settings. Do not overwrite baseline artifacts or broaden diagnostics
  into live systems. Record command exits and cleanup evidence.
- [ ] Root issues acceptance only after independent findings resolved and all
  connected tests pass. Report this bounded feature's status; do not equate it with
  full Phase 1 completion or silently lift unrelated acceptance holds.


## Execution and report contract

Do not discover, list, or kill OS processes. Track and poll exact tool-provided
process/session handles only; no process-list fallback for cleanup verification.

This extracted brief is not task authorization; wait for root dispatch. Work only the paths named in this task. TDD applies to new behavior, with genuine failing behavior/API invocation and honest first-green reporting where prior accepted tasks already implement a requirement. Never fabricate RED by weakening production. Use apply_patch; preserve other agents' work and all baseline artifacts. Source ownership expansion requires root coordination. Do not commit, stage, install or access live systems.

Write `.superpowers/sdd/global-privacy-task-6-report.md` with actual RED/GREEN commands/results, test selectors and warnings, files/hashes, self-review findings, unresolved concerns and terminal/live handle status. Rerun the named covering tests after fixes. Freeze owned files before reporting; return concise DONE/DONE_WITH_CONCERNS/BLOCKED/NEEDS_CONTEXT and report path. The root owns independent review and cross-task acceptance. Original historical search timing risk remains separately open.

## Authorized Task6 SQL partition

Task1–5 components are root accepted; this partition is AUTHORIZED. Own only
new tests/integration/privacy/test_global_reconciliation_sql_lifetime.py and
.superpowers/sdd/global-privacy-task-6-sql-report.md. Runtime partition owns the
other new module. Do not edit production or accepted fixture files. No shared
new module is authorized; normal local assembly in each test file is acceptable,
but coordinate if nontrivial validation logic would need duplication.

Read global-privacy-task-6-sql-preflight.md INCLUDING ROOT QUALIFICATION and
runtime-preflight.md fixture/audit paragraphs. Own the five actual SQL witnesses:
fresh producer before scan lock; reopen during page commit with fresh writer
waiting; reopen/reclose between pages; late actual Guard.reserve commit after
producer cancellation; late reconciliation commit after worker cancellation.
ALSO own concurrent expiry AND identity terminal settlement with ledger uniqueness
and final all-open absence. Runtime agent owns actual Qwen/search/PTT witnesses.

Fresh/late producers must use exact NativeCase Core Guard/factory and real
tracker-owned producing path, not standalone historical fixture Guard. Tag actual
UnitOfWork objects by SQL kind and gate actual commit; retain default production
timeouts. Worker cancellation case must use actual worker/concrete budget and
capture/delegate old scope, exact _owned_tasks handles. Global audit synthetic
scope-free fixture is allowed to isolate worker counters, not a durable audit claim.

Every gate needs reached Event and unconditional finally release/join of exact
owners/executors before factory disposal. Establish cleanup protection around
setup too. First-run GREEN is honest if accepted components already satisfy the
assertion. Send genuine production defects with exact failing node/report to root;
do not patch them. Run focused nodes, then your whole new module and the two
named existing SQL drain modules once; root owns full connected/regression gates.
Freeze files/report exact commands/results/warnings/hashes/handles/coverage map.
Report growth beyond ~800 lines before expanding; root can coordinate a support
ownership adjustment if genuinely needed, not silently split.

