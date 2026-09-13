from __future__ import annotations

import sys
from pathlib import Path
from typing import Annotated, Optional

import typer

from tuntun_edge.cli.local_inference import local_inference_app
from tuntun_edge.cli.ptt import ptt

app = typer.Typer(no_args_is_help=True, add_completion=False)
reachy_app = typer.Typer(no_args_is_help=True, add_completion=False)


@app.callback()
def _callback() -> None:
    """Run the commissioned robot-local Edge process."""


app.command("ptt")(ptt)


@app.command("managed")
def managed() -> None:
    """Run the Reachy managed-app Edge process."""
    from tuntun_edge.cli.managed import managed as run_managed

    run_managed()


@app.command("verify-install")
def verify_install(
    app_root: Annotated[
        Path,
        typer.Option("--app-root", help="Exact final managed-app release root."),
    ],
    compatibility: Annotated[
        Path,
        typer.Option("--compatibility", help="Exact compatibility.json under app root."),
    ],
    artifact_sha256: Annotated[
        str,
        typer.Option("--artifact-sha256", help="Installed Reachy package digest."),
    ],
) -> None:
    """Verify the installed managed app before daemon registration."""
    from tuntun_edge.cli.verify_install import command

    command(app_root=app_root, compatibility=compatibility, artifact_sha256=artifact_sha256)


@app.command("wake")
def wake() -> None:
    """Run the production local wake/stop/VAD operator process."""
    from tuntun_edge.cli.wake import wake as run_wake

    run_wake()


@app.command("wake-playback")
def wake_playback() -> None:
    """Run the production local wake playback operator process."""
    from tuntun_edge.cli.wake_playback import wake_playback as run_wake_playback

    run_wake_playback()


app.add_typer(local_inference_app, name="local-inference")


@reachy_app.command("commission")
def commission() -> None:
    from tuntun_edge.cli.reachy_commission import commission as run_commission

    run_commission()


@reachy_app.command("recommission")
def recommission() -> None:
    from tuntun_edge.cli.reachy_commission import recommission as run_recommission

    run_recommission()


@reachy_app.command("local-ceremony-probe")
def local_ceremony_probe(
    operation: Annotated[str, typer.Argument()],
    schema: Annotated[
        str,
        typer.Option("--schema", help="Reachy local ceremony descriptor schema."),
    ],
) -> None:
    if operation != "collect" or schema != "tuntun.reachy-local-ceremony.v1":
        raise typer.Exit(code=65)
    raise typer.Exit(code=70)


@app.command("simulate-ptt")
def simulate_ptt(
    turn_id: Annotated[
        Optional[str],  # noqa: UP045 -- Typer 0.9 cannot parse PEP 604 optional annotations.
        typer.Option("--turn-id", help="Turn UUID shared with the Core fake supervisor."),
    ] = None,
    input_mode: Annotated[
        str,
        typer.Option("--input-mode", help="SDK-free simulated input owner."),
    ] = "core_terminal_toggle",
    capture_hex: Annotated[
        str,
        typer.Option("--capture-hex", help="Hex-encoded transport PCM for the fake turn."),
    ] = "0100020003000400",
) -> None:
    """Run the SDK-free binary PTT simulator over stdin/stdout."""

    from tuntun_contracts.poc.framing import PttInputMode

    from tuntun_edge.poc.simulator import main as simulator_main

    try:
        mode = PttInputMode(input_mode)
    except ValueError:
        sys.stderr.write("simulate-ptt-rejected\n")
        raise typer.Exit(code=70) from None
    raise typer.Exit(code=simulator_main(turn_id=turn_id, input_mode=mode, capture_hex=capture_hex))


app.add_typer(reachy_app, name="reachy")


def main(argv: list[str] | None = None) -> int:
    command = typer.main.get_command(app)
    args = None if argv is None else list(argv)
    if args in ([], ["reachy"]):
        sys.stderr.write("Usage: tuntun-edge COMMAND [ARGS]...\n")
        return 65
    try:
        result = command.main(args=args, prog_name="tuntun-edge", standalone_mode=False)
    except typer.Exit as error:
        return int(error.exit_code)
    except Exception as error:
        if _is_click_exception(error, "NoArgsIsHelpError"):
            _show_click_error(error)
            return 65
        if _is_click_exception(error, "UsageError"):
            _show_click_error(error)
            return 65
        if _is_click_exception(error, "ClickException"):
            _show_click_error(error)
            return int(getattr(error, "exit_code", 1))
        raise
    if isinstance(result, int):
        return result
    return 0


def _is_click_exception(error: Exception, class_name: str) -> bool:
    return any(base.__name__ == class_name for base in type(error).mro())


def _show_click_error(error: Exception) -> None:
    show = getattr(error, "show", None)
    if callable(show):
        show(file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
