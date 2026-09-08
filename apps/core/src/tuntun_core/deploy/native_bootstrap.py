from __future__ import annotations

import base64
import hashlib
import os
import secrets
import select
import signal
import stat
import sys
import time
import weakref
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Literal, cast

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from tuntun_contracts.base import canonical_mapping_bytes, parse_bounded_json_value

from tuntun_core.deploy.host_approval import (
    read_owner_only_fd_bounded,
    read_owner_only_nofollow_bounded,
)

if TYPE_CHECKING:
    from tuntun_core.deploy.bootstrap_preflight import (
        VerifiedBootstrapApproval,
    )
    from tuntun_core.deploy.preflight import PreflightReport

MAX_BOOTSTRAP_JSON_BYTES = 65_536
RELEASE_MANIFEST_NAME = "release-manifest.json"
RELEASE_CANDIDATE_VERSION = "0.1.0-beta.1"
RELEASE_TAG = "v0.1.0-beta.1"
RELEASE_MANIFEST_SIGNATURE_DOMAIN = b"tuntun:release-candidate-manifest:v1\0"
RELEASE_MANIFEST_SIGNER_KEY_ID = "tuntun.release-manifest.signer.v1"
RELEASE_MANIFEST_SIGNER_PUBLIC_KEY_SHA256 = (
    "9f4a83255b76dc5a2b0f4e6f3d6bd7c27f841934b8ff2615e8d149bdc5a6f193"
)
BOOTSTRAP_OWNER_CREDENTIAL_SERVICE = "tuntun.bootstrap.external-owner-credential"
BOOTSTRAP_OWNER_CREDENTIAL_ACCOUNT = "current-v1"
BOOTSTRAP_TARGET_KEY_ID = "tuntun.bootstrap.target-signing.v1"
_ACTIVE_CONTEXTS: list[NativeBootstrapContext] = []
PREFLIGHT_RUNTIME_MANIFEST_NAME = "preflight-runtime-manifest.json"
PREFLIGHT_SOURCE_POLICY_RELATIVE_PATH = Path("security/phase1-preflight-source-policy-v1.json")
PREFLIGHT_RUNTIME_PYTHON_RELATIVE_PATH = Path("bin/python3.12")
MAX_RUNTIME_MANIFEST_BYTES = 512 * 1024
MAX_SOURCE_POLICY_BYTES = 256 * 1024
MAX_RUNTIME_EXECUTABLE_BYTES = 256 * 1024 * 1024
REQUIRED_LIFECYCLE_ENTRYPOINTS = ("bin/tuntunctl", "bin/tuntun-core-service")
MAX_EXTERNAL_CREDENTIAL_FRAME_BYTES = 7609
EXTERNAL_CREDENTIAL_IO_TIMEOUT_SECONDS = 5.0
EXTERNAL_CREDENTIAL_TRANSACTION_TIMEOUT_SECONDS = 45.0
BOOTSTRAP_TARGET_CHALLENGE_DOMAIN = b"tuntun:bootstrap-target-key:v1\0"
BOOTSTRAP_CTAP2_RP_ID = "tuntun.bootstrap.local"
BOOTSTRAP_CTAP2_ORIGIN = "tuntun://bootstrap"
CTAP2_HID_PACKET_BYTES = 64
CTAP2_HID_BROADCAST_CID = b"\xff\xff\xff\xff"
CTAP2_HID_COMMAND_INIT = 0x06
CTAP2_HID_COMMAND_CBOR = 0x10
CTAP2_HID_COMMAND_ERROR = 0x3F
CTAP2_HID_COMMAND_KEEPALIVE = 0x3B
CTAP2_GET_ASSERTION = 0x02
CTAP2_STATUS_SUCCESS = 0x00
CTAP2_HID_CAPABILITY_CBOR = 0x04
WEBAUTHN_USER_PRESENT_FLAG = 0x01
WEBAUTHN_USER_VERIFIED_FLAG = 0x04
WEBAUTHN_RFU_FLAGS = 0x22
WEBAUTHN_ATTESTED_CREDENTIAL_DATA_FLAG = 0x40
WEBAUTHN_EXTENSION_DATA_FLAG = 0x80


@dataclass(frozen=True, slots=True)
class ReleaseRuntimeEntrypoint:
    path: str
    sha256: str
    size: int


@dataclass(frozen=True, slots=True)
class ReleaseCandidateManifest:
    schema_version: Literal["tuntun.release-candidate.manifest.v1"]
    candidate_version: Literal["0.1.0-beta.1"]
    release_tag: Literal["v0.1.0-beta.1"]
    candidate_commit: str
    candidate_tree: str
    native_bootstrap_launcher_path: str
    native_bootstrap_launcher_sha256: str
    runtime_entrypoints: tuple[ReleaseRuntimeEntrypoint, ...]
    source_policy_sha256: str
    preflight_runtime_manifest_sha256: str
    preflight_runtime_tar_sha256: str


@dataclass(frozen=True, slots=True)
class CandidateContext:
    root: Path
    manifest_path: Path
    manifest: ReleaseCandidateManifest
    manifest_file_sha256: str


@dataclass(frozen=True, slots=True)
class ExternalBootstrapOwnerCredential:
    schema_version: Literal["tuntun.bootstrap.external-owner-credential.v1"]
    owner_credential_id: str
    target_id: str
    owner_public_key_raw: bytes
    target_public_key_der: bytes
    target_credential_id: bytes
    minimum_sign_count: int
    require_user_verification: bool
    valid_from: datetime
    valid_until: datetime


@dataclass(frozen=True, slots=True)
class _WebAuthnAssertion:
    authenticator_data: bytes
    client_data_json: bytes
    signature: bytes


def _b64url_no_padding(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _webauthn_client_data_json(payload: bytes) -> bytes:
    if type(payload) is not bytes or not payload or len(payload) > 4096:
        raise RuntimeError("trusted bootstrap unavailable")
    return canonical_mapping_bytes(
        {
            "challenge": _b64url_no_padding(payload),
            "origin": BOOTSTRAP_CTAP2_ORIGIN,
            "type": "webauthn.get",
        }
    )


def _cbor_head(major_type: int, value: int) -> bytes:
    if not 0 <= major_type <= 7 or value < 0:
        raise RuntimeError("trusted bootstrap unavailable")
    prefix = major_type << 5
    if value < 24:
        return bytes((prefix | value,))
    if value <= 0xFF:
        return bytes((prefix | 24, value))
    if value <= 0xFFFF:
        return bytes((prefix | 25, (value >> 8) & 0xFF, value & 0xFF))
    if value <= 0xFFFFFFFF:
        return bytes(
            (
                prefix | 26,
                (value >> 24) & 0xFF,
                (value >> 16) & 0xFF,
                (value >> 8) & 0xFF,
                value & 0xFF,
            )
        )
    raise RuntimeError("trusted bootstrap unavailable")


def _cbor_encode(value: object) -> bytes:
    if type(value) is bool:
        return b"\xf5" if value else b"\xf4"
    if type(value) is int:
        if value < 0:
            raise RuntimeError("trusted bootstrap unavailable")
        return _cbor_head(0, value)
    if type(value) is bytes:
        return _cbor_head(2, len(value)) + value
    if type(value) is str:
        raw = value.encode("utf-8")
        return _cbor_head(3, len(raw)) + raw
    if type(value) in {tuple, list}:
        sequence = cast(tuple[object, ...], tuple(value))  # type: ignore[arg-type]
        return _cbor_head(4, len(sequence)) + b"".join(_cbor_encode(item) for item in sequence)
    if type(value) is dict:
        items = tuple(cast(dict[object, object], value).items())
        encoded_items = tuple(
            (_cbor_encode(key), _cbor_encode(item_value)) for key, item_value in items
        )
        return _cbor_head(5, len(encoded_items)) + b"".join(
            key + item_value for key, item_value in sorted(encoded_items, key=lambda item: item[0])
        )
    raise RuntimeError("trusted bootstrap unavailable")


def _cbor_read_length(raw: bytes, offset: int, additional: int) -> tuple[int, int]:
    if additional < 24:
        return additional, offset
    if additional == 24:
        if offset + 1 > len(raw):
            raise RuntimeError("trusted bootstrap unavailable")
        return raw[offset], offset + 1
    if additional == 25:
        if offset + 2 > len(raw):
            raise RuntimeError("trusted bootstrap unavailable")
        return int.from_bytes(raw[offset : offset + 2], "big"), offset + 2
    if additional == 26:
        if offset + 4 > len(raw):
            raise RuntimeError("trusted bootstrap unavailable")
        return int.from_bytes(raw[offset : offset + 4], "big"), offset + 4
    raise RuntimeError("trusted bootstrap unavailable")


def _cbor_decode_item(raw: bytes, offset: int, depth: int) -> tuple[object, int]:
    if depth <= 0 or offset >= len(raw):
        raise RuntimeError("trusted bootstrap unavailable")
    initial = raw[offset]
    offset += 1
    major_type = initial >> 5
    additional = initial & 0x1F
    value, offset = _cbor_read_length(raw, offset, additional)
    if value > MAX_EXTERNAL_CREDENTIAL_FRAME_BYTES:
        raise RuntimeError("trusted bootstrap unavailable")
    if major_type == 0:
        return value, offset
    if major_type == 2:
        end = offset + value
        if end > len(raw):
            raise RuntimeError("trusted bootstrap unavailable")
        return raw[offset:end], end
    if major_type == 3:
        end = offset + value
        if end > len(raw):
            raise RuntimeError("trusted bootstrap unavailable")
        try:
            return raw[offset:end].decode("utf-8"), end
        except UnicodeDecodeError:
            raise RuntimeError("trusted bootstrap unavailable") from None
    if major_type == 4:
        items: list[object] = []
        for _index in range(value):
            item, offset = _cbor_decode_item(raw, offset, depth - 1)
            items.append(item)
        return tuple(items), offset
    if major_type == 5:
        result: dict[object, object] = {}
        for _index in range(value):
            key, offset = _cbor_decode_item(raw, offset, depth - 1)
            item_value, offset = _cbor_decode_item(raw, offset, depth - 1)
            if type(key) not in {int, str} or key in result:
                raise RuntimeError("trusted bootstrap unavailable")
            result[key] = item_value
        return result, offset
    if major_type == 7:
        if initial == 0xF4:
            return False, offset
        if initial == 0xF5:
            return True, offset
    raise RuntimeError("trusted bootstrap unavailable")


def _cbor_decode(raw: bytes) -> object:
    if not raw or len(raw) > MAX_EXTERNAL_CREDENTIAL_FRAME_BYTES:
        raise RuntimeError("trusted bootstrap unavailable")
    value, offset = _cbor_decode_item(raw, 0, 8)
    if offset != len(raw):
        raise RuntimeError("trusted bootstrap unavailable")
    return value


@dataclass(slots=True)
class _CTAP2HIDTransport:
    fd: int
    _cid: bytes = CTAP2_HID_BROADCAST_CID
    _monotonic: Callable[[], float] = time.monotonic

    def _transaction_deadline(self, deadline_monotonic: float | None) -> float:
        if deadline_monotonic is not None:
            return deadline_monotonic
        return self._monotonic() + EXTERNAL_CREDENTIAL_TRANSACTION_TIMEOUT_SECONDS

    def initialize(self, *, deadline_monotonic: float | None = None) -> None:
        deadline_monotonic = self._transaction_deadline(deadline_monotonic)
        nonce = secrets.token_bytes(8)
        response = self._call(
            CTAP2_HID_COMMAND_INIT,
            nonce,
            cid=CTAP2_HID_BROADCAST_CID,
            deadline_monotonic=deadline_monotonic,
        )
        if len(response) < 17 or response[:8] != nonce:
            raise RuntimeError("trusted bootstrap unavailable")
        assigned_cid = response[8:12]
        capabilities = response[16]
        if (
            assigned_cid in {b"\x00\x00\x00\x00", CTAP2_HID_BROADCAST_CID}
            or capabilities & CTAP2_HID_CAPABILITY_CBOR == 0
        ):
            raise RuntimeError("trusted bootstrap unavailable")
        self._cid = assigned_cid

    def cbor(self, payload: bytes) -> bytes:
        deadline_monotonic = self._transaction_deadline(None)
        if self._cid == CTAP2_HID_BROADCAST_CID:
            self.initialize(deadline_monotonic=deadline_monotonic)
        response = self._call(
            CTAP2_HID_COMMAND_CBOR,
            payload,
            cid=self._cid,
            deadline_monotonic=deadline_monotonic,
        )
        if not response or response[0] != CTAP2_STATUS_SUCCESS:
            raise RuntimeError("trusted bootstrap unavailable")
        return response[1:]

    def _call(
        self,
        command: int,
        payload: bytes,
        *,
        cid: bytes,
        deadline_monotonic: float | None = None,
    ) -> bytes:
        if (
            len(cid) != 4
            or not 0 <= command <= 0x3F
            or len(payload) > MAX_EXTERNAL_CREDENTIAL_FRAME_BYTES
        ):
            raise RuntimeError("trusted bootstrap unavailable")
        deadline_monotonic = self._transaction_deadline(deadline_monotonic)
        self._send(command, payload, cid=cid, deadline_monotonic=deadline_monotonic)
        return self._receive(command, cid=cid, deadline_monotonic=deadline_monotonic)

    def _send(
        self,
        command: int,
        payload: bytes,
        *,
        cid: bytes,
        deadline_monotonic: float | None = None,
    ) -> None:
        deadline_monotonic = self._transaction_deadline(deadline_monotonic)
        body = bytearray(cid)
        body.append(0x80 | command)
        body.extend(len(payload).to_bytes(2, "big"))
        body.extend(payload[:57])
        body.extend(b"\x00" * (CTAP2_HID_PACKET_BYTES - len(body)))
        _write_fd_exact(
            self.fd,
            bytes(body),
            deadline_monotonic=deadline_monotonic,
            monotonic=self._monotonic,
        )
        offset = 57
        sequence = 0
        while offset < len(payload):
            if sequence > 0x7F:
                raise RuntimeError("trusted bootstrap unavailable")
            frame = bytearray(cid)
            frame.append(sequence)
            frame.extend(payload[offset : offset + 59])
            frame.extend(b"\x00" * (CTAP2_HID_PACKET_BYTES - len(frame)))
            _write_fd_exact(
                self.fd,
                bytes(frame),
                deadline_monotonic=deadline_monotonic,
                monotonic=self._monotonic,
            )
            offset += 59
            sequence += 1

    def _receive(
        self,
        expected_command: int,
        *,
        cid: bytes,
        deadline_monotonic: float | None = None,
    ) -> bytes:
        deadline_monotonic = self._transaction_deadline(deadline_monotonic)
        while True:
            packet = _read_fd_exact(
                self.fd,
                CTAP2_HID_PACKET_BYTES,
                deadline_monotonic=deadline_monotonic,
                monotonic=self._monotonic,
            )
            if packet[:4] != cid:
                continue
            command = packet[4]
            if command == (0x80 | CTAP2_HID_COMMAND_KEEPALIVE):
                continue
            if command == (0x80 | CTAP2_HID_COMMAND_ERROR):
                raise RuntimeError("trusted bootstrap unavailable")
            if command != (0x80 | expected_command):
                raise RuntimeError("trusted bootstrap unavailable")
            length = int.from_bytes(packet[5:7], "big")
            if length > MAX_EXTERNAL_CREDENTIAL_FRAME_BYTES:
                raise RuntimeError("trusted bootstrap unavailable")
            body = bytearray(packet[7 : 7 + min(length, 57)])
            sequence = 0
            while len(body) < length:
                if sequence > 0x7F:
                    raise RuntimeError("trusted bootstrap unavailable")
                continuation = _read_fd_exact(
                    self.fd,
                    CTAP2_HID_PACKET_BYTES,
                    deadline_monotonic=deadline_monotonic,
                    monotonic=self._monotonic,
                )
                if continuation[:4] != cid or continuation[4] != sequence:
                    raise RuntimeError("trusted bootstrap unavailable")
                remaining = length - len(body)
                body.extend(continuation[5 : 5 + min(remaining, 59)])
                sequence += 1
            return bytes(body)


@dataclass(frozen=True, slots=True)
class _CTAP2AssertionProvider:
    transport: _CTAP2HIDTransport

    def get_assertion(
        self,
        *,
        rp_id: str,
        payload: bytes,
        credential_id: bytes,
        require_user_verification: bool,
    ) -> _WebAuthnAssertion:
        try:
            if (
                type(credential_id) is not bytes
                or not 16 <= len(credential_id) <= 1024
                or type(require_user_verification) is not bool
            ):
                raise RuntimeError
            client_data_json = _webauthn_client_data_json(payload)
            client_data_sha256 = hashlib.sha256(client_data_json).digest()
            options: dict[str, bool] = {"up": True}
            if require_user_verification:
                options["uv"] = True
            response = self.transport.cbor(
                bytes((CTAP2_GET_ASSERTION,))
                + _cbor_encode(
                    {
                        1: rp_id,
                        2: client_data_sha256,
                        3: ({"id": credential_id, "type": "public-key"},),
                        5: options,
                    }
                )
            )
            decoded = _cbor_decode(response)
            if not isinstance(decoded, dict):
                raise RuntimeError
            authenticator_data = decoded.get(2)
            signature = decoded.get(3)
            if type(authenticator_data) is not bytes or type(signature) is not bytes:
                raise RuntimeError
            if len(authenticator_data) < 37 or not 64 <= len(signature) <= 256:
                raise RuntimeError
            return _WebAuthnAssertion(
                authenticator_data=authenticator_data,
                client_data_json=client_data_json,
                signature=signature,
            )
        except Exception:
            raise RuntimeError("trusted bootstrap unavailable") from None


class VerificationSeal:
    candidate_root: Path
    candidate_version: Literal["0.1.0-beta.1"]
    release_tag: Literal["v0.1.0-beta.1"]
    candidate_commit: str
    candidate_tree: str
    candidate_manifest_sha256: str
    claim_dir: Path
    source_policy_sha256: str
    preflight_runtime_manifest_sha256: str
    preflight_runtime_tar_sha256: str
    target_id: str
    one_use_nonce: str
    approval_commitment_sha256: str
    report_sha256: str
    expires_at: datetime
    _consumed: bool
    _native_token: bytes
    __slots__ = (
        "candidate_root",
        "candidate_version",
        "release_tag",
        "candidate_commit",
        "candidate_tree",
        "candidate_manifest_sha256",
        "claim_dir",
        "source_policy_sha256",
        "preflight_runtime_manifest_sha256",
        "preflight_runtime_tar_sha256",
        "target_id",
        "one_use_nonce",
        "approval_commitment_sha256",
        "report_sha256",
        "expires_at",
        "_consumed",
        "_native_token",
        "__weakref__",
    )

    def __init__(self, *_args: object, **_kwargs: object) -> None:
        raise TypeError("VerificationSeal is native-created only")


_ISSUED_VERIFICATION_SEALS: weakref.WeakSet[VerificationSeal] = weakref.WeakSet()


def _is_issued_verification_seal(value: object) -> bool:
    return type(value) is VerificationSeal and value in _ISSUED_VERIFICATION_SEALS


@dataclass(frozen=True, slots=True)
class BootstrapConsumptionClaim:
    claim_path: Path
    claim_sha256: str
    one_use_nonce: str
    report_sha256: str
    candidate_manifest_sha256: str


@dataclass(frozen=True, slots=True)
class NativeBootstrapContext:
    candidate: CandidateContext
    claim_dir: Path
    runner: object | None = None
    external_owner_authority: object | None = None
    owner_kit_fds: dict[str, int] | None = None
    native_descriptor_fds: tuple[int, ...] = ()
    materialized_runtime_root: Path | None = None
    materialized_runtime_manifest_path: Path | None = None
    materialized_runtime_root_fd: int | None = None
    materialized_runtime_manifest_fd: int | None = None
    source_policy_fd: int | None = None
    runtime_python_fd: int | None = None
    allow_test_runner: bool = False

    @property
    def root(self) -> Path:
        return self.candidate.root

    @property
    def manifest_path(self) -> Path:
        return self.candidate.manifest_path

    @property
    def manifest(self) -> ReleaseCandidateManifest:
        return self.candidate.manifest

    @property
    def manifest_file_sha256(self) -> str:
        return self.candidate.manifest_file_sha256

    def open_owner_kit_file(self, path: Path) -> bytes:
        if self.owner_kit_fds is not None:
            try:
                return read_owner_only_fd_bounded(
                    self.owner_kit_fds[os.fspath(path)],
                    MAX_BOOTSTRAP_JSON_BYTES,
                )
            except (KeyError, OSError):
                raise RuntimeError("trusted bootstrap unavailable") from None
        return read_bootstrap_kit_file(path)

    def command_runner(self, approval: object | None = None) -> object:
        if (
            self.materialized_runtime_root is not None
            and self.materialized_runtime_manifest_path is not None
        ):
            from tuntun_core.deploy.bootstrap_preflight import VerifiedBootstrapApproval

            if type(approval) is not VerifiedBootstrapApproval:
                raise RuntimeError("trusted bootstrap unavailable")
            if (
                self.materialized_runtime_root_fd is None
                or self.materialized_runtime_manifest_fd is None
                or self.source_policy_fd is None
                or self.runtime_python_fd is None
            ):
                raise RuntimeError("trusted bootstrap unavailable")
            return _open_trusted_clean_command_runner(
                approval=approval,
                runtime_root=self.materialized_runtime_root,
                runtime_manifest_path=self.materialized_runtime_manifest_path,
                runtime_root_fd=self.materialized_runtime_root_fd,
                runtime_manifest_fd=self.materialized_runtime_manifest_fd,
                source_policy_fd=self.source_policy_fd,
                runtime_python_fd=self.runtime_python_fd,
            )
        if self.allow_test_runner and self.runner is not None:
            return self.runner
        raise RuntimeError("trusted bootstrap unavailable")

    def owner_authority(self) -> object:
        if self.external_owner_authority is None:
            raise RuntimeError("trusted bootstrap unavailable")
        return self.external_owner_authority

    def close_descriptors(self) -> None:
        for fd in self.native_descriptor_fds:
            with suppress(OSError):
                os.close(fd)


def _is_digest(value: object) -> bool:
    return (
        type(value) is str
        and len(value) == 64
        and all(character in "0123456789abcdef" for character in value)
    )


def _is_target_id(value: object) -> bool:
    if type(value) is not str or not value.startswith("target:"):
        return False
    opaque = value.removeprefix("target:")
    allowed = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-"
    return 8 <= len(opaque) <= 64 and all(character in allowed for character in opaque)


def _is_owner_credential_id(value: object) -> bool:
    if type(value) is not str or not value.startswith("owner:external:v"):
        return False
    generation = value.removeprefix("owner:external:v")
    return generation.isdecimal() and 1 <= int(generation) <= 999_999_999


def _is_git_object_id(value: object) -> bool:
    return (
        type(value) is str
        and len(value) == 40
        and all(character in "0123456789abcdef" for character in value)
    )


def _read_fd_bounded(fd: int, max_bytes: int) -> bytes:
    metadata = os.fstat(fd)
    if metadata.st_size > max_bytes:
        raise RuntimeError("trusted bootstrap unavailable")
    chunks: list[bytes] = []
    remaining = metadata.st_size
    try:
        offset = os.lseek(fd, 0, os.SEEK_CUR)
    except OSError:
        offset = 0
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        while remaining:
            chunk = os.read(fd, min(remaining, 65_536))
            if not chunk:
                raise RuntimeError("trusted bootstrap unavailable")
            chunks.append(chunk)
            remaining -= len(chunk)
        if os.read(fd, 1):
            raise RuntimeError("trusted bootstrap unavailable")
        return b"".join(chunks)
    except OSError:
        raise RuntimeError("trusted bootstrap unavailable") from None
    finally:
        with suppress(OSError):
            os.lseek(fd, offset, os.SEEK_SET)


def _wait_for_fd(
    fd: int,
    *,
    write: bool,
    deadline_monotonic: float | None = None,
    monotonic: Callable[[], float] = time.monotonic,
) -> None:
    timeout_seconds = EXTERNAL_CREDENTIAL_IO_TIMEOUT_SECONDS
    if deadline_monotonic is not None:
        remaining_seconds = deadline_monotonic - monotonic()
        if remaining_seconds <= 0:
            raise RuntimeError("trusted bootstrap unavailable")
        timeout_seconds = min(timeout_seconds, remaining_seconds)
    if write:
        _readable, writable, _errored = select.select(
            [],
            [fd],
            [],
            timeout_seconds,
        )
        ready = writable
    else:
        readable, _writable, _errored = select.select(
            [fd],
            [],
            [],
            timeout_seconds,
        )
        ready = readable
    if not ready:
        raise RuntimeError("trusted bootstrap unavailable")


def _write_fd_exact(
    fd: int,
    raw: bytes,
    *,
    deadline_monotonic: float | None = None,
    monotonic: Callable[[], float] = time.monotonic,
) -> None:
    view = memoryview(raw)
    sent = 0
    while sent < len(view):
        _wait_for_fd(
            fd,
            write=True,
            deadline_monotonic=deadline_monotonic,
            monotonic=monotonic,
        )
        written = os.write(fd, view[sent:])
        if written <= 0:
            raise RuntimeError("trusted bootstrap unavailable")
        sent += written


def _read_fd_exact(
    fd: int,
    size: int,
    *,
    deadline_monotonic: float | None = None,
    monotonic: Callable[[], float] = time.monotonic,
) -> bytes:
    if size <= 0 or size > MAX_EXTERNAL_CREDENTIAL_FRAME_BYTES:
        raise RuntimeError("trusted bootstrap unavailable")
    chunks: list[bytes] = []
    remaining = size
    while remaining:
        _wait_for_fd(
            fd,
            write=False,
            deadline_monotonic=deadline_monotonic,
            monotonic=monotonic,
        )
        chunk = os.read(fd, remaining)
        if not chunk:
            raise RuntimeError("trusted bootstrap unavailable")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _fd_sha256_hex(fd: int, max_bytes: int) -> str:
    return hashlib.sha256(_read_fd_bounded(fd, max_bytes)).hexdigest()


def _path_fd_identity_matches(
    path: Path,
    fd: int,
    *,
    kind: Literal["directory", "regular"],
) -> bool:
    try:
        fd_metadata = os.fstat(fd)
        path_metadata = path.stat(follow_symlinks=False)
    except OSError:
        return False
    if kind == "directory":
        if not stat.S_ISDIR(fd_metadata.st_mode) or not stat.S_ISDIR(path_metadata.st_mode):
            return False
    elif not stat.S_ISREG(fd_metadata.st_mode) or not stat.S_ISREG(path_metadata.st_mode):
        return False
    return fd_metadata.st_dev == path_metadata.st_dev and fd_metadata.st_ino == path_metadata.st_ino


def _is_relative_posix_path(value: object) -> bool:
    if (
        type(value) is not str
        or not value
        or value.startswith("/")
        or "\\" in value
        or "\x00" in value
    ):
        return False
    parts = value.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        return False
    return all(not any(ord(character) < 32 for character in part) for part in parts)


def _process_executable_path(pid: int) -> Path | None:
    if sys.platform.startswith("linux"):
        return Path(f"/proc/{pid}/exe")
    if sys.platform == "darwin":
        try:
            import ctypes

            buffer = ctypes.create_string_buffer(4096)
            result = ctypes.CDLL(None).proc_pidpath(pid, buffer, len(buffer))
        except Exception:
            return None
        if result <= 0 or result >= len(buffer):
            return None
        return Path(os.fsdecode(buffer.value))
    return None


def _process_executable_fd_identity_matches(pid: int, fd: int) -> bool:
    path = _process_executable_path(pid)
    if path is None:
        return False
    try:
        fd_metadata = os.fstat(fd)
        path_metadata = path.stat()
    except OSError:
        return False
    return (
        stat.S_ISREG(fd_metadata.st_mode)
        and stat.S_ISREG(path_metadata.st_mode)
        and fd_metadata.st_dev == path_metadata.st_dev
        and fd_metadata.st_ino == path_metadata.st_ino
    )


def _verify_native_launcher_descriptor_authority(
    *,
    candidate: CandidateContext,
    native_launcher_path: Path,
    native_launcher_fd: int,
) -> None:
    try:
        manifest = candidate.manifest
        expected_path = candidate.root / manifest.native_bootstrap_launcher_path
        if Path(native_launcher_path).resolve(strict=True) != expected_path.resolve(strict=True):
            raise RuntimeError
        if not _path_fd_identity_matches(expected_path, native_launcher_fd, kind="regular"):
            raise RuntimeError
        if (
            _fd_sha256_hex(native_launcher_fd, MAX_RUNTIME_EXECUTABLE_BYTES)
            != manifest.native_bootstrap_launcher_sha256
        ):
            raise RuntimeError
        if not _process_executable_fd_identity_matches(os.getppid(), native_launcher_fd):
            raise RuntimeError
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None


def _verify_materialized_runtime_descriptor_authority(
    *,
    approval: VerifiedBootstrapApproval,
    runtime_root: Path,
    runtime_manifest_path: Path,
    runtime_root_fd: int,
    runtime_manifest_fd: int,
    source_policy_fd: int,
    runtime_python_fd: int,
) -> None:
    source_policy_path = runtime_manifest_path.parent / PREFLIGHT_SOURCE_POLICY_RELATIVE_PATH
    runtime_python_path = runtime_root / PREFLIGHT_RUNTIME_PYTHON_RELATIVE_PATH
    try:
        if not _path_fd_identity_matches(runtime_root, runtime_root_fd, kind="directory"):
            raise RuntimeError
        if not _path_fd_identity_matches(
            runtime_manifest_path,
            runtime_manifest_fd,
            kind="regular",
        ):
            raise RuntimeError
        if not _path_fd_identity_matches(source_policy_path, source_policy_fd, kind="regular"):
            raise RuntimeError
        if not _path_fd_identity_matches(runtime_python_path, runtime_python_fd, kind="regular"):
            raise RuntimeError
        if (
            _fd_sha256_hex(runtime_manifest_fd, MAX_RUNTIME_MANIFEST_BYTES)
            != approval.execution_closure.runtime_manifest_sha256
        ):
            raise RuntimeError
        if (
            _fd_sha256_hex(source_policy_fd, MAX_SOURCE_POLICY_BYTES)
            != approval.source_policy_sha256
        ):
            raise RuntimeError
        if (
            _fd_sha256_hex(runtime_python_fd, MAX_RUNTIME_EXECUTABLE_BYTES)
            != approval.execution_closure.python_sha256
        ):
            raise RuntimeError
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None


def _parse_utc_microsecond_timestamp(value: object) -> datetime:
    if (
        type(value) is not str
        or len(value) != 27
        or value[4] != "-"
        or value[7] != "-"
        or value[10] != "T"
        or value[13] != ":"
        or value[16] != ":"
        or value[19] != "."
        or value[26] != "Z"
    ):
        raise RuntimeError("trusted bootstrap unavailable")
    try:
        parsed = datetime.fromisoformat(value.removesuffix("Z") + "+00:00")
    except ValueError:
        raise RuntimeError("trusted bootstrap unavailable") from None
    if parsed.tzinfo is None:
        raise RuntimeError("trusted bootstrap unavailable")
    return parsed.astimezone(UTC)


def _signed_release_manifest_payload_from_bytes(raw: bytes) -> dict[object, object]:
    try:
        value = parse_bounded_json_value(
            raw,
            max_bytes=MAX_BOOTSTRAP_JSON_BYTES,
            max_depth=6,
            max_containers=48,
            max_structure_tokens=256,
        )
        if not isinstance(value, dict) or set(value) != {
            "payload",
            "release_key_id",
            "release_public_key_b64",
            "signature_b64",
        }:
            raise RuntimeError
        if value["release_key_id"] != RELEASE_MANIFEST_SIGNER_KEY_ID:
            raise RuntimeError
        payload = value["payload"]
        if not isinstance(payload, dict):
            raise RuntimeError
        if canonical_mapping_bytes(value) != raw:
            raise RuntimeError
        payload_raw = canonical_mapping_bytes(payload)
        public_key_raw = base64.b64decode(str(value["release_public_key_b64"]), validate=True)
        signature = base64.b64decode(str(value["signature_b64"]), validate=True)
        if len(public_key_raw) != 32 or len(signature) != 64:
            raise RuntimeError
        if hashlib.sha256(public_key_raw).hexdigest() != RELEASE_MANIFEST_SIGNER_PUBLIC_KEY_SHA256:
            raise RuntimeError
        Ed25519PublicKey.from_public_bytes(public_key_raw).verify(
            signature,
            RELEASE_MANIFEST_SIGNATURE_DOMAIN + payload_raw,
        )
        return cast(dict[object, object], payload)
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None


def _candidate_manifest_from_bytes(
    *,
    root: Path,
    manifest_path: Path,
    raw: bytes,
) -> CandidateContext:
    root = Path(root)
    try:
        value = _signed_release_manifest_payload_from_bytes(raw)
        if not isinstance(value, dict) or set(value) != {
            "schema_version",
            "candidate_version",
            "release_tag",
            "candidate_commit",
            "candidate_tree",
            "native_bootstrap_launcher_path",
            "native_bootstrap_launcher_sha256",
            "runtime_entrypoints",
            "source_policy_sha256",
            "preflight_runtime_manifest_sha256",
            "preflight_runtime_tar_sha256",
        }:
            raise RuntimeError
        runtime_entrypoints = _parse_runtime_entrypoints(value["runtime_entrypoints"])
        manifest = ReleaseCandidateManifest(
            schema_version=value["schema_version"],  # type: ignore[arg-type]
            candidate_version=value["candidate_version"],  # type: ignore[arg-type]
            release_tag=value["release_tag"],  # type: ignore[arg-type]
            candidate_commit=value["candidate_commit"],  # type: ignore[arg-type]
            candidate_tree=value["candidate_tree"],  # type: ignore[arg-type]
            native_bootstrap_launcher_path=value["native_bootstrap_launcher_path"],  # type: ignore[arg-type]
            native_bootstrap_launcher_sha256=value["native_bootstrap_launcher_sha256"],  # type: ignore[arg-type]
            runtime_entrypoints=runtime_entrypoints,
            source_policy_sha256=value["source_policy_sha256"],  # type: ignore[arg-type]
            preflight_runtime_manifest_sha256=value["preflight_runtime_manifest_sha256"],  # type: ignore[arg-type]
            preflight_runtime_tar_sha256=value["preflight_runtime_tar_sha256"],  # type: ignore[arg-type]
        )
        if (
            manifest.schema_version != "tuntun.release-candidate.manifest.v1"
            or manifest.candidate_version != RELEASE_CANDIDATE_VERSION
            or manifest.release_tag != RELEASE_TAG
            or not _is_git_object_id(manifest.candidate_commit)
            or not _is_git_object_id(manifest.candidate_tree)
            or not _is_relative_posix_path(manifest.native_bootstrap_launcher_path)
            or not _is_digest(manifest.native_bootstrap_launcher_sha256)
            or not _is_digest(manifest.source_policy_sha256)
            or not _is_digest(manifest.preflight_runtime_manifest_sha256)
            or not _is_digest(manifest.preflight_runtime_tar_sha256)
        ):
            raise RuntimeError
        return CandidateContext(root, manifest_path, manifest, hashlib.sha256(raw).hexdigest())
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None


def _parse_runtime_entrypoints(value: object) -> tuple[ReleaseRuntimeEntrypoint, ...]:
    if not isinstance(value, list) or len(value) != len(REQUIRED_LIFECYCLE_ENTRYPOINTS):
        raise RuntimeError("trusted bootstrap unavailable")
    parsed: list[ReleaseRuntimeEntrypoint] = []
    for expected_path, item in zip(REQUIRED_LIFECYCLE_ENTRYPOINTS, value, strict=True):
        if not isinstance(item, dict) or set(item) != {"path", "sha256", "size"}:
            raise RuntimeError("trusted bootstrap unavailable")
        path = item["path"]
        sha256 = item["sha256"]
        size = item["size"]
        if (
            path != expected_path
            or not _is_relative_posix_path(path)
            or not _is_digest(sha256)
            or type(size) is not int
            or size <= 0
            or size > MAX_RUNTIME_EXECUTABLE_BYTES
        ):
            raise RuntimeError("trusted bootstrap unavailable")
        parsed.append(ReleaseRuntimeEntrypoint(path=path, sha256=sha256, size=size))
    return tuple(parsed)


def read_candidate_manifest(candidate_dir: Path) -> CandidateContext:
    root = Path(candidate_dir)
    manifest_path = root / RELEASE_MANIFEST_NAME
    try:
        raw = manifest_path.read_bytes()
    except OSError:
        raise RuntimeError("trusted bootstrap unavailable") from None
    return _candidate_manifest_from_bytes(root=root, manifest_path=manifest_path, raw=raw)


def read_candidate_manifest_descriptor(candidate_dir: Path, manifest_fd: int) -> CandidateContext:
    root = Path(candidate_dir)
    manifest_path = root / RELEASE_MANIFEST_NAME
    try:
        metadata = os.fstat(manifest_fd)
        if (
            not stat.S_ISREG(metadata.st_mode)
            or metadata.st_nlink != 1
            or metadata.st_uid != os.getuid()
            or stat.S_IMODE(metadata.st_mode) & 0o077
            or metadata.st_size > MAX_BOOTSTRAP_JSON_BYTES
        ):
            raise RuntimeError
        raw = _read_fd_bounded(manifest_fd, MAX_BOOTSTRAP_JSON_BYTES)
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None
    return _candidate_manifest_from_bytes(root=root, manifest_path=manifest_path, raw=raw)


def read_bootstrap_kit_file(path: Path) -> bytes:
    try:
        return read_owner_only_nofollow_bounded(path, MAX_BOOTSTRAP_JSON_BYTES)
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None


def _report_sha256(report: PreflightReport) -> str:
    try:
        checks = [
            {
                "check_id": item.check_id,
                "passed": item.passed,
                "reason": item.reason,
            }
            for item in report.checks
        ]
        body = {
            "schema_version": report.schema_version,
            "mode": report.mode,
            "ok": report.ok,
            "checks": checks,
            "candidate_commit": report.candidate_commit,
            "candidate_tree": report.candidate_tree,
            "source_policy_sha256": report.source_policy_sha256,
            "authority_kind": report.authority_kind,
        }
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None
    return hashlib.sha256(canonical_mapping_bytes(body)).hexdigest()


def seal_verified_candidate_context(
    context: NativeBootstrapContext,
    *,
    approval: VerifiedBootstrapApproval,
    report: PreflightReport,
    expires_at: datetime,
) -> VerificationSeal:
    if context.external_owner_authority is None:
        raise RuntimeError("trusted bootstrap unavailable")
    if getattr(report, "ok", None) is not True:
        raise RuntimeError("trusted bootstrap unavailable")
    candidate = context.candidate
    try:
        if candidate.manifest.candidate_version != RELEASE_CANDIDATE_VERSION:
            raise RuntimeError
        if candidate.manifest.release_tag != RELEASE_TAG:
            raise RuntimeError
        if approval.candidate_commit != candidate.manifest.candidate_commit:
            raise RuntimeError
        if approval.candidate_tree != candidate.manifest.candidate_tree:
            raise RuntimeError
        if approval.candidate_manifest_sha256 != candidate.manifest_file_sha256:
            raise RuntimeError
        if approval.source_policy_sha256 != candidate.manifest.source_policy_sha256:
            raise RuntimeError
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None
    seal = object.__new__(VerificationSeal)
    for name, value in {
        "candidate_root": candidate.root,
        "candidate_version": candidate.manifest.candidate_version,
        "release_tag": candidate.manifest.release_tag,
        "candidate_commit": candidate.manifest.candidate_commit,
        "candidate_tree": candidate.manifest.candidate_tree,
        "candidate_manifest_sha256": candidate.manifest_file_sha256,
        "claim_dir": context.claim_dir,
        "source_policy_sha256": candidate.manifest.source_policy_sha256,
        "preflight_runtime_manifest_sha256": (candidate.manifest.preflight_runtime_manifest_sha256),
        "preflight_runtime_tar_sha256": candidate.manifest.preflight_runtime_tar_sha256,
        "target_id": approval.target_id,
        "one_use_nonce": approval.one_use_nonce,
        "approval_commitment_sha256": approval.approval_commitment_sha256,
        "report_sha256": _report_sha256(report),
        "expires_at": expires_at.astimezone(UTC),
    }.items():
        object.__setattr__(seal, name, value)
    object.__setattr__(seal, "_consumed", False)
    object.__setattr__(seal, "_native_token", os.urandom(32))
    _ISSUED_VERIFICATION_SEALS.add(seal)
    return seal


def _claim_filename(one_use_nonce: str) -> str:
    return hashlib.sha256(one_use_nonce.encode("utf-8")).hexdigest() + ".json"


def consume_verified_preflight_seal(
    seal: VerificationSeal,
    *,
    installer_id: str,
) -> BootstrapConsumptionClaim:
    if not _is_issued_verification_seal(seal):
        raise RuntimeError("trusted bootstrap unavailable")
    if seal._consumed or datetime.now(UTC) >= seal.expires_at:
        raise RuntimeError("trusted bootstrap unavailable")
    if type(installer_id) is not str or installer_id != "installer:phase1-task2":
        raise RuntimeError("trusted bootstrap unavailable")
    try:
        claim_dir = seal.claim_dir
        claim_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        claim_path = claim_dir / _claim_filename(seal.one_use_nonce)
        body = {
            "schema_version": "tuntun.bootstrap-consumption-claim.v1",
            "installer_id": installer_id,
            "one_use_nonce": seal.one_use_nonce,
            "target_id": seal.target_id,
            "approval_commitment_sha256": seal.approval_commitment_sha256,
            "candidate_version": seal.candidate_version,
            "release_tag": seal.release_tag,
            "candidate_commit": seal.candidate_commit,
            "candidate_tree": seal.candidate_tree,
            "candidate_manifest_sha256": seal.candidate_manifest_sha256,
            "source_policy_sha256": seal.source_policy_sha256,
            "preflight_runtime_manifest_sha256": seal.preflight_runtime_manifest_sha256,
            "preflight_runtime_tar_sha256": seal.preflight_runtime_tar_sha256,
            "report_sha256": seal.report_sha256,
            "expires_at": seal.expires_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
        }
        raw = canonical_mapping_bytes(body)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(claim_path, flags, 0o600)
        try:
            os.write(fd, raw)
            os.fsync(fd)
        finally:
            os.close(fd)
        directory_fd = os.open(claim_dir, os.O_RDONLY | os.O_CLOEXEC)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        if claim_path.read_bytes() != raw:
            raise RuntimeError
        seal._consumed = True
        return BootstrapConsumptionClaim(
            claim_path=claim_path,
            claim_sha256=hashlib.sha256(raw).hexdigest(),
            one_use_nonce=seal.one_use_nonce,
            report_sha256=seal.report_sha256,
            candidate_manifest_sha256=seal.candidate_manifest_sha256,
        )
    except FileExistsError:
        raise RuntimeError("trusted bootstrap unavailable") from None
    except Exception:
        with suppress(Exception):
            if "claim_path" in locals():
                claim_path.unlink()
        raise RuntimeError("trusted bootstrap unavailable") from None


class _TestOnlyCleanBootstrapRunner:
    def __init__(self) -> None:
        from tuntun_core.deploy.trusted_commands import CommandResult

        self._command_result_type = CommandResult

    def run(self, argv: tuple[str, ...]) -> object:
        command_result = self._command_result_type
        values = {
            ("uname", "-m"): "arm64\n",
            ("fdesetup", "status"): "FileVault is On.\n",
            ("security", "list-keychains", "-d", "user"): (
                '    "/Users/test/Library/Keychains/login.keychain-db"\n'
            ),
            ("route", "-n", "get", "default"): "interface: en0\n",
            ("ipconfig", "getifaddr", "en0"): "192.168.50.10\n",
            (
                "lsof",
                "-nP",
                "-iTCP:8787",
                "-iTCP:7443",
                "-iTCP:8443",
                "-sTCP:LISTEN",
            ): "",
            (
                "tuntunctl",
                "storage",
                "clean-preflight",
                "--json",
            ): '{"free_bytes":1073741824,"owner_roots":true}\n',
        }
        try:
            return command_result(0, values[argv], "")
        except KeyError:
            return command_result(78, "", "")


class _UnavailableExternalOwnerAuthority:
    def open_bound_credential(self, owner_trust: object) -> object:
        raise RuntimeError("trusted bootstrap unavailable")


def _load_external_bootstrap_owner_credential(
    value: Mapping[str, object],
) -> ExternalBootstrapOwnerCredential:
    try:
        if set(value) != {
            "schema_version",
            "owner_credential_id",
            "target_id",
            "owner_public_key_b64",
            "target_public_key_der_b64",
            "target_credential_id_b64",
            "minimum_sign_count",
            "require_user_verification",
            "valid_from",
            "valid_until",
        }:
            raise RuntimeError
        if (
            value["schema_version"] != "tuntun.bootstrap.external-owner-credential.v1"
            or not _is_owner_credential_id(value["owner_credential_id"])
            or not _is_target_id(value["target_id"])
        ):
            raise RuntimeError
        owner_public_key_raw = base64.b64decode(
            str(value["owner_public_key_b64"]),
            validate=True,
        )
        target_public_key_der = base64.b64decode(
            str(value["target_public_key_der_b64"]),
            validate=True,
        )
        target_credential_id = base64.b64decode(
            str(value["target_credential_id_b64"]),
            validate=True,
        )
        minimum_sign_count = value["minimum_sign_count"]
        require_user_verification = value["require_user_verification"]
        if (
            len(owner_public_key_raw) != 32
            or not 16 <= len(target_public_key_der) <= 2048
            or not 16 <= len(target_credential_id) <= 1024
            or type(minimum_sign_count) is not int
            or not 0 <= minimum_sign_count <= 0xFFFFFFFF
            or type(require_user_verification) is not bool
        ):
            raise RuntimeError
        Ed25519PublicKey.from_public_bytes(owner_public_key_raw)
        public = serialization.load_der_public_key(target_public_key_der)
        if not isinstance(public, ec.EllipticCurvePublicKey) or not isinstance(
            public.curve,
            ec.SECP256R1,
        ):
            raise RuntimeError
        return ExternalBootstrapOwnerCredential(
            schema_version="tuntun.bootstrap.external-owner-credential.v1",
            owner_credential_id=str(value["owner_credential_id"]),
            target_id=str(value["target_id"]),
            owner_public_key_raw=owner_public_key_raw,
            target_public_key_der=target_public_key_der,
            target_credential_id=target_credential_id,
            minimum_sign_count=minimum_sign_count,
            require_user_verification=require_user_verification,
            valid_from=_parse_utc_microsecond_timestamp(value["valid_from"]),
            valid_until=_parse_utc_microsecond_timestamp(value["valid_until"]),
        )
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None


def _load_external_bootstrap_owner_credential_fd(
    fd: int,
) -> ExternalBootstrapOwnerCredential:
    try:
        os.fstat(fd)
        raw = read_owner_only_fd_bounded(fd, MAX_BOOTSTRAP_JSON_BYTES)
        value = parse_bounded_json_value(
            raw,
            max_bytes=MAX_BOOTSTRAP_JSON_BYTES,
            max_depth=4,
            max_containers=16,
            max_structure_tokens=128,
        )
        if not isinstance(value, dict):
            raise RuntimeError
        return _load_external_bootstrap_owner_credential(value)
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None


def _external_owner_credential_observation_time(now: object | None) -> datetime:
    try:
        value = cast(Callable[[], object], now)() if callable(now) else now
        if value is None:
            value = datetime.now(UTC)
        if type(value) is not datetime or value.tzinfo is None:
            raise RuntimeError
        return value.astimezone(UTC)
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None


@dataclass(frozen=True, slots=True)
class _NativeCTAP2ExternalOwnerAuthority:
    provider: _CTAP2AssertionProvider
    enrolled_owner_credential: ExternalBootstrapOwnerCredential
    observed_at: datetime

    def open_bound_credential(self, owner_trust: object) -> object:
        from tuntun_core.deploy.bootstrap_preflight import (
            BootstrapOwnerTrust,
            ExternalHardwareBootstrapTargetKeySampler,
        )

        credential = self.enrolled_owner_credential
        if (
            type(owner_trust) is not BootstrapOwnerTrust
            or not credential.valid_from <= self.observed_at < credential.valid_until
            or owner_trust.owner_credential_id != credential.owner_credential_id
            or owner_trust.target_id != credential.target_id
            or owner_trust.owner_public_key_raw != credential.owner_public_key_raw
            or owner_trust.target_public_key_der != credential.target_public_key_der
        ):
            raise RuntimeError("trusted bootstrap unavailable")
        return ExternalHardwareBootstrapTargetKeySampler(
            target_public_key_der=credential.target_public_key_der,
            target_credential_id=credential.target_credential_id,
            minimum_sign_count=credential.minimum_sign_count,
            require_user_verification=credential.require_user_verification,
            ctap2_assertion_provider=self.provider,
        )


def open_production_clean_bootstrap_runner() -> object:
    raise RuntimeError("trusted bootstrap unavailable")


def open_production_external_owner_authority(
    *,
    container: object | None = None,
    now: object | None = None,
    native_bootstrap_context_fd: int | None = None,
    enrolled_owner_credential_fd: int | None = None,
) -> object:
    if container is not None:
        raise RuntimeError("trusted bootstrap unavailable")
    if container is None:
        if native_bootstrap_context_fd is not None and enrolled_owner_credential_fd is not None:
            try:
                if native_bootstrap_context_fd < 0:
                    raise RuntimeError
                os.fstat(native_bootstrap_context_fd)
                credential = _load_external_bootstrap_owner_credential_fd(
                    enrolled_owner_credential_fd
                )
                observed_at = _external_owner_credential_observation_time(now)
            except Exception:
                raise RuntimeError("trusted bootstrap unavailable") from None
            return _NativeCTAP2ExternalOwnerAuthority(
                _CTAP2AssertionProvider(_CTAP2HIDTransport(native_bootstrap_context_fd)),
                credential,
                observed_at,
            )
        return _UnavailableExternalOwnerAuthority()
    raise RuntimeError("trusted bootstrap unavailable")


def reap_native_ctap2_proxy(pid: int | None) -> None:
    if type(pid) is not int or pid <= 0:
        return
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    except PermissionError:
        return
    deadline = time.monotonic() + 1.0
    while time.monotonic() < deadline:
        try:
            waited_pid, _status = os.waitpid(pid, os.WNOHANG)
        except ChildProcessError:
            return
        except InterruptedError:
            continue
        if waited_pid == pid:
            return
        time.sleep(0.02)
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except PermissionError:
        return
    with suppress(ChildProcessError, InterruptedError):
        os.waitpid(pid, 0)


def _open_trusted_clean_command_runner(
    *,
    approval: VerifiedBootstrapApproval,
    runtime_root: Path,
    runtime_manifest_path: Path,
    runtime_root_fd: int,
    runtime_manifest_fd: int,
    source_policy_fd: int,
    runtime_python_fd: int,
) -> object:
    from tuntun_core.deploy.trusted_commands import CommandRunner, TrustedCommandRegistry

    _verify_materialized_runtime_descriptor_authority(
        approval=approval,
        runtime_root=runtime_root,
        runtime_manifest_path=runtime_manifest_path,
        runtime_root_fd=runtime_root_fd,
        runtime_manifest_fd=runtime_manifest_fd,
        source_policy_fd=source_policy_fd,
        runtime_python_fd=runtime_python_fd,
    )
    registry = TrustedCommandRegistry.open(
        approval.execution_closure,
        runtime_root,
        runtime_manifest_path,
        expected_source_policy_sha256=approval.source_policy_sha256,
    )
    return CommandRunner(registry)


def claim_verified_candidate_context(candidate_dir: Path) -> NativeBootstrapContext:
    try:
        candidate_root = Path(candidate_dir).resolve(strict=True)
    except OSError:
        raise RuntimeError("trusted bootstrap unavailable") from None
    for context in reversed(_ACTIVE_CONTEXTS):
        try:
            if context.candidate.root.resolve(strict=True) == candidate_root:
                return context
        except OSError:
            continue
    raise RuntimeError("trusted bootstrap unavailable")


@contextmanager
def verified_candidate_context_from_native_descriptors(
    *,
    candidate_dir: Path,
    manifest_fd: int,
    authorization_path: Path,
    authorization_fd: int,
    owner_trust_path: Path,
    owner_trust_fd: int,
    owner_presence_receipt_path: Path,
    owner_presence_receipt_fd: int,
    enrolled_owner_credential_fd: int | None = None,
    runner: object | None = None,
    claim_dir: Path | None = None,
    external_owner_authority: object | None = None,
    materialized_runtime_root: Path | None = None,
    materialized_runtime_manifest_path: Path | None = None,
    materialized_runtime_root_fd: int | None = None,
    materialized_runtime_manifest_fd: int | None = None,
    source_policy_fd: int | None = None,
    runtime_python_fd: int | None = None,
    native_launcher_path: Path | None = None,
    native_launcher_fd: int | None = None,
) -> Iterator[NativeBootstrapContext]:
    if external_owner_authority is None:
        raise RuntimeError("trusted bootstrap unavailable")
    if native_launcher_path is None or native_launcher_fd is None:
        raise RuntimeError("trusted bootstrap unavailable")
    candidate_root = Path(candidate_dir).resolve(strict=True)
    manifest_raw = _read_fd_bounded(manifest_fd, MAX_BOOTSTRAP_JSON_BYTES)
    candidate = _candidate_manifest_from_bytes(
        root=candidate_root,
        manifest_path=candidate_root / RELEASE_MANIFEST_NAME,
        raw=manifest_raw,
    )
    _verify_native_launcher_descriptor_authority(
        candidate=candidate,
        native_launcher_path=native_launcher_path,
        native_launcher_fd=native_launcher_fd,
    )
    descriptor_fds = tuple(
        fd
        for fd in (
            native_launcher_fd,
            manifest_fd,
            authorization_fd,
            owner_trust_fd,
            owner_presence_receipt_fd,
            enrolled_owner_credential_fd,
            materialized_runtime_root_fd,
            materialized_runtime_manifest_fd,
            source_policy_fd,
            runtime_python_fd,
        )
        if fd is not None
    )
    context = NativeBootstrapContext(
        candidate=candidate,
        claim_dir=claim_dir or candidate_root.parent / "bootstrap-claims",
        runner=runner,
        external_owner_authority=external_owner_authority,
        owner_kit_fds={
            os.fspath(authorization_path): authorization_fd,
            os.fspath(owner_trust_path): owner_trust_fd,
            os.fspath(owner_presence_receipt_path): owner_presence_receipt_fd,
        },
        native_descriptor_fds=descriptor_fds,
        materialized_runtime_root=(
            Path(materialized_runtime_root).resolve(strict=True)
            if materialized_runtime_root is not None
            else None
        ),
        materialized_runtime_manifest_path=(
            Path(materialized_runtime_manifest_path).resolve(strict=True)
            if materialized_runtime_manifest_path is not None
            else None
        ),
        materialized_runtime_root_fd=materialized_runtime_root_fd,
        materialized_runtime_manifest_fd=materialized_runtime_manifest_fd,
        source_policy_fd=source_policy_fd,
        runtime_python_fd=runtime_python_fd,
        allow_test_runner=False,
    )
    _ACTIVE_CONTEXTS.append(context)
    try:
        yield context
    finally:
        _ACTIVE_CONTEXTS.remove(context)
        context.close_descriptors()


@contextmanager
def test_only_verified_candidate_context(
    candidate_dir: Path,
    *,
    runner: object | None = None,
    claim_dir: Path | None = None,
    external_owner_authority: object | None = None,
) -> Iterator[NativeBootstrapContext]:
    context = NativeBootstrapContext(
        candidate=read_candidate_manifest(candidate_dir),
        claim_dir=claim_dir or Path(candidate_dir).parent / "bootstrap-claims",
        runner=runner or _TestOnlyCleanBootstrapRunner(),
        external_owner_authority=external_owner_authority,
        allow_test_runner=True,
    )
    _ACTIVE_CONTEXTS.append(context)
    try:
        yield context
    finally:
        _ACTIVE_CONTEXTS.remove(context)


test_only_verified_candidate_context.__test__ = False  # type: ignore[attr-defined]


__all__ = (
    "BOOTSTRAP_OWNER_CREDENTIAL_ACCOUNT",
    "BOOTSTRAP_OWNER_CREDENTIAL_SERVICE",
    "BOOTSTRAP_TARGET_KEY_ID",
    "CandidateContext",
    "BootstrapConsumptionClaim",
    "ExternalBootstrapOwnerCredential",
    "MAX_BOOTSTRAP_JSON_BYTES",
    "NativeBootstrapContext",
    "RELEASE_MANIFEST_NAME",
    "RELEASE_MANIFEST_SIGNATURE_DOMAIN",
    "RELEASE_MANIFEST_SIGNER_KEY_ID",
    "RELEASE_MANIFEST_SIGNER_PUBLIC_KEY_SHA256",
    "REQUIRED_LIFECYCLE_ENTRYPOINTS",
    "ReleaseCandidateManifest",
    "ReleaseRuntimeEntrypoint",
    "VerificationSeal",
    "claim_verified_candidate_context",
    "consume_verified_preflight_seal",
    "read_bootstrap_kit_file",
    "read_candidate_manifest",
    "read_candidate_manifest_descriptor",
    "reap_native_ctap2_proxy",
    "seal_verified_candidate_context",
    "open_production_clean_bootstrap_runner",
    "open_production_external_owner_authority",
    "test_only_verified_candidate_context",
    "verified_candidate_context_from_native_descriptors",
)
