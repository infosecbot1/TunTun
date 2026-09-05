from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Annotated, Any
from uuid import UUID

import typer

restore_app = typer.Typer(no_args_is_help=True, help="Restore encrypted managed backups.")
_HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$", flags=re.ASCII)


@restore_app.command("backup")
def backup_restore(
    backup_id: Annotated[UUID, typer.Option("--backup-id")],
    manifest_sha256: Annotated[str, typer.Option("--manifest-sha256")],
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
) -> None:
    """Restore a managed encrypted backup through the owner-console runtime."""
    payload = {
        "action": "backup.restore",
        "backup_id": str(backup_id),
        "manifest_sha256": _sha256(manifest_sha256),
    }
    if dry_run:
        typer.echo(json.dumps(payload, sort_keys=True, separators=(",", ":")))
        return
    typer.echo("owner-console-runtime-unavailable", err=True)
    raise typer.Exit(code=78)


def register(subparsers: Any, services: Any) -> None:
    parser = subparsers.add_parser("backup-restore")
    parser.set_defaults(run=_runner(services))


def _runner(services: Any) -> Callable[[Any], object]:
    def run(args: Any) -> object:
        return services.backups.restore(args.request, args.auth)

    return run


def _sha256(value: str) -> str:
    if type(value) is not str or _HEX_SHA256.fullmatch(value) is None:
        typer.echo("backup-manifest-sha256", err=True)
        raise typer.Exit(code=65)
    return value


__all__ = ["register", "restore_app"]
