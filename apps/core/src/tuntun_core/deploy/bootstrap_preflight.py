from __future__ import annotations

import base64
import hashlib
import re
import secrets
import threading
import weakref
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from tuntun_contracts.base import (
    canonical_bytes,
    canonical_mapping_bytes,
    parse_bounded_json_value,
    parse_contract_json,
)
from tuntun_contracts.bootstrap_authorization import SignedBootstrapAuthorization
from tuntun_contracts.host_approval import TrustedExecutionClosure

from tuntun_core.deploy.host_approval import TargetKeySample
from tuntun_core.deploy.native_bootstrap import (
    BootstrapConsumptionClaim,
    CandidateContext,
    VerificationSeal,
    claim_verified_candidate_context,
    consume_verified_preflight_seal,
    read_bootstrap_kit_file,
    seal_verified_candidate_context,
)

if TYPE_CHECKING:
    from tuntun_core.deploy.preflight import PreflightReport

MAX_BOOTSTRAP_BYTES = 65_536
_UTC_MICROSECOND_TIMESTAMP = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{6}Z$"
)
TARGET_CHALLENGE_DOMAIN = b"tuntun:bootstrap-target-key:v1\0"
OWNER_PRESENCE_DOMAIN = b"tuntun:bootstrap-owner-presence:v1\0"
RELEASE_CANDIDATE_VERSION = "0.1.0-beta.1"
RELEASE_TAG = "v0.1.0-beta.1"
BOOTSTRAP_CTAP2_RP_ID = "tuntun.bootstrap.local"
BOOTSTRAP_CTAP2_ORIGIN = "tuntun://bootstrap"
WEBAUTHN_USER_PRESENT_FLAG = 0x01
WEBAUTHN_USER_VERIFIED_FLAG = 0x04
WEBAUTHN_RFU_FLAGS = 0x22
WEBAUTHN_ATTESTED_CREDENTIAL_DATA_FLAG = 0x40
WEBAUTHN_EXTENSION_DATA_FLAG = 0x80
TARGET_LIVE_CHALLENGE_TTL = timedelta(seconds=60)
MAX_CONSUMED_TARGET_CHALLENGES = 1024


@dataclass(frozen=True, slots=True)
class VerifiedBootstrapApproval:
    target_id: str
    approval_commitment_sha256: str
    source_policy_sha256: str
    execution_closure: TrustedExecutionClosure
    one_use_nonce: str
    candidate_commit: str
    candidate_tree: str
    candidate_manifest_sha256: str


@dataclass(frozen=True, slots=True)
class BootstrapOwnerTrust:
    target_id: str
    owner_credential_id: str
    owner_public_key_raw: bytes
    owner_public_key: Ed25519PublicKey
    target_public_key_der: bytes


@dataclass(frozen=True, slots=True)
class OwnerPresenceReceipt:
    owner_credential_id: str
    target_id: str
    authorization_record_sha256: str
    owner_public_key_sha256: str
    target_public_key_der: bytes
    target_proof_challenge: bytes
    target_proof_signature: bytes
    target_proof_verified: bool
    authorized: bool
    verified_at: datetime
    receipt_body_sha256: str


@dataclass(frozen=True, slots=True, init=False, weakref_slot=True)
class VerifiedBootstrapPreflight:
    report: PreflightReport
    approval: VerifiedBootstrapApproval
    candidate: CandidateContext
    verification_seal: VerificationSeal
    owner_public_key_raw: bytes
    owner_key_id: str
    authority_generation: int
    target_public_key_der: bytes
    authority_kind: Literal["one_use_bootstrap"] = "one_use_bootstrap"

    def __init__(self, *_args: object, **_kwargs: object) -> None:
        raise TypeError("VerifiedBootstrapPreflight is native-created only")


_ISSUED_BOOTSTRAP_PREFLIGHTS: weakref.WeakSet[VerifiedBootstrapPreflight] = weakref.WeakSet()
_TARGET_CHALLENGE_LOCK = threading.Lock()
_ACTIVE_TARGET_CHALLENGES: dict[str, datetime] = {}
_CONSUMED_TARGET_CHALLENGES: set[str] = set()
_CONSUMED_TARGET_CHALLENGE_ORDER: deque[str] = deque()


def _is_issued_bootstrap_preflight(value: object) -> bool:
    return type(value) is VerifiedBootstrapPreflight and value in _ISSUED_BOOTSTRAP_PREFLIGHTS


@dataclass(frozen=True, slots=True)
class _FreshTargetProofChallenge:
    challenge: bytes
    challenge_id: str
    issued_at: datetime
    expires_at: datetime
    binding_sha256: str


class ExternalHardwareBootstrapTargetKeySampler:
    def __init__(
        self,
        target_signer: object | None = None,
        *,
        target_public_key_der: bytes | None = None,
        target_credential_id: bytes | None = None,
        minimum_sign_count: int = 0,
        require_user_verification: bool = False,
        ctap2_assertion_provider: object | None = None,
    ) -> None:
        self._target_signer = target_signer
        self._target_public_key_der = target_public_key_der
        self._target_credential_id = target_credential_id
        self._minimum_sign_count = minimum_sign_count
        self._require_user_verification = require_user_verification
        self._ctap2_assertion_provider = ctap2_assertion_provider

    def sample(self, challenge: bytes) -> TargetKeySample:
        if type(challenge) is not bytes or len(challenge) != 32:
            raise RuntimeError("trusted bootstrap unavailable")
        if self._ctap2_assertion_provider is not None:
            return self._sample_ctap2(challenge)
        try:
            if self._target_signer is None:
                raise RuntimeError
            public_key_der = self._target_signer.public_key_der()  # type: ignore[attr-defined]
            signature = self._target_signer.sign(TARGET_CHALLENGE_DOMAIN + challenge)  # type: ignore[attr-defined]
            public = serialization.load_der_public_key(public_key_der)
            if not isinstance(public, ec.EllipticCurvePublicKey) or not isinstance(
                public.curve,
                ec.SECP256R1,
            ):
                raise RuntimeError
            public.verify(signature, TARGET_CHALLENGE_DOMAIN + challenge, ec.ECDSA(hashes.SHA256()))
        except Exception:
            raise RuntimeError("trusted bootstrap unavailable") from None
        return TargetKeySample(
            public_key_der=public_key_der,
            challenge=challenge,
            signature=signature,
            proof_verified=True,
        )

    def _sample_ctap2(self, challenge: bytes) -> TargetKeySample:
        try:
            target_public_key_der = self._target_public_key_der
            target_credential_id = self._target_credential_id
            if (
                type(target_public_key_der) is not bytes
                or type(target_credential_id) is not bytes
                or not 16 <= len(target_credential_id) <= 1024
                or type(self._require_user_verification) is not bool
                or type(self._minimum_sign_count) is not int
                or not 0 <= self._minimum_sign_count <= 0xFFFFFFFF
            ):
                raise RuntimeError
            payload = TARGET_CHALLENGE_DOMAIN + challenge
            expected_client_data_json = _webauthn_client_data_json(payload)
            provider = self._ctap2_assertion_provider
            assertion = provider.get_assertion(  # type: ignore[union-attr]
                rp_id=BOOTSTRAP_CTAP2_RP_ID,
                payload=payload,
                credential_id=target_credential_id,
                require_user_verification=self._require_user_verification,
            )
            authenticator_data = getattr(assertion, "authenticator_data", None)
            client_data_json = getattr(assertion, "client_data_json", None)
            signature = getattr(assertion, "signature", None)
            if (
                type(authenticator_data) is not bytes
                or type(client_data_json) is not bytes
                or type(signature) is not bytes
                or client_data_json != expected_client_data_json
                or len(authenticator_data) != 37
                or not 64 <= len(signature) <= 256
            ):
                raise RuntimeError
            client_data = parse_bounded_json_value(
                client_data_json,
                max_bytes=1024,
                max_depth=3,
                max_containers=8,
                max_structure_tokens=64,
            )
            if (
                not isinstance(client_data, dict)
                or client_data.get("type") != "webauthn.get"
                or client_data.get("origin") != BOOTSTRAP_CTAP2_ORIGIN
                or client_data.get("challenge") != _b64url_no_padding(payload)
                or authenticator_data[:32]
                != hashlib.sha256(BOOTSTRAP_CTAP2_RP_ID.encode()).digest()
            ):
                raise RuntimeError
            flags = authenticator_data[32]
            if (
                flags & WEBAUTHN_USER_PRESENT_FLAG == 0
                or flags & WEBAUTHN_RFU_FLAGS != 0
                or flags & WEBAUTHN_ATTESTED_CREDENTIAL_DATA_FLAG != 0
                or flags & WEBAUTHN_EXTENSION_DATA_FLAG != 0
                or (self._require_user_verification and flags & WEBAUTHN_USER_VERIFIED_FLAG == 0)
            ):
                raise RuntimeError
            sign_count = int.from_bytes(authenticator_data[33:37], "big")
            if sign_count <= self._minimum_sign_count:
                raise RuntimeError
            public = serialization.load_der_public_key(target_public_key_der)
            if not isinstance(public, ec.EllipticCurvePublicKey) or not isinstance(
                public.curve,
                ec.SECP256R1,
            ):
                raise RuntimeError
            public.verify(
                signature,
                authenticator_data + hashlib.sha256(client_data_json).digest(),
                ec.ECDSA(hashes.SHA256()),
            )
            return TargetKeySample(
                public_key_der=target_public_key_der,
                challenge=challenge,
                signature=signature,
                proof_verified=True,
            )
        except Exception:
            raise RuntimeError("trusted bootstrap unavailable") from None


@dataclass(frozen=True, slots=True)
class _TestOnlyExternalBootstrapAuthority:
    owner_credential_id: str
    owner_public_key_raw: bytes
    target_public_key_der: bytes
    target_signer: object

    def open_bound_credential(
        self,
        owner_trust: BootstrapOwnerTrust,
    ) -> ExternalHardwareBootstrapTargetKeySampler:
        if (
            owner_trust.owner_credential_id != self.owner_credential_id
            or owner_trust.owner_public_key_raw != self.owner_public_key_raw
            or owner_trust.target_public_key_der != self.target_public_key_der
        ):
            raise RuntimeError("trusted bootstrap unavailable")
        return ExternalHardwareBootstrapTargetKeySampler(self.target_signer)


def secure_utc_now() -> datetime:
    return datetime.now(UTC)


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


def _utc_microsecond_timestamp(value: datetime) -> str:
    if value.tzinfo is None:
        raise RuntimeError("trusted bootstrap unavailable")
    return value.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _remember_consumed_target_challenge(challenge_id: str) -> None:
    _CONSUMED_TARGET_CHALLENGES.add(challenge_id)
    _CONSUMED_TARGET_CHALLENGE_ORDER.append(challenge_id)
    while len(_CONSUMED_TARGET_CHALLENGE_ORDER) > MAX_CONSUMED_TARGET_CHALLENGES:
        expired = _CONSUMED_TARGET_CHALLENGE_ORDER.popleft()
        if expired not in _CONSUMED_TARGET_CHALLENGE_ORDER:
            _CONSUMED_TARGET_CHALLENGES.discard(expired)


def _issue_fresh_target_proof_challenge(
    *,
    envelope: SignedBootstrapAuthorization,
    candidate: CandidateContext,
    owner_trust: BootstrapOwnerTrust,
    owner_presence: OwnerPresenceReceipt,
    now: datetime,
) -> _FreshTargetProofChallenge:
    try:
        if now.tzinfo is None:
            raise RuntimeError
        issued_at = now.astimezone(UTC)
        expires_at = issued_at + TARGET_LIVE_CHALLENGE_TTL
        random_nonce = secrets.token_bytes(32)
        if len(random_nonce) != 32:
            raise RuntimeError
        record = envelope.record
        target_public_key_sha256 = hashlib.sha256(owner_trust.target_public_key_der).hexdigest()
        if (
            record.target_id != owner_trust.target_id
            or record.target_public_key_sha256 != target_public_key_sha256
            or envelope.owner_credential_id != owner_trust.owner_credential_id
            or owner_presence.owner_credential_id != owner_trust.owner_credential_id
            or owner_presence.target_id != owner_trust.target_id
            or owner_presence.authorization_record_sha256
            != hashlib.sha256(canonical_bytes(record)).hexdigest()
        ):
            raise RuntimeError
        binding = canonical_mapping_bytes(
            {
                "approval_commitment_sha256": record.approval_commitment_sha256,
                "authorization_record_sha256": owner_presence.authorization_record_sha256,
                "candidate_commit": record.candidate_commit,
                "candidate_manifest_file_sha256": candidate.manifest_file_sha256,
                "candidate_manifest_sha256": record.candidate_manifest_sha256,
                "candidate_tree": record.candidate_tree,
                "issued_at": _utc_microsecond_timestamp(issued_at),
                "one_use_nonce": record.one_use_nonce,
                "owner_credential_id": owner_trust.owner_credential_id,
                "owner_presence_receipt_sha256": owner_presence.receipt_body_sha256,
                "preflight_runtime_manifest_sha256": record.preflight_runtime_manifest_sha256,
                "preflight_runtime_tar_sha256": record.preflight_runtime_tar_sha256,
                "purpose": "phase1.household-core.bootstrap.target-live-proof.v1",
                "random_nonce_b64": base64.b64encode(random_nonce).decode("ascii"),
                "schema_version": "tuntun.bootstrap-target-live-challenge.v1",
                "source_policy_sha256": record.source_policy_sha256,
                "target_id": owner_trust.target_id,
                "target_public_key_sha256": target_public_key_sha256,
                "valid_until": _utc_microsecond_timestamp(expires_at),
            }
        )
        challenge = hashlib.sha256(TARGET_CHALLENGE_DOMAIN + binding).digest()
        challenge_id = hashlib.sha256(challenge).hexdigest()
        with _TARGET_CHALLENGE_LOCK:
            if (
                challenge_id in _ACTIVE_TARGET_CHALLENGES
                or challenge_id in _CONSUMED_TARGET_CHALLENGES
            ):
                raise RuntimeError
            _ACTIVE_TARGET_CHALLENGES[challenge_id] = expires_at
        return _FreshTargetProofChallenge(
            challenge=challenge,
            challenge_id=challenge_id,
            issued_at=issued_at,
            expires_at=expires_at,
            binding_sha256=hashlib.sha256(binding).hexdigest(),
        )
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None


def _discard_fresh_target_proof_challenge(challenge: _FreshTargetProofChallenge) -> None:
    with _TARGET_CHALLENGE_LOCK:
        _ACTIVE_TARGET_CHALLENGES.pop(challenge.challenge_id, None)


def _consume_fresh_target_proof_challenge(
    challenge: _FreshTargetProofChallenge,
    *,
    now: datetime,
) -> None:
    try:
        if now.tzinfo is None:
            raise RuntimeError
        observed_at = now.astimezone(UTC)
        with _TARGET_CHALLENGE_LOCK:
            expires_at = _ACTIVE_TARGET_CHALLENGES.get(challenge.challenge_id)
            if expires_at is None or challenge.challenge_id in _CONSUMED_TARGET_CHALLENGES:
                raise RuntimeError
            if observed_at >= expires_at:
                _ACTIVE_TARGET_CHALLENGES.pop(challenge.challenge_id, None)
                _remember_consumed_target_challenge(challenge.challenge_id)
                raise RuntimeError
            _ACTIVE_TARGET_CHALLENGES.pop(challenge.challenge_id, None)
            _remember_consumed_target_challenge(challenge.challenge_id)
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None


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


def _load_owner_trust_bytes(raw: bytes, *, expected_target_id: str) -> BootstrapOwnerTrust:
    value = parse_bounded_json_value(
        raw,
        max_bytes=MAX_BOOTSTRAP_BYTES,
        max_depth=4,
        max_containers=16,
        max_structure_tokens=128,
    )
    try:
        if not isinstance(value, dict) or set(value) != {
            "schema_version",
            "target_id",
            "owner_credential_id",
            "owner_public_key_b64",
            "target_public_key_der_b64",
        }:
            raise RuntimeError
        if (
            value["schema_version"] != "1.0"
            or value["target_id"] != expected_target_id
            or not _is_target_id(value["target_id"])
            or not _is_owner_credential_id(value["owner_credential_id"])
        ):
            raise RuntimeError
        owner_public_raw = base64.b64decode(str(value["owner_public_key_b64"]), validate=True)
        target_public_der = base64.b64decode(str(value["target_public_key_der_b64"]), validate=True)
        if len(owner_public_raw) != 32 or not 16 <= len(target_public_der) <= 2048:
            raise RuntimeError
        public = serialization.load_der_public_key(target_public_der)
        if not isinstance(public, ec.EllipticCurvePublicKey) or not isinstance(
            public.curve,
            ec.SECP256R1,
        ):
            raise RuntimeError
        return BootstrapOwnerTrust(
            target_id=str(value["target_id"]),
            owner_credential_id=str(value["owner_credential_id"]),
            owner_public_key_raw=owner_public_raw,
            owner_public_key=Ed25519PublicKey.from_public_bytes(owner_public_raw),
            target_public_key_der=target_public_der,
        )
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None


def _load_owner_trust(path: Path, *, expected_target_id: str) -> BootstrapOwnerTrust:
    return _load_owner_trust_bytes(
        read_bootstrap_kit_file(path),
        expected_target_id=expected_target_id,
    )


def _parse_presence_time(value: object) -> datetime:
    if type(value) is not str or _UTC_MICROSECOND_TIMESTAMP.fullmatch(value) is None:
        raise RuntimeError
    parsed = datetime.fromisoformat(value.removesuffix("Z") + "+00:00")
    if parsed.tzinfo is None:
        raise RuntimeError
    return parsed.astimezone(UTC)


def _target_proof_signing_bytes(
    *,
    owner_credential_id: str,
    target_id: str,
    authorization_record_sha256: str,
    target_public_key_der: bytes,
    challenge: bytes,
) -> bytes:
    if (
        not _is_owner_credential_id(owner_credential_id)
        or not _is_target_id(target_id)
        or not _is_digest(authorization_record_sha256)
        or type(target_public_key_der) is not bytes
        or type(challenge) is not bytes
        or len(challenge) != 32
    ):
        raise RuntimeError("trusted bootstrap unavailable")
    return TARGET_CHALLENGE_DOMAIN + canonical_mapping_bytes(
        {
            "authorization_record_sha256": authorization_record_sha256,
            "challenge_b64": base64.b64encode(challenge).decode("ascii"),
            "owner_credential_id": owner_credential_id,
            "schema_version": "tuntun.bootstrap-target-proof.v1",
            "target_id": target_id,
            "target_public_key_sha256": hashlib.sha256(target_public_key_der).hexdigest(),
        }
    )


def _verify_authorization_bound_target_proof(
    *,
    owner_trust: BootstrapOwnerTrust,
    authorization_record_sha256: str,
    challenge_b64: object,
    signature_b64: object,
) -> tuple[bytes, bytes]:
    try:
        challenge = base64.b64decode(str(challenge_b64), validate=True)
        signature = base64.b64decode(str(signature_b64), validate=True)
        if len(challenge) != 32 or not 64 <= len(signature) <= 256:
            raise RuntimeError
        public = serialization.load_der_public_key(owner_trust.target_public_key_der)
        if not isinstance(public, ec.EllipticCurvePublicKey) or not isinstance(
            public.curve,
            ec.SECP256R1,
        ):
            raise RuntimeError
        public.verify(
            signature,
            _target_proof_signing_bytes(
                owner_credential_id=owner_trust.owner_credential_id,
                target_id=owner_trust.target_id,
                authorization_record_sha256=authorization_record_sha256,
                target_public_key_der=owner_trust.target_public_key_der,
                challenge=challenge,
            ),
            ec.ECDSA(hashes.SHA256()),
        )
        return challenge, signature
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None


def _load_presence_receipt(
    path: Path,
    *,
    owner_trust: BootstrapOwnerTrust,
    authorization_record_sha256: str,
    expected_receipt_sha256: str,
    now: datetime,
) -> OwnerPresenceReceipt:
    return _load_presence_receipt_bytes(
        read_bootstrap_kit_file(path),
        owner_trust=owner_trust,
        authorization_record_sha256=authorization_record_sha256,
        expected_receipt_sha256=expected_receipt_sha256,
        now=now,
    )


def _load_presence_receipt_bytes(
    raw: bytes,
    *,
    owner_trust: BootstrapOwnerTrust,
    authorization_record_sha256: str,
    expected_receipt_sha256: str,
    now: datetime,
) -> OwnerPresenceReceipt:
    value = parse_bounded_json_value(
        raw,
        max_bytes=MAX_BOOTSTRAP_BYTES,
        max_depth=4,
        max_containers=16,
        max_structure_tokens=128,
    )
    try:
        if not isinstance(value, dict) or set(value) != {
            "schema_version",
            "owner_credential_id",
            "target_id",
            "authorization_record_sha256",
            "owner_public_key_sha256",
            "target_proof_challenge_b64",
            "target_proof_signature_b64",
            "authorized",
            "verified_at",
            "receipt_signature_b64",
        }:
            raise RuntimeError
        if (
            value["schema_version"] != "1.0"
            or value["owner_credential_id"] != owner_trust.owner_credential_id
            or value["target_id"] != owner_trust.target_id
            or value["authorization_record_sha256"] != authorization_record_sha256
            or value["owner_public_key_sha256"]
            != hashlib.sha256(owner_trust.owner_public_key_raw).hexdigest()
            or type(value["authorized"]) is not bool
        ):
            raise RuntimeError
        verified_at = _parse_presence_time(value["verified_at"])
        if not verified_at <= now.astimezone(UTC) < verified_at + timedelta(minutes=15):
            raise RuntimeError
        target_proof_challenge, target_proof_signature = _verify_authorization_bound_target_proof(
            owner_trust=owner_trust,
            authorization_record_sha256=authorization_record_sha256,
            challenge_b64=value["target_proof_challenge_b64"],
            signature_b64=value["target_proof_signature_b64"],
        )
        unsigned = dict(value)
        signature_b64 = str(unsigned.pop("receipt_signature_b64"))
        unsigned_raw = canonical_mapping_bytes(unsigned)
        receipt_body_sha256 = hashlib.sha256(unsigned_raw).hexdigest()
        if receipt_body_sha256 != expected_receipt_sha256:
            raise RuntimeError
        signature = base64.b64decode(signature_b64, validate=True)
        if len(signature) != 64:
            raise RuntimeError
        owner_trust.owner_public_key.verify(signature, OWNER_PRESENCE_DOMAIN + unsigned_raw)
        return OwnerPresenceReceipt(
            owner_credential_id=str(value["owner_credential_id"]),
            target_id=str(value["target_id"]),
            authorization_record_sha256=str(value["authorization_record_sha256"]),
            owner_public_key_sha256=str(value["owner_public_key_sha256"]),
            target_public_key_der=owner_trust.target_public_key_der,
            target_proof_challenge=target_proof_challenge,
            target_proof_signature=target_proof_signature,
            target_proof_verified=True,
            authorized=value["authorized"],
            verified_at=verified_at,
            receipt_body_sha256=receipt_body_sha256,
        )
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None


def _open_external_owner_target_sampler(
    *,
    external_authority: object,
    owner_trust: BootstrapOwnerTrust,
) -> ExternalHardwareBootstrapTargetKeySampler:
    try:
        opener = getattr(external_authority, "open_bound_credential", None)
        if not callable(opener):
            raise RuntimeError
        sampler = opener(owner_trust)
        if type(sampler) is not ExternalHardwareBootstrapTargetKeySampler:
            raise RuntimeError
        return sampler
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None


def _verify_external_target_key_sample(
    *,
    sampler: ExternalHardwareBootstrapTargetKeySampler,
    owner_presence: OwnerPresenceReceipt,
    fresh_challenge: _FreshTargetProofChallenge,
    now: datetime,
) -> None:
    consumed = False
    try:
        if owner_presence.target_proof_verified is not True:
            raise RuntimeError
        sample = sampler.sample(fresh_challenge.challenge)
        if (
            type(sample) is not TargetKeySample
            or sample.proof_verified is not True
            or sample.challenge != fresh_challenge.challenge
            or not secrets.compare_digest(
                sample.public_key_der,
                owner_presence.target_public_key_der,
            )
        ):
            raise RuntimeError
        _consume_fresh_target_proof_challenge(fresh_challenge, now=now)
        consumed = True
    except Exception:
        raise RuntimeError("trusted bootstrap unavailable") from None
    finally:
        if not consumed:
            _discard_fresh_target_proof_challenge(fresh_challenge)


@contextmanager
def test_only_external_bootstrap_credentials(
    *,
    owner_credential_id: str,
    owner_public_key_raw: bytes,
    target_public_key_der: bytes,
    target_signer: object,
) -> Iterator[_TestOnlyExternalBootstrapAuthority]:
    yield _TestOnlyExternalBootstrapAuthority(
        owner_credential_id=owner_credential_id,
        owner_public_key_raw=owner_public_key_raw,
        target_public_key_der=target_public_key_der,
        target_signer=target_signer,
    )


test_only_external_bootstrap_credentials.__test__ = False  # type: ignore[attr-defined]


class BootstrapAuthorizationVerifier:
    def __init__(
        self,
        *,
        envelope: SignedBootstrapAuthorization,
        owner_trust: BootstrapOwnerTrust,
        owner_presence: OwnerPresenceReceipt,
        now: datetime,
    ) -> None:
        self._envelope = envelope
        self._owner_trust = owner_trust
        self._owner_presence = owner_presence
        self._now = now

    @classmethod
    def load_envelope(cls, path: Path) -> SignedBootstrapAuthorization:
        return cls.load_envelope_bytes(read_bootstrap_kit_file(path))

    @classmethod
    def load_envelope_bytes(cls, raw: bytes) -> SignedBootstrapAuthorization:
        try:
            value = parse_contract_json(
                SignedBootstrapAuthorization,
                raw,
                max_bytes=MAX_BOOTSTRAP_BYTES,
                require_canonical=True,
            )
            if value.record.purpose != "phase1.household-core.bootstrap.v1":
                raise RuntimeError
            return value
        except Exception:
            raise RuntimeError("trusted bootstrap unavailable") from None

    def verify_candidate(self, candidate: CandidateContext) -> VerifiedBootstrapApproval:
        try:
            signed = self._envelope
            record = signed.record
            now = self._now.astimezone(UTC)
            if signed.owner_credential_id != self._owner_trust.owner_credential_id:
                raise RuntimeError
            if self._owner_presence.owner_credential_id != signed.owner_credential_id:
                raise RuntimeError
            if self._owner_presence.authorized is not True:
                raise RuntimeError
            if (
                self._owner_presence.receipt_body_sha256 != signed.owner_presence_receipt_sha256
                or not _is_digest(self._owner_presence.receipt_body_sha256)
                or self._owner_presence.target_id != record.target_id
            ):
                raise RuntimeError
            if record.purpose != "phase1.household-core.bootstrap.v1":
                raise RuntimeError
            if record.candidate_version != RELEASE_CANDIDATE_VERSION:
                raise RuntimeError
            if record.release_tag != RELEASE_TAG:
                raise RuntimeError
            if record.target_id != self._owner_trust.target_id:
                raise RuntimeError
            if not record.valid_from <= now < record.valid_until:
                raise RuntimeError
            if record.valid_until - record.valid_from > timedelta(minutes=15):
                raise RuntimeError
            if record.candidate_commit != candidate.manifest.candidate_commit:
                raise RuntimeError
            if record.candidate_version != candidate.manifest.candidate_version:
                raise RuntimeError
            if record.release_tag != candidate.manifest.release_tag:
                raise RuntimeError
            if record.candidate_tree != candidate.manifest.candidate_tree:
                raise RuntimeError
            if record.candidate_manifest_sha256 != candidate.manifest_file_sha256:
                raise RuntimeError
            if record.source_policy_sha256 != candidate.manifest.source_policy_sha256:
                raise RuntimeError
            if (
                record.preflight_runtime_manifest_sha256
                != candidate.manifest.preflight_runtime_manifest_sha256
            ):
                raise RuntimeError
            if (
                record.preflight_runtime_tar_sha256
                != candidate.manifest.preflight_runtime_tar_sha256
            ):
                raise RuntimeError
            if (
                record.execution_closure.runtime_manifest_sha256
                != record.preflight_runtime_manifest_sha256
            ):
                raise RuntimeError
            if (
                record.execution_closure.preflight_runtime_tar_sha256
                != record.preflight_runtime_tar_sha256
            ):
                raise RuntimeError
            from tuntun_core.deploy.preflight import approval_commitment_sha256

            if record.approval_commitment_sha256 != approval_commitment_sha256(
                authority_kind="one_use_bootstrap",
                target_id=record.target_id,
                candidate_commit=record.candidate_commit,
                candidate_tree=record.candidate_tree,
                candidate_manifest_sha256=record.candidate_manifest_sha256,
                source_policy_sha256=record.source_policy_sha256,
                execution_closure=record.execution_closure,
            ):
                raise RuntimeError
            self._owner_trust.owner_public_key.verify(
                base64.b64decode(signed.signature_b64, validate=True),
                signed.signing_bytes(),
            )
            if self._owner_presence.target_proof_verified is not True:
                raise RuntimeError
            if (
                self._owner_presence.target_public_key_der
                != self._owner_trust.target_public_key_der
            ):
                raise RuntimeError
            if (
                hashlib.sha256(self._owner_presence.target_public_key_der).hexdigest()
                != record.target_public_key_sha256
            ):
                raise RuntimeError
            return VerifiedBootstrapApproval(
                target_id=record.target_id,
                approval_commitment_sha256=record.approval_commitment_sha256,
                source_policy_sha256=record.source_policy_sha256,
                execution_closure=record.execution_closure,
                one_use_nonce=record.one_use_nonce,
                candidate_commit=record.candidate_commit,
                candidate_tree=record.candidate_tree,
                candidate_manifest_sha256=record.candidate_manifest_sha256,
            )
        except Exception:
            raise RuntimeError("trusted bootstrap unavailable") from None


def _require_external_owner_trust_path(candidate_dir: Path, owner_trust_path: Path) -> None:
    try:
        candidate_root = Path(candidate_dir).resolve(strict=True)
        trust = Path(owner_trust_path).resolve(strict=True)
    except OSError:
        raise RuntimeError("trusted bootstrap unavailable") from None
    if trust == candidate_root or trust.is_relative_to(candidate_root):
        raise RuntimeError("trusted bootstrap unavailable")


def production_clean_bootstrap_preflight(
    *,
    candidate_dir: Path,
    home: Path,
    authorization_path: Path,
    owner_trust_path: Path,
    owner_presence_receipt_path: Path,
) -> VerifiedBootstrapPreflight:
    from tuntun_core.deploy.preflight import run_clean_bootstrap_preflight

    native_context = claim_verified_candidate_context(candidate_dir)
    candidate = native_context.candidate
    _require_external_owner_trust_path(candidate.root, owner_trust_path)
    envelope = BootstrapAuthorizationVerifier.load_envelope_bytes(
        native_context.open_owner_kit_file(authorization_path)
    )
    now = secure_utc_now()
    owner_trust = _load_owner_trust_bytes(
        native_context.open_owner_kit_file(owner_trust_path),
        expected_target_id=envelope.record.target_id,
    )
    bound_target_sampler = _open_external_owner_target_sampler(
        external_authority=native_context.owner_authority(),
        owner_trust=owner_trust,
    )
    owner_presence = _load_presence_receipt_bytes(
        native_context.open_owner_kit_file(owner_presence_receipt_path),
        owner_trust=owner_trust,
        authorization_record_sha256=hashlib.sha256(canonical_bytes(envelope.record)).hexdigest(),
        expected_receipt_sha256=envelope.owner_presence_receipt_sha256,
        now=now,
    )
    fresh_target_challenge = _issue_fresh_target_proof_challenge(
        envelope=envelope,
        candidate=candidate,
        owner_trust=owner_trust,
        owner_presence=owner_presence,
        now=now,
    )
    _verify_external_target_key_sample(
        sampler=bound_target_sampler,
        owner_presence=owner_presence,
        fresh_challenge=fresh_target_challenge,
        now=secure_utc_now(),
    )
    verifier = BootstrapAuthorizationVerifier(
        envelope=envelope,
        owner_trust=owner_trust,
        owner_presence=owner_presence,
        now=now,
    )
    approval = verifier.verify_candidate(candidate)
    report = run_clean_bootstrap_preflight(home, native_context.command_runner(approval), approval)
    if report.ok is not True:
        raise RuntimeError("clean bootstrap preflight failed")
    seal = seal_verified_candidate_context(
        native_context,
        approval=approval,
        report=report,
        expires_at=envelope.record.valid_until,
    )
    value = object.__new__(VerifiedBootstrapPreflight)
    object.__setattr__(value, "report", report)
    object.__setattr__(value, "approval", approval)
    object.__setattr__(value, "candidate", candidate)
    object.__setattr__(value, "verification_seal", seal)
    object.__setattr__(value, "owner_public_key_raw", owner_trust.owner_public_key_raw)
    object.__setattr__(
        value,
        "owner_key_id",
        f"owner:authority:v{envelope.record.authority_generation}",
    )
    object.__setattr__(value, "authority_generation", envelope.record.authority_generation)
    object.__setattr__(value, "target_public_key_der", owner_trust.target_public_key_der)
    object.__setattr__(value, "authority_kind", "one_use_bootstrap")
    _ISSUED_BOOTSTRAP_PREFLIGHTS.add(value)
    return value


def consume_verified_bootstrap_preflight(
    preflight: VerifiedBootstrapPreflight,
    *,
    installer_id: str,
) -> BootstrapConsumptionClaim:
    if (
        type(preflight) is not VerifiedBootstrapPreflight
        or not _is_issued_bootstrap_preflight(preflight)
        or preflight.report.ok is not True
    ):
        raise RuntimeError("trusted bootstrap unavailable")
    return consume_verified_preflight_seal(
        preflight.verification_seal,
        installer_id=installer_id,
    )


__all__ = (
    "BootstrapAuthorizationVerifier",
    "BootstrapOwnerTrust",
    "consume_verified_bootstrap_preflight",
    "ExternalHardwareBootstrapTargetKeySampler",
    "OwnerPresenceReceipt",
    "OWNER_PRESENCE_DOMAIN",
    "TARGET_CHALLENGE_DOMAIN",
    "VerifiedBootstrapApproval",
    "VerifiedBootstrapPreflight",
    "production_clean_bootstrap_preflight",
    "secure_utc_now",
    "test_only_external_bootstrap_credentials",
)
