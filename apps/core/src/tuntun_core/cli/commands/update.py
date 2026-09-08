from __future__ import annotations

from pathlib import Path
from typing import Annotated
from uuid import UUID

import typer
from tuntun_core.deploy.lifecycle import (
    PHASE1_VERSION,
    InstallationError,
    Installer,
    ProductionLifecycleOps,
    RecoveryCoordinator,
    ReleaseLayout,
    RepairCoordinator,
    UpgradeCoordinator,
    owner_home,
)

update_app = typer.Typer(no_args_is_help=True, help="Apply or recover installed Core updates.")


@update_app.command("apply")
def apply_update(
    candidate: Annotated[Path, typer.Option("--candidate", help="Signed candidate bundle path.")],
) -> None:
    """Apply a signed installed-runtime update through the lifecycle journal."""
    layout, ops = _production_lifecycle()
    try:
        version = UpgradeCoordinator(layout, ops).apply(candidate, PHASE1_VERSION)
    except InstallationError as error:
        _fail_closed(error)
    typer.echo(version)


@update_app.command("repair")
def repair_update(
    candidate: Annotated[Path, typer.Option("--candidate", help="Signed repair bundle path.")],
) -> None:
    """Repair the installed runtime through the same rollback-safe lifecycle."""
    layout, ops = _production_lifecycle()
    try:
        version = RepairCoordinator(layout, ops).apply(candidate, PHASE1_VERSION)
    except InstallationError as error:
        _fail_closed(error)
    typer.echo(version)


@update_app.command("resume-recovery")
def resume_recovery(
    record_id: Annotated[str, typer.Option("--record-id", help="Opaque lifecycle record ID.")],
) -> None:
    """Resume a durable lifecycle recovery record."""
    layout, ops = _production_lifecycle()
    try:
        RecoveryCoordinator(layout, ops).resume(UUID(record_id))
    except (InstallationError, ValueError) as error:
        _fail_closed(error)


@update_app.command("uninstall")
def uninstall(
    preserve_state: Annotated[
        bool,
        typer.Option(
            "--preserve-state",
            help="Preserve data, models, backups, and Keychain items.",
        ),
    ] = False,
) -> None:
    """Remove launchd/runtime files while preserving data, models, and backups."""
    if not preserve_state:
        raise typer.BadParameter("--preserve-state is required")
    layout, ops = _production_lifecycle()
    try:
        data, models, backups = Installer(layout, ops).uninstall_preserving_state()
    except InstallationError as error:
        _fail_closed(error)
    typer.echo(f"preserved data={data} models={models} backups={backups}")


def _production_lifecycle() -> tuple[ReleaseLayout, ProductionLifecycleOps]:
    layout = ReleaseLayout.for_home(owner_home())
    return layout, ProductionLifecycleOps(layout)


def _fail_closed(error: BaseException) -> None:
    typer.echo(str(error), err=True)
    raise typer.Exit(code=70)
