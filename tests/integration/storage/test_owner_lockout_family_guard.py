from __future__ import annotations

from datetime import timedelta
from uuid import UUID

import pytest
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import SqlOwnerLockoutRepository
from tuntun_core.deploy.installation_ownership import _POSITIVE_QUARANTINE
from tuntun_core.deploy.owner_lockout_scope import _ClosedEnrollmentLease
from tuntun_core.services.auth.owner_lockout_records import OwnerLockoutQualificationV1
from tuntun_core.services.storage_time import parse_utc_storage

from tests.fixtures.owner_lockout_custody import require_owner_observation
from tests.integration.search.test_search_status_budget_writes import _snapshot_in_uow
from tests.integration.storage.test_installation_mutation_scope import _new_scope, _released
from tests.integration.storage.test_owner_lockout_closed_scope import (
    _alter_signed_fixture,
    _different_id,
    _installation,
)
from tests.integration.storage.test_owner_lockout_dpop import _prepared_login, _prove
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]

_ALL_READS = ("discover", "qualification", "final_scope")
_REQUIRED = "^owner_lockout_current_qualification_required$"


def _new_guard(case):
    from tuntun_core.services.auth.owner_lockout_family import (
        OwnerLockoutFamilyQualificationGuard,
    )

    scope = _new_scope(case)
    guard = OwnerLockoutFamilyQualificationGuard(case.factory, scope, case.clock)
    guard.require_uow_factory(case.factory)
    return scope, guard


async def _qualified(case, monkeypatch):
    finished, key, session, _, _ = await _prepared_login(case, monkeypatch)
    result = await _prove(
        case, monkeypatch, finished, key, session, case.make_owner_login(qualify=True)
    )
    assert result.run.state == "replacement_login_verified" and result.run.revision == 5
    assert result.receipt.execution_provenance == "offline_fixture"
    return result, session


async def _read_guard(
    case,
    monkeypatch,
    *,
    expected,
    expected_reads,
    denied=None,
    arguments=None,
    regress_after_qualification=False,
):
    scope, guard = _new_guard(case)
    custody, _ = _installation(case)
    before = await _canonical_await(case.factory, case.snapshot())
    inputs = {
        "household_id": UUID(case.scope.household_id),
        "owner_subject_id": UUID(case.scope.owner_subject_id),
        "now": case.clock.now(),
    }
    if arguments is not None:
        inputs.update(arguments)
    reads, observed_originals, observed_leases = [], [], []
    discover = _ClosedEnrollmentLease.require_current_scope_in_uow
    qualification = SqlOwnerLockoutRepository.require_current_qualification_in_uow
    final_scope = _ClosedEnrollmentLease.require_scope_in_uow
    real_now = case.clock.now
    offset = timedelta()

    def observe(original, lease, name):
        assert scope.require_active_uow() is original
        assert scope.require_lease_in_uow(original) is lease
        assert lease._original is original and lease._factory is case.factory
        assert any(item is lease._positive for item in _POSITIVE_QUARANTINE)
        assert original.transaction_outcome.state == "active"
        assert not original.transaction_outcome.exit_complete
        assert not original.terminal_release_complete
        reads.append(name)
        observed_originals.append(original)
        observed_leases.append(lease)

    async def observed_discover(lease, original, **kwargs):
        observe(original, lease, "discover")
        actual = await discover(lease, original, **kwargs)
        assert actual.household_id == str(kwargs["household_id"])
        assert actual.owner_subject_id == str(kwargs["owner_subject_id"])
        assert actual.execution_provenance == "offline_fixture"
        return actual

    async def observed_qualification(repository, actual, *, now):
        nonlocal offset
        original = repository._uow
        lease = scope.require_lease_in_uow(original)
        observe(original, lease, "qualification")
        assert now is inputs["now"]
        receipt = await qualification(repository, actual, now=now)
        assert type(receipt) is OwnerLockoutQualificationV1
        assert receipt.execution_provenance == "offline_fixture"
        if regress_after_qualification:
            offset = -timedelta(microseconds=1)
        return receipt

    async def observed_final_scope(lease, original, expected_scope):
        observe(original, lease, "final_scope")
        return await final_scope(lease, original, expected_scope)

    async def exercise():
        result = None
        async with scope.open() as original:
            lease = scope.require_lease_in_uow(original)
            assert await original.run_sync(_snapshot_in_uow) == before
            if denied is None:
                result = await guard.require_lockout_recovery_qualified_in_uow(original, **inputs)
                assert type(result) is OwnerLockoutQualificationV1
                assert result == expected
            else:
                with pytest.raises(PermissionError, match=denied):
                    await guard.require_lockout_recovery_qualified_in_uow(original, **inputs)
            # The guard must not write, finish the transaction, or lose custody.
            assert scope.require_active_uow() is original
            assert scope.require_lease_in_uow(original) is lease
            assert original.transaction_outcome.state == "active"
            assert not original.transaction_outcome.exit_complete
            assert not original.terminal_release_complete
            assert await original.run_sync(_snapshot_in_uow) == before
        _released(original, "rolled_back")
        return result, original, lease

    start = len(custody["originals"])
    with monkeypatch.context() as patch:
        patch.setattr(_ClosedEnrollmentLease, "require_current_scope_in_uow", observed_discover)
        patch.setattr(
            SqlOwnerLockoutRepository,
            "require_current_qualification_in_uow",
            observed_qualification,
        )
        patch.setattr(_ClosedEnrollmentLease, "require_scope_in_uow", observed_final_scope)
        patch.setattr(case.clock, "now", lambda: real_now() + offset)
        result, original, lease = await _canonical_await(case.factory, exercise())
    allocated = custody["originals"][start:]
    assert len(allocated) == 1 and allocated[0][0] is original
    assert allocated[0][1] is not None and allocated[0][1].done()
    assert tuple(reads) == expected_reads
    assert all(item is original for item in observed_originals)
    assert all(item is lease for item in observed_leases)
    assert not any(item is lease._positive for item in _POSITIVE_QUARANTINE)
    require_owner_observation(custody)
    assert await _canonical_await(case.factory, case.snapshot()) == before
    return result


async def test_family_guard_denies_genuine_login_without_dpop(lockout_case, monkeypatch):
    case = lockout_case
    finished, _, _, _, _ = await _prepared_login(case, monkeypatch)
    assert finished.state == "replacement_committed" and finished.revision == 4
    assert (
        await _read_guard(
            case,
            monkeypatch,
            expected=None,
            expected_reads=("discover", "qualification"),
            denied=_REQUIRED,
        )
        is None
    )


@pytest.mark.parametrize("expire_winner", [False, True], ids=["current", "winner_expired"])
async def test_family_guard_reads_genuine_phase5_without_winner_liveness(
    lockout_case, monkeypatch, expire_winner
):
    case = lockout_case
    qualified, session = await _qualified(case, monkeypatch)
    if expire_winner:
        case.clock.advance(session.absolute_expires_at - case.clock.now() + timedelta(seconds=1))
        assert session.idle_expires_at < case.clock.now()
        assert session.absolute_expires_at < case.clock.now()
    assert (
        await _read_guard(
            case,
            monkeypatch,
            expected=qualified.receipt,
            expected_reads=_ALL_READS,
        )
        == qualified.receipt
    )


@pytest.mark.parametrize("field", ["household_id", "owner_subject_id"])
async def test_family_guard_denies_other_identity_before_qualification(
    lockout_case, monkeypatch, field
):
    case = lockout_case
    await _qualified(case, monkeypatch)
    other = UUID(_different_id(getattr(case.scope, field)))
    assert (
        await _read_guard(
            case,
            monkeypatch,
            expected=None,
            expected_reads=("discover",),
            denied="^owner_lockout_closed_scope_mismatch$",
            arguments={field: other},
        )
        is None
    )


@pytest.mark.parametrize(
    ("variant", "message"),
    [
        ("ready_epoch", "ownership_ready_invalid"),
        ("closure", "owner_lockout_closed_scope_mismatch"),
    ],
)
async def test_family_guard_denies_actual_signed_ready_or_closure_conflict(
    lockout_case, monkeypatch, variant, message
):
    case = lockout_case
    await _qualified(case, monkeypatch)
    # Existing helper changes the genuine isolated authority under its real lock.
    # ready_epoch keeps genuine signature verification; closure conflicts with SQL.
    _alter_signed_fixture(case, variant)
    assert (
        await _read_guard(
            case,
            monkeypatch,
            expected=None,
            expected_reads=("discover",),
            denied=f"^{message}$",
        )
        is None
    )


async def test_family_guard_denies_prior_qualification_after_current_epoch_advance(
    lockout_case, monkeypatch
):
    case = lockout_case
    qualified, _ = await _qualified(case, monkeypatch)
    generation = qualified.receipt.recovery_generation

    def advance_epoch(tx):
        changed = tx.exec_driver_sql(
            "UPDATE owner_admin_recovery_epochs SET owner_admin_recovery_generation=? "
            "WHERE household_id=? AND owner_subject_id=? AND owner_admin_recovery_generation=?",
            (generation + 1, case.scope.household_id, case.scope.owner_subject_id, generation),
        ).rowcount
        assert changed == 1

    # Same accepted isolated-epoch mutation as the current-reader negative test.
    await _canonical_await(case.factory, _canonical_sql(case.factory, advance_epoch, commit=True))
    assert (
        await _read_guard(
            case,
            monkeypatch,
            expected=None,
            expected_reads=("discover", "qualification"),
            denied=_REQUIRED,
        )
        is None
    )


@pytest.mark.parametrize("variant", ["future_supplied", "before_qualification"])
async def test_family_guard_preserves_exact_supplied_time_denial(
    lockout_case, monkeypatch, variant
):
    case = lockout_case
    qualified, _ = await _qualified(case, monkeypatch)
    if variant == "future_supplied":
        now = case.clock.now() + timedelta(microseconds=1)
        reads, error = (), "^owner_lockout_family_clock_regressed$"
    else:
        now = parse_utc_storage(qualified.receipt.qualified_at) - timedelta(microseconds=1)
        reads = ("discover", "qualification")
        error = "^owner_lockout_qualification_clock_regressed$"
    assert (
        await _read_guard(
            case,
            monkeypatch,
            expected=None,
            expected_reads=reads,
            denied=error,
            arguments={"now": now},
        )
        is None
    )


async def test_family_guard_denies_clock_regression_after_actual_qualification_read(
    lockout_case, monkeypatch
):
    case = lockout_case
    await _qualified(case, monkeypatch)
    assert (
        await _read_guard(
            case,
            monkeypatch,
            expected=None,
            expected_reads=_ALL_READS,
            denied="^owner_lockout_family_clock_regressed$",
            regress_after_qualification=True,
        )
        is None
    )


async def test_family_guard_requires_same_factory_custody_and_clock(lockout_case):
    from tuntun_core.services.auth.owner_lockout_family import (
        OwnerLockoutFamilyQualificationGuard,
    )

    case = lockout_case
    custody, _ = _installation(case)
    scope, guard = _new_guard(case)
    start = len(custody["originals"])

    def forbidden_factory():
        raise AssertionError("constructor must not allocate an original")

    with pytest.raises(TypeError, match="^owner_lockout_scope_factory_mismatch$"):
        OwnerLockoutFamilyQualificationGuard(forbidden_factory, scope, case.clock)
    with pytest.raises(TypeError, match="^owner_lockout_factory_mismatch$"):
        guard.require_uow_factory(forbidden_factory)
    with pytest.raises(TypeError, match="^owner_lockout_active_custody_required$"):
        OwnerLockoutFamilyQualificationGuard(case.factory, object(), case.clock)
    with pytest.raises(TypeError, match="^owner_lockout_factory_and_clock_required$"):
        OwnerLockoutFamilyQualificationGuard(case.factory, scope, object())
    assert custody["originals"][start:] == []
