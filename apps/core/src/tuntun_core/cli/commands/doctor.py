from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

import typer
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_contracts.base import parse_bounded_json_value
from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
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
TARGET_KEY_PRIVATE_SERVICE = "tuntun.local-presence.target-private-key"
TARGET_KEY_PUBLIC_SERVICE = "tuntun.local-presence.target-public-key"


@dataclass(frozen=True, slots=True)
class _CommissioningTrustPin:
    owner_public_key_b64: str
    owner_key_id: str
    authority_generation: int
    opaque_target_id: str


class _MacOSCommissioningTrustStore:
    def __init__(self, provider: object) -> None:
        self._provider = provider

    def open_current(self, *, service: str, account: str) -> _CommissioningTrustPin:
        if service != OWNER_PIN_SERVICE or account != OWNER_PIN_ACCOUNT:
            raise RuntimeError("trusted owner target unavailable")
        getter = getattr(self._provider, "get", None)
        if not callable(getter):
            raise RuntimeError("trusted owner target unavailable")
        value = parse_bounded_json_value(
            getter(service, account),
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
    KEY_ID = "tuntun.local-presence.target-signing.v1"

    def __init__(self, provider: object) -> None:
        self._provider = provider

    def _get_bytes(self, service: str, account: str) -> bytes:
        getter = getattr(self._provider, "get", None)
        if not callable(getter):
            raise RuntimeError("trusted target key unavailable")
        value = getter(service, account)
        if type(value) is not bytes:
            raise RuntimeError("trusted target key unavailable")
        return value

    def public_key_der(self, key_id: str) -> bytes:
        if key_id != self.KEY_ID:
            raise RuntimeError("trusted target key unavailable")
        try:
            raw = self._get_bytes(TARGET_KEY_PUBLIC_SERVICE, key_id)
            public = serialization.load_der_public_key(raw)
            if not isinstance(public, ec.EllipticCurvePublicKey) or not isinstance(
                public.curve,
                ec.SECP256R1,
            ):
                raise RuntimeError
            return raw
        except Exception:
            raise RuntimeError("trusted target key unavailable") from None

    def sign(self, key_id: str, payload: bytes) -> bytes:
        if key_id != self.KEY_ID or type(payload) is not bytes:
            raise RuntimeError("trusted target key unavailable")
        try:
            raw = self._get_bytes(TARGET_KEY_PRIVATE_SERVICE, key_id)
            private = serialization.load_pem_private_key(raw, password=None)
            if not isinstance(private, ec.EllipticCurvePrivateKey) or not isinstance(
                private.curve,
                ec.SECP256R1,
            ):
                raise RuntimeError
            return private.sign(payload, ec.ECDSA(hashes.SHA256()))
        except Exception:
            raise RuntimeError("trusted target key unavailable") from None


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
        local_presence_keychain_signer=_MacOSLocalPresenceSigner(provider),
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
) -> None:
    """Run the Phase 1 production qualification preflight."""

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
