# Receipt completion — exact fixture and constructor planning inputs

2026-09-23. Source-only input, not a complete implementation plan or edit release.
Two preparers returned these maps while root independently verified freeze1.
Root read relevant constructor/source anchors c74f23/37a62c/6356a5/971b95,
inherited calls d01ba8, indirect graph matrix081caa and workflow protocol680f6f.
The reviewed design and root adjudication remain controlling.

## Required dependency wiring

`_OperationHandoff.__init__` adds required keyword-only `uow_factory` and
`status_repository`, retained as `_uow_factory` and `_status_repository`.
Declare `_HandoffStatusOriginalUoW`, `_HandoffStatusUoWFactory` and
`_HandoffStatusWriter` locally; do not import the workflow or concrete SQL
adapter. Preserve native original entry/exit/aclose and outcome protocols.
Construction must not invoke the supplied factory or clock.

The handoff writer protocol consumes only `transition_in_uow` for
`event: Literal['close_requested']` and `mark_cleanup_complete_in_uow`, with
the accepted exact key/revision/permit signatures. The real repository accepts
the broader existing event union, so this narrow consumer needs no adapter
type-alias import or new shared public contract. Add the completion method to
the existing workflow writer protocol; its current event union stays unchanged.

Six literal handoff constructions, four inherited calls and one indirect table
entry all need intentional migration:

- `apps/core/src/tuntun_core/services/search/workflow.py:896`: pass the existing
  constructor locals, not newly constructed dependencies.
- `tests/fixtures/search_status_owned.py:130`: move handoff below the existing
  repository, `originals` list and observing `original_factory`; pass that exact
  factory also used by BudgetGuard. Keep `begin` inside the test task.
- `tests/unit/search/test_status_writes.py:45,230`: explicit synchronous
  fail-if-called factory and test-only writer. Preserve the BrokenClock failure
  during begin and real lease-unwind assertions.
- `tests/integration/search/test_search_status_mutations.py:122`: construct
  its real repository first and pass it with an explicit fail-if-called receipt
  factory. Its existing actual mutation originals still come from test callers;
  no need to change all28 owner calls to supply an unused database.
- `tests/integration/search/test_search_status_bridge_transactions.py:97`:
  keep source-less `_owner` with fail-if-called dependencies; use the distinct
  real dependency arrangement below for receipt prerequisites.
- In that bridge module, `_ScriptedCleanup` calls1091/1324/1415/1644 forward
  the exact base handoff factory/repository. The middle two use real receipt
  dependencies; the others are probe-only.
- `tests/integration/search/test_search_status_graph.py:508–518`: the indirect
  constructor table receives existing factory/repository. Add missing-argument
  parameters for both to the matrix441ff and exact handoff dependency identity
  assertions to `_assert_composed_graph:151`. Preserve missing-status assertions.

Fail-if-called dependencies raise AssertionError; they never return a revision,
original, candidate or cleanup result. They are isolated test dependencies, not
an optional production path. Positive integration always uses actual originals,
the authentic repository and the same bridge. No structural workflow repository
double was found: all current workflow callers supply the real repository.

## Genuine bridge prerequisites without changing probe meaning

Current `_receipt_cursor:199` builds repository and observing factory after the
handoff exists. Move those dependencies before construction via a passive
`_ReceiptDependencies` value holding `original_factory`, `repository`, `evidence`
and `originals`, and a `_receipt_owner(database)` helper returning the existing
handoff/bridge/admission plus that value. Do not begin a body in this helper.

Order: clock -> bridge/facet -> genuine budget evidence -> repository -> native
observing factory/list -> tracker/admission -> handoff with exact dependencies.
Make the dependency bundle a required keyword-only input to `_receipt_cursor`.
Reuse it for guard/service/passive shared `_Owner`; do not build another graph.
Keep the signing-helper imports local to avoid the WAIT_SECONDS import cycle.
Across turnover iterations, drain only originals created by that invocation.

Six test functions/eight existing cases need real setup: finish/ack replacement
471, dead weak owner1247, real finish failure1288, late causes1317, missing
scope/generation1408, and bounded turnover1454. The weak-owner test must still
call begin and produce its receipt inside its actual child finishing task.
Do not change `_ScriptedCleanup`, `_apply_candidate` or later probe assertions
into production cleanup evidence. Preserve unchanged SQL source snapshots.

## Genuine completion test construction

Use `answer_fixture(database, clock, catalog, evidence, *, invoke, orchestrators)`
in `tests/fixtures/search_answer_path.py:197` and real `_ReceiptFactory` from
`tests/integration/search/test_search_status_answer_path.py:81`.
Branches answer/no_sources cover both receipt outcomes; bad_citation remains
the third original actual branch. Current answer-path lines270–274 deliberately
assert pending finish; replace only that now-obsolete staging assertion with
genuine completed SQL/retired-owner proof when the repair exists. Keep its
original receipt binding/signing/decision assertions.

For live close, use the actual route lifecycle on BOTH workflow and handoff;
the default fixture `_NoResources` intentionally rejects cleanup. The actual
graph helper at test_search_operation_handoff.py:32–60 already supplies it and
dynamic admission resolvers. Original ordinary-close receipt tests458–548 are
the real two-outcome RED baseline, not disposable scaffolding.

Same-household A-to-B must retain the entire graph and use actual tracker
seal/drain/retire/admit plus a real privacy permit. Update fixture admission AND
both workflow/handoff resolvers; the fixture initially captures its old admission.
The bridge `_admit_replacement` changes household and cannot prove this case.
The two-pass `_admit_next_owned_turn_after_finish:297` uses the right household/
session but currently discards synchronous finish's completion permit; it must
await the genuine completion producer before retaining its retirement assertion.

Native state reads can use persistence `_select(database, f.repository, household)`
at515, not `_repository`, which builds a different bridge. Read cleanup_complete
directly as a current primitive; there is no index cleanup column. Never use the
0022 predecessor fixture for installed-schema completion. Expected genuine
uninterleaved revisions are receipt6 -> completion7 or receipt6 -> close7 ->
completion8, with receipt/accounting bytes preserved through B.

For fault matrices target the exact actual close/completion permit and bound
original, not a global patch that accidentally fails an earlier source write:
answer-shells531–568 worker delivery/rollback;571–610 real commit lost delivery;
613–657 unknown/incomplete exit;676–705 both CAS failures;708–763 actual owner
cancellation;766–835 exit/recovery primary;838–868 acknowledgement secondary.
Use real `_worker_loop_action` from budget-shell66 to request a new actual cause
before/after the selected native claim. Scripted candidate replacement in the
bridge generation tests is a specification reference only, never this proof.

The two original ordinary-receipt close failures are direct repair targets.
Same-household completion unlocks the original next-turn citation tests, but a
subsequent cancelled B without a receipt still has its own Gate B obligation.
Engine/handoff tests named receipt pause BEFORE the actual receipt writer; do
not relabel their pending source as completed just because of the stage name.

## Source identities outside freeze1

The constructor preparer observed these extra files; recheck before edit:

```text
e9c821aad07b269c885d60a8d8149b66bf1ea4076f861a62cad1d50c9df8a5c8 tests/fixtures/search_status_owned.py
0c57d56c376fb1ea9f6b219f625cb3f234788558e3a0b88ae9f0d343220d875d tests/integration/search/test_search_status_mutations.py
ffcd6c52dc119231b439cc1eefd3c74d861758791ed4c8ddd13ed5fb03174f7a tests/integration/search/test_search_status_graph.py
```

Other affected identities are in the unchanged final answer-path manifest.
Preparers authored earlier receipt/bridge migration work; these are disclosed
construction maps, not independent acceptance of their old or future patches.
