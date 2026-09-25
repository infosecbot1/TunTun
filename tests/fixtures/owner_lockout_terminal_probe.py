"""One isolated exhausted native-close boundary; exact resources remain rooted."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from threading import get_ident
from types import SimpleNamespace

_PROBE_ROOTS = []


async def _probe(root):
    import pytest
    from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
        AsyncUnitOfWork,
        AsyncUnitOfWorkFactory,
    )
    from tuntun_core.adapters.sqlcipher.connection import (
        QualifiedSQLCipherConnection,
        _registry_snapshot,
    )
    from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
    from tuntun_core.deploy.installation_ownership import _POSITIVE_QUARANTINE
    from tuntun_core.deploy.owner_lockout_scope import _ClosedEnrollmentLease
    from tuntun_core.services.auth.owner_lockout import OwnerLockoutReplacementCommitter

    from tests.fixtures.owner_lockout_custody import (
        OWNER_LOCKOUT_CUSTODY,
        owner_custody_for,
        require_owner_observation,
    )
    from tests.integration.deploy.test_installation_ownership_lifecycle import issued_install
    from tests.owner_lockout_support import lockout_case

    patch = pytest.MonkeyPatch()
    _PROBE_ROOTS.append(patch)
    installation = issued_install.__wrapped__(root, patch)
    generator = lockout_case.__wrapped__(installation, patch, SimpleNamespace())
    _PROBE_ROOTS.append((installation, generator))
    case = await generator.__anext__()
    custody = owner_custody_for(case.factory)
    _PROBE_ROOTS.append((case, custody, asyncio.current_task()))
    require_owner_observation(custody)
    initial_originals = len(custody["originals"])
    primary = RuntimeError("synthetic_committed_response_lost_with_native_held")
    close_error = RuntimeError("synthetic_exact_native_close_denied")
    issued, leases, close_calls, native_calls, readbacks = [], [], [], [], []
    state = dict(terminal=None, commit_hits=0, effect_counts=None)
    make = AsyncUnitOfWorkFactory.__call__
    bind = _ClosedEnrollmentLease.bind_original
    commit = UnitOfWork.commit
    aclose = AsyncUnitOfWork.aclose
    base_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    readback = OwnerLockoutReplacementCommitter._readback

    def observe_make(factory):
        original = make(factory)
        if factory is case.factory:
            issued.append(original)
        return original

    def observe_bind(lease, original):
        result = bind(lease, original)
        if any(item is original for item in issued):
            leases.append(lease)
        return result

    def commit_then_raise(tx):
        if issued and tx is issued[0]._sync:
            state["effect_counts"] = (
                tx.exec_driver_sql(
                    "SELECT count(*) FROM webauthn_credentials WHERE id=?",
                    (case.run.reservation.reserved_credential_id,),
                ).scalar_one(),
                tx.exec_driver_sql(
                    "SELECT count(*) FROM owner_lockout_retirement_receipts WHERE run_id=?",
                    (str(case.run_id),),
                ).scalar_one(),
                tx.exec_driver_sql(
                    "SELECT owner_admin_recovery_generation FROM owner_admin_recovery_epochs "
                    "WHERE household_id=? AND owner_subject_id=?",
                    (case.run.scope.household_id, case.run.scope.owner_subject_id),
                ).scalar_one(),
            )
            commit(tx)
            state["commit_hits"] += 1
            assert tx.transaction_outcome.state == "committed"
            state["terminal"] = tx._native_terminal
            raise primary
        return commit(tx)

    def deny_exact_native_close(native):
        terminal = state["terminal"]
        if terminal is not None and native is terminal.native:
            assert get_ident() == terminal.thread
            native_calls.append(native)
            raise close_error
        return base_close(native)

    async def observe_close(original):
        if issued and original is issued[0]:
            close_calls.append((original, asyncio.current_task()))
        return await aclose(original)

    async def observe_readback(committer, *args, **kwargs):
        if committer is case.committer:
            readbacks.append(committer)
        return await readback(committer, *args, **kwargs)

    patch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_make)
    patch.setattr(_ClosedEnrollmentLease, "bind_original", observe_bind)
    patch.setattr(UnitOfWork, "commit", commit_then_raise)
    patch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", deny_exact_native_close)
    patch.setattr(AsyncUnitOfWork, "aclose", observe_close)
    patch.setattr(OwnerLockoutReplacementCommitter, "_readback", observe_readback)
    _PROBE_ROOTS.append(
        (state, issued, leases, close_calls, native_calls, readbacks, primary, close_error)
    )

    with pytest.raises(RuntimeError) as caught:
        # Same coroutine/task owns allocation, entry, commit and all close attempts.
        await case.committer.finish(case.run_id, case.proof)
    assert caught.value is primary
    assert state["commit_hits"] == 1 and state["effect_counts"] == (1, 1, 2)
    assert len(issued) == len(leases) == 1 and readbacks == []
    original, lease = issued[0], leases[0]
    terminal = state["terminal"]
    native, guard = terminal.native, terminal.guard
    owner = asyncio.current_task()
    assert close_calls == [(original, owner)] * 3
    assert len(native_calls) >= 3 and all(item is native for item in native_calls)
    assert custody["originals"][initial_originals:] == [(original, owner)]
    assert original._task_owner is owner and original._sync._native_terminal is terminal
    assert original.transaction_outcome.state == "committed"
    assert not original.transaction_outcome.exit_complete
    assert not original.terminal_release_complete and not terminal.complete
    assert case.factory._active_owner is owner and case.factory._transaction_lock.locked()
    assert case.factory.terminal_cleanup_quarantined
    assert case.factory._terminal_quarantine_original is original
    assert lease._original is original and lease._denied and lease._store is not None
    assert any(item is lease._positive for item in _POSITIVE_QUARANTINE)
    assert lease._positive._owner is lease
    assert native._path_guard is guard and not guard.reservation.released
    assert not guard._registry_released and not guard._closed
    assert _registry_snapshot(custody["paths"][0]) is not None
    assert any(item is native and saved is guard for item, saved in custody["native_connections"])
    assert case.factor_validation_calls == 2 and case.replacement_insert_calls == 1
    with pytest.raises(RuntimeError, match="^sqlcipher_terminal_cleanup_quarantined$"):
        case.factory()
    assert len(issued) == 1 and readbacks == []
    with pytest.raises(RuntimeError, match="^owner_fixture_original_release_incomplete$"):
        require_owner_observation(custody)

    # Pass the actual operation primary through genuine fixture teardown. It
    # refuses disposal/unlink, retains the resources, and preserves that primary.
    with pytest.raises(RuntimeError) as finalizer:
        await generator.athrow(primary)
    assert finalizer.value is primary
    assert any(item is custody for item in OWNER_LOCKOUT_CUSTODY)
    assert not custody["factory_closed"] and not custody["engine_closed"]
    assert custody["shutdowns"] == []
    assert custody["errors"] and custody["errors"][-1].args == (
        "owner_fixture_original_release_incomplete",
    )
    assert any(note.startswith("owner_fixture_cleanup_retained:") for note in primary.__notes__)
    assert case.factory._terminal_quarantine_original is original
    assert any(item is lease._positive for item in _POSITIVE_QUARANTINE)
    assert lease._positive._owner is lease
    assert not original.terminal_release_complete and native._path_guard is guard
    assert custody["paths"][0].is_file() and readbacks == []
    _PROBE_ROOTS.append((original, lease, terminal, native, guard, owner, finalizer.value))
    return {
        "scenario": "exhausted_original_close",
        "pid": os.getpid(),
        "pgid": os.getpgrp(),
        "database": str(custody["paths"][0]),
        "commit_hits": state["commit_hits"],
        "close_attempts": len(close_calls),
        "readback_calls": len(readbacks),
        "issued_originals": len(issued),
        "held_until_exit": True,
        "cleanup_complete": False,
    }


if __name__ == "__main__":
    (argument,) = sys.argv[1:]
    directory = Path(argument)
    assert directory.is_absolute() and directory.is_dir()
    report = asyncio.run(_probe(directory))
    print(json.dumps(report), flush=True)
