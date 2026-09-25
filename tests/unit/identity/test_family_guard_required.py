# mypy: disable-error-code="no-untyped-def"
from __future__ import annotations

from inspect import Parameter, signature

import pytest
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.identity.enrollment import EnrollmentService
from tuntun_core.services.identity.profiles import ProfileService

from tests.identity_support import (
    FakeEnrollmentActionOwnership,
    UnqualifiedIdentityFamilyGuard,
    _profile_create_command,
)


def _construct(service_type, env, guard):
    if service_type is ProfileService:
        return ProfileService(
            env.uow_factory,
            env.scope,
            env.audit,
            env.consent_service,
            env.subject_revocation_cascade,
            env.profile_crypto,
            env.parameter_verifier,
            env.binding_verifier,
            env.clock,
            lockout_family=guard,
        )
    assert service_type is EnrollmentService
    return EnrollmentService(
        env.uow_factory,
        env.scope,
        env.consent_service,
        env.parameter_verifier,
        env.binding_verifier,
        env.audit,
        env.clock,
        FakeEnrollmentActionOwnership(),
        lockout_family=guard,
    )


@pytest.mark.parametrize("service_type", [ProfileService, EnrollmentService])
def test_family_writer_guard_is_required_and_factory_bound(identity_env, service_type):
    dependency = signature(service_type).parameters["lockout_family"]
    assert dependency.kind is Parameter.KEYWORD_ONLY
    assert dependency.default is Parameter.empty
    _construct(service_type, identity_env, identity_env.lockout_family)
    with pytest.raises(TypeError, match="^owner_lockout_family_guard_required$"):
        _construct(service_type, identity_env, None)
    with pytest.raises(TypeError, match="^owner_lockout_family_guard_required$"):
        _construct(service_type, identity_env, object())

    def unused_factory():
        raise AssertionError("constructor must not allocate an original")

    foreign = UnqualifiedIdentityFamilyGuard(unused_factory, identity_env.scope)
    with pytest.raises(TypeError, match="^owner_lockout_family_fixture_factory_mismatch$"):
        _construct(service_type, identity_env, foreign)


@pytest.mark.asyncio
@pytest.mark.parametrize("writer", ["profile", "enrollment"])
async def test_actual_family_writer_calls_required_guard_before_insert(
    identity_env,
    mutation_scope,
    bound_enrollment_request_factory,
    owner_auth_factory,
    writer,
):
    if writer == "profile":
        command = _profile_create_command(identity_env, profile_class=ProfileClass.ADULT)
        invoke = identity_env.profile_service.create_in_uow
    else:
        command = bound_enrollment_request_factory()
        invoke = identity_env.enrollment_service.request_in_uow
    auth = owner_auth_factory(command.action_binding)
    before_profiles = dict(identity_env.profiles)
    before_enrollments = dict(identity_env.enrollments)
    before_audits = dict(identity_env.audit_count_by_event)
    assert identity_env.lockout_family.calls == []
    async with mutation_scope.open() as original:
        with pytest.raises(
            PermissionError, match="^owner_lockout_family_fixture_qualification_required$"
        ):
            await invoke(original, command, auth)
        assert len(identity_env.lockout_family.calls) == 1
        checked, household_id, owner_id, checked_at = identity_env.lockout_family.calls[0]
        assert checked is original
        assert household_id == command.action_binding.household_id
        assert owner_id == auth.subject_id == identity_env.owner.id
        assert checked_at == identity_env.clock.now()
        assert identity_env.profiles == before_profiles
        assert identity_env.enrollments == before_enrollments
        assert identity_env.audit_count_by_event == before_audits
        await original.rollback()
