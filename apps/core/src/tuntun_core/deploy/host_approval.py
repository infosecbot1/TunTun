from __future__ import annotations

import base64
import hashlib
import os
import secrets
import stat
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from tuntun_contracts.base import parse_contract_json
from tuntun_contracts.host_approval import (
    SignedTrustedHostAuthorityRecord,
    TrustedExecutionClosure,
)

from tuntun_core.config.secure_paths import (
    _require_no_unsafe_acl,
    absolute_lexical_path,
    open_trusted_directory,
)

TARGET_CHALLENGE_DOMAIN = b"tuntun:trusted-host-target-key:v1\0"
AUTHORITY_RELATIVE_PATH = Path(
    "Library/Application Support/Tuntun/data/trust/trusted-host-authority.json"
)


@dataclass(frozen=True, slots=True)
class TargetKeySample:
    public_key_der: bytes
    challenge: bytes
    signature: bytes
    proof_verified: bool


@dataclass(frozen=True, slots=True)
class VerifiedHostApproval:
    target_id: str
    approval_commitment_sha256: str
    source_policy_sha256: str
    execution_closure: TrustedExecutionClosure


def _read_fd(fd: int, expected_size: int, max_bytes: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while total < expected_size:
        chunk = os.read(fd, min(65_536, expected_size - total))
        if not chunk:
            raise PermissionError("unsafe trusted authority file")
        chunks.append(chunk)
        total += len(chunk)
        if total > max_bytes:
            raise PermissionError("unsafe trusted authority file")
    if os.read(fd, 1):
        raise PermissionError("unsafe trusted authority file")
    return b"".join(chunks)


def read_owner_only_nofollow_bounded(path: Path, max_bytes: int) -> bytes:
    absolute = absolute_lexical_path(path)
    with open_trusted_directory(absolute.parent) as parent:
        parent.revalidate()
        fd = os.open(
            absolute.name,
            os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC | os.O_NOFOLLOW,
            dir_fd=parent.fd,
        )
        try:
            before = os.fstat(fd)
            named = os.stat(absolute.name, dir_fd=parent.fd, follow_symlinks=False)
            if (
                not stat.S_ISREG(before.st_mode)
                or not stat.S_ISREG(named.st_mode)
                or (before.st_dev, before.st_ino) != (named.st_dev, named.st_ino)
                or before.st_nlink != 1
                or before.st_uid != os.geteuid()
                or stat.S_IMODE(before.st_mode) != 0o600
                or before.st_size > max_bytes
            ):
                raise PermissionError("unsafe trusted authority file")
            _require_no_unsafe_acl(fd, "unsafe trusted authority file")
            raw = _read_fd(fd, before.st_size, max_bytes)
            after = os.fstat(fd)
            named_after = os.stat(absolute.name, dir_fd=parent.fd, follow_symlinks=False)
            parent.revalidate()

            def stable(row: os.stat_result) -> tuple[int, int, int, int, int]:
                return (row.st_dev, row.st_ino, row.st_size, row.st_mtime_ns, row.st_ctime_ns)

            if stable(before) != stable(after) or stable(after) != stable(named_after):
                raise PermissionError("unsafe trusted authority file")
            return raw
        finally:
            os.close(fd)


def read_owner_only_fd_bounded(fd: int, max_bytes: int) -> bytes:
    try:
        before = os.fstat(fd)
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_nlink != 1
            or before.st_uid != os.geteuid()
            or stat.S_IMODE(before.st_mode) != 0o600
            or before.st_size > max_bytes
        ):
            raise PermissionError("unsafe trusted authority file")
        _require_no_unsafe_acl(fd, "unsafe trusted authority file")
        try:
            offset = os.lseek(fd, 0, os.SEEK_CUR)
        except OSError:
            offset = 0
        try:
            os.lseek(fd, 0, os.SEEK_SET)
            raw = _read_fd(fd, before.st_size, max_bytes)
        finally:
            with suppress(OSError):
                os.lseek(fd, offset, os.SEEK_SET)
        after = os.fstat(fd)

        def stable(row: os.stat_result) -> tuple[int, int, int, int, int]:
            return (row.st_dev, row.st_ino, row.st_size, row.st_mtime_ns, row.st_ctime_ns)

        if stable(before) != stable(after):
            raise PermissionError("unsafe trusted authority file")
        return raw
    except Exception:
        raise PermissionError("unsafe trusted authority file") from None


class MacOSTargetKeySampler:
    KEY_ID = "tuntun.local-presence.target-signing.v1"

    def __init__(self, keychain_signer: object) -> None:
        self._signer = keychain_signer

    def sample(self, challenge: bytes) -> TargetKeySample:
        if type(challenge) is not bytes or len(challenge) != 32:
            raise RuntimeError("trusted target key unavailable")
        signer = self._signer
        public_der = signer.public_key_der(self.KEY_ID)  # type: ignore[attr-defined]
        signature = signer.sign(  # type: ignore[attr-defined]
            self.KEY_ID,
            TARGET_CHALLENGE_DOMAIN + challenge,
        )
        public = serialization.load_der_public_key(public_der)
        if not isinstance(public, ec.EllipticCurvePublicKey) or not isinstance(
            public.curve,
            ec.SECP256R1,
        ):
            raise RuntimeError("trusted target key unavailable")
        try:
            public.verify(signature, TARGET_CHALLENGE_DOMAIN + challenge, ec.ECDSA(hashes.SHA256()))
        except InvalidSignature:
            raise RuntimeError("trusted target key unavailable") from None
        return TargetKeySample(public_der, challenge, signature, True)


class SignedTrustedHostApprovalVerifier:
    MAX_BYTES = 65_536

    def __init__(
        self,
        *,
        envelope: SignedTrustedHostAuthorityRecord,
        pinned_owner_public_key: Ed25519PublicKey,
        expected_owner_key_id: str,
        expected_generation: int,
        target_sampler: MacOSTargetKeySampler,
        now: object,
        random_bytes: object,
    ) -> None:
        self._envelope = envelope
        self._owner_key = pinned_owner_public_key
        self._owner_key_id = expected_owner_key_id
        self._generation = expected_generation
        self._sampler = target_sampler
        self._now = now
        self._random = random_bytes

    @classmethod
    def load_envelope(cls, path: Path) -> SignedTrustedHostAuthorityRecord:
        try:
            raw = read_owner_only_nofollow_bounded(path, cls.MAX_BYTES)
            value = parse_contract_json(
                SignedTrustedHostAuthorityRecord,
                raw,
                max_bytes=cls.MAX_BYTES,
                require_canonical=True,
            )
            if value.record.purpose != "phase1.household-core.preflight.v1":
                raise RuntimeError
            return value
        except Exception:
            raise RuntimeError("trusted host authority schema rejected") from None

    def verify_current_target(self, *, expected_target_id: str) -> VerifiedHostApproval:
        try:
            signed = self._envelope
            record = signed.record
            now = self._now().astimezone(UTC)  # type: ignore[operator]
            if signed.owner_key_id != self._owner_key_id:
                raise RuntimeError
            if record.authority_generation != self._generation:
                raise RuntimeError
            if record.purpose != "phase1.household-core.preflight.v1":
                raise RuntimeError
            if record.target_id != expected_target_id:
                raise RuntimeError
            if not record.valid_from <= now < record.valid_until:
                raise RuntimeError
            if record.valid_until - record.valid_from > timedelta(days=90):
                raise RuntimeError
            self._owner_key.verify(
                base64.b64decode(signed.signature_b64, validate=True),
                signed.signing_bytes(),
            )
            challenge = self._random(32)  # type: ignore[operator]
            if type(challenge) is not bytes or len(challenge) != 32:
                raise RuntimeError
            sample = self._sampler.sample(challenge)
            if type(sample) is not TargetKeySample or sample.proof_verified is not True:
                raise RuntimeError
            if sample.challenge != challenge or not 16 <= len(sample.public_key_der) <= 2048:
                raise RuntimeError
            if not secrets.compare_digest(
                hashlib.sha256(sample.public_key_der).hexdigest(),
                record.target_public_key_sha256,
            ):
                raise RuntimeError
            return VerifiedHostApproval(
                record.target_id,
                record.approval_commitment_sha256,
                record.source_policy_sha256,
                record.execution_closure,
            )
        except Exception:
            raise RuntimeError("trusted owner target unavailable") from None


def production_installed_approval(
    *,
    mode: str,
    home: Path,
    container: object | None = None,
) -> VerifiedHostApproval:
    if mode not in {"verify-installed", "upgrade", "repair"}:
        raise ValueError("invalid installed mode")
    path = home / AUTHORITY_RELATIVE_PATH
    try:
        envelope = SignedTrustedHostApprovalVerifier.load_envelope(path)
        if container is None:
            raise RuntimeError
        trust = container.commissioning_trust_store.open_current(  # type: ignore[attr-defined]
            service="tuntun.trust.owner-authority",
            account="current-v1",
        )
        verifier = SignedTrustedHostApprovalVerifier(
            envelope=envelope,
            pinned_owner_public_key=Ed25519PublicKey.from_public_bytes(
                base64.b64decode(trust.owner_public_key_b64, validate=True)
            ),
            expected_owner_key_id=trust.owner_key_id,
            expected_generation=trust.authority_generation,
            target_sampler=MacOSTargetKeySampler(container.local_presence_keychain_signer),  # type: ignore[attr-defined]
            now=lambda: datetime.now(UTC),
            random_bytes=secrets.token_bytes,
        )
        return verifier.verify_current_target(expected_target_id=trust.opaque_target_id)
    except Exception:
        raise RuntimeError("trusted owner target unavailable") from None


__all__ = (
    "AUTHORITY_RELATIVE_PATH",
    "MacOSTargetKeySampler",
    "SignedTrustedHostApprovalVerifier",
    "TARGET_CHALLENGE_DOMAIN",
    "TargetKeySample",
    "VerifiedHostApproval",
    "production_installed_approval",
    "read_owner_only_fd_bounded",
    "read_owner_only_nofollow_bounded",
)
