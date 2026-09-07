from __future__ import annotations

import asyncio
import base64
import dataclasses
import json
import os
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, Protocol, cast
from uuid import UUID

import typer
from tuntun_core.config.paths import ApplicationPaths

if TYPE_CHECKING:
    from tuntun_contracts.policy import AuthContext

backup_app = typer.Typer(no_args_is_help=True, help="Manage encrypted backup ceremonies.")
_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$", flags=re.ASCII)
_HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$", flags=re.ASCII)
_AUTH_CONTEXT_ENV = "TUNTUN_OWNER_AUTH_CONTEXT_JSON"
_STATE_ROOT_ENV = "TUNTUN_STATE_ROOT"
_DATABASE_NAME = "tuntun.db"


class BackupCliRuntime(Protocol):
    def create(self, payload: dict[str, object]) -> object: ...

    def list(self, payload: dict[str, object]) -> object: ...

    def verify(self, payload: dict[str, object]) -> object: ...

    def restore(self, payload: dict[str, object]) -> object: ...

    def recovery_key_create(self, payload: dict[str, object]) -> object: ...


class _FunctionClock:
    def __init__(self, now: Callable[[], datetime]) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now()

    def monotonic(self) -> float:
        return time.monotonic()


@backup_app.command("create")
def create(
    backup_id: Annotated[UUID, typer.Option("--backup-id")],
    recipient_key_id: Annotated[str, typer.Option("--recipient-key-id")],
    destination: Annotated[Path, typer.Option("--destination")],
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
) -> None:
    """Create a managed encrypted backup through the owner-console runtime."""
    payload = {
        "action": "backup.create",
        "backup_id": backup_id,
        "destination": _safe_backup_path(destination),
        "recipient_key_id": _token(recipient_key_id, "backup-recipient-key-id"),
    }
    _emit_or_run(payload, method="create", dry_run=dry_run)


@backup_app.command("list")
def list_backups(
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
) -> None:
    """List managed encrypted backups through the owner-console runtime."""
    _emit_or_run({"action": "backup.list"}, method="list", dry_run=dry_run)


@backup_app.command("verify")
def verify(
    backup_id: Annotated[UUID, typer.Option("--backup-id")],
    manifest_sha256: Annotated[str, typer.Option("--manifest-sha256")],
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
) -> None:
    """Verify a managed encrypted backup through the owner-console runtime."""
    payload = {
        "action": "backup.verify",
        "backup_id": backup_id,
        "manifest_sha256": _sha256(manifest_sha256),
    }
    _emit_or_run(payload, method="verify", dry_run=dry_run)


@backup_app.command("restore")
def restore(
    backup_id: Annotated[UUID, typer.Option("--backup-id")],
    manifest_sha256: Annotated[str, typer.Option("--manifest-sha256")],
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
) -> None:
    """Restore a managed encrypted backup through the owner-console runtime."""
    payload = {
        "action": "backup.restore",
        "backup_id": backup_id,
        "manifest_sha256": _sha256(manifest_sha256),
    }
    _emit_or_run(payload, method="restore", dry_run=dry_run)


@backup_app.command("recovery-key-create")
def recovery_key_create(
    recipient_key_id: Annotated[str, typer.Option("--recipient-key-id")],
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
) -> None:
    """Create a one-time recovery key through the owner-console runtime."""
    payload: dict[str, object] = {
        "action": "backup.recovery_key.create",
        "recipient_key_id": _token(recipient_key_id, "backup-recipient-key-id"),
    }
    _emit_or_run(payload, method="recovery_key_create", dry_run=dry_run)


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


def _emit_or_run(payload: dict[str, object], *, method: str, dry_run: bool) -> None:
    if dry_run:
        typer.echo(json.dumps(_dry_run_payload(payload), sort_keys=True, separators=(",", ":")))
        return
    try:
        runtime = build_backup_cli_runtime()
        operation = getattr(runtime, method)
        result = operation(payload)
    except (PermissionError, RuntimeError, TypeError, ValueError) as error:
        typer.echo(_error_message(error), err=True)
        raise typer.Exit(code=70) from None
    typer.echo(json.dumps(_json_ready(result), sort_keys=True, separators=(",", ":")))


def build_backup_cli_runtime() -> BackupCliRuntime:
    from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
    from tuntun_core.adapters.keychain.provider import SECRET_IDS
    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
    from tuntun_core.adapters.sqlcipher.data_lifecycle import (
        SqlBackupRecipientRepository,
        SqlBackupRestoreSwitcher,
        SqlCipherBackupContentIndexer,
        SqlDatabaseMaintenance,
        SqlManagedBackupCatalog,
    )
    from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
    from tuntun_core.services.actions.parameter_binding import (
        ActionBindingVerifier,
        ActionParameterBindingVerifier,
    )
    from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
    from tuntun_core.services.auth.local_presence import (
        LocalPresenceKeychainAuthority,
        LocalPresenceService,
        MacOSLocalConsoleInspector,
    )
    from tuntun_core.services.data_lifecycle.backup import (
        BackupLocalPresenceVerifier,
        BackupService,
        SecretProviderBackupKeyProvider,
    )
    from tuntun_core.services.identity.runtime import SecretProviderTask1IdentityKeyProvider
    from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory

    paths = ApplicationPaths.create(
        Path(os.environ[_STATE_ROOT_ENV]) if _STATE_ROOT_ENV in os.environ else None
    )
    secrets = MacOSKeychainSecretProvider()
    database_key = secrets.get(*SECRET_IDS["database"])
    engine = create_sqlcipher_engine(paths.data / _DATABASE_NAME, database_key)
    factory = AsyncUnitOfWorkFactory(engine)
    task1_keys = SecretProviderTask1IdentityKeyProvider(secrets).current_keys()
    clock = _FunctionClock(_utc_now)
    audit = AsyncAuditLedger(
        AuditLedger(task1_keys.audit_chain.key_id, task1_keys.audit_chain.root_key, clock)
    )
    local_presence = LocalPresenceService(
        cast(IdentityUnitOfWorkFactory, factory),
        clock,
        LocalPresenceKeychainAuthority(
            task1_keys.receipt.root_key,
            key_id=task1_keys.receipt.key_id,
        ),
        audit,
        audit_root=task1_keys.audit_payload.root_key,
        audit_key_id=task1_keys.audit_payload.key_id,
    )
    catalog = SqlManagedBackupCatalog(factory, clock=_utc_now)
    service = BackupService(
        database=SqlDatabaseMaintenance(factory, snapshot_root=paths.backups / ".online-snapshots"),
        keys=SecretProviderBackupKeyProvider(secrets, task1_keys),
        recipients=SqlBackupRecipientRepository(factory, clock=_utc_now),
        catalog=catalog,
        presence=BackupLocalPresenceVerifier(local_presence=local_presence, clock=_utc_now),
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=ActionParameterBindingVerifier(
            task1_keys.action_parameters.root_key,
            key_id=task1_keys.action_parameters.key_id,
        ),
        switcher=SqlBackupRestoreSwitcher(factory, database_path=paths.data / _DATABASE_NAME),
        content_indexer=SqlCipherBackupContentIndexer(),
        quarantine_dir=paths.backups / ".restore-quarantine",
    )
    return _ProductionBackupCliRuntime(
        catalog=catalog,
        service=service,
        secrets=secrets,
        local_presence=local_presence,
        local_console=MacOSLocalConsoleInspector(),
    )


class _ProductionBackupCliRuntime:
    def __init__(
        self,
        *,
        catalog: Any,
        service: Any,
        secrets: Any,
        local_presence: Any | None = None,
        local_console: Any | None = None,
    ) -> None:
        self._catalog = catalog
        self._service = service
        self._secrets = secrets
        self._local_presence = local_presence
        self._local_console = local_console

    def create(self, payload: dict[str, object]) -> object:
        from tuntun_core.services.data_lifecycle.backup import BackupCreateCommand

        backup_id = _payload_uuid(payload, "backup_id")
        destination = _payload_path(payload, "destination")
        recipient_key_id = _payload_text(payload, "recipient_key_id")
        auth = _auth_context()
        command = BackupCreateCommand(
            household_id=auth.binding.household_id,
            proposal_id=auth.binding.proposal_id,
            idempotency_key=auth.binding.idempotency_key,
            backup_id=backup_id,
            recipient_key_id=recipient_key_id,
            destination=destination,
            binding=auth.binding,
        )
        return asyncio.run(self._service.create(command, auth))

    def list(self, payload: dict[str, object]) -> object:
        _payload_action(payload, "backup.list")
        return asyncio.run(self._catalog.list_backups())

    def verify(self, payload: dict[str, object]) -> object:
        from tuntun_core.services.data_lifecycle.backup import BackupVerifyCommand

        backup_id = _payload_uuid(payload, "backup_id")
        manifest_sha256 = _payload_text(payload, "manifest_sha256")
        auth = _auth_context()
        command = BackupVerifyCommand(
            household_id=auth.binding.household_id,
            proposal_id=auth.binding.proposal_id,
            idempotency_key=auth.binding.idempotency_key,
            backup_id=backup_id,
            manifest_sha256=manifest_sha256,
            binding=auth.binding,
        )
        return asyncio.run(self._service.verify(command, auth))

    def restore(self, payload: dict[str, object]) -> object:
        from tuntun_core.services.data_lifecycle.backup import BackupRestoreCommand

        backup_id = _payload_uuid(payload, "backup_id")
        manifest_sha256 = _payload_text(payload, "manifest_sha256")
        auth = _auth_context()
        command = BackupRestoreCommand(
            household_id=auth.binding.household_id,
            proposal_id=auth.binding.proposal_id,
            idempotency_key=auth.binding.idempotency_key,
            backup_id=backup_id,
            manifest_sha256=manifest_sha256,
            binding=auth.binding,
        )
        return asyncio.run(self._service.restore(command, auth))

    def recovery_key_create(self, payload: dict[str, object]) -> object:
        from tuntun_core.services.data_lifecycle.backup import BackupRecoveryRecipientCommand

        recipient_key_id = _payload_text(payload, "recipient_key_id")
        auth = _auth_context()
        if self._local_presence is None or self._local_console is None:
            raise PermissionError("backup_owner_presence_receipt_unavailable")
        command = BackupRecoveryRecipientCommand(
            household_id=auth.binding.household_id,
            proposal_id=auth.binding.proposal_id,
            idempotency_key=auth.binding.idempotency_key,
            recipient_key_id=recipient_key_id,
            binding=auth.binding,
        )
        return asyncio.run(self._create_recovery_key(command, auth))

    async def _create_recovery_key(self, command: object, auth: AuthContext) -> object:
        local_console = self._local_console
        local_presence = self._local_presence
        if local_console is None or local_presence is None:
            raise PermissionError("backup_owner_presence_receipt_unavailable")
        console = local_console.observe()
        presence = await local_presence.issue(console, auth.binding)
        return await self._service.create_recovery_recipient(command, auth, presence)


def _safe_backup_path(path: Path) -> Path:
    from tuntun_core.config.secure_paths import absolute_lexical_path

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
    return absolute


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


def _auth_context() -> AuthContext:
    from pydantic import ValidationError
    from tuntun_contracts.policy import AuthContext

    try:
        raw = os.environ[_AUTH_CONTEXT_ENV]
    except KeyError:
        raise PermissionError("owner_auth_context_required") from None
    try:
        return AuthContext.model_validate_json(raw, strict=True)
    except (TypeError, ValueError, ValidationError) as exc:
        raise PermissionError("owner_auth_context_invalid") from exc


def _payload_action(payload: dict[str, object], expected: str) -> None:
    if payload.get("action") != expected:
        raise PermissionError("backup_cli_payload_mismatch")


def _payload_uuid(payload: dict[str, object], name: str) -> UUID:
    value = payload.get(name)
    if type(value) is not UUID:
        raise PermissionError("backup_cli_payload_mismatch")
    return value


def _payload_path(payload: dict[str, object], name: str) -> Path:
    value = payload.get(name)
    if not isinstance(value, Path):
        raise PermissionError("backup_cli_payload_mismatch")
    return value


def _payload_text(payload: dict[str, object], name: str) -> str:
    value = payload.get(name)
    if type(value) is not str or not value:
        raise PermissionError("backup_cli_payload_mismatch")
    return value


def _dry_run_payload(value: object) -> object:
    if isinstance(value, Path):
        return str(value)
    if type(value) is UUID:
        return str(value)
    if isinstance(value, dict):
        return {key: _dry_run_payload(item) for key, item in value.items()}
    if isinstance(value, tuple | list):
        return [_dry_run_payload(item) for item in value]
    return value


def _json_ready(value: object) -> object:
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return _json_ready(dataclasses.asdict(value))
    model_dump = getattr(value, "model_dump", None)
    if callable(model_dump):
        return _json_ready(model_dump(mode="json"))
    if type(value) in {str, int, float, bool} or value is None:
        return value
    if type(value) is UUID:
        return str(value)
    if type(value) is bytes:
        return base64.b64encode(value).decode("ascii")
    if type(value) is datetime:
        return value.isoformat().replace("+00:00", "Z")
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(key): _json_ready(item) for key, item in value.items()}
    if isinstance(value, tuple | list):
        return [_json_ready(item) for item in value]
    raise TypeError("backup CLI result is not JSON serializable")


def _error_message(error: BaseException) -> str:
    if error.args and type(error.args[0]) is str and 1 <= len(error.args[0]) <= 256:
        return error.args[0]
    return type(error).__name__


def _utc_now() -> datetime:
    return datetime.now(UTC)


__all__ = ["backup_app", "build_backup_cli_runtime", "register"]
