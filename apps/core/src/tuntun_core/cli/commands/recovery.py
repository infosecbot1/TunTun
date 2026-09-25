from __future__ import annotations

import asyncio
import dataclasses
import json
import os
import re
import select
import stat
import time
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, Protocol

import typer
from tuntun_core.config.paths import ApplicationPaths

from ._lifecycle_common import _BACKUP_SERVICE, emit_json, ensure_secret

if TYPE_CHECKING:
    from tuntun_core.services.data_lifecycle.recovery import (
        RecoveryPresenceReceipt,
        RecoveryRequest,
    )

recovery_app = typer.Typer(no_args_is_help=True, help="Bootstrap an encrypted fresh-Mac restore.")
_BACKUP_LABEL = re.compile(
    r"^backup-[0-9a-f]{12}-[0-9a-f]{12}-[0-9a-f]{12}$",
    flags=re.ASCII,
)
_STATE_ROOT_ENV = "TUNTUN_STATE_ROOT"
_DATABASE_NAME = "tuntun.db"
_MAX_SECRET_INPUT_BYTES = 65_536
_SECRET_READ_TIMEOUT_SECONDS = 5.0


@recovery_app.command("verify-ceremony")
def verify_ceremony(
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Ensure recovery material has a local Keychain seed."""
    ensure_secret(_BACKUP_SERVICE, "local-v1")
    emit_json({"ok": True}, enabled=json_output)


class RecoveryCliRuntime(Protocol):
    def bootstrap_restore(self, payload: dict[str, object]) -> object: ...


@recovery_app.command("bootstrap-restore")
def bootstrap_restore(
    archive: Annotated[Path, typer.Option("--archive")],
    exact_label: Annotated[str, typer.Option("--exact-label")],
    recovery_private_key_fd: Annotated[int, typer.Option("--recovery-private-key-fd")],
    factor_fd: Annotated[int, typer.Option("--factor-fd")],
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
) -> None:
    """Stage a fresh-Mac restore through the owner-console recovery runtime."""
    if recovery_private_key_fd == factor_fd:
        typer.echo("unsafe-recovery-secret-fd", err=True)
        raise typer.Exit(code=65)
    recovery_private_key = _recovery_key(
        _read_secret_descriptor(recovery_private_key_fd, "recovery-private-key")
    )
    factor = _factor_from_descriptor(factor_fd)
    if factor is None and not dry_run:
        typer.echo("recovery-factor-required", err=True)
        raise typer.Exit(code=65)
    payload = {
        "action": "backup.bootstrap_restore",
        "archive": _safe_archive_path(archive),
        "exact_label": _label(exact_label),
        "factor": factor,
        "presence": {
            "filevault": True,
            "local_console": True,
            "os_auth": True,
            "ssh": False,
        },
        "recovery_private_key": recovery_private_key,
    }
    if dry_run:
        dry_payload = {
            "action": payload["action"],
            "archive": payload["archive"],
            "exact_label": payload["exact_label"],
            "factor_kind": None if factor is None else factor["kind"],
            "presence": payload["presence"],
            "recovery_private_key_format": _recovery_key_format(recovery_private_key),
        }
        typer.echo(json.dumps(_json_ready(dry_payload), sort_keys=True, separators=(",", ":")))
        return
    try:
        result = build_recovery_cli_runtime().bootstrap_restore(payload)
    except (PermissionError, RuntimeError, TypeError, ValueError) as error:
        typer.echo(_error_message(error), err=True)
        raise typer.Exit(code=70) from None
    typer.echo(json.dumps(_json_ready(result), sort_keys=True, separators=(",", ":")))


def register(subparsers: Any, recovery: Any) -> None:
    parser = subparsers.add_parser("recovery-bootstrap-restore")
    parser.add_argument("archive")
    parser.add_argument("--exact-label", required=True)
    parser.set_defaults(run=_runner(recovery))


def _runner(recovery: Any) -> Callable[[Any], object]:
    def run(args: Any) -> object:
        return recovery.stage(args)

    return run


def build_recovery_cli_runtime() -> RecoveryCliRuntime:
    from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
    from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
    from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
    from tuntun_core.adapters.sqlcipher.fresh_mac_restore import SqlCipherFreshMacRestoreBoundary
    from tuntun_core.services.data_lifecycle.recovery import (
        BackupArchiveLabelVerifier,
        BackupArchiveRecoveryReader,
        FileOwnerRecoveryStateRepository,
        FileRecoveryLock,
        KeychainRecoveryStager,
        KeychainRestoreSwitcher,
        MacOSEmptyInstallDetector,
        MacOSRecoveryPresenceVerifier,
        RecoveryBootstrap,
        RecoveryIntegrityVerifier,
        RestoredOwnerFactorVerifier,
    )

    paths = ApplicationPaths.create(
        Path(os.environ[_STATE_ROOT_ENV]) if _STATE_ROOT_ENV in os.environ else None
    )
    secrets = MacOSKeychainSecretProvider()
    database_path = paths.data / _DATABASE_NAME
    bootstrap = RecoveryBootstrap(
        install=MacOSEmptyInstallDetector(secret_provider=secrets, database_path=database_path),
        presence_verifier=MacOSRecoveryPresenceVerifier(),
        archive_labels=BackupArchiveLabelVerifier(),
        reader=BackupArchiveRecoveryReader(quarantine_dir=paths.backups / ".restore-quarantine"),
        stager=KeychainRecoveryStager(
            secret_provider=secrets,
            staging_inventory_path=paths.data / "owner-recovery-staging.json",
        ),
        integrity=RecoveryIntegrityVerifier(
            database_opener=open_sqlcipher,
            engine_factory=create_sqlcipher_engine,
        ),
        factor_verifier=RestoredOwnerFactorVerifier(database_opener=open_sqlcipher),
        switcher=KeychainRestoreSwitcher(
            secret_provider=secrets,
            database_path=database_path,
            restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        ),
        state_recorder=FileOwnerRecoveryStateRepository(paths.logs / "owner-recovery-state.jsonl"),
        recovery_lock=FileRecoveryLock(paths.data / "owner-recovery.lock"),
    )
    return _ProductionRecoveryCliRuntime(bootstrap)


class _ProductionRecoveryCliRuntime:
    def __init__(self, bootstrap: Any) -> None:
        self._bootstrap = bootstrap

    def bootstrap_restore(self, payload: dict[str, object]) -> object:
        from tuntun_core.services.data_lifecycle.recovery import RecoveryRequest

        _payload_action(payload, "backup.bootstrap_restore")
        request = RecoveryRequest(
            archive=_payload_path(payload, "archive"),
            exact_label=_payload_text(payload, "exact_label"),
            recovery_private_key=_payload_text(payload, "recovery_private_key"),
            presence=_payload_presence(payload),
        )
        factor = _payload_factor(payload)
        return asyncio.run(self._run(request, factor))

    async def _run(self, request: RecoveryRequest, factor: object | None) -> object:
        staged = await self._bootstrap.stage(request)
        if factor is None:
            return {"state": "staged"}
        return await staged.activate(factor)


def _safe_archive_path(path: Path) -> Path:
    from tuntun_core.config.secure_paths import absolute_lexical_path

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
    return absolute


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


def _recovery_key(value: str) -> str:
    if type(value) is not str or not value.startswith("AGE-SECRET-KEY-"):
        typer.echo("recovery-private-key", err=True)
        raise typer.Exit(code=65)
    return value


def _factor_from_descriptor(descriptor: int) -> dict[str, object] | None:
    raw = _read_secret_descriptor(descriptor, "recovery-factor")
    try:
        parsed = json.loads(raw, object_pairs_hook=_unique_json_object)
    except (TypeError, ValueError, json.JSONDecodeError):
        typer.echo("recovery-factor-invalid", err=True)
        raise typer.Exit(code=65) from None
    if type(parsed) is not dict or type(parsed.get("kind")) is not str:
        typer.echo("recovery-factor-invalid", err=True)
        raise typer.Exit(code=65)
    kind = parsed["kind"]
    if kind == "none" and set(parsed) == {"kind"}:
        return None
    if kind == "pin_recovery_code" and set(parsed) == {"kind", "pin", "recovery_code"}:
        return {
            "kind": "pin_recovery_code",
            "pin": _bounded_text(parsed["pin"], "recovery-pin"),
            "recovery_code": _bounded_text(parsed["recovery_code"], "recovery-code"),
        }
    if kind == "passkey" and set(parsed) == {"kind", "credential_id", "assertion"}:
        assertion = _passkey_assertion_payload(parsed["assertion"])
        credential_id = _bounded_text(
            parsed["credential_id"],
            "recovery-passkey-credential-id",
        )
        if credential_id != assertion["credential_id_b64"]:
            typer.echo("recovery-factor-invalid", err=True)
            raise typer.Exit(code=65)
        return {
            "assertion": assertion,
            "credential_id": credential_id,
            "kind": "passkey",
        }
    typer.echo("recovery-factor-invalid", err=True)
    raise typer.Exit(code=65)


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if type(key) is not str or key in result:
            raise ValueError("duplicate or invalid JSON key")
        result[key] = value
    return result


def _passkey_assertion_payload(raw: object) -> dict[str, str | None]:
    from tuntun_core.api.auth_dtos import PasskeyAssertionApi

    if type(raw) is not dict:
        typer.echo("recovery-factor-invalid", err=True)
        raise typer.Exit(code=65)
    required = {
        "authenticator_data_b64",
        "client_data_json_b64",
        "credential_id_b64",
        "signature_b64",
    }
    allowed = required | {"user_handle_b64"}
    if not required.issubset(raw) or not set(raw).issubset(allowed):
        typer.echo("recovery-factor-invalid", err=True)
        raise typer.Exit(code=65)
    try:
        assertion = PasskeyAssertionApi(**raw)
    except ValueError:
        typer.echo("recovery-factor-invalid", err=True)
        raise typer.Exit(code=65) from None
    return assertion.model_dump()


def _read_secret_descriptor(descriptor: int, reason: str) -> str:
    if type(descriptor) is not int or not 3 <= descriptor <= 1_048_576:
        typer.echo("unsafe-recovery-secret-fd", err=True)
        raise typer.Exit(code=65)
    try:
        metadata = os.fstat(descriptor)
        os.set_inheritable(descriptor, False)
    except OSError:
        typer.echo("unsafe-recovery-secret-fd", err=True)
        raise typer.Exit(code=65) from None
    mode = stat.S_IMODE(metadata.st_mode)
    is_private_regular = (
        stat.S_ISREG(metadata.st_mode) and metadata.st_uid == os.getuid() and mode & 0o077 == 0
    )
    is_private_stream = (
        stat.S_ISFIFO(metadata.st_mode) or stat.S_ISSOCK(metadata.st_mode)
    ) and metadata.st_uid == os.getuid()
    if not (is_private_regular or is_private_stream):
        typer.echo("unsafe-recovery-secret-fd", err=True)
        raise typer.Exit(code=65)

    duplicate = os.dup(descriptor)
    data = bytearray()
    try:
        os.set_inheritable(duplicate, False)
        deadline = time.monotonic() + _SECRET_READ_TIMEOUT_SECONDS
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError
            ready, _, _ = select.select((duplicate,), (), (), remaining)
            if not ready:
                raise TimeoutError
            chunk = os.read(duplicate, min(4096, _MAX_SECRET_INPUT_BYTES + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
            if len(data) > _MAX_SECRET_INPUT_BYTES:
                raise ValueError
        value = bytes(data).decode("utf-8").strip()
        return _bounded_text(value, reason)
    except (OSError, TimeoutError, UnicodeDecodeError, ValueError):
        typer.echo(reason, err=True)
        raise typer.Exit(code=65) from None
    finally:
        data[:] = b"\x00" * len(data)
        os.close(duplicate)


def _bounded_text(value: object, reason: str) -> str:
    if type(value) is not str or not 1 <= len(value) <= 16_384:
        typer.echo(reason, err=True)
        raise typer.Exit(code=65)
    return value


def _payload_action(payload: dict[str, object], expected: str) -> None:
    if payload.get("action") != expected:
        raise PermissionError("recovery_cli_payload_mismatch")


def _payload_path(payload: dict[str, object], name: str) -> Path:
    value = payload.get(name)
    if not isinstance(value, Path):
        raise PermissionError("recovery_cli_payload_mismatch")
    return value


def _payload_text(payload: dict[str, object], name: str) -> str:
    value = payload.get(name)
    if type(value) is not str or not value:
        raise PermissionError("recovery_cli_payload_mismatch")
    return value


def _payload_presence(payload: dict[str, object]) -> RecoveryPresenceReceipt:
    from tuntun_core.services.data_lifecycle.recovery import RecoveryPresenceReceipt

    raw = payload.get("presence")
    if type(raw) is not dict:
        raise PermissionError("recovery_cli_payload_mismatch")
    return RecoveryPresenceReceipt(
        local_console=_payload_exact_bool(raw, "local_console"),
        filevault=_payload_exact_bool(raw, "filevault"),
        os_auth=_payload_exact_bool(raw, "os_auth"),
        ssh=_payload_exact_bool(raw, "ssh"),
    )


def _payload_factor(payload: dict[str, object]) -> object | None:
    from tuntun_core.api.auth_dtos import PasskeyAssertionApi
    from tuntun_core.services.data_lifecycle.recovery import RestoredPasskey, RestoredPinAndCode

    raw = payload.get("factor")
    if raw is None:
        return None
    if type(raw) is not dict:
        raise PermissionError("recovery_cli_payload_mismatch")
    kind = raw.get("kind")
    if kind == "pin_recovery_code":
        return RestoredPinAndCode(
            pin=_payload_text(raw, "pin"),
            recovery_code=_payload_text(raw, "recovery_code"),
        )
    if kind == "passkey":
        assertion_raw = raw.get("assertion")
        if type(assertion_raw) is not dict:
            raise PermissionError("recovery_cli_payload_mismatch")
        try:
            assertion = PasskeyAssertionApi(**assertion_raw)
        except ValueError as error:
            raise PermissionError("recovery_cli_payload_mismatch") from error
        credential_id = _payload_text(raw, "credential_id")
        if credential_id != assertion.credential_id_b64:
            raise PermissionError("recovery_cli_payload_mismatch")
        return RestoredPasskey(
            credential_id=credential_id,
            assertion=assertion,
        )
    raise PermissionError("recovery_cli_payload_mismatch")


def _payload_exact_bool(payload: dict[str, object], name: str) -> bool:
    value = payload.get(name)
    if type(value) is not bool:
        raise PermissionError("recovery_cli_payload_mismatch")
    return value


def _json_ready(value: object) -> object:
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return _json_ready(dataclasses.asdict(value))
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(key): _json_ready(item) for key, item in value.items()}
    if isinstance(value, tuple | list):
        return [_json_ready(item) for item in value]
    if type(value) in {str, int, float, bool} or value is None:
        return value
    raise TypeError("recovery CLI result is not JSON serializable")


def _error_message(error: BaseException) -> str:
    if error.args and type(error.args[0]) is str and 1 <= len(error.args[0]) <= 256:
        return error.args[0]
    return type(error).__name__


__all__ = ["build_recovery_cli_runtime", "recovery_app", "register"]
