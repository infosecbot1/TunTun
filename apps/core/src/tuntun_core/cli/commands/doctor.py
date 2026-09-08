from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

import typer
from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
from tuntun_core.deploy.host_approval import production_installed_approval
from tuntun_core.deploy.installed_authority import (
    MacOSCommissioningTrustStore,
    MacOSLocalPresenceSigner,
)
from tuntun_core.deploy.preflight import (
    Check,
    PreflightReport,
    run_installed_preflight,
    serialize_content_safe_report,
)
from tuntun_core.deploy.trusted_commands import CommandRunner, TrustedCommandRegistry

doctor_app = typer.Typer(no_args_is_help=True, help="Run installed lifecycle diagnostics.")


@dataclass(frozen=True, slots=True)
class _InstalledManifestLocation:
    release_root: Path
    path: Path


class _InstalledReleaseManifestStore:
    def __init__(self, home: Path) -> None:
        self._home = home

    def current_descriptor_verified_path(self) -> _InstalledManifestLocation:
        release_root = self._home / "Library/Application Support/Tuntun/runtime/current"
        manifest = release_root / "preflight-runtime-manifest.json"
        return _InstalledManifestLocation(release_root=release_root, path=manifest)


@dataclass(frozen=True, slots=True)
class _PreflightProductionContainer:
    commissioning_trust_store: MacOSCommissioningTrustStore
    local_presence_keychain_signer: MacOSLocalPresenceSigner
    installed_release_manifest: _InstalledReleaseManifestStore


def _production_container(home: Path) -> _PreflightProductionContainer:
    provider = MacOSKeychainSecretProvider()
    return _PreflightProductionContainer(
        commissioning_trust_store=MacOSCommissioningTrustStore(provider),
        local_presence_keychain_signer=MacOSLocalPresenceSigner(provider),
        installed_release_manifest=_InstalledReleaseManifestStore(home),
    )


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
    mode: Literal["verify-installed", "upgrade", "repair"],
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
        Literal["verify-installed", "upgrade", "repair"],
        typer.Option("--mode"),
    ] = "verify-installed",
    home: Annotated[Path | None, typer.Option("--home", exists=False, file_okay=False)] = None,
    lan_console: Annotated[bool, typer.Option("--lan-console/--no-lan-console")] = False,
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Run the Phase 1 production qualification preflight."""

    _ = json_output
    selected_home = home or Path.home()
    try:
        container = _production_container(selected_home)
        approval = production_installed_approval(mode=mode, home=selected_home, container=container)
        manifest = container.installed_release_manifest.current_descriptor_verified_path()
        registry = TrustedCommandRegistry.open(
            approval.execution_closure,
            manifest.release_root,
            manifest.path,
            expected_source_policy_sha256=approval.source_policy_sha256,
        )
        try:
            report = run_installed_preflight(
                mode,
                selected_home,
                CommandRunner(registry),
                lan_console,
                approval,
            )
        finally:
            registry.close()
        _emit(report)
    except typer.Exit:
        raise
    except Exception:
        _emit(
            _unavailable_report(
                mode=mode,
                check_id="trusted_owner_target",
                reason="trusted_owner_target_unavailable",
            )
        )


__all__ = ("doctor_app",)
