from __future__ import annotations

from typing import Annotated

import typer
from tuntun_core.deploy.lifecycle import InstallationError
from tuntun_core.deploy.runtime_control import ProductionRuntimeControl

from ._lifecycle_common import emit_json, fail_closed, layout

providers_app = typer.Typer(no_args_is_help=True, help="Coordinate provider lifecycle gates.")


@providers_app.command("disable-new")
def disable_new(
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Disable new provider egress through the installed lifecycle gate."""
    try:
        payload = ProductionRuntimeControl(layout()).disable_new_provider_attempts()
    except InstallationError as error:
        fail_closed(str(error))
    emit_json(payload, enabled=json_output)


@providers_app.command("drain")
def drain(
    timeout_seconds: Annotated[int, typer.Option("--timeout-seconds", min=1, max=300)] = 30,
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Wait for in-flight provider network calls to reach zero."""
    try:
        payload = ProductionRuntimeControl(layout()).drain_provider_calls(timeout_seconds)
    except InstallationError as error:
        fail_closed(str(error))
    emit_json(payload, enabled=json_output)
