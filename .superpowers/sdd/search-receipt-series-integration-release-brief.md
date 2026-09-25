# Remaining receipt-series integration: release brief

SOURCE-ONLY preparation, not activation authority or new runtime evidence. ROOT
reports the independent series normal/ordering/fault 15 accepted. Do not repeat
that implementation or reopen the standalone capture helper. The authentic
weak-finish-permit gate still requires genuine receipt sources. The six custody
helper files below are **not released for editing yet**: ROOT's shell repair
overlaps validation. Reconcile that completed repair before any subsequent edit.

Use sections 2–4 of `search-capture-series-implementation-proposal.md`, with
`search-capture-series-custody-correction.md` taking precedence for allocation
plumbing and qualification order. Do not substitute an easiest-case-only repair.

## Current boundary and minimal implementation scope

Current `test_search_status_bridge_transactions.py` still has the synchronous
four-value `_receipt_owner` (line 158), manual tracker admission, four-field
dependencies, and a nine-argument `_Owner` construction (line 332). The proposed
async owner, captured tenth `subject`, retained verification read, authenticated
sidecar snapshot, and genuine replacement lifecycle are not present. These are
source observations, not a fresh failure claim.

The receipt owner/helper migration and **all six caller bodies must land as one
coherent integration**. Changing `_receipt_owner` to an async context manager
while leaving tuple-unpacking callers, or making `_receipt_sources` require
`dependencies` while leaving old calls, creates invalid contracts before the
intended custody seam. Optional keyword plumbing in upstream helpers can be
staged earlier after release because defaults preserve other callers; it is not
receipt acceptance by itself.

Exactly six existing files need the approved fixture changes:

| File under `tests/` | Exact remaining helpers/change boundary |
| --- | --- |
| `fixtures/search_status_owned.py` | Optional factory on `_setting`, `_commit_status`; setup/operation factories on `start_deciding`, forwarding both start/decision writes. Existing `_Owner.subject` stays unchanged. |
| `integration/search/test_search_status_budget_writes.py` | Only `_ready` forwards setup/operation factories. No budget snapshot or unrelated cleanup changes. |
| `integration/search/test_search_status_route_writes.py` | `_reserved_route` forwards; `_adapter` uses optional retaining factory while preserving its separate local observation list. |
| `integration/search/test_search_status_validation_transitions.py` | `_route` forwards and retains consume; transfer adapter originals only on default path. `_advance_accounting` passes selected factory to both repositories; `_validation_sources` uses it. `_attempt` already retains before entry: unchanged. |
| `integration/search/test_search_status_receipt_signing.py` | `_validated` forwards through route/accounting/source reads; `_assert_bound` selects retaining factory for its final verification read. `_stores` already retains in local and shared lists: unchanged. Draft/sign/prepare/record/outcome assertions stay intact. |
| `integration/search/test_search_status_bridge_transactions.py` | Mutable identity-based `_ReceiptDependencies` with series/turn; async `_receipt_owner(open_first=...)`; `_open_replacement`, separate `_receipt_apply_candidate`, authenticated `_receipt_sources`, `_assert_pending_receipt_replacement`; corrected `_receipt_cursor`; all six callers below. |

Add only `tests/fixtures/search_capture_series_receipt_fault_probe.py` and extend
`tests/integration/search/test_search_capture_series_fixture_faults.py` for the
approved source-linked child gate/audit. No production changes, database proxy,
factory replacement, new `_Owner` conversion, or broad mechanics-helper rewrite.
Keep `_owner`, `_deciding_cursor`, `_apply_candidate`, `_admit_replacement`, and
their mechanics-only callers distinct from the new receipt lifecycle.

The six migrated nodes preserve all eight parameterized cases:

- `test_real_finish_seals_one_completion_permit_and_acknowledgment_gates_replacement`
- `test_dead_weak_finish_owner_cannot_be_replaced_or_taken_over`
- `test_real_finish_failure_never_seals_completion`
- `test_receipt_preserved_and_late_close_generation_needs_own_ack[before|after]`
- `test_finish_without_all_scopes_or_cause_ack_keeps_pending[scope|generation]`
- `test_bounded_turnover_clears_retired_slot_and_never_revives_stale_permits`

Every body enters the async owner inline; real context preparation precedes
`handoff.begin(..., provider_context=turn.context)`, and the actual record is
attached to that turn. Replacements use real series finish/open/prepare, never
manual tracker retirement. Pending replacement attempts preserve the exact old
slot/permit/cursor/source/preparation and exact `search_operation_already_used`
refusal. Turnover retains four real receipt cycles plus the fifth prepared turn,
historical source equality, stale-permit refusals, distinct captures, and common
factory/engine/pool/process lease/source/provider/session/tracker identities.

## Retained-before-entry audit and staged custody RED

Use explicit `None` defaults/checks. The retaining operation factory appends the
exact native original once into `dependencies.originals` before entry; setup
factory appends only into the selected turn's `setup_originals`. Never repair
custody after entry, deduplicate, or append an explicitly retained original again.
Local adapter/store lists remain separate observations with unchanged counts.

Add the approved passive `AsyncUnitOfWork.__aenter__` audit, armed only during
actual `_receipt_cursor`: before calling the saved real entry, every observed
original must occur exactly once in its classified custody and never in both.
Cover provider-review/index setup; start/decision; budget reserve/mark-sent/settle;
route persist/consume; both `_attempt` transitions; provider-call/redaction work;
validation-source read; receipt input/record; signed-receipt verification. Assert
actual observed coverage, not merely that an observer was installed. Retain
`_attempt`/`_stores`' existing append paths and verify their local counts. Later
durable/sidecar snapshots and probe candidates use the explicit retaining factory;
do not claim the cursor-only audit observed those later entries. Verify their
before-entry custody at their own call sites as part of the full inventory.

Staged ROOT qualification follows the correction's exact recipe:

1. Implement the coherent signatures, owner/caller contracts, all other retention
   plumbing, and complete passive audit, deliberately leaving only
   `signing._assert_bound`'s final read using raw `database.factory()`.
2. Run
   `test_receipt_verification_original_is_retained_before_entry_and_finalizer_refuses_release`.
   Its child reaches the actual `_receipt_cursor` and committed receipt, arms
   around actual `_assert_bound`, and fails the selected original's pre-entry
   exact-once membership assertion. Missing kwargs, `_Owner` arity, or a failure
   earlier in the signing chain is not the required behavior-specific RED.
3. Change only that final read to the supplied retaining factory. GREEN must
   reach the saved real entry and native read/rollback/close/unlock, then inject
   the one sentinel at that exact original's
   `_release_result_sources_after_unlock`. All non-target releases delegate.
4. Require the actual cursor drain to record that same error first, followed by
   series' actual `search_capture_fixture_original_pending`; target native
   rollback remains exit-incomplete. No finish task, session finish, body release,
   series close, or DB disposal is allowed. The genuine DB finalizer must raise
   the same sentinel while retaining roots and custody. Restoring patches is not
   recovery; never clear faults, close the held target, or release its roots.
5. Parent success requires exact child PID normally reaped with exit zero,
   exact scenario/PID/inherited-PGID JSON, retained scratch DB, and the approved
   `-B`/40-second communicate/5-second kill-reap failure protocol. A killed child
   is failure. Then run first real-finish receipt node and all eight cases,
   including the authentic weak-caller gate below; preserve upstream default-path
   and local-list count compatibility checks.

## Authentic weak caller and full acceptance boundary

The weak gate cannot be replaced with a collectible empty series task. Outer
`_receipt_owner(open_first=False)` constructs roots only. One real asyncio child
opens/adopts the admission, prepares the capture, begins with its actual context,
produces the genuine signed receipt and authenticated SQL snapshot, and invokes
real handoff finish. Assert its actual pending finish permit and weak owner
identity, then perform actual `series.finish_turn` **inside that child** before it
returns. Do not retain that caller in cleanup-task lists. After awaiting/deleting
it, one loop turn and collection must clear both the witness and actual finish
owner weak reference. The same permit must fail bind/ack/retry; the rejected bind
uses a retained original that is genuinely closed. A genuine replacement cannot
take over the pending old slot; all durable sources remain unchanged. This proof
can precede full eight-case acceptance only after receipt plumbing exists. It
cannot establish receipt-independent series qualification or activation alone.

Preserve the complete receipt JSON/current/index SQL assertions and add all
twelve explicit sidecar fields plus worker-local authenticated `require` result
as plain values. Keep actual candidate observation passive, native revision 6 /
answered / receipt identity, immutable signing assertions, acknowledgment order,
real cleanup task/error identities and `_Result.error` checks. Probe-only cursor
completion remains explicitly not durable cleanup proof. If real manager finish
returns `SafetyBlockedError` in an intentional failure/scope/generation case,
retain that exact outcome and require bounded child containment before acceptance;
never suppress it or weaken sticky `series.close`/DB custody to fit the recipe.

## Source freeze inspected

- Proposal SHA-256: `05e6da75a70399e83e1712ad00b9ad5ba5d60b88393aaf1d85b716b68113b9d9`.
- Custody correction SHA-256: `3486d4b1c2b02bbbdc1b79a48b060cb8289654eb8de5111d9c30dba3973bc825`.
- Current bridge transactions SHA-256: `ca121dd27ca9d49f97e59c5246542b7c94f63984b79b20799aac20962c94dbdd`.

This brief changes no source and claims no additional runtime result. ROOT must
explicitly release the integration after the overlapping shell repair.
