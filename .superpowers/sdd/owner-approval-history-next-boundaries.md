# Owner approval history — next internal boundaries

2026-09-21. Root adjudication under delegated small internal design authority.
This does not expand the eight-path metadata correction currently under review.
Its implementation remains frozen until its own final gates and acceptance.

## Authenticated two-stage selection (adopted)

The full-read plan's keyless single-pass selector cannot discover signed-only
grant/claim/receipt references before authentication. Root read the complete
selector feasibility report (b2eff2), full verifier preflight (4a4737), and actual
normalizer (4d92cb/b1d55a). Choose alternative A: two bounded scalar selection
stages in the SAME existing owned rollback-only UoW. Keep cryptographic keys and
pure authentication outside the SQL worker. Alternative B (keys inside worker)
is feasible but unnecessarily changes that existing ownership boundary. Decoding
unsigned evidence, unrelated household scans, partial pages and inner-join omission
are not accepted alternatives.

Exact interfaces, implemented in Task3/Task5, not placeholders to call now:

```python
# owner_approval_history.py — immutable primitive transfer only
type ApprovalSupportSelectionData = tuple[
    UUID, datetime, int,  # household, original observed_at, evidence row count
    tuple[UUID, ...],     # all candidate action proposal IDs
    tuple[UUID, ...],     # original signed and source decision grant IDs
    tuple[UUID, ...],     # signed claim IDs
    tuple[UUID, ...],     # signed and source execution receipt IDs
    tuple[UUID, ...],     # authenticated exact enrollment target/result IDs
    tuple[UUID, ...],     # authenticated enrollment-create grant IDs
]

def approval_history_support_selection(
    snapshot: ApprovalHistorySnapshot, *, keys: ApprovalHistoryVerificationKeys
) -> ApprovalSupportSelectionData: ...

# owner_approval_snapshots.py — synchronous primitive SQL selectors
def load_approval_evidence_data(
    tx: UnitOfWorkProtocol, household_id: UUID, observed_at: datetime
) -> ApprovalHistoryData: ...

def load_approval_support_data(
    tx: UnitOfWorkProtocol, selection: ApprovalSupportSelectionData
) -> tuple[tuple[str, HistoryFields], ...]: ...
```

Stage1 selects ALL in-scope action/memory candidates and their request/event
envelopes, with the existing4096 candidate and4096 cumulative-support limits.
Only action/memory/request_evidence/event_evidence tables are legal in the
intermediate snapshot. Outside worker, reconstruct exact primitives, authenticate
EVERY envelope with actual ApprovalEvidenceCommitments, match outer/inner identity,
household and source metadata, and reject missing/legacy/orphan/malformed/duplicate
or contradictory evidence before deriving any IDs. This is a selection operation,
not VerifiedApprovalHistory or a successful partial page. Share the actual pure
authentication implementation with the final verifier, not a callback.

Selection tuple values are exact immutable types. UUID vectors are unique and
sorted by UUID.bytes, individually bounded8192; evidence count is an exact integer
0..4096 and equals the authenticated stage1 envelope count. Household and time
are copied unchanged from that snapshot. Stage2 validates the closed tuple and
uses only parameterized scalar queries in batches of at most128 IDs. No private
bodies or cryptographic keys cross run_sync. Candidate action IDs select ALL
proposal-associated prepared/claim/receipt rows. Also select exact signed claim/
receipt IDs, then union the reached prepared/claim/source references before
receipt/grant selection. Do not filter these references by expected household or
subject before validation: retain contradictions. Enrollment selection uses ALL
rows by authenticated create grant plus exact signed cancel/result IDs, with a
left subject join so bad/dangling household associations fail instead of vanish.

Deduplicate repeated selection of the SAME exact physical row by its real primary
identity; differing data for one identity fails. Capacity+1 must measure previously
unseen physical rows: exclude seen IDs in bounded SQL or continue bounded keyset
batches while deduplicating. A raw overlapping LIMIT then dedup is insufficient.
At capacity, still probe for one unseen row. Count unique prepared/claim/
receipt/grant/enrollment rows PLUS the stage1 evidence count against4096. Fetch
remaining-capacity+1 to detect overflow, never truncate silently. Rows must have
an explicit reached association; unrelated inventory is not required. Absence of
independently purged support is never affirmative proof, and wholly detached rows
with no authenticated/reached association cannot be claimed detected.

Reader sequence: initial real current-owner admission -> stage1 run_sync -> pure
authenticated selection -> stage2 run_sync -> combine primitive rows using the
original household/time -> reconstruct and FULL verify -> existing second current
owner/consent admission -> rollback -> actual UoW exit -> fresh publication checks.
No extra UoW/commit or snapshot-clock resampling. Existing cancellation, context/
filter equality, no-await-after-final-check and no-GET-writes requirements remain.
This changes the old single-call internal interface, not the public reader/DTO.

Prepared normalized fields additionally include nullable provider_name and exact
idempotency_key UUID. Check real open/expired/external_pending/executed null shapes
and provider/claim pairing; compare idempotency to signed request. Never equate
action.session_id to prepared.admin_session_id. Actual prepared creation can
precede request creation. Existing request/event timing and closure rules remain.

## Direct non-child decisions (adopted for next writer task)

Root source-read actual direct decide (81d765), actual consumed-context verifier
(7bd1bb), child path (00ae95), and complete feasibility note (5886e8). The retained
direct API has a genuine memory-bound grant but no separately persisted deciding
action. Do not remove the API, invent an action UUID, or treat memory ID as one.

Adopt a third exact signed decision cause `direct_memory_decision`.
decision_action_id becomes nullable ONLY for that cause. Both memory causes
require memory namespace, nonnull real actor/grant, and no claim/receipt IDs;
existing `memory_decision` retains its real distinct deciding action UUID.
accepted_action remains action namespace, approved, action ID equal to request ID,
and exactly one original local receipt or external claim reference. No signed
format defaults/backfill: this unreleased internal vocabulary remains fail-closed.

Before direct source transition, exact-model revalidate command/AuthContext and
call the actual mandatory LocalAuthenticationService.require_consumed_context_in_uow
inside the method's existing UoW; compare its returned exact context to supplied
context. Do not consume again, open a nested transaction, or invent grant freshness
policy. Keep every existing non-child/source/version/parameter/assurance check.
Use the real returned grant/time and actual transition time in a same-transaction
event. Elapsed expiry emits no human decision. This deliberately strengthens the
old field-only admission; synthetic unconsumed contexts must no longer pass.
Update actual composition/fixtures to real grants, never an always-success stub.
Do not require direct grant consumption at/after request creation: the actual
existing direct admission has no such ordering. Require real grant time <= actual
review and compare retained original grant exactly; review itself must be within
the source request interval and not after observed_at. The action path's original
acceptance interval must not be copied into this direct grant rule.

Required real-SQL tests: memory-bound challenge/grant/consume with NO action row;
approve/reject/edit exact binding; missing/unconsumed/mismatched/revoked denial;
original grant time different from review; expiry without event; write failure/
cancellation rolls back source and event; action-backed child path unchanged.
The pure verifier handles each signed cause explicitly and never permits missing
deciding action for an action-backed record merely because direct mode exists.

## Enrollment result association (adopted after source check)

Root read the full result-hook report0cba0e and actual repository611f6e,
EnrollmentService310343, executor c3537a and runtime composition87d835. Actual
EnrollmentSession.id exists at the source transaction boundary, but the production
identity local-action provider is missing and ordinary ActionReceipt has no result
ID. Do not infer the generated ID from grant/subject similarity.

The unreleased signed decision vocabulary adds mandatory enrollment_id: UUID|None.
It is nonnull only for accepted identity.enroll and null for every other action or
memory cause. Pure record validation enforces exact UUID/null; the real semantic
writer and verifier enforce action-specific presence against authenticated request.
Load the result by BOTH signed ID and all rows matching original grant. A retained
signed-ID row with detached/mismatched grant is a contradiction; more than one
create-grant row is likewise a contradiction. A genuinely absent independently
retained row is not reconstructed. Cancel targets signed request.resource_id and
does not compare its creation grant to the cancellation grant.

The later real writer task must add a narrow frozen LocalActionExecution carrier
with exact receipt and nullable enrollment_id, plus the missing identity local
provider using existing EnrollmentService.request_in_uow/cancel_in_uow. Preserve
all current owner/guardian/consent/profile/parameter checks. Carry the actual
returned session.id to the already-adopted central coordinator event hook; no
extra callback or query. Existing plain-receipt providers remain compatible and
cannot produce identity.enroll acceptance without the real result. The outward
coordinator API still returns the original ActionReceipt/PreparedExternalExecution.
No public receipt/draft/schema change. Source implementation is separately scoped,
not authorized as an edit to the frozen metadata correction.

Required production proof is the report's real SQL create+grant+receipt+event path,
event-failure full rollback and detached-grant row selected via signed result ID.
Synthetic pure tests alone do not prove the missing provider is delivered.

## Self-review and release order

Independent review4165e8 approves the first two boundaries with the unique-row
counting/direct-time limits now incorporated. Enrollment addition is source-backed
and must be independently reviewed with the next exact implementation brief.
No new mutation permission, public UX contract, retention policy, dependency,
schema, installed operation or real-system access. Actual source fields and auth
service establish both adopted choices. Finish/review/accept current eight-path
metadata correction first. The next implementation brief must list exact files,
genuine RED tests, final gates and beforecopies for the full verifier/writer work;
this adjudication alone does not authorize concurrent shared-source edits.
