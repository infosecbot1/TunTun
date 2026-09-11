from __future__ import annotations

import hashlib
import importlib.metadata
import json
from pathlib import Path
from typing import Annotated

import typer

from tuntun_edge.reachy.probe import probe_local_runtime_compatibility

APP_ROOT_PARENT = Path("/var/lib/reachy-mini-app-assistant/apps/com.tuntun.edge/releases")


def verify_install(app_root: Path, compatibility: Path, artifact_sha256: str) -> None:
    if not app_root.is_absolute() or app_root.parent != APP_ROOT_PARENT:
        raise RuntimeError("unsafe install root")
    if compatibility != app_root / "compatibility.json":
        raise RuntimeError("compatibility must be under app root")
    if len(artifact_sha256) != 64 or any(ch not in "0123456789abcdef" for ch in artifact_sha256):
        raise RuntimeError("artifact digest invalid")
    if not app_root.name.endswith("-" + artifact_sha256):
        raise RuntimeError("artifact digest mismatch")
    value = json.loads(compatibility.read_text())
    observed = probe_local_runtime_compatibility(timeout_seconds=5, network=False)
    expected = {
        "schema_version": "tuntun.reachy-compatibility.v1",
        "sdk": observed.sdk,
        "daemon": observed.daemon,
        "python_executable": observed.python_executable,
        "python_version": observed.python_version,
        "python_abi": observed.python_abi,
        "selected_wheel_tag": observed.selected_wheel_tag,
        "target_tag_set_sha256": observed.target_tag_set_sha256,
        "runtime_inventory_sha256": observed.runtime_inventory_sha256,
        "uv_lock_sha256": hashlib.sha256((app_root / "locks" / "uv.lock").read_bytes()).hexdigest(),
        "wheelhouse_manifest_sha256": hashlib.sha256(
            (app_root / "wheelhouse" / "manifest.json").read_bytes()
        ).hexdigest(),
        "exact_match": True,
    }
    if value != expected:
        raise RuntimeError("Reachy runtime compatibility mismatch")
    if importlib.metadata.version("tuntun-edge") != "0.1.0b1":
        raise RuntimeError("Reachy release version mismatch")


def command(
    app_root: Annotated[Path, typer.Option("--app-root")],
    compatibility: Annotated[Path, typer.Option("--compatibility")],
    artifact_sha256: Annotated[str, typer.Option("--artifact-sha256")],
) -> None:
    try:
        verify_install(app_root, compatibility, artifact_sha256)
    except (OSError, RuntimeError, ValueError):
        typer.echo("reachy-verify-install-rejected", err=True)
        raise typer.Exit(code=70) from None
