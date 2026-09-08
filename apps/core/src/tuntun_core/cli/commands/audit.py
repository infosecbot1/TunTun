from __future__ import annotations

from typing import Annotated

import typer
from tuntun_core.deploy.lifecycle import InstallationError
from tuntun_core.deploy.runtime_control import ProductionRuntimeControl

from ._lifecycle_common import _AUDIT_SERVICE, emit_json, ensure_secret, fail_closed, layout

audit_app = typer.Typer(no_args_is_help=True, help="Manage audit lifecycle gates.")


@audit_app.command("genesis")
def genesis(
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Ensure audit HMAC material exists before the audit tables are opened."""
    ensure_secret(_AUDIT_SERVICE, "root-v1")
    emit_json({"ok": True}, enabled=json_output)


@audit_app.command("verify")
def verify(
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Verify the installed SQLCipher audit chain."""
    try:
        payload = ProductionRuntimeControl(layout()).verify_audit_compatibility()
    except InstallationError as error:
        fail_closed(str(error))
    emit_json(payload, enabled=json_output)
