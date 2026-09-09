from __future__ import annotations

from pathlib import Path
from typing import Any

from hatchling.builders.hooks.plugin.interface import BuildHookInterface

CANONICAL_RESOURCE_FILES: tuple[tuple[str, str], ...] = (
    (
        "config/providers/default.yaml",
        "tuntun_core/resources/live-cloud-poc/provider-defaults.yaml",
    ),
    (
        "config/providers/prices/openai-2026-08-27.yaml",
        "tuntun_core/resources/live-cloud-poc/prices/openai-2026-08-27.yaml",
    ),
    (
        "config/providers/fx/bootstrap-safety-factor-2026-08-27.yaml",
        "tuntun_core/resources/live-cloud-poc/fx/bootstrap-safety-factor-2026-08-27.yaml",
    ),
    (
        "prompts/conversation/base.md",
        "tuntun_core/resources/live-cloud-poc/prompts/conversation/base.md",
    ),
    (
        "prompts/conversation/family-role-rules.yaml",
        "tuntun_core/resources/live-cloud-poc/prompts/conversation/family-role-rules.yaml",
    ),
    ("prompts/versions.yaml", "tuntun_core/resources/live-cloud-poc/prompts/versions.yaml"),
    ("models/manifest.yaml", "tuntun_core/resources/live-cloud-poc/model-manifest.yaml"),
    (
        "assets/offline-prompts/manifest.json",
        "tuntun_core/resources/live-cloud-poc/offline-prompts/manifest.json",
    ),
    (
        "assets/offline-prompts/confirm.wav",
        "tuntun_core/resources/live-cloud-poc/offline-prompts/confirm.wav",
    ),
    (
        "assets/offline-prompts/unavailable.wav",
        "tuntun_core/resources/live-cloud-poc/offline-prompts/unavailable.wav",
    ),
    (
        "assets/offline-prompts/timer_due.wav",
        "tuntun_core/resources/live-cloud-poc/offline-prompts/timer_due.wav",
    ),
)


class CustomBuildHook(BuildHookInterface):
    def initialize(self, version: str, build_data: dict[str, Any]) -> None:
        del version
        if self.target_name not in {"sdist", "wheel"}:
            return
        source_root = _source_root(Path(self.root).resolve())
        force_include = build_data.get("force_include")
        if not isinstance(force_include, dict):
            raise TypeError("hatch force_include build data missing")
        for source_relative, wheel_path in CANONICAL_RESOURCE_FILES:
            source = source_root / source_relative
            if not source.is_file():
                raise FileNotFoundError(f"live cloud resource missing: {source_relative}")
            target = source_relative if self.target_name == "sdist" else wheel_path
            force_include[str(source)] = target


def _source_root(project_root: Path) -> Path:
    for candidate in (project_root.parent.parent, project_root):
        if all((candidate / source).is_file() for source, _target in CANONICAL_RESOURCE_FILES):
            return candidate
    raise FileNotFoundError("live cloud canonical resource root missing")
