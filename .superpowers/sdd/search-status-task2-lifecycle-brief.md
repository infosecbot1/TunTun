# Search Status Task 2 — immutable operation observation and evidence reducer

2026-09-22. FULL BOUNDED TASK 2 RELEASE to the same prepared author
/root/search_status_lifecycle_implementation, including sole Python/SQL ownership.
Root has no live runtime handle. Task 1 is source/offline accepted in
search-status-task1-contract-acceptance.md. First run the behavioral RED against
the existing scaffold, then implement and verify the exact two-path task below.
Current scaffold SHA256 is 977581a0df779ab3064435ceccf7fb09ac8d5f59938bcfe607480a9431fc9df4;
test SHA256 is 47b819f55ad960f1d2747c1bc2bdf4a6df128b3146e7911e5e8c5ea295e578e4,
both root-revalidated in1071c6. Source-only preparation is complete, not repeated.
Root remains source-only until the author explicitly returns the runtime lane.
Full source-connected Search Status remains the goal.

Worktree: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

## Requirements and adopted private API

Read the complete search-status-task2-publication-blueprint.md first, SHA256
646c5f80d7f2116ff35e4a0afbe6b14d8ebf3d3075d135760d45a0507c8b6aac.
Root fully read it in279999+592915 and adopts its bounded internal interface
under delegated minor-design authority: exact frozen public key/observation,
closed phase literal, keyless starting/closing/failure shapes, opaque private
publication handle and exact epoch/revision/key checks. Do not add public content
fields, mutable records, a lease, authority, SQL, callbacks, provider calls or tasks.
The later durable-commit/close reconciliation and audit-source integrations remain
required later work, not completed by this pure primitive.

Create only:
- apps/core/src/tuntun_core/services/search/status_lifecycle.py
- tests/unit/search/test_status_lifecycle.py

Both target files were absent (including symlinks) at root checkfe5fe4, and were
created during the accepted source-preparation handoff. Preserve and extend them.
Existing package initializers and all other
production/tests remain read-only. No blanket source release.

Exact governing interfaces:
- Frozen SearchOperationKey(household_id: UUID, operation_id: UUID,
  admission_sequence: int).
- Frozen SearchOperationObservation(process_epoch: UUID, revision: int,
  key: SearchOperationKey | None, phase: SearchOperationPhase | None).
- Closed phases: starting, deciding, reserved, first_pass, validating, answered,
  rejected, no_web, closing, interrupted, failed.
- citation_from_evidence(*, receipt_outcome:
  Literal["answered_with_citations", "no_accepted_public_sources"] | None,
  validation_entered: bool | None) returns only not_started, partial, validated,
  rejected, unavailable.
- legacy_display_key(issued_at: datetime, route_id: UUID) ->
  tuple[datetime, bytes] returns aware UTC timestamp and canonical UUID bytes.
- SearchStatusLifecycle(process_epoch: UUID).observe() returns a frozen snapshot.
  Constructor, producer method signatures, exact checks and exception classes
  are defined in the blueprint; implement all begin/attach_committed_key/
  publish_phase/reset rules without changing that shape.

A private handle represents only exact writer identity, never authorization to
perform search. Source observers do not determine whether cleanup or authority
permits the next transition. Counters remain distinct: process publication revision,
durable revision, and household admission sequence. No fabricated sequence for a
precommit STARTING overlay. Equal phase/value accepted publications still advance
revision. Rejected publication changes neither value, counter nor active handle.

Caller is responsible for verifying receipt identity, outcome and operation
consistency before invoking the reducer. Receipt facts take precedence over the
legacy validation flag. Never derive costs or fabricate receipts from this helper.

## TDD and verification

### Root finding R1 — non-null publication phase

Root independent gate27e51f passed113 tests, but direct reproductionf4e10d on
source66c7a0bb accepted `publish_phase(handle, starting, key=None, phase=None)`,
publishing idle-shaped revision2 while the active handle survived. Observation
construction intentionally permits idle; producer `publish_phase` does not.
The blueprint requires an exact closed non-null phase for this method.

Same author is released to correct this within the original two-file boundary,
with sole Python/SQL ownership returned by root. Add a behavioral RED regression
for null phase from both keyless starting and attached-key states. Require
TypeError, unchanged observation/revision, and proof that the legitimate writer
still works. Retain all existing tests. Then minimally enforce the method's
phase argument contract before publication, rerun the focused regression and
complete Task2 pytest/Ruff/format/strict-mypy gates. Append correction evidence
to the same report and refresh the complete new-file diff. Do not alter the
public observation's valid idle shape. No runtime handle remains at root.

Follow TDD and the complete blueprint matrix. Write tests first. The approved plan
permits only callable signature/frozen-type scaffolds so collection succeeds:
reducer initially returns not_started; accepted publication initially keeps the
old revision. Demonstrate actual behavioral RED for legacy unknown, partial,
validated, rejected and publication revision advancement. Import/setup errors
are not RED. Then implement the minimal complete behavior and rerun.

Required initial reducer cases:
(None, None, unavailable), (None, False, not_started), (None, True, partial),
(answered_with_citations, True, validated),
(no_accepted_public_sources, True, rejected).

Also prove exact primitive/range/shape rejection, non-nil UUIDs, frozen mutation
and old snapshot stability, keyless starting and committed attachment, equal-value
revision advance, foreign epoch/handle, stale observation, wrong full key,
post-reset writer rejection, and A-to-B stale writer rejection even with B's fresh
snapshot. All rejection tests must inspect unchanged observation/revision/handle
behavior. UTC ordering must compare equivalent timezone instants and equal-time
canonical UUID bytes. Do not use reflection to create a new public mutation API.

After explicit runtime release, use the existing local virtualenv only:

```text
.venv/bin/python -m pytest tests/unit/search/test_status_lifecycle.py -q -m "not live_cloud and not reachy_hardware"
.venv/bin/python -m ruff check apps/core/src/tuntun_core/services/search/status_lifecycle.py tests/unit/search/test_status_lifecycle.py
.venv/bin/python -m ruff format --check apps/core/src/tuntun_core/services/search/status_lifecycle.py tests/unit/search/test_status_lifecycle.py
.venv/bin/python -m mypy --strict apps/core/src/tuntun_core/services/search/status_lifecycle.py
```

Keep focused iteration and one complete final gate. Report actual warning/skip
output and exact terminal handles; do not suppress unrelated warnings or relax
assertions. No code-generation/package/schema changes are needed.

## Authority and report

All edits/copies/artifacts via apply_patch. No Git writes, installs/downloads,
network/browser/listeners/SSH/VPN/Reachy/providers/native capture/installed DB/
Keychain/credential access. Only the bounded runtime above is released. Preserve dirty tree.
Do not dispatch reviewers yourself; root coordinates review.

Write .superpowers/sdd/search-status-task2-lifecycle-report.md with exact RED/GREEN/static commands
and evidence, before-absence/final hashes, complete changed paths, self-review and
any concern. Write the complete new-file review diff with context via apply_patch
as .superpowers/sdd/search-status-task2-lifecycle-review.diff. Return status, concise test summary,
hashes, concerns and explicitly return the runtime lane. Completion here is only
the pure Task 2 primitive; actual producers/readers/installation remain required.
