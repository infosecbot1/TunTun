# Workflow/start/validation dependency map — root adjudication

2026-09-23. Adopted internal design refinement under the user's delegation of
minor changes, not production implementation, readiness or acceptance.
Root fully read report5a0c1be8 (653 lines;05dda4/0d0782/e6b3ff), independently
checked actual authority/owner/workflow/two_pass and controlling interface sources
(741448/b13dc2/3d7148/4fe65b), and FULL independent review22defa.
Review8d4ace7b8fd708c36c08041c26c39be69e456e9905f75f19de27d2634367077a
reports spec compliant/task quality approved, Critical0/Important0/Minor0.

## Adopted minor internal decisions

1. Build and retain one existing lifecycle/bridge/repository graph at the existing
ProductionContainer.build boundary from actual privacy_authority.state_snapshot().
process_epoch. Read identity only; closed/generation/raw_word fields grant no
admission/mutation authority. Use private container fields _search_status_lifecycle,
_search_status_bridge, _search_status_repository. Use same bridge facet/repository
at actual workflow/budget/route/receipt composition and engine reuse; no new epoch,
engine-local bridge, registry, guard, optional writer dependency or replacement owner.
Privacy-disabled composition keeps the existing rejection prerequisite. Pure object
construction supplies neither coverage installation nor readiness. Full lifecycle
publication threading remains required, not replaced by these three fields.

2. Adopt report §3's minimum typed required dependencies and lexical method names:
ControlledSearchWorkflow requires uow_factory/status/status_repository;
AttemptBackedSearchOrchestratorFactory and TwoPassSearchOrchestrator require
uow_factory/budget_evidence/clock/status_repository. Local _StatusUoWFactory and
_StatusOriginalUoW structural typing describe the actual native original, never a
proxy or base-protocol expansion. Adopt _start_status, _enter_decision,
_enter_first_pass, _read_committed_start and _enter_validation as spelled in §3.
They are distinct lexical producer shells, never a generic event/callback broker.

3. Adopt existing proposed committed-start lookup's concrete return:
_OperationHandoff._status_committed_start(record, permit) ->
tuple[UUID, UUID, UUID, UUID, datetime, SearchOperationKey], ordered household,
operation, turn, original context-session, admitted_at, committed key; use private
bridge _committed_start(slot, permit) to verify the existing retained start and
cursor. Require actual current task/record/slot/start identity, acknowledged start
key and no pending/unknown/closing/retired state. Later same-operation phases do
not require last ordinary ack to still equal start. One read-only
verify_started_in_uow verifies exact original tuple/current key/coverage/session
relation. Actual lookup repeats after full read exit; no claim/rebind/ack/allocation,
history or SQL-derived latest revision. Original session is never inferred from
terminal-null SQL. Genuine terminal/replacement cases require their authentic
source/completion prerequisites; do not fabricate them for a positive test.

4. Reuse current pure _require_route_binding before first-pass issuance, retaining
the existing run check. Authorizer genuinely consumes route/creates claim_begun
provider call before first-pass; no invented no-call condition. Original first-pass
commit/exit/ack yields captured key/r+1 before provider dispatch. Actual settled-
success preflight requires exact receipt absence in the same source/accounting
read; mutation revalidates full tuple/current/index against original retained
fence and acknowledges BEFORE source validation. Both limitation branches and
normal receipt branch retain unchanged full validation tuple/key/revision.
Receipt preparation/signing contract remains separately controlling.

## Dependency order and failed gates

Adopt map §7 ordering: A shared graph/start/decision/committed-start; B actual
first-pass/settled-success validation; C receipt producer/signing/all branches;
D full lifecycle/completion/startup/publication/owner/API/UI and acceptance.
This is an internal implementation schedule, not a reduced objective. Route
source contract/genuine gates/review precede editing its owned files for A.
Actual five missing-argument mypy failures reported29802/73e1e9 remain failed:
preexisting workflow handoff and budget composition, plus new required route
adapter pair. Do not default, ignore or create a throwaway bridge to hide them.
After actual A wiring, rerun combined source-aware static gates. No full static
or whole-workflow acceptance is claimed while these failures remain.

Only source-only preparation of disjoint future tests is released by this record.
No future production/runtime release yet. Route author retains sole Python/SQL
and current production ownership. Frozen before-images and final route hashes
must replace all provisional anchors before actual A implementation. Existing39
handoff failures remain observed/deferred; constructor arguments alone do not
make them, full cleanup, no_web/GateB, installed/home or Phase1 pass.

All standing Git/install/download/sync/network/browser/listener/SSH/VPN/Reachy/
installed DB/Keychain/real-credential/process discovery/kill/cleanup/new-worktree
and major-policy holds persist. No GateB/dependency/installed-read choice is made.

