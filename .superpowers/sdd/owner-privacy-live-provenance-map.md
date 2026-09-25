# Owner Privacy live provenance map — 2026-09-21

## Scope and bottom line

This is a read-only source inventory for the next owner Privacy view. It does
not select the seven-effect product mapping, add a reader, or authorize a
schema, endpoint, or UI change.

The current authority can deterministically derive the exact activation
receipt ID and job ID for its current generation. Those two IDs are useful as
a **current-process locator** when the process epoch is fresh and unique, but
they are not by themselves durable proof of process epoch or household
ownership:

- `PrivacyClosureSeed` derives the IDs as UUIDv5 of
  `(process_epoch, "activation-receipt:<generation>")` and
  `(process_epoch, "post-response-job:<generation>")`; the authority exposes
  the same derivation through `receipt_id_for()` and `job_id_for()`
  (`apps/core/src/tuntun_core/services/privacy/authority_store.py:34-46,199-203`).
- The production builder defaults a new authority to `uuid4()` and generation
  1, so an ordinary fresh build derives IDs that do not select prior-process
  jobs. The same builder also accepts an injected `privacy_process_epoch`,
  however, and still resets generation to 1
  (`apps/core/src/tuntun_core/bootstrap/container.py:2269-2271,2310-2319`).
  Reusing that epoch therefore recreates the same generation-1 IDs (a
  cross-instance ABA). The schema neither records nor independently validates
  the epoch.
- The job primary key and activation-receipt ID are unique, and the row retains
  generation, so an exact rollback-only snapshot can reject a row unless both
  computed IDs and the current generation agree
  (`apps/core/src/tuntun_core/adapters/sqlcipher/models.py:16-22`). This is a
  strong locator check, not an authenticated derivation: no database field or
  constraint proves that either stored UUID came from the current epoch.
- No privacy job or component column carries `household_id`
  (`apps/core/src/tuntun_core/adapters/sqlcipher/models.py:16-43,94-119`). A
  matching current-process ID therefore cannot establish that the
  authenticated owner's household owns the row.

Consequently, the existing IDs can avoid a generation/latest selector and can
locate the current process's ordinary job without using `load()` or
`load_by_receipt()`. Current source does **not** establish the additional
invariants needed to call that row unconditionally current owner-household
provenance: unique epoch across authority instances and one installed
household bound to the same privacy runtime remain external assumptions.

## Exact live and durable facts already present

### Current authority and volatile close diagnostics

- `state_snapshot()` returns the immutable tuple-shaped authority observation
  `(process_epoch, closed, generation, raw_word)` from one native-word load
  (`authority_store.py:162-170`). Reopen uses both epoch and the exact raw word,
  so the same token detects reopen/reclose drift within the live authority
  (`authority_store.py:191-197`).
- `close_and_capture()` returns the native monotonic close tick with the
  closure seed; it returns no UTC wall time (`authority_store.py:205-220`). The
  supervisor retains only the most recent `last_closed_at` and `last_deadline`
  as process-local floats (`services/privacy/supervisor.py:136-161`). They are
  neither keyed by receipt/generation nor durable, and cannot populate a UTC
  history after restart.
- `PrivacyActivation` carries only `source` and optional `turn_id`
  (`packages/contracts/src/tuntun_contracts/privacy.py:9-11`). The separate
  `StopSignal.occurred_at` contract is not part of this activation/job path
  (`packages/contracts/src/tuntun_contracts/reachy.py:83-86`).

### Durable job facts

- The draft persists exact job and receipt IDs, generation, source/turn,
  initial receipt state, close/edge flags, the canonical initial missing-ACK
  set, recovery state, and `created_at`
  (`services/privacy/post_response_jobs.py:80-116`). The worker samples that
  `created_at` when it offers the post-response draft, after the supervisor's
  bounded ACK attempt, not at the native close
  (`workers/privacy_post_response_worker.py:317-335`).
- The durable row additionally exposes processing state, lease state, attempt
  count, three reconciliation booleans and downstream receipt IDs, and the
  all-work `completed_at` (`services/privacy/post_response_jobs.py:119-144`).
- Components exist only for codes in the activation's initial
  `missing_ack_codes`: `insert_once()` loops over that tuple and inserts those
  rows, then commits the job and component set together
  (`privacy_post_response_job_repository.py:536-623`). Each such row can carry
  a downstream receipt ID and `completed_at`
  (`services/privacy/post_response_jobs.py:245-253`).
- The three job-level effect markers (`transport`, `budget`, `audit`) store a
  boolean and downstream receipt ID but no effect timestamp
  (`adapters/sqlcipher/models.py:34-43`).

These facts support truthful statements about the initial response, which
initially-missing components later committed, whether each of the three worker
markers committed, and when the whole job committed complete. They do not
produce a full physical-effect timeline.

### Process-local finish registry

The computed current receipt ID can also address the finish registry without a
database write. `query(receipt_id)` returns the published immediate activation
receipt, while `wait_finished(receipt_id)` waits for the corresponding finish
barrier (`services/privacy/finish_registry.py:69-90`). That receipt exposes the
initial state, missing set, generation, close/edge flags, source, and recovery
state, but no wall times or job ID (`services/privacy/supervisor.py:25-35`).

This is a live convenience hook, not history or durable provenance. The
registry is process-local, has no current/latest selector, reports pending and
unknown with `LookupError`, and evicts a terminal entry when bounded capacity
is full (`finish_registry.py:16-27,32-67,78-90`). A missing entry can therefore
mean not yet registered, evicted, or another process epoch; it cannot prove an
inactive privacy state. The registry also adds no household binding.

## Immediate ACK versus late/adopted ACK

1. After native close, the supervisor starts one task for each of the canonical
   nine ACK components before its tail deadline. Every request is bound to the
   closure's deterministic job ID, authority generation, component, derived
   idempotency key, and optional turn ID
   (`services/privacy/supervisor.py:267-295`; request construction is defined at
   `services/privacy/component_reconciliation.py:67-106`).
2. The component reconciler validates every port result before returning it
   (`component_reconciliation.py:248-260`). For tasks that finish inside the
   response window, the supervisor validates the receipt again and records
   only a boolean in its local `acknowledged` map
   (`supervisor.py:299-307`). Valid immediate ACKs are omitted from the durable
   missing set; their downstream receipt IDs and completion times are discarded.
3. Still-pending tasks are adopted by the worker under
   `(activation_receipt_id, component)` before the response receipt is formed
   (`supervisor.py:308-329`). The supervisor's `finally` also attempts adoption
   of any task that remained unfinished through another exit path
   (`supervisor.py:363-376`).
4. When the durable job is claimed, the worker asks SQL for only pending
   component rows, reconstructs the exact request from the durable job, and
   either awaits the adopted task under `asyncio.shield()` or calls the
   reconciler again (`workers/privacy_post_response_worker.py:522-568,661-662`).
   A failed adopted task is forgotten so a later retry can perform a fresh ACK
   (`privacy_post_response_worker.py:609-619`).
5. Before persistence, the worker again validates job ID, component,
   generation, idempotency key, downstream receipt type, and (for Reachy) the
   turn-bound complete safety receipt
   (`privacy_post_response_worker.py:625-640`;
   `component_reconciliation.py:144-180`). The repository then repeats the
   job/generation/idempotency scope checks, requires the exact component row
   and a live fenced claim, stores `completed_at`, and commits
   (`privacy_post_response_job_repository.py:836-926`).

Thus `privacy_post_response_component_jobs.completed_at` is a real durable
late/retry marker for a component that was missing from the immediate receipt.
It is sampled by the worker immediately before the SQL mark call and denotes
the marker commit boundary, not necessarily the downstream device's physical
completion instant. There is intentionally no corresponding row or timestamp
for a component that ACKed immediately.

## Reconciliation markers and SQL commit boundaries

- For `transport`, `budget`, and `audit`, the worker validates the returned
  effect receipt against job ID, effect name, generation, and idempotency key.
  It additionally revalidates the live reconciliation scope before marking
  transport and budget (`workers/privacy_post_response_worker.py:620-652`;
  receipt checks at `services/privacy/post_response_jobs.py:193-214`).
- Each effect update is fenced by the live claim and committed separately, but
  the update writes no wall time
  (`privacy_post_response_job_repository.py:935-1008`).
- Job completion is a final fenced transaction. It requires all three effect
  flags, no pending components, and the exact completed component set matching
  the initial missing set; only then does it store `completed_at` and commit
  (`privacy_post_response_job_repository.py:1015-1101`).
- Startup first performs a global reconciliation, then drains every durable
  outstanding job before readiness (`bootstrap/lifecycle.py:593-630` and
  `workers/privacy_post_response_worker.py:1020-1033`). Durable jobs from an
  old process are therefore recovery work, not automatically the current
  authority activation. The worker even issues their transport/budget scope
  against its current authority observation while preserving the old job's
  identity (`workers/privacy_post_response_worker.py:528-543`).
- A global sweep validates every nine-component and three-effect receipt and
  performs a final exact-scope check, but on success it only removes an
  in-memory attempt and increments process counters
  (`privacy_post_response_worker.py:866-1011`). It writes no job/component row,
  no completion timestamp, and no durable current-generation observation.

The existing `load()` and `load_by_receipt()` functions are not safe GET
projectors: malformed rows trigger quarantine followed by commit
(`privacy_post_response_job_repository.py:631-685`). They also parse component
rows but do not assert that the loaded component set exactly equals the job's
initial missing set; that stronger invariant is checked at insertion and final
completion (`privacy_post_response_job_repository.py:603-621,1035-1066`). A
strict owner GET therefore cannot call these helpers and claim rollback-only
behavior. The useful existing read substrate is the UoW/raw SQL transaction;
the repository's public exact-ID helpers are mutation-capable.

## Locator risk assessment

| Risk | Current source fact |
| --- | --- |
| Ordinary fresh process | Default `uuid4()` epoch makes current computed IDs distinct from retained old-process rows. Exact job ID + receipt ID + generation is a precise locator under this condition. |
| Reused epoch / cross-instance ABA | The public production builder accepts an injected epoch and starts every new authority at generation 1. Reuse can select a prior instance's exact row. No row column distinguishes the two instances. |
| Same live authority ABA | Exact `(process_epoch, generation, raw_word)` observation and exact-word reopen prevent accepting reopen/reclose drift on the same authority when revalidated. Comparing only generation or `closed` would not provide this protection (`authority_store.py:162-197`). |
| Authority replacement | IDs cannot distinguish a replacement authority created with the same epoch and generation. Container composition normally shares one authority object across boundary, worker, and supervisor (`bootstrap/container.py:2993-3037`), but the database cannot prove object identity. |
| Foreign household | Neither deterministic ID input nor durable job data includes household. Optional `turn_id` is absent for some activation sources and is not a household binding. |
| Malformed matching row | Schema uniqueness prevents ambiguity, and row projection rejects many malformed UUID/type/state/timestamp values (`privacy_post_response_job_repository.py:77-269`). A matching ID still must not bypass dual-ID, generation, component-set, receipt/timestamp coupling, and exact current-token checks. Existing `load*` both mutates on corruption and omits the exact component-set check. |
| Concurrent reconciliation | Component/effect/job markers commit in separate transactions. A snapshot is truthful at its transaction boundary; the authority's terminal exact-token revalidation does not by itself prove the durable row remained unchanged afterward. |

Accordingly, `receipt_id_for(current_generation)` and
`job_id_for(current_generation)` are sufficient to **address** one candidate
row without a latest-generation query. They are not sufficient alone to prove
fresh-process, household, or terminal durable-state provenance.

## Current production household boundary

- Owner read composition requires a concrete `household_id`; every SQL reader
  is constructed with it, and the passkey reader explicitly rejects a
  principal from another household
  (`bootstrap/owner_read_views.py:31-44,74-125,127-132`). Privacy remains the
  unavailable slot (`owner_read_views.py:134-145`).
- The privacy runtime builder accepts no household and creates its authority,
  repository, worker, and supervisor from the process-wide core UoW and
  reconciliation boundary (`bootstrap/container.py:2951-3038`). There is no
  exact household identity check between that runtime and owner read
  composition.
- `current_owner_authority` is keyed by `household_id`, so its schema permits
  one current owner per multiple households, not one row globally
  (`migrations/versions/0002_profiles_consent_enrollment.py:65-74`). Passkey
  login separately requires exactly one current owner at challenge time
  (`services/auth/owner_passkeys.py:160-180,1788-1810`), while ordinary session
  revalidation checks the presented principal/credential scope
  (`owner_passkeys.py:345-382,1684-1713`).
- The installed live-cloud context resolver also requires exactly one current
  owner and one Reachy device, in a rollback-only query
  (`bootstrap/installed_live_cloud.py:134-188,684-717`). That resolver is a
  guest live-cloud boundary; current source does not bind its resolved
  household into `PrivacyPostResponseProductionRuntime` or the owner Privacy
  reader.
- In application source, `create_owner_app()` is defined but has no production
  caller; current calls are test composition. Therefore an exact
  single-household owner/privacy application composition is not presently a
  source-established production invariant.

An externally guaranteed one-household installation could make a process-wide
privacy row operationally refer to that household. The current privacy and
owner composition sources do not establish that guarantee, so they do not
support concluding that household provenance is solved without additional
authority.

## Status facts that remain unavailable

Current sources do not provide:

- a durable UTC authority-close/revocation time, stop-request time, or response
  deadline time;
- timestamps or downstream receipt IDs for the immediate nine-component ACKs;
- individual completion times for transport, budget, or audit;
- a durable record or timeline for successful startup/periodic global sweeps;
- durable process epoch or household lineage for a job;
- a timestamp proving when the downstream physical stop occurred (including
  Reachy safety receipts, whose contract contains booleans and turn ID but no
  time at `packages/contracts/src/tuntun_contracts/reachy.py:68-73`);
- current post-commit physical state of a component, as opposed to the receipt
  that was validated and marked;
- an authoritative public controller/reason/message/timeline mapping from the
  nine ACKs and three job effects to the seven public effects; or
- a durable transition time for initial `active` versus
  `degraded_local_blocked`. The receipt has state and missing codes but no wall
  time (`services/privacy/supervisor.py:25-35`).

`created_at`, component `completed_at`, and job `completed_at` must therefore
retain their actual meanings: draft-offer time, late component marker time,
and all-work completion marker time. None is a safe substitute for the missing
authority or physical-effect event times.

## Actual blockers and terminal handles

1. **Epoch freshness is not durable.** Default construction is fresh, but the
   injectable/reusable epoch makes exact-ID lookup conditional and permits
   cross-instance ABA.
2. **Household ownership is not composed into privacy.** Owner readers are
   household-bound; the privacy runtime and rows are not, and the separate
   sole-owner gates are not wired as the privacy provenance boundary.
3. **Only initially-missing ACKs get durable per-component times.** Immediate
   success and global sweep success cannot be reconstructed into a complete
   generation timeline.
4. **Three durable effect markers lack individual times.** Only the final job
   `completed_at` gives an all-markers boundary.
5. **The finish registry is evictable process-local evidence.** A computed
   current receipt ID can retrieve the initial receipt only while its entry is
   retained; absence has no unique status meaning.
6. **Existing repository GET helpers are mutation-capable.** Corruption
   quarantine commits, so they are terminally unsuitable for a rollback-only
   owner GET.

Primary source handles:

- authority identity: `services/privacy/authority_store.py:34-46,162-203`
- immediate/adopted ACK split: `services/privacy/supervisor.py:257-378`
- process-local initial receipt: `services/privacy/finish_registry.py:16-90`
- worker late validation: `workers/privacy_post_response_worker.py:522-662`
- durable ACK/effect/final commits:
  `adapters/sqlcipher/privacy_post_response_job_repository.py:836-1101`
- schema/provenance limits: `adapters/sqlcipher/models.py:16-119`
- process-wide privacy composition: `bootstrap/container.py:2951-3038`
- owner household composition: `bootstrap/owner_read_views.py:31-159`

No tests were run: the task was bounded source analysis and the conclusions
above follow directly from the cited definitions and transaction boundaries.
