from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Annotated, Final, TextIO

import typer

from tuntun_edge.local_inference.bundle import (
    LocalInferenceBundleError,
    VerifiedLocalInferenceBundle,
    verify_local_inference_bundle,
)
from tuntun_edge.local_inference.materializer import (
    RESULT_SCHEMA_VERSION,
    LocalInferenceMaterializerError,
    MaterializationResult,
    materialize_verified_local_inference_bundle,
)

DEFAULT_INSTALL_ROOT: Final = Path("/opt/tuntun/edge/local-inference")
GENERIC_REJECTION: Final = "local-inference-materializer-rejected"
CONTROL_FLOW_ERRORS: Final = (
    asyncio.CancelledError,
    KeyboardInterrupt,
    SystemExit,
    GeneratorExit,
)
OPERATOR_ERRORS: Final = (
    LocalInferenceBundleError,
    LocalInferenceMaterializerError,
    OSError,
    RuntimeError,
    ValueError,
    TypeError,
)


class UsageError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message

    def show(self, file: TextIO | None = None) -> None:
        stream = sys.stderr if file is None else file
        stream.write("Usage: tuntun-edge local-inference COMMAND [ARGS]...\n")
        stream.write(f"Error: {self.message}\n")


local_inference_app = typer.Typer(no_args_is_help=True, add_completion=False)


@local_inference_app.command("verify-bundle")
def verify_bundle(
    bundle: Annotated[
        Path,
        typer.Option("--bundle", help="Absolute owner-private signed bundle path."),
    ],
    trust_key_sha256: Annotated[
        str,
        typer.Option("--trust-key-sha256", help="Expected Ed25519 trust key digest."),
    ],
) -> None:
    """Verify a pre-signed local-inference bundle without materializing it."""

    try:
        verified = _verify_bundle(bundle, trust_key_sha256)
    except CONTROL_FLOW_ERRORS:
        raise
    except OPERATOR_ERRORS:
        _reject()
    _write_json(_verified_result(verified))


@local_inference_app.command("materialize")
def materialize(
    bundle: Annotated[
        Path,
        typer.Option("--bundle", help="Absolute owner-private signed bundle path."),
    ],
    trust_key_sha256: Annotated[
        str,
        typer.Option("--trust-key-sha256", help="Expected Ed25519 trust key digest."),
    ],
    expect_current_generation: Annotated[
        str,
        typer.Option(
            "--expect-current-generation",
            help="Current installed generation: none for first install, or a positive integer.",
        ),
    ],
    install_root: Annotated[
        Path,
        typer.Option("--install-root", help="Local-inference loader root."),
    ] = DEFAULT_INSTALL_ROOT,
    approve_local_state_mutation: Annotated[
        bool,
        typer.Option("--approve-local-state-mutation", help="Allow local loader root mutation."),
    ] = False,
) -> None:
    """Materialize a verified local-inference bundle into the Edge loader root."""

    if not approve_local_state_mutation:
        raise UsageError("--approve-local-state-mutation is required")
    expected_generation = _parse_expected_generation(expect_current_generation)
    try:
        verified = _verify_bundle(bundle, trust_key_sha256)
        result = materialize_verified_local_inference_bundle(
            verified,
            install_root=install_root,
            expect_current_generation=expected_generation,
        )
    except CONTROL_FLOW_ERRORS:
        raise
    except OPERATOR_ERRORS:
        _reject()
    _write_json(_materialization_result(result))


def _verify_bundle(bundle: Path, trust_key_sha256: str) -> VerifiedLocalInferenceBundle:
    return verify_local_inference_bundle(
        bundle,
        expected_trust_key_sha256=trust_key_sha256,
    )


def _parse_expected_generation(value: str) -> int | None:
    if value == "none":
        return None
    if not value.isascii() or not value.isdecimal():
        raise UsageError("expected current generation must be none or a positive integer")
    generation = int(value)
    if generation < 1:
        raise UsageError("expected current generation must be none or a positive integer")
    return generation


def _verified_result(bundle: VerifiedLocalInferenceBundle) -> dict[str, object]:
    return {
        "generation": bundle.generation,
        "manifest_sha256": bundle.manifest_sha256,
        "materialized": False,
        "model_quality_claim": bundle.materialization_claims["model_quality_claim"],
        "network": bundle.materialization_claims["network"],
        "runtime_loaded": bundle.materialization_claims["runtime_loaded"],
        "schema_version": RESULT_SCHEMA_VERSION,
        "trust_key_sha256": bundle.trust_key_sha256,
    }


def _materialization_result(result: MaterializationResult) -> dict[str, object]:
    return {
        "generation": result.generation,
        "manifest_sha256": result.manifest_sha256,
        "materialized": result.materialized,
        "model_quality_claim": result.model_quality_claim,
        "network": result.network,
        "runtime_loaded": result.runtime_loaded,
        "schema_version": result.schema_version,
        "trust_key_sha256": result.trust_key_sha256,
    }


def _write_json(payload: dict[str, object]) -> None:
    sys.stdout.write(json.dumps(payload, separators=(",", ":"), sort_keys=True))
    sys.stdout.write("\n")


def _reject() -> None:
    typer.echo(GENERIC_REJECTION, err=True)
    raise typer.Exit(code=70)


__all__ = ["local_inference_app"]
