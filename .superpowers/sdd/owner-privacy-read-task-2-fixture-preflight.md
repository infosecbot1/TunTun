# Task 2 storage fixture and terminal-hook preflight

2026-09-21. Read-only; no tests or implementation. Read the Task 2 brief. Do not
import test_owner_offline_http or other Task 3-owned test modules in the new storage
module. No actively edited Task 1/4 file was read for this preflight.

## Minimal independent fixture

Use these stable existing dependencies:

- `tests/integration/storage/conftest.py:24` migrated_database: private migrated
  SQLCipher engine and cleanup. New storage test automatically inherits conftest.
- `tests/integration/storage/test_production_owner_passkeys.py:177` real owner and
  passkey seed, :244 principal, :415 admin session, :439 WebAuthn session authority,
  :104 _owner_service. The latter constructs the actual production service; with
  `local_authentication=None` it supports real require_current_in_uow. This is
  already proved by the existing test at :451. No HTTP login/DPoP is needed for
  direct OwnerPrivacyReader storage tests; Task 3 supplies HTTP proof separately.
- `tests/identity_support.py:148` task1_test_identity_keys and :167 static provider
  agree on key material. `build_task1_sqlcipher_uow_factory` configures real owner
  repository facades on the one factory. Do not create a second owner factory over
  the same engine after production construction.
- `tests/integration/privacy/test_runtime_observation_composition.py:114`
  _build_container accepts caller tmp_path, factory, clock, catalog, budget_evidence
  and enabled=True. It builds actual observed ProductionContainer with canonical
  deterministic ACK ports (:41), real local audit adapter (:103), private defaults
  and installed test runtime identity. This module is outside Task 3 ownership.
  Import its helper without importing its pytest fixtures or executing test bodies.
- `packages/testing/src/tuntun_testing/fake_clock.py:23` FakeClock provides both
  UTC now and monotonic. Start it at passkey_support._NOW (Sep 5), not the provider
  fixture's Aug 27 default. Use `PriceCatalog(prices=(), fx=None)` and a real
  BudgetEvidenceService on that same clock; no provider operations occur.

Recipe order: create exact shared clock/keys/factory; seed owner, credential,
principal/session/WebAuthn authority; construct observed production with that
factory/clock; construct real service with
`passkey_support._owner_service(factory, None, clock)`; construct one exact
loopback OwnerApiBoundaryConfig locally; obtain source through the accepted
OwnerPrivacyReadSources.from_production(production, boundary) factory; instantiate
OwnerPrivacyReader directly with all shared references and context. The production
accessor will be added by Task 3; the accepted underlying factory can supply this
Task 2 fixture without depending on that pending accessor or owner builders.

Boundary may use localhost:8787/http://localhost:8787, matching the direct passkey
service helper's relying party; no need to import HTTP constants from a Task 3
module. Existing owner seeded principal is valid for 15 minutes from Sep 5 12:00
UTC; expire by advancing that same clock. Use a local mutable UTC+monotonic clock
for backward/non-UTC faults if FakeClock's nonnegative advance prevents the case.
Set its valid initial instant before production construction so retained producer
event time and reader clock agree. Only fault the clock after capturing evidence
when testing rollback; don't make an accidentally future-dated owner fixture.

Do not start ProductionContainer or background lifecycle for basic source reads.
Constructor already retains initial_closed. Release its process lease in finally,
then await factory.aclose(), following producer construction tests :149–213.
For ACK projection use its actual component reconciler/supervisor through the
producer test's deterministic ports, not fabricated snapshots in storage tests.
Keep expensive auth/SQL setup in a local asynccontextmanager in the Task 2-owned
new module, not a helper shared with concurrently edited Task 3 modules.

## Exact deterministic hook points

Stable module: apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py.

| Boundary | Existing point | Safe test observation |
| --- | --- | --- |
| Factory lock wait | AsyncUnitOfWork.__aenter__ :302; await lock.acquire :316 | A separate same-factory holder signals ownership, then waits on an asyncio.Event. Start revalidate, mutate clock while waiting, release holder; reader must sample after acquisition. |
| Authorization awaits | Real service require_current_in_uow called by new combined assertion | Wrap the real method, await it, gate its return with events; do not replace result or bypass auth. Distinguish preparation from final validation with a hook enabled only after pending is captured. |
| Explicit rollback | AsyncUnitOfWork.rollback :405; await _terminal_call(sync.rollback) :408 | Wrapper awaits original rollback, then signals/waits or mutates source before returning. Transaction ended but UoW still owns factory lock. |
| Exit worker cleanup | AsyncUnitOfWork._finish_exit :276; await _terminal_call(sync.__exit__) :286 | Wrapper around __aexit__ gates BEFORE awaiting original exit, after explicit rollback. Mutate native/source during that gate; finalizer must not yet have run. Then await original so cleanup and lock release really execute. |
| Completed exit | AsyncUnitOfWork.__aexit__ :433–445 | Wrapper awaits original, records exit_done synchronously, returns with no further await. Reader finalizer runs after this record. |
| Ownership release | _release_terminal_ownership :258, lock.release :270 | Observe actual factory._active_owner None and no retained active SQL in finalizer; do not manually release/replace lock. |

Patch methods on exact AsyncUnitOfWork class, selecting only UoWs belonging to the
fixture factory (shared transaction-lock identity), or track the target instance
once final auth enters. Do not replace factory with a proxy/subclass or UoW with
a fake: source and service identity guards must remain real. Save originals and
await them. Gate only the final transaction, not fixture seed/preparation cleanup.
Special methods resolve on class, so monkeypatching a single instance __aexit__
does not intercept async-with. Keep targeted class hooks within monkeypatch scope.

For queued-contender ordering: after final rollback, hold the final exit wrapper
before original cleanup; start a contender task that signals just before entering
the same factory, then waits on its lock. Confirm that signal before releasing
exit gate. In the task executing pending.revalidate, call pending.finalize directly
on the next line without await and record finalized. Expected order is
exit_done -> finalized -> contender_acquired. A wait/await inserted by the test
between revalidate and finalize invalidates this scheduling witness. Capturing
source/native during the gated cleanup can independently prove drift rejection.

For an actual worker-thread cleanup gate, the stable synchronous UnitOfWork
__exit__ at unit_of_work.py:172 calls _terminate (:139), which closes the connection
at :152. Threading events are required inside that worker; signal the event loop
thread-safely and ensure release in finally. Prefer async exit wrapper for routine
tests; use worker gate only for the specific worker-cleanup interleaving witness.
Never call asyncio.Event.set directly from the SQL worker or wait on an async
event there. Do not call sync SQL connection APIs on the event-loop thread.

Rollback/close error tests should call original terminal operation then inject a
failure where possible, ensuring resources are actually closed while publication
is denied. Cancellation gates release in finally and await task cleanup, so a
blocked worker does not hang factory.aclose. Source mutation needs no SQL during
held lock. A second-owner SQL insertion belongs after preparation/before final
transaction or during ordinary route-auth test, not inside BEGIN IMMEDIATE held
by the reader (which would block). Additional owner uses fresh IDs: seed helper
uses fixed IDs and cannot simply be called twice.

## Named limits / no unproved claims

- The brief's mention of offline HTTP is precedent, not a necessary import. Stable
  passkey storage helper above supplies actual authority checks independently.
- This preflight did not execute the combined recipe; report any actual constructor
  or facade collision rather than weakening source binding. Production helper's
  default static identity keys match task1_test_identity_keys exactly.
- Factory same-event-loop ordering is testable; arbitrary external DB writes after
  rollback and native threads after final checks are not atomic HTTP guarantees.
- Reader-only transactions should produce no commits/writes/decryptions. Direct
  fixture seeding is outside that measured interval; eventual HTTP nonce/auth writes
  must not be counted as reader mutation.
