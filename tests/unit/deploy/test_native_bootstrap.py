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
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.bootstrap_authorization import (
    BootstrapAuthorizationRecord,
    SignedBootstrapAuthorization,
)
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
from tuntun_core.deploy.preflight import Check, PreflightReport, approval_commitment_sha256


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


def _compile_native_preflight_bootstrap(
    tmp_path: Path,
    *,
    allow_unprivileged_materialization: bool = False,
) -> Path:
    output = tmp_path / "preflight-bootstrap"
    cflags = (
        ("-DTUNTUN_NATIVE_BOOTSTRAP_TEST_ALLOW_UNPRIVILEGED_MATERIALIZATION=1",)
        if allow_unprivileged_materialization
        else ()
    )
    subprocess.run(
        (
            "cc",
            "-O2",
            "-g0",
            "-Wall",
            "-Wextra",
            "-Werror",
            *cflags,
            "native/preflight-bootstrap/main.c",
            "-o",
            str(output),
        ),
        check=True,
        capture_output=True,
    )
    return output


def _native_runtime_tar_bytes(
    runtime_payload: bytes,
    *,
    attack_member: str | None = None,
    outside_marker: str = "native-bootstrap-outside-write",
) -> bytes:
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
        if attack_member == "unexpected":
            unexpected = tarfile.TarInfo("unexpected.txt")
            unexpected.mode = 0o444
            unexpected_payload = b"should-not-extract"
            unexpected.size = len(unexpected_payload)
            archive.addfile(unexpected, io.BytesIO(unexpected_payload))
        elif attack_member == "traversal":
            traversal = tarfile.TarInfo(f"../{outside_marker}")
            traversal.mode = 0o444
            traversal_payload = b"outside"
            traversal.size = len(traversal_payload)
            archive.addfile(traversal, io.BytesIO(traversal_payload))
        elif attack_member == "symlink":
            link = tarfile.TarInfo("bin/python-alias")
            link.type = tarfile.SYMTYPE
            link.mode = 0o777
            link.linkname = "/tmp/native-bootstrap-symlink-target"
            archive.addfile(link)
        elif attack_member == "hardlink":
            link = tarfile.TarInfo("bin/python-hardlink")
            link.type = tarfile.LNKTYPE
            link.mode = 0o555
            link.linkname = "bin/python3.12"
            archive.addfile(link)
        elif attack_member == "device":
            device = tarfile.TarInfo("bin/python-device")
            device.type = tarfile.CHRTYPE
            device.mode = 0o444
            device.devmajor = 1
            device.devminor = 3
            archive.addfile(device)
    return runtime_tar_buffer.getvalue()


def _native_authorized_bootstrap_kit(
    tmp_path: Path,
    *,
    runtime_payload: bytes,
    candidate_runtime_payload: bytes | None = None,
    forged_signature: bool = False,
    unsigned_top_level_digest_bindings: bool = False,
    attack_member: str | None = None,
    outside_marker: str = "native-bootstrap-outside-write",
    missing_target_proof: bool = False,
    invalid_target_proof_signature: bool = False,
    invalid_owner_presence_signature: bool = False,
) -> dict[str, Path]:
    candidate = tmp_path / "candidate"
    runtime_bin = candidate / "preflight-runtime/bin"
    runtime_bin.mkdir(parents=True)
    (candidate / "security").mkdir()
    candidate_python = runtime_bin / "python3.12"
    candidate_python.write_bytes(candidate_runtime_payload or runtime_payload)
    candidate_python.chmod(0o755)

    source_policy = canonical_mapping_bytes({"schema_version": "self-consistent-source-policy"})
    runtime_tar = _native_runtime_tar_bytes(
        runtime_payload,
        attack_member=attack_member,
        outside_marker=outside_marker,
    )
    runtime_manifest = canonical_mapping_bytes(
        {
            "files": (
                {
                    "kind": "directory",
                    "mode": 0o555,
                    "path": "bin",
                    "sha256": "0" * 64,
                    "size": 0,
                },
                {
                    "kind": "regular",
                    "mode": 0o555,
                    "path": "bin/python3.12",
                    "sha256": hashlib.sha256(runtime_payload).hexdigest(),
                    "size": len(runtime_payload),
                },
            ),
            "python_executable_path": "bin/python3.12",
            "python_sha256": hashlib.sha256(runtime_payload).hexdigest(),
            "runtime_id": "preflight-runtime-hostile",
            "schema_version": "1.0",
        }
    )
    (candidate / "security/phase1-preflight-source-policy-v1.json").write_bytes(source_policy)
    (candidate / "preflight-runtime-manifest.json").write_bytes(runtime_manifest)
    (candidate / "preflight-runtime.tar").write_bytes(runtime_tar)
    release_manifest = canonical_mapping_bytes(
        {
            "candidate_commit": "1" * 40,
            "candidate_tree": "2" * 40,
            "candidate_version": "0.1.0-beta.1",
            "preflight_runtime_manifest_sha256": hashlib.sha256(runtime_manifest).hexdigest(),
            "preflight_runtime_tar_sha256": hashlib.sha256(runtime_tar).hexdigest(),
            "release_tag": "v0.1.0-beta.1",
            "schema_version": "tuntun.release-candidate.manifest.v1",
            "source_policy_sha256": hashlib.sha256(source_policy).hexdigest(),
        }
    )
    (candidate / "release-manifest.json").write_bytes(release_manifest)

    owner_private = Ed25519PrivateKey.generate()
    owner_public = owner_private.public_key().public_bytes(
        serialization.Encoding.Raw,
        serialization.PublicFormat.Raw,
    )
    target_private = ec.generate_private_key(ec.SECP256R1())
    target_public_der = target_private.public_key().public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    execution_closure = DarwinTrustedExecutionClosure(
        platform_id="darwin-x86_64",
        system_executable_sha256=DarwinTrustedSystemExecutableDigests(
            uname="0" * 64,
            id="0" * 64,
            fdesetup="0" * 64,
            security="0" * 64,
            route="0" * 64,
            ipconfig="0" * 64,
            stat="0" * 64,
            plutil="0" * 64,
            lsof="0" * 64,
        ),
        python_sha256=hashlib.sha256(runtime_payload).hexdigest(),
        runtime_manifest_sha256=hashlib.sha256(runtime_manifest).hexdigest(),
        preflight_runtime_tar_sha256=hashlib.sha256(runtime_tar).hexdigest(),
        native_spawn_bridge_sha256="3" * 64,
    )
    candidate_manifest_sha256 = hashlib.sha256(release_manifest).hexdigest()
    record_candidate_manifest_sha256 = (
        "0" * 64 if unsigned_top_level_digest_bindings else candidate_manifest_sha256
    )
    record_source_policy_sha256 = (
        "0" * 64
        if unsigned_top_level_digest_bindings
        else hashlib.sha256(source_policy).hexdigest()
    )
    commitment = approval_commitment_sha256(
        authority_kind="one_use_bootstrap",
        target_id="target:opaque-01",
        candidate_commit="1" * 40,
        candidate_tree="2" * 40,
        candidate_manifest_sha256=record_candidate_manifest_sha256,
        source_policy_sha256=record_source_policy_sha256,
        execution_closure=execution_closure,
    )
    record = BootstrapAuthorizationRecord(
        schema_version="1.0",
        purpose="phase1.household-core.bootstrap.v1",
        candidate_version="0.1.0-beta.1",
        release_tag="v0.1.0-beta.1",
        authority_generation=7,
        target_id="target:opaque-01",
        target_public_key_sha256=hashlib.sha256(target_public_der).hexdigest(),
        candidate_commit="1" * 40,
        candidate_tree="2" * 40,
        candidate_manifest_sha256=record_candidate_manifest_sha256,
        source_policy_sha256=record_source_policy_sha256,
        preflight_runtime_manifest_sha256=hashlib.sha256(runtime_manifest).hexdigest(),
        preflight_runtime_tar_sha256=hashlib.sha256(runtime_tar).hexdigest(),
        approval_commitment_sha256=commitment,
        execution_closure=execution_closure,
        one_use_nonce="nonce:synthetic-bootstrap-01",
        valid_from=datetime.now(UTC) - timedelta(minutes=1),
        valid_until=datetime.now(UTC) + timedelta(minutes=10),
    )
    authorization_record_sha256 = hashlib.sha256(canonical_bytes(record)).hexdigest()
    target_proof_challenge = b"native-target-proof-challenge001"
    target_proof_signature = target_private.sign(
        bootstrap_preflight.TARGET_CHALLENGE_DOMAIN
        + canonical_mapping_bytes(
            {
                "authorization_record_sha256": authorization_record_sha256,
                "challenge_b64": base64.b64encode(target_proof_challenge).decode("ascii"),
                "owner_credential_id": "owner:external:v1",
                "schema_version": "tuntun.bootstrap-target-proof.v1",
                "target_id": "target:opaque-01",
                "target_public_key_sha256": hashlib.sha256(target_public_der).hexdigest(),
            }
        ),
        ec.ECDSA(hashes.SHA256()),
    )
    if invalid_target_proof_signature:
        target_proof_signature = b"x" * 72
    owner_presence_body = (
        {}
        if missing_target_proof
        else {
            "schema_version": "1.0",
            "owner_credential_id": "owner:external:v1",
            "target_id": "target:opaque-01",
            "authorization_record_sha256": authorization_record_sha256,
            "owner_public_key_sha256": hashlib.sha256(owner_public).hexdigest(),
            "target_proof_challenge_b64": base64.b64encode(target_proof_challenge).decode(
                "ascii"
            ),
            "target_proof_signature_b64": base64.b64encode(target_proof_signature).decode(
                "ascii"
            ),
            "authorized": True,
            "verified_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        }
    )
    owner_presence_body_bytes = canonical_mapping_bytes(owner_presence_body)
    owner_presence_digest = hashlib.sha256(owner_presence_body_bytes).hexdigest()
    owner_presence_signature = (
        b"y" * 64
        if invalid_owner_presence_signature
        else owner_private.sign(
            bootstrap_preflight.OWNER_PRESENCE_DOMAIN + owner_presence_body_bytes
        )
    )
    signature = (
        b"x" * 64
        if forged_signature
        else owner_private.sign(b"tuntun:bootstrap-authorization:v1\0" + canonical_bytes(record))
    )
    kit = tmp_path / "kit"
    kit.mkdir()
    authorization = kit / "authorization.json"
    if unsigned_top_level_digest_bindings:
        authorization.write_bytes(
            b'{"candidate_manifest_sha256":"'
            + candidate_manifest_sha256.encode("ascii")
            + b'","owner_credential_id":"owner:external:v1",'
            b'"owner_presence_receipt_sha256":"'
            + owner_presence_digest.encode("ascii")
            + b'","preflight_runtime_manifest_sha256":"'
            + hashlib.sha256(runtime_manifest).hexdigest().encode("ascii")
            + b'","preflight_runtime_tar_sha256":"'
            + hashlib.sha256(runtime_tar).hexdigest().encode("ascii")
            + b'","source_policy_sha256":"'
            + hashlib.sha256(source_policy).hexdigest().encode("ascii")
            + b'","record":'
            + canonical_bytes(record)
            + b',"signature_b64":"'
            + base64.b64encode(signature)
            + b'"}'
        )
    else:
        authorization.write_bytes(
            canonical_bytes(
                SignedBootstrapAuthorization(
                    record=record,
                    owner_credential_id="owner:external:v1",
                    owner_presence_receipt_sha256=owner_presence_digest,
                    signature_b64=base64.b64encode(signature).decode("ascii"),
                )
            )
        )
    owner_trust = kit / "owner-trust.json"
    owner_trust.write_bytes(
        canonical_mapping_bytes(
            {
                "schema_version": "1.0",
                "owner_credential_id": "owner:external:v1",
                "owner_public_key_b64": base64.b64encode(owner_public).decode("ascii"),
                "target_id": "target:opaque-01",
                "target_public_key_der_b64": base64.b64encode(target_public_der).decode("ascii"),
            }
        )
    )
    owner_presence = kit / "owner-presence.json"
    owner_presence.write_bytes(
        owner_presence_body_bytes
        if missing_target_proof
        else canonical_mapping_bytes(
            {
                **owner_presence_body,
                "receipt_signature_b64": base64.b64encode(owner_presence_signature).decode(
                    "ascii"
                ),
            }
        )
    )
    for path in (authorization, owner_trust, owner_presence):
        path.chmod(0o600)
    return {
        "authorization": authorization,
        "candidate": candidate,
        "owner_presence": owner_presence,
        "owner_trust": owner_trust,
    }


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


def test_registered_native_bootstrap_executes_only_authenticated_materialized_runtime(
    tmp_path: Path,
) -> None:
    materialized_sentinel = tmp_path / "authenticated-materialized-python-ran"
    candidate_sentinel = tmp_path / "candidate-python-ran"
    kit = _native_authorized_bootstrap_kit(
        tmp_path,
        runtime_payload=f"#!/bin/sh\ntouch {materialized_sentinel}\nexit 0\n".encode(),
        candidate_runtime_payload=f"#!/bin/sh\ntouch {candidate_sentinel}\nexit 0\n".encode(),
    )
    output = _compile_native_preflight_bootstrap(
        tmp_path,
        allow_unprivileged_materialization=True,
    )

    result = subprocess.run(
        (
            str(output),
            str(kit["candidate"]),
            str(kit["authorization"]),
            str(kit["owner_trust"]),
            str(kit["owner_presence"]),
        ),
        env={"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert materialized_sentinel.exists()
    assert not candidate_sentinel.exists()


def test_native_owner_authorization_rejects_forged_signature_with_matching_digests(
    tmp_path: Path,
) -> None:
    materialized_sentinel = tmp_path / "forged-signature-materialized-python-ran"
    candidate_sentinel = tmp_path / "forged-signature-candidate-python-ran"
    kit = _native_authorized_bootstrap_kit(
        tmp_path,
        runtime_payload=f"#!/bin/sh\ntouch {materialized_sentinel}\nexit 0\n".encode(),
        candidate_runtime_payload=f"#!/bin/sh\ntouch {candidate_sentinel}\nexit 0\n".encode(),
        forged_signature=True,
    )
    output = _compile_native_preflight_bootstrap(
        tmp_path,
        allow_unprivileged_materialization=True,
    )

    result = subprocess.run(
        (
            str(output),
            str(kit["candidate"]),
            str(kit["authorization"]),
            str(kit["owner_trust"]),
            str(kit["owner_presence"]),
        ),
        env={"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 70
    assert "trusted bootstrap unavailable" in result.stderr
    assert not materialized_sentinel.exists()
    assert not candidate_sentinel.exists()


def test_native_owner_presence_requires_target_proof_material_before_exec(
    tmp_path: Path,
) -> None:
    materialized_sentinel = tmp_path / "missing-target-proof-materialized-python-ran"
    candidate_sentinel = tmp_path / "missing-target-proof-candidate-python-ran"
    kit = _native_authorized_bootstrap_kit(
        tmp_path,
        runtime_payload=f"#!/bin/sh\ntouch {materialized_sentinel}\nexit 0\n".encode(),
        candidate_runtime_payload=f"#!/bin/sh\ntouch {candidate_sentinel}\nexit 0\n".encode(),
        missing_target_proof=True,
    )
    output = _compile_native_preflight_bootstrap(
        tmp_path,
        allow_unprivileged_materialization=True,
    )

    result = subprocess.run(
        (
            str(output),
            str(kit["candidate"]),
            str(kit["authorization"]),
            str(kit["owner_trust"]),
            str(kit["owner_presence"]),
        ),
        env={"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 70
    assert "trusted bootstrap unavailable" in result.stderr
    assert not materialized_sentinel.exists()
    assert not candidate_sentinel.exists()


@pytest.mark.parametrize(
    "mutation",
    ("invalid_target_proof_signature", "invalid_owner_presence_signature"),
)
def test_native_owner_presence_rejects_bogus_well_shaped_proof_before_exec(
    tmp_path: Path,
    mutation: str,
) -> None:
    materialized_sentinel = tmp_path / f"{mutation}-materialized-python-ran"
    candidate_sentinel = tmp_path / f"{mutation}-candidate-python-ran"
    kit = _native_authorized_bootstrap_kit(
        tmp_path,
        runtime_payload=f"#!/bin/sh\ntouch {materialized_sentinel}\nexit 0\n".encode(),
        candidate_runtime_payload=f"#!/bin/sh\ntouch {candidate_sentinel}\nexit 0\n".encode(),
        invalid_target_proof_signature=mutation == "invalid_target_proof_signature",
        invalid_owner_presence_signature=mutation == "invalid_owner_presence_signature",
    )
    output = _compile_native_preflight_bootstrap(
        tmp_path,
        allow_unprivileged_materialization=True,
    )

    result = subprocess.run(
        (
            str(output),
            str(kit["candidate"]),
            str(kit["authorization"]),
            str(kit["owner_trust"]),
            str(kit["owner_presence"]),
        ),
        env={"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 70
    assert "trusted bootstrap unavailable" in result.stderr
    assert not materialized_sentinel.exists()
    assert not candidate_sentinel.exists()


def test_native_owner_authorization_rejects_unsigned_digest_smuggling_before_exec(
    tmp_path: Path,
) -> None:
    materialized_sentinel = tmp_path / "unsigned-digest-materialized-python-ran"
    candidate_sentinel = tmp_path / "unsigned-digest-candidate-python-ran"
    kit = _native_authorized_bootstrap_kit(
        tmp_path,
        runtime_payload=f"#!/bin/sh\ntouch {materialized_sentinel}\nexit 0\n".encode(),
        candidate_runtime_payload=f"#!/bin/sh\ntouch {candidate_sentinel}\nexit 0\n".encode(),
        unsigned_top_level_digest_bindings=True,
    )
    output = _compile_native_preflight_bootstrap(
        tmp_path,
        allow_unprivileged_materialization=True,
    )

    result = subprocess.run(
        (
            str(output),
            str(kit["candidate"]),
            str(kit["authorization"]),
            str(kit["owner_trust"]),
            str(kit["owner_presence"]),
        ),
        env={"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 70
    assert "trusted bootstrap unavailable" in result.stderr
    assert not materialized_sentinel.exists()
    assert not candidate_sentinel.exists()


@pytest.mark.parametrize(
    "attack_member",
    ("unexpected", "traversal", "symlink", "hardlink", "device"),
)
def test_native_runtime_materialization_rejects_unsafe_tar_members_before_exec(
    tmp_path: Path,
    attack_member: str,
) -> None:
    materialized_sentinel = tmp_path / f"{attack_member}-materialized-python-ran"
    candidate_sentinel = tmp_path / f"{attack_member}-candidate-python-ran"
    outside_marker = f"native-bootstrap-outside-write-{attack_member}-{tmp_path.name}"
    kit = _native_authorized_bootstrap_kit(
        tmp_path,
        runtime_payload=f"#!/bin/sh\ntouch {materialized_sentinel}\nexit 0\n".encode(),
        candidate_runtime_payload=f"#!/bin/sh\ntouch {candidate_sentinel}\nexit 0\n".encode(),
        attack_member=attack_member,
        outside_marker=outside_marker,
    )
    output = _compile_native_preflight_bootstrap(
        tmp_path,
        allow_unprivileged_materialization=True,
    )

    result = subprocess.run(
        (
            str(output),
            str(kit["candidate"]),
            str(kit["authorization"]),
            str(kit["owner_trust"]),
            str(kit["owner_presence"]),
        ),
        env={"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 70
    assert "trusted bootstrap unavailable" in result.stderr
    assert not materialized_sentinel.exists()
    assert not candidate_sentinel.exists()
    assert list(Path("/tmp").glob(f"tuntun-preflight-runtime.*/{outside_marker}")) == []


def test_production_bootstrap_openers_do_not_use_subprocess_or_keychain_boundaries() -> None:
    source = Path(native_bootstrap.__file__).read_text()
    authority = native_bootstrap.open_production_external_owner_authority()

    assert "MacOSKeychainSecretProvider" not in source
    assert "subprocess.run" not in source
    with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
        native_bootstrap.open_production_clean_bootstrap_runner()
    assert getattr(authority, "allows_owner_kit_target_proof", None) is True


def test_native_python_handoff_uses_descriptor_spawn_bridge_not_path_execve() -> None:
    source = Path("native/preflight-bootstrap/main.c").read_text()

    assert "execve(runtime_python_path" not in source
    assert "tuntun_spawn_descriptor_verified_python" in source
    assert "--runtime-root-fd" in source
    assert "--runtime-manifest-fd" in source
    assert "--source-policy-fd" in source
    assert "--runtime-python-fd" in source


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


def test_descriptor_context_uses_materialized_runtime_registry_instead_of_runner(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    source_policy = candidate / "security/phase1-preflight-source-policy-v1.json"
    source_policy.parent.mkdir()
    source_policy.write_text("{}")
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
    runtime_root = tmp_path / "runtime"
    runtime_python = runtime_root / "bin/python3.12"
    runtime_python.parent.mkdir(parents=True)
    runtime_python.write_text("#!/bin/sh\nexit 0\n")
    runtime_manifest = tmp_path / "runtime-manifest.json"
    runtime_manifest.write_text("{}")
    opened = [
        os.open(candidate / "release-manifest.json", os.O_RDONLY),
        *(os.open(path, os.O_RDONLY) for path in owner_files),
        os.open(runtime_root, os.O_RDONLY),
        os.open(runtime_manifest, os.O_RDONLY),
        os.open(source_policy, os.O_RDONLY),
        os.open(runtime_python, os.O_RDONLY),
    ]
    observed: dict[str, object] = {}

    class InjectedRunner:
        def run(self, _argv: tuple[str, ...]) -> object:
            raise AssertionError("descriptor context must not run injected commands")

    trusted_runner = object()

    def open_trusted(
        *,
        approval: VerifiedBootstrapApproval,
        runtime_root: Path,
        runtime_manifest_path: Path,
        runtime_root_fd: int,
        runtime_manifest_fd: int,
        source_policy_fd: int,
        runtime_python_fd: int,
    ) -> object:
        observed["approval"] = approval
        observed["runtime_root"] = runtime_root
        observed["runtime_manifest_path"] = runtime_manifest_path
        observed["runtime_root_fd"] = runtime_root_fd
        observed["runtime_manifest_fd"] = runtime_manifest_fd
        observed["source_policy_fd"] = source_policy_fd
        observed["runtime_python_fd"] = runtime_python_fd
        return trusted_runner

    monkeypatch.setattr(native_bootstrap, "_open_trusted_clean_command_runner", open_trusted)

    try:
        with native_bootstrap.verified_candidate_context_from_native_descriptors(
            candidate_dir=candidate,
            manifest_fd=opened[0],
            authorization_path=owner_files[0],
            authorization_fd=opened[1],
            owner_trust_path=owner_files[1],
            owner_trust_fd=opened[2],
            owner_presence_receipt_path=owner_files[2],
            owner_presence_receipt_fd=opened[3],
            runner=InjectedRunner(),
            external_owner_authority=native_bootstrap.open_production_external_owner_authority(),
            materialized_runtime_root=runtime_root,
            materialized_runtime_manifest_path=runtime_manifest,
            materialized_runtime_root_fd=opened[4],
            materialized_runtime_manifest_fd=opened[5],
            source_policy_fd=opened[6],
            runtime_python_fd=opened[7],
        ) as context:
            assert context.command_runner(_approval()) is trusted_runner
    finally:
        for fd in opened:
            with suppress(OSError):
                os.close(fd)

    assert observed == {
        "approval": _approval(),
        "runtime_root": runtime_root,
        "runtime_manifest_path": runtime_manifest,
        "runtime_root_fd": opened[4],
        "runtime_manifest_fd": opened[5],
        "source_policy_fd": opened[6],
        "runtime_python_fd": opened[7],
    }


def test_descriptor_context_rejects_path_only_materialized_runtime_handoff(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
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
    runtime_root = tmp_path / "runtime"
    runtime_root.mkdir()
    runtime_manifest = tmp_path / "runtime-manifest.json"
    runtime_manifest.write_text("{}")
    opened = [
        os.open(candidate / "release-manifest.json", os.O_RDONLY),
        *(os.open(path, os.O_RDONLY) for path in owner_files),
    ]
    trusted_opens = []

    monkeypatch.setattr(
        native_bootstrap,
        "_open_trusted_clean_command_runner",
        lambda **kwargs: trusted_opens.append(kwargs),
    )

    try:
        with native_bootstrap.verified_candidate_context_from_native_descriptors(
            candidate_dir=candidate,
            manifest_fd=opened[0],
            authorization_path=owner_files[0],
            authorization_fd=opened[1],
            owner_trust_path=owner_files[1],
            owner_trust_fd=opened[2],
            owner_presence_receipt_path=owner_files[2],
            owner_presence_receipt_fd=opened[3],
            external_owner_authority=native_bootstrap.open_production_external_owner_authority(),
            materialized_runtime_root=runtime_root,
            materialized_runtime_manifest_path=runtime_manifest,
        ) as context, pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
            context.command_runner(_approval())
    finally:
        for fd in opened:
            with suppress(OSError):
                os.close(fd)

    assert trusted_opens == []


def test_descriptor_context_without_materialized_runtime_rejects_injected_runner(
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

    class InjectedRunner:
        calls = 0

        def run(self, _argv: tuple[str, ...]) -> object:
            self.calls += 1
            raise AssertionError("descriptor context must fail before host commands")

    runner = InjectedRunner()

    try:
        with native_bootstrap.verified_candidate_context_from_native_descriptors(
            candidate_dir=candidate,
            manifest_fd=opened[0],
            authorization_path=owner_files[0],
            authorization_fd=opened[1],
            owner_trust_path=owner_files[1],
            owner_trust_fd=opened[2],
            owner_presence_receipt_path=owner_files[2],
            owner_presence_receipt_fd=opened[3],
            runner=runner,
            external_owner_authority=native_bootstrap.open_production_external_owner_authority(),
        ) as context, pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
            context.command_runner(_approval())
    finally:
        for fd in opened:
            with suppress(OSError):
                os.close(fd)

    assert runner.calls == 0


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
