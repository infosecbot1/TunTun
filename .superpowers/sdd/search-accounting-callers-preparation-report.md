# Accounting caller migration — HELD source preparation

2026-09-23. Only this NEW report and
`.superpowers/sdd/search-accounting-callers-prepared.patch` were authored.
The patch is unapplied and HELD for root review/explicit writer transfer.
`tests/integration/search/test_search_accounting_verification.py` remains original
SHA-256 `ee9eb656824fce4967cc7ae01e0d9e11550e8194b4684f90d39826d5a2abd28e`.
No runtime/import/collection/Python/SQL execution/statics/formatting/children,
external/Git/process actions or edits to old sources were performed. All SQL in
the artifact is proposed test source, not executed evidence.

## Scope and controlling reads

Read complete target, the frozen downstream map
`.superpowers/sdd/search-receipt-downstream-callers-source-map.md`,
`.superpowers/sdd/search-accounting-callers-preparation-brief.md`,
`.superpowers/sdd/search-status-answer-path-implementation-brief.md`,
`.superpowers/sdd/search-status-receipt-retry-root-adjudication.md`,
`.superpowers/sdd/search-status-receipt-retry-signing-amendment.md`, and
`.superpowers/sdd/search-receipt-callers-root-handoff.md`.
Read TDD skill and testing-anti-patterns completely. Their distinction between
behavioral RED and broken setup/signatures controls this preparation; neither
RED nor GREEN is claimed. The using-superpowers skill explicitly exempts this
dispatched subagent from its conversation-start procedure.

Read the actual owner/reservation/route/validation/signing helpers and production
preparation, handoff and repository/source-verification seams used below. The
shared receipt module is writer-owned and its observed current mandatory
constructor is used, not an optional authority fallback. `_draft`, `_excerpt`
and `_settled_route` are unchanged by this preparation. This target stops calling
the unowned `_settled_route`; no other caller is migrated here.

## Proposed actual graph and lifetime

1. Keep the target's original provider-egress native scratch factory, August
   `route_clock`, price catalog and BudgetEvidenceService. Do not import owned
   modules' September fixtures. A local namespace exposes that exact factory;
   it neither wraps a transaction nor supplies authority.
2. `source_case` returns a creator and an explicit `.owned` async context manager.
   Each is invoked in the actual calling TEST TASK. `_owner` creates the genuine
   admission, tracker/body lease, bridge/facet, handoff, status repository, guard
   and SearchBudgetService. `_ready` establishes the repository's existing
   canonical reviewed synthetic policy and actual install/start/decision writes.
   This bounded fixture proves owned storage/finance, NOT speaker authentication,
   current probe provenance or a full route-policy decision.
3. Preserve original ceiling 2000/1000/1, provider/model, month, request reuse and
   denial inputs. `_prepare_reservation` and `_reserve` create/seal/commit/fully
   exit/ack the authentic reservation, including denied and route-less cases.
   The frozen downstream map's earlier claim that route-less setup needs no
   ownership migration is refined: installed generic web reserve is forbidden,
   so these cases also use real owned reserve, without adding a route or success.
4. For route-present allowed cases, retain the original `route_fixture` contract
   but bind its actual household/turn/session/reservation/pricing/time values.
   `_seal_route`, `_adapter`, `_persist` bind the actual same-owner route and
   source/index/current rows. Assert native committed/full-exit and cursor3.
   Genuine `publish_plan` then `answer` enters ANSWERING; `_attempt` commits,
   fully exits and acknowledges first-pass entry before consume.
5. Continue the original real consume/release/mark-sent/invocation/finish/settle
   code at precisely each requested stage. Successful signed usage remains
   11/7/1. Read the resulting real ledger's ID/charge; no guessed positive source.
6. Successful receipt requests remain inside that same live context. Actual
   `_validation_sources` reads settled/finished/succeeded/absent-receipt proof;
   actual `_attempt` establishes validation fence. Advance one second only before
   receipt preparation, preserving settlement time and August month. The real
   mandatory `_store` receives the same status/repository and observing native
   factory; `_prepare_receipt` seals actual bytes and authentic derived receipt
   ID, `_record` supplies exact owner keywords, `_outcome` checks committed/full
   exit, and `_assert_bound` checks canonical receipt plus both durable projections.
7. The usual creator returns read evidence only, never a naked store/owner/permit.
   The unsuccessful and zero-source tests explicitly use `.owned` for their live
   operations. Finalization closes observed actual originals and `_owner` releases
   body lifetime only. No D completion, current deletion, cleanup flag, successful
   `_NoResources`, `handoff.finish`, or permission for repeated same-household
   ownership is introduced. Request-reuse uses genuine different households.

Source anchors (full repo-relative paths):

- `tests/fixtures/search_status_owned.py:120`: actual owner; `:197` start/decision.
- `tests/integration/search/test_search_status_budget_writes.py:117,147,195`:
  ready/prepared reservation/owned reserve.
- `tests/integration/search/test_search_status_route_writes.py:256,268,285`:
  sealed route, actual adapter, persist.
- `tests/integration/search/test_search_status_validation_transitions.py:157,308`:
  transaction/ack assertions and actual source IDs; `:106` genuine ANSWERING recipe.
- `tests/integration/search/test_search_status_receipt_signing.py:129,163,173,191`:
  sealed input, record owner keywords, actual outcome, canonical bound receipt.
- `apps/core/src/tuntun_core/services/search/receipts.py:959`: preparation reads
  genuine source proof before result shape/validation-source comparison.
- `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py:1642`:
  successful settlement required for validation; first-pass does not falsely
  demand success from failed/cancelled/ambiguous diagnostic chains.

## Exact preserved family/parameter/assertion map

All names below have `test_` prefix and live in
`tests/integration/search/test_search_accounting_verification.py`. No parameter
list is edited by the patch. All original verification bodies remain except the
explicit setup changes described here; existing assertions are not removed.

| Family | Cases and retained evidence |
| --- | --- |
| real_success_reopens_in_caller_uow_without_writes | False/True. Real settled source; True records before owner exit. Retain exact immutable accounting/receipt types and field list, UUID/time constraints, ledger ID/charge, settled/succeeded, absent receipt, decision/time and finance before/after equality. Add full source/status snapshot equality. |
| real_state_chains_stay_read_only | All 16 original stage/outcome tuples: four pre-finish stages, four finished outcomes, three unsuccessful settlements, two releases, three denials. Preserve exact phase/state/call outcome, conservative full reservation charge, ledger/time absence, denied signed-pricing quarantine and no-write equality. |
| genuine_route_less_states | not_claimed/released_zero. Genuine owned reserve/release without route, claim or receipt; retain no-call assertion. |
| receipt_stays_success_only | failed/cancelled/ambiguous. Same genuine unsuccessful settlement. Real accounting supplies actual call/ledger IDs; real preparation rejects accounting_unavailable before any validation or receipt permit. Preserve PermissionError intent and subsequent exact source-verifier error; add exact exception class, rollback/full-exit, unchanged cursor and source/status snapshots. No valid permit is fabricated to reach record. |
| corrupt_genuine_success_is_closed_and_does_not_write | All 32 original table/column/value cases unchanged. TEMP shadow corruption, closed reason and unchanged full snapshot retained. |
| extra_wrong_attempt_call_or_ledger_is_not_filtered_away | provider_calls/cost_ledger. Keep genuine-source duplicate wrong-attempt insertion, rejection and unchanged snapshot. |
| canonical_full_route_and_turn_binding | household/turn/route/route_json/turn_json/route_missing/turn_missing. Preserve full-route and source-binding failures plus no writes. |
| receipt_reopening_checks_all_retained_bindings | All 12 original fields. First create authentic acknowledged receipt, then retain exact malformed IDs/provider/review/cost/decision/count/time mutations and no-write rejection. |
| historical_success_ignores_current_policy_month_and_expiry | Real receipt is committed/acknowledged before +120days and policy deletion. Retain historical receipt-ID equality and unchanged snapshot; no new authority preparation after time travel. |
| no_accepted_sources_receipt_is_verified | Preserve the original draft replacement: empty excerpts/citations and explicit no_accepted_public_sources. Real validation/sealed record inside owner; retain subsequent receipt-ID and outcome assertions. |
| unsupported_multipass_receipt_is_explicit | Real controlled receipt first; same experimental mode, pass2 and appended route/reservation/settlement IDs; exact unsupported_source_contract rejection retained. |
| evidence_values_reject_non_exact_primitives | All nine original zero/nonexact UUID/time arguments and verifier rejection retained. |
| source_error_reason_is_closed | Pure ValueError assertion untouched. |
| another_attempt_for_same_request_is_not_this_reservations_call | Two real separate owners/households/turns preserve shared request ID but separate attempts/reservations/calls. Same first-call selection assertion; no slot deletion or D claim. |
| normal_pricing_missing_reserved_field_stays_quarantined | Remove reserved field from genuine signed row; original BudgetEvidenceQuarantined remains. |
| other_state_contradictions_are_closed | All 12 original stage/outcome/table/column/value tuples, TEMP corruptions, verifier errors and unchanged snapshots remain. |
| denied_quote_recomputes_signed_amount_and_bounds | 0/-1/1000000000001/True/57001 unchanged. Genuine hard-limit denial and real evidence re-signing of changed quote remain; all rejected, no-write equality preserved. |
| recorded_hard_cap_flag_is_not_recomputed | Genuine settlement then TEMP hard_cap_exceeded=1; retain accepted historical settled proof and unchanged snapshot. |

`_snapshot` keeps budget_reservations, provider_calls, cost_ledger,
runtime_settings and idempotency_receipts, adding search_status_coverage,
search_status_household, search_status_current, search_status_route_index.
No original finance/runtime/idempotency evidence is replaced. August avoids
turning literal corrupt month `2026-09` into valid data. Canonical/malformed/future
timestamps remain unchanged, including microseconds. All TEMP corruption stays
negative-only and all original caller rollback calls remain.

## Assumptions, prerequisites and intended verification

The reviewed mandatory receipt helper patch must remain applied/released by its
owner; no source fallback is supplied. Shared private helper signatures are the
observed source interfaces listed below; no helper edits are requested. No new
production authority prerequisite was identified for this bounded module.
Actual patch application, collection, behavioral failures, runtime success,
format/type checks and complete B2+C/D/second-pass acceptance remain UNFULFILLED.
Unexpected constructor/helper failures must be reported as setup defects, not
behavioral RED. Root reviews source; writer alone applies and corrects preparation
defects after explicit transfer, without widening scope or dropping parameters.

Intended exact sole-writer command after release:

`.venv/bin/pytest -q tests/integration/search/test_search_accounting_verification.py --tb=short`

All 18 named families above are intended, not a selected green subset. No other
module, lifecycle/profile-deletion/no-resurrection contract, durable D cleanup,
second-pass speaker/probe/redaction policy or final product acceptance is covered.

## Source observations and freeze

SHA-256 observed after drafting (other owners may legitimately change their files):

- Prepared unapplied patch: `6fb21515fdb9997fd1f3af7f6d6803386d6c23a9ca6825b176ab303f08dce622`.
- Accounting original: `ee9eb656824fce4967cc7ae01e0d9e11550e8194b4684f90d39826d5a2abd28e`.
- Preparation brief: `34be277102c1de70b805c03e58a1dfea17ff71de3ab9b64cc72e5bc389e3d8ab`.
- Frozen downstream map: `088ae9572886cdfd82ff8cfa13b564c9896aeb4947601100b43b5f15db0df14f`.
- `tests/fixtures/search_status_owned.py`: `e9c821aad07b269c885d60a8d8149b66bf1ea4076f861a62cad1d50c9df8a5c8`.
- `tests/integration/search/test_search_status_budget_writes.py`: `fa9b2117eff273c825d673c15dc2e1c6db8819febf1cd63dbcfba514132cbd85`.
- `tests/integration/search/test_search_status_route_writes.py`: `1fd24ae9b1644873820be530d7daeb1bcf0b3bf01859b15ad2c4b5ae7cad5f6f`.
- `tests/integration/search/test_search_status_validation_transitions.py`: `7409c1acd796cb01fe9ab64826348ef275d8f5b6f954f8075ff7067962dcd503`.
- `tests/integration/search/test_search_status_receipt_signing.py`: `ab421f28a09176ea74dc05255a3139f87ac2ed202c55e8e7ea15df160176c584`.
- `tests/integration/search/test_search_receipts.py` (writer-owned observed mandatory API): `efa31f780dcec0c67c3545f3724a2c9b65fc0e03849ba84d983f0b703ed4bc04`.

Full patch/report readback and final original-file hash are required before
handback. Upon that handback both new artifacts are frozen: no further edits
without a fresh parent assignment. Report hash is provided separately to avoid
a self-referential hash. This is source preparation, not execution evidence.
