from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.profile_action_mapper import (
    ProfileDeleteIntent,
    ProfileExportIntent,
    ProfileLifecycleActionMapper,
)
from tuntun_core.domain.profile import Profile, ProfileClass
from tuntun_core.services.actions.parameter_binding import (
    ActionParameterBindingVerifier,
    ActionResourceScopeBuilder,
)
from tuntun_core.services.actions.provenance import ActionProposalProvenance
from tuntun_core.services.actions.validator import ActionValidator
from tuntun_core.services.data_lifecycle.export import (
    LifecycleActionCommandMapper,
    profile_delete_parameters,
    profile_export_parameters,
)
from tuntun_core.services.identity.runtime import PrivateCommitmentService, Task1IdentityKeyMaterial
from tuntun_core.services.policy.action_registry import ActionRegistry

NOW = datetime(2026, 9, 20, 12, tzinfo=UTC)
ROOT = bytes(range(32))
KEY_ID = "owner-profile-parameters-v1"
LABEL = "अनन्या 🪷"


class Clock:
    def now(self) -> datetime:
        return NOW


class Ids:
    def uuid4(self) -> UUID:
        return uuid4()


class Authority:
    def __init__(self) -> None:
        self.calls = 0
        self.reject = False

    async def require_current_in_uow(self, uow, context, now):
        self.calls += 1
        assert now == NOW
        if self.reject:
            raise PermissionError("current_owner_authority_required")
        return context


class Profiles:
    def __init__(self, profile: Profile) -> None:
        self.profile = profile
        self.calls = 0

    async def get_scoped(self, household_id, profile_id):
        self.calls += 1
        return self.profile


class ObservedProfileCrypto(ProfileCrypto):
    def __init__(self):
        super().__init__(ROOT)
        self.opens = 0

    def open_display_label(self, *args, **kwargs):
        self.opens += 1
        return super().open_display_label(*args, **kwargs)


class Sources:
    def __init__(self) -> None:
        self.calls = []

    async def issue_in_uow(self, uow, context, *, origin):
        self.calls.append((uow, context, origin))
        return uuid4()


@pytest.fixture
def fixture():
    principal = AdminSessionPrincipal(
        admin_session_id=uuid4(),
        household_id=uuid4(),
        subject_id=uuid4(),
        owner_generation=2,
        profile_version=3,
        session_version=4,
        access_mode="loopback",
        authenticated_at=NOW - timedelta(minutes=1),
        idle_expires_at=NOW + timedelta(minutes=15),
        absolute_expires_at=NOW + timedelta(hours=1),
    )
    context = OwnerRequestContext(principal=principal)
    crypto = ObservedProfileCrypto()
    target_id = uuid4()
    profile = Profile(
        id=target_id,
        household_id=principal.household_id,
        guardian_id=None,
        guardian_generation=0,
        profile_class=ProfileClass.ADULT,
        encrypted_display_label=crypto.seal_display_label(
            principal.household_id, target_id, 7, LABEL
        ),
        active=True,
        authority_generation=1,
        version=7,
        next_reenrollment_reminder_at=None,
        created_at=NOW,
        updated_at=NOW,
    )
    profiles = Profiles(profile)
    authority, sources = Authority(), Sources()
    commitments = PrivateCommitmentService(Task1IdentityKeyMaterial(ROOT, KEY_ID))
    provenance = ActionProposalProvenance(ROOT, key_id=KEY_ID)
    mapper = ProfileLifecycleActionMapper(
        authority=authority,
        profile_crypto=crypto,
        commitments=commitments,
        provenance=provenance,
        sources=sources,
        clock=Clock(),
        ids=Ids(),
    )
    return SimpleNamespace(
        mapper=mapper,
        context=context,
        profiles=profiles,
        authority=authority,
        sources=sources,
        provenance=provenance,
        commitments=commitments,
        uow=SimpleNamespace(profiles=profiles),
        idempotency_key=uuid4(),
        crypto=crypto,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("intent_type", [ProfileExportIntent, ProfileDeleteIntent])
async def test_maps_target_separately_from_owner_with_canonical_binding(fixture, intent_type):
    f = fixture
    intent = intent_type(profile_id=f.profiles.profile.id, exact_label=LABEL)
    mapped = await f.mapper.map_in_uow(f.uow, f.context, intent, f.idempotency_key)
    draft = mapped.draft
    assert draft.subject_id == f.profiles.profile.id != f.context.principal.subject_id
    assert draft.expected_version == 7
    assert draft.resource_id == f.profiles.profile.id
    assert (
        mapped.context.subject_id
        == mapped.context.actor_subject_id
        == f.context.principal.subject_id
    )
    assert mapped.context.session_id == f.context.principal.admin_session_id
    assert draft.expires_at == NOW + timedelta(minutes=5)
    assert draft.idempotency_key == f.idempotency_key
    parameters = (
        profile_export_parameters
        if intent_type is ProfileExportIntent
        else profile_delete_parameters
    )(
        profile_id=f.profiles.profile.id,
        expected_version=7,
    )
    assert draft.parameters_commitment == f.commitments.commit_private(
        "action.parameters", canonical_mapping_bytes(parameters)
    )
    assert mapped.intent_commitment == f.mapper.intent_commitment(
        f.context, f.idempotency_key, intent
    )
    assert LABEL in mapped.display_text
    assert len(mapped.display_text) <= 256
    assert f.authority.calls >= 1
    assert f.sources.calls == [(f.uow, mapped.context, "admin")]
    assert f.provenance.require_exact_draft(draft, mapped.context).origin == "admin"
    validated = ActionValidator(
        ActionRegistry.default(), ActionResourceScopeBuilder(), Clock()
    ).validate(draft, mapped.context)
    assert validated.required_assurance == "passkey_verified"
    command = LifecycleActionCommandMapper(
        ActionParameterBindingVerifier(ROOT, key_id=KEY_ID)
    ).lifecycle(draft, validated.binding)
    assert command.profile_id == f.profiles.profile.id


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ["id", "household_id", "active", "revoked_at", "version"])
async def test_rejects_wrong_or_inactive_target_before_label_decryption(fixture, change):
    f = fixture
    intent = ProfileDeleteIntent(profile_id=f.profiles.profile.id, exact_label=LABEL)
    value = {
        "id": uuid4(),
        "household_id": uuid4(),
        "active": False,
        "revoked_at": NOW,
        "version": True,
    }[change]
    f.profiles.profile = f.profiles.profile.model_copy(update={change: value})
    with pytest.raises(PermissionError):
        await f.mapper.map_in_uow(f.uow, f.context, intent, f.idempotency_key)
    assert not f.sources.calls
    assert f.crypto.opens == 0


@pytest.mark.asyncio
async def test_owner_revalidation_precedes_target_read(fixture):
    f = fixture
    f.authority.reject = True
    with pytest.raises(PermissionError, match="current_owner_authority_required"):
        await f.mapper.map_in_uow(
            f.uow,
            f.context,
            ProfileDeleteIntent(profile_id=f.profiles.profile.id, exact_label=LABEL),
            f.idempotency_key,
        )
    assert f.profiles.calls == 0
    assert not f.sources.calls
    assert f.crypto.opens == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("label", ["Ananya", LABEL + " ", LABEL.lower() + "x"])
async def test_exact_label_does_not_normalize_or_echo_input(fixture, label):
    f = fixture
    with pytest.raises(PermissionError, match="^profile_confirmation_label_mismatch$"):
        await f.mapper.map_in_uow(
            f.uow,
            f.context,
            ProfileDeleteIntent(profile_id=f.profiles.profile.id, exact_label=label),
            f.idempotency_key,
        )
    assert not f.sources.calls


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field,value",
    [
        ("expected_version", 7),
        ("action_name", "profile.revoke"),
        ("exact_label", ""),
        ("profile_id", "bad"),
    ],
)
async def test_factory_bypassed_intent_is_rejected_before_authority_or_reads(fixture, field, value):
    f = fixture
    forged = ProfileDeleteIntent(profile_id=f.profiles.profile.id, exact_label=LABEL).model_copy(
        update={field: value}
    )
    with pytest.raises((PermissionError, ValueError)):
        await f.mapper.map_in_uow(f.uow, f.context, forged, f.idempotency_key)
    assert f.profiles.calls == f.authority.calls == 0


@pytest.mark.parametrize("label", ["", "a" * 129, "a\n", "a\x7f", "\ud800"])
def test_closed_intents_reject_unusable_labels(label):
    with pytest.raises((ValidationError, ValueError)):
        ProfileDeleteIntent(profile_id=uuid4(), exact_label=label)


def test_intent_commitment_binds_every_owner_epoch_and_desired_field(fixture):
    f = fixture
    intent = ProfileDeleteIntent(profile_id=f.profiles.profile.id, exact_label=LABEL)
    original = f.mapper.intent_commitment(f.context, f.idempotency_key, intent)
    for field in AdminSessionPrincipal.model_fields:
        value = getattr(f.context.principal, field)
        if field == "access_mode":
            continue
        changed = (
            uuid4()
            if type(value) is UUID
            else value + 1
            if type(value) is int
            else value + timedelta(seconds=1)
        )
        context = replace(
            f.context, principal=f.context.principal.model_copy(update={field: changed})
        )
        assert f.mapper.intent_commitment(context, f.idempotency_key, intent) != original
    assert f.mapper.intent_commitment(f.context, uuid4(), intent) != original
    assert (
        f.mapper.intent_commitment(
            f.context,
            f.idempotency_key,
            ProfileExportIntent(profile_id=intent.profile_id, exact_label=LABEL),
        )
        != original
    )
    for field, value in (("profile_id", uuid4()), ("exact_label", "changed")):
        assert (
            f.mapper.intent_commitment(
                f.context, f.idempotency_key, intent.model_copy(update={field: value})
            )
            != original
        )


@pytest.mark.asyncio
async def test_exact_label_preserves_distinct_unicode_encodings(fixture):
    f = fixture
    composed, decomposed = "Caf\u00e9", "Cafe\u0301"
    target = f.profiles.profile
    f.profiles.profile = target.model_copy(
        update={
            "encrypted_display_label": f.crypto.seal_display_label(
                target.household_id, target.id, target.version, decomposed
            ),
        }
    )
    exact = ProfileDeleteIntent(profile_id=target.id, exact_label=decomposed)
    different = ProfileDeleteIntent(profile_id=target.id, exact_label=composed)
    assert exact.exact_label.encode("utf-8") == decomposed.encode("utf-8")
    assert f.mapper.intent_commitment(
        f.context, f.idempotency_key, exact
    ) != f.mapper.intent_commitment(f.context, f.idempotency_key, different)
    with pytest.raises(PermissionError, match="profile_confirmation_label_mismatch"):
        await f.mapper.map_in_uow(f.uow, f.context, different, f.idempotency_key)
    mapped = await f.mapper.map_in_uow(f.uow, f.context, exact, f.idempotency_key)
    assert decomposed in mapped.display_text
