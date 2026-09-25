# Route source continuation — adopted next-group boundary

2026-09-23. SOURCE DESIGN ONLY under delegated small internal-design authority.
No automatic retry, public policy, schema, GateB, retention or external authority
change. Current budget implementation remains unchanged and owns sole runtime.
This document does not release route implementation or accept unexecuted behavior.

## Evidence and decision

Root fully read preparation report96cae5189ff84f23fde77769722b37fbce30e9a6b4d2498f7f979084febe719b
in b41cf2. Root independently read actual route writer and canonical insertion
(21e6e0), policy/adapter transaction and failure branch (9d2e26), accepted source
writer adjudication (80f156), and current source-state verifier (13a631).
The complete route is presently lexical data; authentic tokens retain source IDs
only. An independently valid changed route under the same IDs has no retained
baseline after rollback. Ordinary persistence failures trigger budget release
without checking actual commit/complete-exit. These are confirmed source/interface
gaps, not executed new test failures. No SQL-derived source existence proves
original-owner retry or commit authority.

Alternatives considered: retain locals only inside a never-unwound call (cannot
support the required post-failure logical continuation); add a policy-level
continuation/public retry choice (unneeded workflow behavior expansion); seal the
original route on the existing permit and expose a narrow adapter continuation
before explicit abandonment (adopted). No second owner/map/archive/broker.

Adopt the report's exact route-only interfaces and memory/source format:

- Existing immutable SearchStatusMutationPermit gains `_route_input: bytes | None`,
  exact nonempty canonical SearchRouteAuthorization bytes ONLY for bind_route,
  otherwise None. Existing `_reservation_input` and its rules are unchanged.
  Use the existing65,536-byte canonical route parser bound. Validate primitive
  type/length before the slot lock; no parsing/financial/user code under it.
- Actual `_OperationHandoff.status_route(record, *, route_authorization_id,
  budget_reservation_id, route_input)` mints the real existing-slot permit from
  the current DECIDING/no-plan body, exact reserved/no-route cursor and matching
  reservation. Generic `status_mutation` rejects bind_route, closing the unsealed
  alternative. No optional path or new worker-facet method.
- Actual `_status_route_attempt(record)` returns only the latest authentic route
  permit with a genuinely resolved rolled_back/committed ack. Its exact body,
  phase/plan/close/retirement/pending checks match the report. Rollback uses r and
  reservation-only reserved cursor; committed uses r+1 and exact reservation/route.
  Supersession drops eligibility and resolved retained references; unresolved
  originals remain fenced and retained as required by existing outcome mechanics.
- `_SqlSearchRoutePersistence._resume_issued(*, handoff, record)` accepts no
  replacement route. It decodes only sealed input, then chooses real same-token
  rollback retry through mandatory persist_issued, or `_read_committed_issued`
  through its existing factory. Return the verified ordinary route, not authority.
  No new ID/time/consent/review/reservation preparation, no automatic retry loop.
- The committed read invokes the exact captured key/r+1 route/status verifier
  and compares complete canonical source bytes in one read transaction; it fully
  exits before repeating the exact same committed-permit lookup. No mutation,
  claim, bind, ack, repair, source recreation or current-policy reclassification.

Mandatory first source callback remains claim -> genuine source absence and
canonical/budget validation -> INSERT -> repository bind/index/CAS/candidate.
The inner repository uses require_claim, not another claim. Match sealed input
both before opening the write UoW and before INSERT. An equal existing source is
not first-write success, even with intact index; missing source/index is never
repaired by replay. Preserve all original transaction/exception/exit requirements.

## Policy failure handling and scope fidelity

Preserve the current public workflow failure policy: an escaped failure still
enters actual owned close. Do not add a policy-level re-entry API or swallow
cancellation to make recovery appear available. The bounded adapter continuation
is available only to the still-current deciding body before abandonment; tests
must exercise the actual adapter after genuine original rollback/commit evidence,
not a synthetic owner. Calling public decide again is a new invocation, not retry.

Replace unconditional ordinary-Exception budget release with original-outcome
selection. Only an affirmative completed rollback, exact still-active deciding
owner and independent genuine never-sent source proof can enter the existing
release as deliberate abandonment. Preserve the original exception if release
also fails. Known committed, unknown, unclaimed, pending/incomplete exit or closed
owner cannot trigger release merely from the persistence exception; propagate
the primary failure with its acknowledged/pending state to actual cleanup.
Cancellation keeps its current propagation/cleanup behavior, not a new retry.

Authentic released accounting can remain consistent with a reserved projection:
the accepted verifier checks allowed outcome, not the literal reserved state.
It does not create terminal/completion proof. Released accounting cannot support
a later route INSERT. Consequently the next group must test rejection after
abandonment, but need not invent a phase transition or second cleanup owner.
Later actual lifecycle cleanup may release/remove a committed unsent route under
its own genuine authority; the mode-policy catch must not substitute for that.

This preserves the original full-state objective. Actual body/owner forwarding,
production composition, truthful denial handling, full lifecycle recovery and
genuine source coupling remain mandatory integration work. This design is not a
claim that private continuation alone delivers working public workflow retry.

## Test and release obligations

The preparation report's genuine test matrix is adopted: canonical valid input
substitution, atomic source/index/CAS rollback, original same-token continuation,
commit-with-lost-delivery, exact pure replay, current-owner post-read fences,
source/index missing/changed/removed rejection without repair, claim/close races,
original cancellation/unknown/incomplete exit, and outcome-specific policy
abandonment preserving primary exceptions. Existing fake Db tests cannot prove
real commit/exit or financial-source authenticity; add/migrate genuine scratch
SQLCipher/original-owner cases. The predecessor0022 fixture may call the exact
shared source kernel; production and post-barrier callers use required ownership.

Next implementation must start only AFTER budget writer acceptance, on its actual
final bridge and genuine reservation helper. It needs a focused brief, exact
before/final patch and hashes, real RED/GREEN, independent spec/quality review,
and proportional fresh verification. No route code/test runtime is released now.
Receipt input retention has the same confirmed class of gap and stays mandatory
for that later writer; this document does not design or authorize receipt changes.
All standing Git/install/external/installed/credential/robot/major-policy holds and
full Task3/Phase1/commissioning/soak/trial/release requirements remain unchanged.
