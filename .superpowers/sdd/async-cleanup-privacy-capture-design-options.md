# Async cleanup privacy capture: bounded source-only options

## Verdict and scope

Use the existing borrowed-capture **setup pattern** for any next caller-owned diagnostic. Do not transplant `SearchCaptureSeries`, and do not present a setup-only migration as positive cleanup acceptance. Neither existing helper is a drop-in complete fixture for these two active-search cancellation tests: the series owns a different session graph, while borrowed finalization deliberately rejects every search record/slot.

This is options analysis, not an implementation plan, approved terminal-source design, or runtime result. No Python/source changes, imports, tests, native work, Git, network, or privacy rerun were performed. ROOT's reported shared-budget diagnostic (`5a440e75`, early `search_subject_binding_required`) is attributed evidence, not a newly reproduced privacy result. Historical failures and receipt-completion acceptance remain separate.

## Source basis

Full SHA-256 values at inspection:

| Source | SHA-256 |
| --- | --- |
| `.superpowers/sdd/async-cleanup-next-diagnostic-inventory.md` | `ce307d122beb19ed39c380769d1f8a587c6180de3fa7a4474a2f09aa07e91018` |
| `tests/integration/privacy/test_global_reconciliation_runtime.py` | `d1a3d0d929899f74cf7795345691d2a092d5710140fcac786c49f3bf340584ff` |
| `tests/integration/privacy/test_transport_reconciliation.py` | `0cba2df3e203efef7b64fe083a40645a3262c2296a6850e6e76f68fbf1c6168b` |
| `tests/fixtures/search_subject_capture.py` | `ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759` |
| `tests/integration/privacy/global_reconciliation_support.py` | `2b794cf9c7ed446f5c8ad30f19b8e239e2510fdb2b0f6467717a55f07d9b0fcb` |

Supporting source inspected: composition `_status_graph` and `_RouteLifecycle`; handoff `_dependencies`; borrowed fixture's exact-root positive control and native-task observers; search workflow/handoff close paths. Paths below are relative to this worktree.

## What capture must preserve

Both selectors already open their real native session before constructing the search graph. The graph helper only binds the database process lease, factory, path and epoch; it does not configure a subject source. The manually built provider context is not a genuine captured subject.

`prepare_borrowed_search_subject_capture` at `tests/fixtures/search_subject_capture.py:1209` fits that ownership boundary. Its guards correlate the existing active admission, coordinator, tracker turn binding, privacy authority, clock, process binding, factory health, loop and thread. It neither reopens authority nor admits/retires a turn nor calls session lifecycle methods. It commits an encrypted adult profile in the caller household, performs actual scoped encrypted profile reads, configures the production subject source, and calls the real personalized context producer. The exact returned `capture.context` is required; a copied/manual context does not carry the same preparation identity.

The helper separately retains setup originals at their real allocation boundary. Its existing positive fixture control observes three setup originals (commit, rollback, rollback), full exits, unchanged session handlers and authority, and exact graph identity. That no-search control is a useful setup reference, not evidence for search cancellation. The caller must additionally retain actual search/route/read originals and owner/cleanup tasks; passing an empty list that never observes those allocations cannot certify custody. The initial legacy-index original also must remain accounted for, rather than disappearing behind successful setup.

## Bounded alternatives

### 1. Existing borrowed setup, explicitly incomplete cleanup acceptance — recommended diagnostic direction

Keep the native graph and both test bodies' real search/reconciliation paths. Use genuine capture on that already-open admission and pass its exact context into `facade.decide`. Preserve original allocation and task custody before native entry/task completion; observe real operations by forwarding, without replacing result authority. Capture and retain the actual handoff record/status as soon as they exist, including error paths.

This removes one missing setup precondition while leaving the meaningful cancellation behavior unchanged. However, `close_borrowed_search_subject_capture` at line 1387 refuses if **any** supplied record, retained record, or bridge slot exists. It does so even if a slot is retired. Passing `record=None`, clearing the slot, detaching the record, suppressing that refusal, or removing custody would not make active-search cleanup proven.

Accordingly this is suitable only for a separately classified diagnostic with retained failure/custody evidence, not silently inserting the helper into the acceptance selectors and expecting their teardown to pass. If a future diagnostic necessarily retains unresolved native ownership, isolate it with explicit child/custody evidence; process termination is containment, not normal successful cleanup. Do not rerun the privacy selectors merely to repeat the already-identified early capture failure.

### 2. Direct series transplant — reject for these callers

`SearchCaptureSeries.__init__` at line 619 constructs its own `SessionManager(TurnCoordinator(_Budget(), _Reachy(), ...))`. `open_turn` opens its own session. Supplying the existing tracker does not make its coordinator/session the native reconciliation boundary's coordinator/session; opening the same turn is not borrowing the existing admission. Replacing the native graph would cease to test the stated caller graph.

Its `finish_turn` also calls provider turn-end and `record.lease.finish_body()` before driving its own session finish/context-session end. Copying this completion path would substitute fixture-driven body release/finish for the cancellation behavior being measured. Series custody supports its own receipt/reuse experiments; it is not cancellation terminal authority.

### 3. Future borrowed-owner fixture informed by series bookkeeping — defer, not a current plan

The series' explicit current-turn state and retained setup/finish bookkeeping are useful structural references. A future positive borrowed-search fixture would still have to retain the caller's exact graph and verify actual search terminal proof plus actual manager/barrier/reconciliation/native results. It cannot inherit the series' graph construction or force-finish behavior, nor simply relax the borrowed finalizer's record refusal. Designing missing nonreceipt terminal authority is outside this exploration. No such extension is asserted approved or presently sufficient.

## Caller-specific contracts that must remain intact

### Global reconciliation runtime, selector at line 838

Use `runtime.native.sessions/coordinator/tracker/authority`, the existing active admission, `provider.clock`, `search_database`, and `graph['status']`; preserve their identities against the core factory and reconciliation boundary. The observed budget must continue wrapping `native.core.budget_guard`. This caller already uses genuine SQL route persistence and `SearchRouteTurnLifecycle` with the genuine revocation outbox.

The required positive sequence remains: actual `decide` produces the pending plan and reservation; the retained operation lease still covers it; authority closes; the real budget probe enters its drain without reservation SELECTs or completing; actual `facade.close_turn` completes; the budget probe then completes; tracker entries are empty and the forbidden provider remains unused. Setup-only evidence cannot replace any step. Context/session release must not occur early to make the drain pass. Existing `_cleanup_native` attempts all retained actions and preserves secondary errors, but neither its completion nor `NativeCase.aclose` authenticates search terminal status.

### Transport reconciliation, selector at line 622

Use `case.sessions/coordinator/tracker/authority`, the existing active admission, `case.core.clock`, `search_database`, and the same search status graph. Keep the real owner task tracked by `case.sessions.track_task`, the hold before delegated mode-policy execution, authority close, native scope, actual adapter call, exact effect-receipt validation, owner completion, empty tracker and inactive session assertions.

The imported `_dependencies` supplies recording-only `_RouteLifecycle`; its successful close merely records call order. It supplies no durable route removal/cleanup proof. Genuine subject capture does not upgrade that dependency. Transport therefore remains a real transport/session cancellation observation with an incomplete durable-search acceptance boundary. A future genuine lifecycle substitution would be a separate explicit test-dependency change, not an incidental capture migration or a license to invent terminal evidence.

Both callers use persistent context-session IDs. Borrowed setup installs no session-ended handler and owns no lifecycle: the actual caller must release the provider context at the correct real end and prove context-session completion/notification where required. `release_borrowed_search_subject_context` only clears producer preparation; it does not finish the operation lease or authenticate terminal cleanup.

## Safe next diagnostic boundary

The next useful question is whether genuine borrowed setup reaches the intended search boundary with the original native graph intact—not whether weakening cleanup can make the old selectors green. Retain the old positive contracts unchanged. Record the first post-capture failure and exact pending record, cause/status, originals, task results and sticky tracker state before teardown. Report that boundary independently from finalizer failures; preserve primary and secondary identity and all retained roots.

Current receipt-only acknowledgement/completion cannot be treated as a source for a pre-receipt cancellation cursor. If the next boundary requires nonreceipt terminal proof or transport's durable lifecycle dependency, stop that diagnostic classification there: no manually seeded cursor, borrowed receipt, synthetic audit witness, direct lease release, forced tracker retirement, or expect-error rewrite of a positive acceptance test. This analysis recommends no production change and makes no full-positive-cleanup claim.

## Self-review

Options preserve the two distinct route-lifecycle classifications, distinguish genuine capture from terminal cleanup, and preserve all caller-owned roots and positive assertions. No implementation steps or major policy decision are authorized by this document. Brainstorming informed the alternatives; systematic debugging informed the single-precondition diagnostic boundary.
