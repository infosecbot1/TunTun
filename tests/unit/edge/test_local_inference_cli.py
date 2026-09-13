from __future__ import annotations

import inspect
import json
from pathlib import Path
from typing import cast

import pytest
from tuntun_edge.local_inference.materializer import RESULT_SCHEMA_VERSION

from tests.unit.edge.test_local_inference_materializer import build_signed_local_inference_bundle


def _json_stdout(stdout: str) -> dict[str, object]:
    payload = json.loads(stdout)
    assert isinstance(payload, dict)
    return cast(dict[str, object], payload)


def _canonical_stdout(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), sort_keys=True) + "\n"


def test_verify_bundle_cli_prints_canonical_non_materialized_result(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from tuntun_edge.cli.main import main

    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    install_root = tmp_path / "local-inference"

    assert (
        main(
            [
                "local-inference",
                "verify-bundle",
                "--bundle",
                str(bundle_path),
                "--trust-key-sha256",
                expected.trust_key_sha256,
            ]
        )
        == 0
    )

    captured = capsys.readouterr()
    payload = _json_stdout(captured.out)
    assert captured.err == ""
    assert captured.out == _canonical_stdout(payload)
    assert payload == {
        "generation": 7,
        "manifest_sha256": expected.manifest_sha256,
        "materialized": False,
        "model_quality_claim": "not_made",
        "network": "not_used",
        "runtime_loaded": "not_run",
        "schema_version": RESULT_SCHEMA_VERSION,
        "trust_key_sha256": expected.trust_key_sha256,
    }
    assert not install_root.exists()


def test_verify_bundle_cli_rejects_bad_bundle_content_free(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from tuntun_edge.cli.main import main

    bundle_path, _expected = build_signed_local_inference_bundle(tmp_path, generation=7)

    assert (
        main(
            [
                "local-inference",
                "verify-bundle",
                "--bundle",
                str(bundle_path),
                "--trust-key-sha256",
                "0" * 64,
            ]
        )
        == 70
    )

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "local-inference-materializer-rejected\n"


def test_materialize_cli_requires_explicit_mutation_gate(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from tuntun_edge.cli.main import main

    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    install_root = tmp_path / "local-inference"

    assert (
        main(
            [
                "local-inference",
                "materialize",
                "--bundle",
                str(bundle_path),
                "--trust-key-sha256",
                expected.trust_key_sha256,
                "--install-root",
                str(install_root),
                "--expect-current-generation",
                "none",
            ]
        )
        == 65
    )

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Usage:" in captured.err
    assert not install_root.exists()


def test_materialize_cli_first_install_uses_temp_install_root_and_expect_none(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from tuntun_edge.cli.main import main
    from tuntun_edge.local_inference.bundle import verify_local_inference_bundle
    from tuntun_edge.local_inference.materializer import validate_materialized_local_inference_root

    bundle_path, expected = build_signed_local_inference_bundle(tmp_path, generation=7)
    install_root = tmp_path / "local-inference"

    assert (
        main(
            [
                "local-inference",
                "materialize",
                "--bundle",
                str(bundle_path),
                "--trust-key-sha256",
                expected.trust_key_sha256,
                "--install-root",
                str(install_root),
                "--expect-current-generation",
                "none",
                "--approve-local-state-mutation",
            ]
        )
        == 0
    )

    captured = capsys.readouterr()
    payload = _json_stdout(captured.out)
    assert captured.err == ""
    assert captured.out == _canonical_stdout(payload)
    assert payload == {
        "generation": 7,
        "manifest_sha256": expected.manifest_sha256,
        "materialized": True,
        "model_quality_claim": "not_made",
        "network": "not_used",
        "runtime_loaded": "not_run",
        "schema_version": RESULT_SCHEMA_VERSION,
        "trust_key_sha256": expected.trust_key_sha256,
    }
    verified = verify_local_inference_bundle(
        bundle_path,
        expected_trust_key_sha256=expected.trust_key_sha256,
    )
    validate_materialized_local_inference_root(install_root, expected=verified)


def test_materialize_cli_rejects_update_without_expected_generation(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from tuntun_edge.cli.main import main
    from tuntun_edge.local_inference.bundle import verify_local_inference_bundle
    from tuntun_edge.local_inference.materializer import validate_materialized_local_inference_root

    old_dir = tmp_path / "old"
    new_dir = tmp_path / "new"
    old_dir.mkdir(mode=0o700)
    new_dir.mkdir(mode=0o700)
    old_bundle_path, old_expected = build_signed_local_inference_bundle(
        old_dir,
        generation=6,
    )
    new_bundle_path, new_expected = build_signed_local_inference_bundle(
        new_dir,
        generation=7,
    )
    install_root = tmp_path / "local-inference"

    assert (
        main(
            [
                "local-inference",
                "materialize",
                "--bundle",
                str(old_bundle_path),
                "--trust-key-sha256",
                old_expected.trust_key_sha256,
                "--install-root",
                str(install_root),
                "--expect-current-generation",
                "none",
                "--approve-local-state-mutation",
            ]
        )
        == 0
    )
    capsys.readouterr()

    assert (
        main(
            [
                "local-inference",
                "materialize",
                "--bundle",
                str(new_bundle_path),
                "--trust-key-sha256",
                new_expected.trust_key_sha256,
                "--install-root",
                str(install_root),
                "--expect-current-generation",
                "none",
                "--approve-local-state-mutation",
            ]
        )
        == 70
    )

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "local-inference-materializer-rejected\n"
    old_verified = verify_local_inference_bundle(
        old_bundle_path,
        expected_trust_key_sha256=old_expected.trust_key_sha256,
    )
    validate_materialized_local_inference_root(install_root, expected=old_verified)


def test_materialize_cli_never_accepts_signing_or_model_shape_parameters(
    capsys: pytest.CaptureFixture[str],
) -> None:
    from tuntun_edge.cli import local_inference
    from tuntun_edge.cli.main import main

    assert (
        main(
            [
                "local-inference",
                "verify-bundle",
                "--bundle",
                "/tmp/local-inference-bundle.zip",
                "--trust-key-sha256",
                "0" * 64,
                "--private-key",
                "/tmp/key",
            ]
        )
        == 65
    )

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Usage:" in captured.err
    source = inspect.getsource(local_inference)
    for forbidden_option in (
        "--private-key",
        "--signer",
        "--download",
        "--network",
        "--provider",
        "--keychain",
        "--model-id",
        "--backend",
        "--native-runtime",
    ):
        assert forbidden_option not in source
