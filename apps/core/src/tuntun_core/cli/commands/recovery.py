from __future__ import annotations

from collections.abc import Callable
from typing import Any

import typer

recovery_app = typer.Typer(no_args_is_help=True, help="Bootstrap an encrypted fresh-Mac restore.")


@recovery_app.command("bootstrap-restore")
def bootstrap_restore() -> None:
    """Reserve the production fresh-Mac restore verb without reading local secrets."""
    typer.echo("fresh-Mac restore requires owner-console recovery service wiring", err=True)
    raise typer.Exit(code=2)


def register(subparsers: Any, recovery: Any) -> None:
    parser = subparsers.add_parser("recovery-bootstrap-restore")
    parser.add_argument("archive")
    parser.add_argument("--exact-label", required=True)
    parser.set_defaults(run=_runner(recovery))


def _runner(recovery: Any) -> Callable[[Any], object]:
    def run(args: Any) -> object:
        return recovery.stage(args)

    return run


__all__ = ["recovery_app", "register"]
