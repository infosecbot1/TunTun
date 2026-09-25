# Owner Lockout Local Grant Consumer Test Plan

> Source-only appendix to the internal owner-lockout transaction plan. Use
> superpowers:subagent-driven-development only after ROOT accepts the complete
> parent plan and transfers explicit source/runtime custody. This artifact grants
> no execution authority. No production/test source has been changed by writing it.

**Goal:** Prove the real local authentication consumers deny retired unused,
consumed, expired-consumed and self-delete grants without rewriting signed binding
or consumption history.

**Architecture:** Issue real synthetic grants through the existing local service
on a private qualified SQLCipher database carrying only the existing partial identity
schema and additive retirement columns. Persist only the new retirement marker,
then call the actual public in-UoW consumer. The shared custody module roots native,
engine, connection and factory originals before use; unresolved cleanup preserves
the primary and holds exact resources instead of deleting them.

**Tech Stack:** Existing pytest, SQLAlchemy, temporary local SQLCipher/identity
fixtures and local authentication; no dependency change.

## Global constraints

- Cwd is `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- This appendix owns eventual additions only to `tests/integration/identity/test_local_authentication.py`.
- The parent Task1 migration/partial-fixture helper must exist before the behavioral
  RED. A missing column is not a demonstrated consumer-liveness failure.
- Fixed test clock, synthetic keys/secret and temporary fixture only. No native
  authentication, Keychain, installed DB/settings/clock, provider/device/network,
  listener/browser, package/Git/dependency or VPN action.
- Runtime remains ROOT-owned until explicitly transferred. Existing `.venv` only,
  `TMPDIR=/private/tmp`, pytest `-p no:cacheprovider`, outer180-second process bound.
- Signed grant binding, original `consumed_at`, subject identity and authentication
  history remain intact. New retirement does not mint an AuthContext or relabel a
  claim as subject-revoked. The self-delete case intentionally performs its existing
  test-only subject revocation to exercise the narrow special consumer.
- These tests isolate local grant readers. They do not claim real recovery-factor
  producer integration, the complete replacement writer, independent canonical
  passkey step-up, direct external send, child-memory guards or completed receipt
  replay. Those remain mandatory separate parent-plan cases.
- Mandatory shared dependency, subject to ROOT's independent adoption:
  `.superpowers/sdd/owner-lockout-fixture-custody-plan.md`, SHA-256
  `4854c23dd7a330d90b5ecdb72e4d11c29053003828aa7306dbf2dd49063f0e45`.
  Its acceptance is still pending; this appendix cannot release itself or that
  dependency. Consume `new_owner_custody`, `observe_owner_engine`,
  `owner_sync_connection`, `owner_original`, `require_owner_observation` and
  `close_owner_custody` exactly; do not duplicate their native/factory logic.
- Beforeimage of this appendix: `360d841dee60edcf4c33bf05fc2cd0ac3cb15013cf6a72131085d1415b3690b6`.
  Read-only source checkpoints: local-auth test module
  `4e8786b87dcf29ca1c4cd27a3206a8243fdedfff73b5bef584b62e06a4720ae9`;
  `tests/identity_support.py`
  `25188ec22ee00933bded5948a5e43dcdc91e073c6c75b38281b2325e86b30b97`.

## Exact fixture boundary

`tests/conftest.py:23` registers `tests.identity_support`. The actual
`migrated_sqlcipher_engine` at `tests/identity_support.py:3805` is misleadingly
named: it creates `sqlite+pysqlite` through `_sqlite_engine`, applies the selected
identity migrations and returns `AsyncEngineAdapter`, with no finalizer. It is
not the storage `migrated_database` fixture with unconditional file cleanup.
Neither fixture is used by the new five-case regression. Do not alter either
parent fixture or silently run full 0026 on the partial schema.

The private fixture below reproduces the exact existing schema composition from
`_apply_identity_migration` at 3731: `FOUNDATION_0001_METADATA.create_all`, then
0002/0003/0004/0014/0015/0016 in that order. Its sole lockout addition calls the
main plan's approved `upgrade_identity_retirement_columns()` helper. It does not
invoke full upgrade, stamp head, install search 0025, create recovery evidence,
or invent a partial migration helper. Using the genuine qualified SQLCipher
engine is explicit here so shared native custody applies; it does not widen the
schema or claim the four existing plain-SQLite compatibility bodies were migrated.

## Task: Real local grant denial at the existing consumers

**Files:** modify `tests/integration/identity/test_local_authentication.py` only.

**Interfaces:** consumes existing `_seed_subject` SQL/values, `_binding`, `_bootstrap`,
`build_test_task1_accounting_factory`, `task1_test_identity_keys`,
`build_task1_identity_container`, synthetic `_OWNER_PASSKEY_SECRET`, `clock` and
the real selected migration modules. Produces one five-case named consumer regression
with a test-owned in-body context, plus the unchanged four compatibility selectors.
No new production interface.

- [ ] Add these imports and append the complete helpers/test below. No source
  edit is performed by this plan. Migration module `op` bindings are temporarily
  scoped and restored, not left pointing at a closed Connection.

```python
import importlib
import os
from contextlib import asynccontextmanager
from pathlib import Path

from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.foundation_0001 import FOUNDATION_0001_METADATA
from tests.fixtures.owner_lockout_custody import (
    close_owner_custody, new_owner_custody, observe_owner_engine,
    owner_original, owner_sync_connection, require_owner_observation,
)


def _lockout_local_identity_schema(custody):
    revisions = (
        "0002_profiles_consent_enrollment",
        "0003_biometric_template_enrollment_binding",
        "0004_authentication",
        "0014_argon2id_human_credentials",
        "0015_owner_action_sessions",
        "0016_private_beta_child_trial_consent",
    )
    with owner_sync_connection(custody, commit=True) as connection:
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        FOUNDATION_0001_METADATA.create_all(bind=connection)
        context = MigrationContext.configure(connection)
        with pytest.MonkeyPatch.context() as migration_scope:
            for revision in revisions:
                migration = importlib.import_module("apps.core.migrations.versions." + revision)
                migration_scope.setattr(migration, "op", Operations(context))
                migration.upgrade()
            lockout = importlib.import_module(
                "apps.core.migrations.versions.0026_owner_lockout_transaction"
            )
            migration_scope.setattr(lockout, "op", Operations(context))
            lockout.upgrade_identity_retirement_columns()
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
        tables = set(sa.inspect(connection).get_table_names())
        assert "webauthn_challenges" not in tables
        assert "owner_lockout_runs" not in tables and "search_operations" not in tables
        assert "revoked_at" in {
            column["name"] for column in sa.inspect(connection).get_columns("authentication_grants")
        }
        assert "authority_retired_at" in {
            column["name"] for column in sa.inspect(connection).get_columns("action_proposals")
        }


def _lockout_local_seed_owner(custody, household_id, owner_id, now):
    # Exact owner branch of the module's _seed_subject, through the real
    # synchronous connection scope instead of a proxy or a second factory.
    with owner_sync_connection(custody, commit=True) as connection:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (str(household_id), b"household-label", "Asia/Singapore", utc_storage(now)),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (str(owner_id), str(household_id), None, 0, "owner",
             b"profile-label-ciphertext", None, b"[]", 1, 1, 1, None,
             utc_storage(now), utc_storage(now), None),
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority"
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,?,?)",
            (str(household_id), str(owner_id), 1, utc_storage(now)),
        )


@asynccontextmanager
async def _lockout_local_grant_runtime(tmp_path, clock):
    private = Path(os.path.realpath(tmp_path)) / "lockout-local-grant"
    private.mkdir(mode=0o700)
    path = private / "identity.db"
    custody = new_owner_custody(path)  # Capture hooks precede every native open.
    primary = None
    try:
        engine = create_sqlcipher_engine(path, bytes(range(32)))
        observe_owner_engine(custody, engine)
        _lockout_local_identity_schema(custody)
        keys = task1_test_identity_keys()
        household_id, owner_id = uuid4(), uuid4()
        now = clock.now()
        _lockout_local_seed_owner(custody, household_id, owner_id, now)
        factory, budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
        assert custody["factory"] is factory and custody["factory_initialized"]
        auth = build_task1_identity_container(
            factory, clock, keys, budget_guard=budget_guard,
        ).identity_services.authentication
        assert isinstance(auth, LocalAuthenticationService)
        require_owner_observation(custody)
        yield factory, auth, keys, household_id, owner_id, now, custody
    except BaseException as error:
        primary = error
        raise
    finally:
        await close_owner_custody(custody, primary)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "consumer",
    ("unused", "consumed", "consumed_expired", "self_delete", "self_delete_expired"),
)
async def test_lockout_retired_grant_denies_real_local_context_and_preserves_history(
    tmp_path: Path,
    clock,
    consumer: str,
) -> None:
    async with _lockout_local_grant_runtime(tmp_path, clock) as runtime:
        factory, auth, keys, household_id, owner_id, issued_at, custody = runtime
        self_delete = consumer.startswith("self_delete")
        if self_delete:
            await _bootstrap(auth).provision_credential(
                household_id=household_id,
                subject_id=owner_id,
                factor="passkey",
                capability="owner_admin",
                secret=_OWNER_PASSKEY_SECRET,
            )
            binding = _binding(
                keys,
                household_id=household_id,
                actor_id=owner_id,
                action_name="profile.delete",
                resource_type="profile",
                resource_id=owner_id,
                parameters=profile_delete_parameters(profile_id=owner_id, expected_version=1),
            )
            assurance = AssuranceLevel.PASSKEY_VERIFIED
            response = _OWNER_PASSKEY_SECRET
        else:
            binding = _binding(
                keys,
                household_id=household_id,
                actor_id=owner_id,
                action_name="timer.create",
                resource_type="timer",
                resource_id=uuid4(),
                parameters={"duration_seconds": 60, "label": "tea"},
            )
            assurance = AssuranceLevel.CONFIRMED
            response = "CONFIRM"
        challenge = await auth.start(AuthenticationRequest(
            subject_id=owner_id,
            binding=binding,
            requested_assurance=assurance,
        ))
        grant = await auth.verify(AuthenticationResponse(
            challenge_id=challenge.challenge_id,
            response=response,
            occurred_at=issued_at,
        ))
        if consumer != "unused":
            async with owner_original(factory) as uow:
                context = await auth.consume_in_uow(uow, grant.grant_id, binding)
                assert context.subject_id == owner_id
                assert context.binding == binding
                await uow.commit()
        if consumer.endswith("_expired"):
            clock.advance(seconds=121)
            assert clock.now() >= grant.expires_at
        retired_at = utc_storage(clock.now())

        # Deliberately change only retirement state. These are consumer tests,
        # not evidence that the full replacement writer issued this marker.
        with owner_sync_connection(custody, commit=True) as connection:
            before = tuple(connection.exec_driver_sql(
                "SELECT binding_json,binding_hmac_key_id,binding_hmac,consumed_at,"
                "issued_at,expires_at,subject_authority_generation "
                "FROM authentication_grants WHERE id=?",
                (str(grant.grant_id),),
            ).one())
            assert before[3] == (None if consumer == "unused" else utc_storage(issued_at))
            changed = connection.exec_driver_sql(
                "UPDATE authentication_grants SET revoked_at=? "
                "WHERE id=? AND revoked_at IS NULL",
                (retired_at, str(grant.grant_id)),
            ).rowcount
            assert changed == 1
            if self_delete:
                changed = connection.exec_driver_sql(
                    "UPDATE subjects SET active=0,authority_generation=2,version=2,"
                    "revoked_at=?,updated_at=? WHERE id=? AND active=1 "
                    "AND authority_generation=1 AND version=1",
                    (retired_at, retired_at, str(owner_id)),
                ).rowcount
                assert changed == 1

        async with owner_original(factory) as uow:
            with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
                if self_delete:
                    await auth.require_consumed_self_delete_context_after_revocation_in_uow(
                        uow, grant.grant_id, binding,
                    )
                elif consumer == "unused":
                    await auth.consume_in_uow(uow, grant.grant_id, binding)
                else:
                    await auth.require_consumed_context_in_uow(uow, grant.grant_id, binding)
            await uow.rollback()
        assert uow.transaction_outcome.state == "rolled_back"
        assert uow.transaction_outcome.exit_complete and uow.terminal_release_complete

        with owner_sync_connection(custody) as connection:
            after = tuple(connection.exec_driver_sql(
                "SELECT binding_json,binding_hmac_key_id,binding_hmac,consumed_at,"
                "issued_at,expires_at,subject_authority_generation "
                "FROM authentication_grants WHERE id=?",
                (str(grant.grant_id),),
            ).one())
            marker = connection.exec_driver_sql(
                "SELECT revoked_at FROM authentication_grants WHERE id=?",
                (str(grant.grant_id),),
            ).scalar_one()
        assert after == before
        assert marker == retired_at
        require_owner_observation(custody)
```

All explicit UoWs use `owner_original`; high-level service allocations continue
through the same genuine factory and its passive exact-original registration.
Removing the test's bare `finally: rollback()` does not omit rollback on failure:
the shared actual same-task exit handles it while preserving the primary, whereas
the normal denial branch still explicitly rolls back and asserts its outcome.
Every synchronous migration/seed/retirement/observer uses `owner_sync_connection`.
No observer opens until prior originals/natives are released. Setup/body/close
failure retains exact custody and the primary; no parent cleanup or blanket
deletion is introduced. The 180-second outer bound remains the native hard bound.

- [ ] ROOT reads the actual resulting module delta and affected fixture before
  approving runtime. Source grounding and exact beforeimage hashes are recorded
  above; this recipe has not been dynamically tested.
- [ ] With parent Task1 schema/strict readers present and Task2 guard still absent,
  use the parent plan's exact bounded wrapper and run:

```sh
bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/identity/test_local_authentication.py::test_lockout_retired_grant_denies_real_local_context_and_preserves_history --tb=short
```

Expected behavioral RED: the real consumers return authority, so the five
`pytest.raises` assertions report DID NOT RAISE. Missing schema/import/native/
environment failures require diagnosis; they are not equivalent evidence.

- [ ] After parent Task2's `_load_grant` retirement check and consume CAS guards,
  repeat that exact command. Expected: five pass, original binding/consumption
  bytes unchanged, no pending test factory handles.
- [ ] Once ROOT confirms the retained compatibility-run custody noted below,
  run these exact existing compatibility nodes under the same bounded wrapper:

```sh
bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/identity/test_local_authentication.py::test_local_passkey_grant_is_exact_expiring_and_single_use tests/integration/identity/test_local_authentication.py::test_consumed_grant_context_can_be_recovered_after_grant_expiry tests/integration/identity/test_local_authentication.py::test_local_auth_recovers_consumed_self_delete_context_after_exact_revocation tests/integration/identity/test_local_authentication.py::test_local_auth_self_delete_recovery_rejects_different_profile_delete --tb=short
```

Expected: four pass. Ordinary unretired consumed history/self-delete support stays
unchanged. Record raw returned command objects, counts and exact final source hash.
No broad local-auth file run, collection-only discovery, formatting of unrelated
paths, or Git write is authorized by this appendix.

Those four selectors and their bodies remain unchanged. They retain the inherited
plain-SQLite partial identity fixture and bare factory teardown; this appendix
neither repairs nor claims shared-native-custody coverage for them. ROOT must
retain/reconcile their existing qualification authority before rerunning them;
the five new cases' safe private context is not an implicit authorization to
broaden fixture changes. Exactly five new consumer cases and four retained
compatibility selectors remain; no additional failure matrix is added.

This correction used writing-plans for complete fixture/code bodies and source
verification of actual migration/seed composition. No Python/source changes,
imports, collection, runtime, lint, Git or native operations were performed.
