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
    lockout_case,
    monkeypatch,
    failure,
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
                    await original.run_sync(
                        lambda tx: tx.exec_driver_sql(
                            "SELECT unavailable_value FROM owner_lockout_absent_readback_probe"
                        ).scalar_one()
                    )
                else:
                    # A genuine conflicting immutable credential field in this
                    # reader's SQL transaction; do not forge a repository result.
                    expected_origin = run.candidate.origin
                    conflicting_origin = "https://readback-conflict.example.invalid"
                    assert expected_origin != conflicting_origin
                    changed = await original.run_sync(
                        lambda tx: (
                            tx.exec_driver_sql(
                                "UPDATE webauthn_credentials SET origin=? WHERE id=? AND origin=?",
                                (
                                    conflicting_origin,
                                    run.reservation.reserved_credential_id,
                                    expected_origin,
                                ),
                            ).rowcount
                        )
                    )
                    assert changed == 1
                    await real_effects(repository, run)
            except BaseException as error:
                secondary.append(error)
                raise
            raise AssertionError("entered readback fault did not fail")

        patch.setattr(UnitOfWork, "commit", commit_then_raise)
        patch.setattr(
            SqlOwnerLockoutRepository, "require_committed_effects_in_uow", fail_entered_effect_read
        )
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
    lockout_case,
    monkeypatch,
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
                assert (
                    tx.exec_driver_sql(
                        "SELECT count(*) FROM owner_lockout_retirement_receipts WHERE run_id=?",
                        (str(case.run_id),),
                    ).scalar_one()
                    == 1
                )
                assert (
                    tx.exec_driver_sql(
                        "SELECT count(*) FROM webauthn_credentials WHERE id=?",
                        (case.run.reservation.reserved_credential_id,),
                    ).scalar_one()
                    == 1
                )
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
        assert (
            "owner_lockout_exact_rollback_observed; retry keeps original deadlines"
            in primary.__notes__
        )

    require_owner_observation(owner_custody_for(case.factory))
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)
    assert case.factor_validation_calls == 2 and case.replacement_insert_calls == 1
    result = await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))
    assert result.state == "replacement_committed"
    assert await case.canonical_counts() == (1, 1, 2)
    assert case.factor_validation_calls == 4 and case.replacement_insert_calls == 2
