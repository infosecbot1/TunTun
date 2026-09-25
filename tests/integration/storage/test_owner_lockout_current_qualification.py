from __future__ import annotations

from datetime import timedelta

import pytest
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutQualificationV1,
    OwnerLockoutScope,
)
from tuntun_core.services.storage_time import parse_utc_storage

from tests.fixtures.owner_lockout_custody import owner_custody_for, owner_original
from tests.integration.search.test_search_status_budget_writes import _snapshot_in_uow
from tests.integration.storage.test_owner_lockout_dpop import _prepared_login, _prove
from tests.integration.storage.test_owner_lockout_login import _released_since
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]

_REQUIRED = "^owner_lockout_current_qualification_required$"


async def _read_current_readonly(
    case, *, denied=False, scope=None, now=None, expected_error=_REQUIRED
):
    selected_scope = case.scope if scope is None else scope
    selected_now = case.clock.now() if now is None else now
    before = await _canonical_await(case.factory, case.snapshot())
    custody = owner_custody_for(case.factory)

    async def read():
        receipt = None
        async with owner_original(case.factory) as original:
            assert original.transaction_outcome.state == "active"
            assert not original.transaction_outcome.exit_complete
            assert not original.terminal_release_complete
            in_writer_before = await original.run_sync(_snapshot_in_uow)
            assert in_writer_before == before
            if denied:
                with pytest.raises(PermissionError, match=expected_error):
                    await original.owner_lockout.require_current_qualification_in_uow(
                        selected_scope, now=selected_now
                    )
            else:
                receipt = await original.owner_lockout.require_current_qualification_in_uow(
                    selected_scope, now=selected_now
                )
                assert type(receipt) is OwnerLockoutQualificationV1
            # The reader must neither write nor finish its caller's original.
            assert original.transaction_outcome.state == "active"
            assert not original.transaction_outcome.exit_complete
            assert not original.terminal_release_complete
            assert await original.run_sync(_snapshot_in_uow) == in_writer_before
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete
        assert original.terminal_release_complete
        return receipt, original

    start = len(custody["originals"])
    receipt, original = await _canonical_await(case.factory, read())
    assert _released_since(custody, start) == [original]
    assert await _canonical_await(case.factory, case.snapshot()) == before
    return receipt


async def test_current_qualification_reader_denies_genuine_login_before_dpop(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, _, _, challenge, evidence = await _prepared_login(case, monkeypatch)
    assert finished.state == "replacement_committed" and finished.revision == 4
    assert evidence.run_id == str(finished.run_id)
    assert evidence.login_challenge_id == str(challenge.id)
    before = dict(await _canonical_await(case.factory, case.snapshot()))
    assert before["owner_lockout_qualifications"] == ()

    assert await _read_current_readonly(case, denied=True) is None

    assert dict(await _canonical_await(case.factory, case.snapshot())) == before


async def test_current_qualification_reader_retains_genuine_receipt_after_winner_expiry(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, key, session, _, _ = await _prepared_login(case, monkeypatch)
    qualified = await _prove(
        case, monkeypatch, finished, key, session, case.make_owner_login(qualify=True)
    )
    assert qualified.run.state == "replacement_login_verified"
    assert qualified.run.revision == 5
    assert await _read_current_readonly(case) == qualified.receipt
    before = await _canonical_await(case.factory, case.snapshot())

    case.clock.advance(session.absolute_expires_at - case.clock.now() + timedelta(seconds=1))
    assert session.idle_expires_at < case.clock.now()
    assert session.absolute_expires_at < case.clock.now()

    assert await _read_current_readonly(case) == qualified.receipt
    assert await _canonical_await(case.factory, case.snapshot()) == before


async def test_current_qualification_reader_cannot_reuse_prior_recovery_generation(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, key, session, _, _ = await _prepared_login(case, monkeypatch)
    qualified = await _prove(
        case, monkeypatch, finished, key, session, case.make_owner_login(qualify=True)
    )
    assert await _read_current_readonly(case) == qualified.receipt
    before_epoch = dict(await _canonical_await(case.factory, case.snapshot()))
    generation = qualified.receipt.recovery_generation

    def advance_epoch(tx):
        changed = tx.exec_driver_sql(
            "UPDATE owner_admin_recovery_epochs "
            "SET owner_admin_recovery_generation=? "
            "WHERE household_id=? AND owner_subject_id=? "
            "AND owner_admin_recovery_generation=?",
            (
                generation + 1,
                case.scope.household_id,
                case.scope.owner_subject_id,
                generation,
            ),
        ).rowcount
        assert changed == 1

    # Accepted fixture-only scope mutation, through the owned disposable writer.
    await _canonical_await(case.factory, _canonical_sql(case.factory, advance_epoch, commit=True))
    before_deny = dict(await _canonical_await(case.factory, case.snapshot()))
    assert before_deny.keys() == before_epoch.keys()
    for table in before_epoch:
        if table != "owner_admin_recovery_epochs":
            assert before_deny[table] == before_epoch[table]
    assert before_deny["owner_admin_recovery_epochs"] != before_epoch["owner_admin_recovery_epochs"]
    assert len(before_deny["owner_lockout_qualifications"]) == 1

    assert await _read_current_readonly(case, denied=True) is None

    assert dict(await _canonical_await(case.factory, case.snapshot())) == before_deny


async def test_current_qualification_reader_denies_changed_installation_commitment(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, key, session, _, _ = await _prepared_login(case, monkeypatch)
    qualified = await _prove(
        case, monkeypatch, finished, key, session, case.make_owner_login(qualify=True)
    )
    assert await _read_current_readonly(case) == qualified.receipt
    commitment = case.scope.installation_identity_commitment
    changed_commitment = ("0" if commitment[0] != "0" else "1") + commitment[1:]
    supplied_scope = OwnerLockoutScope.model_validate(
        {
            **case.scope.model_dump(mode="python"),
            "installation_identity_commitment": changed_commitment,
        },
        strict=True,
    )
    assert type(supplied_scope) is OwnerLockoutScope
    assert supplied_scope.installation_identity_commitment != commitment
    excluded = {"installation_identity_commitment"}
    assert supplied_scope.model_dump(mode="python", exclude=excluded) == case.scope.model_dump(
        mode="python", exclude=excluded
    )
    before = await _canonical_await(case.factory, case.snapshot())

    assert (
        await _read_current_readonly(
            case,
            denied=True,
            scope=supplied_scope,
            expected_error="^owner_lockout_current_qualification_scope_mismatch$",
        )
        is None
    )

    assert await _canonical_await(case.factory, case.snapshot()) == before


async def test_current_qualification_reader_denies_time_before_actual_qualification(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, key, session, _, _ = await _prepared_login(case, monkeypatch)
    qualified = await _prove(
        case, monkeypatch, finished, key, session, case.make_owner_login(qualify=True)
    )
    assert await _read_current_readonly(case) == qualified.receipt
    actual_now = case.clock.now()
    qualified_at = parse_utc_storage(qualified.receipt.qualified_at)
    supplied_now = qualified_at - timedelta(microseconds=1)
    assert supplied_now < qualified_at <= actual_now
    before = await _canonical_await(case.factory, case.snapshot())

    assert (
        await _read_current_readonly(
            case,
            denied=True,
            now=supplied_now,
            expected_error="^owner_lockout_qualification_clock_regressed$",
        )
        is None
    )

    assert case.clock.now() == actual_now
    assert await _canonical_await(case.factory, case.snapshot()) == before
