# Task3D — transactional approval event storage

## Current release override

FULL EXACT SOURCE/TEST RELEASE after independent authoring review6b127f and
M1/M2 test additions/static pass. Root read the entire authored test module and
report; two production beforecopies byte-verified057529. UI author explicitly
froze shared `services/actions/approval_evidence.py` at SHA256
`7e37c810a9c2cea80465055087a5e10942af82e59dfd86cc58ff8462c902d6fa`.
Root source search6d6de9 confirms no current production or assigned SQL-fixture
import of owner_approval_history; that module is still independently edited by UI.
Storage author may now edit exactly the repository, event port, new storage test
and report, execute its real SQL TDD/gates as the sole heavy SQL lane. Preserve
existing request behavior and the unchanged request-only protocol.

Authorize minimal real callable NotImplementedError scaffolds for the four
declared event methods solely to obtain the specified coherent positive RED;
then implement completely. Do not count fixture/AttributeError failures as RED.
Every exec response must immediately be saved/printed including session_id.
Poll exact yielded handles until terminal; quiet time is never terminal evidence.

The three-module pure C2 compatibility gate below remains HELD until UI declares
its remaining files frozen. Event/producer SQL gates and exact assigned statics
may run meanwhile; no source outside these exact paths may change. Any required
shared-domain change needs an explicit HOLD/release handshake first. This changes
execution sequencing only, not acceptance scope or final verification obligations.

## Authority and sequencing

This is an internal implementation increment of the adopted Task3, not a new
approval capability or a replacement for actual coordinator/closure hooks.
The full Phase1 goal remains unchanged. Root owns this brief and production
handoff. Initial release is TEST AUTHORING ONLY while Task3C2 owns its five
changing pure files. Do not import, collect, execute SQL, run tests/statics, or
edit production until root explicitly releases the stable graph and SQL lane.

Initial exact owned paths:

- NEW `tests/integration/storage/test_owner_approval_event_storage.py`
- NEW `.superpowers/sdd/owner-approval-event-storage-task-report.md`

Later production scope, not yet released:

- `apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py`
- `apps/core/src/tuntun_core/services/actions/approval_evidence_port.py`

No schema, crypto grammar, existing producer tests, other fixtures or writer
call sites may change in this increment. Preserve before-relative copies before
production release. Existing source/request acceptance remains a baseline, not
acceptance of future event changes. No Git writes, network, dependencies, real
keys/DB/robot/providers or installed services. Existing synthetic SQLCipher only
after release. Use apply_patch for edits.

## Read actual authorities

Read formal plan `docs/superpowers/plans/2026-09-21-owner-approval-read.md`,
Repository interface and Task3 sections; actual evidence domain and repository;
migration0022; existing producer test fixtures and their actual UoW ownership.
Read `owner-approval-action-event-hooks-root-adjudication.md` and the C2 verifier
brief for original acceptance versus later fulfillment and direct memory timing.
Storage is not permission to invent actual accepted transitions or grant proof.

## Public boundary

Keep all existing request methods unchanged. Add the already adopted exact
methods on ApprovalEvidenceRepository:

```python
def put_decision_in_tx(tx: UnitOfWorkProtocol, value: ApprovalDecisionEvidence) -> None: ...
def put_closure_in_tx(tx: UnitOfWorkProtocol, value: ApprovalClosureEvidence) -> None: ...
async def put_decision_in_uow(uow: AsyncUnitOfWorkProtocol, value: ApprovalDecisionEvidence) -> None: ...
async def put_closure_in_uow(uow: AsyncUnitOfWorkProtocol, value: ApprovalClosureEvidence) -> None: ...
```

Each async method makes exactly one run_sync call and returns None. No factory,
nested UoW, commit/rollback ownership, current clock/auth callback or custom model
return through the worker. Reuse existing real ApprovalEvidenceCommitments.
If a service port is needed for subsequent actual writers, add a narrow
ApprovalEventEvidencePort extending the existing request protocol with these
four methods; do not broaden existing request-only consumers or add speculative
reader/factory APIs in this increment.

## Required behavior

1. Revalidate exact frozen model/type (including forged fields). Load and verify
   the actual owning source + signed request with existing repository checks.
   Events require format1 and the exact existing request key, household and
   commitment. Never upgrade/backfill a format0 row, generate a request or accept
   a missing/malformed/cross-linked request in these methods. Real mutation hooks
   later skip legitimate format0 using their authenticated request check.
2. Enforce request.created_at <= reviewed_at < request.expires_at for decisions;
   closure.closed_at >= request.created_at. Do not add an observed/current clock.
   Preserve grant_consumed_at <= reviewed_at and action equality from the model;
   direct memory grant may precede request creation. The repository is not an
   authority verifier: actual service hooks must provide accepted transition,
   actual consumed context, source actor/target and support proof.
3. Enforce request-aware enrollment shape: enrollment_id is nonnull exactly for
   accepted identity.enroll, which is a local receipt event (claim None); it is
   None for every other action or memory decision. Direct memory actor must equal
   signed request target. Do not invent a deciding action or enrollment result.
4. Read all existing event slots for the exact request/version and authenticate
   each under its correct purpose, checking signed key/household/owning request
   commitment and request-relative times. Unknown/malformed slots or bad MAC
   fail even when a caller is retrying the other slot. No successful fallback for
   corrupt present evidence. Outer row and signed kind/identity must agree.
5. One insert-only decision slot. An exact identical decision retry is a no-op;
   a different original grant/time/actor/outcome/reference must fail without
   rewriting or adding anything. A valid prior decision is never replaced by a
   later closure. If both exist, closure cannot predate the original review.
6. One insert-only first closure slot. An identical retry is a no-op. A subsequent
   valid invalidation with a different cause/actor/time at or after the retained
   first closure preserves its original bytes. Earlier contradictory closure
   chronology fails. Validate incoming request linkage/times before treating it
   as a no-op; a bad incoming commitment must not hide behind an existing row.
   A new decision after an already retained closure is not a fresh approval;
   only replay of the existing identical decision may succeed. No overwrite,
   OR REPLACE/IGNORE blanket suppression, or event deletion.
7. Real source/request/event changes share the caller's owned transaction. Test
   rollback of a deliberate post-insert failure and cancellation of the actual
   async operation with drain/rollback, preserving unrelated state. No detached
   work or background task left live. No new restrictive support FKs.

Storage checks deliberately do not claim the actual writer integration, source
terminal-state comparison, or original-grant verification is implemented. Those
remain the concrete coordinator/memory/invalidation tasks. Do not invoke the pure
history verifier on intentionally pending source fixtures as if they represented
accepted production events; storage round-trips and full history are distinct.

## Required tests before production

Use real migrated private SQLCipher and real signer. Reuse the accepted producer
fixture and actual action/memory staging where helpful, without editing shared
fixtures. New test helpers are owned here. Cover both namespaces and all three
decision causes, plus all closure causes, with coherent valid fixtures first.

- Actual staged format1 request and real repository event round-trip through
  the real pure signer; action local/external and memory direct/action-backed.
- Identical retry leaves exact stored bytes; conflicting first decision fails.
- Original decision survives later first closure and repeated valid invalidation;
  incoming earlier closure and post-closure first decision fail atomically.
- Request corruption, marker0/marker1 missing request, wrong household/key/version,
  wrong owning commitment, wrong purpose/key/MAC, noncanonical payload and wrong
  outer kind each fail without partial mutation. Use schema-valid corruption or
  report actual schema rejection separately; no disabled FK/check constraints.
- Wrong/missing enrollment ID for identity.enroll; spurious enrollment ID on other
  events; direct target mismatch. No source-backed enrollment creation claim.
- Creation/deadline equality and before/after boundaries; a direct grant before
  request creation is accepted when otherwise coherent. Closure after expiry is
  retained rather than rewritten as a human decision.
- Existing corrupt opposite slot prevents insertion/retry. Preserve real immutability
  trigger; where deliberate corrupt rows are needed use permitted delete/reinsert
  within a rollback-only test, not UPDATE or dropped triggers.
- Actual same-UoW commit/rollback, injected post-insert failure, and asynchronous
  cancellation ownership. Count exactly one run_sync for the public async methods;
  never replace the real callback with success.

Once the graph/SQL lane is released, demonstrate genuine callable RED. A minimal
NotImplementedError method scaffold may be separately authorized solely for RED;
missing attribute/import/fixture failures are not the intended behavioral RED.
No placeholder can remain in accepted production.

## Planned verification after implementation/review

```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_event_storage.py tests/integration/storage/test_owner_approval_evidence_producers.py -q --tb=short
.venv/bin/pytest --noconftest tests/unit/actions/test_approval_evidence.py tests/unit/api/test_owner_approval_history_snapshot.py tests/unit/api/test_owner_approval_history_verifier.py -q --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py apps/core/src/tuntun_core/services/actions/approval_evidence_port.py tests/integration/storage/test_owner_approval_event_storage.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py apps/core/src/tuntun_core/services/actions/approval_evidence_port.py tests/integration/storage/test_owner_approval_event_storage.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-approval-event-storage-mypy apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py apps/core/src/tuntun_core/services/actions/approval_evidence_port.py
```

Report exact authored hashes; later RED/GREEN commands, handles and terminal
outputs; final exact hashes and actual limitations. Independent review and fresh
root verification precede source/offline acceptance. This component does not
close Task3, the approval GET, home readiness or Phase1.
