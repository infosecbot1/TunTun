from __future__ import annotations

import hashlib
import os
import re
import stat
from dataclasses import dataclass
from datetime import datetime
from importlib.resources import as_file
from importlib.resources import files as resource_files
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from platformdirs import user_cache_path
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.adapters.local_audio.player import FixedPromptManifest
from tuntun_core.config.secure_paths import ensure_private_directory
from tuntun_core.services.budget.catalog import PriceCatalog
from tuntun_core.services.models.registry import ModelRegistry
from tuntun_core.services.persona_builder import PersonaBuilder
from tuntun_core.services.providers.defaults import (
    ProviderDefaultsDocumentV1,
    load_provider_defaults,
)
from tuntun_core.services.search.reasoning_controls import search_reasoning_prompt_sha256

ResourceName = Literal[
    "provider-defaults",
    "openai-price-catalog",
    "sgd-fx",
    "prompt-base",
    "prompt-family-rules",
    "prompt-versions",
    "model-manifest",
    "offline-prompt-manifest",
    "offline-prompt-confirm",
    "offline-prompt-unavailable",
    "offline-prompt-timer-due",
]

_DIGEST = re.compile(r"^[0-9a-f]{64}$")
_RESOURCE_ROOT = "resources/live-cloud-poc"
_MAX_RESOURCE_BYTES = 1_048_576
_REQUIRED_OPENAI_PRICE_IDENTITIES = (
    ("openai", "gpt-5.6-sol", "llm"),
    ("openai", "gpt-transcribe", "stt"),
    ("openai", "tts-1", "tts"),
)
_REQUIRED_OFFLINE_PROMPT_IDS = ("confirm", "unavailable", "timer_due")
_PACKAGED_RESOURCE_RELATIVES = (
    "provider-defaults.yaml",
    "prices/openai-2026-08-27.yaml",
    "fx/bootstrap-safety-factor-2026-08-27.yaml",
    "prompts/conversation/base.md",
    "prompts/conversation/family-role-rules.yaml",
    "prompts/versions.yaml",
    "model-manifest.yaml",
    "offline-prompts/manifest.json",
    "offline-prompts/confirm.wav",
    "offline-prompts/unavailable.wav",
    "offline-prompts/timer_due.wav",
)


@dataclass(frozen=True, slots=True)
class ResourceCommitment:
    name: ResourceName
    logical_path: str
    size: int
    sha256: str

    def __post_init__(self) -> None:
        if (
            not isinstance(self.name, str)
            or not isinstance(self.logical_path, str)
            or self.logical_path.startswith("/")
            or "/../" in f"/{self.logical_path}/"
            or type(self.size) is not int
            or self.size < 1
            or _DIGEST.fullmatch(self.sha256) is None
        ):
            raise ValueError("live cloud resource commitment invalid")


@dataclass(frozen=True, slots=True)
class LiveCloudPocResourcePaths:
    provider_defaults: Path
    openai_price_catalog: Path
    sgd_fx: Path
    prompts: Path
    model_manifest: Path
    offline_prompts: Path

    def __post_init__(self) -> None:
        if not all(
            isinstance(path, Path)
            for path in (
                self.provider_defaults,
                self.openai_price_catalog,
                self.sgd_fx,
                self.prompts,
                self.model_manifest,
                self.offline_prompts,
            )
        ):
            raise TypeError("live cloud resource paths must be exact Path values")


@dataclass(frozen=True, slots=True)
class LiveCloudPocResourceBundle:
    provider_defaults_path: Path
    provider_defaults: ProviderDefaultsDocumentV1
    price_catalog: PriceCatalog
    persona_builder: PersonaBuilder
    model_registry: ModelRegistry
    offline_prompt_manifest_path: Path
    offline_prompt_manifest: FixedPromptManifest
    commitments: tuple[ResourceCommitment, ...]
    bundle_sha256: str
    prompt_bundle_sha256: str
    search_reasoning_prompt_sha256: str
    model_manifest_sha256: str
    validity_expires_at: datetime

    def __post_init__(self) -> None:
        logical_paths = tuple(item.logical_path for item in self.commitments)
        names = tuple(item.name for item in self.commitments)
        if (
            logical_paths != tuple(sorted(logical_paths))
            or len(set(logical_paths)) != len(logical_paths)
            or len(set(names)) != len(names)
            or _DIGEST.fullmatch(self.bundle_sha256) is None
            or _DIGEST.fullmatch(self.prompt_bundle_sha256) is None
            or _DIGEST.fullmatch(self.model_manifest_sha256) is None
            or self.bundle_sha256 != _bundle_sha256(self.commitments)
            or self.model_manifest_sha256 != self.resource_sha256("model-manifest")
            or type(self.search_reasoning_prompt_sha256) is not str
            or _DIGEST.fullmatch(self.search_reasoning_prompt_sha256) is None
            or self.search_reasoning_prompt_sha256 != search_reasoning_prompt_sha256()
            or not isinstance(self.provider_defaults_path, Path)
            or not isinstance(self.offline_prompt_manifest_path, Path)
            or type(self.offline_prompt_manifest) is not FixedPromptManifest
            or self.offline_prompt_manifest.ids != _REQUIRED_OFFLINE_PROMPT_IDS
            or type(self.validity_expires_at) is not datetime
            or self.validity_expires_at.tzinfo is None
            or self.validity_expires_at.utcoffset() is None
        ):
            raise ValueError("live cloud resource bundle invalid")

    def resource_sha256(self, name: ResourceName) -> str:
        for item in self.commitments:
            if item.name == name:
                return item.sha256
        raise LookupError("live cloud resource commitment missing")

    def require_current(self, now: datetime) -> None:
        if type(now) is not datetime or now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("live cloud resource currentness timestamp invalid")
        if self.offline_prompt_manifest.ids != _REQUIRED_OFFLINE_PROMPT_IDS:
            raise PermissionError("live_cloud_resource_bundle_not_current:offline-prompts")
        defaults = self.provider_defaults.providers.openai
        if (
            defaults.sdk_retries != 0
            or defaults.telemetry_enabled is not False
            or defaults.dedicated_project_required is not True
            or defaults.provider_hard_limit.runtime_admin_key_forbidden is not True
        ):
            raise PermissionError("live_cloud_resource_bundle_not_current:provider-defaults")
        for provider, model, category in _REQUIRED_OPENAI_PRICE_IDENTITIES:
            try:
                self.price_catalog.current_prices(provider, model, category, now)
            except PermissionError as error:
                raise PermissionError("live_cloud_resource_bundle_not_current:openai") from error
        try:
            self.price_catalog.current_fx(now)
        except PermissionError as error:
            raise PermissionError("live_cloud_resource_bundle_not_current:fx") from error
        for entry in self.model_registry.models:
            try:
                reviewed_at = datetime.fromisoformat(entry.review_date).date()
            except ValueError as error:
                raise PermissionError("live_cloud_resource_bundle_not_current:models") from error
            if reviewed_at > now.date():
                raise PermissionError("live_cloud_resource_bundle_not_current:models")


def repository_live_cloud_resource_paths(repository_root: Path) -> LiveCloudPocResourcePaths:
    root = Path(repository_root)
    return LiveCloudPocResourcePaths(
        provider_defaults=root / "config/providers/default.yaml",
        openai_price_catalog=root / "config/providers/prices/openai-2026-08-27.yaml",
        sgd_fx=root / "config/providers/fx/bootstrap-safety-factor-2026-08-27.yaml",
        prompts=root / "prompts",
        model_manifest=root / "models/manifest.yaml",
        offline_prompts=root / "assets/offline-prompts",
    )


def load_live_cloud_poc_resource_bundle_from_paths(
    paths: LiveCloudPocResourcePaths,
    *,
    model_root: Path = Path("var/models"),
) -> LiveCloudPocResourceBundle:
    return _load_live_cloud_poc_resource_bundle_from_paths(
        paths,
        model_root=model_root,
        fixed_prompt_resource_lifetime=None,
    )


def _load_live_cloud_poc_resource_bundle_from_paths(
    paths: LiveCloudPocResourcePaths,
    *,
    model_root: Path,
    fixed_prompt_resource_lifetime: object | None,
) -> LiveCloudPocResourceBundle:
    if type(paths) is not LiveCloudPocResourcePaths or not isinstance(model_root, Path):
        raise TypeError("live cloud resource bundle paths required")
    commitments = _commitments(paths)
    provider_defaults = _load_provider_defaults(paths.provider_defaults)
    price_catalog = _load_price_catalog(paths.openai_price_catalog, paths.sgd_fx)
    persona_builder = _load_persona_builder(paths.prompts)
    model_registry = _load_model_registry(paths.model_manifest, model_root)
    offline_prompt_manifest_path = paths.offline_prompts / "manifest.json"
    offline_prompt_manifest = _load_fixed_prompt_manifest(offline_prompt_manifest_path)
    if fixed_prompt_resource_lifetime is not None:
        offline_prompt_manifest = offline_prompt_manifest.with_resource_lifetime(
            fixed_prompt_resource_lifetime
        )
    return LiveCloudPocResourceBundle(
        provider_defaults_path=paths.provider_defaults.resolve(strict=True),
        provider_defaults=provider_defaults,
        price_catalog=price_catalog,
        persona_builder=persona_builder,
        model_registry=model_registry,
        offline_prompt_manifest_path=offline_prompt_manifest_path.resolve(strict=True),
        offline_prompt_manifest=offline_prompt_manifest,
        commitments=commitments,
        bundle_sha256=_bundle_sha256(commitments),
        prompt_bundle_sha256=persona_builder.prompt_bundle_sha256,
        search_reasoning_prompt_sha256=search_reasoning_prompt_sha256(),
        model_manifest_sha256=_sha256(paths.model_manifest),
        validity_expires_at=_validity_expires_at(price_catalog),
    )


def load_packaged_live_cloud_poc_resource_bundle(
    *,
    model_root: Path = Path("var/models"),
) -> LiveCloudPocResourceBundle:
    materialized = _materialize_packaged_resource_paths()
    try:
        return _load_live_cloud_poc_resource_bundle_from_paths(
            materialized.paths,
            model_root=model_root,
            fixed_prompt_resource_lifetime=materialized.lifetime,
        )
    except BaseException:
        materialized.lifetime.cleanup()
        raise


def _commitments(paths: LiveCloudPocResourcePaths) -> tuple[ResourceCommitment, ...]:
    entries: tuple[tuple[ResourceName, str, Path], ...] = (
        ("provider-defaults", "provider-defaults.yaml", paths.provider_defaults),
        ("openai-price-catalog", "prices/openai-2026-08-27.yaml", paths.openai_price_catalog),
        ("sgd-fx", "fx/bootstrap-safety-factor-2026-08-27.yaml", paths.sgd_fx),
        ("prompt-base", "prompts/conversation/base.md", paths.prompts / "conversation/base.md"),
        (
            "prompt-family-rules",
            "prompts/conversation/family-role-rules.yaml",
            paths.prompts / "conversation/family-role-rules.yaml",
        ),
        ("prompt-versions", "prompts/versions.yaml", paths.prompts / "versions.yaml"),
        ("model-manifest", "model-manifest.yaml", paths.model_manifest),
        (
            "offline-prompt-manifest",
            "offline-prompts/manifest.json",
            paths.offline_prompts / "manifest.json",
        ),
        (
            "offline-prompt-confirm",
            "offline-prompts/confirm.wav",
            paths.offline_prompts / "confirm.wav",
        ),
        (
            "offline-prompt-unavailable",
            "offline-prompts/unavailable.wav",
            paths.offline_prompts / "unavailable.wav",
        ),
        (
            "offline-prompt-timer-due",
            "offline-prompts/timer_due.wav",
            paths.offline_prompts / "timer_due.wav",
        ),
    )
    commitments = tuple(
        _resource_commitment(name, logical_path, path) for name, logical_path, path in entries
    )
    return tuple(sorted(commitments, key=lambda item: item.logical_path))


def _load_provider_defaults(path: Path) -> ProviderDefaultsDocumentV1:
    return load_provider_defaults(path)


def _load_price_catalog(price_path: Path, fx_path: Path) -> PriceCatalog:
    return PriceCatalog.load(price_path, fx_path)


def _load_persona_builder(root: Path) -> PersonaBuilder:
    return PersonaBuilder.from_directory(root)


def _load_model_registry(manifest: Path, model_root: Path) -> ModelRegistry:
    return ModelRegistry.load(manifest, model_root=model_root)


def _load_fixed_prompt_manifest(manifest: Path) -> FixedPromptManifest:
    return FixedPromptManifest.load(manifest)


@dataclass(frozen=True, slots=True)
class _MaterializedPackagedResources:
    paths: LiveCloudPocResourcePaths
    lifetime: TemporaryDirectory[str]


def _materialize_packaged_resource_paths() -> _MaterializedPackagedResources:
    packaged_root = resource_files("tuntun_core").joinpath(_RESOURCE_ROOT)
    lifetime = TemporaryDirectory(
        prefix="tuntun-core-live-cloud-poc-",
        dir=_resource_materialization_parent(),
    )
    materialized_root = Path(lifetime.name) / _RESOURCE_ROOT
    try:
        for relative_path in _PACKAGED_RESOURCE_RELATIVES:
            resource = packaged_root.joinpath(relative_path)
            with as_file(resource) as extracted:
                payload = _read_resource_payload(extracted)
            _write_materialized_resource(materialized_root / relative_path, payload)
    except BaseException:
        lifetime.cleanup()
        raise
    return _MaterializedPackagedResources(
        paths=LiveCloudPocResourcePaths(
            provider_defaults=materialized_root / "provider-defaults.yaml",
            openai_price_catalog=materialized_root / "prices/openai-2026-08-27.yaml",
            sgd_fx=materialized_root / "fx/bootstrap-safety-factor-2026-08-27.yaml",
            prompts=materialized_root / "prompts",
            model_manifest=materialized_root / "model-manifest.yaml",
            offline_prompts=materialized_root / "offline-prompts",
        ),
        lifetime=lifetime,
    )


def _resource_materialization_parent() -> Path:
    root = Path(user_cache_path("Tuntun", appauthor=False)) / "resources" / "live-cloud-poc"
    return ensure_private_directory(root).path


def _resource_commitment(name: ResourceName, logical_path: str, path: Path) -> ResourceCommitment:
    payload = _read_resource_payload(path)
    return ResourceCommitment(
        name=name,
        logical_path=logical_path,
        size=len(payload),
        sha256=hashlib.sha256(payload).hexdigest(),
    )


def _sha256(path: Path) -> str:
    return hashlib.sha256(_read_resource_payload(path)).hexdigest()


def _read_resource_payload(path: Path) -> bytes:
    try:
        metadata = path.lstat()
    except OSError as error:
        raise ValueError("live cloud resource commitment invalid") from error
    if (
        stat.S_ISLNK(metadata.st_mode)
        or not stat.S_ISREG(metadata.st_mode)
        or not 1 <= metadata.st_size <= _MAX_RESOURCE_BYTES
    ):
        raise ValueError("live cloud resource commitment invalid")
    descriptor = _open_resource_descriptor(path)
    try:
        opened = os.fstat(descriptor)
        _verify_same_resource(metadata, opened)
        payload = _read_descriptor_exact(descriptor, opened.st_size)
        _verify_same_resource(opened, os.fstat(descriptor))
    finally:
        os.close(descriptor)
    return payload


def _verify_same_resource(expected: os.stat_result, actual: os.stat_result) -> None:
    if (
        stat.S_ISLNK(actual.st_mode)
        or not stat.S_ISREG(actual.st_mode)
        or (actual.st_dev, actual.st_ino, actual.st_size)
        != (expected.st_dev, expected.st_ino, expected.st_size)
        or not 1 <= actual.st_size <= _MAX_RESOURCE_BYTES
    ):
        raise ValueError("live cloud resource changed while reading")


def _open_resource_descriptor(path: Path) -> int:
    try:
        return os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError as error:
        raise ValueError("live cloud resource commitment invalid") from error


def _read_descriptor_exact(descriptor: int, size: int) -> bytes:
    remaining = size
    chunks: list[bytes] = []
    while remaining > 0:
        chunk = os.read(descriptor, min(65_536, remaining))
        if not chunk:
            raise ValueError("live cloud resource changed while reading")
        chunks.append(chunk)
        remaining -= len(chunk)
    if os.read(descriptor, 1):
        raise ValueError("live cloud resource changed while reading")
    return b"".join(chunks)


def _write_materialized_resource(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        view = memoryview(payload)
        while view:
            written = os.write(descriptor, view)
            if written < 1:
                raise OSError("live cloud materialized resource write failed")
            view = view[written:]
    finally:
        os.close(descriptor)


def _bundle_sha256(commitments: tuple[ResourceCommitment, ...]) -> str:
    payload = {
        "schema_version": "tuntun.live-cloud-poc-resource-bundle.v1",
        "resources": [
            {
                "name": item.name,
                "logical_path": item.logical_path,
                "size": item.size,
                "sha256": item.sha256,
            }
            for item in commitments
        ],
    }
    return hashlib.sha256(canonical_mapping_bytes(payload)).hexdigest()


def _validity_expires_at(catalog: PriceCatalog) -> datetime:
    expiries = tuple(row.expires_at for row in catalog.prices)
    if catalog.fx is not None:
        expiries = (*expiries, catalog.fx.expires_at)
    if not expiries:
        raise ValueError("live cloud resource bundle invalid")
    return min(expiries)


__all__ = [
    "LiveCloudPocResourceBundle",
    "LiveCloudPocResourcePaths",
    "ResourceCommitment",
    "load_live_cloud_poc_resource_bundle_from_paths",
    "load_packaged_live_cloud_poc_resource_bundle",
    "repository_live_cloud_resource_paths",
]
