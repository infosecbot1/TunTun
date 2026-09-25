from __future__ import annotations

import inspect

import pytest
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import (
    OwnerLockoutFactorVerifier,
    SqlOwnerLockoutRepository,
)
from tuntun_core.bootstrap.container import (
    _build_task1_identity_services,
    build_task1_identity_container,
    build_task1_identity_services_container,
)
from tuntun_core.services.audit.ledger import AuditLedger
from tuntun_core.services.auth.local_presence import LocalPresenceKeychainAuthority
from tuntun_core.services.auth.owner_lockout_challenge import OwnerLockoutChallengeVerifier
from tuntun_core.services.auth.owner_lockout_family import OwnerLockoutFamilyQualificationGuard
from tuntun_core.services.auth.owner_lockout_records import OwnerLockoutRecordAuthenticator
from tuntun_core.services.transactions.installation_mutation_scope import (
    InstallationOwnedMutationScope,
)

from tests.fixtures.owner_lockout_custody import owner_original
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)


@pytest.mark.parametrize(
    "builder",
    [
        build_task1_identity_container,
        build_task1_identity_services_container,
        _build_task1_identity_services,
    ],
)
def test_identity_builders_require_explicit_lockout_authority(builder):
    parameter = inspect.signature(builder).parameters["owner_lockout_authority"]
    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
    assert parameter.default is inspect.Parameter.empty


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True)
async def test_accepted_builder_shares_scope_and_real_integrity_facade(lockout_case):
    case = lockout_case
    services = case.services
    scope = services.enrollment_mutations.mutation_scope
    assert type(scope) is InstallationOwnedMutationScope
    scope.require_uow_factory(case.factory)
    assert scope._installation_authority is case.scope_authority
    assert services.profiles._scope is scope
    assert services.enrollments._scope is scope
    assert services.consents._scope is scope
    assert services.mutations._scope is scope
    assert case.actions.coordinator._scope is scope
    guard = services.profiles._lockout_family
    assert type(guard) is OwnerLockoutFamilyQualificationGuard
    assert services.enrollments._lockout_family is guard
    assert guard._custody is scope
    assert guard._clock is services.profiles._clock
    assert guard._clock is services.enrollments._clock
    guard.require_uow_factory(case.factory)
    with pytest.raises(TypeError, match="owner_lockout_factory_mismatch"):
        guard.require_uow_factory(object())
    with pytest.raises(TypeError, match="owner_lockout_scope_factory_mismatch"):
        scope.require_uow_factory(object())

    async def observe():
        async with owner_original(case.factory) as original:
            repository = original.owner_lockout
            assert type(repository) is SqlOwnerLockoutRepository
            assert type(repository._authenticator) is OwnerLockoutRecordAuthenticator
            assert type(repository._challenges) is OwnerLockoutChallengeVerifier
            factors = repository._factors
            assert type(factors) is OwnerLockoutFactorVerifier
            assert factors.authentication is services.authentication
            assert type(factors.presence) is LocalPresenceKeychainAuthority
            assert type(factors.audit_chain) is AuditLedger
            factors.require_uow_factory(case.factory)
        assert original.terminal_release_complete

    await _canonical_await(case.factory, observe())
