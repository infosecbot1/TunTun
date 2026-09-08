from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import signal
import socket
import subprocess
import sys
import tarfile
import time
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
    ReleaseRuntimeEntrypoint,
    consume_verified_preflight_seal,
    seal_verified_candidate_context,
)
from tuntun_core.deploy.preflight import Check, PreflightReport, approval_commitment_sha256

RELEASE_MANIFEST_TEST_PRIVATE_KEY = Ed25519PrivateKey.from_private_bytes(b"\x01" * 32)
RELEASE_MANIFEST_TEST_PUBLIC_KEY_RAW = RELEASE_MANIFEST_TEST_PRIVATE_KEY.public_key().public_bytes(
    serialization.Encoding.Raw,
    serialization.PublicFormat.Raw,
)
RELEASE_MANIFEST_TEST_PUBLIC_KEY_SHA256 = hashlib.sha256(
    RELEASE_MANIFEST_TEST_PUBLIC_KEY_RAW
).hexdigest()
RELEASE_MANIFEST_SIGNATURE_DOMAIN = b"tuntun:release-candidate-manifest:v1\0"
RELEASE_MANIFEST_KEY_ID = "tuntun.release-manifest.signer.v1"


@pytest.fixture(autouse=True)
def _trust_release_manifest_test_signer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        native_bootstrap,
        "RELEASE_MANIFEST_SIGNER_PUBLIC_KEY_SHA256",
        RELEASE_MANIFEST_TEST_PUBLIC_KEY_SHA256,
    )


def _candidate(tmp_path: Path) -> CandidateContext:
    manifest = ReleaseCandidateManifest(
        schema_version="tuntun.release-candidate.manifest.v1",
        candidate_version="0.1.0-beta.1",
        release_tag="v0.1.0-beta.1",
        candidate_commit="1" * 40,
        candidate_tree="2" * 40,
        native_bootstrap_launcher_path="native/preflight-bootstrap/preflight-bootstrap",
        native_bootstrap_launcher_sha256="7" * 64,
        runtime_entrypoints=(
            ReleaseRuntimeEntrypoint(path="bin/tuntunctl", sha256="8" * 64, size=17),
            ReleaseRuntimeEntrypoint(path="bin/tuntun-core-service", sha256="9" * 64, size=17),
        ),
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


def _write_launcher_bound_manifest(
    candidate: Path,
    *,
    launcher_payload: bytes = b"native\n",
) -> Path:
    native_launcher = candidate / "native/preflight-bootstrap/preflight-bootstrap"
    native_launcher.parent.mkdir(parents=True, exist_ok=True)
    native_launcher.write_bytes(launcher_payload)
    native_launcher.chmod(0o755)
    (candidate / "release-manifest.json").write_bytes(
        _signed_release_manifest_bytes(
            {
                "candidate_commit": "1" * 40,
                "candidate_tree": "2" * 40,
                "candidate_version": "0.1.0-beta.1",
                "native_bootstrap_launcher_path": (
                    "native/preflight-bootstrap/preflight-bootstrap"
                ),
                "native_bootstrap_launcher_sha256": hashlib.sha256(
                    native_launcher.read_bytes()
                ).hexdigest(),
                "preflight_runtime_manifest_sha256": "4" * 64,
                "preflight_runtime_tar_sha256": "5" * 64,
                "release_tag": "v0.1.0-beta.1",
                "runtime_entrypoints": _release_manifest_entrypoints(),
                "schema_version": "tuntun.release-candidate.manifest.v1",
                "source_policy_sha256": "3" * 64,
            }
        )
    )
    return native_launcher


def _signed_release_manifest_bytes(
    payload: dict[str, object],
    *,
    private_key: Ed25519PrivateKey = RELEASE_MANIFEST_TEST_PRIVATE_KEY,
    public_key_raw: bytes = RELEASE_MANIFEST_TEST_PUBLIC_KEY_RAW,
    key_id: str = RELEASE_MANIFEST_KEY_ID,
) -> bytes:
    payload_raw = canonical_mapping_bytes(payload)
    signature = private_key.sign(RELEASE_MANIFEST_SIGNATURE_DOMAIN + payload_raw)
    return canonical_mapping_bytes(
        {
            "payload": payload,
            "release_key_id": key_id,
            "release_public_key_b64": base64.b64encode(public_key_raw).decode("ascii"),
            "signature_b64": base64.b64encode(signature).decode("ascii"),
        }
    )


def _release_manifest_entrypoints() -> list[dict[str, object]]:
    return [
        {"path": "bin/tuntunctl", "sha256": "8" * 64, "size": 17},
        {"path": "bin/tuntun-core-service", "sha256": "9" * 64, "size": 17},
    ]


def _release_manifest_payload(
    *,
    native_launcher: Path,
    source_policy: bytes,
    runtime_manifest: bytes,
    runtime_tar: bytes,
) -> dict[str, object]:
    return {
        "candidate_commit": "1" * 40,
        "candidate_tree": "2" * 40,
        "candidate_version": "0.1.0-beta.1",
        "native_bootstrap_launcher_path": "native/preflight-bootstrap/preflight-bootstrap",
        "native_bootstrap_launcher_sha256": hashlib.sha256(
            native_launcher.read_bytes()
        ).hexdigest(),
        "preflight_runtime_manifest_sha256": hashlib.sha256(runtime_manifest).hexdigest(),
        "preflight_runtime_tar_sha256": hashlib.sha256(runtime_tar).hexdigest(),
        "release_tag": "v0.1.0-beta.1",
        "runtime_entrypoints": _release_manifest_entrypoints(),
        "schema_version": "tuntun.release-candidate.manifest.v1",
        "source_policy_sha256": hashlib.sha256(source_policy).hexdigest(),
    }


def _mutate_signed_release_manifest(raw: bytes, mutation: str) -> bytes:
    value = json.loads(raw)
    if mutation == "payload":
        value["payload"]["candidate_tree"] = "9" * 40
    elif mutation == "signature":
        signature = bytearray(base64.b64decode(value["signature_b64"], validate=True))
        signature[0] ^= 1
        value["signature_b64"] = base64.b64encode(signature).decode("ascii")
    elif mutation == "wrong_key":
        wrong_private = Ed25519PrivateKey.from_private_bytes(b"\x02" * 32)
        wrong_public = wrong_private.public_key().public_bytes(
            serialization.Encoding.Raw,
            serialization.PublicFormat.Raw,
        )
        value["release_public_key_b64"] = base64.b64encode(wrong_public).decode("ascii")
        value["signature_b64"] = base64.b64encode(
            wrong_private.sign(
                RELEASE_MANIFEST_SIGNATURE_DOMAIN + canonical_mapping_bytes(value["payload"])
            )
        ).decode("ascii")
    else:
        raise AssertionError(f"unknown mutation {mutation}")
    return canonical_mapping_bytes(value)


def _darwin_cdhash_for_path(path: Path) -> str:
    result = subprocess.run(
        ("codesign", "-d", "-vvvv", str(path)),
        check=True,
        capture_output=True,
        text=True,
    )
    for line in (result.stdout + "\n" + result.stderr).splitlines():
        if line.startswith("CDHash="):
            value = line.removeprefix("CDHash=").strip()
            if len(value) == 40 and all(character in "0123456789abcdef" for character in value):
                return value
    raise AssertionError("codesign did not report a CDHash")


def _compile_sentinel_runtime(tmp_path: Path, sentinel: Path) -> tuple[bytes, str]:
    source = tmp_path / f"{sentinel.name}.c"
    output = tmp_path / f"{sentinel.name}.bin"
    source.write_text(
        "\n".join(
            (
                "#include <fcntl.h>",
                "#include <unistd.h>",
                "int main(void) {",
                f"    int fd = open({json.dumps(str(sentinel))}, O_WRONLY | O_CREAT, 0600);",
                "    if (fd >= 0) {",
                "        close(fd);",
                "    }",
                "    return 0;",
                "}",
                "",
            )
        )
    )
    subprocess.run(("cc", str(source), "-o", str(output)), check=True, capture_output=True)
    subprocess.run(("codesign", "-s", "-", "--force", str(output)), check=True, capture_output=True)
    return output.read_bytes(), _darwin_cdhash_for_path(output)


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


def _external_bootstrap_owner_fixture(
    *,
    mutation: str | None = None,
) -> tuple[bootstrap_preflight.BootstrapOwnerTrust, object, ec.EllipticCurvePrivateKey]:
    now = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
    owner_private = Ed25519PrivateKey.generate()
    owner_public_raw = owner_private.public_key().public_bytes(
        serialization.Encoding.Raw,
        serialization.PublicFormat.Raw,
    )
    target_private = ec.generate_private_key(ec.SECP256R1())
    target_public_der = target_private.public_key().public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    credential = native_bootstrap.ExternalBootstrapOwnerCredential(
        schema_version="tuntun.bootstrap.external-owner-credential.v1",
        owner_credential_id=(
            "owner:external:v2" if mutation == "wrong_owner_credential" else "owner:external:v1"
        ),
        target_id="target:opaque-01",
        owner_public_key_raw=b"x" * 32 if mutation == "wrong_owner_key" else owner_public_raw,
        target_public_key_der=(
            ec.generate_private_key(ec.SECP256R1())
            .public_key()
            .public_bytes(
                serialization.Encoding.DER,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
            if mutation == "wrong_target_key"
            else target_public_der
        ),
        target_credential_id=b"synthetic-ctap2-credential",
        minimum_sign_count=0,
        require_user_verification=False,
        valid_from=now - timedelta(days=2) if mutation == "stale" else now - timedelta(minutes=1),
        valid_until=now - timedelta(days=1) if mutation == "stale" else now + timedelta(minutes=10),
    )

    class Store:
        def __init__(self) -> None:
            self.calls: list[tuple[str, str]] = []

        def open_current(self, *, service: str, account: str) -> object:
            self.calls.append((service, account))
            if mutation == "missing_credential":
                raise RuntimeError("trusted bootstrap unavailable")
            return credential

    class Signer:
        def public_key_der(self) -> bytes:
            return target_public_der

        def sign(self, payload: bytes) -> bytes:
            return target_private.sign(payload, ec.ECDSA(hashes.SHA256()))

    class Container:
        external_bootstrap_owner_credential_store = Store()
        bootstrap_target_keychain_signer = Signer()

    class ExternalTargetCredentialOpener:
        def __init__(self) -> None:
            self.calls: list[tuple[object, object]] = []

        def open_bound_credential(self, *, owner_trust: object, credential: object) -> object:
            self.calls.append((owner_trust, credential))
            return bootstrap_preflight.ExternalHardwareBootstrapTargetKeySampler(Signer())

    class ExternalTargetContainer:
        external_bootstrap_owner_credential_store = Store()
        external_bootstrap_target_credential_opener = ExternalTargetCredentialOpener()

    owner_trust = bootstrap_preflight.BootstrapOwnerTrust(
        target_id="target:opaque-01",
        owner_credential_id="owner:external:v1",
        owner_public_key_raw=owner_public_raw,
        owner_public_key=owner_private.public_key(),
        target_public_key_der=target_public_der,
    )
    if mutation == "legacy_keychain_target_signer":
        return owner_trust, Container(), target_private
    return owner_trust, ExternalTargetContainer(), target_private


def _write_external_owner_credential(
    path: Path,
    owner_trust: bootstrap_preflight.BootstrapOwnerTrust,
    *,
    now: datetime,
    mutation: str | None = None,
) -> None:
    target_public_der = owner_trust.target_public_key_der
    if mutation == "wrong_target_key":
        target_public_der = (
            ec.generate_private_key(ec.SECP256R1())
            .public_key()
            .public_bytes(
                serialization.Encoding.DER,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
        )
    value = {
        "schema_version": "tuntun.bootstrap.external-owner-credential.v1",
        "owner_credential_id": (
            "owner:external:v2"
            if mutation == "wrong_owner_credential"
            else owner_trust.owner_credential_id
        ),
        "target_id": owner_trust.target_id,
        "owner_public_key_b64": base64.b64encode(
            b"x" * 32 if mutation == "wrong_owner_key" else owner_trust.owner_public_key_raw
        ).decode("ascii"),
        "target_public_key_der_b64": base64.b64encode(target_public_der).decode("ascii"),
        "target_credential_id_b64": base64.b64encode(b"synthetic-ctap2-credential").decode("ascii"),
        "minimum_sign_count": 0,
        "require_user_verification": False,
        "valid_from": (
            now - timedelta(days=2) if mutation == "stale" else now - timedelta(minutes=1)
        )
        .isoformat(timespec="microseconds")
        .replace("+00:00", "Z"),
        "valid_until": (
            now - timedelta(days=1) if mutation == "stale" else now + timedelta(minutes=10)
        )
        .isoformat(timespec="microseconds")
        .replace("+00:00", "Z"),
    }
    path.write_bytes(canonical_mapping_bytes(value))
    path.chmod(0o600)


def test_production_external_owner_authority_rejects_injected_target_sampler_container() -> None:
    _owner_trust, container, _target_private = _external_bootstrap_owner_fixture()
    now = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)

    with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
        native_bootstrap.open_production_external_owner_authority(
            container=container,
            now=lambda: now,
        )


def test_production_external_owner_authority_rejects_keychain_target_private_key_seam() -> None:
    _owner_trust, container, _target_private = _external_bootstrap_owner_fixture(
        mutation="legacy_keychain_target_signer",
    )
    now = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)

    with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
        native_bootstrap.open_production_external_owner_authority(
            container=container,
            now=lambda: now,
        )


def test_native_ctap2_external_owner_authority_rejects_unenrolled_owner_trust() -> None:
    owner_trust, _container, _target_private = _external_bootstrap_owner_fixture()
    read_fd, write_fd = os.pipe()
    os.close(write_fd)
    try:
        authority = native_bootstrap.open_production_external_owner_authority(
            native_bootstrap_context_fd=read_fd,
        )
        with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
            authority.open_bound_credential(owner_trust)  # type: ignore[attr-defined]
    finally:
        os.close(read_fd)


def test_native_ctap2_external_owner_authority_accepts_enrolled_owner_trust(
    tmp_path: Path,
) -> None:
    owner_trust, _container, _target_private = _external_bootstrap_owner_fixture()
    now = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
    credential_path = tmp_path / "bootstrap-owner-credential-v1.json"
    _write_external_owner_credential(credential_path, owner_trust, now=now)
    read_fd, write_fd = os.pipe()
    os.close(write_fd)
    credential_fd = os.open(credential_path, os.O_RDONLY)
    try:
        authority = native_bootstrap.open_production_external_owner_authority(
            native_bootstrap_context_fd=read_fd,
            enrolled_owner_credential_fd=credential_fd,
            now=lambda: now,
        )
        sampler = authority.open_bound_credential(owner_trust)  # type: ignore[attr-defined]
    finally:
        os.close(read_fd)
        os.close(credential_fd)

    assert type(sampler) is bootstrap_preflight.ExternalHardwareBootstrapTargetKeySampler


def test_reap_native_ctap2_proxy_reaps_crashed_child() -> None:
    child = os.fork()
    if child == 0:
        os._exit(42)

    time.sleep(0.05)
    native_bootstrap.reap_native_ctap2_proxy(child)

    with pytest.raises(ChildProcessError):
        os.waitpid(child, os.WNOHANG)


def test_reap_native_ctap2_proxy_kills_hung_child() -> None:
    child = os.fork()
    if child == 0:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        time.sleep(30)
        os._exit(0)

    try:
        native_bootstrap.reap_native_ctap2_proxy(child)
        with pytest.raises(ChildProcessError):
            os.waitpid(child, os.WNOHANG)
        with pytest.raises(ProcessLookupError):
            os.kill(child, 0)
    finally:
        with suppress(ProcessLookupError):
            os.kill(child, signal.SIGKILL)
        with suppress(ChildProcessError):
            os.waitpid(child, 0)


def test_ctap2_hid_transport_rejects_payload_above_physical_frame_limit() -> None:
    transport = native_bootstrap._CTAP2HIDTransport(-1)  # noqa: SLF001

    with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
        transport._call(  # noqa: SLF001
            native_bootstrap.CTAP2_HID_COMMAND_CBOR,
            b"x" * (native_bootstrap.MAX_EXTERNAL_CREDENTIAL_FRAME_BYTES + 1),
            cid=b"\x01\x02\x03\x04",
        )


def test_ctap2_hid_transport_rejects_bad_continuation_sequence() -> None:
    client, server = socket.socketpair()
    cid = b"\x01\x02\x03\x04"
    transport = native_bootstrap._CTAP2HIDTransport(client.fileno(), cid)  # noqa: SLF001
    try:
        first = bytearray(cid)
        first.append(0x80 | native_bootstrap.CTAP2_HID_COMMAND_CBOR)
        first.extend((58).to_bytes(2, "big"))
        first.extend(b"a" * 57)
        first.extend(b"\x00" * (native_bootstrap.CTAP2_HID_PACKET_BYTES - len(first)))
        continuation = bytearray(cid)
        continuation.append(1)
        continuation.extend(b"b")
        continuation.extend(b"\x00" * (native_bootstrap.CTAP2_HID_PACKET_BYTES - len(continuation)))
        server.sendall(bytes(first))
        server.sendall(bytes(continuation))

        with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
            transport._receive(native_bootstrap.CTAP2_HID_COMMAND_CBOR, cid=cid)  # noqa: SLF001
    finally:
        client.close()
        server.close()


def test_ctap2_hid_transport_bounds_keepalive_transaction() -> None:
    client, server = socket.socketpair()
    cid = b"\x01\x02\x03\x04"
    clock_values = iter((100.0, 100.0, 146.0))
    transport = native_bootstrap._CTAP2HIDTransport(  # noqa: SLF001
        client.fileno(),
        cid,
        lambda: next(clock_values),
    )
    try:
        keepalive = bytearray(cid)
        keepalive.append(0x80 | native_bootstrap.CTAP2_HID_COMMAND_KEEPALIVE)
        keepalive.extend((1).to_bytes(2, "big"))
        keepalive.append(1)
        keepalive.extend(b"\x00" * (native_bootstrap.CTAP2_HID_PACKET_BYTES - len(keepalive)))
        server.sendall(keepalive)

        with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
            transport._receive(  # noqa: SLF001
                native_bootstrap.CTAP2_HID_COMMAND_CBOR,
                cid=cid,
            )
    finally:
        client.close()
        server.close()


@pytest.mark.parametrize(
    "mutation",
    (
        "missing_credential",
        "stale",
        "wrong_owner_credential",
        "wrong_owner_key",
        "wrong_target_key",
    ),
)
def test_production_external_owner_authority_rejects_absent_stale_or_substituted_record(
    tmp_path: Path,
    mutation: str,
) -> None:
    owner_trust, _container, _target_private = _external_bootstrap_owner_fixture()
    now = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
    read_fd, write_fd = os.pipe()
    os.close(write_fd)
    credential_fd: int | None = None
    try:
        if mutation != "missing_credential":
            credential_path = tmp_path / "bootstrap-owner-credential-v1.json"
            _write_external_owner_credential(
                credential_path,
                owner_trust,
                now=now,
                mutation=mutation,
            )
            credential_fd = os.open(credential_path, os.O_RDONLY)
        authority = native_bootstrap.open_production_external_owner_authority(
            native_bootstrap_context_fd=read_fd,
            enrolled_owner_credential_fd=credential_fd,
            now=lambda: now,
        )
        with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
            authority.open_bound_credential(owner_trust)  # type: ignore[attr-defined]
    finally:
        os.close(read_fd)
        if credential_fd is not None:
            os.close(credential_fd)


def _compile_native_preflight_bootstrap(
    tmp_path: Path,
    *,
    output: Path | None = None,
    allow_unprivileged_materialization: bool = False,
) -> Path:
    output = output or tmp_path / "preflight-bootstrap"
    output.parent.mkdir(parents=True, exist_ok=True)
    static_libcrypto = _static_libcrypto_path()
    darwin_frameworks = (
        ("-framework", "CoreFoundation", "-framework", "IOKit") if sys.platform == "darwin" else ()
    )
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
            "-DTUNTUN_NATIVE_BOOTSTRAP_CLOSED_STATIC_CRYPTO=1",
            (
                "-DTUNTUN_RELEASE_MANIFEST_SIGNER_PUBLIC_KEY_SHA256="
                f'"{RELEASE_MANIFEST_TEST_PUBLIC_KEY_SHA256}"'
            ),
            *cflags,
            "native/preflight-bootstrap/main.c",
            str(static_libcrypto),
            *darwin_frameworks,
            "-o",
            str(output),
        ),
        check=True,
        capture_output=True,
    )
    return output


def _static_libcrypto_path() -> Path:
    static_libcrypto = next(
        (
            path
            for path in (
                Path("/opt/homebrew/opt/openssl@3/lib/libcrypto.a"),
                Path("/usr/local/opt/openssl@3/lib/libcrypto.a"),
                Path("/usr/lib/x86_64-linux-gnu/libcrypto.a"),
                Path("/usr/lib/aarch64-linux-gnu/libcrypto.a"),
            )
            if path.is_file()
        ),
        None,
    )
    if static_libcrypto is None:
        pytest.skip("static libcrypto archive unavailable")
    return static_libcrypto


def _compile_native_timestamp_harness(tmp_path: Path) -> Path:
    source = tmp_path / "timestamp-harness.c"
    source.write_text(
        "\n".join(
            (
                "#define main tuntun_bootstrap_original_main",
                '#include "native/preflight-bootstrap/main.c"',
                "#undef main",
                "int main(int argc, char **argv) {",
                "    if (argc != 2) {",
                "        return 99;",
                "    }",
                "    int year;",
                "    int month;",
                "    int day;",
                "    int hour;",
                "    int minute;",
                "    int second;",
                "    return tuntun_parse_utc_microsecond_timestamp(",
                "        argv[1],",
                "        &year,",
                "        &month,",
                "        &day,",
                "        &hour,",
                "        &minute,",
                "        &second",
                "    ) ? 0 : 1;",
                "}",
                "",
            )
        )
    )
    output = tmp_path / "timestamp-harness"
    darwin_frameworks = (
        ("-framework", "CoreFoundation", "-framework", "IOKit") if sys.platform == "darwin" else ()
    )
    subprocess.run(
        (
            "cc",
            "-O2",
            "-g0",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-DTUNTUN_NATIVE_BOOTSTRAP_CLOSED_STATIC_CRYPTO=1",
            (
                "-DTUNTUN_RELEASE_MANIFEST_SIGNER_PUBLIC_KEY_SHA256="
                f'"{RELEASE_MANIFEST_TEST_PUBLIC_KEY_SHA256}"'
            ),
            "-I.",
            str(source),
            str(_static_libcrypto_path()),
            *darwin_frameworks,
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
    runtime_python_darwin_cdhash: str | None = None,
    native_launcher_payload: bytes | None = None,
    candidate_runtime_payload: bytes | None = None,
    forged_signature: bool = False,
    unsigned_top_level_digest_bindings: bool = False,
    release_manifest_mutation: str | None = None,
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
    native_launcher = candidate / "native/preflight-bootstrap/preflight-bootstrap"
    native_launcher.parent.mkdir(parents=True)
    native_launcher.write_bytes(native_launcher_payload or b"manifest-bound native launcher\n")
    native_launcher.chmod(0o755)
    candidate_python = runtime_bin / "python3.12"
    candidate_python.write_bytes(candidate_runtime_payload or runtime_payload)
    candidate_python.chmod(0o755)

    source_policy = canonical_mapping_bytes({"schema_version": "self-consistent-source-policy"})
    runtime_tar = _native_runtime_tar_bytes(
        runtime_payload,
        attack_member=attack_member,
        outside_marker=outside_marker,
    )
    runtime_manifest_python_entry = {
        "kind": "regular",
        "mode": 0o555,
        "path": "bin/python3.12",
        "sha256": hashlib.sha256(runtime_payload).hexdigest(),
        "size": len(runtime_payload),
    }
    if runtime_python_darwin_cdhash is not None:
        runtime_manifest_python_entry["darwin_cdhash"] = runtime_python_darwin_cdhash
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
                runtime_manifest_python_entry,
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
    release_manifest = _signed_release_manifest_bytes(
        _release_manifest_payload(
            native_launcher=native_launcher,
            source_policy=source_policy,
            runtime_manifest=runtime_manifest,
            runtime_tar=runtime_tar,
        )
    )
    if release_manifest_mutation is not None:
        release_manifest = _mutate_signed_release_manifest(
            release_manifest,
            release_manifest_mutation,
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
            "target_proof_challenge_b64": base64.b64encode(target_proof_challenge).decode("ascii"),
            "target_proof_signature_b64": base64.b64encode(target_proof_signature).decode("ascii"),
            "authorized": True,
            "verified_at": datetime.now(UTC)
            .isoformat(timespec="microseconds")
            .replace("+00:00", "Z"),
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
                "receipt_signature_b64": base64.b64encode(owner_presence_signature).decode("ascii"),
            }
        )
    )
    for path in (authorization, owner_trust, owner_presence):
        path.chmod(0o600)
    return {
        "authorization": authorization,
        "candidate": candidate,
        "native_launcher": native_launcher,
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


def test_candidate_manifest_requires_signed_native_launcher_binding(tmp_path: Path) -> None:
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

    with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
        native_bootstrap.read_candidate_manifest(candidate)


def test_candidate_manifest_requires_signed_lifecycle_entrypoint_inventory(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    (candidate / "release-manifest.json").write_bytes(
        _signed_release_manifest_bytes(
            {
                "candidate_commit": "1" * 40,
                "candidate_tree": "2" * 40,
                "candidate_version": "0.1.0-beta.1",
                "native_bootstrap_launcher_path": (
                    "native/preflight-bootstrap/preflight-bootstrap"
                ),
                "native_bootstrap_launcher_sha256": "6" * 64,
                "preflight_runtime_manifest_sha256": "4" * 64,
                "preflight_runtime_tar_sha256": "5" * 64,
                "release_tag": "v0.1.0-beta.1",
                "schema_version": "tuntun.release-candidate.manifest.v1",
                "source_policy_sha256": "3" * 64,
            }
        )
    )

    with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
        native_bootstrap.read_candidate_manifest(candidate)


@pytest.mark.parametrize(
    "runtime_entrypoints",
    [
        pytest.param(
            [{"path": "bin/tuntunctl", "sha256": "8" * 64, "size": 17}],
            id="missing-core-service",
        ),
        pytest.param(
            [
                {"path": "bin/tuntunctl", "sha256": "8" * 64, "size": 17},
                {"path": "bin/tuntun-core-service", "sha256": "9" * 64, "size": 17},
                {"path": "bin/other-tool", "sha256": "a" * 64, "size": 17},
            ],
            id="extra-entrypoint",
        ),
        pytest.param(
            [
                {"path": "bin/tuntunctl", "sha256": "8" * 64, "size": 17},
                {"path": "bin/other-service", "sha256": "9" * 64, "size": 17},
            ],
            id="substituted-core-service",
        ),
        pytest.param(
            [
                {"path": "bin/tuntun-core-service", "sha256": "9" * 64, "size": 17},
                {"path": "bin/tuntunctl", "sha256": "8" * 64, "size": 17},
            ],
            id="wrong-order",
        ),
    ],
)
def test_candidate_manifest_rejects_non_exact_lifecycle_entrypoint_inventory(
    tmp_path: Path,
    runtime_entrypoints: list[dict[str, object]],
) -> None:
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    (candidate / "release-manifest.json").write_bytes(
        _signed_release_manifest_bytes(
            {
                "candidate_commit": "1" * 40,
                "candidate_tree": "2" * 40,
                "candidate_version": "0.1.0-beta.1",
                "native_bootstrap_launcher_path": (
                    "native/preflight-bootstrap/preflight-bootstrap"
                ),
                "native_bootstrap_launcher_sha256": "6" * 64,
                "preflight_runtime_manifest_sha256": "4" * 64,
                "preflight_runtime_tar_sha256": "5" * 64,
                "release_tag": "v0.1.0-beta.1",
                "runtime_entrypoints": runtime_entrypoints,
                "schema_version": "tuntun.release-candidate.manifest.v1",
                "source_policy_sha256": "3" * 64,
            }
        )
    )

    with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
        native_bootstrap.read_candidate_manifest(candidate)


def test_candidate_manifest_accepts_exact_native_launcher_binding(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    (candidate / "release-manifest.json").write_bytes(
        _signed_release_manifest_bytes(
            {
                "candidate_commit": "1" * 40,
                "candidate_tree": "2" * 40,
                "candidate_version": "0.1.0-beta.1",
                "native_bootstrap_launcher_path": (
                    "native/preflight-bootstrap/preflight-bootstrap"
                ),
                "native_bootstrap_launcher_sha256": "6" * 64,
                "preflight_runtime_manifest_sha256": "4" * 64,
                "preflight_runtime_tar_sha256": "5" * 64,
                "release_tag": "v0.1.0-beta.1",
                "runtime_entrypoints": _release_manifest_entrypoints(),
                "schema_version": "tuntun.release-candidate.manifest.v1",
                "source_policy_sha256": "3" * 64,
            }
        )
    )

    context = native_bootstrap.read_candidate_manifest(candidate)

    assert (
        context.manifest.native_bootstrap_launcher_path
        == "native/preflight-bootstrap/preflight-bootstrap"
    )
    assert context.manifest.native_bootstrap_launcher_sha256 == "6" * 64
    assert [entrypoint.path for entrypoint in context.manifest.runtime_entrypoints] == [
        "bin/tuntunctl",
        "bin/tuntun-core-service",
    ]


def test_candidate_manifest_rejects_unsigned_release_manifest(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    (candidate / "release-manifest.json").write_bytes(
        canonical_mapping_bytes(
            {
                "candidate_commit": "1" * 40,
                "candidate_tree": "2" * 40,
                "candidate_version": "0.1.0-beta.1",
                "native_bootstrap_launcher_path": (
                    "native/preflight-bootstrap/preflight-bootstrap"
                ),
                "native_bootstrap_launcher_sha256": "6" * 64,
                "preflight_runtime_manifest_sha256": "4" * 64,
                "preflight_runtime_tar_sha256": "5" * 64,
                "release_tag": "v0.1.0-beta.1",
                "schema_version": "tuntun.release-candidate.manifest.v1",
                "source_policy_sha256": "3" * 64,
            }
        )
    )

    with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
        native_bootstrap.read_candidate_manifest(candidate)


@pytest.mark.parametrize("mutation", ("signature", "payload", "wrong_key"))
def test_candidate_manifest_rejects_release_signature_or_key_substitution(
    tmp_path: Path,
    mutation: str,
) -> None:
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    signed = _signed_release_manifest_bytes(
        {
            "candidate_commit": "1" * 40,
            "candidate_tree": "2" * 40,
            "candidate_version": "0.1.0-beta.1",
            "native_bootstrap_launcher_path": "native/preflight-bootstrap/preflight-bootstrap",
            "native_bootstrap_launcher_sha256": "6" * 64,
            "preflight_runtime_manifest_sha256": "4" * 64,
            "preflight_runtime_tar_sha256": "5" * 64,
            "release_tag": "v0.1.0-beta.1",
            "runtime_entrypoints": _release_manifest_entrypoints(),
            "schema_version": "tuntun.release-candidate.manifest.v1",
            "source_policy_sha256": "3" * 64,
        }
    )
    (candidate / "release-manifest.json").write_bytes(
        _mutate_signed_release_manifest(signed, mutation)
    )

    with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
        native_bootstrap.read_candidate_manifest(candidate)


def test_release_manifest_test_signer_is_not_the_production_pin() -> None:
    python_source = Path(native_bootstrap.__file__).read_text()
    assert RELEASE_MANIFEST_TEST_PUBLIC_KEY_SHA256 not in python_source
    assert (
        RELEASE_MANIFEST_TEST_PUBLIC_KEY_SHA256
        not in Path("native/preflight-bootstrap/main.c").read_text()
    )


def test_native_bootstrap_source_has_descriptor_handoff_path() -> None:
    source = Path("native/preflight-bootstrap/main.c").read_text()

    for token in (
        "openat",
        "O_NOFOLLOW",
        "release-manifest.json",
        "--native-bootstrap-context-fd",
        "--native-bootstrap-ctap2-proxy-pid",
        "--enrolled-owner-credential-fd",
        "--native-launcher",
        "--native-launcher-fd",
        "preflight-runtime",
        "TUNTUN_OWNER_CREDENTIAL_RELATIVE_PATH",
        "execve",
        "-I",
        "-S",
    ):
        assert token in source
    assert "execvp" not in source
    assert "return 78;" not in source


def test_native_bootstrap_source_uses_closed_static_crypto_closure() -> None:
    source = Path("native/preflight-bootstrap/main.c").read_text()

    assert "TUNTUN_NATIVE_BOOTSTRAP_CLOSED_STATIC_CRYPTO" in source
    assert "<dlfcn.h>" not in source
    assert "dlopen" not in source
    assert "dlsym" not in source
    assert "dlclose" not in source
    assert "libcrypto.3.dylib" not in source
    assert "libcrypto.so.3" not in source


@pytest.mark.parametrize(
    ("timestamp", "expected_returncode"),
    (
        ("2024-02-29T12:34:56.123456Z", 0),
        ("2026-02-29T12:34:56.123456Z", 1),
        ("2026-04-31T12:34:56.123456Z", 1),
        ("2026-09-06T12:34:60.123456Z", 1),
    ),
)
def test_native_timestamp_parser_rejects_impossible_calendar_values(
    tmp_path: Path,
    timestamp: str,
    expected_returncode: int,
) -> None:
    output = _compile_native_timestamp_harness(tmp_path)

    result = subprocess.run(
        (str(output), timestamp),
        env={"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == expected_returncode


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
    output = _compile_native_preflight_bootstrap(tmp_path)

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
    output = _compile_native_preflight_bootstrap(tmp_path)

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
    output = _compile_native_preflight_bootstrap(tmp_path)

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
        b'"signature_b64":"' + base64.b64encode(b"x" * 64) + b'"}'
    )
    owner_trust = kit / "owner-trust.json"
    owner_presence = kit / "owner-presence.json"
    for item in (authorization, owner_trust, owner_presence):
        if item != authorization:
            item.write_text("{}")
        item.chmod(0o600)
    output = _compile_native_preflight_bootstrap(tmp_path)

    result = subprocess.run(
        (str(output), str(candidate), str(authorization), str(owner_trust), str(owner_presence)),
        env={"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 70
    assert not sentinel.exists()


def test_registered_native_bootstrap_rejects_launcher_not_bound_by_manifest_before_exec(
    tmp_path: Path,
) -> None:
    materialized_sentinel = tmp_path / "unbound-launcher-materialized-python-ran"
    kit = _native_authorized_bootstrap_kit(
        tmp_path,
        runtime_payload=f"#!/bin/sh\ntouch {materialized_sentinel}\nexit 0\n".encode(),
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


def test_registered_native_bootstrap_executes_only_authenticated_materialized_runtime(
    tmp_path: Path,
) -> None:
    materialized_sentinel = tmp_path / "authenticated-materialized-python-ran"
    candidate_sentinel = tmp_path / "candidate-python-ran"
    output = _compile_native_preflight_bootstrap(
        tmp_path,
        allow_unprivileged_materialization=True,
    )
    if sys.platform == "darwin":
        runtime_payload, runtime_cdhash = _compile_sentinel_runtime(tmp_path, materialized_sentinel)
    else:
        runtime_payload = f"#!/bin/sh\ntouch {materialized_sentinel}\nexit 0\n".encode()
        runtime_cdhash = None
    kit = _native_authorized_bootstrap_kit(
        tmp_path,
        runtime_payload=runtime_payload,
        runtime_python_darwin_cdhash=runtime_cdhash,
        native_launcher_payload=output.read_bytes(),
        candidate_runtime_payload=f"#!/bin/sh\ntouch {candidate_sentinel}\nexit 0\n".encode(),
    )

    result = subprocess.run(
        (
            str(kit["native_launcher"]),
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


@pytest.mark.parametrize("mutation", ("signature", "payload", "wrong_key"))
def test_native_release_manifest_signature_is_verified_before_exec(
    tmp_path: Path,
    mutation: str,
) -> None:
    materialized_sentinel = tmp_path / f"release-manifest-{mutation}-runtime-ran"
    candidate_sentinel = tmp_path / f"release-manifest-{mutation}-candidate-ran"
    output = _compile_native_preflight_bootstrap(
        tmp_path,
        allow_unprivileged_materialization=True,
    )
    kit = _native_authorized_bootstrap_kit(
        tmp_path,
        runtime_payload=f"#!/bin/sh\ntouch {materialized_sentinel}\nexit 0\n".encode(),
        native_launcher_payload=output.read_bytes(),
        candidate_runtime_payload=f"#!/bin/sh\ntouch {candidate_sentinel}\nexit 0\n".encode(),
        release_manifest_mutation=mutation,
    )

    result = subprocess.run(
        (
            str(kit["native_launcher"]),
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
    assert not materialized_sentinel.exists()
    assert not candidate_sentinel.exists()


@pytest.mark.skipif(sys.platform != "darwin", reason="CodeDirectory cdhash is Darwin-only")
def test_native_darwin_rejects_python_cdhash_mismatch_before_sigcont(
    tmp_path: Path,
) -> None:
    materialized_sentinel = tmp_path / "mismatched-cdhash-materialized-python-ran"
    candidate_sentinel = tmp_path / "mismatched-cdhash-candidate-python-ran"
    output = _compile_native_preflight_bootstrap(
        tmp_path,
        allow_unprivileged_materialization=True,
    )
    runtime_payload, actual_cdhash = _compile_sentinel_runtime(tmp_path, materialized_sentinel)
    assert actual_cdhash != "0" * 40
    kit = _native_authorized_bootstrap_kit(
        tmp_path,
        runtime_payload=runtime_payload,
        runtime_python_darwin_cdhash="0" * 40,
        native_launcher_payload=output.read_bytes(),
        candidate_runtime_payload=f"#!/bin/sh\ntouch {candidate_sentinel}\nexit 0\n".encode(),
    )

    result = subprocess.run(
        (
            str(kit["native_launcher"]),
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
    assert not materialized_sentinel.exists()
    assert not candidate_sentinel.exists()


def test_native_owner_authorization_rejects_forged_signature_with_matching_digests(
    tmp_path: Path,
) -> None:
    materialized_sentinel = tmp_path / "forged-signature-materialized-python-ran"
    candidate_sentinel = tmp_path / "forged-signature-candidate-python-ran"
    output = _compile_native_preflight_bootstrap(
        tmp_path,
        allow_unprivileged_materialization=True,
    )
    kit = _native_authorized_bootstrap_kit(
        tmp_path,
        runtime_payload=f"#!/bin/sh\ntouch {materialized_sentinel}\nexit 0\n".encode(),
        native_launcher_payload=output.read_bytes(),
        candidate_runtime_payload=f"#!/bin/sh\ntouch {candidate_sentinel}\nexit 0\n".encode(),
        forged_signature=True,
    )

    result = subprocess.run(
        (
            str(kit["native_launcher"]),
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
    output = _compile_native_preflight_bootstrap(
        tmp_path,
        allow_unprivileged_materialization=True,
    )
    kit = _native_authorized_bootstrap_kit(
        tmp_path,
        runtime_payload=f"#!/bin/sh\ntouch {materialized_sentinel}\nexit 0\n".encode(),
        native_launcher_payload=output.read_bytes(),
        candidate_runtime_payload=f"#!/bin/sh\ntouch {candidate_sentinel}\nexit 0\n".encode(),
        missing_target_proof=True,
    )

    result = subprocess.run(
        (
            str(kit["native_launcher"]),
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
    output = _compile_native_preflight_bootstrap(
        tmp_path,
        allow_unprivileged_materialization=True,
    )
    kit = _native_authorized_bootstrap_kit(
        tmp_path,
        runtime_payload=f"#!/bin/sh\ntouch {materialized_sentinel}\nexit 0\n".encode(),
        native_launcher_payload=output.read_bytes(),
        candidate_runtime_payload=f"#!/bin/sh\ntouch {candidate_sentinel}\nexit 0\n".encode(),
        invalid_target_proof_signature=mutation == "invalid_target_proof_signature",
        invalid_owner_presence_signature=mutation == "invalid_owner_presence_signature",
    )

    result = subprocess.run(
        (
            str(kit["native_launcher"]),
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
    output = _compile_native_preflight_bootstrap(
        tmp_path,
        allow_unprivileged_materialization=True,
    )
    kit = _native_authorized_bootstrap_kit(
        tmp_path,
        runtime_payload=f"#!/bin/sh\ntouch {materialized_sentinel}\nexit 0\n".encode(),
        native_launcher_payload=output.read_bytes(),
        candidate_runtime_payload=f"#!/bin/sh\ntouch {candidate_sentinel}\nexit 0\n".encode(),
        unsigned_top_level_digest_bindings=True,
    )

    result = subprocess.run(
        (
            str(kit["native_launcher"]),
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
    output = _compile_native_preflight_bootstrap(
        tmp_path,
        allow_unprivileged_materialization=True,
    )
    kit = _native_authorized_bootstrap_kit(
        tmp_path,
        runtime_payload=f"#!/bin/sh\ntouch {materialized_sentinel}\nexit 0\n".encode(),
        native_launcher_payload=output.read_bytes(),
        candidate_runtime_payload=f"#!/bin/sh\ntouch {candidate_sentinel}\nexit 0\n".encode(),
        attack_member=attack_member,
        outside_marker=outside_marker,
    )

    result = subprocess.run(
        (
            str(kit["native_launcher"]),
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


def test_production_bootstrap_openers_require_bound_external_owner_authority() -> None:
    source = Path(native_bootstrap.__file__).read_text()
    _owner_trust, container, _target_private = _external_bootstrap_owner_fixture()

    assert "subprocess.run" not in source
    assert "allows_owner_kit_target_proof" not in source
    with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
        native_bootstrap.open_production_external_owner_authority(
            container=container,
            now=lambda: datetime(2026, 9, 5, 12, 0, tzinfo=UTC),
        )
    with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
        native_bootstrap.open_production_clean_bootstrap_runner()


def test_native_bootstrap_source_contains_darwin_ctap2_handoff_boundary() -> None:
    source = Path("native/preflight-bootstrap/main.c").read_text()

    assert "IOHIDManagerCreate" in source
    assert "IOHIDDeviceSetReport" in source
    assert "IOHIDDeviceRegisterInputReportCallback" in source
    assert "IOHIDDeviceScheduleWithRunLoop" in source
    assert "CFRunLoopRunInMode" in source
    assert "CFRetain" in source
    assert "IOHIDDeviceGetReport" not in source
    assert "report_length == TUNTUN_CTAP2_HID_PACKET_BYTES + 1" in source
    assert "report[0] == 0" in source
    assert "TUNTUN_FIDO_USAGE_PAGE 0xF1D0" in source
    assert "socketpair(AF_UNIX, SOCK_STREAM" in source
    assert "tuntun_close_all_except(endpoints[1])" in source
    assert "tuntun_terminate_ctap2_proxy_bounded(child)" in source
    assert "waitpid(child, NULL, 0)" not in source
    assert "TUNTUN_EXTERNAL_TARGET_CREDENTIAL_SOCKET_PATH" not in source


def test_native_bootstrap_source_cleans_ctap2_proxy_after_post_open_argument_failures() -> None:
    source = Path("native/preflight-bootstrap/main.c").read_text()
    fd_string_failure = source.split(
        "if (!tuntun_fd_string(\n"
        "            external_credential_fd,\n"
        "            external_credential_fd_arg,\n"
        "            sizeof(external_credential_fd_arg)\n"
        "        )) {",
        maxsplit=1,
    )[1].split(
        "written = snprintf(",
        maxsplit=1,
    )[0]
    pid_string_failure = source.split(
        "if (written <= 0 || written >= (int)sizeof(external_credential_proxy_pid_arg)) {",
        maxsplit=1,
    )[1].split(
        "python_argv[index++] = runtime_python_path;",
        maxsplit=1,
    )[0]

    for failure_block in (fd_string_failure, pid_string_failure):
        assert "tuntun_close_external_credential_transport(" in failure_block
        assert "external_credential_fd" in failure_block
        assert "external_credential_proxy_pid" in failure_block


def test_external_target_sampler_rejects_generic_self_asserted_delegate() -> None:
    class RogueDelegate:
        called = False

        def sample_target_key(self, challenge: bytes) -> object:
            self.called = True
            self.challenge = challenge
            return object()

    delegate = RogueDelegate()
    sampler = bootstrap_preflight.ExternalHardwareBootstrapTargetKeySampler(delegate)

    with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
        sampler.sample(b"\x00" * 32)

    assert delegate.called is False


def test_native_python_handoff_uses_descriptor_spawn_bridge_not_path_execve() -> None:
    source = Path("native/preflight-bootstrap/main.c").read_text()

    assert "execve(runtime_python_path" not in source
    assert "tuntun_spawn_descriptor_verified_python" in source
    assert "tuntun_child_codedirectory_matches" in source
    cdhash_check = source.index("tuntun_child_codedirectory_matches(pid")
    assert cdhash_check < source.index("kill(pid, SIGCONT)", cdhash_check)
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
        with (
            pytest.raises(
                RuntimeError,
                match="^trusted bootstrap unavailable$",
            ),
            native_bootstrap.verified_candidate_context_from_native_descriptors(
                candidate_dir=candidate,
                manifest_fd=opened[0],
                authorization_path=owner_files[0],
                authorization_fd=opened[1],
                owner_trust_path=owner_files[1],
                owner_trust_fd=opened[2],
                owner_presence_receipt_path=owner_files[2],
                owner_presence_receipt_fd=opened[3],
            ),
        ):
            pass
    finally:
        for fd in opened:
            with suppress(OSError):
                os.close(fd)


def test_descriptor_context_rejects_direct_python_without_manifest_bound_launcher(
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
        with (
            pytest.raises(
                RuntimeError,
                match="^trusted bootstrap unavailable$",
            ),
            native_bootstrap.verified_candidate_context_from_native_descriptors(
                candidate_dir=candidate,
                manifest_fd=opened[0],
                authorization_path=owner_files[0],
                authorization_fd=opened[1],
                owner_trust_path=owner_files[1],
                owner_trust_fd=opened[2],
                owner_presence_receipt_path=owner_files[2],
                owner_presence_receipt_fd=opened[3],
                external_owner_authority=native_bootstrap.open_production_external_owner_authority(),
            ),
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
    native_launcher = _write_launcher_bound_manifest(candidate)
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
    native_launcher_fd = os.open(native_launcher, os.O_RDONLY)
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
    monkeypatch.setattr(
        native_bootstrap,
        "_process_executable_fd_identity_matches",
        lambda pid, fd: fd == native_launcher_fd,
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
            runner=InjectedRunner(),
            external_owner_authority=native_bootstrap.open_production_external_owner_authority(),
            materialized_runtime_root=runtime_root,
            materialized_runtime_manifest_path=runtime_manifest,
            materialized_runtime_root_fd=opened[4],
            materialized_runtime_manifest_fd=opened[5],
            source_policy_fd=opened[6],
            runtime_python_fd=opened[7],
            native_launcher_path=native_launcher,
            native_launcher_fd=native_launcher_fd,
        ) as context:
            assert context.command_runner(_approval()) is trusted_runner
    finally:
        for fd in (*opened, native_launcher_fd):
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
    native_launcher = _write_launcher_bound_manifest(candidate)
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
    native_launcher_fd = os.open(native_launcher, os.O_RDONLY)
    trusted_opens = []

    monkeypatch.setattr(
        native_bootstrap,
        "_open_trusted_clean_command_runner",
        lambda **kwargs: trusted_opens.append(kwargs),
    )
    monkeypatch.setattr(
        native_bootstrap,
        "_process_executable_fd_identity_matches",
        lambda pid, fd: fd == native_launcher_fd,
    )

    try:
        with (
            native_bootstrap.verified_candidate_context_from_native_descriptors(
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
                native_launcher_path=native_launcher,
                native_launcher_fd=native_launcher_fd,
            ) as context,
            pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"),
        ):
            context.command_runner(_approval())
    finally:
        for fd in (*opened, native_launcher_fd):
            with suppress(OSError):
                os.close(fd)

    assert trusted_opens == []


def test_descriptor_context_without_materialized_runtime_rejects_injected_runner(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    native_launcher = _write_launcher_bound_manifest(candidate)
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
    native_launcher_fd = os.open(native_launcher, os.O_RDONLY)

    class InjectedRunner:
        calls = 0

        def run(self, _argv: tuple[str, ...]) -> object:
            self.calls += 1
            raise AssertionError("descriptor context must fail before host commands")

    runner = InjectedRunner()
    monkeypatch.setattr(
        native_bootstrap,
        "_process_executable_fd_identity_matches",
        lambda pid, fd: fd == native_launcher_fd,
    )

    try:
        with (
            native_bootstrap.verified_candidate_context_from_native_descriptors(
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
                native_launcher_path=native_launcher,
                native_launcher_fd=native_launcher_fd,
            ) as context,
            pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"),
        ):
            context.command_runner(_approval())
    finally:
        for fd in (*opened, native_launcher_fd):
            with suppress(OSError):
                os.close(fd)

    assert runner.calls == 0


def test_native_owner_kit_descriptor_rejects_non_owner_only_mode(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    native_launcher = _write_launcher_bound_manifest(candidate)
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
    native_launcher_fd = os.open(native_launcher, os.O_RDONLY)
    monkeypatch.setattr(
        native_bootstrap,
        "_process_executable_fd_identity_matches",
        lambda pid, fd: fd == native_launcher_fd,
    )

    try:
        with (
            native_bootstrap.verified_candidate_context_from_native_descriptors(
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
                native_launcher_path=native_launcher,
                native_launcher_fd=native_launcher_fd,
            ) as context,
            pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"),
        ):
            context.open_owner_kit_file(authorization)
    finally:
        for fd in (*opened, native_launcher_fd):
            with suppress(OSError):
                os.close(fd)
