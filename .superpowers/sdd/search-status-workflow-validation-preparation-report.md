# Workflow/start/first-pass/validation dependency map — SOURCE ONLY

2026-09-23. This is a bounded preparation report for root adjudication, not an
implementation, runtime result, acceptance decision, or release. The sole write
is this report. No Python/SQL/import/collection/static/test runtime, production,
test, or fixture edit, child, Git operation, install, external/credential/device
operation, process discovery, or cleanup occurred. The route writer retains
exclusive ownership of its seven production files and all runtime.

The writing-plans skill supplied explicit dependency/caller ordering; the
delegated brief overrides its normal implementation-code, test, commit and
execution-choice workflow. The using-superpowers skill explicitly exempts a
dispatched subagent. No authority is inferred from either skill.

## 1. Findings and controlling evidence

The constructor failure is a real first blocker, but repairing it alone cannot
run controlled search. The actual facade has no start/decision transactions;
its answer path has no first-pass transaction or captured fence; two-pass starts
validation immediately after result checks; the current receipt store is still
unowned. Repository transition support does not yet include first_pass_entered
or validation_entered. The existing owner/bridge already enforces the private
task/cursor discipline, so adding a second owner or nullable compatibility mode
would conceal these dependencies.

Read and matched these controlling document hashes (paths relative to
`.superpowers/sdd/`):

| Document | SHA-256 |
| --- | --- |
| search-status-workflow-validation-preparation-brief.md | 1954e1fb0e912c6e321e353a36ff6dc99b781f59f6174b35e45dc7075bcaf3a2 |
| search-status-source-writer-interface-report.md | ef2465afd086f65873f654f7d48db5d145ef266e003d161ecbe004f35df28ac1 |
| search-status-source-writer-interface-root-adjudication.md | 89554365a6650f07bda4007b921695a9b4c78b0ca08fd543843189ef8051519b |
| search-status-task3-repository-blueprint.md, §§4/6/10 | b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10 |
| search-status-private-bridge-execution-contract.md | ae4caf2b74c78d1baea2657fee4daedba2202651b0f0905ace6ebac91677952f |
| search-status-receipt-retry-preparation-report.md, §§3–4 | 7a406513392bc0e3679a5d8d2be3b557a7df9a28e52da23eaba212f25fe2feb8 |
| search-status-receipt-retry-root-adjudication.md | 3d2a347556f625bc001d4a523a1a2c4bd30e4cc2c3e273bff27f4f50ad24d826 |
| search-status-receipt-retry-signing-amendment.md | be5d7f3f97f9ae6e00e16c6f87cb905bf8d75bdbc407d0f6ee5e3118dfe8e379 |
| search-status-receipt-retry-contract-review.md | 6f7fd217f65952798666305b639f904a594107f88c6a85ed3f9651c751caa0cc |
| search-status-route-writer-implementation-brief.md | 86fc641b3bbe37d8102c521eb0de2a7e26ffa5285c61de81c54c97c7eafc5e71 |
| search-status-route-writer-runtime-handoff.md | a93139aca0514848b962c831fa3678e9c97c4c3effee41c9ca5f7b20ffe61214 |
| search-status-budget-writer-implementation-v2-deferred-handoff-failures.md | 31eadf126cbd782e786368d5b2df147b71d0fb06432654b287cc65092d0dd4b6 |

The last artifact records terminal session73236/exit1: 39 failed, 410 passed;
the 39 workflow-facing failures share `workflow.py:795` missing required handoff
`status`. They are observed failures, not unrun or waived tests. Its preserved
output was truncated and is not a complete test log. Nothing was rerun here.

The receipt preparation report's §3 exact callable signatures and §4 caller list
were also read. Its envelope is superseded by the adopted signing amendment,
not by a new proposal in this report.

## 2. Actual composition and lifetime

In this report `search/` means `apps/core/src/tuntun_core/services/search/`,
`container` means `apps/core/src/tuntun_core/bootstrap/container.py`, and
`repository` means
`apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`.
All source anchors describe observations during concurrent route implementation;
the hash ledger in §9 is provisional, not a frozen route acceptance input.

Current exact construction chain:

1. `ProductionContainer.build` (`container:2291`) acquires the existing
   `CoreProcessLease` at :2330. At :2360 it constructs `PrivacyAuthorityStore`
   using `uuid4() if privacy_process_epoch is None else privacy_process_epoch`.
   This is the existing process epoch source; it is presently inline and only
   used when privacy post-response is enabled. `PrivacyAuthorityStore:145–147`
   retains it privately. There is no production SearchStatusLifecycle, bridge,
   or status repository construction in the inspected `apps/core/src` tree.
   `SearchStatusLifecycle.__init__` is at `status_lifecycle.py:154`; it is an
   existing primitive awaiting composition, not an already-composed owner.
2. The same build makes `PrivacyOperationTracker(privacy_authority)` (:2367),
   the genuine `BudgetGuard(sqlcipher_uow_factory, clock, ..., budget_evidence)`
   (:2373), and the core/identity/session graph. `CoreContainer` verifies its
   supplied guard's factory/clock/catalog/reviews/evidence identities (:1286).
   Do not substitute a newly built guard for search.
3. `ProductionContainer.compose_controlled_search` (:2732) rejects a second
   successful composition (:2747), requires identity/privacy/session/turn runtime,
   and defines `resolve_search_admission` from the exact `sessions.active`
   admission (:2757). It uses `self.core.clock`,
   `self.core.sqlcipher_uow_factory`, `self.core.budget_guard` and
   `self.core.budget_evidence` (:2841 onward). Those are the trusted dependencies.
4. It builds real route source/prerequisite/authorizer/provider execution,
   active-task tracking, citation manager, mode policy, receipt store,
   `AttemptBackedSearchOrchestratorFactory`, and `ControlledSearchWorkflow`
   (:2844–3002). The actual facade builds the one `_OperationHandoff` itself
   (`workflow.py:795`). The handoff's `begin` owns admission, lease, actual body
   task and sole start token (`operation_handoff.py:285` observed); `answer`
   resumes the same admission and plan. A shared service cannot retain that owner.
5. Current calls at :2932/:2933 still lack required budget/route status inputs;
   receipt construction at :2957 lacks its future required status pair.
   `SearchBudgetService.__init__` already requires `status` and
   `status_repository` (`consent_budget.py:68`). Route adapter changes are live
   route-owned work; their presence is not accepted final evidence.
6. On success, compose stores one `ControlledSearchProductionRuntime` in
   `self.controlled_search` (:3006); on failure it unregisters only its actual
   active-search canceller (:3009). `install_simulated_guest_app` (:3323 observed)
   takes that exact workflow, rejects a different supplied one (:3368–3373),
   and forwards it to the linear/langgraph engine and `build_workflow`
   (:3412/:3423/:3437). These are reuse boundaries, not places to construct a
   new bridge. A failed compose must not silently reset an admitted slot.

Minimal proposed composition placement for root review: at the existing
`ProductionContainer.build` graph boundary, read the epoch from the actual
already-created `privacy_authority.state_snapshot().process_epoch` and retain a
single container-owned `SearchStatusLifecycle`, `_SearchStatusBridge`, and
repository as private dependencies. Construct the existing primitives with
their actual signatures and the repository exactly as adopted:

```python
SearchStatusLifecycle(process_epoch)
_SearchStatusBridge(process_epoch=process_epoch, clock=clock)
SqlSearchStatusRepository(budget_evidence=evidence, clock=clock,
                          status=bridge._worker_facet())
```

Use the very same facet/repository pair in required `status`/`status_repository`
keywords for `SearchBudgetService`, `_SqlSearchRoutePersistence`, and the future
`ControlledSearchReceiptStore`. Give the bridge itself to the actual facade's
handoff. Give the same repository/factory/evidence/clock to the orchestrator
factory and each constructed orchestrator. Generic guard and route read/consume
constructors retain their roles. The facet has no owner-issuance API.

Proposed private retained field names are `_search_status_lifecycle`,
`_search_status_bridge`, `_search_status_repository`; they are ordinary fields
on the existing container, not a wrapper DTO/registry/service. No duplicate
container epoch field or second UUID allocation is needed. Root pointed out the
existing `PrivacyAuthorityStore.state_snapshot()` at :185; source inspection
confirms it returns a frozen observation containing the store's immutable
`_process_epoch` without calling require_open. Reading ONLY that identity from
the genuinely composed authority is preferable to duplicating epoch state.
Neither its closed/generation/raw_word fields nor any public SearchStatusLifecycle
observation grants mutation authority, captures SQL revision or replaces actual
handoff admission. The epoch is constructor identity, not a permit.

Closed privacy is compatible with constructing the pure graph and does not
authorize admission; existing native privacy/operation checks still govern it.
When privacy post-response is disabled, the current compose method rejects at
its existing privacy-runtime prerequisite. Do not generate a fallback epoch or
nullable status path to bypass that boundary. Private container storage may
describe an uncomposed runtime, but every instantiated workflow/writer has the
required real graph. Direct container constructor fixtures must likewise supply
that genuine graph whenever they compose controlled search. This boundary/field
proposal remains for root adjudication, not accepted implementation.

Creating these pure objects does not install coverage or authorize readiness.
Placing their construction before actual startup allows the later installer and
recovery owner to consume the same graph under the real barrier. Building a new
actual process graph obtains its identity from its new actual authority;
rebuilding an engine within the same graph reuses all three objects. There is
no existing hot-rebuild authorization to discard an unresolved or
pending-completion slot.

Actual external callers of compose in the source tree are tests:
`tests/integration/api/test_guest_bootstrap.py:1367,1478,1547,1562` and
`tests/integration/identity/test_production_container_wiring.py:504`.
The installed build entry is
`apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py:566`.
No claim is made that installed controlled-search activation is already wired.

## 3. Required typed private shell seams — proposals, not adopted code

Keep repository signatures from blueprint §4 verbatim, and keep actual
handoff/record arguments loop-side. Use postponed annotations/TYPE_CHECKING
owner imports in producers to avoid handoff/workflow/budget import cycles.
Local synchronous repository Protocols describe methods, never issuance.

The missing dependency keywords can be explicit without a broker:

```python
# Required additions to existing constructor parameters (proposed names/types).
ControlledSearchWorkflow(..., uow_factory: _StatusUoWFactory,
    status: _SearchStatusBridge, status_repository: _WorkflowStatusWriter)
AttemptBackedSearchOrchestratorFactory(..., uow_factory: _StatusUoWFactory,
    budget_evidence: _BudgetEvidence, clock: _Clock,
    status_repository: _ValidationStatusWriter)
TwoPassSearchOrchestrator(..., uow_factory: _StatusUoWFactory,
    budget_evidence: _BudgetEvidence, clock: _Clock,
    status_repository: _ValidationStatusWriter)

async def ControlledSearchWorkflow._start_status(
    self, record: _Record, *, ownership: SearchStatusStartPermit,
) -> None: ...
async def ControlledSearchWorkflow._enter_decision(
    self, record: _Record,
) -> None: ...
async def ControlledSearchWorkflow._enter_first_pass(
    self, record: _Record, *, route: SearchRouteAuthorization,
) -> tuple[SearchOperationKey, int]: ...
async def ControlledSearchWorkflow._read_committed_start(
    self, record: _Record, *, ownership: SearchStatusStartPermit,
) -> None: ...
async def TwoPassSearchOrchestrator._enter_validation(
    self, *, handoff: _OperationHandoff, record: _Record,
    route: SearchRouteAuthorization, first_pass_key: SearchOperationKey,
    first_pass_revision: int, validation_sources: _SourceIds,
) -> tuple[SearchOperationKey, int]: ...
```

These methods each retain their own lexical callback and original-UoW shell.
They do not accept an arbitrary callback, event/phase selection, owner DTO,
settlement or caller outcome. `_WorkflowStatusWriter` contains the adopted
`start_in_uow`, `transition_in_uow`, and proposed read-only `verify_started_in_uow`;
`_ValidationStatusWriter` contains adopted `transition_in_uow` only. Their exact
argument/return signatures are the repository's, not a rewritten kernel.

`_StatusUoWFactory.__call__() -> _StatusOriginalUoW` is the proposed narrow typing
shell. `_StatusOriginalUoW` intersects existing `_AsyncOutcomeUoW` with real
async-context `__aenter__ -> Self`, `__aexit__`, and `aclose() -> None`. Production
supplies the already existing `AsyncUnitOfWorkFactory`, which returns the genuine
`AsyncUnitOfWork` (:598), not a proxy. Base `AsyncUnitOfWorkProtocol` deliberately
does not promise context entry/exit/aclose; no base protocol expansion is needed.
Use the existing receipt `_BudgetEvidence` and clock shape, or local equivalent
structural declarations, without new signing/clock authority.
Keep structural declarations local to workflow/two_pass as needed; two_pass
must not import workflow merely to obtain a typing shell and create a cycle.

Full process publication still needs the adopted lifecycle handle/expected
observation threading. It must be retained on the real operation lifetime and
published only after acknowledged durable events; no public observation supplies
the private SQL revision. The three proposed workflow dependency names above do
not pretend to complete that later owner-read/publication integration.

## 4. Actual decide/start/error boundary

Existing `ControlledSearchWorkflow.decide` at `workflow.py:802` validates its
inputs, calls `self._handoff.begin(checked_turn_id)` before its try, then awaits
`_decide`; `_decide:827` first awaits `authority_provider.prepare`. Its current
PermissionError/type/value/runtime catches map authority failures to no-web/
offline branches. Start/decision storage must be outside those narrow catches.

Required order in that existing outer try:

1. Obtain the one token via `handoff.status_start(record)` immediately after
   genuine begin. The token already holds its operation UUID, original admission
   tuple and admitted_at; do not generate any of them in workflow.
2. `_start_status(record, ownership=token)` creates the real original from the
   composed factory in the same body task. Enter, bind that exact original,
   and execute ONE synchronous callback calling adopted `start_in_uow` with
   `token._household_id`, `_operation_id`, `_turn_id`, `_context_session_id`,
   `_admitted_at`, `ownership=token`. Ignore its synchronous key return; return
   None across run_sync. Repository claim/CAS/candidate occurs inside it.
3. Commit, fully exit, and acknowledge through the handoff. Only committed ack
   permits progress. The stored candidate survives lost callback/result delivery.
4. Check actual owner, issue `decision_entered` with `_SourceIds()`, retain that
   permit unchanged and perform a separate original transaction using:

   ```python
   transition_in_uow(db, key=permit._key,
       expected_revision=permit._expected_revision, phase='deciding',
       validation_entered=False, event='decision_entered', ownership=permit)
   ```

   Callback returns None; commit/exit/ack precedes `authority_provider.prepare`.
   No observation read or SQL latest revision is involved.
5. Continue existing admission comparisons/intent construction/policy call. The
   route group forwards mandatory `handoff=self._handoff, record=record` through
   the actual `SearchModePolicyPort`/`WebModePolicy.decide` call. Reservation,
   route persistence and plan publication must all be acknowledged before
   suspension. No denial becomes a successful durable no_web by itself.

Every new shell must copy the adopted *semantics*, not the brief pseudocode's
abbreviated finally: track successful entry and actual binding separately;
preserve the first BaseException/cancellation; run __aexit__ only after entry;
inspect original outcome and attempt same-original/same-task `aclose` on
incomplete entry as well as incomplete exit. Native `__aenter__` (:318–359) can
fail after BEGIN and retain ownership when cleanup fails. Recovery cannot be
nested under the successful-entry flag. Acknowledge only an actually bound
original, after complete exit/recovery. Secondary errors use safe opaque notes.
Never let ack mask the primary. An unbound/unclaimed attempt is not affirmative
rollback; unknown or incomplete remains fenced. No cleanup task/new UoW may
release or reconstruct another original's outcome.

Cancellation is still re-raised even after committed ack. Any escaped failure
continues into existing `await handoff.failed(record,error)` and close; no public
decide retry or automatic loop is added. A legitimate bounded retry before that
boundary requires actual `status_retry` and the same token/input after affirmative
rollback. The helper names above do not themselves authorize or select retries.

Known-committed start is a distinct read-only prerequisite, still absent:

```python
_OperationHandoff._status_committed_start(record, permit)
verify_started_in_uow(db, *, key, household_id, operation_id,
                     turn_id, context_session_id, admitted_at) -> None
```

The first signature/name and second argument set are adopted proposals from the
source-writer contract. For root review, make the loop-side return explicitly
`tuple[UUID, UUID, UUID, UUID, datetime, SearchOperationKey]`, ordered household,
operation, turn, original context-session, admitted_at, committed key. Implement
its identity check inside the existing bridge/slot, with a private
`_committed_start(slot, permit)` counterpart, and the actual handoff task check.
This is plain retained input/key data, not a new public authority/cursor DTO.

Require the exact retained start token, same live current owner/slot, real
committed start key, no pending/unknown transaction, no close/retirement; later
same-operation phases may have a different most-recent mutation acknowledgment.
Do not incorrectly demand that the last ordinary ack still be the start token.
The slot's retained start plus acknowledged cursor key can supply these facts;
no replay history or registry is needed. Original session stays in the start
token even after terminal SQL session minimization.

`_read_committed_start` repeats that lookup around one fully exited read-only
UoW. The repository verifies complete coverage/exact current pointer/key and
original household/operation/turn/admitted time plus session relation; terminal
null session is not a replacement admission proof. Replaced/removed current,
retired/foreign token or changed owner rejects. No allocation/claim/bind/ack/
INSERT/repair occurs on this read and no key crosses the worker result boundary.
This requires real tests; current mutation tests prove rollback retry, not this
committed-start behavior.

## 5. Resumed ANSWERING and first-pass fence

`workflow.py:915–937` calls the existing handoff.answer, whose real resume clears
the stored plan and captures the new actual task. `_answer:939–971` awaits
`SearchRouteAdapterAuthorizer.authorize`, checks owner/type, creates citations,
calls factory.build_for, then awaits orchestrator.run without owner or fence.

The authorizer (`route_authorization.py:1807` observed) already reopens route,
checks real prerequisites and consume-once, commits its actual UoW and returns
the request. Consumption itself creates the real started provider call and
`claim_begun` accounting (:1641–1765). First-pass entry therefore must allow that
genuine consumed-but-not-dispatched state; requiring no provider-call row would
contradict the real authorizer. Its permit still carries only the acknowledged
reservation/route pair; call/ledger status sources are added at validation.

After authorize's full return and `handoff.check(record)`, require exact
SanitizedSearchRequest and the genuine plan/request/admission binding before
first-pass issuance. Reuse the existing pure `_require_route_binding(request,
route,session_id)` from `two_pass.py:301` (proposal: import the same private helper
in workflow rather than copy predicates). It covers turn, route, request/attempt,
reservation, mode, pass/cap, session and claim expiry. Preserve existing factory
authority checks and citation-session checks. No provider dispatch occurs in
factory.build_for; it constructs one per-answer orchestrator/reasoner.

Immediately before `orchestrator.run`, `_enter_first_pass` checks actual owner,
issues `first_pass_entered` with the exact route/reservation IDs, and uses the
permit's captured key/r in the original-UoW shell to call `transition_in_uow`
with phase='first_pass', validation_entered=False and the exact event. Repository
must reopen genuine route/accounting, validate current/index/owner/admission,
CAS both copies and record its candidate. Only commit/exit/ack permits dispatch.
Return `(permit._key, permit._expected_revision + 1)` on the loop side; this is
the acknowledged first-pass fence, never a SQL-selected cursor.

Adopted async signature, appended to existing keyword-only arguments:

```python
TwoPassSearchOrchestrator.run(..., *, handoff: _OperationHandoff, record: _Record,
    first_pass_key: SearchOperationKey, first_pass_revision: int) -> TwoPassSearchOutcome
```

There is only one literal `*` in the implemented signature. Add the same four
required parameters to `SearchOrchestratorPort.run` (`workflow.py:269`) and
`_run_started_turn`. The actual workflow passes its real handoff/record and those
captured values. Factory.build_for keeps its existing planned/citations signature;
it forwards composed factory/evidence/clock/repository into the constructed
orchestrator (:726), without capturing handoff/record on a shared factory.
The orchestrator checks real owner before dispatch and after awaits that precede
new authority. Cross-task possession of record/key/plan is insufficient.

Repository prerequisites remain absent even though bridge `_body_event`
already recognizes first_pass_entered (`status_writes.py:277`). Extend only the
adopted exact event relation; do not broaden generic transitions or treat accepted
route-bound reserved refresh as first-pass implementation.

## 6. Successful-result read, validation mutation and all receipt paths

`two_pass.py:191–204` awaits first pass and checks exact result type, turn, route
and result cap; :207 currently enters source validation immediately. Real
`SearchProviderExecutionAuthority` completes genuine gateway handling and
shielded budget settlement before returning its success result
(`provider_execution.py:528–556`). Preserve that producer chain. A fabricated
SearchFirstPassResult or pre-send BudgetAccountingContext is not settlement.

After the existing result checks, preserve the original handoff/record and
first_pass_key/first_pass_revision across this adopted async preflight:

```python
_validation_sources(route) -> _SourceIds
```

It receives no caller settlement. Capture trusted clock now for that read; use
one read-only original UoW and ONE sync callback to reopen the canonical route
via the route group's `_require_issued_route_source_in_uow`, compare its full
canonical contract to the supplied route, and call exactly:

```python
verify_search_accounting_in_uow(db,
    reservation_id=route.budget_reservation_id,
    household_id=route.household_id, turn_id=route.turn_id, route=route,
    budget_evidence=evidence, now=clock_now)
```

Require reservation_state='settled', transport_phase='finished',
provider_call_outcome='succeeded', non-null exact provider_call_id/cost_ledger_id/
settled_at, and actual receipt absence for the exact turn. The ordinary accounting
verifier alone does not establish receipt absence: use the existing exact
receipt source read/verifier in that same snapshot and require None; malformed
or unexpectedly present receipt rejects, never silently ignored.
Return only `(provider_call_id,cost_ledger_id)` across run_sync. Roll back/fully
exit, preserving read/exit/cancellation and partial-entry semantics, then construct
exact `_SourceIds(reservation_id=...,route_authorization_id=...,
provider_call_id=...,cost_ledger_id=...)` on the loop; receipt/audit are absent.
This grants no permit and does not refresh the retained first-pass fence.

The actual body then checks owner and issues `validation_entered` with this
tuple. BEFORE opening the mutation UoW require the new permit key/r equals the
captured first-pass key/revision. Merely checking active owner or matching source
IDs is insufficient if an intervening refresh changed revision. The proposed
`_enter_validation` performs only this exact transition:

```python
transition_in_uow(db, key=permit._key,
    expected_revision=permit._expected_revision, phase='validating',
    validation_entered=True, event='validation_entered', ownership=permit)
```

Its one genuine mutation callback claims first, verifies full coverage, exact
current pointer/key/r and route/index copies, reopens canonical route and
authentic succeeded settlement at the repository's trusted mutation time,
requires ALL reservation/route/call/ledger IDs equal permit._sources and receipt
absence, then CASes current AND index to validating/v=true/r+1 and records a
candidate retaining that exact complete tuple. Current `_record_active_candidate`
hard-codes validation=False; it cannot be reused unchanged for this event.
No extra receipt or provider call is created. Mutation-time source drift rolls
back both projections. Known commit plus full exit plus ack must finish before
the first `source_gate.validate` call. Rollback continuation retains the same
tuple/key/r/token and revalidates; it cannot rerun preflight to rescue stale input.

Retain `validation_key=permit._key`, `validation_revision=r+1`, and
`validation_sources=permit._sources` locally after committed ack across the
validation loop, normalization, reasoning, citation validation and receipt reads.
Do not replace them from SQL or request.route_consumption. Three actual branch
routes must pass those SAME values and real handoff/record:

| Existing two-pass route | Required continuation |
| --- | --- |
| No accepted sources, :214–219 | `_limitation_outcome` gets mandatory owner plus validation key/revision/full sources. |
| Citation rejection, :245–251 | Same parameters to the same limitation helper, preserving citation dismissal. |
| Normal accepted answer, :252–261 | Existing single draft goes to adopted `_record_receipt` with the same validation fence; retain presentation minimization order. |

Use adopted signatures verbatim:

```python
async def TwoPassSearchOrchestrator._record_receipt(
    self, draft: SearchReceiptDraft, *, handoff: _OperationHandoff,
    record: _Record, validation_key: SearchOperationKey,
    validation_revision: int, validation_sources: _SourceIds,
) -> SearchReceipt: ...

async def ControlledSearchReceiptStore._prepare_input(
    self, draft: SearchReceiptDraft, *, validation_sources: _SourceIds,
) -> bytes: ...

async def ControlledSearchReceiptStore.record(
    self, draft: SearchReceiptDraft, *, handoff: _OperationHandoff,
    record: _Record, ownership: SearchStatusMutationPermit,
) -> SearchReceipt: ...
```

`_limitation_outcome` retains its existing request/route/response-commitment
arguments and adds the required handoff, record, validation_key,
validation_revision, validation_sources arguments. It constructs one limitation
draft and invokes the same `_record_receipt` helper. `SearchReceiptWriterPort`
currently declares only unowned record->object (:49); it must declare adopted
_prepare_input/record/_resume_receipt/_read_committed_receipt with SearchReceipt
returns. Factory receipts typing must use that port rather than current Any.

The receipt preparation read is additional to successful-result/validation
preflight. `_record_receipt` checks owner before preparation, retains validation
fence, awaits fully exited `_prepare_input`, rechecks owner, derives UUID5 using
`tuntun.search-receipt.v1`, calls adopted `status_receipt(record, sources=replace(
validation_sources,receipt_id=receipt_id),receipt_input=sealed_bytes)`, then checks
permit key/r against retained validation fence BEFORE record's write UoW.
Generic bind_receipt issuance must reject once that specialized path is implemented.

The adopted sealed envelope is version + complete ordered draft + captured_now +
verified call ID + complete content-minimized expected receipt, with the signing
amendment's strict bounds/non-repr/nonlogged/nonpersisted handling. Expected bytes
are equality baseline, not evidence. First write rebuilds with genuine current
route/succeeded accounting and original configured signer; full canonical rebuilt
receipt must equal sealed expected receipt before strict INSERT. Bind then uses
require_claim, exact tuple/current/index CAS/candidate in that same callback.
Known-committed read requires rebuilt == sealed expected == canonical stored,
with exact committed owner lookup both before and after full read exit. Same key
ID with a different root must fail; same root on a different instance may succeed.
No INSERT OR IGNORE, index repair, cached-result shortcut, new clock/draft or
second replay archive. No receipt draft takes caller settlement/cost.

`run`'s existing BaseException boundary dismisses citations (:172–181), and public
answer invokes owned failed-close (:935–937). These boundaries remain. Bounded
same-owner receipt continuation exists only before the failure escapes; no second
public answer/run, restored plan/citations or automatic retry is authorized.

## 7. Caller inventory and feasible implementation order

Wait for final route acceptance and fresh hashes before anyone edits its files.
The dependency order below is preparation only; no runtime or file release follows.

| Increment | Exact production work and prerequisites | Required genuine evidence |
| --- | --- | --- |
| A. Shared graph and initial workflow status | container.py graph retention using existing authority epoch accessor; workflow.py required factory/bridge/repository plus lexical start/decision shells; operation_handoff.py/status_writes.py known-committed-start lookup; repository verify_started_in_uow. Existing real start/decision methods are prerequisites. | Production constructor identity assertions, including closed/disabled boundaries; actual begin->start exit/ack->decision exit/ack->authority ordering; no authority on failed start/decision; genuine original cancellation/partial-entry/rollback/known-commit read cases. This is still incomplete end-to-end composition. |
| B. First pass and validation | workflow.py run port/factory/answer fence; two_pass.py required dependencies/run/helper parameters and source read/transition; repository first_pass/validation exact relation/current+index CAS/candidate. Requires accepted route reader/bind/index and real provider settlement. | Actual authorizer consumption before first-pass; no dispatch until ack; success settlement read; no validation before ack; close/revision/call/ledger drift before issuance/claim; atomic rollback; retained full fence through all three branches. |
| C. Receipt group | receipts.py adopted codec/source factoring/store shells; status_writes.py/operation_handoff.py specialized receipt issuance/lookup; repository receipt bind/verifier; two_pass.py helper and all branch forwarding; container.py mandatory same pair. | Adopted signing/rollback/committed/race matrix, actual provider completion/attestation/settle and immutable receipt source/index/current evidence. Required for source-backed answered/rejected, not supplied by A/B. |
| D. Full lifecycle/completion/startup/owner/API/UI and gates | Existing lifecycle/owner sites below, positive replacement, publication/read composition and pending recovery. Requires genuine terminal sources and Gate B where specified. | Full objective integration/independent review/root verification; no-waiver caller suite and later installed/home gates under separate authority. |

Direct constructor/run caller migration from source search:

- `tests/integration/search/test_controlled_search_workflow_composition.py`:
  actual facade/factory builders and mode/orchestrator doubles.
- `tests/integration/search/test_search_operation_handoff.py`: `_dependencies`
  :25 and actual facade/cross-task/late-receipt tests, including the 39 recorded
  failures; `test_search_operation_engine_handoff.py` and
  `test_search_operation_budget_drain.py`: real engine/facade/drain wrappers.
- `tests/integration/search/test_two_pass_search.py`: direct orchestrator
  builders, ReceiptWriter/FailingReceiptWriter and successful-result setup.
- `tests/integration/privacy/test_global_reconciliation_runtime.py` and
  `test_transport_reconciliation.py`: actual controlled-workflow construction.
- `tests/integration/api/test_guest_bootstrap.py`,
  `tests/integration/identity/test_production_container_wiring.py`, and
  `tests/integration/reachy/test_production_composition.py`: shared production
  construction and application reuse, identity/required-dependency assertions.

Preserve the wider source-writer caller inventory: search
`test_search_receipts.py`, `test_search_provider_execution.py`,
`test_search_revocation_accounting.py`, `test_search_accounting_verification.py`,
`test_search_budget.py`, `test_search_route_persistence.py`,
`test_search_status_persistence.py`, and `tests/unit/budget/test_boundaries.py`;
data-lifecycle `test_profile_search_transaction.py`,
`test_profile_search_integrity.py`, `test_delete_backup_no_resurrection.py`, and
`test_export_delete.py`. Route/budget acceptance may already migrate subsets;
root must compare final caller manifests rather than assume they are untouched
or waive the remaining failures. Required related status/bridge/outcome suites
remain `test_status_writes.py`, `test_search_status_bridge_transactions.py`,
`test_search_status_mutations.py`, current budget/route write+shell suites and
the transaction outcome tests. Full persistence includes both 257-item paging
cases when affected as the route brief requires; this report ran none.

`tests/fixtures/search_status_owned.py:120–242` is useful existing real-owner
budget setup: it begins in the actual test task, installs coverage, uses real
repository start/decision and real budget service. Its `_NoResources` deliberately
raises; teardown only releases lifetime, and `_commit_status` is test-only.
Do not compose its per-test bridge into production, treat it as full cleanup
proof, copy its abbreviated shell into production, or give its private cursor
helper to producers. Full workflow tests must instantiate the actual composed
facade graph and drive begin/answer in the right tasks. Writer tests need real
owner plus actual wrappers and actual authorizer/settlement fixture; a fake
first-pass result alone cannot make the new validation preflight pass.

Only `test_search_status_persistence.py`'s named migration0022 predecessor setup
may call shared production financial/route/receipt source kernels directly before
migration/barrier. Preserve real consume, mark_sent, provider-call finish,
usage attestation and guard.settle. Post-install tests use actual owned wrappers;
no seeded positive status rows, candidate bypass, fake terminal settlement or
borrowed cleanup success. Doubles may prove isolated forwarding/decision shape,
but cannot satisfy integration acceptance by inventing owner/finance authority.

## 8. Necessary later work and bounded decisions for root

None of the following becomes complete by adding constructor arguments or the
four entry transitions:

- Actual handoff `_clean` must fence/drain acknowledged originals BEFORE route
  mutation UoW entry, then owned close/terminal transitions and cleanup scopes.
  Every new cause must retain generation semantics; terminal receipt wins;
  post-claim commits transfer exact cursor even when result delivery is lost.
- `finish` already returns a one-shot completion permit. Workflow's synchronous
  `finish(...,'NO_WEB'/'SUCCEEDED')` calls currently ignore it. Actual finishing
  owner must commit/exit/ack `mark_cleanup_complete_in_uow` after genuine successful
  finish, retain weak exact finishing-task witness, and handle completion failure
  without invoking failed's active-lease path after lease=None. Missing terminal
  proof stays pending; no cleanup_success boolean or private disposition is proof.
- Repository currently rejects any existing current row in start. Genuine
  source-backed terminal cleanup_complete replacement must be implemented and
  verified before A->B turnover, start replay after replacement/removal and
  bounded retirement can be claimed.
- Genuine lifecycle variants are still required in search/route_authorization.py
  ordinary close and `SearchRouteConsentRevocationHandler`,
  `services/identity/consent.py` including `IdentityMutationCoordinator._run`,
  `services/privacy/route_receipts.py`'s `PrivacyRouteReceiptRepository.revoke_turn`,
  and `adapters/sqlcipher/data_lifecycle.py:2853,2877` profile deletion.
  Authorized outer preflight must precede
  mutation entry; same-transaction auth/source revalidation and exact current/
  index/source removal follow. Existing entered-consent authentication cannot be
  replaced by caller IDs or split into an invented authority transaction.
- `bootstrap/lifecycle.py:248–284` already owns process-lease-checked budget
  recovery and old-session cancellation before readiness. Add bounded status
  coverage/recovery enumeration and separate restart-owner transitions there
  under quiesced admissions; do not reconstruct old handoff/lease/task. Pending
  terminal receipt keeps its outcome; active work without required Gate B source
  remains pending/readiness withdrawn. Known original unknown/incomplete is not
  inferred rollback from source absence.
- Publication, owner read, API/UI and coherent process/durable observations remain
  required. No fresh observation or durable revision is write authority. Terminal
  no_web/failure/interruption audit source and Gate B policy remain held. A budget
  denial, empty reservation pointer or successful resource release cannot decide
  those policies. Installed read/dependency choices and installed/home/soak/trial/
  release gates are not decided here; all standing holds persist.

Only these bounded internal seam proposals need root adjudication:

1. Use the existing actual privacy authority's read-only state_snapshot epoch at
   ProductionContainer.build, retain lifecycle/bridge/repository on that existing
   container, and reuse them at one-shot search composition/engine assembly.
   No duplicate epoch state; closed/disabled boundary distinctions are in §2.
   Exact private field and required workflow/factory constructor keywords are
   listed in §§2–3.
2. Adopt the lexical private shell names/typed factory intersection in §3 and
   the original-admission-plus-key tuple return/private bridge counterpart for
   the already proposed committed-start read. No new callback broker or DTO.
3. Reuse the existing pure route-binding predicate before first-pass issuance
   and retain its current run check; require exact successful-result receipt
   absence in the same validation preflight snapshot. These make explicit the
   adopted checks at current call sites, not new policy or additional authority.

No unsettled policy choice is silently converted into a minor seam proposal.
All named integration tests/behaviors above are requirements, not asserted
passing runtime. Root retains implementation/review/acceptance authority.

## 9. Provisional source identity ledger

Hashes captured by read-only shasum during this report. Route-owned files changed
concurrently: early repository transition was at :509, later provisional route
bind/verification were at :511/:575 and transition at :598. The latter still
accepted only decision_entered/active_phase_refresh. No intermediate source is
a frozen accepted input; root must refresh all route-owned hashes/anchors after
the route writer's final handback before using this as an implementation brief.

```text
88c6b2079b1efe31ec6930d5770fb12058daa4461f7db79a7f9e2921773bdbc1 bootstrap/container.py
60876c1737c1edf352ef1069a46f30af935277467aa0bb0954e55426892e8dfb bootstrap/lifecycle.py
805083a59856bc32f66a6cd3365541b6e53b43a483d1af40b2a0d0e51c72ee8f search/workflow.py
3557a007a1216f61e901e806928e3a6b0bbbbfdef7ccec442f33a252b1826a8f search/two_pass.py
2b301695502e70d95e4433ee34343e93ad13700cfd6306d900fdc59254b60734 search/operation_handoff.py
51bf2929d5379924053d68f979207af5692fc39c37fe8f9f37ddbb24dfa9e063 search/status_writes.py
c7b7340c6650d3c7c350817dfe80cf7ed71e83a64a06405d415174995d2e0cf3 search/status_lifecycle.py
36efc2bbed9f592d3cfc1c85f4ca288ecfc638aa5ee1b5d4a43177fe626d7d05 search/consent_budget.py
68c16335e9f9aa1e4afdf6b3e1915a5370beb278300eca3fdedad2bdce2983a5 search/receipts.py
614ad0c631bef4f98dba24b37ec10b96f552e15630b8f738abef7bca1eb6a43c search/provider_execution.py
aa17a24c685863ebf75f64b73891afbea257ec34bfa93b7169a90d8be2de627f search/route_authorization.py
2d91c25b980ec39e3ef2ca87000a7a7cae93908fb33154433cd7111de6dad914 adapters/sqlcipher/search_status_repository.py
8952782d5d847b85bd75a5c21b906807bd10419750257cf799f8b5c0dc9cc700 adapters/sqlcipher/async_unit_of_work.py
58b4dec526db40eee402939b82fdaed20e0e84981872b9726fc7f70776872518 services/transactions/protocols.py
d0ee84b9dec8bd23b6b808eb9d99f9af619733a9b6f83c2622e02cd2f48ec935 services/privacy/authority_store.py
e9c821aad07b269c885d60a8d8149b66bf1ea4076f861a62cad1d50c9df8a5c8 tests/fixtures/search_status_owned.py
ea06d4f98218938476f59ae28944ed5d960e3ae7c3e3c0cddd5756084608f0e8 tests/integration/search/test_search_operation_handoff.py
```

Production ledger prefixes are under `apps/core/src/tuntun_core/`, except
`search/` which expands as stated in §2; test paths are repository-relative.
This report does not alter or certify the concurrently edited route sources.
