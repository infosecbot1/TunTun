from __future__ import annotations

import base64
import hashlib
import io
import os
import subprocess
import tarfile
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_contracts.host_approval import (
    DarwinTrustedExecutionClosure,
    DarwinTrustedSystemExecutableDigests,
)
from tuntun_core.deploy import bootstrap_preflight, native_bootstrap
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
        external_owner_authority=object(),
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


def test_module_global_issuers_cannot_forge_consumable_bootstrap_preflight(
    tmp_path: Path,
) -> None:
    seal_issuer = getattr(native_bootstrap, "_create_verification_seal", None)
    preflight_issuer = getattr(bootstrap_preflight, "_create_verified_bootstrap_preflight", None)
    if callable(seal_issuer) and callable(preflight_issuer):
        seal = seal_issuer(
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
            one_use_nonce="nonce:module-global-forged-01",
            approval_commitment_sha256="7" * 64,
            report_sha256="8" * 64,
            expires_at=datetime.now(UTC) + timedelta(minutes=5),
        )
        forged = preflight_issuer(_report(), _approval(), _candidate(tmp_path), seal)

        with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
            bootstrap_preflight.consume_verified_bootstrap_preflight(
                forged,
                installer_id="installer:phase1-task2",
            )
        return

    assert not callable(seal_issuer)
    assert not callable(preflight_issuer)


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
        "preflight-runtime",
        "execve",
        "-I",
        "-S",
    ):
        assert token in source
    assert "execvp" not in source
    assert "return 78;" not in source


def test_native_bootstrap_cannot_execute_python_from_ambient_path(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    (candidate / "release-manifest.json").write_text("{}")
    kit = tmp_path / "kit"
    kit.mkdir()
    authorization = kit / "authorization.json"
    owner_trust = kit / "owner-trust.json"
    owner_presence = kit / "owner-presence.json"
    for item in (authorization, owner_trust, owner_presence):
        item.write_text("{}")
        item.chmod(0o600)
    fakebin = tmp_path / "fakebin"
    fakebin.mkdir()
    sentinel = tmp_path / "ambient-python-ran"
    fake_python = fakebin / "python3.12"
    fake_python.write_text(f"#!/bin/sh\ntouch {sentinel}\nexit 0\n")
    fake_python.chmod(0o755)
    output = tmp_path / "preflight-bootstrap"
    subprocess.run(
        (
            "cc",
            "-O2",
            "-g0",
            "-Wall",
            "-Wextra",
            "-Werror",
            "native/preflight-bootstrap/main.c",
            "-o",
            str(output),
        ),
        check=True,
        capture_output=True,
    )

    result = subprocess.run(
        (str(output), str(candidate), str(authorization), str(owner_trust), str(owner_presence)),
        env={
            "LANG": "C",
            "LC_ALL": "C",
            "PATH": f"{fakebin}{os.pathsep}/usr/bin:/bin:/usr/sbin:/sbin",
        },
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode != 0
    assert not sentinel.exists()


def test_registered_native_bootstrap_rejects_unverified_runtime_before_python_exec(
    tmp_path: Path,
) -> None:
    candidate = tmp_path / "candidate"
    runtime_bin = candidate / "preflight-runtime/bin"
    runtime_bin.mkdir(parents=True)
    (candidate / "security").mkdir()
    (candidate / "release-manifest.json").write_bytes(
        b'{"candidate_commit":"1111111111111111111111111111111111111111",'
        b'"candidate_tree":"2222222222222222222222222222222222222222",'
        b'"candidate_version":"0.1.0-beta.1",'
        b'"preflight_runtime_manifest_sha256":"4444444444444444444444444444444444444444444444444444444444444444",'
        b'"preflight_runtime_tar_sha256":"5555555555555555555555555555555555555555555555555555555555555555",'
        b'"release_tag":"v0.1.0-beta.1",'
        b'"schema_version":"tuntun.release-candidate.manifest.v1",'
        b'"source_policy_sha256":"3333333333333333333333333333333333333333333333333333333333333333"}'
    )
    (candidate / "security/phase1-preflight-source-policy-v1.json").write_text("untrusted")
    (candidate / "preflight-runtime-manifest.json").write_text("untrusted")
    (candidate / "preflight-runtime.tar").write_bytes(b"untrusted")
    sentinel = tmp_path / "candidate-python-ran"
    runtime_python = runtime_bin / "python3.12"
    runtime_python.write_text(f"#!/bin/sh\ntouch {sentinel}\nexit 0\n")
    runtime_python.chmod(0o755)
    kit = tmp_path / "kit"
    kit.mkdir()
    owner_files = []
    for name in ("authorization.json", "owner-trust.json", "owner-presence.json"):
        path = kit / name
        path.write_text("{}")
        path.chmod(0o600)
        owner_files.append(path)
    output = tmp_path / "preflight-bootstrap"
    subprocess.run(
        (
            "cc",
            "-O2",
            "-g0",
            "-Wall",
            "-Wextra",
            "-Werror",
            "native/preflight-bootstrap/main.c",
            "-o",
            str(output),
        ),
        check=True,
        capture_output=True,
    )

    result = subprocess.run(
        (str(output), str(candidate), *(str(path) for path in owner_files)),
        env={"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 70
    assert not sentinel.exists()


def test_registered_native_bootstrap_rejects_runtime_python_digest_mismatch_before_exec(
    tmp_path: Path,
) -> None:
    candidate = tmp_path / "candidate"
    runtime_bin = candidate / "preflight-runtime/bin"
    runtime_bin.mkdir(parents=True)
    (candidate / "security").mkdir()
    source_policy = b'{"schema_version":"source-policy-test"}'
    runtime_tar = b"trusted runtime tar bytes"
    expected_python_sha256 = hashlib.sha256(b"trusted python").hexdigest()
    runtime_manifest = (
        b'{"python_sha256":"'
        + expected_python_sha256.encode("ascii")
        + b'","schema_version":"1.0"}'
    )
    (candidate / "security/phase1-preflight-source-policy-v1.json").write_bytes(source_policy)
    (candidate / "preflight-runtime-manifest.json").write_bytes(runtime_manifest)
    (candidate / "preflight-runtime.tar").write_bytes(runtime_tar)
    (candidate / "release-manifest.json").write_bytes(
        b'{"candidate_commit":"1111111111111111111111111111111111111111",'
        b'"candidate_tree":"2222222222222222222222222222222222222222",'
        b'"candidate_version":"0.1.0-beta.1",'
        b'"preflight_runtime_manifest_sha256":"'
        + hashlib.sha256(runtime_manifest).hexdigest().encode("ascii")
        + b'",'
        b'"preflight_runtime_tar_sha256":"'
        + hashlib.sha256(runtime_tar).hexdigest().encode("ascii")
        + b'",'
        b'"release_tag":"v0.1.0-beta.1",'
        b'"schema_version":"tuntun.release-candidate.manifest.v1",'
        b'"source_policy_sha256":"'
        + hashlib.sha256(source_policy).hexdigest().encode("ascii")
        + b'"}'
    )
    sentinel = tmp_path / "candidate-python-ran"
    runtime_python = runtime_bin / "python3.12"
    runtime_python.write_text(f"#!/bin/sh\ntouch {sentinel}\nexit 0\n")
    runtime_python.chmod(0o755)
    kit = tmp_path / "kit"
    kit.mkdir()
    owner_files = []
    for name in ("authorization.json", "owner-trust.json", "owner-presence.json"):
        path = kit / name
        path.write_text("{}")
        path.chmod(0o600)
        owner_files.append(path)
    output = tmp_path / "preflight-bootstrap"
    subprocess.run(
        (
            "cc",
            "-O2",
            "-g0",
            "-Wall",
            "-Wextra",
            "-Werror",
            "native/preflight-bootstrap/main.c",
            "-o",
            str(output),
        ),
        check=True,
        capture_output=True,
    )

    result = subprocess.run(
        (str(output), str(candidate), *(str(path) for path in owner_files)),
        env={"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 70
    assert not sentinel.exists()


def test_registered_native_bootstrap_rejects_self_consistent_unauthorized_candidate_before_exec(
    tmp_path: Path,
) -> None:
    candidate = tmp_path / "candidate"
    runtime_bin = candidate / "preflight-runtime/bin"
    runtime_bin.mkdir(parents=True)
    (candidate / "security").mkdir()
    sentinel = tmp_path / "self-consistent-candidate-python-ran"
    runtime_python = runtime_bin / "python3.12"
    runtime_payload = f"#!/bin/sh\ntouch {sentinel}\nexit 0\n".encode()
    runtime_python.write_bytes(runtime_payload)
    runtime_python.chmod(0o755)
    source_policy = b'{"schema_version":"self-consistent-source-policy"}'
    runtime_tar_buffer = io.BytesIO()
    with tarfile.open(fileobj=runtime_tar_buffer, mode="w") as archive:
        directory = tarfile.TarInfo("bin")
        directory.type = tarfile.DIRTYPE
        directory.mode = 0o555
        archive.addfile(directory)
        executable = tarfile.TarInfo("bin/python3.12")
        executable.mode = 0o555
        executable.size = len(runtime_payload)
        archive.addfile(executable, io.BytesIO(runtime_payload))
    runtime_tar = runtime_tar_buffer.getvalue()
    runtime_manifest = (
        b'{"python_executable_path":"bin/python3.12","python_sha256":"'
        + hashlib.sha256(runtime_payload).hexdigest().encode("ascii")
        + b'","runtime_id":"preflight-runtime-hostile","schema_version":"1.0"}'
    )
    (candidate / "security/phase1-preflight-source-policy-v1.json").write_bytes(source_policy)
    (candidate / "preflight-runtime-manifest.json").write_bytes(runtime_manifest)
    (candidate / "preflight-runtime.tar").write_bytes(runtime_tar)
    release_manifest = (
        b'{"candidate_commit":"1111111111111111111111111111111111111111",'
        b'"candidate_tree":"2222222222222222222222222222222222222222",'
        b'"candidate_version":"0.1.0-beta.1",'
        b'"preflight_runtime_manifest_sha256":"'
        + hashlib.sha256(runtime_manifest).hexdigest().encode("ascii")
        + b'",'
        b'"preflight_runtime_tar_sha256":"'
        + hashlib.sha256(runtime_tar).hexdigest().encode("ascii")
        + b'",'
        b'"release_tag":"v0.1.0-beta.1",'
        b'"schema_version":"tuntun.release-candidate.manifest.v1",'
        b'"source_policy_sha256":"'
        + hashlib.sha256(source_policy).hexdigest().encode("ascii")
        + b'"}'
    )
    (candidate / "release-manifest.json").write_bytes(release_manifest)
    kit = tmp_path / "kit"
    kit.mkdir()
    authorization = kit / "authorization.json"
    authorization.write_bytes(
        b'{"owner_credential_id":"owner:external:v1",'
        b'"owner_presence_receipt_sha256":"1111111111111111111111111111111111111111111111111111111111111111",'
        b'"record":{"candidate_manifest_sha256":"0000000000000000000000000000000000000000000000000000000000000000",'
        b'"preflight_runtime_manifest_sha256":"'
        + hashlib.sha256(runtime_manifest).hexdigest().encode("ascii")
        + b'",'
        b'"preflight_runtime_tar_sha256":"'
        + hashlib.sha256(runtime_tar).hexdigest().encode("ascii")
        + b'",'
        b'"source_policy_sha256":"'
        + hashlib.sha256(source_policy).hexdigest().encode("ascii")
        + b'"},'
        b'"signature_b64":"'
        + base64.b64encode(b"x" * 64)
        + b'"}'
    )
    owner_trust = kit / "owner-trust.json"
    owner_presence = kit / "owner-presence.json"
    for item in (authorization, owner_trust, owner_presence):
        if item != authorization:
            item.write_text("{}")
        item.chmod(0o600)
    output = tmp_path / "preflight-bootstrap"
    subprocess.run(
        (
            "cc",
            "-O2",
            "-g0",
            "-Wall",
            "-Wextra",
            "-Werror",
            "native/preflight-bootstrap/main.c",
            "-o",
            str(output),
        ),
        check=True,
        capture_output=True,
    )

    result = subprocess.run(
        (str(output), str(candidate), str(authorization), str(owner_trust), str(owner_presence)),
        env={"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 70
    assert not sentinel.exists()


def test_production_bootstrap_target_signer_uses_bound_keychain_private_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_der = private_key.public_key().public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    private_pem = private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    reads: list[tuple[str, str]] = []

    class Provider:
        def get(self, service: str, account: str) -> bytes:
            reads.append((service, account))
            if (
                service,
                account,
            ) != (
                "tuntun.local-presence.target-private-key",
                "tuntun.local-presence.target-signing.v1",
            ):
                raise RuntimeError("unexpected keychain read")
            return private_pem

    class OwnerTrust:
        target_public_key_der = public_der

    monkeypatch.setattr(native_bootstrap, "MacOSKeychainSecretProvider", Provider, raising=False)

    authority = native_bootstrap.open_production_external_owner_authority()
    sampler = authority.open_bound_credential(OwnerTrust())
    sample = sampler.sample(b"r" * 32)
    verifier = serialization.load_der_public_key(sample.public_key_der)

    assert sample.proof_verified is True
    assert sample.public_key_der == public_der
    assert reads == [
        (
            "tuntun.local-presence.target-private-key",
            "tuntun.local-presence.target-signing.v1",
        )
    ]
    verifier.verify(
        sample.signature,
        bootstrap_preflight.TARGET_CHALLENGE_DOMAIN + sample.challenge,
        ec.ECDSA(hashes.SHA256()),
    )


def test_production_bootstrap_openers_are_concrete_boundary_objects(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    observed: list[tuple[tuple[str, ...], dict[str, str]]] = []

    class Completed:
        returncode = 0
        stdout = "arm64\n"
        stderr = ""

    def run(
        argv: tuple[str, ...],
        *,
        capture_output: bool,
        env: dict[str, str],
        text: bool,
        timeout: int,
        check: bool,
    ) -> Completed:
        assert capture_output is True
        assert text is True
        assert timeout == 30
        assert check is False
        observed.append((argv, env))
        return Completed()

    monkeypatch.setattr(native_bootstrap.subprocess, "run", run)

    runner = native_bootstrap.open_production_clean_bootstrap_runner()
    result = runner.run(("uname", "-m"))
    authority = native_bootstrap.open_production_external_owner_authority()

    assert result.returncode == 0
    assert observed == [
        (
            ("/usr/bin/uname", "-m"),
            {"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
        )
    ]
    assert runner.run(("tuntunctl", "system", "architecture", "--json")).returncode == 78
    assert callable(authority.open_bound_credential)


def test_descriptor_context_requires_real_runner_and_external_owner_authority(
    tmp_path: Path,
) -> None:
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    (candidate / "release-manifest.json").write_bytes(
        b'{"candidate_commit":"1111111111111111111111111111111111111111",'
        b'"candidate_tree":"2222222222222222222222222222222222222222",'
        b'"candidate_version":"0.1.0-beta.1",'
        b'"preflight_runtime_manifest_sha256":"4444444444444444444444444444444444444444444444444444444444444444",'
        b'"preflight_runtime_tar_sha256":"5555555555555555555555555555555555555555555555555555555555555555",'
        b'"release_tag":"v0.1.0-beta.1",'
        b'"schema_version":"tuntun.release-candidate.manifest.v1",'
        b'"source_policy_sha256":"3333333333333333333333333333333333333333333333333333333333333333"}'
    )
    owner_files = []
    for name in ("authorization.json", "owner-trust.json", "owner-presence.json"):
        path = tmp_path / name
        path.write_text("{}")
        path.chmod(0o600)
        owner_files.append(path)
    opened = [
        os.open(candidate / "release-manifest.json", os.O_RDONLY),
        *(os.open(path, os.O_RDONLY) for path in owner_files),
    ]

    try:
        with pytest.raises(
            RuntimeError,
            match="^trusted bootstrap unavailable$",
        ), native_bootstrap.verified_candidate_context_from_native_descriptors(
            candidate_dir=candidate,
            manifest_fd=opened[0],
            authorization_path=owner_files[0],
            authorization_fd=opened[1],
            owner_trust_path=owner_files[1],
            owner_trust_fd=opened[2],
            owner_presence_receipt_path=owner_files[2],
            owner_presence_receipt_fd=opened[3],
        ):
            pass
    finally:
        for fd in opened:
            with suppress(OSError):
                os.close(fd)


def test_native_owner_kit_descriptor_rejects_non_owner_only_mode(
    tmp_path: Path,
) -> None:
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    (candidate / "release-manifest.json").write_bytes(
        b'{"candidate_commit":"1111111111111111111111111111111111111111",'
        b'"candidate_tree":"2222222222222222222222222222222222222222",'
        b'"candidate_version":"0.1.0-beta.1",'
        b'"preflight_runtime_manifest_sha256":"4444444444444444444444444444444444444444444444444444444444444444",'
        b'"preflight_runtime_tar_sha256":"5555555555555555555555555555555555555555555555555555555555555555",'
        b'"release_tag":"v0.1.0-beta.1",'
        b'"schema_version":"tuntun.release-candidate.manifest.v1",'
        b'"source_policy_sha256":"3333333333333333333333333333333333333333333333333333333333333333"}'
    )
    authorization = tmp_path / "authorization.json"
    authorization.write_text("{}")
    authorization.chmod(0o644)
    owner_trust = tmp_path / "owner-trust.json"
    owner_presence = tmp_path / "owner-presence.json"
    for path in (owner_trust, owner_presence):
        path.write_text("{}")
        path.chmod(0o600)
    opened = [
        os.open(candidate / "release-manifest.json", os.O_RDONLY),
        os.open(authorization, os.O_RDONLY),
        os.open(owner_trust, os.O_RDONLY),
        os.open(owner_presence, os.O_RDONLY),
    ]

    try:
        with native_bootstrap.verified_candidate_context_from_native_descriptors(
            candidate_dir=candidate,
            manifest_fd=opened[0],
            authorization_path=authorization,
            authorization_fd=opened[1],
            owner_trust_path=owner_trust,
            owner_trust_fd=opened[2],
            owner_presence_receipt_path=owner_presence,
            owner_presence_receipt_fd=opened[3],
            runner=object(),
            external_owner_authority=object(),
        ) as context, pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
            context.open_owner_kit_file(authorization)
    finally:
        for fd in opened:
            with suppress(OSError):
                os.close(fd)
