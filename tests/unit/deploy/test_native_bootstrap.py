from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from tuntun_contracts.host_approval import (
    DarwinTrustedExecutionClosure,
    DarwinTrustedSystemExecutableDigests,
)
from tuntun_core.deploy import native_bootstrap
from tuntun_core.deploy.bootstrap_preflight import (
    VerifiedBootstrapApproval,
    VerifiedBootstrapPreflight,
)
from tuntun_core.deploy.native_bootstrap import (
    BootstrapConsumptionClaim,
    CandidateContext,
    NativeBootstrapContext,
    ReleaseCandidateManifest,
    consume_verified_preflight_seal,
    seal_verified_candidate_context,
)
from tuntun_core.deploy.preflight import Check, PreflightReport


def _candidate(tmp_path: Path) -> CandidateContext:
    manifest = ReleaseCandidateManifest(
        schema_version="tuntun.release-candidate.manifest.v1",
        candidate_version="0.1.0-beta.1",
        release_tag="v0.1.0-beta.1",
        candidate_commit="1" * 40,
        candidate_tree="2" * 40,
        source_policy_sha256="3" * 64,
        preflight_runtime_manifest_sha256="4" * 64,
        preflight_runtime_tar_sha256="5" * 64,
    )
    return CandidateContext(
        root=tmp_path / "candidate",
        manifest_path=tmp_path / "candidate/release-manifest.json",
        manifest=manifest,
        manifest_file_sha256="6" * 64,
    )


def _context(tmp_path: Path) -> NativeBootstrapContext:
    return NativeBootstrapContext(
        candidate=_candidate(tmp_path),
        runner=object(),
        claim_dir=tmp_path / "claims",
    )


def _approval() -> VerifiedBootstrapApproval:
    return VerifiedBootstrapApproval(
        target_id="target:opaque-01",
        approval_commitment_sha256="7" * 64,
        source_policy_sha256="3" * 64,
        execution_closure=DarwinTrustedExecutionClosure(
            platform_id="darwin-arm64",
            system_executable_sha256=DarwinTrustedSystemExecutableDigests(
                uname="8" * 64,
                id="8" * 64,
                fdesetup="8" * 64,
                security="8" * 64,
                route="8" * 64,
                ipconfig="8" * 64,
                stat="8" * 64,
                plutil="8" * 64,
                lsof="8" * 64,
            ),
            python_sha256="8" * 64,
            runtime_manifest_sha256="4" * 64,
            preflight_runtime_tar_sha256="5" * 64,
            native_spawn_bridge_sha256="8" * 64,
        ),
        one_use_nonce="nonce:one-use-bootstrap-01",
        candidate_commit="1" * 40,
        candidate_tree="2" * 40,
        candidate_manifest_sha256="6" * 64,
    )


def _report() -> PreflightReport:
    return PreflightReport(
        "tuntun.preflight.v1",
        "install",
        True,
        (Check("trusted_owner_target", True, "ok"),),
        "1" * 40,
        "2" * 40,
        "3" * 64,
        "one_use_bootstrap",
    )


def test_verified_preflight_seal_is_consumed_once_with_durable_claim(
    tmp_path: Path,
) -> None:
    expires_at = datetime.now(UTC) + timedelta(minutes=5)
    seal = seal_verified_candidate_context(
        _context(tmp_path),
        approval=_approval(),
        report=_report(),
        expires_at=expires_at,
    )

    claim = consume_verified_preflight_seal(
        seal,
        installer_id="installer:phase1-task2",
    )

    assert type(claim) is BootstrapConsumptionClaim
    assert claim.one_use_nonce == "nonce:one-use-bootstrap-01"
    assert claim.claim_path.is_file()
    with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
        consume_verified_preflight_seal(
            seal,
            installer_id="installer:phase1-task2",
        )


def test_existing_nonce_claim_blocks_replay_before_install_mutation(tmp_path: Path) -> None:
    expires_at = datetime.now(UTC) + timedelta(minutes=5)
    first = seal_verified_candidate_context(
        _context(tmp_path),
        approval=_approval(),
        report=_report(),
        expires_at=expires_at,
    )
    second = seal_verified_candidate_context(
        _context(tmp_path),
        approval=_approval(),
        report=_report(),
        expires_at=expires_at,
    )
    consume_verified_preflight_seal(
        first,
        installer_id="installer:phase1-task2",
    )

    with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
        consume_verified_preflight_seal(
            second,
            installer_id="installer:phase1-task2",
        )


def test_python_caller_cannot_construct_native_preflight_seal(
    tmp_path: Path,
) -> None:
    with pytest.raises((RuntimeError, TypeError), match="trusted bootstrap unavailable|native"):
        native_bootstrap.VerificationSeal(
            candidate_root=tmp_path / "candidate",
            candidate_version="0.1.0-beta.1",
            release_tag="v0.1.0-beta.1",
            candidate_commit="1" * 40,
            candidate_tree="2" * 40,
            candidate_manifest_sha256="6" * 64,
            claim_dir=tmp_path / "claims",
            source_policy_sha256="3" * 64,
            preflight_runtime_manifest_sha256="4" * 64,
            preflight_runtime_tar_sha256="5" * 64,
            target_id="target:opaque-01",
            one_use_nonce="nonce:one-use-bootstrap-01",
            approval_commitment_sha256="7" * 64,
            report_sha256="8" * 64,
            expires_at=datetime.now(UTC) + timedelta(minutes=5),
            _authority=getattr(native_bootstrap, "_SEAL_AUTHORITY", object()),
        )


def test_caller_created_verified_preflight_wrapper_cannot_be_consumed(
    tmp_path: Path,
) -> None:
    seal = seal_verified_candidate_context(
        _context(tmp_path),
        approval=_approval(),
        report=_report(),
        expires_at=datetime.now(UTC) + timedelta(minutes=5),
    )

    with pytest.raises((RuntimeError, TypeError), match="trusted bootstrap unavailable|native"):
        VerifiedBootstrapPreflight(
            report=_report(),
            approval=_approval(),
            candidate=_candidate(tmp_path),
            verification_seal=seal,
        )


def test_candidate_manifest_requires_beta_identity(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    (candidate / "release-manifest.json").write_text(
        '{"candidate_commit":"1111111111111111111111111111111111111111",'
        '"candidate_tree":"2222222222222222222222222222222222222222",'
        '"preflight_runtime_manifest_sha256":"4444444444444444444444444444444444444444444444444444444444444444",'
        '"preflight_runtime_tar_sha256":"5555555555555555555555555555555555555555555555555555555555555555",'
        '"schema_version":"tuntun.release-candidate.manifest.v1",'
        '"source_policy_sha256":"3333333333333333333333333333333333333333333333333333333333333333"}'
    )

    with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
        native_bootstrap.read_candidate_manifest(candidate)


def test_native_bootstrap_source_has_descriptor_handoff_path() -> None:
    source = Path("native/preflight-bootstrap/main.c").read_text()

    for token in (
        "openat",
        "O_NOFOLLOW",
        "release-manifest.json",
        "--native-bootstrap-context-fd",
        "execvp",
        "-I",
        "-S",
    ):
        assert token in source
    assert "return 78;" not in source
