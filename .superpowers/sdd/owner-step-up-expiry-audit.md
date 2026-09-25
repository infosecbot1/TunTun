# Owner confirmation/PIN prepared-expiry audit — 2026-09-20

Historical finding, now repaired and independently accepted. See
owner-prepared-issuance-checkpoint.md for final327-test root verification and
owner-prepared-issuance-report.md for implementation and regression-test evidence.
The following is preserved as pre-repair audit evidence, not current defect status.

Read-only bounded audit of the follow-up recorded in
`owner-entrypoint-audit.md`. No production source or test was changed, no
network/dependency operation ran, and no real database, keys, or service was used.

## Finding

The follow-up is genuine. `ProductionOwnerPasskeyAuthService.confirm()` and
`verify_pin()` can issue an exact-action local-auth grant for a prepared mutation
whose persisted state is still `open` but whose validity window is either expired
or not yet active. This is independent of the asynchronous prepared-expiry cleanup
sweep.

This audit found an **issuance-boundary defect**, not an action-execution bypass.
The prepared-mutation repository and execution paths independently reject temporal
invalidity, and grants remain exact-bound. The observable bad result is nevertheless
real: an unusable confirmation/PIN grant can be persisted after the preparation has
ceased to be authoritative, and PIN verification may pay the memory-hard KDF cost
before doing so.

## Source evidence

- `apps/core/src/tuntun_core/services/auth/owner_passkeys.py:581-615`:
  `confirm()` samples `now`, validates the admin session once, obtains a binding via
  `_binding_for_prepared()`, rolls the transaction back, then independently calls
  `LocalAuthenticationService.start()` and generic `verify()`.
- `owner_passkeys.py:617-654`: `verify_pin()` has the same initial binding lookup,
  followed by `start()` and `verify_owner_pin()`.
- `owner_passkeys.py:1965-2012`: `_binding_for_prepared()` filters only by prepared
  id, admin-session id, idempotency key, and `prepared.state='open'`. Its query does
  not read or compare `prepared.created_at` / `prepared.expires_at`; it also does not
  read proposal time bounds.
- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py:1050-1058`
  defines the intended server-time rule: reject `now < created_at` with
  `prepared_mutation_not_yet_active`, and reject `expires_at <= now` with
  `prepared_mutation_expired`.
- `owner_auth_repositories.py:1236-1250`: `require_for_session(..., now=now)` applies
  those time rules. The passkey start and final assertion paths use it at
  `owner_passkeys.py:404-409`, `510-515`, and `537-542`; confirmation/PIN do not.
- `owner_auth_repositories.py:767-916`: cleanup changes an expired `open` row to
  `expired` and tombstones its key, but only when the reconciler runs. Therefore
  `state='open'` is not itself proof of time validity. Future-created rows are not
  cleanup candidates until their later expiry and so are an especially direct
  counterexample to relying on cleanup.
- Migration `0008_prepared_mutations.py:88-103` enforces UTC shape,
  `expires_at > created_at`, and state/nullable-field consistency, but does not make
  `open` dynamically depend on the current time (nor could a static CHECK do so).

## Boundaries already enforced

`LocalAuthenticationService` does enforce its own ceremony and subject boundaries:

- `start()` checks binding subject equality, active subject/current credential, and
  creates a server-clock 120-second challenge (`local.py:309-372`).
- `_verification_snapshot()` rejects a non-open or expired local-auth challenge
  before expensive verification (`local.py:670-693`).
- `_verify_snapshot_in_uow()` reacquires the final UoW, rereads the challenge using
  the final server time, requires the exact snapshot, rereads the current credential,
  and only then inserts a grant (`local.py:730-810`).
- `verify_owner_pin()` validates the exact admin session/current owner both before
  and after the memory-hard KDF; the final time is sampled after acquiring the final
  UoW (`local.py:402-439`). This closes admin-session expiry/revocation, owner epoch,
  challenge expiry, credential revocation/change, and transaction-lock-delay races.
- Grant consumption checks current subject authority, one-time consumption,
  `issued_at <= now < expires_at`, and exact binding (`local.py:569-603`).
- Passkey step-up separately revalidates the prepared record after WebAuthn
  verification and before inserting its grant (`owner_passkeys.py:530-575`).

Those checks do **not** close this finding. The local-auth challenge stores only the
`ActionBinding`, not the prepared row's validity window or identity as an authority
that `LocalAuthenticationService` later revalidates. `verify_owner_pin()`'s final
UoW checks the admin session, local challenge, credential, and owner, but never calls
`prepared_mutations.require_for_session()`. Generic `verify()` used by confirmation
does not revalidate the admin session either. Thus:

1. An already expired/future prepared row still marked `open` passes the initial raw
   lookup and can immediately yield a grant.
2. A prepared row that is valid at start but expires while PIN Argon2id verification
   or the final transaction lock is pending can also yield a grant, because only the
   local challenge and admin authority are checked at final issuance.
3. Confirmation has the same prepared-time race and a broader session race between
   its initial owner-service check and generic local-auth grant insertion.

## Existing test evidence and missing coverage

Existing concrete tests establish the pieces but do not cover the composed defect:

- `tests/integration/storage/test_owner_auth_persistence.py:1924-1950` proves
  `require_for_session()` rejects a future-created persisted record.
- `test_owner_auth_persistence.py:2192-2221` proves it rejects an expired persisted
  row even if cleanup has not changed its state.
- `tests/integration/identity/test_local_authentication.py:2200-2270` proves local
  challenge expiry is resampled after PIN verification and produces no grant.
- `test_local_authentication.py:2275-2395` and `2515-2660` prove owner/admin-session
  authority is revalidated after KDF and after final-UoW lock acquisition.
- `tests/integration/storage/test_production_owner_passkeys.py:1541-1642` proves the
  passkey path creates and consumes an exact-bound grant.
- `test_production_owner_passkeys.py:2799-2856` proves only the happy-path owner PIN
  binding and memory-hard credential behavior.
- There is no production owner-service `confirm()` test and no confirmation/PIN test
  for expired-open, future-open, or expiry during verification. A repository-only
  test cannot protect these entrypoints because they currently bypass the repository.

Focused existing verification run:

```text
.venv/bin/pytest -q \
  tests/integration/storage/test_owner_auth_persistence.py::test_prepared_mutation_repository_require_replay_rejects_future_created_record \
  tests/integration/storage/test_owner_auth_persistence.py::test_prepared_mutation_repository_rejects_expired_require_replay \
  tests/integration/storage/test_production_owner_passkeys.py::test_owner_pin_step_up_uses_current_action_binding_and_memory_hard_pin \
  tests/integration/identity/test_local_authentication.py::test_local_auth_owner_pin_revalidates_admin_session_after_kdf \
  tests/integration/identity/test_local_authentication.py::test_local_auth_pin_revalidates_challenge_expiry_after_final_uow_lock

5 passed, 1 warning in 3.95s
```

## Safest bounded next task

Repair only the owner prepared-action confirmation/PIN issuance boundary; do not
redesign local authentication or expiry cleanup.

1. Add production owner-service integration regressions parameterized over
   confirmation and PIN for an `open` expired row and an `open` future-created row.
   Assert the call raises the repository's temporal error (or a deliberately mapped
   stable owner-step-up error) and that no local challenge/grant is persisted.
2. Add a PIN race regression that starts with a valid preparation, advances the
   trusted clock past `prepared.expires_at` during the out-of-transaction KDF (and,
   ideally, one after final-UoW lock acquisition), and asserts zero grant. Add the
   analogous confirmation final-lock race without an expensive KDF.
3. Replace the initial raw temporal assumption with
   `prepared_mutations.require_for_session(..., now=now)` plus an explicit open-state
   requirement before deriving the binding. Keep exact prepared id, session,
   idempotency, and proposal/binding checks.
4. Revalidate that same prepared scope with a freshly sampled server time **inside
   the final local-auth grant transaction, before `_insert_grant()`**, for both owner
   confirmation and owner PIN. A post-return owner-service check is insufficient
   because it would leave a persisted unauthorized grant. Prefer a narrowly named
   prepared-owner verification entrypoint/internal final-UoW validator over weakening
   generic adult confirmation semantics or adding an untyped callback.
5. While touching the repository contract, make the intended open-state rule
   explicit (either a `require_open_for_session` method or an exact state check at
   both call sites); current `require_for_session()` enforces identity/time but does
   not itself reject a non-open record.

The acceptance boundary is: no confirmation/PIN grant is inserted unless the exact
prepared mutation is `open`, `created_at <= final_now < expires_at`, belongs to the
same live admin-session/idempotency scope, and still names the challenge binding's
proposal in the same final transaction that inserts the grant.
