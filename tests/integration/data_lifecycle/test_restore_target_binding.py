from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest
from tuntun_core.adapters.sqlcipher import engine as engine_module
from tuntun_core.adapters.sqlcipher import restore_ownership as projection
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.installation_ownership import seed_genesis_in_tx
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.deploy.ownership_store import OwnershipStore
from tuntun_core.services.data_lifecycle import restore_reconciliation as reconciliation
from tuntun_core.services.data_lifecycle.restore_reconciliation import (
    restore_requires_reconciliation,
)

from tests.integration.data_lifecycle.test_restore_ownership_projection import _migrate
from tests.integration.storage.test_installation_ownership import fixture_intent

KEY = bytes(range(32))


def _row(path: Path):
    native = open_sqlcipher(path, KEY)
    try:
        return native.execute(
            "SELECT state,revision,scope_sha256,closure_id "
            "FROM installation_ownership WHERE singleton=1"
        ).fetchone()
    finally:
        native.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("routing", ["wrong", "switch", "matching"])
async def test_projection_binds_requested_database_on_its_original(tmp_path, monkeypatch, routing):
    root = tmp_path.resolve()
    requested = root / "requested" / "a.db"
    other = root / "other" / "b.db"
    for path in (requested, other):
        _migrate(path, KEY)
    seed_engine = create_sqlcipher_engine(other, KEY)
    try:
        with UnitOfWork(seed_engine) as seed:
            seed_genesis_in_tx(seed, fixture_intent())
            seed.commit()
    finally:
        seed_engine.dispose()
    before_a, before_b = _row(requested), _row(other)
    assert before_a[0] == "unavailable" and before_b[0] == "eligible"

    selected = other if routing == "wrong" else requested
    opens = []
    real_open = engine_module.open_sqlcipher

    def routed_open(path, key):
        assert path == selected and key == KEY
        destination = other if routing == "switch" and opens else path
        opens.append(destination)
        return real_open(destination, key)

    monkeypatch.setattr(engine_module, "open_sqlcipher", routed_open)
    engine = create_sqlcipher_engine(selected, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    originals = []
    run_errors = []
    real_enter = AsyncUnitOfWork.__aenter__
    real_run_sync = AsyncUnitOfWork.run_sync

    async def observe_enter(original):
        originals.append(original)
        return await real_enter(original)

    async def observe_run_sync(original, operation):
        try:
            return await real_run_sync(original, operation)
        except BaseException as error:
            run_errors.append(error)
            raise

    published = []
    operation_id = uuid4()

    async def publication(completion, holder):
        fence = holder.ownership.require_fenced()
        assert fence.first_operation_id == str(operation_id)
        published.append("completed")
        completion.mark_completed()
        return "publication-receipt"

    try:
        if routing == "switch":
            # First open honestly targets A; later projection must independently
            # inspect its own actual connection, which this creator routes to B.
            async with factory() as prior:
                first_main = await prior.run_sync(
                    lambda tx: tuple(
                        row[2]
                        for row in tx.exec_driver_sql("PRAGMA database_list").fetchall()
                        if row[1] == "main"
                    )
                )
            assert prior.terminal_release_complete
            assert first_main == (str(requested),)
        monkeypatch.setattr(AsyncUnitOfWork, "__aenter__", observe_enter)
        monkeypatch.setattr(AsyncUnitOfWork, "run_sync", observe_run_sync)
        caught = None
        result = None
        try:
            result = await projection.run_fenced_restore(
                database=requested,
                factory=factory,
                operation_id=operation_id,
                publish=publication,
            )
        except PermissionError as error:
            caught = error
        after_a, after_b = _row(requested), _row(other)
        assert published == ["completed"]
        assert len(originals) == 1
        original = originals[0]
        assert original.terminal_release_complete
        assert original.transaction_outcome is not None
        assert original.transaction_outcome.exit_complete is True
        assert not factory.terminal_cleanup_quarantined
        assert not any(holder.factory is factory for holder in projection._PUBLISHER_LEASES)
        with OwnershipStore(requested).locked() as store:
            fence = store.require_fenced()
            assert fence.first_operation_id == str(operation_id)
            assert fence.reason == "restore"
        assert not (other.parent / "ownership-continuity" / "closed.json").exists()
        assert opens == ([requested, other] if routing == "switch" else [selected])
        if routing == "matching":
            assert caught is None and result == "publication-receipt"
            assert after_a[0] == "closed_restore" and after_a[3] == str(operation_id)
            assert after_b == before_b
            assert original.transaction_outcome.state == "committed"
        else:
            # Baseline fails here with A unavailable, B closed_restore and a
            # successful return; this is the concrete existing-entrypoint RED.
            assert caught is not None, (
                f"restore returned {result!r}; requested row={after_a!r}; other row={after_b!r}"
            )
            assert str(caught) == "restore_projection_database_mismatch"
            assert len(run_errors) == 1 and run_errors[0] is caught
            assert restore_requires_reconciliation(caught)
            assert after_a == before_a and after_b == before_b
            assert original.transaction_outcome.state != "committed"
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("cleanup_mode", ["normal", "delegate_then_raise"])
async def test_rejected_database_path_finishes_owned_scope_once(
    tmp_path, monkeypatch, cleanup_mode
):
    root = tmp_path.resolve()
    valid = root / "valid" / "a.db"
    rejected = root / "unused" / ".." / "rejected.db"
    _migrate(valid, KEY)
    engine = create_sqlcipher_engine(valid, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    opens = []
    real_open = engine_module.open_sqlcipher

    def observe_open(path, key):
        opens.append((path, key))
        return real_open(path, key)

    monkeypatch.setattr(engine_module, "open_sqlcipher", observe_open)
    cleanup_calls = []
    secondary = RuntimeError("synthetic finish_scope cleanup failure")
    publications = []
    normalized_errors = []
    real_normalizer = projection.absolute_lexical_path

    def observe_normalizer(path):
        try:
            return real_normalizer(path)
        except PermissionError as error:
            normalized_errors.append(error)
            if cleanup_mode == "delegate_then_raise":
                error.__notes__ = ()
            raise

    monkeypatch.setattr(projection, "absolute_lexical_path", observe_normalizer)
    registered_before = list(reconciliation._RESTORE_STATES)
    leases_before = list(projection._PUBLISHER_LEASES)
    marked = []
    real_mark = projection.mark_restore_failure

    def observe_mark(state, error):
        marked.append(error)
        return real_mark(state, error)

    monkeypatch.setattr(projection, "mark_restore_failure", observe_mark)

    async def forbidden_publish(completion, holder):
        del completion, holder
        publications.append("called")
        raise AssertionError("publication must not run for a rejected path")

    async def finish_scope():
        cleanup_calls.append("finish_scope")
        try:
            await factory.aclose()
        finally:
            engine.dispose()
        if cleanup_mode == "delegate_then_raise":
            raise secondary

    operation_id = uuid4()
    try:
        with pytest.raises(PermissionError) as caught:
            await projection.run_fenced_restore(
                database=rejected,
                factory=factory,
                operation_id=operation_id,
                publish=forbidden_publish,
                finish_scope=finish_scope,
            )
        error = caught.value
        assert str(error) == "unsafe application path"
        assert len(normalized_errors) == 1
        assert error is normalized_errors[0]
        assert publications == []
        assert opens == []
        assert cleanup_calls == ["finish_scope"]
        assert len(cleanup_calls) == 1
        assert not rejected.exists()
        assert registered_before == reconciliation._RESTORE_STATES
        assert leases_before == projection._PUBLISHER_LEASES
        assert marked == [error]
        if cleanup_mode == "normal":
            assert getattr(error, "__notes__", []) == []
        else:
            assert error is not secondary
            assert error.__notes__ == ()
    finally:
        if not cleanup_calls:
            await factory.aclose()
            engine.dispose()
