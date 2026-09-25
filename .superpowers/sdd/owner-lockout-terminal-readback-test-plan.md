# Owner-lockout original terminal and readback: four finite cases

> ROOT alone stages source and runs gates. This writing-plans appendix supplies complete test code, not production changes or runtime acceptance.

## Scope and dependencies

Close only the original main-plan rollback/unknown-commit rows (809–810): exhausted original terminal cleanup must not open readback; entered unavailable/conflicting readback must preserve the original commit primary; commit-before-effect must roll back and permit the same-run retry. Four collected cases, including one isolated held-child. A paused successful close would not cover the exhausted-close guard and is **not** used as its substitute.

Main checkpoint: `docs/superpowers/plans/2026-09-24-owner-lockout-transaction.md` SHA `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`. Production anchors: `_ClosedEnrollmentLease.close_original` 2879–2901; `finish` / `_readback` 4076–4181. Keep existing `test_successful_commit_with_lost_response_reconciles_after_ceremony_expiry` (2212), `test_readback_setup_failure_preserves_original_commit_error[factory,bind]` (4194) and rollback boundaries (5270) unchanged, apart from the separately accepted shared custody amendment for the never-entered bind original.

Mandatory fixture dependencies: shared custody plan `4854c23dd7a330d90b5ecdb72e4d11c29053003828aa7306dbf2dd49063f0e45`; actual staged helper `tests/fixtures/owner_lockout_custody.py` SHA `32856b6a5bceec4db59adc9c01b7f8cea1ebbfc7f67a53882b4e7dc5bf8f55f8`; the composed `tests/owner_lockout_support.py`, including canonical `_canonical_await`, main real signed installation setup, actual original registration and corrected `_settle_worker`/fixture teardown. No private authority is manufactured and no async factory substitutes for raw synchronous opens.

Native source checkpoints read:

| Source | SHA-256 |
| --- | --- |
| `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py` | `6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py` | `b00ee41d8c2a8ba6f8cdd7fde7a3d1e400a38e84b6ba75f1de139c940821dec0` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/connection.py` | `d53af3a2a6130804e4008e093052cd7bc25e9feda5c1a26ea49657d529380bb6` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py` | `cbe3b60c4081544db6fa2c3095a1427b44e86948daa693109fc3bdcbc9f96687` |
| `apps/core/src/tuntun_core/deploy/installation_ownership.py` | `4c2da77602c84f99d1f03b304cc6d780628c18ddfdfe3531ab83ccfc100d3817` |

All outcome assertions below read actual properties. The child fails only the exact native's `_close_sqlcipher_base` before native close; real `QualifiedSQLCipherConnection.close`, `NativeTerminal.close_once`, sync close, async close and the production three-attempt lease path still execute. It does not assign a terminal flag, release a guard, clear quarantine or perform cross-task recovery. Its completed transaction remains genuinely committed with incomplete terminal release; finalization is explicitly held until process exit, not called successful cleanup.

## 1. Complete integration module

Create `tests/integration/storage/test_owner_lockout_terminal_readback.py`:

```python
"""Four original terminal/readback boundaries; actual SQL and original custody."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy.exc import OperationalError
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import SqlOwnerLockoutRepository
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork

from tests.fixtures.owner_lockout_custody import owner_custody_for, require_owner_observation
from tests.integration.search.test_search_status_budget_writes import _snapshot_in_uow
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)
_PROBE_MODULE = "tests.fixtures.owner_lockout_terminal_probe"


def _observe_originals(case, patch):
    issued = []
    make = AsyncUnitOfWorkFactory.__call__

    def observe(factory):
        original = make(factory)  # Includes the shared genuine-allocation observer.
        if factory is case.factory:
            issued.append(original)
        return original

    patch.setattr(AsyncUnitOfWorkFactory, "__call__", observe)
    return issued


def _released(original, state):
    outcome = original.transaction_outcome
    assert outcome is not None and outcome.state == state
    assert outcome.exit_complete and original.terminal_release_complete


def test_exhausted_original_close_holds_exact_resources_and_never_opens_readback(tmp_path):
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join(str(Path(item).resolve()) for item in sys.path)
    with subprocess.Popen(
        [sys.executable, "-B", "-m", _PROBE_MODULE, str(tmp_path.resolve())],
        cwd=Path(__file__).resolve().parents[3],
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=False,
    ) as child:
        try:
            stdout, stderr = child.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            child.kill()
            stdout, stderr = child.communicate(timeout=5)
            pytest.fail(f"terminal custody child timed out\n{stdout}\n{stderr}")
        assert child.poll() == child.returncode == 0, f"{stdout}\n{stderr}"
        lines = [line for line in stdout.splitlines() if line.startswith("{")]
        assert len(lines) == 1, f"{stdout}\n{stderr}"
        report = json.loads(lines[0])
        database = Path(report.pop("database"))
        database.relative_to(tmp_path.resolve())
        assert report == {
            "scenario": "exhausted_original_close",
            "pid": child.pid,
            "pgid": os.getpgrp(),
            "commit_hits": 1,
            "close_attempts": 3,
            "readback_calls": 0,
            "issued_originals": 1,
            "held_until_exit": True,
            "cleanup_complete": False,
        }
    # Process exit, not successful native teardown, ends this held experiment.
    assert database.is_file()


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ("unavailable", "conflicting"))
async def test_entered_readback_failure_preserves_commit_primary_and_durable_state(
    lockout_case, monkeypatch, failure,
):
    case = lockout_case
    primary = RuntimeError("synthetic_original_commit_response_lost")
    real_commit = UnitOfWork.commit
    real_effects = SqlOwnerLockoutRepository.require_committed_effects_in_uow
    commit_hits, readback_hits, secondary = [], [], []
    committed_snapshot = []

    with monkeypatch.context() as patch:
        issued = _observe_originals(case, patch)

        def commit_then_raise(tx):
            real_commit(tx)
            if issued and tx is issued[0]._sync:
                commit_hits.append(tx.transaction_outcome.state)
                raise primary

        async def fail_entered_effect_read(repository, run):
            if len(issued) != 2 or repository._uow is not issued[1]:
                return await real_effects(repository, run)
            original = issued[1]
            _released(issued[0], "committed")
            assert original._task_owner is asyncio.current_task()
            assert original.transaction_outcome.state == "active"
            assert not original.transaction_outcome.exit_complete
            assert not original.terminal_release_complete
            assert run.run_id == case.run_id and run.state == "replacement_committed"
            positive = await real_effects(repository, run)
            assert positive.state == "replacement_committed"
            readback_hits.append(original)
            committed_snapshot.append(await original.run_sync(_snapshot_in_uow))
            try:
                if failure == "unavailable":
                    # A real SQL read error on the entered readback original.
                    # This is a bounded unavailable-read injection, not a claim
                    # that the fixture database or native transport disappeared.
                    await original.run_sync(lambda tx: tx.exec_driver_sql(
                        "SELECT unavailable_value FROM owner_lockout_absent_readback_probe"
                    ).scalar_one())
                else:
                    # A genuine conflicting immutable credential field in this
                    # reader's SQL transaction; do not forge a repository result.
                    expected_origin = run.candidate.origin
                    conflicting_origin = "https://readback-conflict.example.invalid"
                    assert expected_origin != conflicting_origin
                    changed = await original.run_sync(lambda tx: tx.exec_driver_sql(
                        "UPDATE webauthn_credentials SET origin=? WHERE id=? AND origin=?",
                        (conflicting_origin, run.reservation.reserved_credential_id,
                         expected_origin),
                    ).rowcount)
                    assert changed == 1
                    await real_effects(repository, run)
            except BaseException as error:
                secondary.append(error)
                raise
            raise AssertionError("entered readback fault did not fail")

        patch.setattr(UnitOfWork, "commit", commit_then_raise)
        patch.setattr(SqlOwnerLockoutRepository, "require_committed_effects_in_uow",
                      fail_entered_effect_read)
        with pytest.raises(RuntimeError) as caught:
            await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))
        assert caught.value is primary
        assert commit_hits == ["committed"]
        assert len(issued) == 2 and readback_hits == [issued[1]]
        assert len(secondary) == len(committed_snapshot) == 1
        if failure == "unavailable":
            assert isinstance(secondary[0], OperationalError)
            assert "owner_lockout_absent_readback_probe" in str(secondary[0])
        else:
            assert type(secondary[0]) is PermissionError
            assert secondary[0].args == ("owner_lockout_replacement_credential_effect_mismatch",)
        assert "owner_lockout_readback_unresolved" in primary.__notes__
        assert f"readback diagnostic: {type(secondary[0]).__name__}" in primary.__notes__
        assert "owner_lockout_readback_setup_unresolved" not in primary.__notes__
        _released(issued[0], "committed")
        _released(issued[1], "rolled_back")

    require_owner_observation(owner_custody_for(case.factory))
    # Conflict injection is deliberately local to the readback transaction;
    # actual rollback removes it. No fixture repair UPDATE is performed.
    assert await case.snapshot() == committed_snapshot[0]
    assert await case.canonical_counts() == (1, 1, 2)
    assert case.factor_validation_calls == 2 and case.replacement_insert_calls == 1
    result = await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))
    assert result.state == "replacement_committed"
    assert await case.snapshot() == committed_snapshot[0]
    assert await case.canonical_counts() == (1, 1, 2)
    assert case.factor_validation_calls == 2 and case.replacement_insert_calls == 1


@pytest.mark.asyncio
async def test_commit_before_effect_rolls_back_every_table_and_retries_same_run(
    lockout_case, monkeypatch,
):
    case = lockout_case
    before = await case.snapshot()
    primary = RuntimeError("synthetic_commit_before_effect")
    real_commit = UnitOfWork.commit
    commit_hits = []
    with monkeypatch.context() as patch:
        issued = _observe_originals(case, patch)

        def fail_before_commit(tx):
            if issued and tx is issued[0]._sync:
                # Final writer completed all in-transaction effects, but this
                # exact commit has not reached the genuine implementation.
                assert tx.transaction_outcome.state == "active"
                commit_hits.append(_snapshot_in_uow(tx))
                assert tx.exec_driver_sql(
                    "SELECT count(*) FROM owner_lockout_retirement_receipts WHERE run_id=?",
                    (str(case.run_id),),
                ).scalar_one() == 1
                assert tx.exec_driver_sql(
                    "SELECT count(*) FROM webauthn_credentials WHERE id=?",
                    (case.run.reservation.reserved_credential_id,),
                ).scalar_one() == 1
                raise primary
            return real_commit(tx)

        patch.setattr(UnitOfWork, "commit", fail_before_commit)
        with pytest.raises(RuntimeError) as caught:
            await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))
        assert caught.value is primary
        assert len(commit_hits) == 1 and commit_hits[0] != before
        assert len(issued) == 2  # Original rollback, then actual exact-pending readback.
        _released(issued[0], "rolled_back")
        _released(issued[1], "rolled_back")
        assert "owner_lockout_exact_rollback_observed; retry keeps original deadlines" in primary.__notes__

    require_owner_observation(owner_custody_for(case.factory))
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)
    assert case.factor_validation_calls == 2 and case.replacement_insert_calls == 1
    result = await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))
    assert result.state == "replacement_committed"
    assert await case.canonical_counts() == (1, 1, 2)
    assert case.factor_validation_calls == 4 and case.replacement_insert_calls == 2
```

The conflict case does not claim a persistent malicious repair or a second authority writer: it exercises real committed-effects validation against conflicting SQL in the actual readback original, then proves real rollback and unchanged durable state. The unavailable case exercises a real SQL exception, not a fake outcome or missing import. Both first forward the genuine committed-effects checker as a positive reachability control, and neither permits another pending mutation/factor attempt.

## 2. Complete held-child module

Create `tests/fixtures/owner_lockout_terminal_probe.py`. This is not another fixture owner; it directly invokes the composed genuine fixture generators using their existing pytest `__wrapped__` entry points. All imports of fixture functions are child-local. The explicit module constant above avoids pytest's short `__name__` convention.

```python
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
        AsyncUnitOfWork, AsyncUnitOfWorkFactory,
    )
    from tuntun_core.adapters.sqlcipher.connection import (
        QualifiedSQLCipherConnection, _registry_snapshot,
    )
    from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
    from tuntun_core.deploy.installation_ownership import _POSITIVE_QUARANTINE
    from tuntun_core.deploy.owner_lockout_scope import _ClosedEnrollmentLease
    from tuntun_core.services.auth.owner_lockout import OwnerLockoutReplacementCommitter
    from tests.fixtures.owner_lockout_custody import (
        OWNER_LOCKOUT_CUSTODY, owner_custody_for, require_owner_observation,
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
    _PROBE_ROOTS.append((state, issued, leases, close_calls, native_calls, readbacks,
                         primary, close_error))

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
    assert any(item is lease for item in _POSITIVE_QUARANTINE)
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
    assert any(item is lease for item in _POSITIVE_QUARANTINE)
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
```

This child uses the genuine fixture's default `pending_action` phase via the absent request parameter. It does not depend on canonical, child-memory or preservation opt-in phases. The same shared fixture captures migration/setup resources before opens. The finalizer is deliberately given the original operation exception using the real async generator's `athrow`; its retained cleanup failure is not misreported as a successful `aclose`. No global root, registry, lease hold or factory quarantine is cleared. Parent requires normal child exit; a timeout kill is a failure, not acceptance. The retained temporary database is checked only after child exit; no SQL observer is opened while the native original remains held.

## 3. Finite staging and verification

1. ROOT first stages the exact common fixture/custody dependencies and these two modules. Neither currently missing production modules nor fixture/import/native qualification errors count as behavioral RED.
2. Run only these four collected cases under the existing 180-second process-group bound (the child itself has a 60-second bound):

```text
tests/integration/storage/test_owner_lockout_terminal_readback.py::test_exhausted_original_close_holds_exact_resources_and_never_opens_readback
tests/integration/storage/test_owner_lockout_terminal_readback.py::test_entered_readback_failure_preserves_commit_primary_and_durable_state[unavailable]
tests/integration/storage/test_owner_lockout_terminal_readback.py::test_entered_readback_failure_preserves_commit_primary_and_durable_state[conflicting]
tests/integration/storage/test_owner_lockout_terminal_readback.py::test_commit_before_effect_rolls_back_every_table_and_retries_same_run
```

3. Expected fault reachability is exact: genuine committed original and three forwarded closes with held native/lease/no readback; genuine entered readback and observed SQL/checker failure retaining commit primary; pre-effect commit interruption followed by genuine rollback and exact-pending readback. Record actual outputs. Assertions about held custody cannot be replaced with successful parent process exit alone.
4. After joint production implementation, require four GREEN plus the three unchanged existing selector groups named above. The controlled conflict rolls back itself; no manual repair is permitted. The held-child case deliberately reports `cleanup_complete: false`, not fabricated native cleanup success. ROOT owns retained temporary-artifact reconciliation after process exit.

This is a complete source recipe for the original finite gaps, not an execution claim. The independent closed-enrollment scope appendix remains separate. No public recovery producer, fresh login, DPoP qualification, Task 4 writer, additional fault family or installed/native external authority operation is introduced.
