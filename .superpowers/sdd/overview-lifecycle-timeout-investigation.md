# Overview lifecycle 4096-boundary timeout investigation

Source-only diagnosis; no Python/import/runtime/statics/source edits performed by this agent. Systematic-debugging evidence-first procedure used. Target pin: `0456a9fcccfe40e9a7235861934fccb09de691fa50b8a50a735492cb38cc4ff9`.

## Evidence and current conclusion

- ROOT's retained focus terminal `9279a9` reports 1 failed / 12 passed: only `test_internal_inspection_boundary_is_4096_not_public_pending_bound[identity_base]` reaches `owner_lockout_canonical_wait_timeout`. The failure is the outer ten-second aggregate worker deadline, not an assertion mismatch or reported SQL integrity failure.
- ROOT's subsequent exact diagnostic `d175ea` reproduced exit 1, 15.91-second call. ROOT reports the eight-second faulthandler stack was inside actual `_operation_expiry → _stored_time → parse_utc_storage → utc_storage`, with main thread waiting in asyncio. The 4095-clone batch had therefore completed before that sample. A hypothesis that the worker was still blocked in executemany at eight seconds is contradicted.
- The initial stack alone did not establish whether projection exceeded ten seconds. ROOT subsequently measured phases in diagnostic `ffc48a`: seed 0.043 seconds; clone4095 fully closed in 0.572 seconds; bounded-read entry 0.2725 seconds; **the single bounded selector callback itself took 13.896 seconds**, from 0.84465 to 14.74094 seconds. Timeout settlement completed at 14.7429 seconds with no teardown error. Setup and repeated connection entry do not explain this failure; the indivisible production selector exceeds the unchanged ten-second limit by itself.
- ROOT removed diagnostic prints and restored exact target `0456a9fc` (`4d1c07` restoration check). No diagnostic instrumentation is part of the migration or an accepted implementation change.
- ROOT's pure non-native benchmark `e70706` measured the matching 16,384 strict timestamp parses with double formatting at 13.551 seconds, versus 53,248 UUID conversions at 0.054 seconds. The split benchmark `579df5` measured 4096 strptime calls at 0.0458 seconds versus 4096 strftime calls at 1.5803 seconds. These measurements identify canonical timestamp formatting as the dominant cost; they do not measure a corrected production selector or establish a passing native test.

## Exact source cost path

Current target lines 875–961: one tracked exercise contains five separate original lifetimes: (1) actual seed/commit, (2) clone4095/commit, (3) bounded4096 selector/rollback, (4) clone1/commit, (5) overflow4097 selector/explicit rollback. The original test had exactly this transaction/connection sequence, but synchronous clone helpers and unbounded test awaits were not enclosed in this new ten-second canonical aggregate.

The migrated clone helper has **two executemany calls per clone batch**, not 8190 coroutine round trips. It copies the same rows, filters the same writable columns using table_xinfo, generates the same three UUIDs per pair, constructs identical parameter lists, and returns None from its callback. UnitOfWork.exec_driver_sql forwards these parameters directly to its active SQLAlchemy connection (unit_of_work.py:162–167). AsyncUnitOfWork.run_sync wraps one callback dispatch and a None result; it does not traverse the local 8190 row dictionaries/tuples as a returned result.

Normal schema costs remain active:

- 0004_authentication: action proposal primary key and scoped unique constraint; receipts and claims each have unique proposal_id.
- 0008_prepared_mutations: primary key; unique (admin_session_id,idempotency_key) and proposal_id; session/state/expiry and external-pending indexes; FK/check validations.
- 0015_owner_action_sessions: proposal INSERT trigger performs an admin_sessions lookup by primary-key ID with household/subject equality. Its other triggers are UPDATE-only and are not invoked by these clone INSERTs.
- 0022 approval-evidence triggers concern evidence update immutability, not a new per-proposal recursive bulk insertion.
- 0026 adds retirement markers; no source evidence of a quadratic clone-insert trigger was found.

Do not treat this as a measured execution plan or claim indexes are the cause. No EXPLAIN/native schema query was run by this agent.

The engine uses NullPool. Each original reopens actual qualified SQLCipher; connection.py:506–530 performs keyed validation, WAL setup, and full cipher_integrity_check. This can contribute repeated entry cost after the bulk database grows. The diagnostic sampled projection, not connection entry, so repeated integrity work remains a possible contributor, not the demonstrated point of timeout.

At the bounded read, owner_overview_snapshots.py:267–299 loads at most4097 joined rows. For4096 it validates **every** operation before counting. Each open row validates thirteen UUID projections and four canonical timestamps. _stored_time calls parse_utc_storage, which uses datetime.strptime and a utc_storage roundtrip; _stored_time then performs another utc_storage roundtrip. Thus this exact case performs roughly16,384 timestamp parses and32,768 timestamp formatting checks, plus53,248 UUID conversions, before returning its small detached snapshot. This is intentional validation coverage; do not cache, stub, bypass, or trim it for this migration. At4097, inspection_limit is raised before per-row operation validation, so the two read phases have different CPU costs.

## Scheduling hypothesis rejected by measured phases

The initial conditional hypothesis was to separate tracked canonical workers only at existing completed transaction boundaries **if every complete operation fit ten seconds**. The measured 13.896-second selector disproves that prerequisite. ROOT rejected scheduling separation; no such change is proposed or applied. Do not split a live original or partition the production selector's validation loop.

Existing accepted metadata keyset seed scheduling is not a solution to this different measured bottleneck. All original row counts, one complete bounded selector call, transaction count, SQL, oracles, custody checks and deadlines remain requirements.

The single-selector seam is now confirmed. Do not move it into a synchronous call merely so the event-loop timeout cannot fire; owner_sync is an ownership tool, not a timing escape. Do not reduce4095/4096/4097 counts, break the clone commit, drop checks/indexes/triggers, pool native connections, raise deadlines, or fake release.

## Explicit new production-performance scope selected by ROOT

ROOT selected a separate small production proposal: remove only the duplicate utc_storage(result) canonical check and its now-unused import from owner_overview_snapshots.py::_stored_time. The actual parse_utc_storage implementation already performs the same utc_storage(parsed) comparison and rejects noncanonical strings before returning. Keep the overview helper's exact-string type gate and its TypeError/ValueError translation to owner_overview_time_invalid. This proposes eliminating repeated identical work, not removing the remaining canonical validation.

This is **new explicitly identified production scope**, not a hidden test-ownership migration edit. It requires its own complete proposal, independent review by family_composition, and ROOT's TDD sequence: a real roundtrip-call-count control plus canonical/malformed/type vectors before and after. No caching, parser implementation change, data reduction, time-budget increase, or broader optimization is included. This agent has neither implemented nor executed it and does not approve unseen final code.

Retain the original focus failure, exact diagnostic failure/settlement, phase measurements, pure benchmark records, and exact source restoration evidence. A reviewed optimization still requires fresh actual bounded-selector and containing native regression terminal results under the same accepted custody. Neither these measurements nor ROOT's scope selection mean the lifecycle migration is fully passing or complete.
