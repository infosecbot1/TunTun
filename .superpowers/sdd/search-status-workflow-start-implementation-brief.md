# Increment A — actual shared graph and owned workflow start

2026-09-23. PREPARED, NOT RELEASED. A separate exact-input/runtime handoff is
required after route author handback and root verification. This is the next
task of the adopted workflow/start/validation map, not a new design or reduced
Phase1 objective. Use subagent-driven-development/TDD/verification; no Git writes.

## Objective and governing decisions

Make actual production composition share one lifecycle/bridge/repository graph;
make ControlledSearchWorkflow durably start and enter deciding under its actual
owner before authority preparation; provide its authentic verification-only
committed-start read. Resolve route review I1 with real dependencies, not defaults.
I2 lifecycle removal, B firstpass/validation, C receipts and D full lifecycle/
completion/publication/recovery/owner/API/UI remain required subsequent work.
No full workflow/route/Phase1 acceptance follows from this bounded increment.

Read these authoritative inputs, using corrected/adopted versions:
- search-status-workflow-validation-root-adjudication.md (2afd3d87)
- search-status-workflow-validation-preparation-report.md §§2-4/7-8 (5a0c1be8)
- search-status-route-workflow-gate-order.md (cef7b81e)
- search-status-source-writer-interface-report.md §3 and root-adjudication
- search-status-task3-repository-blueprint.md §§4/6/10
- search-status-private-bridge-execution-contract.md §§2-4
- search-status-route-writer-implementation-review.md (8e1454dd), full author
  report and final manifest supplied by the later handoff.
All are under .superpowers/sdd. Do not use provisional source hashes from the map.
Read complete selected sections and actual referenced code before editing.

## Global constraints

Existing dirty isolated worktree; preserve all unrelated work. Capture exact
dirty-before bytes for every changed file; no clean-HEAD assumption. apply_patch
for authored changes; formatter-only mechanical changes disclosed. No stage,
commit, merge, push, PR, cleanup, new worktree, install/download/sync/uv run,
network/browser/listener/SSH/VPN/Reachy, installed DB/Keychain/real credentials,
process discovery or PID kill. Existing .venv and private synthetic SQLCipher only.
One sole Python/SQL owner. Do not import or collect other held drafts; __test__
= False is NOT import safety. No detached/background tests. Exact live handles
must be polled to terminal; silence/timeout never authorizes restart.

No second owner/lease/cleanup task, global registry, generic callback broker,
base protocol expansion, optional writer dependency, fabricated outcome/cursor/
permit/ack/terminal/completion/positive SQL row or compatibility bypass. No
GateB/installed-read/dependency/major-policy decision. Unknown remains fenced.

## File ownership on later explicit release

Five production files only:
- apps/core/src/tuntun_core/bootstrap/container.py
- apps/core/src/tuntun_core/services/search/workflow.py
- apps/core/src/tuntun_core/services/search/operation_handoff.py
- apps/core/src/tuntun_core/services/search/status_writes.py
- apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py

Transferred drafts, only when exact hashes appear in the handoff:
- tests/integration/search/test_search_status_graph.py (v2,16 cases)
- tests/integration/search/test_search_status_start_replay.py (36 cases)
The separately prepared test_search_status_workflow_shell.py is NOT owned or
collectable until a later explicit root transfer; its preparer is still active.
Begin graph/core TDD without editing that preparer's file.

Existing direct-caller fixtures may need exact mandatory dependency migration:
tests/integration/search/test_controlled_search_workflow_composition.py,
test_search_operation_handoff.py, test_search_operation_engine_handoff.py,
test_search_operation_budget_drain.py; tests/integration/privacy/
test_global_reconciliation_runtime.py and test_transport_reconciliation.py;
tests/integration/api/test_guest_bootstrap.py;
tests/integration/identity/test_production_container_wiring.py;
tests/integration/reachy/test_production_composition.py;
tests/unit/search/test_status_writes.py. Capture before images before edits.
Use real shared scratch graph/owner fixtures. Report any additional needed file
before expanding ownership. Existing assertion intent must stay intact; narrow
decision/port doubles cannot establish positive status/finance/cleanup authority.

## A1 — one actual graph at build

- [ ] Add private retained container fields _search_status_lifecycle,
  _search_status_bridge, _search_status_repository. Build exact existing classes
  once using actual PrivacyAuthorityStore.state_snapshot().process_epoch,
  existing core clock/evidence and bridge._worker_facet(). No new UUID/epoch field.
- [ ] Thread those exact objects through real build/constructor/composition.
  Private storage may represent uncomposed privacy-disabled state; preserve the
  current privacy-runtime prerequisite rejection and never create fallback epoch.
  Every instantiated workflow/writer has mandatory real dependencies.
- [ ] Compose SearchBudgetService and _SqlSearchRoutePersistence with SAME
  worker facet/repository. Preserve actual generic BudgetGuard/factory identities.
  Workflow receives bridge itself and creates its one existing handoff with it.
  Receipt/factory B/C inputs are not invented early; later stages wire them.
- [ ] Actual one-shot compose, failing-constructor unregister/retry, closed
  authority, independent process containers and engine reuse retain exact graph.
  Pure construction performs no coverage installation, admission or readiness.

## A2 — real lexical producer shells

Required ControlledSearchWorkflow constructor additions:
uow_factory: _StatusUoWFactory, status: _SearchStatusBridge,
status_repository: _WorkflowStatusWriter. Store _uow_factory/_status_repository;
these names are root-adopted in graph-root-review. Mandatory, no defaults.
Use local structural _StatusOriginalUoW and _StatusUoWFactory from adopted §3,
the actual native original, and local synchronous writer protocol with exact
repository signatures. Avoid runtime annotation cycles via TYPE_CHECKING.

Exact helpers:
async _start_status(self, record: _Record, *, ownership: SearchStatusStartPermit) -> None
async _enter_decision(self, record: _Record) -> None
async _read_committed_start(self, record: _Record, *, ownership: SearchStatusStartPermit) -> None

- [ ] In decide, actual begin precedes its existing outer failure boundary. Inside
  that outer try, get sole status_start, await _start_status, await _enter_decision,
  then existing _decide/authority.prepare. Storage failures must NOT be converted
  by _decide's narrow authority/decision catches into successful offline/no_web.
- [ ] _start_status passes ONLY immutable token household/operation/turn/original
  context-session/admitted_at to start_in_uow in one lexical callback returning
  None. No second operation UUID, SQL-derived key, owner or callback result DTO.
- [ ] _enter_decision checks owner, issues decision_entered with _SourceIds(),
  captures permit key/revision, then invokes transition_in_uow with phase='deciding',
  validation_entered=False, event='decision_entered', ownership=permit. None result.
- [ ] Each helper owns distinct original UoW: same actual task enter/bind/callback/
  commit/full exit/ack. Track entered and bound separately; ack only bound original.
  Recovery via same-original aclose is OUTSIDE successful-entry branch so actual
  post-BEGIN partial entry is recovered too. Re-raise original BaseException or
  cancellation after recovery/ack. Secondary exit/close/ack errors use safe opaque
  notes, not str/repr/overridden add_note or replacement primary. Unknown/incomplete
  or noncommitted ack cannot proceed to next producer. No automatic retries.
- [ ] Preserve existing real failed-close boundary, immutable route owner forwarding
  and suspension. Public decide cannot restart to recover lost delivery. Existing
  no_web/finish cannot claim terminal source or completion that D/GateB lacks.

## A3 — exact committed-start read, never a writer

Implement actual _OperationHandoff._status_committed_start(record, permit) and
bridge _committed_start(slot, permit). Return exactly
tuple[UUID, UUID, UUID, UUID, datetime, SearchOperationKey]: household, operation,
turn, ORIGINAL context-session, admitted_at, committed key.
- [ ] Actual handoff check/current task, exact slot/start identity, real committed
  start cursor key, no pending/unknown/closing/retired state. Later genuine ordinary
  acknowledgments need not equal start. Use bounded retained start/cursor facts,
  never a registry, fresh revision, SQL query or new token.
- [ ] Add verify_started_in_uow(db, *, key, household_id, operation_id, turn_id,
  context_session_id, admitted_at) -> None. Reuse typed validation/coverage and
  authentic source/current-pointer proof; compare exact original tuple/key.
  Do not allocate/claim/record candidate/bind/commit/repair or refresh revision.
  Original context-session comes from retained actual start input, never terminal
  SQL NULL. Missing/replaced/corrupt relation rejects. Terminal positive cases
  require real terminal writers; do not synthesize them to claim coverage now.
- [ ] _read_committed_start performs actual lookup before one read-only original
  and AGAIN after its complete exit/recovery. Callback returns None. Preserve
  primary and partial-entry semantics; never bind/ack committed start to read UoW.
  No-write verification cannot grant mutation authority or rescue stale input.

## TDD, caller gates, review and handback

- [ ] Activate only transferred drafts. Distinguish missing-API/fixture prerequisite
  failures from genuine behavioral RED. Focus graph identity, ordering/storage
  failure isolation, exact committed-start verifier and native shell adversarial
  proofs. Use genuine private SQLCipher, original transaction and real owner.
- [ ] Migrate actual production calls and named constructor recipes without
  throwing away existing behavioral assertions. If B/C/D prevents a genuine case,
  run it and report exact unmet dependency; do not skip, xfail, fake terminal rows
  or count constructor progress as tested lifetime behavior.
- [ ] Focused gates: graph, start replay, explicitly transferred shell suite, status
  writes/bridge transactions/mutations, actual workflow composition/handoff/
  engine/budget-drain and affected privacy/production wiring suites. Root will
  authorize exact safe caller invocation where a suite contains native/installed
  cases; do not blindly run an unsafe full module. No broad pytest discovery.
- [ ] Cover unchanged owned budget/route writes+shell+policy and actual old route
  persistence (two known I2 failures remain actual failures until lifecycle fix).
  Run full persistence62 with both257 if shared allocation/source-proof/installer
  logic or historical fixture changed; if solely additive exact-read seam, report
  unchanged dependencies and use fresh targeted read/core regression evidence.
- [ ] Ruff check/format-check all touched files; source-aware mypy every touched
  production file plus same seven route-source set. No ignore/default to hide I1.
- [ ] Produce full dirty-before-to-final context patch, per-file before/final hash
  manifest, exact caller inventory and report .superpowers/sdd/
  search-status-workflow-start-implementation-report.md with real commands,
  terminal handles/results, RED/GREEN, still-failing cases and proof limits.
  All source freezes must be explicit; never edit during frozen reviewer gates.
  Return every runtime handle terminal and explicit ownership handback. Root
  coordinates independent spec/quality review and proportional fresh proof.

Existing39 workflow failures and2 lifecycle failures are not waived. No final
route integration acceptance before fresh combined statics/affected real callers;
no full Phase1 before all original production/installed/home/release requirements.
