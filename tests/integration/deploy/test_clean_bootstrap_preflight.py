from __future__ import annotations

import base64
import json
import os
import socket
import sys
import threading
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from types import TracebackType
from typing import Any, TypedDict, cast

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
from tuntun_core.deploy import bootstrap_preflight, native_bootstrap, native_bootstrap_cli
from tuntun_core.deploy.bootstrap_preflight import (
    TARGET_CHALLENGE_DOMAIN,
    VerifiedBootstrapApproval,
    VerifiedBootstrapPreflight,
    consume_verified_bootstrap_preflight,
    production_clean_bootstrap_preflight,
    test_only_external_bootstrap_credentials,
)
from tuntun_core.deploy.host_approval import production_installed_approval
from tuntun_core.deploy.native_bootstrap import (
    BootstrapConsumptionClaim,
    test_only_verified_candidate_context,
)
from tuntun_core.deploy.preflight import approval_commitment_sha256

NOW = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
RELEASE_MANIFEST_TEST_PRIVATE_KEY = Ed25519PrivateKey.from_private_bytes(b"\x01" * 32)
RELEASE_MANIFEST_TEST_PUBLIC_KEY_RAW = RELEASE_MANIFEST_TEST_PRIVATE_KEY.public_key().public_bytes(
    encoding=serialization.Encoding.Raw,
    format=serialization.PublicFormat.Raw,
)
RELEASE_MANIFEST_TEST_PUBLIC_KEY_SHA256 = sha256(RELEASE_MANIFEST_TEST_PUBLIC_KEY_RAW).hexdigest()
RELEASE_MANIFEST_SIGNATURE_DOMAIN = b"tuntun:release-candidate-manifest:v1\0"
RELEASE_MANIFEST_KEY_ID = "tuntun.release-manifest.signer.v1"


@pytest.fixture(autouse=True)
def _trust_release_manifest_test_signer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "tuntun_core.deploy.native_bootstrap.RELEASE_MANIFEST_SIGNER_PUBLIC_KEY_SHA256",
        RELEASE_MANIFEST_TEST_PUBLIC_KEY_SHA256,
    )


def _presence_timestamp(mutation: str | None) -> str:
    if mutation == "owner_presence_timestamp_without_fraction":
        return NOW.strftime("%Y-%m-%dT%H:%M:%SZ")
    return NOW.isoformat(timespec="microseconds").replace("+00:00", "Z")


class BootstrapKit(TypedDict):
    candidate: Path
    authorization: Path
    owner_trust: Path
    presence: Path
    enrolled_owner_credential: Path
    nonce: str
    owner_credential_id: str
    owner_public_key_raw: bytes
    target_public_key_der: bytes
    target_credential_id: bytes
    target_signer: SyntheticTargetSigner


class ProtocolApprovalFake:
    target_id = "target:opaque-01"
    approval_commitment_sha256 = "a" * 64
    source_policy_sha256 = "b" * 64


class SyntheticTargetSigner:
    def __init__(self, private_key: ec.EllipticCurvePrivateKey) -> None:
        self._private_key = private_key

    def public_key_der(self) -> bytes:
        return self._private_key.public_key().public_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )

    def sign(self, payload: bytes) -> bytes:
        return self._private_key.sign(payload, ec.ECDSA(hashes.SHA256()))


class SyntheticCTAP2HIDAuthenticator:
    def __init__(
        self,
        *,
        target_signer: SyntheticTargetSigner,
        target_credential_id: bytes = b"synthetic-ctap2-credential",
        user_present: bool = True,
        user_verified: bool = False,
        sign_count: int = 1,
        extra_authenticator_flags: int = 0,
        ctap2_capabilities: int = native_bootstrap.CTAP2_HID_CAPABILITY_CBOR,
        replay_client_data_hash: bytes | None = None,
    ) -> None:
        self._target_signer = target_signer
        self._target_credential_id = target_credential_id
        self._user_present = user_present
        self._user_verified = user_verified
        self._sign_count = sign_count
        self._extra_authenticator_flags = extra_authenticator_flags
        self._ctap2_capabilities = ctap2_capabilities
        self._replay_client_data_hash = replay_client_data_hash
        self._client: socket.socket | None = None
        self._server: socket.socket | None = None
        self._cid = b"\x12\x34\x56\x78"
        self._ready = threading.Event()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self.requests: list[dict[object, object]] = []

    def __enter__(self) -> SyntheticCTAP2HIDAuthenticator:
        self._client, self._server = socket.socketpair()
        self._thread.start()
        if not self._ready.wait(timeout=5):
            raise RuntimeError("synthetic CTAP2 authenticator did not start")
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        del exc_type, exc, traceback
        self._stop.set()
        for endpoint in (self._client, self._server):
            if endpoint is not None:
                with suppress(OSError):
                    endpoint.shutdown(socket.SHUT_RDWR)
                endpoint.close()
        self._thread.join(timeout=5)

    @property
    def client_fd(self) -> int:
        if self._client is None:
            raise RuntimeError("synthetic CTAP2 authenticator not started")
        return self._client.fileno()

    def _read_exact(self, size: int) -> bytes | None:
        if self._server is None:
            return None
        body = bytearray()
        while len(body) < size:
            chunk = self._server.recv(size - len(body))
            if not chunk:
                return None
            body.extend(chunk)
        return bytes(body)

    def _read_hid_message(self) -> tuple[bytes, int, bytes] | None:
        first = self._read_exact(native_bootstrap.CTAP2_HID_PACKET_BYTES)
        if first is None:
            return None
        cid = first[:4]
        command = first[4] & 0x7F
        length = int.from_bytes(first[5:7], "big")
        body = bytearray(first[7 : 7 + min(length, 57)])
        sequence = 0
        while len(body) < length:
            packet = self._read_exact(native_bootstrap.CTAP2_HID_PACKET_BYTES)
            if packet is None or packet[:4] != cid or packet[4] != sequence:
                return None
            remaining = length - len(body)
            body.extend(packet[5 : 5 + min(remaining, 59)])
            sequence += 1
        return cid, command, bytes(body)

    def _write_hid_message(self, *, cid: bytes, command: int, payload: bytes) -> None:
        if self._server is None:
            return
        packet = bytearray(cid)
        packet.append(0x80 | command)
        packet.extend(len(payload).to_bytes(2, "big"))
        packet.extend(payload[:57])
        packet.extend(b"\x00" * (native_bootstrap.CTAP2_HID_PACKET_BYTES - len(packet)))
        self._server.sendall(bytes(packet))
        offset = 57
        sequence = 0
        while offset < len(payload):
            continuation = bytearray(cid)
            continuation.append(sequence)
            continuation.extend(payload[offset : offset + 59])
            continuation.extend(
                b"\x00" * (native_bootstrap.CTAP2_HID_PACKET_BYTES - len(continuation))
            )
            self._server.sendall(bytes(continuation))
            offset += 59
            sequence += 1

    def _assertion_response(self, payload: bytes) -> bytes:
        if not payload or payload[0] != native_bootstrap.CTAP2_GET_ASSERTION:
            raise RuntimeError("unexpected CTAP2 command")
        request = native_bootstrap._cbor_decode(payload[1:])
        if not isinstance(request, dict):
            raise RuntimeError("unexpected CTAP2 request")
        self.requests.append(request)
        client_data_hash = request.get(2)
        if (
            request.get(1) != native_bootstrap.BOOTSTRAP_CTAP2_RP_ID
            or type(client_data_hash) is not bytes
            or len(client_data_hash) != 32
            or request.get(3) != ({"id": self._target_credential_id, "type": "public-key"},)
        ):
            raise RuntimeError("unexpected CTAP2 assertion request")
        flags = self._extra_authenticator_flags
        if self._user_present:
            flags |= native_bootstrap.WEBAUTHN_USER_PRESENT_FLAG
        if self._user_verified:
            flags |= native_bootstrap.WEBAUTHN_USER_VERIFIED_FLAG
        authenticator_data = (
            sha256(native_bootstrap.BOOTSTRAP_CTAP2_RP_ID.encode()).digest()
            + bytes((flags,))
            + self._sign_count.to_bytes(4, "big")
        )
        signed_client_data_hash = self._replay_client_data_hash or client_data_hash
        signature = self._target_signer.sign(authenticator_data + signed_client_data_hash)
        return bytes((native_bootstrap.CTAP2_STATUS_SUCCESS,)) + native_bootstrap._cbor_encode(
            {
                1: {"id": self._target_credential_id, "type": "public-key"},
                2: authenticator_data,
                3: signature,
            }
        )

    def _serve(self) -> None:
        self._ready.set()
        while not self._stop.is_set():
            try:
                message = self._read_hid_message()
            except OSError:
                break
            if message is None:
                break
            cid, command, payload = message
            try:
                if command == native_bootstrap.CTAP2_HID_COMMAND_INIT:
                    if cid != native_bootstrap.CTAP2_HID_BROADCAST_CID or len(payload) != 8:
                        raise RuntimeError("unexpected CTAP2 init")
                    self._write_hid_message(
                        cid=cid,
                        command=native_bootstrap.CTAP2_HID_COMMAND_INIT,
                        payload=payload
                        + self._cid
                        + b"\x02\x00\x00\x00"
                        + bytes((self._ctap2_capabilities,)),
                    )
                elif command == native_bootstrap.CTAP2_HID_COMMAND_CBOR:
                    self._write_hid_message(
                        cid=cid,
                        command=native_bootstrap.CTAP2_HID_COMMAND_CBOR,
                        payload=self._assertion_response(payload),
                    )
                else:
                    raise RuntimeError("unexpected CTAP2 HID command")
            except RuntimeError:
                self._write_hid_message(
                    cid=cid,
                    command=native_bootstrap.CTAP2_HID_COMMAND_ERROR,
                    payload=b"\x01",
                )
                break


def _signed_release_manifest_bytes(payload: dict[str, object]) -> bytes:
    payload_raw = canonical_mapping_bytes(payload)
    signature = RELEASE_MANIFEST_TEST_PRIVATE_KEY.sign(
        RELEASE_MANIFEST_SIGNATURE_DOMAIN + payload_raw
    )
    return canonical_mapping_bytes(
        {
            "payload": payload,
            "release_key_id": RELEASE_MANIFEST_KEY_ID,
            "release_public_key_b64": base64.b64encode(RELEASE_MANIFEST_TEST_PUBLIC_KEY_RAW).decode(
                "ascii"
            ),
            "signature_b64": base64.b64encode(signature).decode("ascii"),
        }
    )


def _external_authority_for_kit(kit: BootstrapKit) -> object:
    return test_only_external_bootstrap_credentials(
        owner_credential_id=kit["owner_credential_id"],
        owner_public_key_raw=kit["owner_public_key_raw"],
        target_public_key_der=kit["target_public_key_der"],
        target_signer=kit["target_signer"],
    )


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if hasattr(value, "model_dump"):
        path.write_bytes(canonical_bytes(value))  # type: ignore[arg-type]
    else:
        path.write_text(json.dumps(value, sort_keys=True) + "\n")
    path.chmod(0o600)


def _write_enrolled_owner_credential(
    path: Path,
    kit: BootstrapKit,
    *,
    minimum_sign_count: int = 0,
    require_user_verification: bool = False,
) -> None:
    enrolled_now = datetime.now(UTC)
    _write_json(
        path,
        {
            "schema_version": "tuntun.bootstrap.external-owner-credential.v1",
            "owner_credential_id": kit["owner_credential_id"],
            "target_id": "target:opaque-01",
            "owner_public_key_b64": base64.b64encode(kit["owner_public_key_raw"]).decode("ascii"),
            "target_public_key_der_b64": base64.b64encode(kit["target_public_key_der"]).decode(
                "ascii"
            ),
            "target_credential_id_b64": base64.b64encode(kit["target_credential_id"]).decode(
                "ascii"
            ),
            "minimum_sign_count": minimum_sign_count,
            "require_user_verification": require_user_verification,
            "valid_from": (enrolled_now - timedelta(minutes=1))
            .isoformat(timespec="microseconds")
            .replace("+00:00", "Z"),
            "valid_until": (enrolled_now + timedelta(days=30))
            .isoformat(timespec="microseconds")
            .replace("+00:00", "Z"),
        },
    )


def _target_proof_signing_bytes(
    *,
    owner_credential_id: str,
    target_id: str,
    authorization_record_sha256: str,
    target_public_key_der: bytes,
    challenge: bytes,
) -> bytes:
    return TARGET_CHALLENGE_DOMAIN + canonical_mapping_bytes(
        {
            "authorization_record_sha256": authorization_record_sha256,
            "challenge_b64": base64.b64encode(challenge).decode("ascii"),
            "owner_credential_id": owner_credential_id,
            "schema_version": "tuntun.bootstrap-target-proof.v1",
            "target_id": target_id,
            "target_public_key_sha256": sha256(target_public_key_der).hexdigest(),
        }
    )


def _kit(tmp_path: Path, *, mutation: str | None = None) -> BootstrapKit:
    owner_private = Ed25519PrivateKey.generate()
    owner_public = owner_private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    target_private = ec.generate_private_key(ec.SECP256R1())
    target_signer = SyntheticTargetSigner(target_private)
    target_public_der = target_signer.public_key_der()
    target_credential_id = b"synthetic-ctap2-credential"
    runtime_manifest_sha256 = "0" * 64 if mutation == "fabricated_zero_closure" else "d" * 64
    runtime_tar_sha256 = "0" * 64 if mutation == "fabricated_zero_closure" else "e" * 64
    candidate = tmp_path / "candidate"
    candidate.mkdir(parents=True)
    bin_dir = candidate / "bin"
    bin_dir.mkdir(mode=0o700)
    runtime_entrypoints: list[dict[str, object]] = []
    for entrypoint_name in native_bootstrap.REQUIRED_LIFECYCLE_ENTRYPOINTS:
        entrypoint = candidate / entrypoint_name
        entrypoint.write_bytes(b"#!/bin/sh\nexit 0\n")
        entrypoint.chmod(0o500)
        runtime_entrypoints.append(
            {
                "path": entrypoint_name,
                "sha256": sha256(entrypoint.read_bytes()).hexdigest(),
                "size": entrypoint.stat().st_size,
            }
        )
    native_launcher = candidate / "native/preflight-bootstrap/preflight-bootstrap"
    native_launcher.parent.mkdir(parents=True)
    native_launcher.write_bytes(b"native launcher\n")
    native_launcher.chmod(0o755)
    candidate_manifest_path = candidate / "release-manifest.json"
    candidate_manifest = {
        "schema_version": "tuntun.release-candidate.manifest.v1",
        "candidate_version": "0.1.0-beta.1",
        "release_tag": "v0.1.0-beta.1",
        "candidate_commit": "1" * 40,
        "candidate_tree": "2" * 40,
        "native_bootstrap_launcher_path": "native/preflight-bootstrap/preflight-bootstrap",
        "native_bootstrap_launcher_sha256": sha256(native_launcher.read_bytes()).hexdigest(),
        "source_policy_sha256": "c" * 64,
        "preflight_runtime_manifest_sha256": runtime_manifest_sha256,
        "preflight_runtime_tar_sha256": runtime_tar_sha256,
        "runtime_entrypoints": runtime_entrypoints,
    }
    candidate_manifest_bytes = _signed_release_manifest_bytes(candidate_manifest)
    candidate_manifest_path.write_bytes(candidate_manifest_bytes)
    execution_closure = DarwinTrustedExecutionClosure(
        platform_id="darwin-arm64",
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
        python_sha256="0" * 64 if mutation == "fabricated_zero_closure" else "1" * 64,
        runtime_manifest_sha256=runtime_manifest_sha256,
        preflight_runtime_tar_sha256=runtime_tar_sha256,
        native_spawn_bridge_sha256="0" * 64 if mutation == "fabricated_zero_closure" else "2" * 64,
    )
    candidate_manifest_sha256 = sha256(candidate_manifest_bytes).hexdigest()
    commitment = approval_commitment_sha256(
        authority_kind="one_use_bootstrap",
        target_id="target:opaque-01",
        candidate_commit="1" * 40,
        candidate_tree="2" * 40,
        candidate_manifest_sha256=candidate_manifest_sha256,
        source_policy_sha256="c" * 64,
        execution_closure=execution_closure,
    )
    record = BootstrapAuthorizationRecord(
        schema_version="1.0",
        purpose="phase1.household-core.bootstrap.v1",
        candidate_version="0.1.0-beta.1",
        release_tag="v0.1.0-beta.1",
        authority_generation=7,
        target_id="target:opaque-02" if mutation == "wrong_target" else "target:opaque-01",
        target_public_key_sha256=sha256(
            b"other-target" if mutation == "wrong_target_key" else target_public_der
        ).hexdigest(),
        candidate_commit="0" * 40 if mutation == "wrong_candidate" else "1" * 40,
        candidate_tree="2" * 40,
        candidate_manifest_sha256=(
            "0" * 64 if mutation == "wrong_candidate" else candidate_manifest_sha256
        ),
        source_policy_sha256="c" * 64,
        preflight_runtime_manifest_sha256=runtime_manifest_sha256,
        preflight_runtime_tar_sha256=runtime_tar_sha256,
        approval_commitment_sha256="0" * 64 if mutation == "wrong_candidate" else commitment,
        execution_closure=execution_closure,
        one_use_nonce="nonce:synthetic-bootstrap-01",
        valid_from=NOW - timedelta(minutes=1),
        valid_until=NOW if mutation == "stale" else NOW + timedelta(minutes=10),
    )
    signed_record_bytes = canonical_bytes(record)
    if mutation == "wrong_purpose":
        record_json = record.model_dump(mode="json")
        record_json["purpose"] = "phase1.household-core.preflight.v1"
        signed_record_bytes = canonical_mapping_bytes(record_json)
    signature = owner_private.sign(b"tuntun:bootstrap-authorization:v1\0" + signed_record_bytes)
    authorization_record_sha256 = sha256(signed_record_bytes).hexdigest()
    target_proof_challenge = b"target-proof-challenge-000000001"
    target_proof_authorization_sha256 = (
        "0" * 64 if mutation == "replayed_target_proof" else authorization_record_sha256
    )
    target_proof_signer = (
        SyntheticTargetSigner(ec.generate_private_key(ec.SECP256R1()))
        if mutation == "bad_target_signature"
        else target_signer
    )
    target_proof_signature = target_proof_signer.sign(
        _target_proof_signing_bytes(
            owner_credential_id="owner:external:v1",
            target_id="target:opaque-01",
            authorization_record_sha256=target_proof_authorization_sha256,
            target_public_key_der=target_public_der,
            challenge=target_proof_challenge,
        )
    )
    unsigned_presence = {
        "schema_version": "1.0",
        "owner_credential_id": "owner:external:v1",
        "target_id": "target:opaque-01",
        "authorization_record_sha256": authorization_record_sha256,
        "owner_public_key_sha256": sha256(owner_public).hexdigest(),
        **(
            {}
            if mutation == "missing_target_proof"
            else {
                "target_proof_challenge_b64": base64.b64encode(target_proof_challenge).decode(
                    "ascii"
                ),
                "target_proof_signature_b64": base64.b64encode(target_proof_signature).decode(
                    "ascii"
                ),
            }
        ),
        "authorized": mutation != "bad_owner_presence",
        "verified_at": _presence_timestamp(mutation),
    }
    receipt_digest = sha256(canonical_mapping_bytes(unsigned_presence)).hexdigest()
    authorization_path = tmp_path / "kit/authorization.json"
    authorization_path.parent.mkdir(parents=True, exist_ok=True)
    authorization_json = {
        "record": record.model_dump(mode="json"),
        "owner_credential_id": "owner:external:v1",
        "owner_presence_receipt_sha256": receipt_digest,
        "signature_b64": base64.b64encode(signature).decode("ascii"),
    }
    if mutation == "wrong_purpose":
        authorization_json["record"]["purpose"] = "phase1.household-core.preflight.v1"  # type: ignore[index]
        authorization_path.write_bytes(canonical_mapping_bytes(authorization_json))
        authorization_path.chmod(0o600)
    else:
        _write_json(
            authorization_path,
            SignedBootstrapAuthorization(
                record=record,
                owner_credential_id="owner:external:v1",
                owner_presence_receipt_sha256=receipt_digest,
                signature_b64=base64.b64encode(signature).decode("ascii"),
            ),
        )
    if mutation == "candidate_manifest_drift":
        candidate_manifest_path.write_bytes(
            _signed_release_manifest_bytes({**candidate_manifest, "candidate_tree": "3" * 40})
        )
    owner_trust_path = (
        candidate / "owner-trust.json"
        if mutation == "owner_trust_inside_candidate"
        else tmp_path / "kit/owner-trust.json"
    )
    _write_json(
        owner_trust_path,
        {
            "schema_version": "1.0",
            **({} if mutation == "missing_owner_target" else {"target_id": "target:opaque-01"}),
            "owner_credential_id": "owner:external:v1",
            "owner_public_key_b64": base64.b64encode(owner_public).decode("ascii"),
            "target_public_key_der_b64": base64.b64encode(target_public_der).decode("ascii"),
        },
    )
    enrolled_owner_credential = tmp_path / "enrolled/bootstrap-owner-credential-v1.json"
    enrolled_now = datetime.now(UTC)
    _write_json(
        enrolled_owner_credential,
        {
            "schema_version": "tuntun.bootstrap.external-owner-credential.v1",
            "owner_credential_id": "owner:external:v1",
            "target_id": "target:opaque-01",
            "owner_public_key_b64": base64.b64encode(owner_public).decode("ascii"),
            "target_public_key_der_b64": base64.b64encode(target_public_der).decode("ascii"),
            "target_credential_id_b64": base64.b64encode(target_credential_id).decode("ascii"),
            "minimum_sign_count": 0,
            "require_user_verification": False,
            "valid_from": (enrolled_now - timedelta(minutes=1))
            .isoformat(timespec="microseconds")
            .replace("+00:00", "Z"),
            "valid_until": (enrolled_now + timedelta(days=30))
            .isoformat(timespec="microseconds")
            .replace("+00:00", "Z"),
        },
    )
    presence_signature = owner_private.sign(
        b"tuntun:bootstrap-owner-presence:v1\0" + canonical_mapping_bytes(unsigned_presence)
    )
    presence_path = tmp_path / "kit/owner-presence.json"
    _write_json(
        presence_path,
        {
            **unsigned_presence,
            "receipt_signature_b64": base64.b64encode(presence_signature).decode("ascii"),
        },
    )
    return {
        "candidate": candidate,
        "authorization": authorization_path,
        "owner_trust": owner_trust_path,
        "presence": presence_path,
        "enrolled_owner_credential": enrolled_owner_credential,
        "nonce": "nonce:synthetic-bootstrap-01",
        "owner_credential_id": "owner:external:v1",
        "owner_public_key_raw": owner_public,
        "target_public_key_der": target_public_der,
        "target_credential_id": target_credential_id,
        "target_signer": target_signer,
    }


def test_clean_home_uses_descriptor_verified_candidate_and_external_owner_kit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    kit = _kit(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr("tuntun_core.deploy.bootstrap_preflight.secure_utc_now", lambda: NOW)

    with (
        _external_authority_for_kit(kit) as authority,
        test_only_verified_candidate_context(
            kit["candidate"],
            external_owner_authority=authority,
        ),
    ):
        verified = production_clean_bootstrap_preflight(
            candidate_dir=kit["candidate"],
            authorization_path=kit["authorization"],
            owner_trust_path=kit["owner_trust"],
            owner_presence_receipt_path=kit["presence"],
            home=home,
        )

    assert type(verified) is VerifiedBootstrapPreflight
    assert verified.report.ok is True
    assert verified.authority_kind == "one_use_bootstrap"
    assert verified.approval.one_use_nonce == kit["nonce"]
    assert verified.owner_public_key_raw == kit["owner_public_key_raw"]
    assert verified.owner_key_id == "owner:authority:v7"
    assert verified.authority_generation == 7
    assert verified.target_public_key_der == kit["target_public_key_der"]


def _run_registered_native_handoff(
    *,
    kit: BootstrapKit,
    home: Path,
    context_fd: int,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    enrolled_owner_credential: Path | None = None,
) -> tuple[int | str | None, dict[str, object]]:
    native_launcher = kit["candidate"] / "native/preflight-bootstrap/preflight-bootstrap"
    runtime_root = home.parent / "runtime"
    runtime_root.mkdir()
    runtime_manifest = home.parent / "runtime-manifest.json"
    runtime_manifest.write_text("{}")
    source_policy = home.parent / "source-policy.json"
    source_policy.write_text("{}")
    runtime_python = runtime_root / "bin/python3.12"
    runtime_python.parent.mkdir()
    runtime_python.write_text("#!/bin/sh\nexit 0\n")
    opened = [
        os.open(native_launcher, os.O_RDONLY),
        os.open(kit["candidate"] / "release-manifest.json", os.O_RDONLY),
        os.open(kit["authorization"], os.O_RDONLY),
        os.open(kit["owner_trust"], os.O_RDONLY),
        os.open(kit["presence"], os.O_RDONLY),
        os.open(enrolled_owner_credential or kit["enrolled_owner_credential"], os.O_RDONLY),
        os.open(runtime_root, os.O_RDONLY),
        os.open(runtime_manifest, os.O_RDONLY),
        os.open(source_policy, os.O_RDONLY),
        os.open(runtime_python, os.O_RDONLY),
    ]
    native_launcher_fd = opened[0]
    monkeypatch.setattr("tuntun_core.deploy.bootstrap_preflight.secure_utc_now", lambda: NOW)
    monkeypatch.setattr(
        native_bootstrap,
        "_process_executable_fd_identity_matches",
        lambda _pid, fd: fd == native_launcher_fd,
    )
    monkeypatch.setattr(
        native_bootstrap,
        "_open_trusted_clean_command_runner",
        lambda **_kwargs: native_bootstrap._TestOnlyCleanBootstrapRunner(),
    )

    try:
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "native-bootstrap-cli",
                "--native-bootstrap-context-fd",
                str(context_fd),
                "--native-launcher",
                os.fspath(native_launcher),
                "--native-launcher-fd",
                str(native_launcher_fd),
                "--candidate-dir",
                os.fspath(kit["candidate"]),
                "--manifest-fd",
                str(opened[1]),
                "--authorization",
                os.fspath(kit["authorization"]),
                "--authorization-fd",
                str(opened[2]),
                "--owner-trust",
                os.fspath(kit["owner_trust"]),
                "--owner-trust-fd",
                str(opened[3]),
                "--owner-presence",
                os.fspath(kit["presence"]),
                "--owner-presence-fd",
                str(opened[4]),
                "--enrolled-owner-credential-fd",
                str(opened[5]),
                "--runtime-root",
                os.fspath(runtime_root),
                "--runtime-root-fd",
                str(opened[6]),
                "--runtime-manifest",
                os.fspath(runtime_manifest),
                "--runtime-manifest-fd",
                str(opened[7]),
                "--source-policy-fd",
                str(opened[8]),
                "--runtime-python-fd",
                str(opened[9]),
                "--home",
                os.fspath(home),
            ],
        )
        with pytest.raises(SystemExit) as exited:
            native_bootstrap_cli.main()
    finally:
        for fd in opened:
            with suppress(OSError):
                os.close(fd)

    captured = capsys.readouterr()
    return (
        cast(int | str | None, exited.value.code),
        cast(dict[str, object], json.loads(captured.out)),
    )


def test_registered_native_handoff_opens_default_external_target_credential(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    kit = _kit(tmp_path)
    home = tmp_path / "home"
    home.mkdir()

    with SyntheticCTAP2HIDAuthenticator(target_signer=kit["target_signer"]) as authenticator:
        exit_code, report = _run_registered_native_handoff(
            kit=kit,
            home=home,
            context_fd=authenticator.client_fd,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )

    assert exit_code == 0
    assert report["ok"] is True
    assert report["authority_kind"] == "one_use_bootstrap"
    assert len(authenticator.requests) == 1
    request = authenticator.requests[0]
    assert request[1] == native_bootstrap.BOOTSTRAP_CTAP2_RP_ID
    assert request[5] == {"up": True}
    reused_receipt_challenge_hash = sha256(
        native_bootstrap._webauthn_client_data_json(
            TARGET_CHALLENGE_DOMAIN + b"target-proof-challenge-000000001"
        )
    ).digest()
    assert request[2] != reused_receipt_challenge_hash
    for request in authenticator.requests:
        raw_request = repr(request)
        assert "private" not in raw_request.lower()
        assert "keychain" not in raw_request.lower()


def test_registered_native_handoff_rejects_forged_kit_not_enrolled_owner_root(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    enrolled = _kit(tmp_path / "enrolled")
    forged = _kit(tmp_path / "forged")
    home = tmp_path / "home"
    home.mkdir()

    with SyntheticCTAP2HIDAuthenticator(target_signer=forged["target_signer"]) as authenticator:
        exit_code, report = _run_registered_native_handoff(
            kit=forged,
            home=home,
            context_fd=authenticator.client_fd,
            enrolled_owner_credential=enrolled["enrolled_owner_credential"],
            monkeypatch=monkeypatch,
            capsys=capsys,
        )

    assert exit_code == 78
    assert report["ok"] is False
    assert report["checks"][0]["reason"] == "trusted_bootstrap_unavailable"
    assert authenticator.requests == []


def test_registered_native_handoff_rejects_replayed_target_assertion(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    kit = _kit(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    stale_client_data_hash = sha256(
        native_bootstrap._webauthn_client_data_json(
            TARGET_CHALLENGE_DOMAIN + b"target-proof-challenge-000000001"
        )
    ).digest()

    with SyntheticCTAP2HIDAuthenticator(
        target_signer=kit["target_signer"],
        replay_client_data_hash=stale_client_data_hash,
    ) as authenticator:
        exit_code, report = _run_registered_native_handoff(
            kit=kit,
            home=home,
            context_fd=authenticator.client_fd,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )

    assert exit_code == 78
    assert report["ok"] is False
    assert report["checks"][0]["reason"] == "trusted_bootstrap_unavailable"
    assert len(authenticator.requests) == 1
    assert authenticator.requests[0][2] != stale_client_data_hash


def test_fresh_target_challenge_is_one_use_and_replay_denied(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    kit = _kit(tmp_path)
    envelope = bootstrap_preflight.BootstrapAuthorizationVerifier.load_envelope_bytes(
        kit["authorization"].read_bytes()
    )
    owner_trust = bootstrap_preflight._load_owner_trust_bytes(  # noqa: SLF001
        kit["owner_trust"].read_bytes(),
        expected_target_id=envelope.record.target_id,
    )
    owner_presence = bootstrap_preflight._load_presence_receipt_bytes(  # noqa: SLF001
        kit["presence"].read_bytes(),
        owner_trust=owner_trust,
        authorization_record_sha256=sha256(canonical_bytes(envelope.record)).hexdigest(),
        expected_receipt_sha256=envelope.owner_presence_receipt_sha256,
        now=NOW,
    )
    candidate = native_bootstrap.read_candidate_manifest(kit["candidate"])
    monkeypatch.setattr(bootstrap_preflight.secrets, "token_bytes", lambda size: b"\x42" * size)

    challenge = bootstrap_preflight._issue_fresh_target_proof_challenge(  # noqa: SLF001
        envelope=envelope,
        candidate=candidate,
        owner_trust=owner_trust,
        owner_presence=owner_presence,
        now=NOW,
    )
    bootstrap_preflight._consume_fresh_target_proof_challenge(challenge, now=NOW)  # noqa: SLF001

    with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
        bootstrap_preflight._consume_fresh_target_proof_challenge(challenge, now=NOW)  # noqa: SLF001

    with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
        bootstrap_preflight._issue_fresh_target_proof_challenge(  # noqa: SLF001
            envelope=envelope,
            candidate=candidate,
            owner_trust=owner_trust,
            owner_presence=owner_presence,
            now=NOW,
        )
    monkeypatch.setattr(bootstrap_preflight.secrets, "token_bytes", lambda size: b"\x43" * size)
    expired_challenge = bootstrap_preflight._issue_fresh_target_proof_challenge(  # noqa: SLF001
        envelope=envelope,
        candidate=candidate,
        owner_trust=owner_trust,
        owner_presence=owner_presence,
        now=NOW,
    )

    with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
        bootstrap_preflight._consume_fresh_target_proof_challenge(  # noqa: SLF001
            expired_challenge,
            now=NOW + bootstrap_preflight.TARGET_LIVE_CHALLENGE_TTL,
        )


def test_registered_native_handoff_requires_enrolled_uv_policy(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    kit = _kit(tmp_path)
    _write_enrolled_owner_credential(
        kit["enrolled_owner_credential"],
        kit,
        require_user_verification=True,
    )
    home = tmp_path / "home"
    home.mkdir()

    with SyntheticCTAP2HIDAuthenticator(target_signer=kit["target_signer"]) as authenticator:
        exit_code, report = _run_registered_native_handoff(
            kit=kit,
            home=home,
            context_fd=authenticator.client_fd,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )

    assert exit_code == 78
    assert report["ok"] is False
    assert report["checks"][0]["reason"] == "trusted_bootstrap_unavailable"
    assert len(authenticator.requests) == 1
    assert authenticator.requests[0][5] == {"up": True, "uv": True}


def test_registered_native_handoff_rejects_stale_webauthn_sign_count(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    kit = _kit(tmp_path)
    _write_enrolled_owner_credential(
        kit["enrolled_owner_credential"],
        kit,
        minimum_sign_count=1,
    )
    home = tmp_path / "home"
    home.mkdir()

    with SyntheticCTAP2HIDAuthenticator(
        target_signer=kit["target_signer"],
        sign_count=1,
    ) as authenticator:
        exit_code, report = _run_registered_native_handoff(
            kit=kit,
            home=home,
            context_fd=authenticator.client_fd,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )

    assert exit_code == 78
    assert report["ok"] is False
    assert report["checks"][0]["reason"] == "trusted_bootstrap_unavailable"
    assert len(authenticator.requests) == 1


@pytest.mark.parametrize(
    "extra_flags",
    (
        native_bootstrap.WEBAUTHN_RFU_FLAGS,
        native_bootstrap.WEBAUTHN_ATTESTED_CREDENTIAL_DATA_FLAG,
        native_bootstrap.WEBAUTHN_EXTENSION_DATA_FLAG,
    ),
)
def test_registered_native_handoff_rejects_webauthn_hardening_flags(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    extra_flags: int,
) -> None:
    kit = _kit(tmp_path)
    home = tmp_path / "home"
    home.mkdir()

    with SyntheticCTAP2HIDAuthenticator(
        target_signer=kit["target_signer"],
        extra_authenticator_flags=extra_flags,
    ) as authenticator:
        exit_code, report = _run_registered_native_handoff(
            kit=kit,
            home=home,
            context_fd=authenticator.client_fd,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )

    assert exit_code == 78
    assert report["ok"] is False
    assert report["checks"][0]["reason"] == "trusted_bootstrap_unavailable"
    assert len(authenticator.requests) == 1


def test_registered_native_handoff_requires_ctap2_hid_cbor_capability(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    kit = _kit(tmp_path)
    home = tmp_path / "home"
    home.mkdir()

    with SyntheticCTAP2HIDAuthenticator(
        target_signer=kit["target_signer"],
        ctap2_capabilities=0x00,
    ) as authenticator:
        exit_code, report = _run_registered_native_handoff(
            kit=kit,
            home=home,
            context_fd=authenticator.client_fd,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )

    assert exit_code == 78
    assert report["ok"] is False
    assert report["checks"][0]["reason"] == "trusted_bootstrap_unavailable"
    assert authenticator.requests == []


def test_registered_native_handoff_rejects_self_asserted_software_broker_claim(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    kit = _kit(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    software_claim = tmp_path / "software-broker-claim.json"
    software_claim.write_bytes(
        canonical_mapping_bytes(
            {
                "key_storage": "external_hardware",
                "operation": "sign_p256",
                "proof_type": "p256_ecdsa_sha256",
                "schema_version": "tuntun.external-target-credential-signature.v1",
            }
        )
    )
    software_fd = os.open(software_claim, os.O_RDONLY)
    try:
        exit_code, report = _run_registered_native_handoff(
            kit=kit,
            home=home,
            context_fd=software_fd,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
    finally:
        os.close(software_fd)

    assert exit_code == 78
    assert report["ok"] is False
    assert report["checks"][0]["reason"] == "trusted_bootstrap_unavailable"


def test_registered_native_handoff_rejects_ctap2_assertion_without_user_presence(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    kit = _kit(tmp_path)
    home = tmp_path / "home"
    home.mkdir()

    with SyntheticCTAP2HIDAuthenticator(
        target_signer=kit["target_signer"],
        user_present=False,
    ) as authenticator:
        exit_code, report = _run_registered_native_handoff(
            kit=kit,
            home=home,
            context_fd=authenticator.client_fd,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )

    assert exit_code == 78
    assert report["ok"] is False
    assert report["checks"][0]["reason"] == "trusted_bootstrap_unavailable"


def test_installer_consumes_exact_verified_preflight_once_without_claim_dir_authority(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FrozenSealClock:
        @staticmethod
        def now(tz: object = None) -> datetime:
            return NOW if tz is not None else NOW.replace(tzinfo=None)

    kit = _kit(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr("tuntun_core.deploy.bootstrap_preflight.secure_utc_now", lambda: NOW)
    monkeypatch.setattr("tuntun_core.deploy.native_bootstrap.datetime", FrozenSealClock)

    with (
        _external_authority_for_kit(kit) as authority,
        test_only_verified_candidate_context(
            kit["candidate"],
            external_owner_authority=authority,
        ),
    ):
        verified = production_clean_bootstrap_preflight(
            candidate_dir=kit["candidate"],
            authorization_path=kit["authorization"],
            owner_trust_path=kit["owner_trust"],
            owner_presence_receipt_path=kit["presence"],
            home=home,
        )

    claim = consume_verified_bootstrap_preflight(
        verified,
        installer_id="installer:phase1-task2",
    )

    assert type(claim) is BootstrapConsumptionClaim
    assert claim.claim_path.parent == kit["candidate"].parent / "bootstrap-claims"
    with pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"):
        consume_verified_bootstrap_preflight(
            verified,
            installer_id="installer:phase1-task2",
        )


@pytest.mark.parametrize(
    "mutation",
    (
        "stale",
        "wrong_purpose",
        "wrong_target",
        "wrong_target_key",
        "wrong_candidate",
        "bad_owner_presence",
        "missing_target_proof",
        "replayed_target_proof",
        "missing_owner_target",
        "candidate_manifest_drift",
        "bad_target_signature",
        "owner_trust_inside_candidate",
    ),
)
def test_clean_bootstrap_rejects_every_unbound_or_changed_input_before_mutation(
    tmp_path: Path,
    mutation: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    kit = _kit(tmp_path, mutation=mutation)
    monkeypatch.setattr("tuntun_core.deploy.bootstrap_preflight.secure_utc_now", lambda: NOW)

    with (
        _external_authority_for_kit(kit) as authority,
        pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"),
        test_only_verified_candidate_context(
            kit["candidate"],
            external_owner_authority=authority,
        ),
    ):
        production_clean_bootstrap_preflight(
            candidate_dir=kit["candidate"],
            authorization_path=kit["authorization"],
            owner_trust_path=kit["owner_trust"],
            owner_presence_receipt_path=kit["presence"],
            home=tmp_path / "home",
        )


def test_clean_bootstrap_rejects_owner_presence_timestamp_without_six_fraction_digits(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    kit = _kit(tmp_path, mutation="owner_presence_timestamp_without_fraction")
    monkeypatch.setattr("tuntun_core.deploy.bootstrap_preflight.secure_utc_now", lambda: NOW)

    with (
        _external_authority_for_kit(kit) as authority,
        pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"),
        test_only_verified_candidate_context(
            kit["candidate"],
            external_owner_authority=authority,
        ),
    ):
        production_clean_bootstrap_preflight(
            candidate_dir=kit["candidate"],
            authorization_path=kit["authorization"],
            owner_trust_path=kit["owner_trust"],
            owner_presence_receipt_path=kit["presence"],
            home=tmp_path / "home",
        )
    assert not (tmp_path / "home/Library/Application Support/Tuntun").exists()


def test_clean_bootstrap_requires_bound_external_credential_before_commands(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    kit = _kit(tmp_path)
    monkeypatch.setattr("tuntun_core.deploy.bootstrap_preflight.secure_utc_now", lambda: NOW)

    class MarkerWithRejectedCredential:
        allows_owner_kit_target_proof = True

        def __init__(self) -> None:
            self.calls = 0

        def open_bound_credential(self, owner_trust: object) -> object:
            self.calls += 1
            raise RuntimeError("trusted bootstrap unavailable")

    class ExplodingRunner:
        calls = 0

        def run(self, _argv: tuple[str, ...]) -> object:
            self.calls += 1
            raise AssertionError("bootstrap commands must not run without external credential")

    authority = MarkerWithRejectedCredential()
    runner = ExplodingRunner()

    with (
        pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"),
        test_only_verified_candidate_context(
            kit["candidate"],
            runner=runner,
            external_owner_authority=authority,
        ),
    ):
        production_clean_bootstrap_preflight(
            candidate_dir=kit["candidate"],
            authorization_path=kit["authorization"],
            owner_trust_path=kit["owner_trust"],
            owner_presence_receipt_path=kit["presence"],
            home=tmp_path / "home",
        )

    assert authority.calls == 1
    assert runner.calls == 0
    assert not (tmp_path / "home/Library/Application Support/Tuntun").exists()


def test_clean_bootstrap_requires_external_target_key_sampler_match_before_commands(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    kit = _kit(tmp_path)
    monkeypatch.setattr("tuntun_core.deploy.bootstrap_preflight.secure_utc_now", lambda: NOW)
    wrong_target_signer = SyntheticTargetSigner(ec.generate_private_key(ec.SECP256R1()))

    class Runner:
        calls = 0

        def run(self, _argv: tuple[str, ...]) -> object:
            self.calls += 1
            raise AssertionError("bootstrap commands must not run with substituted target key")

    runner = Runner()

    with (
        test_only_external_bootstrap_credentials(
            owner_credential_id=kit["owner_credential_id"],
            owner_public_key_raw=kit["owner_public_key_raw"],
            target_public_key_der=kit["target_public_key_der"],
            target_signer=wrong_target_signer,
        ) as authority,
        pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"),
        test_only_verified_candidate_context(
            kit["candidate"],
            runner=runner,
            external_owner_authority=authority,
        ),
    ):
        production_clean_bootstrap_preflight(
            candidate_dir=kit["candidate"],
            authorization_path=kit["authorization"],
            owner_trust_path=kit["owner_trust"],
            owner_presence_receipt_path=kit["presence"],
            home=tmp_path / "home",
        )

    assert runner.calls == 0


@pytest.mark.parametrize("fake", ("target:opaque-01", object(), ProtocolApprovalFake()))
def test_production_bootstrap_does_not_accept_strings_objects_or_protocol_fakes(
    tmp_path: Path,
    fake: object,
) -> None:
    kit = _kit(tmp_path)

    with pytest.raises(TypeError):
        cast(Any, production_clean_bootstrap_preflight)(
            candidate_dir=kit["candidate"],
            verified_approval=fake,
            home=tmp_path / "home",
        )
    with pytest.raises(TypeError):
        cast(Any, production_clean_bootstrap_preflight)(
            candidate_dir=kit["candidate"],
            target_sampler=fake,
            home=tmp_path / "home",
        )


def test_production_bootstrap_does_not_accept_caller_created_verified_approval(
    tmp_path: Path,
) -> None:
    kit = _kit(tmp_path)
    caller_created = VerifiedBootstrapApproval(
        target_id="target:opaque-01",
        approval_commitment_sha256="a" * 64,
        source_policy_sha256="c" * 64,
        execution_closure=DarwinTrustedExecutionClosure(
            platform_id="darwin-arm64",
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
            python_sha256="1" * 64,
            runtime_manifest_sha256="d" * 64,
            preflight_runtime_tar_sha256="e" * 64,
            native_spawn_bridge_sha256="2" * 64,
        ),
        one_use_nonce="nonce:synthetic-bootstrap-01",
        candidate_commit="1" * 40,
        candidate_tree="2" * 40,
        candidate_manifest_sha256="3" * 64,
    )

    with pytest.raises(TypeError):
        cast(Any, production_clean_bootstrap_preflight)(
            candidate_dir=kit["candidate"],
            verified_approval=caller_created,
            home=tmp_path / "home",
        )


def test_restart_upgrade_and_repair_reject_bootstrap_authority(tmp_path: Path) -> None:
    for mode in ("verify-installed", "upgrade", "repair"):
        with pytest.raises(RuntimeError, match="^trusted owner target unavailable$"):
            production_installed_approval(
                mode=mode,
                home=tmp_path / "home",
            )


def test_process_local_external_owner_registry_is_not_production_authority(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    kit = _kit(tmp_path)
    monkeypatch.setattr("tuntun_core.deploy.bootstrap_preflight.secure_utc_now", lambda: NOW)

    with (
        pytest.raises(RuntimeError, match="^trusted bootstrap unavailable$"),
        test_only_verified_candidate_context(
            kit["candidate"],
            external_owner_authority=object(),
        ),
    ):
        production_clean_bootstrap_preflight(
            candidate_dir=kit["candidate"],
            authorization_path=kit["authorization"],
            owner_trust_path=kit["owner_trust"],
            owner_presence_receipt_path=kit["presence"],
            home=tmp_path / "home",
        )
