from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any
from uuid import UUID

import typer
from tuntun_core.config.secure_paths import absolute_lexical_path

backup_app = typer.Typer(no_args_is_help=True, help="Manage encrypted backup ceremonies.")
_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$", flags=re.ASCII)
_HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$", flags=re.ASCII)


@backup_app.command("create")
def create(
    backup_id: Annotated[UUID, typer.Option("--backup-id")],
    recipient_key_id: Annotated[str, typer.Option("--recipient-key-id")],
    destination: Annotated[Path, typer.Option("--destination")],
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
) -> None:
    """Create a managed encrypted backup through the owner-console runtime."""
    _emit_or_fail(
        {
            "action": "backup.create",
            "backup_id": str(backup_id),
            "destination": _safe_backup_path(destination),
            "recipient_key_id": _token(recipient_key_id, "backup-recipient-key-id"),
        },
        dry_run=dry_run,
    )


@backup_app.command("list")
def list_backups(
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
) -> None:
    """List managed encrypted backups through the owner-console runtime."""
    _emit_or_fail({"action": "backup.list"}, dry_run=dry_run)


@backup_app.command("verify")
def verify(
    backup_id: Annotated[UUID, typer.Option("--backup-id")],
    manifest_sha256: Annotated[str, typer.Option("--manifest-sha256")],
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
) -> None:
    """Verify a managed encrypted backup through the owner-console runtime."""
    _emit_or_fail(
        {
            "action": "backup.verify",
            "backup_id": str(backup_id),
            "manifest_sha256": _sha256(manifest_sha256),
        },
        dry_run=dry_run,
    )


@backup_app.command("restore")
def restore(
    backup_id: Annotated[UUID, typer.Option("--backup-id")],
    manifest_sha256: Annotated[str, typer.Option("--manifest-sha256")],
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
) -> None:
    """Restore a managed encrypted backup through the owner-console runtime."""
    _emit_or_fail(
        {
            "action": "backup.restore",
            "backup_id": str(backup_id),
            "manifest_sha256": _sha256(manifest_sha256),
        },
        dry_run=dry_run,
    )


@backup_app.command("recovery-key-create")
def recovery_key_create(
    recipient_key_id: Annotated[str, typer.Option("--recipient-key-id")],
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
) -> None:
    """Create a one-time recovery key through the owner-console runtime."""
    _emit_or_fail(
        {
            "action": "backup.recovery_key.create",
            "recipient_key_id": _token(recipient_key_id, "backup-recipient-key-id"),
        },
        dry_run=dry_run,
    )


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


def _emit_or_fail(payload: dict[str, object], *, dry_run: bool) -> None:
    if dry_run:
        typer.echo(json.dumps(payload, sort_keys=True, separators=(",", ":")))
        return
    typer.echo("owner-console-runtime-unavailable", err=True)
    raise typer.Exit(code=78)


def _safe_backup_path(path: Path) -> str:
    if not path.is_absolute():
        typer.echo("unsafe-backup-path", err=True)
        raise typer.Exit(code=65)
    try:
        absolute = absolute_lexical_path(path)
    except PermissionError:
        typer.echo("unsafe-backup-path", err=True)
        raise typer.Exit(code=65) from None
    if absolute.name in {"", ".", ".."} or absolute.suffix != ".ttbk":
        typer.echo("unsafe-backup-path", err=True)
        raise typer.Exit(code=65)
    return str(absolute)


def _token(value: str, reason: str) -> str:
    if type(value) is not str or _TOKEN.fullmatch(value) is None:
        typer.echo(reason, err=True)
        raise typer.Exit(code=65)
    return value


def _sha256(value: str) -> str:
    if type(value) is not str or _HEX_SHA256.fullmatch(value) is None:
        typer.echo("backup-manifest-sha256", err=True)
        raise typer.Exit(code=65)
    return value


__all__ = ["backup_app", "register"]
