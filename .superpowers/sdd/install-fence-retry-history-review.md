# Install fence retry history: source-only bounded review

Verdict: the planned install-only gate has a persistent recovery-status bug. After an inverse succeeded once, a later fence failure appends a failure under that inverse's name. Once fencing works again, `_recovery_completed` still sees the older success and skips the inverse, but the skip appends no new result. `_recovery_failed` therefore continues to see the latest failure. Every later resume can remain `needs_owner_recovery` despite successful fence acknowledgement and already-completed cleanup.

This is a progress/status defect, not a reason to weaken the fence or repeat database deletion. This review changes only this Markdown file. No imports, runtime, tests, linters, Git or installed operations were executed. The implementer owns the production files and verification.

## Evidence and exact scope

In `apps/core/src/tuntun_core/deploy/lifecycle.py`:

- `LifecycleJournal.mark_recovery` appends a result and saves it; it never replaces previous rows.
- `_recovery_completed(record, name)` returns true for any prior non-planned row with `ok is True`.
- `_recovery_failed(record)` reduces non-planned rows to the latest `ok` per name.
- `RecoveryCoordinator.resume` loads that durable history, calls `_attempt_recovery_steps`, then uses `_recovery_failed` to choose `recovered` or `needs_owner_recovery`. The latter is saved and raises `InstallationError`.

The planned `_attempt_install_recovery_steps` correctly checks the fence before the historical-completion skip. On fence failure it appends `database:remove` false even if removal previously succeeded. Its later successful skip leaves that false result last. Admission's new `ownership:close` success cannot clear the separate `database:remove` failure. The same sequence affects other completed dependent inverse names.

| Resume | Current fence acknowledgement | `database:remove` history after resume | Result |
| --- | --- | --- | --- |
| First | Successful | true | recovered |
| Second | Unavailable | true, false | needs_owner_recovery |
| Third, planned code | Successful | true, false | needs_owner_recovery |
| Third, corrected code | Successful | true, false, true | recovered, with no second removal |

No changes to the shared history helpers or upgrade/repair recovery are needed.

## Minimal correction

In **only** `_attempt_install_recovery_steps`, replace its existing completed-step branch with:

```python
        if _recovery_completed(record, name):
            if name in dependent:
                # The inverse already completed; its current fence prerequisite
                # has just been revalidated above. Clear a later gate failure
                # without executing the destructive inverse a second time.
                journal.mark_recovery(record, name, ok=True, error=None)
            continue
```

The preceding dependent-step fence check and its failure `continue` remain unchanged. Therefore this acknowledgement is impossible after an unavailable fence. The final fence check also remains unchanged, so loss of acknowledgement at completion still prevents recovered status. The new row records the combination of historical inverse completion and successful current prerequisite revalidation; it does not assert that the inverse was executed again.

Leave the same-looking branch in the non-install `_attempt_recovery_steps` loop unchanged. Do not make `_recovery_completed` latest-only: that would rerun a completed destructive inverse because its newer failure represented admission, not another inverse execution. Do not delete the failed history row or clear every recovery failure globally. The two-line addition naturally covers each completed dependent inverse after its own gate passes.

## Exact regression

Add this test to `tests/integration/deploy/test_installation_ownership_lifecycle.py`, using the brief's existing `issued_install`, `_prepare`, `FakeOps`, `LifecycleJournal`, `lifecycle_module`, `require_installation_fenced`, `Path` and `pytest` imports/fixtures. It runs the actual `RecoveryCoordinator.resume` and actual durable journal loading/saving. Only the second resume's negative-fence acknowledgement is injected as unavailable. The real immutable marker is never removed, rewritten or replaced.

```python
def test_install_resume_recovers_after_transient_fence_failure_without_repeating_remove(
    issued_install, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, record, _ = _prepare(issued_install)
    layout = issued_install.layout
    journal = LifecycleJournal(layout)
    journal.finish(record, "started", primary_error="original install failed")

    # This regression exercises cleanup/history, not a SQL reader. A temporary
    # private file makes the first actual database removal observable.
    layout.database.write_bytes(b"temporary failed-install database")
    layout.database.chmod(0o600)
    real_unlink = lifecycle_module._unlink_if_exists
    removed: list[Path] = []

    def observe_unlink(path: Path) -> None:
        if path == layout.database:
            require_installation_fenced(layout.database)
            removed.append(path)
        real_unlink(path)

    monkeypatch.setattr(lifecycle_module, "_unlink_if_exists", observe_unlink)
    coordinator = lifecycle_module.RecoveryCoordinator(layout, FakeOps())

    # First resume completes the inverse and durably records its success.
    coordinator.resume(record.record_id)
    first = journal.load(record.record_id)
    assert first.state == "recovered"
    assert not layout.database.exists()
    assert removed == [layout.database]
    fence = require_installation_fenced(layout.database)
    fence_path = layout.data / "ownership-continuity/closed.json"
    original_fence_bytes = fence_path.read_bytes()

    def unavailable_fence(*args: object) -> None:
        raise OSError("synthetic fence acknowledgement unavailable")

    # The second resume must fail closed even though removal already succeeded.
    with monkeypatch.context() as unavailable:
        unavailable.setattr(lifecycle_module, "fence_installation", unavailable_fence)
        with pytest.raises(
            lifecycle_module.InstallationError,
            match="lifecycle recovery needs owner recovery",
        ):
            coordinator.resume(record.record_id)
    second = journal.load(record.record_id)
    assert second.state == "needs_owner_recovery"
    assert lifecycle_module._recovery_failed(second)
    assert removed == [layout.database]
    database_results = [
        item["ok"] for item in second.recovery
        if item.get("name") == "database:remove"
        and item.get("state", "attempted") != "planned"
    ]
    assert database_results == [True, False]

    # Restored acknowledgement clears only the current gate failure. The real
    # inverse remains skipped, and the original denial remains immutable.
    coordinator.resume(record.record_id)
    third = journal.load(record.record_id)
    assert third.state == "recovered"
    assert third.primary_error == "original install failed"
    assert not lifecycle_module._recovery_failed(third)
    assert removed == [layout.database]
    assert not layout.database.exists()
    assert require_installation_fenced(layout.database) == fence
    assert fence_path.read_bytes() == original_fence_bytes
    database_results = [
        item["ok"] for item in third.recovery
        if item.get("name") == "database:remove"
        and item.get("state", "attempted") != "planned"
    ]
    assert database_results == [True, False, True]

    # An ordinary subsequent resume stays recovered without another removal.
    coordinator.resume(record.record_id)
    assert journal.load(record.record_id).state == "recovered"
    assert removed == [layout.database]
    assert fence_path.read_bytes() == original_fence_bytes
```

ROOT/implementer verification command, not executed by this author:

```bash
.venv/bin/python -m pytest -q tests/integration/deploy/test_installation_ownership_lifecycle.py::test_install_resume_recovers_after_transient_fence_failure_without_repeating_remove --tb=short
```

Expected RED with the original planned gate: the third `coordinator.resume` raises `InstallationError("lifecycle recovery needs owner recovery")`. Expected GREEN with the correction: third and fourth resumes return recovered, the first fence bytes remain intact, and the database removal callback has run exactly once. Include this regression in the implementer's existing producer/lifecycle compatibility gate. No new policy choice or approval round is required.
