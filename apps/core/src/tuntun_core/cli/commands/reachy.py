from __future__ import annotations

import hashlib
from collections.abc import Callable
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer
from tuntun_core.adapters.reachy.deploy_a05 import ReachyA05BundleDescriptor
from tuntun_core.services.reachy.operator import (
    ReachyOperatorReader,
    ReachyOperatorStateUnavailable,
)

reachy_app = typer.Typer(
    no_args_is_help=True,
    help="Inspect the accepted local Reachy operator projection.",
)
_OPERATIONAL_ERROR_MESSAGE = "Reachy qualified state unavailable"
_PHYSICAL_SUPERVISION_REQUIRED = "reachy-a05-physical-supervision-required"


class CompatibilityField(StrEnum):
    SDK = "sdk"
    DAEMON = "daemon"
    PYTHON_VERSION = "python-version"
    PYTHON_ABI = "python-abi"
    WHEEL_PLATFORM = "wheel-platform"
    SELECTED_WHEEL_TAG = "selected-wheel-tag"
    PYTHON_EXECUTABLE = "python-executable"


def _emit_value(operation: Callable[[], str]) -> None:
    try:
        typer.echo(operation())
    except ReachyOperatorStateUnavailable:
        typer.echo(_OPERATIONAL_ERROR_MESSAGE, err=True)
        raise typer.Exit(code=70) from None


@reachy_app.command("compatibility")
def compatibility(
    field: Annotated[
        CompatibilityField,
        typer.Option(
            "--field",
            case_sensitive=True,
            help="Closed Reachy compatibility field to print.",
        ),
    ],
) -> None:
    """Print one accepted Reachy compatibility value."""
    reader = ReachyOperatorReader.from_fixed_owner_file()
    _emit_value(lambda: reader.compatibility_field(field.value))


@reachy_app.command("commissioned-ssh-target")
def commissioned_ssh_target(
    numeric: Annotated[
        bool,
        typer.Option("--numeric", help="Require a numeric RFC1918 Reachy address."),
    ] = False,
    plain: Annotated[
        bool,
        typer.Option("--plain", help="Emit only the ssh target and trailing newline."),
    ] = False,
) -> None:
    """Print the accepted numeric Reachy SSH target."""
    if not numeric or not plain:
        raise typer.BadParameter("--numeric and --plain are required")
    reader = ReachyOperatorReader.from_fixed_owner_file()
    _emit_value(reader.commissioned_numeric_ssh_target)


@reachy_app.command("deploy-a05")
def deploy_a05(
    bundle: Annotated[
        Path,
        typer.Option("--bundle", help="Reachy A0.5 bundle archive produced offline."),
    ],
    dry_run: Annotated[
        bool,
        typer.Option(
            "--dry-run", help="Inspect the bundle descriptor without SSH or hardware I/O."
        ),
    ] = False,
) -> None:
    """Inspect or physically deploy the disposable A0.5 bundle."""
    if not dry_run:
        _physical_supervision_required()
    descriptor = _load_bundle_descriptor(bundle)
    typer.echo(f"bundle_sha256={descriptor.bundle_sha256}")
    typer.echo("physical_deploy=not_run")


@reachy_app.command("remove-a05")
def remove_a05(
    bundle_sha256: Annotated[
        str,
        typer.Option("--bundle-sha256", help="Exact active bundle digest to remove."),
    ],
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Validate the digest without SSH or hardware I/O."),
    ] = False,
) -> None:
    """Prepare the safe removal command for the disposable A0.5 generation."""
    if not dry_run:
        _physical_supervision_required()
    if not _is_sha256(bundle_sha256):
        typer.echo("reachy-a05-bundle-rejected", err=True)
        raise typer.Exit(code=70)
    typer.echo(f"bundle_sha256={bundle_sha256}")
    typer.echo("physical_removal=not_run")


@reachy_app.command("decommission-a05")
def decommission_a05(
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Print the non-effectful decommission gate status."),
    ] = False,
) -> None:
    """Report the A0.5 decommission gate without weakening SSH settings."""
    if not dry_run:
        _physical_supervision_required()
    typer.echo("physical_decommission=not_run")


def _load_bundle_descriptor(bundle: Path) -> ReachyA05BundleDescriptor:
    try:
        bundle_bytes = bundle.read_bytes()
        raw = Path(str(bundle) + ".json").read_bytes()
        descriptor = ReachyA05BundleDescriptor.model_validate_json(raw, strict=True)
        if hashlib.sha256(bundle_bytes).hexdigest() != descriptor.bundle_sha256:
            raise ValueError("bundle digest mismatch")
        return descriptor
    except Exception:
        typer.echo("reachy-a05-bundle-rejected", err=True)
        raise typer.Exit(code=70) from None


def _physical_supervision_required() -> None:
    typer.echo(_PHYSICAL_SUPERVISION_REQUIRED, err=True)
    raise typer.Exit(code=70)


def _is_sha256(value: str) -> bool:
    return len(value) == 64 and all(character in "0123456789abcdef" for character in value)
