# UNKNOWN caller task — RELEASED

ROOT accepted plan d3f3b362 and independent c9ed499b, read02d9c9. Existing caller beforeimage234265 is saved at .superpowers/sdd/entry-unknown-before/test_search_owned_route_entry_faults.py and cmp exact ee02e2. Only caller UNKNOWN seam below; fixture worker owns new fixture. All native/accepted source frozen. No runtime until independent source review.

## Global constraints and authority

- PLAN ONLY. ROOT must first accept grouped8, separately review this plan, and explicitly release the two Python paths below. No Python source, imports, collection, tests, lint, format, Git, installation, network, native/installed database, robot, VPN or deletion actions were performed while writing this plan.
- Minor topology selected by ROOT: dedicated UNKNOWN child; reuse `run_entry_capture_child` and `_database_roots` only as shared lifetime/launch infrastructure, plus the existing pure `_same_items` utility through a lazy import. Do not broaden `run_entry_capture_probe` or modify accepted helpers.
- Never clear attempts, acknowledge/replay UNKNOWN, release custody, manufacture a manager error/task, preinsert the route primary C in database errors, add cleanup tasks, or report successful session/database cleanup.
- Preserve every original UNKNOWN assertion, SQL call, commit-injection statement and default `None` close path. New caller statements only record passive evidence or connect the unchanged body to the child.
- The current caller is SHA-256 `234265dec686be50c6c0e8e6c5cda53caf52a792e42f356ca2f5afed5b1d1b8a`. ROOT reports its unchanged UNKNOWN body reconstructs to baseline caller `04e55f967d671e0b753fb8c7b8f786984ca391331b0f3f9b6f5e2e49d87a2289`. Grouped8 may change before acceptance: re-read and freeze the entire current caller immediately before implementation; preserve those changes and reverse only this plan's additions for exact beforeimage comparison.
- Accepted assessment: `.superpowers/sdd/search-route-entry-unknown-boundary-assessment.md`, SHA `94ff8105df10fbd21dba157c780029bd38b427a372b145348555ffc7380a44f5`. ROOT read `b2f845`. Exact RED: `.superpowers/sdd/search-route-entry-unknown-baseline-terminal.json`, SHA `4054e56f65b9db37766f04728c1a966ebd17deaddb34237154b1d848b0dcfa54`; launch `970301`, session `80285`, terminal `06b350`, exit1, 1 failure + 1 teardown error + known warning in 2.47 seconds.

## Source-derived contract

`_entry_case` retains the actual body task, initial owner/adapter originals and slot cursor/acknowledgment. Its lifecycle factory calls `case.original_factory`, which appends the lifecycle original to `owner.originals`; `case.originals` is a distinct list containing that same object. At entry, `owner.originals` contains the committed reservation original. After cleanup it contains that original followed by UNKNOWN. Adapter originals remain the one committed route-persistence original. Capture setup originals are the committed synthetic-profile original and the rolled-back neutral-profile original (`search_subject_capture.py:205-239,253,287`; `search_status_owned.py:166-169`; `guard.py:564-579`). These three inventory lists are distinct and their objects disjoint; the case-list/lifecycle alias is intentional. The body's read-only original is separate and rolled back by normal exit. Do not apply a generic affirmative-outcome predicate to the owner list.

The original `_EntryFault` C stays in `case.route_errors` and the actual cleanup `_Result`. Producer cancellation is a different `CancelledError` with the one opaque note. `_clean` resumes the lease and sets record phase `CLEANING`; `finish` immediately returns on pending status, retaining lease/cleanup/producer and leaving finish unattempted. Producer `failed` has suspended the slot body task. The route attempt is bound/captured/sealed/claimed; its immutable revision-4 closing candidate is retained, while the installed cursor stays revision 3/reserved. `_fault` records `CLEANUP_REQUEST_FAILED`. None of these facts is the outward capture primary.

Normal close raises E, exactly `RuntimeError("search_capture_fixture_status_original_pending")`, at `search_subject_capture.py:330`, before body release or finish-task creation. Only the genuine close appends E to capture/database error lists. `_database_at` checks that list first and, on normal exit, raises its first E before any shutdown coroutine, task, disposal, unlink or lease release (`test_search_status_budget_writes.py:121-164`). The finalizer must be invoked once outside the E catch. Existing factory allocations have already closed registration (`async_unit_of_work.py:674-678`); snapshot the actual value and require it unchanged, never assume it was open.



## Import
```python
from tests.fixtures.search_route_entry_unknown_capture_probe import (
    run_capture_child as run_unknown_capture_child,
)
```
## Replace public header and _entry_case opening only
```python
async def test_owned_route_unknown_commit_retains_original_without_finish_or_replay(tmp_path):
    run_unknown_capture_child(tmp_path, "unknown_commit")


async def _run_owned_route_unknown_commit_retains_original_without_finish_or_replay(
    database, route_clock, catalog, budget_evidence, monkeypatch, *, capture_evidence=None
):
    async with _entry_case(
        database,
        route_clock,
        catalog,
        budget_evidence,
        monkeypatch,
        capture_evidence=capture_evidence,
    ) as case:
```
## Append passive block after last original UNKNOWN assertion
```python
        if capture_evidence is not None:
            capture_evidence["body"] = dict(
                case=case,
                task=asyncio.current_task(),
                primary=primary,
                cancellation=case.body_primary,
                cancellation_notes=tuple(getattr(case.body_primary, "__notes__", ())),
                cleanup=cleanup,
                cleanup_owner=cleanup.owner,
                cleanup_settlement=cleanup.settlement,
                owner_result=cleanup.owner.result(),
                settlement_result=cleanup.settlement.result(),
                original=original,
                outcome=outcome,
                committed=tuple(committed),
                native_commit=native_commit,
                restored_commit=Connection.commit,
                read_original=read_original,
                read_outcome=read_original.transaction_outcome,
                events=tuple(events),
                attempt=attempt,
                candidate=attempt.candidate,
                proof=(
                    attempt.token,
                    attempt.start,
                    attempt.cursor,
                    attempt.scope,
                    attempt.capture,
                    attempt.ownership,
                    attempt.source_fence,
                    attempt.expected_sources,
                    attempt.settlement,
                ),
                attempt_flags=(
                    attempt.entry_settled,
                    attempt.bound,
                    attempt.capture_started,
                    attempt.capture_stored,
                    attempt.sealed,
                    attempt.claimed,
                ),
                record=(
                    case.owner.record.lease,
                    case.owner.record.cleanup,
                    case.owner.record.producer_quiescent,
                    case.owner.record.phase,
                    case.owner.record.closing,
                    case.owner.record.plan,
                ),
                slot=(
                    case.slot.body_task,
                    case.slot.attempt,
                    case.slot.route_removal,
                    case.slot.route_removal_ack,
                    case.slot.cursor,
                    case.slot.acknowledged,
                    case.slot.acknowledgment,
                    case.slot.finish_attempted,
                    case.slot.finish_permit,
                    case.slot.retired,
                ),
                owner_items=tuple(case.owner.originals),
                owner_outcomes=tuple(item.transaction_outcome for item in case.owner.originals),
                factory_tasks=tuple(case.factory_tasks),
                route_tasks=tuple(case.route_tasks),
                route_errors=tuple(case.route_errors),
                pending_probes=tuple(case.pending_probes),
                signals=tuple(case.signals),
                network_calls=tuple(case.network_calls),
            )
            capture_evidence["body_complete"] = True
```

Reconstruct whole beforeimage removing only these exact additions, not by replacing the original body. ROOT owns lint, format, source freeze/review, singleton and all72 controls once.
