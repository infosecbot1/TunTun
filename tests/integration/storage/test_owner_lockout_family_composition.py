from __future__ import annotations

from uuid import UUID

import pytest
from tuntun_core.services.auth.owner_lockout_family import OwnerLockoutFamilyQualificationGuard
from tuntun_core.services.transactions.installation_mutation_scope import (
    InstallationOwnedMutationScope,
)

from tests.fixtures.owner_lockout_custody import owner_custody_for, require_owner_observation
from tests.integration.search.test_search_status_budget_writes import _snapshot_in_uow
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


async def test_identity_builder_shares_real_custody_and_required_guard(lockout_case):
    case = lockout_case
    services = case.services
    scope = services.enrollment_mutations.mutation_scope
    assert type(scope) is InstallationOwnedMutationScope
    assert services.mutations._scope is scope
    assert (
        services.profiles._scope is services.enrollments._scope is services.consents._scope is scope
    )
    guard = services.profiles._lockout_family
    assert type(guard) is OwnerLockoutFamilyQualificationGuard
    assert services.enrollments._lockout_family is guard
    assert guard._custody is scope
    scope.require_uow_factory(case.factory)
    guard.require_uow_factory(case.factory)
    before = await _canonical_await(case.factory, case.snapshot())
    custody = owner_custody_for(case.factory)
    start = len(custody["originals"])

    async def exercise():
        async with scope.open() as original:
            lease = scope.require_lease_in_uow(original)
            actual = await lease.require_current_scope_in_uow(
                original,
                household_id=UUID(case.scope.household_id),
                owner_subject_id=UUID(case.scope.owner_subject_id),
            )
            assert actual == case.scope and actual.execution_provenance == "offline_fixture"
            with pytest.raises(
                PermissionError, match="^owner_lockout_current_qualification_required$"
            ):
                await guard.require_lockout_recovery_qualified_in_uow(
                    original,
                    household_id=UUID(case.scope.household_id),
                    owner_subject_id=UUID(case.scope.owner_subject_id),
                    now=case.clock.now(),
                )
            assert await original.run_sync(_snapshot_in_uow) == before
            assert scope.require_lease_in_uow(original) is lease
            assert original.transaction_outcome.state == "active"
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        return original

    original = await _canonical_await(case.factory, exercise())
    assert [item[0] for item in custody["originals"][start:]] == [original]
    require_owner_observation(custody)
    assert await _canonical_await(case.factory, case.snapshot()) == before
