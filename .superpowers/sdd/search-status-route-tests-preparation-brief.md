# Real route source writes — parallel test preparation

Prepare the next route-only integration test draft in a NEW disjoint file while
the budget writer finishes. SOURCE ONLY; no implementation or runtime release.
Read the full adopted `search-status-route-retry-root-adjudication.md` (f13d216f)
and `search-status-route-retry-preparation-report.md` (96cae518), plus source-writer
interface report sections1/3/4 and blueprint sections4/6/10. These are requirements,
not passing code. Current budget writer and shell preparer own different files.

Work in the existing live-cloud-production-composition worktree. Own ONLY NEW
`tests/integration/search/test_search_status_route_writes.py` and artifacts with
prefix `.superpowers/sdd/search-status-route-tests-preparation-` except this brief.
All edits via apply_patch. No children. No Python/pytest/import/collection/static
runtime, Node/SQL, installs, external/installed/credential/robot actions, Git writes,
cleanup, process discovery/kill. Runtime belongs exclusively to the budget writer.
Do not edit production, shared helpers, existing budget/shell/route/policy tests.

Use genuine existing scratch SQLCipher/original-UoW fixture and actual same-TEST-
TASK owner from tests/fixtures/search_status_owned.py or preserved re-exports in
test_search_status_budget_writes.py. The actual owner/helper is newly extracted;
the writer guarantees stable _owner/_ready/_cursor/_commit_status and budget
preparation/reserve helper re-exports. Import only needed helpers/fixtures, never
copy financial setup. Do not execute imports. If helper shape changes, report
the exact adaptation rather than editing someone else's file.

Start each positive case through real installer/admission/decision and mandatory
owned budget reservation, with actual signed pricing/accounting. Construct a
canonical valid SearchRouteAuthorization matching the real request/attempt,
reservation, household/turn/context-session and source times. Use genuine
contract commitment construction, not invented successful signatures. It is a
canonical source-writer fixture, not proof of live consent/provider activation.
Persist through the actual bootstrap/container.py _SqlSearchRoutePersistence
adapter, supplied required status/status_repository and original real factory,
and actual handoff.status_route seal; never inject a candidate/index/current row.

Required interfaces are exactly the adopted report/adjudication:
status_route(...route_input=canonical_bytes(route)), _status_route_attempt,
adapter persist_issued(...handoff,record,ownership), _resume_issued and
_read_committed_issued; repository bind_route_in_uow and verify_bound_route_in_uow.
No alternate owner/context DTO, optional dependency or test-only production seam.
The budget writer does NOT implement these route methods; all tests UNEXECUTED
and may only be collected after the future route implementer stages prerequisites.

Prepare a bounded core matrix, not the entire later workflow/receipt/cleanup:

- Real route source + new index + current CAS atomic success; exact source bytes,
  key, reservation/turn/session, revision2->3, same reserved/vfalse/cleanupfalse;
  original commit AND complete exit precede cursor delivery.
- Real fault after source INSERT and before/at status/index CAS; complete DB and
  source/index/current rollback and unchanged r; exact rowcount-zero paths.
- Actual adapter same-owner rollback continuation preserves full bytes/IDs/time,
  uses the identical authentic token in a distinct original UoW, and never repeats
  reservation/policy/UUID/clock preparation. No new token from latest SQL.
- Independently valid changed canonical inputs under same IDs (times with valid
  lifetime, idempotency, policy/review/citation values, cap, commitment, admission
  or subject/generation fields) reject before INSERT against sealed original.
  Do not count invalid contract construction as writer rejection. Wrong/copy
  token, wrong record/task/facet, changed IDs/revision likewise reject.
- Genuine committed adapter continuation is read-only: exact canonical result and
  key/r+1/source/index agreement; no claim/bind/ack/INSERT/revision change. Missing,
  changed or removed source/index rejects without backfill/recreation. Equal
  preexisting source cannot be adopted by first-write path even if bytes agree.
- Generic unsealed bind_route issuance rejects. Superseded/closing/post-plan or
  wrong-body lookup rejects; if close tests use _NoResources, drain actual cleanup
  in finally and never claim successful cleanup/terminal completion.
- Same input after expiry or genuine budget abandonment/release cannot authorize
  new route insertion. Preserve exact unchanged retry inputs; do not reprepare.

Do not duplicate the parallel budget shell fault matrix. Enumerate remaining
required route shell/claim-close/lost-delivery, policy outcome-specific abandonment,
full production forwarding/composition and predecessor0022 migration tests in
the report if not implemented here. Those remain mandatory for the route writer.
No fake Db can stand in for actual transaction or financial proof. Negative SQL
corruption is permitted only as an explicit rejection fixture, never as positive
source provenance. All task/barrier/fault teardown is finally-drained.

Report `.superpowers/sdd/search-status-route-tests-preparation-report.md`: exact
source-counted cases (UNEXECUTED), helper assumptions, any interface gap, remaining
gates, SHA-256 and full-context new-file patch. Return under15 lines and release
file ownership to root. Root will review before future implementer handoff; this
does not change active budget scope, full Task3/Phase1 or any standing hold.
