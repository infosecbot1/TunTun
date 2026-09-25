from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import tuntun_core.services.persona_builder as persona_builder_module
from tuntun_contracts.identity import PersonaProjection
from tuntun_core.services.persona_builder import PersonaBuilder, _read_prompt_text
from tuntun_core.services.providers.redactor import Redactor


def test_child_persona_contains_no_identity_or_adult_private_fact() -> None:
    persona = PersonaProjection(
        role="n1",
        context="early_learning",
        tone="warm",
        depth="brief",
        learning_level="n1",
    )

    prompt = PersonaBuilder.from_directory(Path("prompts")).build(
        persona=persona, language="hinglish"
    )

    assert "n1" not in prompt.casefold()
    assert "private adult" not in prompt.lower()
    assert "very short" in prompt.lower()


def test_projection_is_exact_and_contains_no_identifier_or_free_form_trait() -> None:
    persona = PersonaProjection(
        role="adult",
        context="technical_security",
        tone="precise",
        depth="detailed",
        learning_level="none",
    )

    assert tuple(PersonaProjection.model_fields) == (
        "role",
        "context",
        "tone",
        "depth",
        "learning_level",
    )
    prompt = PersonaBuilder.from_directory(Path("prompts")).build(persona=persona, language="en")

    assert "security architecture" in prompt.lower()
    assert "detailed" in prompt.lower()


@pytest.mark.parametrize(
    "persona",
    (
        PersonaProjection(
            role="k2",
            context="technical_security",
            tone="precise",
            depth="detailed",
            learning_level="k2",
        ),
        PersonaProjection(
            role="n1",
            context="household_practical",
            tone="practical",
            depth="standard",
            learning_level="n1",
        ),
        PersonaProjection(
            role="guest",
            context="technical_security",
            tone="precise",
            depth="detailed",
            learning_level="none",
        ),
    ),
)
def test_persona_projection_matrix_rejects_child_or_guest_adult_traits(
    persona: PersonaProjection,
) -> None:
    with pytest.raises(ValueError, match="unsafe persona projection"):
        PersonaBuilder.from_directory(Path("prompts")).build(persona=persona, language="en")


def test_built_system_prompt_is_bounded_before_provider_context_construction(
    tmp_path: Path,
) -> None:
    prompt_root = tmp_path / "prompts"
    shutil.copytree("prompts", prompt_root)
    (prompt_root / "conversation/base.md").write_text("x" * 32_769, encoding="utf-8")
    builder = PersonaBuilder.from_directory(prompt_root)

    with pytest.raises(ValueError, match="system prompt"):
        builder.build(
            PersonaProjection(
                role="guest",
                context="general",
                tone="neutral",
                depth="brief",
                learning_level="none",
            ),
            language="en",
        )


def test_family_examples_exist_only_as_synthetic_configuration() -> None:
    fixture = json.loads(
        Path("fixtures/synthetic/personas/family-role-config.json").read_text(encoding="utf-8")
    )

    assert {item["example_label"] for item in fixture["examples"]} == {
        "synthetic security architect",
        "synthetic homemaker",
        "synthetic K2 learner",
        "synthetic N1 learner",
    }
    source = (
        Path("apps/core/src/tuntun_core/services/persona_builder.py")
        .read_text(encoding="utf-8")
        .casefold()
    )
    assert "security architect" not in source
    assert "homemaker" not in source


def test_prompt_files_are_the_executable_prompt_not_dead_documentation(tmp_path: Path) -> None:
    builder = PersonaBuilder.from_directory(Path("prompts"))
    prompt = builder.build(
        PersonaProjection(
            role="guest",
            context="general",
            tone="neutral",
            depth="brief",
            learning_level="none",
        ),
        language="en",
    )

    assert Path("prompts/conversation/base.md").read_text(encoding="utf-8").strip() in prompt
    assert builder.prompt_bundle_sha256 in prompt
    changed = tmp_path / "prompts"
    shutil.copytree("prompts", changed)
    (changed / "conversation/base.md").write_text("different reviewed base", encoding="utf-8")
    assert (
        PersonaBuilder.from_directory(changed).prompt_bundle_sha256 != builder.prompt_bundle_sha256
    )


def test_canonical_persona_prompt_is_accepted_by_redactor() -> None:
    prompt = PersonaBuilder.from_directory(Path("prompts")).build(
        PersonaProjection(
            role="guest",
            context="general",
            tone="neutral",
            depth="brief",
            learning_level="none",
        ),
        language="en",
    )

    draft = Redactor(root_key=b"k" * 32, key_id="route-hmac-v1").sanitize(
        purpose="cloud_reasoning",
        session_label="session-1",
        system_text=prompt,
        user_text="hello",
        memory_texts=(),
    )

    assert draft.system_text == prompt


@pytest.mark.parametrize(
    "mutation",
    (
        "duplicate",
        "alias",
        "tag",
        "extra",
        "oversize",
        "base_symlink",
    ),
)
def test_prompt_controls_are_exact_bounded_and_nofollow(tmp_path: Path, mutation: str) -> None:
    root = tmp_path / "prompts"
    shutil.copytree("prompts", root)
    rules = root / "conversation/family-role-rules.yaml"
    versions = root / "versions.yaml"
    if mutation == "duplicate":
        versions.write_text(versions.read_text(encoding="utf-8") + "\nbase: 1\n", encoding="utf-8")
    elif mutation == "alias":
        versions.write_text(
            "base: &v 1\nroles: *v\npersona_projection: 1\nlanguage: 1\n", encoding="utf-8"
        )
    elif mutation == "tag":
        versions.write_text(
            "base: !!int 1\nroles: 1\npersona_projection: 1\nlanguage: 1\n", encoding="utf-8"
        )
    elif mutation == "extra":
        rules.write_text(
            rules.read_text(encoding="utf-8") + "\ncaller_override: enabled\n", encoding="utf-8"
        )
    elif mutation == "oversize":
        rules.write_bytes(b"x" * 65_537)
    else:
        base = root / "conversation/base.md"
        target = root / "base.actual"
        base.replace(target)
        base.symlink_to(target)

    with pytest.raises((PermissionError, ValueError)):
        PersonaBuilder.from_directory(root)


@pytest.mark.parametrize("symlink_kind", ("root", "parent"))
def test_read_prompt_text_rejects_symlinked_root_or_parent(
    tmp_path: Path,
    symlink_kind: str,
) -> None:
    real_root = tmp_path / "real-prompts"
    (real_root / "conversation").mkdir(parents=True)
    (real_root / "conversation/base.md").write_text("safe prompt", encoding="utf-8")

    if symlink_kind == "root":
        requested_root = tmp_path / "prompt-root-link"
        requested_root.symlink_to(real_root, target_is_directory=True)
        requested = requested_root / "conversation/base.md"
    else:
        requested_root = tmp_path / "prompts"
        requested_root.mkdir()
        (requested_root / "conversation").symlink_to(
            real_root / "conversation",
            target_is_directory=True,
        )
        requested = requested_root / "conversation/base.md"

    with pytest.raises(PermissionError, match="unsafe prompt control file"):
        _read_prompt_text(requested)


def test_read_prompt_text_rejects_parent_replacement_during_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prompt_root = tmp_path / "prompts"
    conversation = prompt_root / "conversation"
    conversation.mkdir(parents=True)
    requested = conversation / "base.md"
    requested.write_text("safe prompt", encoding="utf-8")
    replacement_root = tmp_path / "replacement"
    (replacement_root / "conversation").mkdir(parents=True)
    (replacement_root / "conversation/base.md").write_text("safe prompt", encoding="utf-8")
    replaced = False
    real_read = persona_builder_module.os.read

    def replace_parent_after_read(fd: int, byte_count: int) -> bytes:
        nonlocal replaced
        chunk = real_read(fd, byte_count)
        if chunk and not replaced:
            conversation.rename(prompt_root / "conversation.old")
            conversation.symlink_to(
                replacement_root / "conversation",
                target_is_directory=True,
            )
            replaced = True
        return chunk

    monkeypatch.setattr(persona_builder_module.os, "read", replace_parent_after_read)

    with pytest.raises(PermissionError, match="unsafe prompt control file"):
        _read_prompt_text(requested)

    assert replaced is True
