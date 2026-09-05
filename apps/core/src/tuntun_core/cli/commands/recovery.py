from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any

import typer
from tuntun_core.config.secure_paths import absolute_lexical_path

recovery_app = typer.Typer(no_args_is_help=True, help="Bootstrap an encrypted fresh-Mac restore.")
_BACKUP_LABEL = re.compile(r"^backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}$", flags=re.ASCII)


@recovery_app.command("bootstrap-restore")
def bootstrap_restore(
    archive: Annotated[Path, typer.Option("--archive")],
    exact_label: Annotated[str, typer.Option("--exact-label")],
    recovery_private_key: Annotated[str, typer.Option("--recovery-private-key")],
    local_console: Annotated[bool, typer.Option("--local-console")] = False,
    filevault: Annotated[bool, typer.Option("--filevault")] = False,
    os_auth: Annotated[bool, typer.Option("--os-auth")] = False,
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
) -> None:
    """Stage a fresh-Mac restore through the owner-console recovery runtime."""
    payload = {
        "action": "backup.bootstrap_restore",
        "archive": _safe_archive_path(archive),
        "exact_label": _label(exact_label),
        "presence": {
            "filevault": bool(filevault),
            "local_console": bool(local_console),
            "os_auth": bool(os_auth),
            "ssh": False,
        },
        "recovery_private_key_format": _recovery_key_format(recovery_private_key),
    }
    if dry_run:
        typer.echo(json.dumps(payload, sort_keys=True, separators=(",", ":")))
        return
    typer.echo("owner-console-recovery-runtime-unavailable", err=True)
    raise typer.Exit(code=78)


def register(subparsers: Any, recovery: Any) -> None:
    parser = subparsers.add_parser("recovery-bootstrap-restore")
    parser.add_argument("archive")
    parser.add_argument("--exact-label", required=True)
    parser.set_defaults(run=_runner(recovery))


def _runner(recovery: Any) -> Callable[[Any], object]:
    def run(args: Any) -> object:
        return recovery.stage(args)

    return run


def _safe_archive_path(path: Path) -> str:
    if not path.is_absolute():
        typer.echo("unsafe-recovery-archive-path", err=True)
        raise typer.Exit(code=65)
    try:
        absolute = absolute_lexical_path(path)
    except PermissionError:
        typer.echo("unsafe-recovery-archive-path", err=True)
        raise typer.Exit(code=65) from None
    if absolute.name in {"", ".", ".."} or absolute.suffix != ".ttbk":
        typer.echo("unsafe-recovery-archive-path", err=True)
        raise typer.Exit(code=65)
    return str(absolute)


def _label(value: str) -> str:
    if type(value) is not str or _BACKUP_LABEL.fullmatch(value) is None:
        typer.echo("recovery-backup-label", err=True)
        raise typer.Exit(code=65)
    return value


def _recovery_key_format(value: str) -> str:
    if type(value) is not str or not value.startswith("AGE-SECRET-KEY-"):
        typer.echo("recovery-private-key", err=True)
        raise typer.Exit(code=65)
    return "age-x25519"


__all__ = ["recovery_app", "register"]
