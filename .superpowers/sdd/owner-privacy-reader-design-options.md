# Owner Privacy reader binding — root design input

Date:2026-09-21. Read-only source analysis plus design direction; no producer,
reader, mutation or installed application implementation yet.

## Verified existing seams

- bootstrap/owner_read_views.py accepts household_id and exact AsyncUnitOfWorkFactory,
  builds actual ProductionOwnerPasskeyAuthService-backed readers, and leaves
  privacy_reader unavailable. Its existing offline/Reachy sources must share the
  exact OwnerApiBoundaryConfig and PrivacyAuthorityStore.
- bootstrap/owner_mutations.py passes those same sources and factory into the read
  builder. It does not compose a Privacy activation/deactivation implementation.
- PrivacyPostResponseProductionRuntime currently retains authority, reconciler,
  worker, supervisor, registry, repository and lifecycle, but no household.
  The core owns the exact SQL factory used by PrivacyReconciliationBoundary,
  budget guard, provider repository and reconciler. The boundary already validates
  this full graph (reconciliation_boundary.py:135-213).
- services/auth/owner_passkeys.py:1788-1810 demands one eligible current owner
  during login. require_current_in_uow revalidates the presented owner/session,
  not global single-household exclusivity by itself.
- api/owner_reads.py:296-333 already has a specialized synchronous finalization
  seam for offline status AFTER the final awaited owner revalidation. The generic
  helper at:334-348 returns its earlier model after that await without a terminal
  native observation check. Privacy must use an equivalent specialized finalizer.
- adapters/sqlcipher/owner_offline_views.py supplies the existing pattern:
  exact context/household checks, rollback-only authorization transactions,
  clock/session checks, immutable source identity and snapshot revalidation,
  single-use finalize guard. Do not weaken its unchanged behavior.

## Alternatives for household provenance

1. Recommended internal direction: project CURRENT process-wide privacy status
   only through an exact installed-core source bundle. Bind the same core SQL
   factory, native authority, observation store and owner API boundary. Require
   the currently authorized household to be the sole eligible installed owner
   in that same factory's rollback-only transaction. Recheck this at every async
   authorization boundary and the exact runtime snapshot after final auth.
   This is current global service state, not a claim that a historical job belonged
   to that household. Do not read or infer lineage from retained privacy jobs.
2. Add household/epoch lineage to durable privacy jobs and model durable history.
   Larger migration/history/authority surface; unnecessary for current-process
   status, and still cannot recover discarded immediate event times.
3. Pass household_id alone alongside any authority instance.
   Insufficient: the scalar does not prove it is the installed graph or same SQL
   store, and permits accidental cross-core composition.

The recommendation does not create a new credential or authorization path.
Existing owner authentication remains authoritative and composition mismatches,
missing/ambiguous household state and snapshot drift yield the existing unavailable
read outcome. No multi-household support is introduced. A final spec must explicitly
distinguish current runtime state from household event history.

## Publication direction

Prepare an immutable result from real producer observations after rollback-only
authorization. The route revalidates the owner, then synchronously consumes a
single-use internal finalizer. Revalidate exact source object identity, native
epoch/raw word/generation, producer snapshot/version and session clock. Do not
await again before strict reconstruction of PrivacyView/nested rows.

Use actual producer time for updated_at, not request time. Treat missing producer
evidence and clock faults as unavailable rather than failed local authority;
telemetry failure does not prove native closure failed. No SQL load() helper that
can quarantine/commit belongs in this GET. No cached success across generations.

Required connected tests: real production owner auth and synthetic SQLCipher;
zero/multiple/foreign current households; source/core/factory mismatch;
reopen/reclose or producer update during the final auth await; finalizer replay;
clock rollback/expiry; GET leaves DB unchanged; all inactive/closed registry cases.

## Startup timestamp adjudication

Root challenged an overly strong inference in the observation-options analysis.
Native Word_init atomically establishes CLOSED at construction; require_open uses
that same canonical word. Subsequent close is permitted even if already CLOSED,
and its existing native timestamp is itself sampled immediately after CAS.
The normative registry does not require an earlier OPEN state or exact
nanosecond-simultaneous UTC measurement.

Therefore prospective instrumentation at actual authority construction can retain
an initial_closed origin and its immediately sampled UTC event time. This is
distinct from attaching an observer later and inventing a past construction time.
No synthetic activation receipt, generation increment, ACK, fanout, or physical
verification is needed merely to record initialization. The internal producer can
record this origin now without changing any public DTO. The final projection
must label initialization clearly and preserve unknown/fault behavior.

Read owner-privacy-observation-design-options.md including its appended source
clarification. Its earlier classification as necessarily a major design question
is superseded by that clarification, not a user-approval blocker. No major public
schema or authority change is selected here.

## Remaining design work before code

Write the cohesive producer/projection design and exact task plan: bounded
observer publication under concurrency, captured operation handles for current
activation and global attempts, canonical seven-effect projection and translated
absent-capability/independent-continuation disclosure. Keep validated component
acceptance distinct from transport/accounting completion and physical verification.
Do not implement a permanent unavailable stub as the finished Privacy page.

The accepted validation increment remains untouched; its10-path accepted manifest
and all27global hashes are verified. FullPhase1 remains active,13/19owner readers.

