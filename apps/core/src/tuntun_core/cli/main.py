import typer
from tuntun_core.cli.commands.doctor import doctor_app
from tuntun_core.cli.commands.models import models_app
from tuntun_core.cli.commands.reachy import reachy_app
from tuntun_core.cli.commands.simulate import simulate
from tuntun_core.cli.commands.storage_probe import storage_app
from tuntun_core.cli.commands.talk import talk
from tuntun_core.release_identity import RELEASE_CANDIDATE_VERSION

app = typer.Typer(no_args_is_help=True)


@app.callback()
def main() -> None:
    """Manage local Tuntun development commands."""


@app.command()
def version() -> None:
    """Print the application version without reading configuration or secrets."""
    typer.echo(RELEASE_CANDIDATE_VERSION)


app.command("simulate")(simulate)
app.command("talk")(talk)
app.add_typer(models_app, name="models")
app.add_typer(reachy_app, name="reachy")
app.add_typer(storage_app, name="storage")
app.add_typer(doctor_app, name="doctor")
