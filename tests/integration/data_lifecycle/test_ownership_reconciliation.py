from __future__ import annotations

import asyncio
from dataclasses import replace
from pathlib import Path
from threading import Event, get_ident
from uuid import UUID

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from pydantic import ValidationError
from sqlalchemy.engine import Connection
from sqlalchemy.exc import DatabaseError
from tuntun_core.adapters.sqlcipher import connection as connection_module
from tuntun_core.adapters.sqlcipher import engine as engine_module
from tuntun_core.adapters.sqlcipher import ownership_reconciliation as startup_module
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.connection import (
    QualifiedSQLCipherConnection,
    SQLCipherCleanupError,
    open_sqlcipher,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.installation_ownership import (
    close_ownership_in_tx,
    ownership_row_in_tx,
    seed_genesis_in_tx,
)
from tuntun_core.adapters.sqlcipher.ownership_reconciliation import (
    InstallationOwnershipReconciler,
)
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.deploy import installation_ownership as ownership_module
from tuntun_core.deploy.ownership_store import (
    READY_DOMAIN,
    LockedOwnershipStore,
    OwnershipStore,
    sign_record,
)
from tuntun_core.services.data_lifecycle.recovery import DataLifecycleStartupReconciler
from tuntun_core.services.identity.installation_ownership import OwnershipReady

from tests.integration.data_lifecycle.test_restore_ownership_projection import _migrate
from tests.integration.deploy.test_installation_ownership_lifecycle import (
    KEY,
    _dispatch,
    _prepare,
)
from tests.integration.deploy.test_installation_ownership_lifecycle import (
    issued_install as issued_install,
)
from tests.integration.storage.test_installation_ownership import fixture_intent
from tests.integration.storage.test_prebind_native_terminal import _PrebindFault
from tests.integration.storage.test_webauthn_persistence import _seed_owner

WAIT_SECONDS = 10
OTHER_KEY = bytes(reversed(range(32)))


@pytest.fixture(autouse=True)
def _fixture_local_owner_home(tmp_path, monkeypatch):
    monkeypatch.setattr(
        startup_module,
        "owner_home",
        lambda: tmp_path.resolve() / "unbound-synthetic-owner-home",
    )


def _read_row(engine):
    with UnitOfWork(engine) as tx:
        return ownership_row_in_tx(tx)


def _write_owner_only(path: Path, raw: bytes) -> None:
    path.write_bytes(raw)
    path.chmod(0o600)


def _record_path(database: Path, name: str) -> Path:
    return database.parent / "ownership-continuity" / name


def _native_row(database: Path, key: bytes = KEY):
    native = open_sqlcipher(database, key)
    try:
        return native.execute(
            "SELECT state,revision,scope_sha256,closure_id "
            "FROM installation_ownership WHERE singleton=1"
        ).fetchone()
    finally:
        native.close()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("state", "reason"),
    [
        ("closed_restore", "restore"),
        ("closed_enrolled", "enrolled"),
        ("closed_failed", "failed_install"),
    ],
)
@pytest.mark.parametrize("positive_files", ["absent", "corrupt"])
async def test_startup_preserves_terminal_cause_without_authority(
    tmp_path, monkeypatch, state, reason, positive_files
):
    database = tmp_path.resolve() / "state" / "startup.db"
    _migrate(database, KEY)
    engine = create_sqlcipher_engine(database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    closure_id = UUID(int=101)
    household_id = UUID(int=102)
    subject_id = UUID(int=103)
    with UnitOfWork(engine) as tx:
        seed_genesis_in_tx(tx, fixture_intent())
        close_ownership_in_tx(
            tx,
            state=state,
            closure_id=str(closure_id),
            household_id=str(household_id) if state == "closed_enrolled" else None,
            subject_id=str(subject_id) if state == "closed_enrolled" else None,
        )
        tx.commit()
    with UnitOfWork(engine) as tx:
        before_row = ownership_row_in_tx(tx)

    record_paths = {
        name: database.parent / "ownership-continuity" / name
        for name in ("intent.json", "ready.json")
    }
    if positive_files == "corrupt":
        with OwnershipStore(database).locked() as store:
            store.publish("intent.json", b"synthetic corrupt intent")
            store.publish("ready.json", b"synthetic corrupt ready")
    before_records = {
        name: path.read_bytes() if path.exists() else None for name, path in record_paths.items()
    }
    originals = []
    authority_observations = 0
    quarantine_before = len(ownership_module._POSITIVE_QUARANTINE)
    real_factory_call = AsyncUnitOfWorkFactory.__call__
    real_store_read = LockedOwnershipStore.read

    def observe_factory_call(shared_factory):
        original = real_factory_call(shared_factory)
        if shared_factory is factory:
            originals.append(original)
        return original

    def observe_store_read(store, name):
        if name in {"intent.json", "ready.json"}:
            raise AssertionError("terminal SQL inspected positive records")
        return real_store_read(store, name)

    def forbidden_authority(layout):
        nonlocal authority_observations
        authority_observations += 1
        raise AssertionError(f"terminal SQL observed authority for {layout}")

    monkeypatch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_factory_call)
    monkeypatch.setattr(LockedOwnershipStore, "read", observe_store_read)
    monkeypatch.setattr(
        startup_module, "owner_home", lambda: tmp_path.resolve() / "synthetic-account"
    )
    monkeypatch.setattr(startup_module, "installed_ownership_context", forbidden_authority)
    try:
        await DataLifecycleStartupReconciler(
            ownership_reconcile=InstallationOwnershipReconciler(database, factory).reconcile,
        ).reconcile_pending()
        assert authority_observations == 0
        assert len(originals) == 2
        assert all(original.terminal_release_complete for original in originals)
        assert len(ownership_module._POSITIVE_QUARANTINE) == quarantine_before
        with UnitOfWork(engine) as tx:
            assert ownership_row_in_tx(tx) == before_row
        with OwnershipStore(database).locked() as store:
            fence = store.require_fenced()
        assert fence.first_operation_id == str(closure_id)
        assert fence.reason == reason
        assert {
            name: path.read_bytes() if path.exists() else None
            for name, path in record_paths.items()
        } == before_records
        async with factory() as usable:
            assert await usable.run_sync(ownership_row_in_tx) == before_row
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
async def test_startup_preserves_exact_positive_after_terminal_classification(
    issued_install, monkeypatch
):
    _, _, intent = _prepare(issued_install)
    result = _dispatch(issued_install)
    assert result.exit_code == 0, result.output
    database = issued_install.layout.database
    engine = create_sqlcipher_engine(database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    record_paths = {
        name: issued_install.layout.data / "ownership-continuity" / name
        for name in ("intent.json", "ready.json")
    }
    before_records = {name: path.read_bytes() for name, path in record_paths.items()}
    originals = []
    authority_observations = 0
    projections = 0
    quarantine_before = len(ownership_module._POSITIVE_QUARANTINE)
    real_factory_call = AsyncUnitOfWorkFactory.__call__
    real_context = ownership_module.installed_ownership_context

    def observe_factory_call(shared_factory):
        original = real_factory_call(shared_factory)
        if shared_factory is factory:
            originals.append(original)
        return original

    def observe_context(layout):
        nonlocal authority_observations
        authority_observations += 1
        assert len(originals) == 1
        assert originals[0].terminal_release_complete
        assert not factory._transaction_lock.locked()
        with (
            pytest.raises(PermissionError, match="ownership_busy"),
            OwnershipStore(database).locked(),
        ):
            raise AssertionError("startup released its installation lease")
        return real_context(layout)

    def forbidden_sign(*args, **kwargs):
        raise AssertionError(f"startup signed a positive record: {args!r} {kwargs!r}")

    async def forbidden_projection(**kwargs):
        nonlocal projections
        projections += 1
        raise AssertionError(f"positive startup projected closure: {kwargs!r}")

    monkeypatch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_factory_call)
    monkeypatch.setattr(startup_module, "owner_home", lambda: issued_install.layout.home)
    monkeypatch.setattr(startup_module, "installed_ownership_context", observe_context)
    monkeypatch.setattr(startup_module, "run_fenced_restore", forbidden_projection)
    monkeypatch.setattr(ownership_module, "sign_record", forbidden_sign)
    try:
        await DataLifecycleStartupReconciler(
            ownership_reconcile=InstallationOwnershipReconciler(database, factory).reconcile,
        ).reconcile_pending()
        assert authority_observations == 1
        assert projections == 0
        assert len(originals) == 2
        assert all(original.terminal_release_complete for original in originals)
        assert len(ownership_module._POSITIVE_QUARANTINE) == quarantine_before
        assert not (issued_install.layout.data / "ownership-continuity/closed.json").exists()
        assert {name: path.read_bytes() for name, path in record_paths.items()} == before_records
        with UnitOfWork(engine) as tx:
            row = ownership_row_in_tx(tx)
        assert row["state"] == "eligible"
        assert row["scope_json"] == intent.canonical().decode("utf-8")
        assert row["scope_sha256"] == intent.digest()
        assert (
            ownership_module.require_installed_ownership_ready(issued_install.layout, KEY) == intent
        )
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "sql_state",
    [
        "eligible",
        "unavailable",
        "closed_restore",
        "closed_enrolled",
        "closed_failed",
        "legacy",
    ],
)
async def test_startup_existing_fence_preserves_first_identity(tmp_path, monkeypatch, sql_state):
    database = tmp_path.resolve() / sql_state / "startup.db"
    revision = "0023_search_status_lifecycle" if sql_state == "legacy" else "head"
    _migrate(database, KEY, revision)
    engine = create_sqlcipher_engine(database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    original_sql_closure = UUID(int=211)
    if sql_state != "legacy":
        with UnitOfWork(engine) as tx:
            if sql_state != "unavailable":
                seed_genesis_in_tx(tx, fixture_intent())
            if sql_state.startswith("closed_"):
                close_ownership_in_tx(
                    tx,
                    state=sql_state,
                    closure_id=str(original_sql_closure),
                    household_id=str(UUID(int=212)) if sql_state == "closed_enrolled" else None,
                    subject_id=str(UUID(int=213)) if sql_state == "closed_enrolled" else None,
                )
            tx.commit()
        before_sql = _read_row(engine)
    else:
        with UnitOfWork(engine) as tx:
            before_sql = (
                tx.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one(),
                tuple(
                    tx.exec_driver_sql(
                        "SELECT type,name FROM sqlite_master ORDER BY type,name"
                    ).fetchall()
                ),
            )
    marker_id = UUID(int=214)
    with OwnershipStore(database).locked() as store:
        marker = store.fence("inconsistent", marker_id)
    marker_path = _record_path(database, "closed.json")
    before_marker = marker_path.read_bytes()
    authority_observations = 0
    positive_reads = 0
    real_read = LockedOwnershipStore.read

    def observe_read(store, name):
        nonlocal positive_reads
        if name in {"intent.json", "ready.json"}:
            positive_reads += 1
        return real_read(store, name)

    def forbidden_authority(layout):
        nonlocal authority_observations
        authority_observations += 1
        raise AssertionError(f"existing fence observed authority for {layout}")

    monkeypatch.setattr(LockedOwnershipStore, "read", observe_read)
    monkeypatch.setattr(startup_module, "installed_ownership_context", forbidden_authority)
    monkeypatch.setattr(startup_module, "owner_home", lambda: tmp_path / "synthetic-home")
    try:
        await DataLifecycleStartupReconciler(
            ownership_reconcile=InstallationOwnershipReconciler(database, factory).reconcile
        ).reconcile_pending()
        assert authority_observations == positive_reads == 0
        assert marker_path.read_bytes() == before_marker == marker.canonical()
        if sql_state == "legacy":
            with UnitOfWork(engine) as tx:
                after_sql = (
                    tx.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one(),
                    tuple(
                        tx.exec_driver_sql(
                            "SELECT type,name FROM sqlite_master ORDER BY type,name"
                        ).fetchall()
                    ),
                )
            assert after_sql == before_sql
        else:
            after_sql = _read_row(engine)
            if sql_state.startswith("closed_"):
                assert after_sql == before_sql
                assert after_sql["closure_id"] == str(original_sql_closure)
            else:
                assert after_sql["state"] == "closed_restore"
                assert after_sql["closure_id"] == str(marker_id)
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("records", ["neither", "intent_only", "ready_only"])
async def test_startup_missing_positive_records_close_eligible(tmp_path, monkeypatch, records):
    database = tmp_path.resolve() / records / "startup.db"
    _migrate(database, KEY)
    engine = create_sqlcipher_engine(database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    with UnitOfWork(engine) as tx:
        seed_genesis_in_tx(tx, fixture_intent())
        tx.commit()
    if records != "neither":
        name = "intent.json" if records == "intent_only" else "ready.json"
        with OwnershipStore(database).locked() as store:
            store.publish(name, b"synthetic unmatched record")
    existing = {
        name: _record_path(database, name).read_bytes()
        if _record_path(database, name).exists()
        else None
        for name in ("intent.json", "ready.json")
    }
    authority_observations = 0

    def forbidden_authority(layout):
        nonlocal authority_observations
        authority_observations += 1
        raise AssertionError(f"missing records observed authority for {layout}")

    monkeypatch.setattr(startup_module, "installed_ownership_context", forbidden_authority)
    monkeypatch.setattr(startup_module, "owner_home", lambda: tmp_path / "synthetic-home")
    monkeypatch.setattr(
        ownership_module,
        "sign_record",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError(f"startup signed records: {args!r} {kwargs!r}")
        ),
    )
    try:
        await DataLifecycleStartupReconciler(
            ownership_reconcile=InstallationOwnershipReconciler(database, factory).reconcile
        ).reconcile_pending()
        assert authority_observations == 0
        with OwnershipStore(database).locked() as store:
            assert store.require_fenced().reason == "inconsistent"
        assert _read_row(engine)["state"] == "closed_restore"
        assert {
            name: _record_path(database, name).read_bytes()
            if _record_path(database, name).exists()
            else None
            for name in ("intent.json", "ready.json")
        } == existing
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("schema", ["unavailable", "legacy"])
@pytest.mark.parametrize("positive_files", [False, True])
async def test_startup_unavailable_and_legacy_never_become_positive(
    tmp_path, monkeypatch, schema, positive_files
):
    database = tmp_path.resolve() / schema / str(positive_files) / "startup.db"
    _migrate(
        database,
        KEY,
        "head" if schema == "unavailable" else "0023_search_status_lifecycle",
    )
    engine = create_sqlcipher_engine(database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    if schema == "legacy":
        with UnitOfWork(engine) as tx:
            legacy_before = tuple(
                tx.exec_driver_sql(
                    "SELECT type,name FROM sqlite_master ORDER BY type,name"
                ).fetchall()
            )
    if positive_files:
        with OwnershipStore(database).locked() as store:
            store.publish("intent.json", b"synthetic prior intent")
            store.publish("ready.json", b"synthetic prior ready")
    authority_observations = 0

    def forbidden_authority(layout):
        nonlocal authority_observations
        authority_observations += 1
        raise AssertionError(f"negative SQL observed authority for {layout}")

    monkeypatch.setattr(startup_module, "installed_ownership_context", forbidden_authority)
    monkeypatch.setattr(startup_module, "owner_home", lambda: tmp_path / "synthetic-home")
    try:
        await DataLifecycleStartupReconciler(
            ownership_reconcile=InstallationOwnershipReconciler(database, factory).reconcile
        ).reconcile_pending()
        assert authority_observations == 0
        assert _record_path(database, "intent.json").exists() is positive_files
        assert _record_path(database, "ready.json").exists() is positive_files
        assert _record_path(database, "closed.json").exists() is positive_files
        if schema == "unavailable":
            expected = "closed_restore" if positive_files else "unavailable"
            assert _read_row(engine)["state"] == expected
        else:
            with UnitOfWork(engine) as tx:
                assert (
                    tuple(
                        tx.exec_driver_sql(
                            "SELECT type,name FROM sqlite_master ORDER BY type,name"
                        ).fetchall()
                    )
                    == legacy_before
                )
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault",
    [
        "missing_ready",
        "corrupt_ready",
        "corrupt_intent",
        "foreign_target",
        "foreign_key",
        "foreign_account",
        "foreign_home",
        "ready_epoch_mismatch",
        "ready_genesis_mismatch",
        "sql_scope_mismatch",
        "sql_owner_history",
    ],
)
async def test_startup_invalid_positive_provenance_fails_closed(issued_install, monkeypatch, fault):
    _, _, intent = _prepare(issued_install)
    assert _dispatch(issued_install).exit_code == 0
    database = issued_install.layout.database
    engine = create_sqlcipher_engine(database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    context = ownership_module.installed_ownership_context(issued_install.layout)
    intent_path = _record_path(database, "intent.json")
    ready_path = _record_path(database, "ready.json")
    if fault == "missing_ready":
        ready_path.unlink()
    elif fault == "corrupt_ready":
        _write_owner_only(ready_path, b"synthetic corrupt ready")
    elif fault == "corrupt_intent":
        _write_owner_only(intent_path, b"synthetic corrupt intent")
    elif fault in {"ready_epoch_mismatch", "ready_genesis_mismatch"}:
        mismatched = OwnershipReady(
            schema_version="tuntun.installation-ownership.ready.v1",
            intent_sha256=intent.digest(),
            installation_epoch=(
                str(UUID(int=301)) if fault == "ready_epoch_mismatch" else intent.installation_epoch
            ),
            database_genesis_id=(
                str(UUID(int=304))
                if fault == "ready_genesis_mismatch"
                else intent.database_genesis_id
            ),
        )
        _write_owner_only(
            ready_path,
            sign_record(mismatched.canonical(), READY_DOMAIN, context.signer),
        )
    elif fault == "sql_scope_mismatch":
        other = fixture_intent()
        with UnitOfWork(engine) as tx:
            trigger_sql = tx.exec_driver_sql(
                "SELECT sql FROM sqlite_master "
                "WHERE type='trigger' AND name='installation_ownership_transition'"
            ).scalar_one()
            tx.exec_driver_sql("DROP TRIGGER installation_ownership_transition")
            tx.exec_driver_sql(
                "UPDATE installation_ownership SET scope_json=?,scope_sha256=? WHERE singleton=1",
                (other.canonical().decode("utf-8"), other.digest()),
            )
            tx.exec_driver_sql(trigger_sql)
            tx.commit()
    elif fault == "sql_owner_history":
        _seed_owner(engine)
    before_records = {
        "intent.json": intent_path.read_bytes(),
        "ready.json": ready_path.read_bytes() if ready_path.exists() else None,
    }
    authority_observations = 0
    real_context = ownership_module.installed_ownership_context

    def observe_context(layout):
        nonlocal authority_observations
        authority_observations += 1
        value = real_context(layout)
        if fault == "foreign_target":
            return replace(value, target_id="target:foreign-synthetic")
        if fault == "foreign_key":
            foreign_der = (
                ec.generate_private_key(ec.SECP256R1())
                .public_key()
                .public_bytes(
                    serialization.Encoding.DER,
                    serialization.PublicFormat.SubjectPublicKeyInfo,
                )
            )
            return replace(value, public_der=foreign_der)
        if fault == "foreign_account":
            return replace(value, uid=value.uid + 1)
        if fault == "foreign_home":
            return replace(
                value,
                home_sha256="0" * 64,
                home_device=value.home_device + 1,
                home_inode=value.home_inode + 1,
            )
        return value

    monkeypatch.setattr(startup_module, "owner_home", lambda: issued_install.layout.home)
    monkeypatch.setattr(startup_module, "installed_ownership_context", observe_context)
    monkeypatch.setattr(
        ownership_module,
        "sign_record",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError(f"startup signed records: {args!r} {kwargs!r}")
        ),
    )
    try:
        await DataLifecycleStartupReconciler(
            ownership_reconcile=InstallationOwnershipReconciler(database, factory).reconcile
        ).reconcile_pending()
        assert authority_observations == (0 if fault == "missing_ready" else 1)
        with OwnershipStore(database).locked() as store:
            assert store.require_fenced().reason == "inconsistent"
        assert _read_row(engine)["state"] == "closed_restore"
        assert {
            "intent.json": intent_path.read_bytes(),
            "ready.json": ready_path.read_bytes() if ready_path.exists() else None,
        } == before_records
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("failure_kind", ["exception", "cancellation"])
async def test_startup_authority_unavailable_cannot_preserve_eligibility(
    issued_install, monkeypatch, failure_kind
):
    _prepare(issued_install)
    assert _dispatch(issued_install).exit_code == 0
    database = issued_install.layout.database
    engine = create_sqlcipher_engine(database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    records = {
        name: _record_path(database, name).read_bytes() for name in ("intent.json", "ready.json")
    }
    failure: BaseException
    if failure_kind == "exception":
        failure = RuntimeError("synthetic installed authority unavailable")
    else:
        failure = asyncio.CancelledError("synthetic installed authority cancellation")
    authority_observations = 0

    def fail_authority(layout):
        nonlocal authority_observations
        authority_observations += 1
        assert layout.home == issued_install.layout.home
        raise failure

    monkeypatch.setattr(startup_module, "owner_home", lambda: issued_install.layout.home)
    monkeypatch.setattr(startup_module, "installed_ownership_context", fail_authority)
    try:
        if failure_kind == "cancellation":
            with pytest.raises(asyncio.CancelledError) as caught:
                await DataLifecycleStartupReconciler(
                    ownership_reconcile=InstallationOwnershipReconciler(database, factory).reconcile
                ).reconcile_pending()
            assert caught.value is failure
        else:
            await DataLifecycleStartupReconciler(
                ownership_reconcile=InstallationOwnershipReconciler(database, factory).reconcile
            ).reconcile_pending()
        assert authority_observations == 1
        with OwnershipStore(database).locked() as store:
            assert store.require_fenced().reason == "inconsistent"
        assert {
            name: _record_path(database, name).read_bytes()
            for name in ("intent.json", "ready.json")
        } == records
        assert _read_row(engine)["state"] == (
            "eligible" if failure_kind == "cancellation" else "closed_restore"
        )
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("outcome", ["non_permission_failure", "terminal_sql"])
async def test_startup_positive_validation_preserves_terminal_or_exact_primary(
    issued_install, monkeypatch, outcome
):
    _prepare(issued_install)
    assert _dispatch(issued_install).exit_code == 0
    database = issued_install.layout.database
    engine = create_sqlcipher_engine(database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    closure_id = UUID(int=351)
    primary = MemoryError("synthetic non-permission positive validation failure")
    cause = ValueError("synthetic positive validation cause")
    primary.__cause__ = cause
    originals = []
    authority_observations = 0
    projections = 0
    downstream = 0
    real_factory_call = AsyncUnitOfWorkFactory.__call__
    real_context = ownership_module.installed_ownership_context
    real_exact = startup_module.require_exact_genesis_in_tx
    real_projection = startup_module.run_fenced_restore
    records = {
        name: _record_path(database, name).read_bytes() for name in ("intent.json", "ready.json")
    }

    def observe_factory_call(shared_factory):
        original = real_factory_call(shared_factory)
        if shared_factory is factory:
            originals.append(original)
        return original

    def observe_context(layout):
        nonlocal authority_observations
        authority_observations += 1
        assert len(originals) == 1 and originals[0].terminal_release_complete
        if outcome == "terminal_sql":
            with UnitOfWork(engine) as tx:
                close_ownership_in_tx(
                    tx,
                    state="closed_failed",
                    closure_id=str(closure_id),
                )
                tx.commit()
        return real_context(layout)

    def validate_then_fail(tx, intent):
        real_exact(tx, intent)
        raise primary

    async def observe_projection(**kwargs):
        nonlocal projections
        projections += 1
        return await real_projection(**kwargs)

    class Downstream:
        async def reconcile_pending(self):
            nonlocal downstream
            downstream += 1
            return ()

    monkeypatch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_factory_call)
    monkeypatch.setattr(startup_module, "owner_home", lambda: issued_install.layout.home)
    monkeypatch.setattr(startup_module, "installed_ownership_context", observe_context)
    monkeypatch.setattr(startup_module, "run_fenced_restore", observe_projection)
    if outcome == "non_permission_failure":
        monkeypatch.setattr(startup_module, "require_exact_genesis_in_tx", validate_then_fail)
    try:
        startup = DataLifecycleStartupReconciler(
            ownership_reconcile=InstallationOwnershipReconciler(database, factory).reconcile,
            profile_deletions=Downstream(),
        )
        if outcome == "non_permission_failure":
            with pytest.raises(MemoryError) as caught:
                await startup.reconcile_pending()
            assert caught.value is primary and primary.__cause__ is cause
            assert projections == downstream == 0
            assert len(originals) == 2
            assert _read_row(engine)["state"] == "eligible"
            with OwnershipStore(database).locked() as store:
                assert store.require_fenced().reason == "inconsistent"
        else:
            await startup.reconcile_pending()
            assert projections == 1 and downstream == 1
            assert len(originals) == 3
            row = _read_row(engine)
            assert row["state"] == "closed_failed"
            assert row["closure_id"] == str(closure_id)
            with OwnershipStore(database).locked() as store:
                fence = store.require_fenced()
            assert fence.reason == "failed_install"
            assert fence.first_operation_id == str(closure_id)
        assert authority_observations == 1
        assert all(original.terminal_release_complete for original in originals)
        assert {
            name: _record_path(database, name).read_bytes()
            for name in ("intent.json", "ready.json")
        } == records
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "malformation",
    ["current_row", "missing_version", "malformed_version", "ownership_view", "old_head"],
)
async def test_startup_malformed_sql_fences_and_stops(tmp_path, monkeypatch, malformation):
    database = tmp_path.resolve() / malformation / "startup.db"
    revision = "head" if malformation == "current_row" else "0023_search_status_lifecycle"
    _migrate(database, KEY, revision)
    engine = create_sqlcipher_engine(database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    with UnitOfWork(engine) as tx:
        if malformation == "current_row":
            tx.exec_driver_sql("DROP TRIGGER installation_ownership_transition")
            tx.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
            tx.exec_driver_sql("UPDATE installation_ownership SET revision=-1 WHERE singleton=1")
        elif malformation == "missing_version":
            tx.exec_driver_sql("DELETE FROM alembic_version")
        elif malformation == "malformed_version":
            tx.exec_driver_sql("UPDATE alembic_version SET version_num='not-a-real-head'")
        elif malformation == "ownership_view":
            tx.exec_driver_sql("CREATE VIEW installation_ownership AS SELECT 1 AS singleton")
        else:
            tx.exec_driver_sql("UPDATE alembic_version SET version_num='0000_unknown'")
        tx.commit()
    projections = 0
    downstream = 0

    async def forbidden_projection(**kwargs):
        nonlocal projections
        projections += 1
        raise AssertionError(f"malformed SQL projected: {kwargs!r}")

    class Downstream:
        async def reconcile_pending(self):
            nonlocal downstream
            downstream += 1
            return ()

    monkeypatch.setattr(startup_module, "run_fenced_restore", forbidden_projection)
    monkeypatch.setattr(startup_module, "owner_home", lambda: tmp_path / "synthetic-home")
    try:
        with pytest.raises(PermissionError) as caught:
            await DataLifecycleStartupReconciler(
                ownership_reconcile=InstallationOwnershipReconciler(database, factory).reconcile,
                profile_deletions=Downstream(),
            ).reconcile_pending()
        assert str(caught.value) in {
            "ownership_projection_invalid",
            "ownership_legacy_schema_invalid",
        }
        assert projections == downstream == 0
        with OwnershipStore(database).locked() as store:
            assert store.require_fenced().reason == "inconsistent"
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("failure_kind", ["missing", "wrong_key"])
async def test_startup_missing_database_and_wrong_key_do_not_initialize(
    tmp_path, monkeypatch, failure_kind
):
    database = tmp_path.resolve() / failure_kind / "startup.db"
    database.parent.mkdir(mode=0o700, parents=True)
    if failure_kind == "wrong_key":
        _migrate(database, OTHER_KEY)
    engine = create_sqlcipher_engine(database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    authority_observations = 0

    def forbidden_authority(layout):
        nonlocal authority_observations
        authority_observations += 1
        raise AssertionError(f"unusable database observed authority for {layout}")

    monkeypatch.setattr(startup_module, "installed_ownership_context", forbidden_authority)
    monkeypatch.setattr(startup_module, "owner_home", lambda: tmp_path / "synthetic-home")
    try:
        with pytest.raises((PermissionError, RuntimeError, DatabaseError)):
            await DataLifecycleStartupReconciler(
                ownership_reconcile=InstallationOwnershipReconciler(database, factory).reconcile
            ).reconcile_pending()
        assert authority_observations == 0
        assert not _record_path(database, "intent.json").exists()
        assert not _record_path(database, "ready.json").exists()
        if failure_kind == "missing":
            assert not database.exists()
        with OwnershipStore(database).locked() as store:
            assert store.require_fenced().reason == "inconsistent"
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("malformation", ["invalid_closed", "symlink_intent", "directory_closed"])
async def test_startup_malformed_store_is_not_repaired(tmp_path, monkeypatch, malformation):
    database = tmp_path.resolve() / malformation / "startup.db"
    _migrate(database, KEY)
    engine = create_sqlcipher_engine(database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    with UnitOfWork(engine) as tx:
        seed_genesis_in_tx(tx, fixture_intent())
        tx.commit()
    root = database.parent / "ownership-continuity"
    with OwnershipStore(database).locked():
        pass
    target: Path
    if malformation == "invalid_closed":
        target = root / "closed.json"
        _write_owner_only(target, b"synthetic invalid closure")
    elif malformation == "symlink_intent":
        outside = database.parent / "outside-intent"
        _write_owner_only(outside, b"synthetic outside record")
        target = root / "intent.json"
        target.symlink_to(outside)
    else:
        target = root / "closed.json"
        target.mkdir(mode=0o700)
    before = target.lstat()
    authority_observations = 0

    def forbidden_authority(layout):
        nonlocal authority_observations
        authority_observations += 1
        raise AssertionError(f"unsafe store observed authority for {layout}")

    monkeypatch.setattr(startup_module, "installed_ownership_context", forbidden_authority)
    monkeypatch.setattr(startup_module, "owner_home", lambda: tmp_path / "synthetic-home")
    try:
        with pytest.raises((PermissionError, IsADirectoryError, OSError, ValidationError)):
            await DataLifecycleStartupReconciler(
                ownership_reconcile=InstallationOwnershipReconciler(database, factory).reconcile
            ).reconcile_pending()
        assert authority_observations == 0
        after = target.lstat()
        assert (after.st_dev, after.st_ino, after.st_mode) == (
            before.st_dev,
            before.st_ino,
            before.st_mode,
        )
        if malformation == "invalid_closed":
            assert target.read_bytes() == b"synthetic invalid closure"
        elif malformation == "symlink_intent":
            assert target.is_symlink()
        else:
            assert target.is_dir()
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
async def test_startup_wrong_factory_target_never_projects_other_database(tmp_path, monkeypatch):
    requested = tmp_path.resolve() / "requested" / "a.db"
    other = tmp_path.resolve() / "other" / "b.db"
    for path in (requested, other):
        _migrate(path, KEY)
    before_other = _native_row(other)
    engine = create_sqlcipher_engine(other, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    authority_observations = 0
    projections = 0

    def forbidden_authority(layout):
        nonlocal authority_observations
        authority_observations += 1
        raise AssertionError(f"wrong target observed authority for {layout}")

    async def forbidden_projection(**kwargs):
        nonlocal projections
        projections += 1
        raise AssertionError(f"wrong target projected: {kwargs!r}")

    monkeypatch.setattr(startup_module, "installed_ownership_context", forbidden_authority)
    monkeypatch.setattr(startup_module, "run_fenced_restore", forbidden_projection)
    monkeypatch.setattr(startup_module, "owner_home", lambda: tmp_path / "synthetic-home")
    try:
        with pytest.raises(PermissionError, match="restore_projection_database_mismatch"):
            await DataLifecycleStartupReconciler(
                ownership_reconcile=InstallationOwnershipReconciler(requested, factory).reconcile
            ).reconcile_pending()
        assert authority_observations == projections == 0
        assert _native_row(other) == before_other
        with OwnershipStore(requested).locked() as store:
            assert store.require_fenced().reason == "inconsistent"
        assert not _record_path(other, "closed.json").exists()
        assert not factory.terminal_cleanup_quarantined
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ["positive_validation", "negative_projection"])
async def test_startup_rechecks_each_original_target(issued_install, tmp_path, monkeypatch, stage):
    requested = issued_install.layout.database
    other = tmp_path.resolve() / f"other-{stage}" / "b.db"
    _migrate(other, KEY)
    if stage == "positive_validation":
        _prepare(issued_install)
        assert _dispatch(issued_install).exit_code == 0
        before_records = {
            name: _record_path(requested, name).read_bytes()
            for name in ("intent.json", "ready.json")
        }
    else:
        _migrate(requested, KEY)
        with OwnershipStore(requested).locked() as store:
            store.publish("intent.json", b"synthetic prior intent")
            store.publish("ready.json", b"synthetic prior ready")
        before_records = {}
    before_other = _native_row(other)
    opens = []
    real_open = engine_module.open_sqlcipher

    def routed_open(path, key):
        assert path == requested and key == KEY
        destination = other if opens else requested
        opens.append(destination)
        return real_open(destination, key)

    monkeypatch.setattr(engine_module, "open_sqlcipher", routed_open)
    engine = create_sqlcipher_engine(requested, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    authority_observations = 0
    real_context = ownership_module.installed_ownership_context
    monkeypatch.setattr(startup_module, "owner_home", lambda: issued_install.layout.home)

    def observe_context(layout):
        nonlocal authority_observations
        authority_observations += 1
        return real_context(layout)

    monkeypatch.setattr(startup_module, "installed_ownership_context", observe_context)
    try:
        with pytest.raises(PermissionError, match="restore_projection_database_mismatch"):
            await DataLifecycleStartupReconciler(
                ownership_reconcile=InstallationOwnershipReconciler(requested, factory).reconcile
            ).reconcile_pending()
        assert opens == [requested, other]
        assert authority_observations == (1 if stage == "positive_validation" else 0)
        assert _native_row(other) == before_other
        with OwnershipStore(requested).locked() as store:
            assert store.require_fenced().reason == "inconsistent"
        if stage == "positive_validation":
            assert {
                name: _record_path(requested, name).read_bytes()
                for name in ("intent.json", "ready.json")
            } == before_records
            assert _native_row(requested)[0] == "eligible"
        else:
            assert _native_row(requested)[0] == "unavailable"
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("failure_kind", ["none", "error", "cancellation", "omitted"])
async def test_startup_hook_orders_cleanup_and_propagates_failure(failure_kind):
    events = []
    failure = (
        asyncio.CancelledError("synthetic ownership cancellation")
        if failure_kind == "cancellation"
        else RuntimeError("synthetic ownership failure")
    )

    class Switcher:
        async def rollback_incomplete_restore(self):
            events.append("rollback")

    class Stager:
        async def rollback_incomplete_stage(self):
            events.append("stager")

    class Deletions:
        async def reconcile_pending(self):
            events.append("deletion")
            return ()

    class Results:
        async def cleanup_orphaned_results(self, *, limit):
            assert limit == 1024
            events.append("result")
            return ()

    async def ownership():
        events.append("ownership")
        if failure_kind in {"error", "cancellation"}:
            raise failure

    callback = None if failure_kind == "omitted" else ownership
    service = DataLifecycleStartupReconciler(
        restore_switcher=Switcher(),
        restore_stager=Stager(),
        ownership_reconcile=callback,
        profile_deletions=Deletions(),
        action_results=Results(),
    )
    if failure_kind in {"error", "cancellation"}:
        with pytest.raises(BaseException) as caught:
            await service.reconcile_pending()
        assert caught.value is failure
        assert events == ["rollback", "stager", "ownership"]
    else:
        await service.reconcile_pending()
        expected = ["rollback", "stager"]
        if failure_kind == "none":
            expected.append("ownership")
        assert events == [*expected, "deletion", "result"]


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ["classification", "positive_validation"])
async def test_startup_inspection_retries_exact_original_before_projection(
    issued_install, tmp_path, monkeypatch, stage
):
    if stage == "positive_validation":
        _prepare(issued_install)
        assert _dispatch(issued_install).exit_code == 0
        database = issued_install.layout.database
    else:
        database = tmp_path.resolve() / "classification" / "startup.db"
        _migrate(database, KEY)
        engine_seed = create_sqlcipher_engine(database, KEY)
        try:
            with UnitOfWork(engine_seed) as tx:
                seed_genesis_in_tx(tx, fixture_intent())
                tx.commit()
        finally:
            engine_seed.dispose()
    engine = create_sqlcipher_engine(database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    failure = RuntimeError(f"synthetic transient {stage} close failure")
    real_observe = startup_module._observe
    real_close = Connection.close
    real_run_fenced_restore = startup_module.run_fenced_restore
    real_factory_call = AsyncUnitOfWorkFactory.__call__
    captured = {}
    originals = []
    close_attempts = 0
    projections = 0
    downstream = 0
    authority_observations = 0
    real_context = ownership_module.installed_ownership_context

    def observe_factory_call(shared_factory):
        original = real_factory_call(shared_factory)
        if shared_factory is factory:
            originals.append(original)
        return original

    def observe(tx, requested_database, positive):
        result = real_observe(tx, requested_database, positive)
        selected = (stage == "classification" and positive is None) or (
            stage == "positive_validation" and positive is not None
        )
        if selected and "wrapper" not in captured:
            captured["wrapper"] = tx.connection
        return result

    def transient_close(wrapper):
        nonlocal close_attempts
        if wrapper is captured.get("wrapper"):
            close_attempts += 1
            if close_attempts == 1:
                raise failure
        return real_close(wrapper)

    async def observe_projection(**kwargs):
        nonlocal projections
        projections += 1
        return await real_run_fenced_restore(**kwargs)

    def observe_context(layout):
        nonlocal authority_observations
        authority_observations += 1
        assert originals[0].terminal_release_complete
        return real_context(layout)

    class Downstream:
        async def reconcile_pending(self):
            nonlocal downstream
            downstream += 1
            return ()

    monkeypatch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_factory_call)
    monkeypatch.setattr(startup_module, "_observe", observe)
    monkeypatch.setattr(Connection, "close", transient_close)
    monkeypatch.setattr(startup_module, "run_fenced_restore", observe_projection)
    monkeypatch.setattr(startup_module, "owner_home", lambda: issued_install.layout.home)
    monkeypatch.setattr(startup_module, "installed_ownership_context", observe_context)
    try:
        with pytest.raises(RuntimeError) as caught:
            await DataLifecycleStartupReconciler(
                ownership_reconcile=InstallationOwnershipReconciler(database, factory).reconcile,
                profile_deletions=Downstream(),
            ).reconcile_pending()
        assert caught.value is failure
        assert close_attempts == 2
        assert projections == downstream == 0
        assert all(original.terminal_release_complete for original in originals)
        assert authority_observations == (1 if stage == "positive_validation" else 0)
        first_attempt_count = len(originals)
        with OwnershipStore(database).locked() as store:
            assert store.require_fenced().reason == "inconsistent"
        await DataLifecycleStartupReconciler(
            ownership_reconcile=InstallationOwnershipReconciler(database, factory).reconcile
        ).reconcile_pending()
        assert projections == 1
        assert all(original.terminal_release_complete for original in originals)
        assert len(originals) == first_attempt_count + 2
        assert _read_row(engine)["state"] == "closed_restore"
    finally:
        monkeypatch.setattr(Connection, "close", real_close)
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("primary_kind", ["ordinary", "cancellation", "hostile_notes"])
async def test_startup_inspection_quarantine_preserves_primary(tmp_path, monkeypatch, primary_kind):
    database = tmp_path.resolve() / primary_kind / "startup.db"
    _migrate(database, KEY)
    engine = create_sqlcipher_engine(database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    if primary_kind == "cancellation":
        primary: BaseException = asyncio.CancelledError("synthetic inspection cancellation")
    else:
        primary = RuntimeError("synthetic inspection failure")
    if primary_kind == "hostile_notes":
        primary.__notes__ = ()
    cause = ValueError("synthetic original cause")
    primary.__cause__ = cause
    validator = MemoryError("synthetic quarantine validator failure")
    real_observe = startup_module._observe
    real_run_sync = AsyncUnitOfWork.run_sync
    real_aclose = AsyncUnitOfWork.aclose
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    real_init = startup_module._InspectionLease.__init__
    observed = {
        "aclose_attempts": 0,
        "close_attempts": 0,
        "authority": 0,
        "projection": 0,
        "downstream": 0,
    }

    def observe_init(lease, target, shared_factory):
        real_init(lease, target, shared_factory)
        observed["lease"] = lease

    def fail_observe(tx, requested_database, positive):
        result = real_observe(tx, requested_database, positive)
        assert positive is None
        observed["native"] = tx.connection.connection.driver_connection
        observed["result"] = result
        if primary_kind == "cancellation":
            return result
        raise primary

    async def fail_at_caller_boundary(original, operation):
        result = await real_run_sync(original, operation)
        if primary_kind == "cancellation" and original is observed["lease"].original:
            try:
                raise primary
            except asyncio.CancelledError as boundary_primary:
                observed["boundary_primary"] = boundary_primary
                raise
        return result

    async def observe_aclose(original):
        if original is observed["lease"].original:
            observed["aclose_attempts"] += 1
        return await real_aclose(original)

    def fail_close(native):
        if native is observed.get("native"):
            observed["close_attempts"] += 1
            raise RuntimeError("synthetic persistent native close failure")
        return real_close(native)

    def fail_validator(original):
        lease = observed["lease"]
        assert lease.original is original
        assert lease._denied
        assert factory._terminal_quarantine_original is original
        raise validator

    def forbidden_authority(layout):
        observed["authority"] += 1
        raise AssertionError(f"quarantine observed authority for {layout}")

    async def forbidden_projection(**kwargs):
        observed["projection"] += 1
        raise AssertionError(f"quarantine projected: {kwargs!r}")

    class Downstream:
        async def reconcile_pending(self):
            observed["downstream"] += 1
            return ()

    monkeypatch.setattr(startup_module._InspectionLease, "__init__", observe_init)
    monkeypatch.setattr(startup_module, "_observe", fail_observe)
    monkeypatch.setattr(AsyncUnitOfWork, "run_sync", fail_at_caller_boundary)
    monkeypatch.setattr(AsyncUnitOfWork, "aclose", observe_aclose)
    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", fail_close)
    monkeypatch.setattr(factory, "quarantine_original_uow", fail_validator)
    monkeypatch.setattr(startup_module, "installed_ownership_context", forbidden_authority)
    monkeypatch.setattr(startup_module, "run_fenced_restore", forbidden_projection)
    monkeypatch.setattr(startup_module, "owner_home", lambda: tmp_path / "synthetic-home")
    lease = None
    try:
        with pytest.raises(BaseException) as caught:
            await DataLifecycleStartupReconciler(
                ownership_reconcile=InstallationOwnershipReconciler(database, factory).reconcile,
                profile_deletions=Downstream(),
            ).reconcile_pending()
        assert caught.value is primary
        if primary_kind == "cancellation":
            assert caught.value is observed["boundary_primary"]
        assert primary.__cause__ is cause
        if primary_kind == "hostile_notes":
            assert primary.__notes__ == ()
        lease = observed["lease"]
        assert lease.factory is factory and lease.original is not None
        assert not lease.original.terminal_release_complete
        assert lease.quarantined and factory.terminal_cleanup_quarantined
        assert factory._terminal_quarantine_original is lease.original
        assert observed["aclose_attempts"] == 3
        assert observed["close_attempts"] == 4
        assert observed["authority"] == observed["projection"] == observed["downstream"] == 0
        with (
            pytest.raises(PermissionError, match="ownership_busy"),
            OwnershipStore(database).locked(),
        ):
            raise AssertionError("quarantine released installation lease")
        with pytest.raises(RuntimeError, match="sqlcipher_terminal_cleanup_quarantined"):
            factory()
    finally:
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close)
        lease = observed.get("lease")
        if lease is not None and lease.original is not None:
            await lease.original.aclose()
            assert lease.original.terminal_release_complete
            await asyncio.get_running_loop().run_in_executor(factory._executor, engine.dispose)
            factory._executor.shutdown(wait=True, cancel_futures=False)
            lease._context.__exit__(None, None, None)
        else:
            await factory.aclose()
            engine.dispose()


@pytest.mark.asyncio
async def test_startup_post_unlock_failure_keeps_installation_lease(tmp_path, monkeypatch):
    database = tmp_path.resolve() / "post-unlock" / "startup.db"
    _migrate(database, KEY)
    engine = create_sqlcipher_engine(database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    primary = RuntimeError("synthetic post-unlock source release failure")
    real_release = AsyncUnitOfWork._release_result_sources_after_unlock
    real_factory_call = AsyncUnitOfWorkFactory.__call__
    real_init = startup_module._InspectionLease.__init__
    observed = {"attempts": 0}

    def observe_init(lease, target, shared_factory):
        real_init(lease, target, shared_factory)
        observed["lease"] = lease

    def observe_factory_call(shared_factory):
        original = real_factory_call(shared_factory)
        if shared_factory is factory and "original" not in observed:
            observed["original"] = original
        return original

    def fail_release(original):
        if original is observed.get("original"):
            observed["attempts"] += 1
            raise primary
        return real_release(original)

    monkeypatch.setattr(startup_module._InspectionLease, "__init__", observe_init)
    monkeypatch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_factory_call)
    monkeypatch.setattr(AsyncUnitOfWork, "_release_result_sources_after_unlock", fail_release)
    lease = None
    try:
        with pytest.raises(RuntimeError) as caught:
            await InstallationOwnershipReconciler(database, factory).reconcile()
        assert caught.value is primary
        lease = observed["lease"]
        original = observed["original"]
        assert lease.original is original and lease.factory is factory
        assert not original.terminal_release_complete
        assert not factory._transaction_lock.locked()
        assert observed["attempts"] == 3
        assert lease.quarantined and factory.terminal_cleanup_quarantined
        with (
            pytest.raises(PermissionError, match="ownership_busy"),
            OwnershipStore(database).locked(),
        ):
            raise AssertionError("post-unlock failure released installation lease")
    finally:
        monkeypatch.setattr(AsyncUnitOfWork, "_release_result_sources_after_unlock", real_release)
        lease = observed.get("lease")
        if lease is not None and lease.original is not None:
            await lease.original.aclose()
            assert lease.original.terminal_release_complete
            await asyncio.get_running_loop().run_in_executor(factory._executor, engine.dispose)
            factory._executor.shutdown(wait=True, cancel_futures=False)
            lease._context.__exit__(None, None, None)
        else:
            await factory.aclose()
            engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("decision_fails", [True, False])
async def test_startup_lease_exit_failure_preserves_decision_primary(
    tmp_path, monkeypatch, decision_fails
):
    database = tmp_path.resolve() / "lease-exit" / str(decision_fails) / "startup.db"
    _migrate(database, KEY)
    engine = create_sqlcipher_engine(database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    with UnitOfWork(engine) as seed:
        seed_genesis_in_tx(seed, fixture_intent())
        seed.commit()
    primary = RuntimeError("synthetic decision failure")
    primary.__notes__ = ()
    cause = ValueError("synthetic original cause")
    primary.__cause__ = cause
    cleanup = RuntimeError("synthetic delegated context cleanup failure")
    observed = {"releases": 0, "projection": 0, "downstream": 0}
    real_init = startup_module._InspectionLease.__init__
    real_decide = startup_module.InstallationOwnershipReconciler._decide

    class DelegateThenFail:
        def __init__(self, actual):
            self.actual = actual

        def __enter__(self):
            return self.actual.__enter__()

        def __exit__(self, kind, error, traceback):
            self.actual.__exit__(kind, error, traceback)
            observed["releases"] += 1
            raise cleanup

    def observe_init(lease, target, shared_factory):
        real_init(lease, target, shared_factory)
        observed["lease"] = lease
        lease._context = DelegateThenFail(lease._context)

    async def observe_decide(reconciler, store, lease):
        operation_id = await real_decide(reconciler, store, lease)
        assert operation_id is not None
        assert lease.original is not None and lease.original.terminal_release_complete
        if decision_fails:
            raise primary
        return operation_id

    async def forbidden_projection(**kwargs):
        observed["projection"] += 1
        raise AssertionError(f"lease exit failure admitted projection: {kwargs!r}")

    class Downstream:
        async def reconcile_pending(self):
            observed["downstream"] += 1
            return ()

    monkeypatch.setattr(startup_module._InspectionLease, "__init__", observe_init)
    monkeypatch.setattr(startup_module.InstallationOwnershipReconciler, "_decide", observe_decide)
    monkeypatch.setattr(startup_module, "run_fenced_restore", forbidden_projection)
    try:
        startup = DataLifecycleStartupReconciler(
            ownership_reconcile=startup_module.InstallationOwnershipReconciler(
                database, factory
            ).reconcile,
            profile_deletions=Downstream(),
        )
        with pytest.raises(RuntimeError) as caught:
            await startup.reconcile_pending()
        assert caught.value is (primary if decision_fails else cleanup)
        if decision_fails:
            assert primary.__cause__ is cause and primary.__notes__ == ()
        lease = observed["lease"]
        assert lease.original.terminal_release_complete and not lease.quarantined
        assert not factory.terminal_cleanup_quarantined
        assert observed["releases"] == 1
        assert observed["projection"] == observed["downstream"] == 0
        assert lease in ownership_module._POSITIVE_QUARANTINE
        with OwnershipStore(database).locked() as store:
            assert store.require_fenced().reason == "inconsistent"
        with UnitOfWork(engine) as check:
            assert ownership_row_in_tx(check)["state"] == "eligible"
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
async def test_startup_prebind_unknown_native_is_not_adopted(tmp_path, monkeypatch):
    database = tmp_path.resolve() / "prebind" / "startup.db"
    _migrate(database, KEY)
    engine = create_sqlcipher_engine(database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    real_init = startup_module._InspectionLease.__init__
    observed = {"authority": 0, "projection": 0}

    def observe_init(lease, target, shared_factory):
        real_init(lease, target, shared_factory)
        observed["lease"] = lease

    def forbidden_authority(layout):
        observed["authority"] += 1
        raise AssertionError(f"prebind fault observed authority for {layout}")

    async def forbidden_projection(**kwargs):
        observed["projection"] += 1
        raise AssertionError(f"prebind fault projected: {kwargs!r}")

    monkeypatch.setattr(startup_module._InspectionLease, "__init__", observe_init)
    monkeypatch.setattr(startup_module, "installed_ownership_context", forbidden_authority)
    monkeypatch.setattr(startup_module, "run_fenced_restore", forbidden_projection)
    monkeypatch.setattr(startup_module, "owner_home", lambda: tmp_path / "synthetic-home")
    fault = _PrebindFault(monkeypatch)
    lease = None
    try:
        with pytest.raises(SQLCipherCleanupError) as caught:
            await InstallationOwnershipReconciler(database, factory).reconcile()
        error = caught.value
        lease = observed["lease"]
        original = lease.original
        assert original is not None and not original.terminal_release_complete
        assert lease.quarantined and factory.terminal_cleanup_quarantined
        assert len(fault.originals) == 1 and fault.attempts == [fault.originals[0][0]]
        native, guard, creator = fault.originals[0]
        assert creator != get_ident()
        assert error.connection is native and error.guard is guard
        assert error.initialization_error is fault.initialization
        assert error.close_error is fault.close_failure
        assert error.__cause__ is fault.close_failure
        assert original._sync is not None
        terminal = original._sync._native_terminal
        assert terminal._pending_initialization is error
        assert terminal.native is None and terminal.guard is None
        assert observed["authority"] == observed["projection"] == 0
        with (
            pytest.raises(PermissionError, match="ownership_busy"),
            OwnershipStore(database).locked(),
        ):
            raise AssertionError("prebind fault released installation lease")
    finally:
        fault.restore_methods()
        lease = observed.get("lease")
        if lease is not None:
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(factory._executor, fault.close_exact_originals_on_creator)
            await loop.run_in_executor(factory._executor, engine.dispose)
            factory._executor.shutdown(wait=True, cancel_futures=False)
            lease._context.__exit__(None, None, None)
        else:
            await factory.aclose()
            engine.dispose()
    assert connection_module._registry_snapshot(database) is None
    assert lease is not None and not lease.original.terminal_release_complete


@pytest.mark.asyncio
async def test_startup_repeated_cancellation_drains_original(tmp_path, monkeypatch):
    database = tmp_path.resolve() / "cancellation" / "startup.db"
    _migrate(database, KEY)
    engine = create_sqlcipher_engine(database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    loop = asyncio.get_running_loop()
    entered = asyncio.Event()
    release = Event()
    real_observe = startup_module._observe
    real_factory_call = AsyncUnitOfWorkFactory.__call__
    originals = []
    observed = {"authority": 0, "projection": 0}

    def observe_factory_call(shared_factory):
        original = real_factory_call(shared_factory)
        if shared_factory is factory:
            originals.append(original)
        return original

    def gated_observe(tx, requested_database, positive):
        result = real_observe(tx, requested_database, positive)
        loop.call_soon_threadsafe(entered.set)
        assert release.wait(WAIT_SECONDS), "startup worker gate not released"
        return result

    def forbidden_authority(layout):
        observed["authority"] += 1
        raise AssertionError(f"cancelled startup observed authority for {layout}")

    async def forbidden_projection(**kwargs):
        observed["projection"] += 1
        raise AssertionError(f"cancelled startup projected: {kwargs!r}")

    monkeypatch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_factory_call)
    monkeypatch.setattr(startup_module, "_observe", gated_observe)
    monkeypatch.setattr(startup_module, "installed_ownership_context", forbidden_authority)
    monkeypatch.setattr(startup_module, "run_fenced_restore", forbidden_projection)
    monkeypatch.setattr(startup_module, "owner_home", lambda: tmp_path / "synthetic-home")
    task = asyncio.create_task(
        DataLifecycleStartupReconciler(
            ownership_reconcile=InstallationOwnershipReconciler(database, factory).reconcile
        ).reconcile_pending()
    )
    try:
        await asyncio.wait_for(entered.wait(), WAIT_SECONDS)
        task.cancel("first startup cancellation")
        await asyncio.sleep(0)
        task.cancel("later startup cancellation")
        with (
            pytest.raises(PermissionError, match="ownership_busy"),
            OwnershipStore(database).locked(),
        ):
            raise AssertionError("cancellation released active installation lease")
        assert not task.done()
        release.set()
        with pytest.raises(asyncio.CancelledError) as caught:
            await asyncio.wait_for(task, WAIT_SECONDS)
        assert caught.value.args == ("first startup cancellation",)
        assert len(originals) == 1 and originals[0].terminal_release_complete
        assert observed["authority"] == observed["projection"] == 0
        assert not factory.terminal_cleanup_quarantined
        with OwnershipStore(database).locked() as store:
            assert store.require_fenced().reason == "inconsistent"
    finally:
        release.set()
        if not task.done():
            task.cancel()
        await asyncio.wait_for(asyncio.gather(task, return_exceptions=True), WAIT_SECONDS)
        await factory.aclose()
        engine.dispose()
