# Recovery composition test map

Date: 2026-09-20. Scope: read-only source audit for the bounded internal
`RecoveryService` production-composition slice. No tests, dynamic probes, native
frameworks, Keychain, provider/model calls, credentials, or hardware ceremonies
were run. The only authored artifact is this report.

## Recommendation

Put the new behavioral composition coverage in one new file:
`tests/integration/storage/test_owner_recovery_runtime.py`. That location receives
the existing `migrated_database` fixture from
`tests/integration/storage/conftest.py:23-39`. It migrates to Alembic `head`, opens
the file with `create_sqlcipher_engine`, yields its exact 32-byte synthetic key,
and disposes/removes the database files. This is real SQLCipher: the engine uses
the `sqlcipher3` DBAPI and `open_sqlcipher` at
`apps/core/src/tuntun_core/adapters/sqlcipher/engine.py:14-28`.

Do **not** use `tests.identity_support.migrated_sqlcipher_engine`: it creates a
`sqlite+pysqlite` engine at `tests/identity_support.py:3687-3695` and manually
applies selected migrations, so it cannot prove head-migrated SQLCipher
composition. The similarly named local fixture in
`tests/integration/identity/test_production_container_wiring.py:357-372` is real
SQLCipher, as is `tests.unit.privacy.sqlcipher_support.migrated_sqlcipher_database`
at `tests/unit/privacy/sqlcipher_support.py:30-49`; neither is needed if the new
test stays under `tests/integration/storage/`.

The test must construct the accepted production identity container, then obtain
all three services only from its result:

1. `keys = task1_test_identity_keys()` from
   `tests/identity_support.py:144-172`.
2. `factory = build_task1_sqlcipher_uow_factory(migrated_database.engine, clock,
   keys)`. This installs both identity and owner-auth repository facades at
   `apps/core/src/tuntun_core/bootstrap/container.py:3546-3567`.
3. `services = build_task1_identity_container(factory, clock,
   keys).identity_services`; the production container boundary begins at
   `apps/core/src/tuntun_core/bootstrap/container.py:3712`.
4. Use `services.authentication`, `services.local_presence`, and
   `services.recovery`. Do not instantiate `LocalPresenceService` or
   `RecoveryService` in this integration file. Always `await factory.aclose()` in
   fixture cleanup before the storage fixture disposes the engine.

This is the smallest test boundary that proves the new fields on
`Task1IdentityMutationServices` are usable with the real production UoW while
avoiding the unrelated full `ProductionContainer` provider, backup, timer, and
process-lease graph.

## Exact local helpers

Keep the helpers private to the new file; do not import private helpers from a
security test module.

- `owner_recovery_runtime` — an async fixture yielding a tiny frozen holder with
  `factory`, `keys`, and `services`, constructed exactly as above and closing the
  factory in `finally`.
- `_seed_owner(engine, now)` — copy only the three canonical rows from
  `tests/security/test_recovery.py:70-97`: one `households` row, one active owner
  `subjects` row with `authority_generation=1` and `version=1`, and one
  `current_owner_authority` row with `owner_generation=1`. Use the test `clock`'s
  current time rather than a second independent clock constant.
- `_binding(keys, *, idempotency_key=None)` — follow
  `tests/security/test_recovery.py:100-119`: create an exact owner-bound
  `ActionBinding` and compute `parameter_commitment` with
  `keys.action_parameters`. Use `backup.restore` for the normal atomic/binding
  cases. If the behavioral “not passkey” assertion uses
  `open_local_admin_session`, add `_access_binding(keys)` with
  `action_name="access.change"`, `resource_type="access"`, `resource_id=None`,
  and a commitment over `access_change_parameters("loopback", 1)`; those are the
  exact checks at `services/auth/local.py:600-632`.
- `_local_console()` — copy the synthetic accepted
  `LocalConsoleObservation` shape from `tests/security/test_recovery.py:132-139`.
  Passing this value directly to the composed `services.local_presence.issue`
  is the established synthetic boundary; it does not call a native inspector.
- `_provision_owner_factors(authentication)` — use
  `LocalCredentialBootstrapService.provision_credential` for one `pin` and one
  `recovery` `owner_admin` credential, following
  `tests/security/test_recovery.py:199-221`. The bootstrap seeder is explicitly
  offline/test-only at `services/auth/local.py:1559-1580`.
- `_pin_grant(authentication, binding, clock)` — use the real composed auth
  `start`/`verify` flow from `tests/security/test_recovery.py:224-242`.
- `_prepared_factors(services, binding, clock)` — a thin async helper that calls
  `_provision_owner_factors`, `_pin_grant`, and
  `services.local_presence.issue(_local_console(), binding)`, returning the PIN
  grant and signed presence receipt. It must not construct replacement services.
- `_factor_state(engine, pin_grant_id, receipt_id)` — query
  `authentication_grants.consumed_at`,
  `local_presence_receipts.consumed_at`, and active recovery-credential count,
  matching `tests/security/test_recovery.py:343-361`.

Use fixed UUID constants for household/owner and fixed non-secret synthetic PIN
and recovery strings, as the security test does at lines 49-56. Do not use
`_insert_pin_verified_grant`, `_insert_recovery_credentials`, or the KDF
monkeypatch from that file in the positive composition test: real bootstrap,
verification, and recovery-code matching are what connect the production auth
service to the production recovery service.

## Proposed tests

### 1. `test_owner_recovery_runtime_composes_exact_internal_dependencies_without_native_access`

Patch native entry points to raise `AssertionError` if invoked, then construct the
runtime. The useful sentinels are
`MacOSLocalConsoleInspector.observe`,
`MacOSLocalUserPresenceVerifier.verify`, and
`LocalPresenceKeychainAuthority.from_secret_provider`. The first two guard the OS
and fresh-console ceremony; the last guards a new Keychain read. Construction is
supposed to use the already-loaded `Task1IdentityKeyBundle` and the pure authority
constructor (`services/auth/local_presence.py:327-353`), not the provider loader.
Native observation belongs only to `MacOSLocalConsoleInspector.observe` at
`services/auth/local_presence.py:164-209`.

Assert exact identity, not merely types:

- `services.recovery._authentication is services.authentication`;
- `services.recovery._presence is services.local_presence`;
- both services' `_uow_factory is factory`;
- both services share the same `_clock` and `_audit` objects;
- their audit roots/key ids and the presence authority key id correspond to the
  supplied `keys.audit_payload` and `keys.receipt` material.

This catches accidental parallel factories, clocks, ledgers, secret-provider
loads, or independently constructed auth services. Existing backup composition
builds its local-presence service from the same key purposes at
`bootstrap/action_memory.py:331-347`; its native inspector is deferred inside the
receipt-source closure at lines 350-363. The extracted shared builder must retain
that property.

### 2. `test_owner_recovery_runtime_atomically_consumes_factors_denies_replay_and_is_not_passkey`

Seed the owner, provision the real PIN and recovery credential, obtain a composed
PIN grant and composed signed presence receipt, then call only
`services.recovery.consume(...)`.

Assert the returned grant is exactly bound to the supplied action, has the owner
subject, `AssuranceLevel.RECOVERY_VERIFIED`, source `"recovery"`, and at most a
120-second lifetime. In one read transaction assert:

- the PIN grant has `consumed_at`;
- the presence receipt has `consumed_at`;
- the matched recovery credential is inactive and has `revoked_at`;
- exactly one new recovery challenge/grant pair exists with
  `factor='recovery'`, `assurance='recovery_verified'`, and
  `assurance_source='recovery'`;
- both recovery audit action codes are present.

These are the transaction effects implemented together at
`services/auth/recovery.py:112-182` and the recovery-code mutation/grant insertion
at lines 349-429. The detailed accepted reference assertion is
`tests/security/test_recovery.py:391-479`.

Call the same composed recovery ceremony again with the same PIN grant, code,
receipt, and binding and require a `PermissionError`; then assert no second grant
was created. This proves ceremony replay denial through the composed runtime.

For the “recovery is not passkey” proof, prefer a behavioral assertion over a
rank-only assertion: use a valid `_access_binding(keys)` for the recovery
ceremony, then require
`services.authentication.open_local_admin_session(recovery_grant.grant_id,
binding, access_mode="loopback")` to fail with
`local_admin_passkey_required`. The production auth service checks the exact
source at `services/auth/local.py:600-657`, and the failed UoW rolls back grant
consumption. Also assert
`assurance_satisfies(RECOVERY_VERIFIED, PASSKEY_VERIFIED)` is false; recovery is
exact-only by `services/policy/assurance.py:14-17`.

### 3. `test_owner_recovery_runtime_denies_binding_substitution_without_consuming_factors`

Prepare all three factors for binding A. Derive binding B by changing only the
idempotency key (or another binding field), then call the composed recovery
service with the PIN grant and receipt for A but binding B. Require
`auth_grant_binding_mismatch` (PIN preflight) or, if the receipt mismatch is the
chosen ordering, `local_presence_binding_mismatch`. Assert `_factor_state` remains
`(None, None, 1)`, then consume successfully with binding A. This proves exact
binding and rollback, not just that a detached verifier rejects. The accepted
reference is `tests/security/test_recovery.py:625-650`; local-presence substitution
coverage is at `tests/security/test_local_presence.py:965-995`.

After issuance, also call `services.authentication.consume(grant_id, binding B)`
and require `auth_grant_binding_mismatch`; consume once with A and require a second
consume with A to fail `auth_grant_already_consumed`. The accepted reference is
`tests/security/test_recovery.py:473-479`. This separately proves the issued
recovery grant remains exact-bound and single-use.

## Public-surface boundary

Do not add a recovery route, DTO, owner-app dependency, OpenAPI entry, or browser
client method in this slice. Do not change route tests to accommodate the internal
service. The existing frozen guards are the correct proof of no public inventory
change:

- `tests/contract/test_owner_api_contract.py:296-303` requires the exact 62-row
  Task 26 route table;
- `tests/contract/test_owner_api_openapi.py:61-77` requires the packaged OpenAPI
  methods/paths to equal that table and remain 62;
- `tests/integration/api/test_owner_app_composition.py:1665-1707` asserts the exact
  composed app path set.

The only recovery-related public route in the frozen contract remains recovery
**code rotation** at `api/route_contract.py:107-112`; it is not code consumption
or a recovery login.

## Clean validation boundary

The focused implementation check should run the new storage integration file plus
the existing recovery, local-presence, assurance, identity-container wiring, and
the three exact route-inventory tests above. No existing security test needs to be
moved or weakened. The new file owns only composition evidence; detailed KDF,
expiry, concurrency, tamper, owner-generation, and rollback matrices stay in
`tests/security/test_recovery.py` and `tests/security/test_local_presence.py`.

The main unseen risk is accidentally creating a second audit ledger or UoW while
the types still look correct; the exact private dependency-identity assertions in
test 1 are intentional for this production wiring test. A second risk is testing
with the misleading pysqlite `migrated_sqlcipher_engine`; anchoring the file under
`tests/integration/storage/` and accepting only `migrated_database` closes it.
