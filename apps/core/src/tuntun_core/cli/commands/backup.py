from __future__ import annotations

from collections.abc import Callable
from typing import Any

import typer

backup_app = typer.Typer(no_args_is_help=True, help="Manage encrypted backup ceremonies.")


@backup_app.command("create")
def create() -> None:
    """Reserve the production backup-create verb without reading local secrets."""
    typer.echo("backup-create requires owner-console service wiring", err=True)
    raise typer.Exit(code=2)


@backup_app.command("verify")
def verify() -> None:
    """Reserve the production backup-verify verb without reading local secrets."""
    typer.echo("backup-verify requires owner-console service wiring", err=True)
    raise typer.Exit(code=2)


@backup_app.command("recovery-key-create")
def recovery_key_create() -> None:
    """Reserve the one-time recovery-key ceremony verb."""
    typer.echo("backup recovery-key creation requires owner-console service wiring", err=True)
    raise typer.Exit(code=2)


def register(subparsers: Any, services: Any) -> None:
    create_parser = subparsers.add_parser("backup-create")
    verify_parser = subparsers.add_parser("backup-verify")
    recovery_parser = subparsers.add_parser("backup-recovery-key-create")
    create_parser.set_defaults(run=_runner(services, "create"))
    verify_parser.set_defaults(run=_runner(services, "verify"))
    recovery_parser.set_defaults(run=_runner(services, "create_recovery_recipient"))


def _runner(services: Any, name: str) -> Callable[[Any], object]:
    def run(args: Any) -> object:
        backups = services.backups
        method = getattr(backups, name)
        if name == "create_recovery_recipient":
            return method(args.request, args.auth, args.presence_receipt)
        return method(args.request, args.auth)

    return run


__all__ = ["backup_app", "register"]
