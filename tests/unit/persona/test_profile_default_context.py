"""Actual profile defaults must be consumable without custom persona consent."""

from pathlib import Path

import pytest
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.context_builder import ContextBuilder
from tuntun_core.services.persona_builder import PersonaBuilder


@pytest.mark.asyncio
@pytest.mark.parametrize("profile_class", (ProfileClass.OWNER, ProfileClass.ADULT))
async def test_canonical_profile_default_builds_bounded_context(
    profile_service, profile_factory, now, profile_class
) -> None:
    profile = profile_factory(profile_class, name="private-default-profile-sentinel")
    projection = await profile_service.get_persona_projection(profile.household_id, profile.id, now)
    assert projection.model_dump() == {
        "role": profile_class.value,
        "context": "general",
        "tone": "neutral",
        "depth": "standard",
        "learning_level": "none",
    }
    builder = ContextBuilder(PersonaBuilder.from_directory(Path("prompts")))
    messages = builder.messages(projection, "en", "Hello")
    assert messages[1] == {"role": "user", "content": "Hello"}
    assert "Use standard detail." in messages[0]["content"]
    assert "private-default-profile-sentinel" not in messages[0]["content"]
    assert str(profile.id) not in messages[0]["content"]
    assert str(profile.household_id) not in messages[0]["content"]
