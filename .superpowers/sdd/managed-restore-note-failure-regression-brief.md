# Bounded managed restore diagnostic-note regressions

Source-only proposal; no tests or production files were edited or executed. Append the following single parametrized regression to the existing `test_restore_ownership_projection.py`. Its three nodes cover publisher, publisher plus quarantine-validator failure, and projection. All imports/helpers already exist in that module.

The primary has deliberately malformed `__notes__`; the distinct native-close error forces diagnostic attachment. Preserve that malformed attribute throughout the test: repairing it would hide the defect. Use the real temporary `_managed_pipeline` and its nonblocking `_Catalog.mark_failed` sentinel. The real service, archive, publisher, original UoW, native acquisition, and cleanup remain connected. The projection fault executes real SQL before raising; it does not claim successful closure.

```python
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "phase,validator_fails",
    [("publisher", False), ("publisher", True), ("projection", False)],
)
async def test_restore_note_failure_cannot_drop_original(
    tmp_path, monkeypatch, phase, validator_fails,
):
    service, restore, catalog, factory, engine, target = await _managed_pipeline(tmp_path)
    primary = RuntimeError("synthetic original operation failure")
    primary.__notes__ = ()
    cleanup = RuntimeError("synthetic distinct native close failure")
    validator = MemoryError("synthetic publisher quarantine validator failure")
    assert cleanup is not primary
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    real_verify = SqlBackupRestoreSwitcher._verify_restored_target
    real_execute = Connection.exec_driver_sql
    real_project = projection.project_restore_closure_in_tx
    observed = {"post": False, "close_calls": 0, "validator_calls": 0}

    def remember(holder, terminal, native):
        observed["holder"] = holder
        observed["terminal"] = terminal
        observed["native"] = native
        observed["worker"] = get_ident()
        assert terminal.native is native
        assert terminal.thread == get_ident()

    def verify(switcher, current_engine, current_target):
        observed["post"] = True
        return real_verify(switcher, current_engine, current_target)

    def execute(wrapper, statement, *args, **kwargs):
        result = real_execute(wrapper, statement, *args, **kwargs)
        if phase == "publisher" and observed["post"] and statement == "PRAGMA wal_checkpoint(TRUNCATE)":
            invocation = factory._active_publisher
            observed["invocation"] = invocation
            remember(invocation.lease, invocation.original, wrapper.connection.driver_connection)
            raise primary
        return result

    def project(tx, **kwargs):
        if phase != "projection":
            return real_project(tx, **kwargs)
        holder = _holder_for(factory)
        observed["original"] = holder.projection_original
        remember(holder, tx._native_terminal, tx.connection.connection.driver_connection)
        assert tx.exec_driver_sql("SELECT value FROM restore_probe").scalar_one() == "restored"
        raise primary

    def close(native):
        if native is observed.get("native"):
            assert get_ident() == observed["worker"]
            observed["close_calls"] += 1
            if "snapshot" not in observed:
                # Snapshot after ordinary checkpoint/transaction rollback effects,
                # immediately before the first failed native close.
                observed["snapshot"] = _snapshot_restore_paths(target)
            raise cleanup
        return real_close(native)

    def fail_validator(invocation):
        observed["validator_calls"] += 1
        assert factory._publisher_quarantine is invocation
        assert invocation is observed["invocation"]
        assert invocation.pending is observed["terminal"]
        assert invocation.lease.retained
        raise validator

    monkeypatch.setattr(SqlBackupRestoreSwitcher, "_verify_restored_target", verify)
    monkeypatch.setattr(Connection, "exec_driver_sql", execute)
    monkeypatch.setattr(projection, "project_restore_closure_in_tx", project)
    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", close)
    if validator_fails:
        monkeypatch.setattr(factory, "quarantine_original_publisher", fail_validator)
    try:
        # Run on this exact task. The sentinel catalog makes baseline's erroneous
        # failure write observable without ever waiting on the retained SQL lock.
        with pytest.raises(Exception) as caught:
            await service.restore(restore, managed._auth(restore.binding))
        assert caught.value is primary
        assert primary.__notes__ == ()
        assert observed["close_calls"] > 0
        assert observed["validator_calls"] == int(validator_fails)
        holder = observed["holder"]
        terminal = observed["terminal"]
        assert _holder_for(factory) is holder
        assert holder.factory is factory and holder.caller is asyncio.current_task()
        assert holder.retained and holder.reconciliation.error is primary
        assert terminal.native is observed["native"] and not terminal.complete
        assert terminal.thread == observed["worker"]
        assert factory.terminal_cleanup_quarantined
        assert factory._transaction_lock.locked()
        assert catalog.failed_writes == 0
        assert reconciliation.restore_requires_reconciliation(primary)
        if phase == "publisher":
            invocation = observed["invocation"]
            assert factory._publisher_quarantine is invocation
            assert invocation.finished and invocation.owner is asyncio.current_task()
            assert invocation.pending is terminal and invocation.original is terminal
            assert holder.original is terminal and holder.projection_original is None
            assert any(path.name.endswith(".rollback") for path in observed["snapshot"])
        else:
            original = observed["original"]
            assert holder.projection_original is original
            assert factory._terminal_quarantine_original is original
            assert original._sync._native_terminal is terminal
            assert original._task_owner is asyncio.current_task()
            assert not original.terminal_release_complete
        _assert_snapshot_unchanged(observed["snapshot"])
        assert _snapshot_restore_paths(target) == observed["snapshot"]
        with pytest.raises(PermissionError, match="ownership_busy"):
            with OwnershipStore(target).locked():
                raise AssertionError("diagnostic failure released installation admission")
        # Baseline exits at exact-primary assertion above, before these awaits.
        # The quarantine assertion and helper's synchronous factory() assertion
        # must stay before its exclusive/shutdown checks.
        await _assert_factory_denied(factory)
    finally:
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close)
        monkeypatch.setattr(SqlBackupRestoreSwitcher, "_verify_restored_target", real_verify)
        monkeypatch.setattr(Connection, "exec_driver_sql", real_execute)
        monkeypatch.setattr(projection, "project_restore_closure_in_tx", real_project)
        loop = asyncio.get_running_loop()
        terminal = observed.get("terminal")
        if terminal is not None:
            if phase == "projection":
                # Baseline also retains this exact original even without a
                # quarantine slot. Never discover cleanup solely from that slot.
                original = observed["original"]
                await original.aclose()
                assert original.terminal_release_complete
            else:
                def close_on_creator():
                    assert get_ident() == observed["worker"]
                    terminal.close_once()
                await loop.run_in_executor(factory._executor, close_on_creator)
            assert terminal.complete
        await loop.run_in_executor(factory._executor, engine.dispose)
        holder = observed.get("holder")
        if holder is not None and _holder_for(factory) is holder:
            # Fixed quarantine and baseline's prematurely escaped projection
            # both retain the installation context. Ordinary baseline publisher
            # failure already retired it, so do not exit that context twice.
            holder.context.__exit__(None, None, None)
        if factory.terminal_cleanup_quarantined:
            factory._executor.shutdown(wait=True, cancel_futures=False)
            assert holder.retained
        else:
            # Reached only after exact-original physical cleanup released any
            # baseline projection lock; never wait behind an unresolved original.
            await factory.aclose()
    assert factory.terminal_cleanup_quarantined
    assert connection_module._registry_snapshot(target) is None
```

## Expected RED and safe execution

Both baseline paths propagate diagnostic `TypeError`, so `caught.value is primary` fails. The publisher can also lose pending state and alter the file snapshot; the projection can attempt `mark_failed`. The in-memory sentinel records that attempt and raises immediately, preventing a real SQL-catalog deadlock. The publisher validator variant additionally catches the adjacent `run_exclusive_sync` diagnostic-note escape after its quarantine slot has already been assigned.

Do not wrap `service.restore` or original-UoW cleanup in `asyncio.wait_for`: that creates a different owner task and can invalidate cleanup authority. No new event gates or waiting tasks are needed for these synchronous injected failures; native work is drained through the existing production worker boundary. Preserve the existing `WAIT_SECONDS` convention if runtime evidence requires any new coordination gate, with its release in `finally`. Never use a timeout as authority to abandon an undrained native worker. Observe the initial RED before applying production changes, then run these three nodes and the already-authorized focused suite; broader gates remain ROOT-owned.

Projection publication has already removed its rollback file by design. Assert exact equality of every target/sidecar/rollback path present at the first failed close; require an actual rollback file only in the publisher cases. Capturing the snapshot at first failed close avoids treating legitimate transaction rollback preceding native close as forbidden file mutation.

## Minimal production correction recommendation

Guard only the `BaseException.add_note(...)` call in native-terminal `preserve`, restore-ownership `_preserve`, and async-UoW `_record_cleanup_failure`: catch `BaseException` and continue preserving the original exception. Do not alter accepted native capture/close authority, retry counts, task/worker checks, terminal completion predicates, or public quarantine validators. The new tests require retention and classification to reach their existing sticky assignments despite a diagnostic-note failure. This proposal adds no reset/unquarantine API and does not modify the malformed primary's notes to manufacture success.
