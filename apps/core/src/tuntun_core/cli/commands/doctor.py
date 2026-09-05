from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

import typer
from tuntun_contracts.base import parse_bounded_json_value
from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
from tuntun_core.deploy.bootstrap_preflight import production_clean_bootstrap_preflight
from tuntun_core.deploy.host_approval import production_installed_approval
from tuntun_core.deploy.preflight import (
    Check,
    PreflightReport,
    run_installed_preflight,
    serialize_content_safe_report,
)
from tuntun_core.deploy.trusted_commands import CommandRunner, TrustedCommandRegistry

doctor_app = typer.Typer(no_args_is_help=True)
OWNER_PIN_SERVICE = "tuntun.trust.owner-authority"
OWNER_PIN_ACCOUNT = "current-v1"


@dataclass(frozen=True, slots=True)
class _CommissioningTrustPin:
    owner_public_key_b64: str
    owner_key_id: str
    authority_generation: int
    opaque_target_id: str


class _MacOSCommissioningTrustStore:
    def __init__(self, provider: MacOSKeychainSecretProvider) -> None:
        self._provider = provider

    def open_current(self, *, service: str, account: str) -> _CommissioningTrustPin:
        if service != OWNER_PIN_SERVICE or account != OWNER_PIN_ACCOUNT:
            raise RuntimeError("trusted owner target unavailable")
        value = parse_bounded_json_value(
            self._provider.get(service, account),
            max_bytes=4096,
            max_depth=4,
            max_containers=16,
            max_structure_tokens=128,
        )
        if not isinstance(value, dict) or set(value) != {
            "owner_public_key_b64",
            "owner_key_id",
            "authority_generation",
            "opaque_target_id",
        }:
            raise RuntimeError("trusted owner target unavailable")
        generation = value["authority_generation"]
        if isinstance(generation, bool) or not isinstance(generation, int):
            raise RuntimeError("trusted owner target unavailable")
        return _CommissioningTrustPin(
            owner_public_key_b64=str(value["owner_public_key_b64"]),
            owner_key_id=str(value["owner_key_id"]),
            authority_generation=generation,
            opaque_target_id=str(value["opaque_target_id"]),
        )


class _MacOSLocalPresenceSigner:
    def public_key_der(self, key_id: str) -> bytes:
        raise RuntimeError("trusted target key unavailable")

    def sign(self, key_id: str, payload: bytes) -> bytes:
        raise RuntimeError("trusted target key unavailable")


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
    commissioning_trust_store: _MacOSCommissioningTrustStore
    local_presence_keychain_signer: _MacOSLocalPresenceSigner
    installed_release_manifest: _InstalledReleaseManifestStore


def _production_container(home: Path) -> _PreflightProductionContainer:
    provider = MacOSKeychainSecretProvider()
    return _PreflightProductionContainer(
        commissioning_trust_store=_MacOSCommissioningTrustStore(provider),
        local_presence_keychain_signer=_MacOSLocalPresenceSigner(),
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
            if (
                authorization_path is None
                or owner_trust_path is None
                or owner_presence_receipt_path is None
            ):
                _emit(
                    _unavailable_report(
                        mode=mode,
                        check_id="trusted_owner_target",
                        reason="bootstrap_authority_paths_missing",
                    )
                )
                return
            assert authorization_path is not None
            assert owner_trust_path is not None
            assert owner_presence_receipt_path is not None
            verified = production_clean_bootstrap_preflight(
                candidate_dir=candidate_dir,
                authorization_path=authorization_path,
                owner_trust_path=owner_trust_path,
                owner_presence_receipt_path=owner_presence_receipt_path,
                home=selected_home,
            )
            _emit(verified.report)
            return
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
