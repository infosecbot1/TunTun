# Owner Privacy GET source map — 2026-09-21

## Scope and current endpoint

This bounded inventory for production `GET /api/v1/privacy` builds on
`owner-read-source-map.md` and `owner-operational-read-readiness-2026-09-21.md`;
it does not reopen accepted operational work or select a final design.

- The public route and DTO already exist. The route is registered with
  `PrivacyView` at `apps/core/src/tuntun_core/api/routes/owner_reads.py:426-431`;
  its handler uses the generic exact-model helper at lines 191-197. `PrivacyReader`
  remains an async context-to-`PrivacyView` callable
  (`apps/core/src/tuntun_core/api/owner_reads.py:81-87,158-159`).
- Production deliberately supplies `unavailable`, not a fabricated view, at
  `apps/core/src/tuntun_core/bootstrap/owner_read_views.py:134-145`. The builder
  accepts no privacy read bundle (`:31-44`), while its two operational bundles must
  share the exact boundary and privacy-authority object (`:47-66`).
- The DTO has four states: `inactive`, `active`, `degraded_local_blocked`, and
  `failed_local_authority` (`api/operational_dtos.py:35-38`). Active/degraded views
  require the ordered seven-effect registry, current closed authority, and a
  truthful canonical nine-component acknowledgement set (`:213-264`). Each effect
  requires a generation and authority-revocation time, with optional stop,
  acknowledgement, physical-verification, and deadline times (`:181-210`).

## Available production facts

- `PrivacyAuthorityStore.state_snapshot()` supplies an immutable process epoch,
  closed flag, generation, and exact raw atomic word, suitable as a same-process
  identity/revalidation token (`services/privacy/authority_store.py:94-100,162-170`).
  Reopen compares that exact observation (`:191-197`). It does **not** retain a wall
  time for close or reopen; `close_and_capture()` returns only a native monotonic tick
  (`:205-220`).
- With privacy post-response enabled, the container creates one authority
  (`bootstrap/container.py:2291-2300`) and one runtime containing authority, finish
  registry, SQL repository, component reconciler, worker, supervisor, and lifecycle
  (`:2917-2995`). It exposes that exact authority to the accepted Reachy/access and
  offline source bundles without observing it (`:2194-2221`).
- An activation receipt carries receipt ID, authority generation, closed/edge flags,
  state, canonical missing acknowledgements, and recovery state, but no wall-clock
  effect times (`services/privacy/supervisor.py:25-35,318-341`). The process-local
  finish registry can query only by known receipt ID and evicts terminal entries;
  it has no current/latest query (`services/privacy/finish_registry.py:16-27,58-84`).
- Durable jobs retain receipt ID, authority generation, source, receipt state,
  closed/edge flags, missing acknowledgements, created/completed times and three
  reconciliation results (`services/privacy/post_response_jobs.py:80-144`). Durable
  component rows retain completion time only for rows that exist (`:245-253`). The
  schema has neither `household_id` nor process epoch
  (`adapters/sqlcipher/models.py:16-43,94-119`).
- Worker health reports backlog, durable-state-known/corrupt, and stalled-cycle facts
  (`workers/privacy_post_response_worker.py:246-276`). Those are operational health,
  not proof of a current activation or any individual public effect.

## Facts unavailable from current sources

1. No source resolves the **current authority generation** to a durable activation
   row. The repository exposes exact-ID `load()`/`load_by_receipt()` only
   (`adapters/sqlcipher/privacy_post_response_job_repository.py:631-685`); there is
   no current-generation/latest selector. Those methods also quarantine corrupt rows
   and commit (`:647-650,680-683`), so they cannot be reused by a strict GET-only,
   rollback-only projector.
2. The seven public effect IDs (`api/operational_dtos.py:39-67`) do not correspond to
   either the nine acknowledgement components (`services/privacy/component_reconciliation.py:11-33`)
   or the three durable worker effects `transport`, `budget`, `audit`
   (`services/privacy/post_response_jobs.py:14-30`). No authoritative mapping supplies
   each public effect's controller, reason/message, state, or timeline.
3. Authority close/reopen wall time, stop-request time, and deadline wall time are not
   stored. Immediate successful acknowledgements are represented in the activation
  receipt without completion timestamps; component completion times do not establish
  all seven effects' physical verification. `created_at` is sampled
   when the worker draft is offered (`workers/privacy_post_response_worker.py:286-304`),
   not when the native authority transition occurred.
4. Runtime absence cannot truthfully select `inactive` versus
   `failed_local_authority`; the DTO has no `not_configured`/`unavailable` state.
   Worker health likewise cannot be promoted into an activation success state.
5. The browser validator checks exact keys and canonical effect order, but only checks
   timestamp fields as strings and does not enforce the Python state/flag,
   acknowledgement-order, or effect-progress invariants
   (`apps/admin/src/api/owner-console-client.ts:2574-2617,2657-2676`).

## Authority, identity, and freshness requirements

- Reuse the exact `ProductionOwnerPasskeyAuthService`, household check, and
  rollback-only UoW pattern. The current route's generic helper awaits the
  reader, then revalidates owner context (`api/owner_reads.py:333-346`); this protects
  response authorization but does not prove the privacy observation remained current.
- A truthful closed-state read needs the exact authority token
  `(process_epoch, generation, raw_word)` captured with the durable projection and a
  terminal exact-token check after the route's final owner-authority await. Comparing
  booleans or generation alone would accept reopen/close or process replacement.
- Durable rows can change during reconciliation. The eventual contract must say
  whether the response is a timestamped transactional observation or must also prove
  the durable row unchanged at return. Do not expose internal tokens on the wire.
- Because durable rows are unscoped, production must rely on an explicit installed
  single-household boundary or add household scoping, not infer it from authentication.

## Minimal cohesive implementation/test surface

- Add a no-I/O `bootstrap/owner_privacy_sources.py` bundle and matching container
  factory; validate exact types and preserve existing boundary/authority identity.
- Add a dedicated rollback-only projector (for example
  `adapters/sqlcipher/owner_privacy_views.py`) with a non-mutating current-generation
  SQL snapshot. Do not call repository paths that quarantine/commit.
- Wire it through `bootstrap/owner_read_views.py` and `bootstrap/owner_mutations.py`.
  If terminal privacy-token revalidation needs a frozen internal envelope, confine the
  internal type/helper changes to `api/owner_reads.py` and
  `api/routes/owner_reads.py`; keep `PrivacyView` and the public wire unchanged.
- Add source tests for no I/O and exact identity; storage tests for generation matching,
  missing/stale/corrupt rows, rollback-only behavior, races, and household policy;
  HTTP tests for auth and close/reopen drift. Extend `test_owner_read_composition.py`, container/guest
  builder fixtures, `test_owner_operational_dtos.py`, and the admin client test only
  where their existing contracts are affected.

## Decisions still required before implementation

1. Define disabled/missing-runtime and authority-read-failure mappings among
   `inactive`, `failed_local_authority`, and HTTP 503; current sources cannot decide.
2. Define the authoritative seven-effect-to-nine-ack/three-reconciliation mapping,
   including controllers/messages and every required timestamp. Existing facts are
   insufficient to emit any active/degraded seven-effect registry without invention.
3. Define `updated_at`: authority transition time, latest durable transition, or an
   explicitly named observation time. `clock.now()` must not masquerade as an old
   privacy transition.
4. Decide whether durable privacy history is process-wide single-household state or
   requires schema-level household/process-epoch scoping, and whether a response is a
   transactional observation or terminally current across reconciliation changes.
