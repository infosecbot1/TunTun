# Budget cancellation capture — bounded design options

2026-09-24. Design exploration only, not an implementation plan or release.
ROOT selects the bounded direction under its existing minor-change authority.
This document does not add a terminal/audit producer, select audit lineage policy,
clear a hold, seed authority, modify a fixture, or claim successful cancellation.
Only this Markdown artifact was written; no code/runtime/import/test/Git/network
or installed-state work was performed.

## Confirmed starting point

ROOT's fresh queued-before-claim diagnostic (session39748, terminal89689f) ended
exit1 with one failure, one warning, 1.12s. The earliest owner error was
`search_subject_binding_required` before `budget.entered`; only `authority.prepare`
was observed. Raw evidence identity is
`5a440e7571ad9d4ef320b5ef131ad2446bc95d60c8e744fedfa6cb6e6dd3cbe2`
for `async-cleanup-next-diagnostic-terminal.json`. This is ROOT's runtime evidence,
not a run by this design worker. Repeating the other four old failures is not
necessary to confirm this shared earlier boundary.

The scope here is exactly the three tests in
`tests/integration/search/test_search_operation_budget_drain.py`:

- `test_actual_wrapper_joins_search_reserve_worker_before_reconciliation`
- `test_unregistered_search_drain_covers_late_reserve_commit`
- `test_unregistered_search_drain_covers_queued_reserve_before_claim`

Their original session/coordinator/tracker relationships, observed budget wrapper,
real guard, real route lifecycle, forbidden provider, native original gates and
positive cancellation/drain assertions are the objects under test. Capture support
must borrow them, not replace them with another session or a no-op budget graph.

## Source constraints that decide the design

### 1. Borrowing requires a real common privacy root

`search_harness` currently constructs `PrivacyOperationTracker(None)` and a
`TurnCoordinator` without privacy authority. `_require_borrowed_roots` at
`search_subject_capture.py:1038–1089` instead requires the exact real
`PrivacyAuthorityStore` to be shared by coordinator and tracker, with the same
process epoch as bridge/database and a held exact process lease/factory/path.

Therefore the existing helper cannot attach unchanged. A candidate fixture design
must supply a real shared privacy store at the original harness construction,
before its existing sessions open; keep those same constructed tracker/coordinator/
sessions thereafter. Never rewrite their private authority attributes after
admission or create a second set of owners for capture. The borrowed record-free
fixture's `_native_roots` is a reference for same-epoch privacy construction/opening,
not a replacement harness: its budget and reachy are different from these tests.

This is a fixture construction delta requiring ROOT selection. It is not permission
to reopen a closed production authority during teardown. Existing real session
open must establish its current privacy permit through its normal coordinator path.

### 2. Genuine subject capture is not full search authority

`prepare_borrowed_search_subject_capture` at `:1209–1293` borrows the exact active
admission, creates an encrypted synthetic test profile through real repository
operations, uses `_ProductionSearchTurnAuthorityProvider.prepare_subject` with
real scoped SQL reads, and binds an exact `ProviderTurnContext` through
`PersonalizedTurnContextProvider`. The helper does not seed a status binding or
permit; actual start writes that binding later. Existing helper qualification
observes three distinct setup originals, separate from caller operation originals.

Reusing that supported synthetic upstream identity/profile setup is different
from inserting a fabricated subject-binding row, `_subject_preparation`, witness,
start permit or receipt. None of the latter is acceptable.

But the helper's source uses `_UnusedSourceConsent`, whose `require` explicitly
raises `capture-only fixture cannot authorize cloud reasoning`. Setting
`facade._authority_provider = capture.source` alone cannot reach the budget gate:
production `prepare` also needs a genuine current cloud-reasoning consent receipt
and real privacy generation/receipt (`container.py:2280–2354,2402–2425`).

### 3. Existing composition authority and context cannot be kept verbatim

`composition._AuthorityProvider.prepare` asserts equality to the old constant
context and returns constant subject ID, subject-generation3, privacy-generation5
and fixed authority receipt IDs. Borrowed capture produces its own exact context,
random genuine stored adult ID and subject-generation1. Current workflow validates
subject identity/class/generation against that capture before begin
(`workflow.py:952–990`). The old provider would fail its own context assertion or
`search_authority_subject_mismatch`; copying fields from capture into its fabricated
result would merely hide the authority gap.

`composition._IntentBuilder` independently asserts the old context. The wrapper
test's `_Context.prepare` also returns the old context. Both direct tests explicitly
pass `composition._provider_context()`. All three must consume the exact captured
context; an equal copy is insufficient for the bridge's context identity check.
Use the actual `ProviderContextSearchIntentBuilder` for a production-derived
intent, or a narrowly scoped observer that forwards it without rewriting authority.
Do not relax production identity checks or change global composition fixtures.

### 4. Current borrowed close cannot accept any started search

`close_borrowed_search_subject_capture` at `:1387–1395` refuses if its passed record,
stored record or bridge slot is non-None, before its other custody checks. Every
successful start in these tests creates such a slot. Even a subsequently retired
slot remains non-None. `release_borrowed_search_subject_context` only invokes the
real producer's turn-end hook; it is not terminal record proof.

Passing `record=None`, not assigning `capture.record`, detaching `_slot`, calling
the close helper before record creation or manually removing the custody root is
not a lawful success path. Retain the real record as soon as it exists. Positive
cleanup cannot be declared by this helper until an independently designed and
qualified record-aware custody contract exists. The present record-free fixture
tests intentionally prove only record-free cleanup.

## Options and recommendation

| Option | What it preserves or proves | Limitation / tradeoff |
| --- | --- | --- |
| A. Borrowed capture in a bounded held-child diagnostic | Reuse genuine subject capture on the caller's original constructed session graph, reach the next real gate, keep all originals/tasks/record/SQL roots through child termination when custody is unresolved. Existing positive tests remain unchanged. | Requires the common privacy root and genuine authority dependencies first. It can diagnose the inherited nonreceipt terminal boundary, not qualify positive cancellation. Record-aware borrowed close is intentionally expected to refuse; normal child exit with held roots is diagnostic evidence only. |
| B. Borrowed setup plus a genuine caller-owned test wrapper | Target design for migrating the exact three tests: capture wraps their original sessions/coordinator/tracker/budget and supplies exact context/full authority, leaving their cancellation/drain mechanisms and assertions intact. | Requires record-aware custody qualification and a legitimate nonreceipt terminal contract before GREEN is possible. It is not a drop-in use of the current close API. More test-support work than A, but correctly preserves the integration under test. |
| C. Adopt `SearchCaptureSeries` or the full answer fixture wholesale | Reuses established receipt fixture machinery. | Reject for this slice: `SearchCaptureSeries` constructs another SessionManager/TurnCoordinator with fixture budget/reachy; full answer setup replaces the observed budget/provider graph and exercises receipt production. This would no longer test the original cancellation/drain relationships. |

Recommended staged direction: **A for the next diagnostic, B as the eventual
positive migration**, if ROOT selects the prerequisite authority work. Do not
implement both in one speculative step. Keep the three original positive tests
and their known diagnostic result intact while isolating the next boundary in a
held child. A must not become an xfail/denial replacement for B.

If ROOT wants only positive-test migration now, the correct outcome is a bounded
design hold on B's missing custody/terminal proof, not pretending the current
borrowed helper accepts records. This is an engineering dependency, not a new major
policy question to send to the user.

## Required dependencies for either viable setup

1. **Construction/root identity:** the existing harness creates one genuine
   `PrivacyAuthorityStore(database.process_epoch)` and supplies it to its original
   tracker/coordinator. Same guard, `_ObservedBudget`, clock, shared factory,
   process binding and route lifecycle remain. Capture asserts identity and active
   admission; it does not open/cancel/finish sessions on the caller's behalf.
2. **Authority rather than patched constants:** a current genuine cloud-reasoning
   consent source for the captured adult, paired with the production search
   authority provider. Existing offline identity/consent machinery in
   `tests/fixtures/search_answer_path.py:_grant` demonstrates actual authenticated
   grant and `_SearchConsentRepository` reads. Production wiring supplies
   `identity_services.consent_evidence`. Reuse must be scoped to these test roots;
   no installed authentication, fixed grant IDs or direct authority-row seeding.
   The current borrowed helper has no consent-port parameter: a narrow helper
   extension or separately constructed capture/authority wrapper is an explicit
   dependency, not an already available API.
3. **Native setup ordering:** any identity facade/container registration must
   precede the harness's first factory entry; the current harness already enters
   the factory to install its legacy index. Identity/profile/consent setup originals
   must be separately retained and fully released before the reservation gate.
   Do not contaminate the reservation-specific factory observer or invent its
   expected original count. Exact facade/consent setup is for a later reviewed plan.
4. **Exact context delivery:** direct tests pass the captured context object. The
   actual-wrapper test needs a caller-owned context adapter that prepares capture
   using the actual transcript or returns the already prepared exact context under
   a checked single-use turn/transcript contract. The current borrowed prepare uses
   `Synthetic fixture query`, so silently returning that context for unrelated
   public audio transcription would be wrong. Choose a transcript-aware capture
   input or an explicitly matching synthetic wrapper transcript; do not regenerate
   an equal-looking context. This seam needs a separate bounded design check.
5. **Intent/consent alignment:** replace only this harness's hard-coded intent
   adapter with genuine context-derived intent. Its WebModePolicy currently uses
   `ConsentRepo`, returning synthetic WEB_SEARCH receipt ID/generation3; a fully
   genuine authority setup should use current WEB_SEARCH consent for the captured
   adult too. Preserve `_ObservedBudget` and its guard; no new provider invocation
   is authorized, and the forbidden provider assertions must stay.
6. **Task/original custody:** observe and retain the existing body, caller
   cancellation, manager, barrier, reconciliation and auxiliary tasks at the
   supported borrowed seams without introducing tracked wrappers that conceal the
   two unregistered-owner cases. The original reservation factory gate must remain
   selected by the same real task. UNKNOWN/incomplete originals remain held.

## Outstanding safety gates, not implementation permissions

- Before reserve: exact live subject/process/native target, profile/current
  generation, consent and privacy evidence; start must reach the existing event
  for the intended reason, not a fake authority adapter.
- During reserve: actual wrapper/tracked join versus unregistered drain remains
  distinct. Held-commit branches require genuine worker/full-exit sequencing;
  queued-before-claim still requires zero reservation originals and exact sealed
  rejection, not an invented rollback.
- After cancellation: genuine resource quiescence, authentic nonreceipt terminal
  status source, no pending original/attempt, real one-shot finish and any lawful
  retirement are separate obligations. Receipt-only completion does not fulfill
  them. No new terminal/audit producer is proposed here.
- Custody: no borrowed-close success with an active/retained record or unexplained
  slot. No clearing tracker faults, database cleanup errors or custody registries;
  no manually marking sessions/contexts ended. For A retain actual roots through
  bounded normal child exit; timeout/kill is failure. For B require real caller
  cancellation/session closure and context-end notifications plus a separately
  reviewed record-aware close oracle before releasing capture.
- Preserve positive tests: exact no-early-scan ordering, settled financial state,
  zero prohibited production, true idle session/coordinator and idempotent final
  reconciliation remain. Reaching a safety refusal is useful diagnosis, not GREEN.

## Exact source identities reviewed

```text
ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759  tests/fixtures/search_subject_capture.py
2c8d05fdad128bd9452d41aa4bd9f0a27335a75404f3c3b15f7e48b0d9f05f42  tests/integration/search/test_search_borrowed_subject_capture_fixture.py
eed8a83602e0ce9a27aecbb77e7f59c83457f5112b75095d2a1e279d7bbbf447  tests/fixtures/search_borrowed_capture_fault_probe.py
70a193c6c3a78bebebc74e8f79d3666f33f97ab13a634693e36087cc12d4439d  apps/core/src/tuntun_core/bootstrap/container.py
28668eec4c7585288097fa3fdb8a1a90edc0f868bac956f04d9848c715b6b754  tests/fixtures/search_answer_path.py
2db443f7749fe5f167db7e0600b836fb9c272b754b8cc6175b0213d788e88143  tests/integration/search/test_search_operation_budget_drain.py
f3409f5bea22d59c92db95d6d5ecbda09d70375d05cb1017bfea15357b8c5551  tests/integration/search/test_controlled_search_workflow_composition.py
```

Design self-check: no second session graph, no synthetic authority promotion, no
positive-contract weakening, no record-free-close misrepresentation and no silent
new terminal producer. ROOT selection is required before an exact implementation
plan or further diagnostic code is prepared.
