from __future__ import annotations

import json
import secrets
from pathlib import Path
from typing import NoReturn

import typer
from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
from tuntun_core.deploy.lifecycle import ReleaseLayout, owner_home

_DATABASE_SERVICE = "tuntun.database"
_AUDIT_SERVICE = "tuntun.audit"
_BACKUP_SERVICE = "tuntun.backup"
_INSTALLED_AUTHORITY_SERVICE = "tuntun.trust.owner-authority"


def layout() -> ReleaseLayout:
    return ReleaseLayout.for_home(owner_home())


def fail_closed(message: str) -> NoReturn:
    typer.echo(message, err=True)
    raise typer.Exit(code=70)


def emit_json(payload: dict[str, object], *, enabled: bool) -> None:
    typer.echo(json.dumps(payload, sort_keys=True) if enabled else json.dumps(payload, indent=2))


def keychain() -> MacOSKeychainSecretProvider:
    try:
        return MacOSKeychainSecretProvider()
    except RuntimeError as error:
        fail_closed(f"secret backend unavailable: {error}")


def read_secret(service: str, account: str) -> bytes:
    provider = keychain()
    try:
        return provider.get(service, account)
    except RuntimeError as error:
        fail_closed(f"{service} unavailable: {error}")


def ensure_secret(service: str, account: str) -> None:
    provider = keychain()
    try:
        if not provider.exists(service, account):
            provider.set(service, account, secrets.token_bytes(32))
        provider.get(service, account)
    except RuntimeError as error:
        fail_closed(f"{service} failed: {error}")


def require_installed_runtime() -> Path:
    runtime = layout().current
    try:
        return runtime.resolve(strict=True)
    except OSError as error:
        fail_closed(f"installed runtime unavailable: {error.__class__.__name__}")
