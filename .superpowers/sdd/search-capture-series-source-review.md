# SearchCaptureSeries source review

Source-only review of all 1,067 proposal lines, the complete 552-line capture
fixture, and the referenced manager/tracker/bridge, receipt, owner, SQL binding,
and database-finalizer sources. No runtime, imports, tests, Git writes, or
installed-state inspection. Line references below are repository-relative.

## Readiness

**Plan/spec: revise one custody discrepancy before implementing verbatim.** The
persistent source/provider/manager/tracker design otherwise matches current
interfaces. **Quality/activation: not qualified.** There is no implemented series
or series qualification suite in current source; the standalone cases cannot
establish the new multi-turn invariants. This review makes no claim about ROOT's
separate final runtime checks.

## Blocking discrepancy

**P1 — The promised receipt-original inventory is incomplete.** Proposal line 30
says receipt originals are retained before entry. Its `_receipt_cursor` at
lines 583–595, 613–621 and 637–642 passes `owner.originals` to reused signing
helpers and drains that list. Those helpers still allocate directly through
`database.factory` without adding the originals to that list:

- `tests/fixtures/search_status_owned.py:91`, `:234`, `:253` (`_setting`,
  `_commit_status`, and index setup).
- `tests/integration/search/test_search_status_validation_transitions.py:130`,
  `:275`, `:277`, `:338` (route consumption, provider-call/redaction repositories,
  and validation-source read).
- `tests/integration/search/test_search_status_receipt_signing.py:273`
  (`_assert_bound` read).

The route adapter does retain locally before entry
(`test_search_status_route_writes.py:271`), but transfers to `owner.originals`
only in the caller's `finally` (`test_search_status_validation_transitions.py:113`).
Do not describe that as an already-complete series-owned inventory. Consequently,
proposal `_require_originals_drained` at lines 177–189 cannot individually examine
all receipt-path originals, and `_receipt_cursor` cannot close all of them from
its retained list. The factory's active-owner/quarantine checks remain useful;
this finding does not claim that native SQL quarantine is bypassed.

Minimal correction: explicitly carry a retained-original factory into these
receipt prerequisite helpers/repositories, appending each exact original before
entry, while still allocating from the same underlying database factory. Keep
setup-only originals separate and avoid duplicate appends. If this is intentionally
outside the requested inventory, narrow the proposal's contract and state the
precise factory-level custody relied upon; do not claim the stronger invariant.
Add a source-linked fault case at one presently bypassing receipt helper.

## Current-source corrections and confirmed design

- Proposal lines 1035–1039 are stale: `_Owner` already has the tenth `subject`
  field (`tests/fixtures/search_status_owned.py:124`), and route authoring already
  uses that subject/generation (`test_search_status_route_writes.py:211`). The
  sidecar migration and `SqlSearchSubjectBindings.require` also exist
  (`apps/core/migrations/versions/0025_search_operation_subject_binding.py`,
  `apps/core/src/tuntun_core/adapters/sqlcipher/search_subject_bindings.py:128`).
  Update dependency wording; do not implement duplicate conversions.
- One stable producer/source with per-turn selection is compatible with source
  identity checks (`bootstrap/container.py:2140–2171`). Genuine profile capture
  reads SQL (`:2213`) and the fixture's neutral projection independently reads
  the stored profile (`tests/fixtures/search_subject_capture.py:86`).
- Finish releases the body in its actual caller before spawning the retained
  manager-finish task (proposal 325–342), matching `OperationLease.finish_body`
  ownership (`services/privacy/operation_lifetime.py:92`). The weak-owner recipe
  performs admission, receipt work, and finish inside the child (proposal
  735–749); it does not retain that caller in `additional_cleanup_tasks`.
- No source-deducible reason currently forces the three failure/scope/cause
  recipes to expect `SafetyBlockedError`: the injected finish failure raises
  before changing the tracker; after patch restoration the actual owner releases
  its lease. Missing scope/ack prevents a completion permit while still releasing
  the lease (`services/search/operation_handoff.py:578–606`). An actual cleanup
  exception does set a sticky coverage fault (`:713–724`), so retain the proposed
  actual `.result().error` checks. Runtime must decide; never replace that failure
  with a successful fixture result.
- The proposed probe writes use `bridge_probe`; receipt/current/index/sidecar
  snapshots remain unchanged. They qualify bridge cursor behavior only. Actual
  finish tasks and sticky setup/cleanup errors remain database teardown gates
  (`test_search_status_budget_writes.py:135–147`). No durable cleanup is proven by
  these probe candidates.

## First red/green and remaining qualification

Add and run first:
`tests/integration/search/test_search_capture_series_fixture.py::test_series_five_actual_capture_turns_share_roots_and_reject_sixth_before_sql`
(new node). Start with the absent series API as red, then append the independent
helper. Exercise five actual `open_turn`/`prepare_context`/`finish_turn(record=None)`
cycles, retaining the same source/provider/manager/tracker/factory/engine/pool/
process lease and epoch; verify actual SQL subject generations, distinct contexts,
exact successful finish tasks, normal tracker retirement, and sixth rejection
before an original or admission is created. Finish with successful `close` and
custody removal. This isolates the new capability before receipt activation.

First existing receipt red/green after helper qualification:
`tests/integration/search/test_search_status_bridge_transactions.py::test_real_finish_seals_one_completion_permit_and_acknowledgment_gates_replacement`.
Today `_receipt_cursor` still constructs `_Owner` with nine arguments at line 332;
the conversion must supply the genuinely captured subject, not a default. Then
qualify the other five recipes (eight parameterized cases total), including the
five-turn receipt turnover. Before activation, also implement proposal
1040–1045's misuse, predecessor-refusal, original-pending, setup, task-construction,
timeout/cancellation and dead-child fault gates. None were run for this review.
