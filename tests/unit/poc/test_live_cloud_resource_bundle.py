from __future__ import annotations

import ast
import gc
import hashlib
import shutil
import tomllib
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

import pytest

ROOT = Path(__file__).resolve().parents[3]

EXPECTED_RESOURCE_SOURCES = {
    "config/providers/default.yaml": (
        "tuntun_core/resources/live-cloud-poc/provider-defaults.yaml"
    ),
    "config/providers/prices/openai-2026-08-27.yaml": (
        "tuntun_core/resources/live-cloud-poc/prices/openai-2026-08-27.yaml"
    ),
    "config/providers/fx/bootstrap-safety-factor-2026-08-27.yaml": (
        "tuntun_core/resources/live-cloud-poc/fx/bootstrap-safety-factor-2026-08-27.yaml"
    ),
    "prompts/conversation/base.md": (
        "tuntun_core/resources/live-cloud-poc/prompts/conversation/base.md"
    ),
    "prompts/conversation/family-role-rules.yaml": (
        "tuntun_core/resources/live-cloud-poc/prompts/conversation/family-role-rules.yaml"
    ),
    "prompts/versions.yaml": "tuntun_core/resources/live-cloud-poc/prompts/versions.yaml",
    "models/manifest.yaml": "tuntun_core/resources/live-cloud-poc/model-manifest.yaml",
    "assets/offline-prompts/manifest.json": (
        "tuntun_core/resources/live-cloud-poc/offline-prompts/manifest.json"
    ),
    "assets/offline-prompts/confirm.wav": (
        "tuntun_core/resources/live-cloud-poc/offline-prompts/confirm.wav"
    ),
    "assets/offline-prompts/unavailable.wav": (
        "tuntun_core/resources/live-cloud-poc/offline-prompts/unavailable.wav"
    ),
    "assets/offline-prompts/timer_due.wav": (
        "tuntun_core/resources/live-cloud-poc/offline-prompts/timer_due.wav"
    ),
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _hook_resource_mapping() -> dict[str, str]:
    hook = ast.parse((ROOT / "apps/core/hatch_build.py").read_text(encoding="utf-8"))
    for node in hook.body:
        if not isinstance(node, ast.AnnAssign) or not isinstance(node.target, ast.Name):
            continue
        if node.target.id == "CANONICAL_RESOURCE_FILES" and node.value is not None:
            return dict(ast.literal_eval(node.value))
    raise AssertionError("CANONICAL_RESOURCE_FILES missing")


def _copy_canonical_resource_tree(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    for source in EXPECTED_RESOURCE_SOURCES:
        target = root / source
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / source).read_bytes())
    return root


def test_repository_live_cloud_resource_bundle_uses_strict_loaders_and_commitments() -> None:
    from tuntun_core.resources.live_cloud_bundle import (
        load_live_cloud_poc_resource_bundle_from_paths,
        repository_live_cloud_resource_paths,
    )

    paths = repository_live_cloud_resource_paths(ROOT)
    bundle = load_live_cloud_poc_resource_bundle_from_paths(paths)

    assert bundle.provider_defaults_path == (ROOT / "config/providers/default.yaml").resolve()
    assert bundle.provider_defaults.providers.openai.telemetry_enabled is False
    assert bundle.provider_defaults.providers.openai.provider_hard_limit.runtime_admin_key_forbidden
    assert [row.model for row in bundle.price_catalog.prices] == [
        "gpt-5.6-sol",
        "gpt-transcribe",
        "tts-1",
    ]
    assert bundle.price_catalog.fx is not None
    assert bundle.price_catalog.fx.fx_version == "bootstrap-safety-factor-2026-08-27"
    assert [entry.model_id for entry in bundle.model_registry.models] == [
        "vosk-small-en-us-0.15",
        "vosk-small-hi-0.22",
    ]
    assert (
        bundle.offline_prompt_manifest_path
        == (ROOT / "assets/offline-prompts/manifest.json").resolve()
    )
    assert bundle.offline_prompt_manifest.ids == ("confirm", "unavailable", "timer_due")
    assert tuple(item.logical_path for item in bundle.commitments) == tuple(
        sorted(item.logical_path for item in bundle.commitments)
    )
    assert bundle.resource_sha256("provider-defaults") == _sha256(
        ROOT / "config/providers/default.yaml"
    )
    assert bundle.resource_sha256("openai-price-catalog") == _sha256(
        ROOT / "config/providers/prices/openai-2026-08-27.yaml"
    )
    assert bundle.resource_sha256("sgd-fx") == _sha256(
        ROOT / "config/providers/fx/bootstrap-safety-factor-2026-08-27.yaml"
    )
    assert bundle.resource_sha256("offline-prompt-manifest") == _sha256(
        ROOT / "assets/offline-prompts/manifest.json"
    )
    assert bundle.resource_sha256("offline-prompt-timer-due") == _sha256(
        ROOT / "assets/offline-prompts/timer_due.wav"
    )
    assert bundle.resource_sha256("offline-prompt-unavailable") == _sha256(
        ROOT / "assets/offline-prompts/unavailable.wav"
    )
    assert bundle.resource_sha256("offline-prompt-confirm") == _sha256(
        ROOT / "assets/offline-prompts/confirm.wav"
    )
    assert bundle.model_manifest_sha256 == _sha256(ROOT / "models/manifest.yaml")
    assert bundle.bundle_sha256 != "0" * 64


def test_bundle_has_separate_search_reasoning_prompt_provenance() -> None:
    from tuntun_core.resources.live_cloud_bundle import (
        load_live_cloud_poc_resource_bundle_from_paths,
        repository_live_cloud_resource_paths,
    )

    bundle = load_live_cloud_poc_resource_bundle_from_paths(
        repository_live_cloud_resource_paths(ROOT)
    )
    assert hasattr(bundle, "search_reasoning_prompt_sha256")
    from tuntun_core.services.search.reasoning_controls import (
        search_reasoning_prompt_sha256,
    )

    assert bundle.search_reasoning_prompt_sha256 == search_reasoning_prompt_sha256()
    assert bundle.prompt_bundle_sha256 == bundle.persona_builder.prompt_bundle_sha256


def test_packaged_live_cloud_resource_bundle_materializes_transient_resource_paths(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    from tuntun_core.resources import live_cloud_bundle

    package_root = tmp_path / "package" / "tuntun_core"
    for source, target in EXPECTED_RESOURCE_SOURCES.items():
        relative_target = Path(target.removeprefix("tuntun_core/"))
        packaged = package_root / relative_target
        packaged.parent.mkdir(parents=True, exist_ok=True)
        packaged.write_bytes((ROOT / source).read_bytes())

    class TransientResource:
        def __init__(self, relative: PurePosixPath | None = None) -> None:
            self.relative = relative if relative is not None else PurePosixPath()

        def joinpath(self, child: str) -> TransientResource:
            return TransientResource(self.relative / child)

    extracted_roots: list[Path] = []

    def fake_resource_files(package: str) -> TransientResource:
        assert package == "tuntun_core"
        return TransientResource()

    @contextmanager
    def transient_as_file(resource: TransientResource) -> Iterator[Path]:
        source = package_root / Path(*resource.relative.parts)
        extraction = tmp_path / f"extract-{len(extracted_roots)}"
        extracted_roots.append(extraction)
        if source.is_dir():
            shutil.copytree(source, extraction / source.name)
            materialized = extraction / source.name
        else:
            extraction.mkdir()
            materialized = extraction / source.name
            shutil.copy2(source, materialized)
        try:
            yield materialized
        finally:
            shutil.rmtree(extraction)

    monkeypatch.setattr(live_cloud_bundle, "resource_files", fake_resource_files)
    monkeypatch.setattr(live_cloud_bundle, "as_file", transient_as_file)
    materialization_parent = ROOT / ".pytest-live-cloud-resources" / tmp_path.name
    shutil.rmtree(materialization_parent, ignore_errors=True)
    materialization_parent.mkdir(mode=0o700, parents=True)
    monkeypatch.setattr(
        live_cloud_bundle,
        "_resource_materialization_parent",
        lambda: materialization_parent,
    )

    try:
        bundle = live_cloud_bundle.load_packaged_live_cloud_poc_resource_bundle()

        assert all(not path.exists() for path in extracted_roots)
        assert bundle.provider_defaults_path.is_file()
        assert bundle.offline_prompt_manifest_path.is_file()
        assert bundle.offline_prompt_manifest.require("timer_due").path.is_file()
        assert (
            bundle.search_reasoning_prompt_sha256
            == live_cloud_bundle.search_reasoning_prompt_sha256()
        )

        manifest = bundle.offline_prompt_manifest
        provider_defaults_path = bundle.provider_defaults_path
        del bundle
        gc.collect()

        assert provider_defaults_path.is_file()
        assert manifest.require("timer_due").path.is_file()
    finally:
        shutil.rmtree(materialization_parent.parent, ignore_errors=True)


def test_live_cloud_resource_bundle_rejects_symlinked_commitment_files(
    tmp_path: Path,
) -> None:
    from tuntun_core.resources.live_cloud_bundle import (
        load_live_cloud_poc_resource_bundle_from_paths,
        repository_live_cloud_resource_paths,
    )

    root = _copy_canonical_resource_tree(tmp_path)
    paths = repository_live_cloud_resource_paths(root)
    paths.provider_defaults.unlink()
    paths.provider_defaults.symlink_to(ROOT / "config/providers/default.yaml")

    with pytest.raises(ValueError, match="live cloud resource commitment invalid"):
        load_live_cloud_poc_resource_bundle_from_paths(paths)


def test_live_cloud_resource_bundle_rejects_swapped_commitment_files(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    from tuntun_core.resources import live_cloud_bundle

    root = _copy_canonical_resource_tree(tmp_path)
    paths = live_cloud_bundle.repository_live_cloud_resource_paths(root)
    target = paths.provider_defaults
    replacement = target.with_name("default-replacement.yaml")
    replacement.write_bytes((ROOT / "config/providers/default.yaml").read_bytes())
    real_open = live_cloud_bundle._open_resource_descriptor
    swapped = False

    def swapping_open(path: Path) -> int:
        nonlocal swapped
        if not swapped and path == target:
            swapped = True
            target.unlink()
            replacement.replace(target)
        return real_open(path)

    monkeypatch.setattr(live_cloud_bundle, "_open_resource_descriptor", swapping_open)

    with pytest.raises(ValueError, match="live cloud resource changed while reading"):
        live_cloud_bundle.load_live_cloud_poc_resource_bundle_from_paths(paths)


def test_live_cloud_resource_bundle_currentness_is_checked_at_admission_time() -> None:
    from tuntun_core.resources.live_cloud_bundle import (
        load_live_cloud_poc_resource_bundle_from_paths,
        repository_live_cloud_resource_paths,
    )

    bundle = load_live_cloud_poc_resource_bundle_from_paths(
        repository_live_cloud_resource_paths(ROOT)
    )

    bundle.require_current(datetime(2026, 9, 9, tzinfo=UTC))
    with pytest.raises(PermissionError, match="live_cloud_resource_bundle_not_current:fx"):
        bundle.require_current(datetime(2026, 9, 26, tzinfo=UTC))
    with pytest.raises(PermissionError, match="live_cloud_resource_bundle_not_current:openai"):
        bundle.require_current(datetime(2026, 11, 20, tzinfo=UTC))
    with pytest.raises(ValueError, match="live cloud resource currentness timestamp invalid"):
        bundle.require_current(datetime(2026, 9, 9))


@pytest.mark.parametrize("value", [None, "0" * 64, "malformed"])
def test_live_cloud_resource_bundle_rejects_invalid_search_reasoning_prompt_digest(
    value: object,
) -> None:
    from tuntun_core.resources.live_cloud_bundle import (
        load_live_cloud_poc_resource_bundle_from_paths,
        repository_live_cloud_resource_paths,
    )

    bundle = load_live_cloud_poc_resource_bundle_from_paths(
        repository_live_cloud_resource_paths(ROOT)
    )

    with pytest.raises(ValueError, match="live cloud resource bundle invalid"):
        replace(bundle, search_reasoning_prompt_sha256=value)  # type: ignore[arg-type]


def test_search_reasoning_control_change_only_updates_separate_digest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_core.resources import live_cloud_bundle
    from tuntun_core.services.search import reasoning_controls

    paths = live_cloud_bundle.repository_live_cloud_resource_paths(ROOT)
    before = live_cloud_bundle.load_live_cloud_poc_resource_bundle_from_paths(paths)

    monkeypatch.setattr(
        reasoning_controls,
        "_SEARCH_REASONING_SYSTEM_TEXT",
        reasoning_controls._SEARCH_REASONING_SYSTEM_TEXT + " Public control revision.",
    )
    after = live_cloud_bundle.load_live_cloud_poc_resource_bundle_from_paths(paths)

    assert after.search_reasoning_prompt_sha256 != before.search_reasoning_prompt_sha256
    assert after.prompt_bundle_sha256 == before.prompt_bundle_sha256
    assert after.bundle_sha256 == before.bundle_sha256
    assert after.model_manifest_sha256 == before.model_manifest_sha256
    assert after.commitments == before.commitments


def test_live_cloud_resource_bundle_routes_paths_through_existing_strict_loaders(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_core.resources import live_cloud_bundle

    paths = live_cloud_bundle.repository_live_cloud_resource_paths(ROOT)
    calls: list[tuple[str, Path | tuple[Path, Path]]] = []
    real_defaults = live_cloud_bundle._load_provider_defaults
    real_price_catalog_load = live_cloud_bundle._load_price_catalog
    real_persona_builder = live_cloud_bundle._load_persona_builder
    real_model_registry_load = live_cloud_bundle._load_model_registry
    real_fixed_prompt_manifest_load = live_cloud_bundle._load_fixed_prompt_manifest

    def load_defaults(path: Path) -> object:
        calls.append(("provider-defaults", path))
        return real_defaults(path)

    def load_prices(price_path: Path, fx_path: Path) -> object:
        calls.append(("price-catalog", (price_path, fx_path)))
        return real_price_catalog_load(price_path, fx_path)

    def load_models(manifest: Path, model_root: Path = Path("var/models")) -> object:
        calls.append(("model-manifest", manifest))
        return real_model_registry_load(manifest, model_root)

    def load_prompts(root: Path) -> object:
        calls.append(("prompt-bundle", root))
        return real_persona_builder(root)

    def load_fixed_prompts(manifest: Path) -> object:
        calls.append(("offline-prompt-manifest", manifest))
        return real_fixed_prompt_manifest_load(manifest)

    monkeypatch.setattr(live_cloud_bundle, "_load_provider_defaults", load_defaults)
    monkeypatch.setattr(live_cloud_bundle, "_load_price_catalog", load_prices)
    monkeypatch.setattr(live_cloud_bundle, "_load_persona_builder", load_prompts)
    monkeypatch.setattr(live_cloud_bundle, "_load_model_registry", load_models)
    monkeypatch.setattr(live_cloud_bundle, "_load_fixed_prompt_manifest", load_fixed_prompts)

    bundle = live_cloud_bundle.load_live_cloud_poc_resource_bundle_from_paths(paths)

    assert bundle.prompt_bundle_sha256
    assert calls == [
        ("provider-defaults", paths.provider_defaults),
        ("price-catalog", (paths.openai_price_catalog, paths.sgd_fx)),
        ("prompt-bundle", paths.prompts),
        ("model-manifest", paths.model_manifest),
        ("offline-prompt-manifest", paths.offline_prompts / "manifest.json"),
    ]


def test_core_wheel_force_includes_live_cloud_resources_from_canonical_repo_files() -> None:
    core_pyproject = tomllib.loads((ROOT / "apps/core/pyproject.toml").read_text(encoding="utf-8"))
    hatch_build = core_pyproject["tool"]["hatch"]["build"]
    force_include = hatch_build["targets"]["wheel"]["force-include"]

    assert hatch_build["hooks"]["custom"]["path"] == "hatch_build.py"
    assert _hook_resource_mapping() == EXPECTED_RESOURCE_SOURCES
    assert all(source not in force_include for source in EXPECTED_RESOURCE_SOURCES)
    for source in EXPECTED_RESOURCE_SOURCES:
        assert (ROOT / source).resolve(strict=True).is_file()
