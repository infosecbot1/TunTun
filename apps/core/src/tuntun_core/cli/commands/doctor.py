from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Literal

import typer
from tuntun_core.deploy.bootstrap_preflight import production_clean_bootstrap_preflight
from tuntun_core.deploy.host_approval import production_installed_approval
from tuntun_core.deploy.preflight import (
    Check,
    PreflightReport,
    run_installed_preflight,
    serialize_content_safe_report,
    unavailable_production_runner,
)

doctor_app = typer.Typer(no_args_is_help=True)


def _emit(report: PreflightReport) -> None:
    typer.echo(
        json.dumps(
            serialize_content_safe_report(report),
            sort_keys=True,
            separators=(",", ":"),
        )
    )
    raise typer.Exit(0 if report.ok else 78)


def _unavailable_report(
    *,
    mode: Literal["install", "verify-installed", "upgrade", "repair"],
    check_id: str,
    reason: str,
) -> PreflightReport:
    return PreflightReport(
        "tuntun.preflight.v1",
        mode,
        False,
        (Check(check_id, False, reason),),
        None,
        None,
        None,
        None,
    )


@doctor_app.command("preflight")
def preflight(
    mode: Annotated[
        Literal["install", "verify-installed", "upgrade", "repair"],
        typer.Option("--mode"),
    ] = "verify-installed",
    home: Annotated[Path | None, typer.Option("--home", exists=False, file_okay=False)] = None,
    lan_console: Annotated[bool, typer.Option("--lan-console/--no-lan-console")] = False,
    candidate_dir: Annotated[Path | None, typer.Option("--candidate-dir", exists=False)] = None,
    authorization_path: Annotated[
        Path | None,
        typer.Option("--authorization", exists=False),
    ] = None,
    owner_trust_path: Annotated[Path | None, typer.Option("--owner-trust", exists=False)] = None,
    owner_presence_receipt_path: Annotated[
        Path | None,
        typer.Option("--owner-presence", exists=False),
    ] = None,
    authority_path: Annotated[Path | None, typer.Option("--authority", exists=False)] = None,
) -> None:
    """Run the Phase 1 production qualification preflight."""

    selected_home = home or Path.home()
    try:
        if mode == "install":
            if candidate_dir is None:
                _emit(
                    _unavailable_report(
                        mode=mode,
                        check_id="trusted_owner_target",
                        reason="bootstrap_candidate_unclaimed",
                    )
                )
                return
            assert candidate_dir is not None
            verified = production_clean_bootstrap_preflight(
                candidate_dir=candidate_dir,
                authorization_path=authorization_path,
                owner_trust_path=owner_trust_path,
                owner_presence_receipt_path=owner_presence_receipt_path,
                home=selected_home,
            )
            _emit(verified.report)
            return
        approval = production_installed_approval(
            mode=mode,
            home=selected_home,
            authority_path=authority_path,
        )
        _emit(
            run_installed_preflight(
                mode,
                selected_home,
                unavailable_production_runner(),
                lan_console,
                approval,
            )
        )
    except typer.Exit:
        raise
    except Exception:
        reason = (
            "trusted_bootstrap_unavailable"
            if mode == "install"
            else "trusted_owner_target_unavailable"
        )
        _emit(
            _unavailable_report(
                mode=mode,
                check_id="trusted_owner_target",
                reason=reason,
            )
        )


__all__ = ("doctor_app",)
