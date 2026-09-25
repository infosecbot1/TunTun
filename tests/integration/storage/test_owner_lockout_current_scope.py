from __future__ import annotations

from uuid import UUID

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.deploy import owner_lockout_scope as scope_module
from tuntun_core.deploy.installation_ownership import _POSITIVE_QUARANTINE
from tuntun_core.services.auth.owner_lockout_records import OwnerLockoutScope

from tests.fixtures.owner_lockout_custody import (
    close_owner_original,
    require_owner_observation,
)
from tests.integration.search.test_search_status_budget_writes import _snapshot_in_uow
from tests.integration.storage.test_owner_lockout_closed_scope import (
    _alter_signed_fixture,
    _authority,
    _change_current_owner_generation,
    _different_id,
    _installation,
    _leased_original,
    _released_rollback,
)
from tests.integration.storage.test_owner_lockout_dpop import _prepared_login, _prove
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = pytest.mark.asyncio


def _identity(case):
    return {
        "household_id": UUID(case.run.scope.household_id),
        "owner_subject_id": UUID(case.run.scope.owner_subject_id),
    }


async def _read_scope_readonly(case, probe=None, *, extra_originals=0):
    before = await _canonical_await(case.factory, case.snapshot())
    custody, _ = _installation(case)
    authority = _authority(case)
    authority.require_uow_factory(case.factory)

    async def read():
        with authority.acquire() as lease:
            assert lease._positive in _POSITIVE_QUARANTINE
            async with _leased_original(case, lease) as original:
                assert lease._original is original
                assert not lease.quarantined
                assert original.transaction_outcome.state == "active"
                assert not original.transaction_outcome.exit_complete
                assert not original.terminal_release_complete
                in_writer_before = await original.run_sync(_snapshot_in_uow)
                assert in_writer_before == before
                if probe is None:
                    result = await lease.require_current_scope_in_uow(original, **_identity(case))
                    assert type(result) is OwnerLockoutScope
                else:
                    result = await probe(lease, original)
                assert lease._original is original
                assert lease._positive in _POSITIVE_QUARANTINE
                assert not lease.quarantined
                assert original.transaction_outcome.state == "active"
                assert not original.transaction_outcome.exit_complete
                assert not original.terminal_release_complete
                assert await original.run_sync(_snapshot_in_uow) == in_writer_before
                await original.rollback()
            _released_rollback(original)
            # The actual original is released while the ownership lock remains held.
            assert lease._positive in _POSITIVE_QUARANTINE
            assert not lease.quarantined
        assert lease._positive not in _POSITIVE_QUARANTINE
        require_owner_observation(custody)
        return result, original

    start = len(custody["originals"])
    result, original = await _canonical_await(case.factory, read())
    allocated = custody["originals"][start:]
    assert len(allocated) == 1 + extra_originals
    assert allocated[0][0] is original
    worker = allocated[0][1]
    assert worker is not None and worker.done()
    assert all(owner is worker for _, owner in allocated)
    assert all(item.terminal_release_complete for item, _ in allocated)
    _released_rollback(original)
    require_owner_observation(custody)
    assert await _canonical_await(case.factory, case.snapshot()) == before
    return result


async def test_current_closed_scope_discovers_genuine_complete_scope_readonly(lockout_case):
    case = lockout_case

    actual = await _read_scope_readonly(case)

    assert actual == case.run.scope
    assert actual.execution_provenance == "offline_fixture"
    assert actual.original_setup_request_id is None
    assert (case.factor_validation_calls, case.replacement_insert_calls) == (0, 0)


async def test_current_closed_scope_reads_changed_generation_and_old_comparison_denies(
    lockout_case,
):
    case = lockout_case
    assert await _read_scope_readonly(case) == case.run.scope
    before_change = dict(await _canonical_await(case.factory, case.snapshot()))
    await _canonical_await(case.factory, _change_current_owner_generation(case))
    after_change = dict(await _canonical_await(case.factory, case.snapshot()))
    assert after_change.keys() == before_change.keys()
    for table in before_change:
        if table != "current_owner_authority":
            assert after_change[table] == before_change[table]
    assert after_change["current_owner_authority"] != before_change["current_owner_authority"]

    async def read_and_compare(lease, original):
        actual = await lease.require_current_scope_in_uow(original, **_identity(case))
        assert type(actual) is OwnerLockoutScope
        assert actual.owner_generation == case.run.scope.owner_generation + 1
        excluded = {"owner_generation"}
        assert actual.model_dump(mode="python", exclude=excluded) == case.run.scope.model_dump(
            mode="python", exclude=excluded
        )
        with pytest.raises(PermissionError, match="^owner_lockout_complete_scope_mismatch$"):
            await lease.require_scope_in_uow(original, case.run.scope)
        return actual

    actual = await _read_scope_readonly(case, read_and_compare)

    assert actual != case.run.scope
    assert dict(await _canonical_await(case.factory, case.snapshot())) == after_change


@pytest.mark.parametrize("foreign", ["household_id", "owner_subject_id"])
async def test_current_closed_scope_denies_different_household_or_owner(lockout_case, foreign):
    case = lockout_case
    assert await _read_scope_readonly(case) == case.run.scope
    identities = _identity(case)
    identities[foreign] = UUID(_different_id(str(identities[foreign])))

    async def denied(lease, original):
        with pytest.raises(PermissionError, match="^owner_lockout_closed_scope_mismatch$"):
            await lease.require_current_scope_in_uow(original, **identities)

    assert await _read_scope_readonly(case, denied) is None


@pytest.mark.parametrize(
    ("variant", "message"),
    [
        ("ready_epoch", "ownership_ready_invalid"),
        ("closure", "owner_lockout_closed_scope_mismatch"),
    ],
)
async def test_current_closed_scope_denies_actual_ready_or_closure_tamper(
    lockout_case, variant, message
):
    case = lockout_case
    assert await _read_scope_readonly(case) == case.run.scope
    before_tamper = dict(await _canonical_await(case.factory, case.snapshot()))
    # Mutate the actual isolated external authority under its real lock. The
    # signed-ready case retains valid cryptography; the closure case conflicts
    # with the immutable SQL closure. Do not disable its transition trigger.
    _alter_signed_fixture(case, variant)
    before_deny = dict(await _canonical_await(case.factory, case.snapshot()))
    assert before_deny == before_tamper

    async def denied(lease, original):
        with pytest.raises(PermissionError, match=f"^{message}$"):
            await lease.require_current_scope_in_uow(original, **_identity(case))

    assert await _read_scope_readonly(case, denied) is None
    assert dict(await _canonical_await(case.factory, case.snapshot())) == before_deny


async def test_current_closed_scope_denies_unbound_genuine_original_before_lookups(
    lockout_case, monkeypatch
):
    case = lockout_case
    assert await _read_scope_readonly(case) == case.run.scope

    async def denied(lease, original):
        other = case.factory()  # Tracked genuine allocation, deliberately never entered.
        primary = None

        def forbidden_context(*args, **kwargs):
            raise AssertionError("unexpected_installed_context_lookup")

        async def forbidden_sql(*args, **kwargs):
            raise AssertionError("unexpected_original_sql_lookup")

        try:
            with monkeypatch.context() as patch:
                patch.setattr(scope_module, "installed_ownership_context", forbidden_context)
                patch.setattr(AsyncUnitOfWork, "run_sync", forbidden_sql)
                with pytest.raises(
                    PermissionError, match="^owner_lockout_original_scope_required$"
                ):
                    await lease.require_current_scope_in_uow(other, **_identity(case))
            assert lease._original is original
            assert other.transaction_outcome is None
        except BaseException as error:
            primary = error
            raise
        finally:
            await close_owner_original(case.factory, other, primary)
        assert other.terminal_release_complete
        assert other.transaction_outcome is None
        return other

    unused = await _read_scope_readonly(case, denied, extra_originals=1)

    assert type(unused) is AsyncUnitOfWork
    assert unused.transaction_outcome is None
    assert unused.terminal_release_complete


@pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True)
async def test_current_closed_scope_connects_genuine_dpop_to_qualification_in_same_original(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, key, session, _, _ = await _prepared_login(case, monkeypatch)
    qualified = await _prove(
        case, monkeypatch, finished, key, session, case.make_owner_login(qualify=True)
    )
    assert qualified.run.state == "replacement_login_verified"
    assert qualified.run.revision == 5
    household_id = UUID(finished.scope.household_id)
    owner_subject_id = UUID(finished.scope.owner_subject_id)

    async def discover_and_authenticate(lease, original):
        actual_scope = await lease.require_current_scope_in_uow(
            original,
            household_id=household_id,
            owner_subject_id=owner_subject_id,
        )
        assert type(actual_scope) is OwnerLockoutScope
        assert actual_scope.execution_provenance == "offline_fixture"
        assert actual_scope.original_setup_request_id is None
        receipt = await original.owner_lockout.require_current_qualification_in_uow(
            actual_scope, now=case.clock.now()
        )
        assert receipt == qualified.receipt
        return actual_scope, receipt

    actual_scope, receipt = await _read_scope_readonly(case, discover_and_authenticate)

    assert actual_scope == qualified.run.scope
    assert receipt == qualified.receipt
