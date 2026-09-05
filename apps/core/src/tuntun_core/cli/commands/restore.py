from __future__ import annotations

from collections.abc import Callable
from typing import Any

import typer

restore_app = typer.Typer(no_args_is_help=True, help="Restore encrypted managed backups.")


@restore_app.command("backup")
def backup_restore() -> None:
    """Reserve the production backup-restore verb without reading local secrets."""
    typer.echo("backup-restore requires owner-console service wiring", err=True)
    raise typer.Exit(code=2)


def register(subparsers: Any, services: Any) -> None:
    parser = subparsers.add_parser("backup-restore")
    parser.set_defaults(run=_runner(services))


def _runner(services: Any) -> Callable[[Any], object]:
    def run(args: Any) -> object:
        return services.backups.restore(args.request, args.auth)

    return run


__all__ = ["register", "restore_app"]
