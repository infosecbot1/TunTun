# Empty-route representatives — binding implementation brief

ROOT releases representative stage only under plan b08da3dd and independent review
8634a226 (fully read30b227 and revalidated6ad4de). Prior already-released pair is
accepted2de21854/57PASS; all48guards match556fb5. Caller currenta55ba67c beforeimage
saved in route-empty-three-capture-before. New empty probe absence verifieddc2172.

## Scope and ownership

shared_closing_repair edits ONLY tests/integration/search/test_search_owned_route_empty_released.py.
ROOT creates ONLY tests/fixtures/search_route_empty_capture_probe.py. No other Python
path. All imports/runtime/tests/lint/format belong to ROOT and wait for source freeze
and independent source review. No Git/install/network/native/installed DB/robot/VPN.
Use apply_patch; preserve accepted pair and both orphan cases byte-identically.

## Original body and exact dictionary interface

Extract _run_owned_empty_route_is_read_only_and_fully_released(database, route_clock,
catalog, budget_evidence, monkeypatch, stage, *, capture_evidence=None). Original
public function retains native signature and three stage IDs, delegates without
evidence. Keep every original statement/assertion/callback/SQL context and final
assert await _snapshot(database) == before exactly, except passive additions below.
No shared route-building/close helper can replace the inline empty lifecycle.

Use these exact nested keys; actual references only. All additions guarded by
capture_evidence is not None. No additional await, SQL, task, acknowledgment or
native-state write.

1. Immediately inside _owner before setup awaits, capture_evidence['admitted']=dict(
owner=owner, record=owner.record, slot=owner.record.status,
initial_attempt=owner.record.status.attempt, initial_start=owner.record.status.start,
initial_settlement=owner.record.status.attempt.settlement,
body_task=asyncio.current_task(), owner_originals=owner.originals).
2. Before _request, after existing monkeypatch installations, publish 'setup':
stage, owner, record, slot, before, before_cursor, cursor=slot.cursor,
acknowledged=slot.acknowledged, acknowledgment=slot.acknowledgment,
lease=record.lease, producer=record.producer_quiescent, native_factory,
lifecycle, citations=handoff.citations, originals, returned, allocations=[].
The allocations list is evidence-only; no native objects are constructed.
3. In existing native_original callback, before native_factory call save local
capture_attempt=slot.route_removal only when evidence is present. Preserve actual
original allocation and originals.append exactly. After append, append to
setup['allocations'] the tuple (capture_attempt, capture_attempt.token,
capture_attempt.settlement, asyncio.current_task(), original).
4. After original _request and P creation, publish 'cleanup': cleanup=cleanup,
cleanup_owner=cleanup.owner, cleanup_settlement=cleanup.settlement, primary=primary.
5. After original returned.append in observe_owned, publish 'resource_return':
original=originals[0], outcome=outcome, completion=completion, cursor=slot.cursor,
route_ack=slot.route_removal_ack, task=asyncio.current_task().
6. After original final snapshot assertion, publish 'body': owner, record, slot,
stage, before, cursor=slot.cursor, phase=record.phase,
acknowledged=slot.acknowledged, acknowledgment=slot.acknowledgment,
owner_result=cleanup.owner.result(), settlement_result=cleanup.settlement.result(),
error=cleanup.owner.result().error, primary_notes=tuple(getattr(primary,'__notes__',())),
originals=originals, returned=returned, allocations=capture_evidence['setup']['allocations'].
Then top-level body_complete=True LAST. No fabricated after snapshot.

Add standard-library-only new launcher's import with alias run_empty_capture_child
so accepted pair's run_capture_child binding remains unchanged. Add exactly two
module-asyncio tmp_path-only temporary nodes:
test_owned_empty_route_capture_representative_never_started -> empty_never_started;
test_owned_empty_route_capture_representative_deciding -> empty_deciding.
No rolled_back_start literal or original-three child migration yet.

## ROOT probe

Use stdlib-only exact-child launcher, lazy native imports and only immutable
native-task/identity/DB-root utilities listed in plan. Empty-specific evidence and
checks; do not clone persistence body or relax its contracts. Patch only actual
search_subject_capture.close_search_subject_capture binding; select exact genuine
capture via database/record/owner-originals/subject, require primary None and full
body_complete, retain actual C/cleanup owner after all original assertions, delegate
saved close once same task/same arguments. Earlier/nonselected incomplete paths
must delegate unchanged without C insertion and fail qualification, never become
accepted M. No fake roots/tasks/errors/finish or reset.

Strict fixed contracts: real native rolled_back full-exit singleton owner subset,
actual bound/sealed checked_empty route acknowledgment/DONE-None attempt settlement;
P exact genuine-empty CancelledError and single PermissionError note; cleanup actual
same owner/DONE-result C PermissionError(search_status_pending_recovery), scopes
{False:'cancel'}, applied_scopes{False}, no fallback. Record CLOSED and ordinary
cursor/ack retained; never_started's separate unbound start future stays pending,
deciding's initial start future DONE/None. Exact manager M/cause/native task graph,
held roots/sticky coverage, new DB[C,M], real first-C finalizer refusal and normal
exact child exit. All detailed source-derived predicates require qualification.

## Gates and handoff

Freeze both paths, ROOT lint and exact preservation/full diff, independent review.
ROOT representative2 + accepted pair2 + full persistence7 =11. If both representatives
pass, independent evidence review then explicit ROOT release remaining rolledback
stage/original3 migration/removetemps. Planned final newstage1 then main24
(empty3+pair2+persistence7+closing5+nativeentry7) plus policy/direct36 =60distinct.
No wholecaller GREEN while orphan2 remain native. No Phase1/GateB/D completion.

Return search-route-empty-three-representative-body-handoff.md with full delta,
original-body and entire unaffected-tail preservation, exact hashes and concerns;
no runtime claim. Freeze after handoff. Final-three migration remains HOLD.
