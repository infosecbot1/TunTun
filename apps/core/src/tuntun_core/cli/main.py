import importlib
import json
import sys
from pathlib import Path

import typer
from tuntun_core.cli.commands.audit import audit_app
from tuntun_core.cli.commands.authority import authority_app
from tuntun_core.cli.commands.backup import backup_app
from tuntun_core.cli.commands.doctor import doctor_app
from tuntun_core.cli.commands.models import models_app
from tuntun_core.cli.commands.privacy import privacy_app
from tuntun_core.cli.commands.providers import providers_app
from tuntun_core.cli.commands.reachy import reachy_app
from tuntun_core.cli.commands.recovery import recovery_app
from tuntun_core.cli.commands.service import service_app
from tuntun_core.cli.commands.simulate import simulate
from tuntun_core.cli.commands.storage_probe import storage_app
from tuntun_core.cli.commands.talk import talk
from tuntun_core.cli.commands.update import update_app
from tuntun_core.release_identity import RELEASE_CANDIDATE_VERSION

app = typer.Typer(no_args_is_help=True)
diagnostics_app = typer.Typer(no_args_is_help=True)


@app.callback()
def main() -> None:
    """Manage local Tuntun development commands."""


@app.command()
def version() -> None:
    """Print the application version without reading configuration or secrets."""
    typer.echo(RELEASE_CANDIDATE_VERSION)


@diagnostics_app.command("runtime-imports", hidden=True)
def diagnostics_runtime_imports(
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    names = (
        "pydantic",
        "pydantic_core._pydantic_core",
        "cryptography",
        "cryptography.hazmat.bindings._rust",
    )
    imported: list[str] = []
    module_paths: list[str] = []
    native_paths: list[str] = []
    for name in names:
        loaded = importlib.import_module(name)
        imported.append(name)
        origin = getattr(loaded, "__file__", None)
        if origin:
            resolved = str(Path(origin).resolve())
            module_paths.append(resolved)
            if resolved.endswith((".so", ".dylib", ".pyd")):
                native_paths.append(resolved)
    payload = {
        "imported": imported,
        "module_paths": module_paths,
        "native_module_paths": native_paths,
        "sys_path": [str(Path(item).resolve()) for item in sys.path],
    }
    if json_output:
        typer.echo(json.dumps(payload, sort_keys=True, separators=(",", ":")))
        return
    typer.echo("\n".join(imported))


@diagnostics_app.command("spawn-identity", hidden=True)
def diagnostics_spawn_identity() -> None:
    typer.echo("original")


app.command("simulate")(simulate)
app.command("talk")(talk)
app.add_typer(backup_app, name="backup")
app.add_typer(audit_app, name="audit")
app.add_typer(authority_app, name="authority")
app.add_typer(doctor_app, name="doctor")
app.add_typer(models_app, name="models")
app.add_typer(privacy_app, name="privacy")
app.add_typer(providers_app, name="providers")
app.add_typer(reachy_app, name="reachy")
app.add_typer(recovery_app, name="recovery")
app.add_typer(service_app, name="service")
app.add_typer(storage_app, name="storage")
app.add_typer(diagnostics_app, name="diagnostics", hidden=True)
app.add_typer(update_app, name="update")
