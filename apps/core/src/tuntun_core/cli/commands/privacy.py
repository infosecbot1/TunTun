from __future__ import annotations

from typing import Annotated

import typer
from tuntun_core.deploy.lifecycle import InstallationError
from tuntun_core.deploy.runtime_control import ProductionRuntimeControl

from ._lifecycle_common import emit_json, fail_closed, layout

privacy_app = typer.Typer(no_args_is_help=True, help="Activate local privacy lifecycle gates.")


@privacy_app.command("activate")
def activate(
    reason: Annotated[str, typer.Option("--reason", help="Lifecycle activation reason.")],
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Close privacy-sensitive routes before lifecycle mutation proceeds."""
    try:
        payload = ProductionRuntimeControl(layout()).activate_privacy_shield(reason)
    except InstallationError as error:
        fail_closed(str(error))
    emit_json(payload, enabled=json_output)
