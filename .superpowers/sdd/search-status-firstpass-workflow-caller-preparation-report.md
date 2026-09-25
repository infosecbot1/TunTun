# Increment B2 actual caller and fixture inventory — SOURCE ONLY

2026-09-23. Prepared against brief
`bc5b05ffb432975d37d75570f81789d6249b966b9094556dbcc5a887b09743cb`.
Read the root workflow adjudication and dependency map §§3,5–7, then the actual
sources below. This report is the only write. No import, collection, Python,
SQL, test, static check, Git operation, external activity, process operation,
or child was performed. B1 retains its two files and sole runtime. Source
observations and proposed coverage below are not passing evidence or releases.

Path abbreviations: `search/` = `apps/core/src/tuntun_core/services/search/`;
`container` = `apps/core/src/tuntun_core/bootstrap/container.py`; `tests/search/`
= `tests/integration/search/`. Line anchors are from these current sources,
not the earlier dependency-map line numbers.

## 1. Current boundary and exact migration sites

Increment A is present: `search/workflow.py:824–881` already requires and retains
`uow_factory/status/status_repository`, creates the real handoff with status,
and `:888–902` enters actual start then decision before `_decide`. Shared fixture
`tests/search/test_controlled_search_workflow_composition.py:53–71` now constructs
a real bridge/repository and installs coverage. The old missing-handoff-status
constructor diagnosis is superseded; it must not be used to characterize the
remaining failures. This inspection did not rerun any prior failure set.

The actual first-pass and validation omissions remain at `workflow.py:1221–1254`
and `two_pass.py:155–211`. B2 must add four required constructor dependencies
(`uow_factory`, `budget_evidence`, `clock`, `status_repository`) to the factory
and two-pass orchestrator, and four required run arguments (`handoff`, `record`,
`first_pass_key`, `first_pass_revision`) to the port/run/internal forwarding.
`build_for(planned=..., citations=...)` itself keeps its signature and must not
retain an operation owner on a shared factory.

| Class | Exact call site / declaration | Required consequence |
| --- | --- | --- |
| Production composition | `container:3155` factory constructor | Forward the existing graph's factory/evidence/clock/repository; no new bridge or guard. Receipt constructor nested at `:3163` separately needs C's mandatory pair. |
| Production factory | `search/workflow.py:748–794`, constructor; `:806–821`, `TwoPassSearchOrchestrator(...)` | Declare/store four required dependencies and forward identical objects. `receipts: Any` at `:755` is also the C receipt-port migration seam. |
| Production run | `search/workflow.py:348–355` port; `:1250–1254` invocation | Add owner/fence keywords. After actual authorize return/type check (`:1228–1241`), reuse `two_pass._require_route_binding`; run `_enter_first_pass` immediately before dispatch and pass its retained key/r+1. |
| Production forwarding | `search/two_pass.py:155–179`, `:183–204` | Add the same four required keywords to `run`, its `_run_started_turn` invocation, and `_run_started_turn`; check actual task owner before dispatch/after relevant awaits. |
| Test constructor | `tests/search/test_two_pass_search.py:197–218`, `_orchestrator` | Four dependencies; a fake Search result plus IDs is insufficient for positive validation. |
| Test direct runs | Same file `:244,288,315,324,356,390,425,458,472,512,548,569,593` | All 13 run calls require actual owner/fence. The repeated runs at `:315,324` and `:458,472` need separate genuine operation lifetimes where appropriate; do not reuse one spent plan/fence. |
| Engine fixture | `tests/search/test_search_operation_engine_handoff.py:113–122`, `_Orchestrators.build_for`; construction at `:190–194` | Forward real four dependencies into actual orchestrator. Existing `_Search` at `:82` supplies fabricated results; `_AdapterAuthorizer:125` merely fixes expiry on a fabricated claim. |
| Handoff fixture | `tests/search/test_search_operation_handoff.py:754–761` | Direct two-pass constructor needs dependencies. Its `:738–752` receipt gate and `:777–785` fabricated-authorizer expiry correction are not settled accounting. |
| Isolated forwarding double | `tests/search/test_controlled_search_workflow_composition.py:300–320`, `_OrchestratorRun` / `_Orchestrator.run` | Extend explicit signature/recorded inputs to prove exact handoff/record/key/revision forwarding. Returning its fake outcome cannot prove integrated first pass, validation, receipt, or completion. |
| Receipt doubles, C | `tests/search/test_two_pass_search.py:171–177,578–581`; `test_search_operation_handoff.py:743–752` wrapper | Existing `record(draft)->object` does not satisfy adopted prepare/owned record/resume/committed-read contract. The wrapper discards kwargs when forwarding; C must preserve them. No no-op receipt compatibility path. |

The shared composition `_ModePolicy` at `:248–260` invents a route, and
`_AdapterAuthorizer:263–300` invents consumption/provider-call IDs. Its claim
expires at NOW+20 seconds (`:296`) while `_route:131` expires at NOW+30, so reuse
of the pure route-binding check also makes the existing answer test `:524`
reject before a repository attempt. Correcting this mismatch alone still leaves
absent owned reservation/route/accounting. Shape-only forwarding tests can remain
clearly labeled isolated tests, but cannot stand in for the new genuine tests.

### Existing callers that are not new B2 constructor breaks

| Caller / evidence | Actual reach and remaining implication |
| --- | --- |
| `test_search_operation_handoff.py:36–62`, `_dependencies`; facade sites `:72,83,89,115,154,166,200,225,287,355,395,429,456,570,580,601,631,693,771,821` | Already forwards `**status_graph`. Answer-reaching cases inherit the fake mode/authorizer/orchestrator limitations and new explicit run signature. Constructor-only and pre-answer rejection cases do not require fabricated finance. |
| `test_controlled_search_workflow_composition.py:413,594` | Facades already use A's graph. The shared fake answer path must be separated from genuine end-to-end acceptance. |
| `test_search_operation_engine_handoff.py:181` | Facade already receives graph. Genuine engine/session/task execution at `:226–240` does not make its search/receipt leaves genuine. Successful engine/citation tests at `:264` and receipt-stage cancellation at `:363–364` require further fixture work and C. |
| `test_search_operation_budget_drain.py:163–215` | Real WebModePolicy, owned SearchBudgetService and owned route persistence already share graph. `adapter_authorizer` and `orchestrator_factory` are `_ForbiddenProvider`: intended reservation/drain cases do not cross B2 run. |
| `tests/integration/privacy/test_global_reconciliation_runtime.py:880–928` | Same real budget/route shape with forbidden answer leaves; facade already receives graph. Its reservation/close concerns are not solved by B2 arguments. |
| `tests/integration/privacy/test_transport_reconciliation.py:579–620` | Graph installed; `_dependencies(graph)` reused, policy intentionally held before answer. No new direct run migration for that case. |
| `tests/integration/api/test_guest_bootstrap.py:1399,1517,1595,1609`; `tests/integration/identity/test_production_container_wiring.py:504` | Actual production compose callers exercise nested factory construction, so constructor migration must be atomic with container call. Existing assertion at guest `:1440` only proves factory type; add identities of all required B dependencies. Guest `:1429–1435` rejects invalid admission before provider/SQL leaves and is not a positive answer proof. |
| `tests/integration/reachy/test_production_composition.py` | Named file inspected with focused constructor/run/compose search; no matching B2 constructor/compose site. Do not list it as an identified direct migration. |

## 2. Minimal genuine fixture recipe and reuse limits

No inspected existing fixture is a complete genuine workflow-to-receipt fixture.
Build a bounded new B producer fixture from real components with these explicit
prerequisites; this is a recipe for later authorized implementation, not a claim
that it already exists or executes.

1. Reuse the temporary SQLCipher database/native `AsyncUnitOfWorkFactory` recipe
   in `test_search_status_budget_writes.py:78–106`, and actual catalog/evidence
   from `tests/fixtures/budget.py:12,164`. Use one coherent clock within catalog
   validity (the current catalog expires 2026-09-26). Install coverage with the
   production installer before admission. Fixture setup may construct graph,
   resources and data, but actual `workflow.decide` and `workflow.answer` must run
   inline in the intended body task; no async fixture task may begin that owner.
2. Construct one bridge/repository, PrivacyOperationTracker and real admission;
   the real facade creates/owns its handoff. Use genuine `WebModePolicy`,
   `SearchBudgetService` and `_SqlSearchRoutePersistence` with this exact graph,
   as the budget-drain harness demonstrates at `:159–178`. The authority and
   intent must bind the same household/subject/session/turn and canonical wire
   request; do not use its `_ForbiddenProvider` for answer.
3. Use actual `SearchRouteAdapterAuthorizer` (`route_authorization.py:1830–1890`)
   and `SqlSearchRouteAuthoritativePrerequisites:1276–1485`, not direct consume as
   an authorization substitute. This requires a real active adult/owner subject,
   current self WEB_SEARCH consent with matching counted generation, open privacy
   generation, exact reviewed provider/policy/citation versions and a genuine
   not-claimed reservation. Its authoritative SQL predicates at `:1356–1485`
   must pass. The inspected `_reserved_route` fixture does NOT create those
   subject/consent sources; root must supply a real identity/consent producer
   fixture or release its construction. No ready complete fixture was found in
   the named integration/security-search sources by exact class-name search.
4. Real `decide` must reach acknowledged reserve/route publication. Real answer
   consumes once through the authorizer, producing the started provider-call
   and `claim_begun` before `_enter_first_pass`. Capture row snapshots read-only
   at this boundary; no positive status/finance/receipt seeding. In a native
   commit/exit/ack gate, assert no search dispatch yet. On genuine ack release,
   assert dispatch receives the captured first-pass key/revision and original
   handoff/record. Observe/forward actual methods rather than replacing their
   authority checks.
5. Use `OpenAISearch` (`adapters/openai/search.py:453–505`) with a local response
   transport, real `SearchOutputValidator`, actual
   `SearchProviderExecutionAuthority`, real `ProviderGateway`,
   `ProviderCallRepository`, evidence and existing guard. The local transport is
   only the provider-response leaf. Authority `provider_execution.py:477–558`
   validates the dispatch route, marks sent and awaits real gateway completion
   and shielded settlement; gateway `providers/gateway.py:239–251,264–300`
   attests usage, finishes the real call and invokes the response leaf. Let that
   chain produce settlement before the validated first-pass result returns.
6. The B preflight reads canonical route + actual accounting + exact receipt
   absence in ONE snapshot, returns only call/ledger IDs, and fully exits before
   issuance. Observe exact reservation/route/call/ledger tuple and retained
   first-pass fence. Hold validation mutation commit/exit/ack and assert zero
   source-gate calls; release, then observe the first genuine SourceGate call.
   A local resolver can pause/raise to end this bounded B test before receipt.
   Assert explicit expected failure and original/cursor facts before lifetime
   teardown; do not claim successful whole workflow or successful cleanup.

Reuse ledger (sources read, not executed):

| Existing fixture | What is real / what is missing |
| --- | --- |
| `tests/fixtures/search_status_owned.py:120–241` | Same-test-task actual owner, native originals, owned start/decision/budget. `_NoResources:101–103` intentionally raises; `:157–160` only finishes lifetime. `_commit_status` is a test shell, not production-shell fault coverage. |
| `test_search_status_validation_transitions.py:59–138,248–317` (B1-owned concurrent source) | `_route` persists through owned adapter and really consumes; `_advance_accounting` really marks sent, starts network phase, attests, finishes and settles. It bypasses the actual authorizer/prerequisites, and builds `request_intent` as a string. `_lifetime` explicitly expects cleanup failure. Strong repository prerequisites, not full workflow authorization/dispatch or cleanup proof. Its observed module header still says HELD/UNEXECUTED; only B1/root may update runtime evidence. |
| `test_search_status_route_writes.py:189–293` and budget `_ready:117` | Actual reservation, sealed route and owned persistence; random subject/consent IDs and `provider-review-v1` do not satisfy actual SQL authorizer. `_review` uses review version 1; use the real returned review identity consistently. |
| `test_search_execution_authority.py:74–213` | Valuable genuine gateway/call/guard assembly. `_prepare_search:97` still constructs `SearchBudgetService(guard)` without required status; `:177–181` directly persists/consumes; `AllowDispatchPrerequisites:37–48` does no authoritative checks. Do not import it as an already-valid full fixture. |
| `test_search_provider_execution.py:36–132` | Genuine financial producer order example, but raw guard reserve and direct route writer; not an adopted post-install owned workflow fixture. |
| `tests/fixtures/provider_routes.py:31–68`; `tests/fixtures/provider_egress.py:139–151`; budget `:138–146` | Temporary native storage useful. `PrerequisitesFake`, generic route fixture and no-op CurrentReviews do not establish the actual search subject/consent/review authorization. |

## 3. Required B shell/cancellation seams

Reuse the instrumentation pattern of `test_search_status_workflow_shell.py`,
whose `_case:123–218` creates real originals and observes identity, task and
acknowledgments. Extend coverage to each new lexical mutation shell AND the
separate read preflight; passing A or B1 cases does not execute those B shells.

| Seam / existing pattern anchor | Concrete B assertion |
| --- | --- |
| Entry before BEGIN, workflow-shell `:867–897` | Fail native Engine.connect. No `__aexit__`, bind, claim, callback, commit or ack on unentered original; unclaimed is not rollback/retry proof; no dispatch/source gate. |
| Partial entry after BEGIN, `:554–611`; native `async_unit_of_work.py:318–359` | Raise after native UnitOfWork entry and fail first connection close. Same original/same task `aclose` recovers before primary returns; no successful-entry flag may suppress recovery, and no bind/ack on never-bound original. |
| Before claim / SQL CAS / post-candidate loss, `:461–550`; B1 `_attempt:156–219` | Hold/fail worker before actual claim; close must fence claim. Real current or index CAS fault rolls back both. Cancel after genuine candidate or lose callback delivery: result crossing remains None, original outcome/candidate decide acknowledgment, never a synthesized revision. |
| Commit delivery, `:476–480,525` | Raise or cancel after real commit; full exit/ack transfers committed cursor, but cancellation/primary still escapes and dispatch/source gate remain uncalled. No automatic public retry. |
| Exit/ack secondary faults, `:617–672` | Preserve exact primary BaseException identity; opaque built-in notes; native recovery on incomplete exit. Ack never masks primary, and no bound original may be acknowledged before complete outcome. |
| Unknown / incomplete commit, `:677–721` | Real driver ambiguity stays unresolved; do not infer from SQL. Retain original/cursor fencing; same-original recovery may resolve known commit only after complete exit. |
| Read preflight entry/read/rollback/exit cancellation, analogous `:774–864` | One source snapshot, no claim/bind/ack/mutation; same-original partial-entry/exit recovery. Failed/cancelled read grants no validation permit/source-gate entry. |
| Cross-task, `:900–925` | Invoke real first-pass shell/run/validation continuation from a foreign task with exact owner/record/key: rejects before original/dispatch. Never patch task identity or create proxy owner. |
| Close during preflight / before mutation claim | Gate real read exit or worker claim, request actual handoff close and join bounded tasks. Resumed producer cannot issue or claim validation. Cleanup result remains separately failed/pending until D. |
| Retained revision drift across preflight | Capture real first-pass r, finish authentic settlement, hold preflight exit; while still in actual owner task perform a legitimate owned `refresh_active` preserving phase/sources, commit/exit/ack to r+1, then resume. New validation permit must be rejected against retained old r BEFORE mutation-UoW creation even though source IDs match. Do not refresh saved fence from SQL. A foreign task cannot legitimately create this drift. |
| Mutation-time route/call/ledger/current/index drift | After real preflight, inject narrowly scoped negative source/SQL damage or use genuine other-operation sources as mismatch donors; verify rollback and no source validation. Any explicit owner rollback continuation retains same tuple/key/r/token and revalidates, never reruns preflight to rescue drift. |

For positive ordering, observe native first-pass commit then exit then committed
ack before actual provider dispatch, and analogous validation ack before first
SourceGate.validate. Merely reading a committed row while exit or ack is held
does not prove the required ordering. Cancellation/partial-entry tests must
assert recovery before finalizers, whose resource closure otherwise hides a bug.

## 4. B/C sequencing conflict and minimal options for root

The conflict is concrete, not a constructor-only issue:

* B reaches `two_pass.py:210–215` (zero accepted sources), `:246–252`
  (citation rejection), or `:253–261` (normal answer).
* Both limitations converge on `_limitation_outcome:270–296`, which immediately
  invokes unowned `receipts.record`; normal answer does so at `:261`.
* `SearchReceiptWriterPort:49–50` only declares unowned record, and actual
  `receipts.py:782–813` still implements it, using `_insert_or_require_same_receipt`
  and `INSERT OR IGNORE` at `:981`. There is no adopted `_prepare_input`/owned
  record/resume/committed-read producer here yet.

Thus full successful branch coverage cannot be supplied by B alone without
running a writer that C must replace. B must retain the same acknowledged
validation key/revision/full tuple across normalization, reasoning, citation
validation and all three branches; it cannot recover them later from SQL.

Root's minimal contract-preserving sequencing choices (not selected here):

| Option | Consequence |
| --- | --- |
| Keep B bounded and treat B+C as the combined answer-path acceptance gate | Implement/test B ordering and failure shells with intentional pre-receipt interruption. Keep successful branch cases explicitly outstanding (not blanket xfail or fabricated pass), then integrate C before permitting actual successful workflow execution. B is not a releasable whole-workflow milestone. |
| Release the C receipt producer prerequisites before/with B2 branch wiring | Build the adopted sealed preparation/signing/owner issuance/store/bind path, then wire all three branches with required retained fence and run genuine successful/rejection tests. This changes file/runtime sequencing only; root must explicitly coordinate ownership, not alter contracts. |

Do not introduce temporary unowned receipt adapters, optional/no-op status
dependencies, guessed receipt IDs with fake positive rows, swallowed failures,
or expected-failure blankets to make B appear complete. An isolated forwarding
test may inspect arguments at an intentionally failing boundary; that proves
forwarding only and does not authorize an unowned successful receipt write.

Durable close/completion is an additional dependency beyond C:
`operation_handoff.py:542–595` drains status attempts and resources but explicitly
leaves repository terminal/completion orchestration pending; `workflow.py:1215`
ignores the permit from `finish`, and `operation_handoff.py:371–396` returns it.
Neither held repository transitions nor A's deliberately failing resource ports
can satisfy engine/session successful cleanup, terminal replacement, or D gates.

## 5. Evidence fingerprints and remaining dependencies

SHA-256 at source-only observation time; B1's validation-test fingerprint is
provisional because B1 owns concurrent edits. No repository-source fingerprint
or held49 count is treated as acceptance evidence here.

| Source | SHA-256 |
| --- | --- |
| search/workflow.py | 60f20269de06694ed419f2f40267bff365ebed0e074845c7e653a723f781ebea |
| search/two_pass.py | 3557a007a1216f61e901e806928e3a6b0bbbbfdef7ccec442f33a252b1826a8f |
| search/receipts.py | 68c16335e9f9aa1e4afdf6b3e1915a5370beb278300eca3fdedad2bdce2983a5 |
| search/route_authorization.py | 5433ab318e4cee33811437e9a9d149cc14b1c05f36c23b52f47a885da065dcba |
| search/provider_execution.py | 614ad0c631bef4f98dba24b37ec10b96f552e15630b8f738abef7bca1eb6a43c |
| search/operation_handoff.py | de4bf6bc77db1669f2b4dbd340ead315289a1b1927abae447d51aee492c75009 |
| container | 775f3de48b9afe8a93aecef53af5d2ea9a811b6ac9e16eefcd91342e7f35ff4a |
| tests/fixtures/search_status_owned.py | e9c821aad07b269c885d60a8d8149b66bf1ea4076f861a62cad1d50c9df8a5c8 |
| tests/search/test_search_status_validation_transitions.py | e441d9c1bede5a6b0514b7afccbf8d76ad329968163b168c3cab77aece0e2bf7 |
| tests/search/test_search_status_workflow_shell.py | 4e544c6398002202223d1be4f5dba6e6ef0cfacbc03c772cf7b7c2356c33e4ce |
| tests/search/test_controlled_search_workflow_composition.py | 47f81e6a75650db0f9f1ae94bf5cf3893f53911f66f53af7b5dc6ed5487470f5 |
| tests/search/test_two_pass_search.py | 3e1c2fb572bd1caa27161921a85cea1be93e69f52023035169a9e7b93f05acf6 |
| tests/search/test_search_operation_engine_handoff.py | a285563c1a68a6eed35046bbd53eec4395706cebed76ee1c8ce9827343078b62 |
| tests/search/test_search_execution_authority.py | a905f2279cfb81340fd44464ac5d75c086ef2f24d49ece793cbe7b0ac1c2836b |

Unresolved: accepted B1 repository implementation/runtime evidence; B2 file and
runtime release; real identity/consent prerequisite fixture; exact shared
factory/evidence/clock/repository composition and explicit owner/fence migration;
new native B producer/read-shell fault cases; root's B/C sequencing decision;
C receipt codec/signing/issuance/store/bind/all-branch integration; and D durable
terminal/completion/cleanup plus full caller/static/gate evidence. No installed,
home, external provider, or production-readiness claim follows from this report.
