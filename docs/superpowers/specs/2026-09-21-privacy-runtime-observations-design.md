# Current Privacy runtime observations design

Date:2026-09-21. This is the producer prerequisite for the unfinished owner Privacy
page, not a replacement for its reader, UI, installed acceptance or full Phase1.

## Decision and scope

Use one bounded process-local observation store owned by the actual native
PrivacyAuthorityStore. Instrument actual construction, close/reopen, component
invocation and centrally validated acknowledgement. Share the store through
existing production composition. Preserve all authority, cancellation, response
deadline, accounting, audit and worker outcomes. No public DTO or route changes.

Alternatives considered:
1. Selected: shared authority-owned store and central ACK producer. One event owner
   covers immediate, adopted, retried and global work with exact captured scope.
2. Supervisor/worker separate aggregation: duplicates ACK ownership and misses
   direct authority transitions. Rejected.
3. Reconstruct during GET from durable jobs: cannot recover immediate ACK times or
   startup/close history and lacks process/household lineage. Rejected.

This is an internal instrumentation/composition choice under the user's small
design-change authorization. No new authority, deployment, dependency or durable
schema. Root main-read all source maps and producer integration analysis.
Initialization genuinely creates the canonical CLOSED native word. Capture its
time prospectively before publishing the authority object, with initial_closed
origin; never invent that time when attaching later. No activation, extra native
close, generation increment, receipt or fanout is created for instrumentation.

## Exact internal interfaces

New services/privacy/observations.py provides:
- PrivacyObservationStore(authority,clock), bound to one exact authority object.
- Frozen PrivacyRuntimeObservation with authority (exact native observation),
  origin (initial_closed, activation_close, verified_owner_reopen),
  authority_observed_at (datetime|None), observed_at (datetime|None),
  revision (positive int), clock_healthy (bool), closed_monotonic_ns (int|None),
  tick_failure_code (str|None), components (canonical tuple of9 optional records).
- Frozen PrivacyComponentObservation with exact request, requested_at
  (datetime|None), acknowledged_at (datetime|None), downstream_receipt_id
  (UUID|None). Request carries canonical component, job, generation,
  idempotency and turn identity. No physical-verification field.
- Opaque issuer-bound PrivacyObservationOperation and
  PrivacyObservationRequestHandle; callers cannot construct accepted handles
  by copying field values.
- record_authority(origin,observation,*,closed_monotonic_ns=None,
  tick_failure_code=None)->None.
- register_operation(*,origin,job_id,turn_id,observation)
  ->PrivacyObservationOperation|None.
- operation_for_activation(*,job_id,generation,turn_id)
  ->PrivacyObservationOperation|None, lookup only.
- request_started(operation,request)->PrivacyObservationRequestHandle|None.
- acknowledgement_received(handle,request,receipt)->None.
- finish_operation(operation)->None, retires registration but keeps observations.
- snapshot()->PrivacyRuntimeObservation and revalidate(snapshot)->None.
- require_authority(authority)->None checks exact owner identity.

Authority constructor adds optional keyword observation_clock=None and read-only
observations property. None preserves existing behavior without source creation.
Enabled construction creates and records the initial source. Native close records
the exact resulting word even on post-CAS tick/return fault. Successful reopen
records its OPEN word only after native success. No supervisor duplicate producer.

## Scope, boundedness and publication

Keep one current-token immutable snapshot,9winning component records and at most
3operation registrations: activation,startup_recovery,periodic_recovery. The exact
native token includes process epoch, closed flag, generation and raw word; exact
authority-object ownership additionally defeats replacement-instance ABA.

Reuse an exact live registration. A different operation occupying the same origin
slot cannot evict live work: decline new telemetry registration without changing
execution. Global terminal success retires its handle; partial/retry/adopted work
retains it. Activation registration remains available for genuine same-instance
current-token retries. Token replacement clears registrations and component facts.
Repeated exhausted close of the identical token does not overwrite its original
authority event or grant a different request family.

Every request handle captures the exact operation and request before the adapter
await. Completion must validate that same captured scope; never look up a new
generation on completion. Publication validates the exact receipt again or invokes
the existing strict matcher; no raw/generic/wrong-generation/incomplete Reachy
receipt can publish. An acknowledged component retains a winning invocation/ACK
pair from ONE request handle. Never mix timestamps from distinct invocations.
First valid acknowledgement wins for a component under the current closed token;
later pending retries cannot erase accepted evidence. Before any ACK, retain the
first known invocation. No growing event history or unbounded job map.

Use an internal nonblocking lock for bounded publication/snapshot ownership. Never
wait for telemetry lock contention; write paths drop an observation, reads return
unavailable. Sample the injected clock outside the lock, recheck exact native token
inside the publication critical section, and do no I/O/await/arbitrary callback
while holding it. Publication replaces an immutable snapshot. snapshot checks
native token before/after copying; revalidate requires exact retained snapshot
identity and the same authority token, so a same-generation update also invalidates
a prepared read. Do not change native atomic implementation or its lock-free rules.

## Clock and failure semantics

Require exact aware UTC datetime samples. Samples mean this process observed the
event at that time, not exact simultaneous CAS time or downstream physical time.
No ambient clock substitute, monotonic-to-UTC conversion, guessed deadline,
GET-time timestamp, timestamp clamping or persistent-row borrowing.
A raising/invalid/rollback clock marks the current timeline unhealthy and retains
unknown optional times. Clock health is sticky for that token and resets only with
a genuinely different authority token. Preserve a known authority timestamp; do
not rewrite it with a later sample. Clock health failure never means authority
closure failed. No failure object/raw message is retained.

All observation write hooks contain their own failures and cannot alter native
close/reopen, component success/error/cancellation, response or worker accounting.
Do not wrap the adapter await/receipt matcher in this diagnostic exception boundary.
Source construction failure leaves native policy intact; expose missing/unhealthy
telemetry truthfully, never successful fabricated observations.

## Actual integration

Supervisor registers one captured activation operation immediately after native
close and before its first await. Thread it through registry and no-registry finish
paths and per-component task creation. Preserve early deadline/last-resort behavior.

Central PrivacyComponentReconciler.reconcile adds optional
observation_operation=None. With the configured store, record invocation immediately
before the actual adapter call and publish ACK only after the existing matcher.
Observer None uses legacy calls, without signature inspection/TypeError retry.

Worker captures ONLY an existing activation handle from claim.job BEFORE awaiting
pending_components. Genuine later retries may emit new invocation/ACK facts;
persisted receipt loading/SQL marker/adoption itself cannot emit them.
A global attempt registers using the actual recovery receipt ID as job ID, turn=None,
exact native observation and source. Store the captured handle on the attempt and
reuse it for retries. Existing adopted coroutine keeps its original request handle.
No receipt/ID/generation-only lookup creates provenance. All current scope,
accounting, cancellation, idempotency, durable markers and counters stay unchanged.
There is no need for a global-accounting observation in this increment.

Production creates source at the existing authority constructor, using its existing
clock, then injects that identical source into reconciler, supervisor and worker.
Disabled composition creates no source and requires no new adapter.
Expose through authority.observations; do not change runtime's7required fields.

## Tests and acceptance

Test real native authority, real central matcher and real production graph, with
synthetic component ports/clock and existing private SQL fixtures only.
Cover initialization,no instrumentation default,normal close/reopen,post-CAS faults,
exhaustion,clock failure/rollback,contention,exact same-epoch replacement rejection,
bounded registrations,snapshot invalidation,paired invocation/ACK,invalid receipts,
immediate/adopted/retried completion,stale completion,old job identity,global retry/
partial failure,disabled production and shared source identity. Deterministic gates,
not sleeps, control races. Existing authority/worker/global/SQL tests remain intact.

Root runs connected regression, scoped Ruff/format/strict mypy, baseline preservation
and independent task/final reviews. No Git writes, installs, network/listeners,
browser, SSH/VPN, hardware/providers, real DB/Keychain/credentials or commissioning.

## Remaining actual delivery after this producer

The authenticated household/core-bound rollback-only reader, synchronous post-auth
snapshot finalizer, seven-effect projection, truthful English/Hindi owner display
and installed application remain required. Their design inputs are preserved in
owner-privacy-reader-design-options.md. No unavailable stub counts as their
completion, and no producer test proves physical/home/fullPhase1 readiness.

## Self-review

The four implementation tasks below own disjoint files after Task1 establishes the
API. No public schema/authority decision is delegated silently. Clock faults,
registration capacity and stale provenance have explicit outcomes; facts are never
promoted to physical verification. This producer is necessary real functionality
for the requested full Privacy page; that broader finish line remains unchanged.

