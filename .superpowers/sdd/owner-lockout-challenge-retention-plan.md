# Owner Lockout Challenge Retention Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans only after ROOT dispatch. This appendix grants no execution authority. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Keep ordinary WebAuthn options creation working after retained lockout challenges expire, without deleting evidence or disabling bounded cleanup.

**Architecture:** Exclude all three durable challenge-reference families inside the existing expired-candidate SELECT, before its existing batch limit. Leave the open-challenge quota and real ordinary options orchestration unchanged. Current code requires current schema; missing retaining tables fail closed rather than selecting an older cleanup policy.

**Tech Stack:** Existing Python, SQLAlchemy/SQLCipher, AsyncUnitOfWorkFactory and pytest; no new dependencies.

## Global constraints and source checkpoints

- Worktree/cwd: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- This is complete-code planning for the P1 in `owner-lockout-migration-current-preflight.md`, not main-plan acceptance. No implementation, imports, tests, lint, Git, network, installation, native credentials or installed DB operations occurred.
- Only this Markdown appendix is owned here. ROOT owns runtime and custody; no commit/build/install step is authorized. Do not expand to the separate P2 inventory correction.
- Preserve challenge FKs, immutable evidence, all deadlines, quota constants and real options writers. Do not cascade/delete evidence, swallow FK failures, disable FKs, clear holds or seed positive installation provenance.
- Prerequisite: proposed migration `0026_owner_lockout_transaction` and its three referencing tables have been independently implemented/reviewed. Missing 0026 is an unmet prerequisite for these behavioral tests, not the targeted FK-cleanup RED.
- Reviewed SHA-256: owner_passkeys.py `d0daa6a195113263e0821f3d091086d9f769c3eedc7646d32be42ea52cd18563`; test_production_owner_passkeys.py `edb00fbd067fb2583de665fd4ba4c6025ca0590f9e2686fe83757c2828d8f1bd`; storage/conftest.py `10f52a4a70d8de02758ba6c3518293558fc34621bdfd7eae0564d7d25885694d`; main transaction plan `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`.

## Compatibility boundary

Current real production-options tests use `migrated_database`, which upgrades a private SQLCipher DB to head. Partial plain-SQLite `tests/identity_support.py:3731–3796` intentionally stops at selected identity migrations, has no WebAuthn challenge table, and does not call this helper. Explicit historical migration tests inspect their historical schema; they do not gain a requirement to run current ordinary options on it. Leave those fixtures/migrations untouched.

There is **no** missing-table branch, `sqlite_master` feature detection, version-stamp bypass or synthetic empty reference table. If a caller deliberately combines current service code with pre-0026 full WebAuthn storage, it must migrate before options creation. Supporting that additional mixed-version operating mode would need a separately chosen contract; it is not inferred here. The three missing-table negatives below prove that a DB still declaring 0026 cannot silently fall back. The original no-reference cleanup/quota test proves normal full-head compatibility.

## Task 1: Regression tests and the narrow retention predicate

**Modify:** `tests/integration/storage/test_production_owner_passkeys.py` (append imports/fixture/tests below and route the one quota-control body through the same fixture).

**Modify:** `apps/core/src/tuntun_core/services/auth/owner_passkeys.py:1429–1463` (replace the complete helper with the code below).

**Consumes:** existing `_seed_owner_and_passkey(engine, private_key)`, `_seed_admin_session(engine, principal)`, `_principal(household_id, subject_id)`, `_MutableClock`, `_owner_service(factory, local_authentication, clock)`, `owner_auth_repository_facades()`, `PasskeyOptionsRequest()` and the complete shared custody module in `owner-lockout-fixture-custody-plan.md`. Proposed 0026 references are exactly `owner_lockout_runs.registration_challenge_id`, `owner_lockout_login_evidence.login_challenge_id`, `owner_lockout_qualifications.login_challenge_id`. None of the seven selected cases may request the unconditional-deleting `migrated_database` fixture.

**Produces:** same helper signature/return behavior, with exclusion before LIMIT; six new finite test cases and the existing quota regression. No repository/service API is added.

- [ ] Stage the independently accepted early-native-capture successor of `owner-lockout-fixture-custody-plan.md` first, not the rejected `06a06380` checkpoint. Add the following imports and complete in-body context-manager fixture here. The strong root and capture hooks precede migration/engine/factory allocation; an unresolved setup failure retains paths instead of attempting unproved deletion. Raw seeds/observers use actual full-release/native-guard/registry proof. The real production service still receives the actual registered factory.

```python
import os
from contextlib import asynccontextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tests.fixtures.owner_lockout_custody import (
    close_owner_custody, new_owner_custody, observe_owner_engine,
    owner_sync_connection, require_owner_observation,
)


class _RetentionDatabase:
    def __init__(self, custody):
        self.custody = custody
        self.factory = custody["factory"]

    @property
    def engine(self):
        require_owner_observation(self.custody)
        return self.custody["engine"]

    def connection(self, *, commit=False):
        return owner_sync_connection(self.custody, commit=commit)


@asynccontextmanager
async def _retention_database_at(tmp_path):
    private = Path(os.path.realpath(tmp_path)) / "owner-challenge-retention"
    private.mkdir(mode=0o700)
    path = private / "retention.db"
    custody = new_owner_custody(path)
    primary = None
    try:
        engine = create_sqlcipher_engine(path, bytes(range(32)))
        observe_owner_engine(custody, engine)
        config = Config("apps/core/alembic.ini")
        config.attributes["sqlcipher_path"] = path
        config.attributes["sqlcipher_key"] = bytes(range(32))
        # The supported supplied-connection path creates no hidden Alembic engine.
        # Shared capture already roots this native before initialization starts.
        with owner_sync_connection(custody) as connection:
            config.attributes["sqlalchemy_connection"] = connection
            try:
                command.upgrade(config, "0026_owner_lockout_transaction")
            finally:
                config.attributes.pop("sqlalchemy_connection", None)
        factory = AsyncUnitOfWorkFactory(engine, owner_auth_repository_facades())
        assert custody["factory"] is factory and custody["factory_initialized"]
        yield _RetentionDatabase(custody)
    except BaseException as error:
        primary = error
        raise
    finally:
        await close_owner_custody(custody, primary)
```

The same two existing seed helpers remain shared by other tests. Make only these exact optional-routing edits; their SQL bodies and non-retention callers remain unchanged. This supplies real synchronous Connection custody without passing a proxy engine or introducing an async factory around synchronous work:

```diff
 def _seed_owner_and_passkey(
     engine: sa.Engine,
     private_key: ec.EllipticCurvePrivateKey,
+    *, custody=None,
 ) -> tuple[UUID, UUID]:
@@
-    with engine.begin() as connection:
+    with (engine.begin() if custody is None else owner_sync_connection(custody, commit=True)) as connection:
@@
-def _seed_admin_session(engine: sa.Engine, principal: AdminSessionPrincipal) -> None:
+def _seed_admin_session(engine: sa.Engine, principal: AdminSessionPrincipal, *, custody=None) -> None:
     now_text = utc_storage(_NOW)
-    with engine.begin() as connection:
+    with (engine.begin() if custody is None else owner_sync_connection(custody, commit=True)) as connection:
```

All seven selected cases below pass the actual custody; there is no unguarded selected-case branch. Early native capture is installed before engine/migration creation, and raw seeds/observers use `owner_sync_connection`. Setup failure before factory construction is settled using synchronous native/guard/wrapper/registry evidence; no fabricated factory or close-success flag is needed. Failed release retains every exact object and path.

- [ ] Append the following complete code. Test-only run/evidence rows are deliberately schema-shape evidence, never authenticated recovery/qualification. Their challenge FKs are real and enforced. The ordinary options before and after seeding use the actual production public method, real verifier/options generation, real worker/repository/commit and SQLCipher. No method is replaced or mocked.

```python
_LOCKOUT_RETENTION_TABLES = (
    "owner_lockout_runs",
    "owner_lockout_login_evidence",
    "owner_lockout_qualifications",
)


def _retention_insert(connection: Any, table: str, row: dict[str, Any]) -> None:
    # All identifiers come from authored test constants, not application input.
    assert table.replace("_", "").isalnum()
    assert all(name.replace("_", "").isalnum() for name in row)
    connection.exec_driver_sql(
        f"INSERT INTO {table} ({','.join(row)}) "
        f"VALUES ({','.join('?' for _ in row)})",
        tuple(row.values()),
    )


def _retention_rows(connection: Any) -> dict[str, tuple[tuple[Any, ...], ...]]:
    return {
        table: tuple(sorted(
            (tuple(row) for row in connection.exec_driver_sql(f"SELECT * FROM {table}")),
            key=repr,
        ))
        for table in _LOCKOUT_RETENTION_TABLES
    }


def _seed_retained_challenges(
    database: _RetentionDatabase, household_id: UUID, subject_id: UUID, family: str
) -> tuple[set[str], set[str], dict[str, tuple[tuple[Any, ...], ...]]]:
    principal = _principal(household_id, subject_id)
    _seed_admin_session(database.engine, principal, custody=database.custody)
    with database.connection(commit=True) as connection:
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        assert connection.exec_driver_sql(
            "SELECT version_num FROM alembic_version"
        ).scalar_one() == "0026_owner_lockout_transaction"
        original = dict(connection.exec_driver_sql(
            "SELECT * FROM webauthn_challenges"
        ).mappings().one())
        run_id = str(_uuid(97000))
        recovery_id = str(_uuid(97001))
        candidate_id = str(_uuid(97002))
        recovery = dict(original)
        recovery.update(
            id=recovery_id, purpose="owner_recovery",
            challenge_bytes=b"r" * 32, challenge_sha256=hashlib.sha256(b"r" * 32).digest(),
            subject_id=str(subject_id), credential_id=candidate_id,
            idempotency_key=str(_uuid(97003)), binding_json=b"{}",
            binding_hmac_key_id="schema-retention", binding_hmac=b"h" * 32,
            expires_at=utc_storage(_NOW + timedelta(seconds=119)),
        )
        _retention_insert(connection, "webauthn_challenges", recovery)
        _retention_insert(connection, "owner_lockout_runs", dict(
            id=run_id, idempotency_key=str(_uuid(97004)),
            installation_epoch_id=str(_uuid(97005)), household_id=str(household_id),
            owner_subject_id=str(subject_id), owner_generation=1, profile_version=1,
            subject_authority_generation=1, recovery_generation_before=1,
            recovery_generation_after=2, browser_proof_key_sha256=b"p" * 32,
            reserved_credential_id=candidate_id, registration_challenge_id=recovery_id,
            reservation_json=b"{}", candidate_json=None, binding_json=None,
            recovery_grant_id=None, factor_evidence_json=None, replacement_evidence_json=None,
            state="reserved", revision=1, created_at=utc_storage(_NOW),
            expires_at=utc_storage(_NOW + timedelta(seconds=119)),
            updated_at=utc_storage(_NOW), closed_at=None, close_reason=None,
            integrity_key_id="schema-retention", integrity_hmac=b"h" * 32,
        ))
        retained = {recovery_id}
        unreferenced: set[str] = set()
        if family == "run":
            unreferenced.add(str(original["id"]))
        elif family == "login":
            retained.add(str(original["id"]))
            _retention_insert(connection, "owner_lockout_login_evidence", dict(
                admin_session_id=str(principal.admin_session_id), run_id=run_id,
                login_challenge_id=original["id"], session_proof_key_sha256=b"s" * 32,
                authenticated_at=utc_storage(_NOW), evidence_json=b"{}",
                integrity_key_id="schema-retention", integrity_hmac=b"h" * 32,
            ))
        else:
            assert family == "qualification"
            retained.add(str(original["id"]))
            _retention_insert(connection, "owner_lockout_qualifications", dict(
                id=str(_uuid(97006)), run_id=run_id,
                installation_epoch_id=str(_uuid(97005)), household_id=str(household_id),
                owner_subject_id=str(subject_id), recovery_generation=2,
                replacement_credential_id=str(_uuid(9403)), login_challenge_id=original["id"],
                login_admin_session_id=str(principal.admin_session_id),
                qualified_at=utc_storage(_NOW), receipt_json=b"{}",
                integrity_key_id="schema-retention", integrity_hmac=b"h" * 32,
            ))
        # 65 removable rows: the unchanged production bound is 64. Retained
        # rows expire first, so selecting before exclusion loses batch capacity.
        for number in range(65 - len(unreferenced)):
            row = dict(original)
            identifier = str(_uuid(98000 + number))
            payload = number.to_bytes(32, "big")
            row.update(
                id=identifier, challenge_bytes=payload,
                challenge_sha256=hashlib.sha256(payload).digest(),
                expires_at=utc_storage(_NOW + timedelta(seconds=121)),
            )
            _retention_insert(connection, "webauthn_challenges", row)
            unreferenced.add(identifier)
        assert len(unreferenced) == 65
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
        return retained, unreferenced, _retention_rows(connection)


@pytest.mark.parametrize("family", ("run", "login", "qualification"))
async def test_normal_options_preserve_expired_lockout_challenges_and_bound_pruning(
    tmp_path: Path, family: str
) -> None:
    async with _retention_database_at(tmp_path) as database:
        household_id, subject_id = _seed_owner_and_passkey(
            database.engine, ec.generate_private_key(ec.SECP256R1()), custody=database.custody,
        )
        clock = _MutableClock()
        service = _owner_service(database.factory, None, clock)
        await service.create_passkey_options(PasskeyOptionsRequest())
        retained, removable, evidence_before = _seed_retained_challenges(
            database, household_id, subject_id, family
        )
        with database.connection() as connection:
            challenge_before = {
                str(row["id"]): dict(row)
                for row in connection.exec_driver_sql(
                    "SELECT * FROM webauthn_challenges"
                ).mappings()
            }
        clock.advance(timedelta(seconds=122))
        for remaining_count in (1, 0):
            result = await service.create_passkey_options(PasskeyOptionsRequest())
            assert type(result) is PasskeyOptionsView
            assert result.expires_at == clock.now() + timedelta(seconds=120)
            payload = json.loads(base64.b64decode(result.public_key_options_json_b64))
            digest = hashlib.sha256(_unb64url(str(payload["challenge"]))).digest()
            with database.connection() as connection:
                after = {
                    str(row["id"]): dict(row)
                    for row in connection.exec_driver_sql(
                        "SELECT * FROM webauthn_challenges"
                    ).mappings()
                }
                assert {key: after[key] for key in retained} == {
                    key: challenge_before[key] for key in retained
                }
                assert len(removable & after.keys()) == remaining_count
                assert _retention_rows(connection) == evidence_before
                fresh = [row for row in after.values() if row["challenge_sha256"] == digest]
                assert len(fresh) == 1
                assert fresh[0]["purpose"] == "login"
                assert fresh[0]["consumed_at"] is None
                assert fresh[0]["issued_at"] == utc_storage(clock.now())
                assert fresh[0]["expires_at"] == utc_storage(result.expires_at)
                assert connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
        with database.connection() as connection:
            assert connection.exec_driver_sql(
                "SELECT COUNT(*) FROM webauthn_challenges"
            ).scalar_one() == len(retained) + 2


@pytest.mark.parametrize("missing", _LOCKOUT_RETENTION_TABLES)
async def test_current_head_options_do_not_bypass_missing_retention_schema(
    tmp_path: Path, missing: str
) -> None:
    async with _retention_database_at(tmp_path) as database:
        _seed_owner_and_passkey(
            database.engine, ec.generate_private_key(ec.SECP256R1()), custody=database.custody,
        )
        clock = _MutableClock()
        service = _owner_service(database.factory, None, clock)
        await service.create_passkey_options(PasskeyOptionsRequest())
        clock.advance(timedelta(seconds=122))
        with database.connection(commit=True) as connection:
            assert missing in _LOCKOUT_RETENTION_TABLES
            connection.exec_driver_sql(f"DROP TABLE {missing}")
            before = connection.exec_driver_sql(
                "SELECT * FROM webauthn_challenges ORDER BY id"
            ).fetchall()
            assert connection.exec_driver_sql(
                "SELECT version_num FROM alembic_version"
            ).scalar_one() == "0026_owner_lockout_transaction"
        with pytest.raises(sa.exc.OperationalError, match="no such table"):
            await service.create_passkey_options(PasskeyOptionsRequest())
        with database.connection() as connection:
            assert connection.exec_driver_sql(
                "SELECT * FROM webauthn_challenges ORDER BY id"
            ).fetchall() == before
            assert connection.exec_driver_sql(
                "SELECT version_num FROM alembic_version"
            ).scalar_one() == "0026_owner_lockout_transaction"
        # Rate admission is a separate transaction; no assertion falsely claims
        # all application tables were unchanged by the failed options request.
```

- [ ] Replace the existing `test_webauthn_open_challenge_quota_cleans_expired_rows` body/signature with this complete custody-routed equivalent. Its real request counts, timing and quota assertions are unchanged. This is the seventh selected case; it must not retain the old deleting parent fixture or bare factory finally.

```python
async def test_webauthn_open_challenge_quota_cleans_expired_rows(tmp_path: Path) -> None:
    async with _retention_database_at(tmp_path) as database:
        _seed_owner_and_passkey(
            database.engine, ec.generate_private_key(ec.SECP256R1()), custody=database.custody,
        )
        clock = _MutableClock()
        service = _owner_service(database.factory, None, clock)
        for _ in range(10):
            await service.create_passkey_options(PasskeyOptionsRequest())
        clock.advance(timedelta(seconds=60))
        for _ in range(6):
            await service.create_passkey_options(PasskeyOptionsRequest())
        with pytest.raises(PermissionError, match="webauthn_challenge_quota_exceeded"):
            await service.create_passkey_options(PasskeyOptionsRequest())
        clock.advance(timedelta(seconds=60))
        await service.create_passkey_options(PasskeyOptionsRequest())
        with database.connection() as connection:
            assert connection.exec_driver_sql(
                "SELECT count(*) FROM webauthn_challenges "
                "WHERE consumed_at IS NULL AND expires_at>?",
                (utc_storage(clock.now()),),
            ).scalar_one() == 7
            assert connection.exec_driver_sql(
                "SELECT count(*) FROM webauthn_challenges"
            ).scalar_one() == 7
```

- [ ] ROOT runs the exact seven-case gate below on 0026 schema with the original helper. Expected targeted RED: the three retained-family cases reach real options then FK IntegrityError, and the three missing-table cases fail because the old helper succeeds instead of raising. Existing quota cleanup remains a positive control. Stop on fixture/environment failure; do not classify it as targeted RED.

- [ ] Replace only the complete existing helper with this implementation. The quota query and validation body are unchanged; the sole behavior change is three reference exclusions inside the bounded DELETE subquery.

```python
def _reserve_webauthn_challenge_slot(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    now: datetime,
) -> None:
    now_text = utc_storage(now)
    tx.exec_driver_sql(
        "DELETE FROM webauthn_challenges WHERE id IN "
        "(SELECT challenge.id FROM webauthn_challenges AS challenge "
        "WHERE challenge.expires_at<=? "
        "AND NOT EXISTS (SELECT 1 FROM owner_lockout_runs AS run "
        "WHERE run.registration_challenge_id=challenge.id) "
        "AND NOT EXISTS (SELECT 1 FROM owner_lockout_login_evidence AS evidence "
        "WHERE evidence.login_challenge_id=challenge.id) "
        "AND NOT EXISTS (SELECT 1 FROM owner_lockout_qualifications AS qualification "
        "WHERE qualification.login_challenge_id=challenge.id) "
        "ORDER BY challenge.expires_at LIMIT ?)",
        (now_text, _CHALLENGE_CLEANUP_BATCH),
    )
    rows = (
        tx.exec_driver_sql(
            "SELECT expires_at FROM webauthn_challenges "
            "WHERE household_id=? AND consumed_at IS NULL AND expires_at>? "
            "ORDER BY expires_at LIMIT ?",
            (
                str(household_id),
                now_text,
                _MAX_OPEN_WEBAUTHN_CHALLENGES + 1,
            ),
        )
        .mappings()
        .all()
    )
    try:
        expiries = tuple(parse_utc_storage(str(row["expires_at"])) for row in rows)
    except (TypeError, ValueError) as error:
        raise PermissionError("webauthn_challenge_quota_state_invalid") from error
    if any(expires_at <= now for expires_at in expiries):
        raise PermissionError("webauthn_challenge_quota_state_invalid")
    if len(expiries) >= _MAX_OPEN_WEBAUTHN_CHALLENGES:
        raise PermissionError("webauthn_challenge_quota_exceeded")
```

- [ ] ROOT repeats the same gate GREEN, retaining raw output. Do not treat it as authenticated recovery/login completion: options issuance, SQL preservation, bounded cleanup and fail-closed schema compatibility are the exact claim. Existing full passkey login tests remain the wider owner's acceptance responsibility.

## Exact finite ROOT-owned gate

No command is authorized merely by inclusion here. Use the existing environment without installation. Define this complete wrapper only when ROOT dispatches runtime:

```sh
bounded() {
  .venv/bin/python -c '
import os, signal, subprocess, sys
def interrupted(signum, frame):
    raise KeyboardInterrupt
signal.signal(signal.SIGTERM, interrupted)
child = subprocess.Popen(sys.argv[1:], start_new_session=True,
    env=dict(os.environ, TMPDIR="/private/tmp", PYTHONDONTWRITEBYTECODE="1"))
try:
    result = child.wait(timeout=180)
except BaseException:
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    child.wait(timeout=10)
    raise
raise SystemExit(result)
' "$@"
}
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/storage/test_production_owner_passkeys.py::test_normal_options_preserve_expired_lockout_challenges_and_bound_pruning \
  tests/integration/storage/test_production_owner_passkeys.py::test_current_head_options_do_not_bypass_missing_retention_schema \
  tests/integration/storage/test_production_owner_passkeys.py::test_webauthn_open_challenge_quota_cleans_expired_rows
```

Exactly seven cases, all using `_retention_database_at` inside their test bodies. No selected case depends on `migrated_database`. Shared custody captures actual natives/guards before initialization, proves every original's release and actual native/guard/registry release, bounds retained factory shutdown-task waiting to ten seconds without cancelling it, and only then permits owned engine disposal and exact DB/WAL/SHM removal. Internal successful initialization-failure cleanup is recognized from genuine saved-guard state, not a public-close boolean. All raw opens, including Alembic setup and quota-control seeds/observers, have lexical synchronous custody. Unresolved paths retain real objects, hooks, task, primary and secondary failures and inhibit deletion. A cleanup-only failure fails the case; a body failure remains the exact primary with cleanup notes. A process timeout cannot enter any unconditional deleting fixture finalizer.

## Self-review and handoff

The predicates cover every proposed incoming challenge FK and use each existing unique lookup key. No new index/table/API is necessary. Expired referenced rows are excluded before the unchanged 64-row LIMIT; a 65-row removable set proves the bound and forward progress. Byte-for-byte retained challenge/evidence equality is checked before fixture teardown. The missing-table tests leave the head declaration unchanged and prove no absence-based downgrade path. No approval choice, P2 inventory change or Task 4 producer is bundled.

Independent review `owner-lockout-challenge-retention-review.md` (`8766ca56`) identified unsafe parent-fixture cleanup and primary masking in the original appendix. This correction uses the shared exact-original custody appendix rather than duplicating a main-fixture variant. This plan uses writing-plans for complete bodies, systematic-debugging for the traced FK/cleanup cause and receiving-code-review for the custody correction. It remains source-only and awaits ROOT's independent adoption/review; no implementation is claimed.
