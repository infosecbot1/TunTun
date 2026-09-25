# Controlled-search revocation — current genuine composition frontier

Source-only follow-up requested by ROOT after the independent review. No Python/import/runtime/native/Git/network or production mutation occurred. This identifies source-supported existing primitives, not a newly executed working sequence.

## Conclusion

**This is a separate bounded status-authority/lifetime design step, not a small call-site migration within the presently exposed `identity_base`.** Existing tests demonstrate the shape of real owned reserve → issue → consume → mark-sent composition, but their owner is not the accepted lockout owner. No inspected current test combines that complete owned prefix with this exact subject cascade/periodic settlement oracle under `identity_base`.

Do not copy their database fixture, create a process lease in the test body, import their cleanup routine as a closer, or supply stub process/subject authority. The current search proposal remains unapplied/blocked. This does not block the disjoint biometric/facade/authentication cases.

## Exact reusable real sequence

The nearest source is `tests/fixtures/search_status_owned.py` (`_owner`, `start_deciding`), `tests/integration/search/test_search_status_route_writes.py` (`_reserved_route`, `_seal`, `_adapter`, `_persist`), and `tests/integration/search/test_search_status_validation_transitions.py` (`_route`, `_advance_accounting`). These perform:

1. Bind `_SearchStatusBridge` to `_SearchProcessBinding` carrying the **exact held `CoreProcessLease`, exact existing `AsyncUnitOfWorkFactory`, database path and process epoch**. Configure the real subject-source provider and acquire its session/turn capture. `_OperationHandoff.begin` supplies a real record belonging to the current task.
2. Run `SqlSearchStatusRepository.install_legacy_index_in_uow` in a committed original before a new operation. It validates source/accounting/index relationships and creates the legitimate coverage result; no manual coverage row is used.
3. Obtain `handoff.status_start(record)`, bind its original, call `repository.start_in_uow`, commit and acknowledge only the exited real outcome. Obtain and commit a `decision_entered` transition, yielding revision 1/`deciding`.
4. Prepare the original full `BudgetReservationRequest` with the actual existing guard, obtain `handoff.status_reservation` from the sealed prepared bytes, and use `guard._reserve_search(..., handoff, record, ownership, status, status_repository)`; alternatively `SearchBudgetService.reserve_one_call` performs that exact preparation/permit step. The original 2,000/1,000/one-call ceilings and all request IDs can be retained. Successful real commit/ack yields revision 2/`reserved` and the returned authentic pricing/reservation amount.
5. Construct the route with those genuine returned values and obtain `handoff.status_route(record, ..., route_input=canonical_bytes(route))`. `_SqlSearchRoutePersistence.persist_issued` binds the actual original, invokes the real five-argument status-aware repository write, commits/exits and acknowledges it; the source and route index are committed together. This is an independent transaction, not merged with consumption.
6. The existing validation `_route` helper publishes the actual plan and opens **another** original for `consume_for_adapter_in_uow`; it asserts equality and commits. `_advance_accounting(..., stage="marked_sent")` then calls actual `guard.mark_sent` and returns without simulated provider completion.
7. The selected revocation test can then retain its actual two parked tasks, registered canceller, cascade commit, no-early-cancellation checks, explicit periodic drain and all original provider/reservation/cost assertions. This final combined step has not been established by the inspected existing status tests or by this source inventory.

The low-level positive operations in steps 2–6 use real implementations, not mocks. Their current fixture also explicitly labels upstream identity/persona and unrelated teardown ports as synthetic. That is not permission to claim authenticated subject issuance, successful resource cleanup, or transplant those ports into the accepted owner unreviewed.

## Why the existing accepted view is insufficient

- `lockout_case[identity_base]` exposes its exact factory, clock, keys, full identity container, budget guard, release layout and closed-enrollment authority. It does **not** expose/acquire a `CoreProcessLease` or process epoch; no such roots appear in `owner_lockout_support.py` or its custody helper. `_SearchProcessBinding` requires the exact registered live lease at `<database parent>/core-process.lock`, checks `require_held`, and later checks native database path plus original/factory/executor/transaction-lock identity. A `ClosedEnrollmentAuthority` is not this capability.
- The current `search_status_owned._owner` requires that held lease on its input database. Its normal database fixture explicitly acquires it, retains it through native shutdown, and releases it only after that shutdown. Reusing this fixture or acquiring a lease in an individual test adds a lifetime outside the current accepted resource owner; it is not a harmless value wrapper around `case.factory`.
- Its real subject capture also owns a session/admission/tracker/body lifecycle and retains setup/finish-task errors in the database custody. `search_subject_capture` requires additional cleanup task/error collections and real session completion before the database closes. The accepted fixture does not currently own or settle those roots. `_NoResources` explicitly raises if asked to prove resource cleanup; it cannot be converted into a positive cleanup stub.
- Exact fixed target identity needs explicit design. The original search test does not insert an active target subject before route issue; it first inserts the generation-2 revoked subject at cascade time. Real subject capture verifies an active stored subject and the bound route subject/generation. The original helper's literal `b"subject-revocation-test-label"` is not the decryptable label expected by the existing capture helper. A genuine setup must seed/verify the same fixed active adult and then perform a real update to its revoked state instead of a duplicate insert, while preserving all original final behavior. That is a justified semantic setup change to review, not an unchanged copied original.
- The accepted guard's genuine evidence instance must also be the status repository's evidence verifier. The existing search fixture constructs its own guard and synthetic provider-review inputs; that construction should not silently replace `case.budget_guard` or its real provider-call reconciliation wiring.

## Smallest coherent next design scope

Retain one accepted engine/factory. Separately design an explicit optional search-owned view **inside the existing fixture owner**, covering actual process-lease acquisition before search authority, exact database/factory/epoch binding, setup and finish-task retention, session/body settlement, and release only after the existing final native close. Preserve the common finally's primary-error/quarantine behavior. No factory reopen, second engine, owner transfer or late test-local closer is needed or justified, but process-lease/session custody must be deliberately incorporated and reviewed.

On that reviewed view, compose the real bridge/repository/session subject source with `case.budget_guard` and real evidence; use the original fixed IDs and reviewed active→revoked setup; keep issue/consume separate and all cancellation/settlement assertions. This is the nearest source-supported path. A complete patch and ROOT-only bounded RED/GREEN remain future work; this note grants no runtime expansion.

## Follow-up inspected pins

- `_SearchProcessBinding`: `9c77b3c0fe14b215938b961cb697c24abfe4382f90470a9b42373439b33717e4`.
- Existing search owner helper: `74b69ddbc6b3b80ee4f47f31934aed37d1852e9ef56283c91d671eee640d17d0`.
- Existing subject capture: `ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759`.
- Existing validation transitions module: `8799cde01130cc6d3f729f0aead64fd9f76877536d8573a77418c1df2a3c8fff`.
- Guard and accepted fixture pins are recorded in `revocation-search-review.md`.
