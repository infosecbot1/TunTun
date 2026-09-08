from __future__ import annotations

from collections.abc import Mapping
from importlib import import_module
from pathlib import Path
from typing import Annotated, Any, cast

import typer
from tuntun_core.deploy.installed_authority import ensure_local_presence_target_key
from tuntun_core.deploy.lifecycle import (
    InstallationError,
    ReleaseLayout,
    _installed_authority_container,
)

from ._lifecycle_common import (
    _AUDIT_SERVICE,
    _BACKUP_SERVICE,
    _DATABASE_SERVICE,
    emit_json,
    ensure_secret,
    fail_closed,
    keychain,
    require_installed_runtime,
)

authority_app = typer.Typer(no_args_is_help=True, help="Manage installed lifecycle authority.")


@authority_app.command("keychain-init")
def keychain_init(
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Create and verify required installed Keychain slots without overwriting."""
    for service, account in (
        (_DATABASE_SERVICE, "root-v1"),
        (_AUDIT_SERVICE, "root-v1"),
        (_BACKUP_SERVICE, "local-v1"),
    ):
        ensure_secret(service, account)
    try:
        ensure_local_presence_target_key(keychain())
    except RuntimeError as error:
        fail_closed(f"target signing key failed: {error}")
    emit_json({"ok": True}, enabled=json_output)


@authority_app.command("publish-installed")
def publish_installed(
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Verify and surface the installed Task-1 owner/target approval."""
    runtime = require_installed_runtime()
    try:
        payload = _verified_host_approval_payload(runtime, mode="verify-installed")
        emit_json({"ok": True, **payload}, enabled=json_output)
    except InstallationError as error:
        fail_closed(str(error))


@authority_app.command("reopen-installed")
def reopen_installed(
    mode: Annotated[
        str,
        typer.Option("--mode", help="Installed lifecycle authority mode."),
    ] = "verify-installed",
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Reopen and verify the installed owner/target approval before lifecycle commands run."""
    runtime = require_installed_runtime()
    try:
        expected = _verified_host_approval_payload(runtime, mode=mode)
    except InstallationError as error:
        fail_closed(str(error))
    emit_json({"ok": True, **expected}, enabled=json_output)


@authority_app.command("household-ca-init")
def household_ca_init(
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Create and verify the local household CA seed slot."""
    ensure_secret("tuntun.household-ca", "root-v1")
    emit_json({"ok": True}, enabled=json_output)


def _verified_host_approval_payload(runtime: Path, *, mode: str) -> dict[str, object]:
    approval = _production_installed_approval(mode=mode, home=_home_from_runtime(runtime))
    payload: dict[str, object] = {
        "target_id": _string_field(approval, "target_id"),
        "approval_commitment_sha256": _digest_field(approval, "approval_commitment_sha256"),
        "source_policy_sha256": _digest_field(approval, "source_policy_sha256"),
        "execution_closure": _json_mapping(getattr(approval, "execution_closure", None)),
    }
    return payload


def _production_installed_approval(*, mode: str, home: Path) -> object:
    try:
        module = import_module("tuntun_core.deploy.host_approval")
        verifier = getattr(module, "production_installed_approval", None)
        if not callable(verifier):
            raise RuntimeError
        return verifier(
            mode=mode,
            home=home,
            container=_installed_authority_container(ReleaseLayout.for_home(home)),
        )
    except Exception as error:
        raise InstallationError("trusted owner target unavailable") from error


def _home_from_runtime(runtime: Path) -> Path:
    parts = runtime.parts
    suffix = ("Library", "Application Support", "Tuntun", "runtime", "releases")
    for index in range(1, len(parts) - len(suffix)):
        if parts[index : index + len(suffix)] == suffix:
            return Path(*parts[:index])
    return require_installed_runtime().parents[5]


def _string_field(approval: object, name: str) -> str:
    value = getattr(approval, name, None)
    if type(value) is not str or not value:
        raise InstallationError("trusted owner target unavailable")
    return value


def _digest_field(approval: object, name: str) -> str:
    value = _string_field(approval, name)
    if len(value) != 64 or any(character not in "0123456789abcdef" for character in value):
        raise InstallationError("trusted owner target unavailable")
    return value


def _json_mapping(value: object) -> dict[str, object]:
    if hasattr(value, "model_dump"):
        value = cast(Any, value).model_dump(mode="json")
    if not isinstance(value, Mapping):
        raise InstallationError("trusted owner target unavailable")
    return {str(key): item for key, item in value.items()}
