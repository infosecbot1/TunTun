"""Real generic-subject reads, not speaker or full-route provenance.

Persisted profiles and owner pointers below are explicit repository fixtures.
No workflow/identity decision/provider call is run, and no route is authorized.
Constructor migrated only after genuine active-adult owner-only rejection.
"""

from contextlib import contextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.bootstrap.container import _SqlCurrentOwnerGuardianRouteSubjectAuthority
from tuntun_core.domain.profile import Profile, ProfileClass
from tuntun_core.services.identity.current_owner import CurrentOwnerAuthorityRepository
from tuntun_core.services.providers.route_authorization import SqlRoutePrerequisites

from tests.fixtures.search_answer_path import answer_fixture
from tests.identity_support import task1_test_identity_keys
from tests.integration.search.test_search_status_budget_writes import database, route_clock

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


async def _forbidden_provider(payload):
    raise AssertionError("subject component must not perform provider I/O")


class _UnusedOrchestrators:
    def build_for(self, **kwargs):
        raise AssertionError("subject component must not execute a search workflow")


def _unused_orchestrators(fixture):
    return _UnusedOrchestrators()


def _prerequisites(f):
    return SqlRoutePrerequisites(
        f.clock,
        _SqlCurrentOwnerGuardianRouteSubjectAuthority(
            f.clock, profiles=f.identity_services.profiles
        ),
        f.identity_services.consent_hmac_verifier,
        f.runtime_identities,
    )


async def _persist_profile(
    f,
    original,
    profile_class,
    *,
    generation=7,
    active=True,
    revoked=False,
    guardian=None,
):
    """Labeled repository fixture, never an authenticated current-turn subject."""
    keys = task1_test_identity_keys()
    crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
    subject_id = uuid4()
    household_id = f.adult.household_id
    profile = Profile(
        id=subject_id,
        household_id=household_id,
        guardian_id=None if guardian is None else guardian.id,
        guardian_generation=0 if guardian is None else guardian.authority_generation,
        profile_class=profile_class,
        encrypted_display_label=crypto.seal_display_label(
            household_id,
            subject_id,
            1,
            "Synthetic subject component fixture",
        ),
        encrypted_persona_traits=None,
        current_consent_receipt_ids=(),
        active=active,
        authority_generation=generation,
        version=1,
        next_reenrollment_reminder_at=None,
        created_at=f.clock.now(),
        updated_at=f.clock.now(),
        revoked_at=f.clock.now() if revoked else None,
    )
    await original.profiles.insert(profile)
    return profile


async def _install_owner(f, original, owner, *, generation=None):
    # Real pointer producer; this is not a complete owner-recovery ceremony.
    await CurrentOwnerAuthorityRepository(f.database.factory).install_in_uow(
        original,
        owner.household_id,
        owner.id,
        owner_generation=owner.authority_generation if generation is None else generation,
        changed_at=f.clock.now(),
    )


async def _active_subject(f, original, profile_class, *, generation=7):
    guardian = None
    if profile_class in (ProfileClass.K2, ProfileClass.N1):
        guardian = await _persist_profile(f, original, ProfileClass.OWNER)
        await _install_owner(f, original, guardian)
    subject = await _persist_profile(
        f,
        original,
        profile_class,
        generation=generation,
        guardian=guardian,
    )
    if profile_class is ProfileClass.OWNER:
        await _install_owner(f, original, subject)
    return subject


@contextmanager
def _observe_original(f, original, monkeypatch):
    """Observe and delegate real reads; never replace authority results."""
    seen = SimpleNamespace(profiles=[], owners=[], nested=[])
    service = f.identity_services.profiles
    real_active = service.require_current_active_in_uow
    repository = original.profiles
    real_owner = repository.require_current_owner_guardian_generation
    assert repository._uow is original

    async def observe_active(uow, household_id, subject_id):
        seen.profiles.append((uow, household_id, subject_id))
        result = await real_active(uow, household_id, subject_id)
        assert type(result) is Profile
        assert type(result.profile_class) is ProfileClass
        return result

    async def observe_owner(household_id, subject_id, now):
        seen.owners.append((repository._uow, household_id, subject_id))
        return await real_owner(household_id, subject_id, now)

    def forbid_nested(factory):
        seen.nested.append(factory)
        raise AssertionError("subject authority opened a nested native UoW")

    with monkeypatch.context() as patch:
        patch.setattr(service, "require_current_active_in_uow", observe_active)
        patch.setattr(repository, "require_current_owner_guardian_generation", observe_owner)
        patch.setattr(type(f.database.factory), "__call__", forbid_nested)
        yield seen
    # Outside the sanitized prerequisite call: swallowed errors cannot hide this.
    assert seen.nested == []
    assert all(call[0] is original for call in seen.profiles + seen.owners)


@pytest.mark.parametrize(
    "profile_class",
    [
        ProfileClass.OWNER,
        ProfileClass.ADULT,
        ProfileClass.K2,
        ProfileClass.N1,
    ],
    ids=["owner", "adult", "k2", "n1"],
)
async def test_actual_profile_service_reads_generation_in_supplied_original(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    profile_class,
):
    async with answer_fixture(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=_forbidden_provider,
        orchestrators=_unused_orchestrators,
    ) as f:
        prerequisites = _prerequisites(f)
        async with f.database.factory() as original:
            subject = await _active_subject(f, original, profile_class)
            with _observe_original(f, original, monkeypatch) as seen:
                for expected in (None, subject.authority_generation):
                    generation = await prerequisites.require_current_subject_authority(
                        original,
                        subject.household_id,
                        subject.id,
                        expected,
                    )
                    assert type(generation) is int
                    assert generation == 7
            assert seen.profiles == [(original, subject.household_id, subject.id)] * 2
            assert seen.owners == (
                [(original, subject.household_id, subject.id)] * 2
                if profile_class is ProfileClass.OWNER
                else []
            )
            await original.rollback()


@pytest.mark.parametrize(
    "profile_class",
    [
        ProfileClass.OWNER,
        ProfileClass.ADULT,
        ProfileClass.K2,
        ProfileClass.N1,
    ],
    ids=["owner", "adult", "k2", "n1"],
)
@pytest.mark.parametrize("expected_generation", [8, 7.0], ids=["changed", "equal_float"])
async def test_expected_generation_mismatch_is_sanitized(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    profile_class,
    expected_generation,
):
    async with answer_fixture(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=_forbidden_provider,
        orchestrators=_unused_orchestrators,
    ) as f:
        prerequisites = _prerequisites(f)
        async with f.database.factory() as original:
            subject = await _active_subject(f, original, profile_class)
            with (
                _observe_original(f, original, monkeypatch) as seen,
                pytest.raises(PermissionError, match="^route_invalidated:subject_authority$"),
            ):
                await prerequisites.require_current_subject_authority(
                    original,
                    subject.household_id,
                    subject.id,
                    expected_generation,
                )
            assert seen.profiles == [(original, subject.household_id, subject.id)]
            await original.rollback()


@pytest.mark.parametrize("invalid", ["wrong_household", "missing", "inactive", "revoked"])
async def test_scoped_current_profile_failures_are_sanitized(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    invalid,
):
    async with answer_fixture(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=_forbidden_provider,
        orchestrators=_unused_orchestrators,
    ) as f:
        prerequisites = _prerequisites(f)
        async with f.database.factory() as original:
            subject = await _persist_profile(
                f,
                original,
                ProfileClass.ADULT,
                active=invalid not in ("inactive", "revoked"),
                revoked=invalid == "revoked",
            )
            household_id = uuid4() if invalid == "wrong_household" else subject.household_id
            subject_id = uuid4() if invalid == "missing" else subject.id
            with (
                _observe_original(f, original, monkeypatch) as seen,
                pytest.raises(PermissionError, match="^route_invalidated:subject_authority$"),
            ):
                await prerequisites.require_current_subject_authority(
                    original,
                    household_id,
                    subject_id,
                    None,
                )
            assert seen.profiles == [(original, household_id, subject_id)]
            assert seen.owners == []
            await original.rollback()


@pytest.mark.parametrize("invalid", ["historical_pointer", "generation_drift"])
async def test_active_owner_still_requires_canonical_pointer_and_generation(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    invalid,
):
    async with answer_fixture(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=_forbidden_provider,
        orchestrators=_unused_orchestrators,
    ) as f:
        prerequisites = _prerequisites(f)
        async with f.database.factory() as original:
            subject = await _active_subject(f, original, ProfileClass.OWNER)
            if invalid == "historical_pointer":
                # Deliberately inconsistent rollback-only negative fixture.
                # Preserve the single-active-owner index at every step; this is
                # not a recovery ceremony or current-turn identity producer.
                assert (
                    await original.run_sync(
                        lambda db: (
                            db.exec_driver_sql(
                                "UPDATE subjects SET active=0 WHERE id=? AND active=1",
                                (str(subject.id),),
                            ).rowcount
                        )
                    )
                    == 1
                )
                replacement = await _persist_profile(
                    f,
                    original,
                    ProfileClass.OWNER,
                    generation=8,
                )
                await _install_owner(f, original, replacement)
                assert (
                    await original.run_sync(
                        lambda db: (
                            db.exec_driver_sql(
                                "UPDATE subjects SET active=0 WHERE id=? AND active=1",
                                (str(replacement.id),),
                            ).rowcount
                        )
                    )
                    == 1
                )
                assert (
                    await original.run_sync(
                        lambda db: (
                            db.exec_driver_sql(
                                "UPDATE subjects SET active=1 WHERE id=? AND active=0",
                                (str(subject.id),),
                            ).rowcount
                        )
                    )
                    == 1
                )
                pointer = await original.run_sync(
                    lambda db: tuple(
                        db.exec_driver_sql(
                            "SELECT subject_id,owner_generation FROM current_owner_authority "
                            "WHERE household_id=?",
                            (str(subject.household_id),),
                        ).one()
                    )
                )
                assert pointer == (str(replacement.id), 8)
            else:
                await _install_owner(f, original, subject, generation=8)
            # Deliberately inconsistent repository state, not recovery proof:
            # the original owner is still active at generation 7 in both cases.
            with (
                _observe_original(f, original, monkeypatch) as seen,
                pytest.raises(PermissionError, match="^route_invalidated:subject_authority$"),
            ):
                await prerequisites.require_current_subject_authority(
                    original,
                    subject.household_id,
                    subject.id,
                    7,
                )
            assert seen.profiles == [(original, subject.household_id, subject.id)]
            assert seen.owners == [(original, subject.household_id, subject.id)]
            await original.rollback()
