from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest
from tuntun_contracts.identity import PersonaTraits
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.profile_action_mapper import (
    ProfileDeleteIntent,
    ProfileExportIntent,
    ProfileLifecycleActionMapper,
)
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.actions.provenance import ActionProposalProvenance
from tuntun_core.services.identity.runtime import (
    PrivateCommitmentService,
    Task1IdentityKeyMaterial,
)

from tests.identity_support import _persona_command
from tests.unit.api.test_profile_action_mapper import (
    KEY_ID,
    ROOT,
    Authority,
    Clock,
    Ids,
    Sources,
)

LABEL = "Cafe\u0301 · अनन्या 🪷"


def _mapper(identity_env) -> tuple[ProfileLifecycleActionMapper, OwnerRequestContext]:
    now = Clock().now()
    owner = identity_env.owner
    context = OwnerRequestContext(
        principal=AdminSessionPrincipal(
            admin_session_id=uuid4(),
            household_id=owner.household_id,
            subject_id=owner.id,
            owner_generation=owner.authority_generation,
            profile_version=owner.version,
            session_version=1,
            access_mode="loopback",
            authenticated_at=now - timedelta(minutes=1),
            idle_expires_at=now + timedelta(minutes=15),
            absolute_expires_at=now + timedelta(hours=1),
        )
    )
    mapper = ProfileLifecycleActionMapper(
        authority=Authority(),
        profile_crypto=identity_env.profile_crypto,
        commitments=PrivateCommitmentService(Task1IdentityKeyMaterial(ROOT, KEY_ID)),
        provenance=ActionProposalProvenance(ROOT, key_id=KEY_ID),
        sources=Sources(),
        clock=Clock(),
        ids=Ids(),
    )
    return mapper, context


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("operation", "intent_type"),
    [
        pytest.param("replace", ProfileExportIntent, id="replace-then-export"),
        pytest.param("clear", ProfileDeleteIntent, id="clear-then-delete"),
    ],
)
async def test_persona_version_change_remains_compatible_with_lifecycle_mapper(
    identity_env,
    profile_service,
    mutation_scope,
    operation,
    intent_type,
) -> None:
    profile = identity_env.profile_factory(
        ProfileClass.ADULT,
        name=LABEL,
        encrypted_custom_traits=operation == "clear",
    )
    traits = (
        PersonaTraits(
            context="technical_security",
            tone="precise",
            depth="detailed",
            learning_level="none",
        )
        if operation == "replace"
        else None
    )
    if traits is not None:
        identity_env.install_personalization(profile, profile.id)
    command = _persona_command(identity_env, profile, profile.id, traits)

    async with mutation_scope.open() as uow:
        updated = await profile_service.update_persona_traits_in_uow(
            uow,
            command,
            identity_env.auth_context(profile.id, command.action_binding),
        )
        await uow.commit()

    assert updated.version == profile.version + 1
    mapper, context = _mapper(identity_env)
    async with mutation_scope.open() as uow:
        mapped = await mapper.map_in_uow(
            uow,
            context,
            intent_type(profile_id=profile.id, exact_label=LABEL),
            uuid4(),
        )
        with pytest.raises(PermissionError, match="^profile_confirmation_label_mismatch$"):
            await mapper.map_in_uow(
                uow,
                context,
                intent_type(profile_id=profile.id, exact_label=LABEL + " changed"),
                uuid4(),
            )
        await uow.rollback()

    assert updated.encrypted_display_label != profile.encrypted_display_label
    assert (
        identity_env.profile_crypto.open_display_label(
            updated.household_id,
            updated.id,
            updated.version,
            updated.encrypted_display_label,
        )
        == LABEL
    )
    assert mapped.draft.expected_version == updated.version
    assert LABEL in mapped.display_text
