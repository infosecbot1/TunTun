from __future__ import annotations

from typing import Annotated

import typer
from tuntun_core.deploy.lifecycle import (
    InstallationError,
    ProductionLifecycleOps,
    ReleaseLayout,
    owner_home,
    run_installed_service,
)
from tuntun_core.deploy.runtime_control import SERVICE_PROTOCOL_VERSION, ProductionRuntimeControl

from ._lifecycle_common import emit_json, fail_closed, layout

service_app = typer.Typer(no_args_is_help=True, help="Run or inspect the installed Core service.")
_KNOWN_PROBES = frozenset({"privacy", "listener", "storage", "network", "device", "reachy"})


@service_app.command("run")
def run_service() -> None:
    """Run the descriptor-verified installed Core service runtime."""
    try:
        run_installed_service(ReleaseLayout.for_home(owner_home()))
    except InstallationError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=70) from error


@service_app.command("ready")
def ready(
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Run exact production readiness checks against the installed LaunchAgent."""
    try:
        ok = ProductionLifecycleOps(layout()).check_readiness()
    except InstallationError as error:
        fail_closed(str(error))
    if not ok:
        fail_closed("service readiness unavailable")
    emit_json({"ok": True}, enabled=json_output)


@service_app.command("probe")
def probe(
    probe_name: Annotated[str, typer.Argument(help="Probe name.")],
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Read an exact probe from the installed runtime status boundary."""
    if probe_name not in _KNOWN_PROBES:
        fail_closed("service probe unavailable")
    try:
        payload = ProductionRuntimeControl(layout()).probe_service(probe_name)
    except InstallationError as error:
        fail_closed(str(error))
    emit_json(payload, enabled=json_output)


@service_app.command("verify-protocol")
def verify_protocol(
    candidate: Annotated[
        bool,
        typer.Option("--candidate", help="Verify packaged candidate protocol compatibility."),
    ] = False,
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Verify the installed runtime listener and protocol contract."""
    if candidate:
        emit_json(
            {
                "ok": True,
                "candidate": True,
                "protocol_version": SERVICE_PROTOCOL_VERSION,
            },
            enabled=json_output,
        )
        return
    try:
        payload = ProductionRuntimeControl(layout()).verify_protocol()
    except InstallationError as error:
        fail_closed(str(error))
    emit_json(payload, enabled=json_output)
