from __future__ import annotations

import base64
import binascii
import os
import re
import secrets
import stat
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType
from typing import Any, Literal, Protocol, cast
from uuid import UUID, uuid4

import jsonschema  # type: ignore[import-untyped]
import rfc8785
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator
from tuntun_contracts.base import ContractParseError, parse_bounded_json_value
from tuntun_core.adapters.keychain.provider import (
    SecretProvider,
    validate_secret_identifier,
    validate_secret_value,
)

type EvidencePurpose = Literal[
    "qualification",
    "security",
    "collection_request",
    "target_commissioning",
    "target_runtime",
    "network_scan",
    "acceptance",
    "bilingual_persona_score",
    "private_data_scan",
    "hardware",
    "live_provider",
    "controlled_web",
    "soak_run",
    "soak_bundle",
    "latency_deviation",
    "family_stage",
    "family_review",
    "family_trial",
    "p1r0_approval",
    "publication",
]
type JSONPrimitive = str | int | bool | None
type JSONValue = JSONPrimitive | list["JSONValue"] | dict[str, "JSONValue"]

MAX_SIGNED_EVIDENCE_BYTES = 2_097_152
MAX_CONTROL_JSON_BYTES = 524_288
OWNER_PURPOSES = frozenset(
    {"target_commissioning", "latency_deviation", "family_review", "p1r0_approval", "publication"}
)
AUTOMATION_PURPOSES = frozenset(
    {
        "qualification",
        "security",
        "collection_request",
        "target_runtime",
        "network_scan",
        "acceptance",
        "bilingual_persona_score",
        "private_data_scan",
        "hardware",
        "live_provider",
        "controlled_web",
        "soak_run",
        "soak_bundle",
        "family_stage",
        "family_trial",
    }
)
DOMAIN = b"tuntun:release-evidence:v1\0"
RELEASE_SIGNER_SERVICE = re.compile(r"^tuntun\.release\.[a-z0-9][a-z0-9._-]{0,96}$")
RELEASE_SIGNER_ACCOUNT = re.compile(r"^ed25519-v[1-9][0-9]{0,8}$")


@dataclass(frozen=True, slots=True)
class ReleaseEvidenceKeySpec:
    key_id: str
    purpose: EvidencePurpose | str
    key_role: Literal["automation", "owner"]
    service: str
    account: str


class Clock(Protocol):
    def now(self) -> datetime: ...


class EvidenceSigningService(Protocol):
    key_id: str
    purpose: EvidencePurpose | str

    def sign(self, payload: Mapping[str, Any]) -> SignedEvidence: ...


def write_new_private_file(path: Path, data: bytes, *, max_bytes: int) -> None:
    """Atomically create one owner-only file without replacing an existing name."""
    if (
        not isinstance(path, Path)
        or type(data) is not bytes
        or type(max_bytes) is not int
        or max_bytes <= 0
        or len(data) > max_bytes
        or path.name in {"", ".", ".."}
    ):
        raise ValueError("private output rejected")
    parent = path.parent
    parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    directory_fd = os.open(parent, directory_flags)
    temporary = f".{path.name}.{os.getpid()}.{uuid4().hex}.tmp"
    created = False
    try:
        directory_stat = os.fstat(directory_fd)
        if not stat.S_ISDIR(directory_stat.st_mode) or directory_stat.st_uid != os.geteuid():
            raise PermissionError("private output directory rejected")
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(temporary, flags, 0o600, dir_fd=directory_fd)
        try:
            os.fchmod(fd, 0o600)
            view = memoryview(data)
            while view:
                written = os.write(fd, view)
                if written <= 0:
                    raise OSError("private output write failed")
                view = view[written:]
            os.fsync(fd)
        finally:
            os.close(fd)
        os.link(
            temporary,
            path.name,
            src_dir_fd=directory_fd,
            dst_dir_fd=directory_fd,
            follow_symlinks=False,
        )
        created = True
        os.fsync(directory_fd)
    finally:
        with suppress(FileNotFoundError):
            os.unlink(temporary, dir_fd=directory_fd)
        os.close(directory_fd)
    if not created:
        raise OSError("private output was not created")


def _json_ready(value: Any) -> Any:
    if isinstance(value, datetime):
        if value.tzinfo is None:
            raise ValueError("datetime must be timezone-aware")
        return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, bytes):
        return base64.b64encode(value).decode("ascii")
    if isinstance(value, Mapping):
        result: dict[str, Any] = {}
        for key, item in value.items():
            if type(key) is not str:
                raise TypeError("canonical JSON mapping keys must be strings")
            if key in result:
                raise ValueError("canonical JSON mapping keys duplicate")
            result[key] = _json_ready(item)
        return result
    if isinstance(value, tuple):
        return [_json_ready(item) for item in value]
    if isinstance(value, list):
        return [_json_ready(item) for item in value]
    return value


def canonical(value: Any) -> bytes:
    try:
        return rfc8785.dumps(_json_ready(value))
    except (TypeError, ValueError, rfc8785.CanonicalizationError) as error:
        raise ValueError("evidence canonicalization rejected") from error


def _strict_json_value(value: Any) -> JSONValue:
    if value is None or type(value) in {str, int, bool}:
        return cast(JSONValue, value)
    if isinstance(value, list):
        return [_strict_json_value(item) for item in value]
    if isinstance(value, tuple):
        return [_strict_json_value(item) for item in value]
    if isinstance(value, Mapping):
        result: dict[str, JSONValue] = {}
        for key, item in value.items():
            if type(key) is not str:
                raise ValueError("evidence payload key invalid")
            result[key] = _strict_json_value(item)
        return result
    raise ValueError("evidence payload must contain JSON values only")


class ProtectedEvidenceHeader(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, revalidate_instances="always"
    )

    envelope_version: Literal["tuntun.signed-evidence.v1"] = "tuntun.signed-evidence.v1"
    key_id: str = Field(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")
    algorithm: Literal["Ed25519"] = "Ed25519"
    purpose: EvidencePurpose
    signed_at: AwareDatetime


class SignedEvidence(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, revalidate_instances="always"
    )

    protected: ProtectedEvidenceHeader
    payload: dict[str, Any] = Field(max_length=4096)
    signature_b64: str = Field(min_length=88, max_length=88, pattern=r"^[A-Za-z0-9+/]{86}==$")

    @field_validator("payload", mode="before")
    @classmethod
    def bounded_payload_keys(cls, value: Any) -> dict[str, JSONValue]:
        if not isinstance(value, Mapping):
            raise ValueError("evidence payload must be an object")
        result: dict[str, JSONValue] = {}
        for key, item in value.items():
            if type(key) is not str or not 1 <= len(key) <= 128:
                raise ValueError("evidence payload key invalid")
            result[key] = _strict_json_value(item)
        return result

    @field_validator("signature_b64")
    @classmethod
    def canonical_ed25519_signature(cls, value: str) -> str:
        try:
            decoded = base64.b64decode(value, validate=True)
        except (ValueError, binascii.Error) as error:
            raise ValueError("evidence signature is not canonical base64") from error
        if len(decoded) != 64 or base64.b64encode(decoded).decode("ascii") != value:
            raise ValueError("evidence signature must encode exactly 64 bytes")
        return value


@dataclass(frozen=True, slots=True)
class SignerRecord:
    key_id: str
    algorithm: Literal["Ed25519"]
    public_key: Ed25519PublicKey
    public_key_bytes: bytes
    key_role: Literal["automation", "owner"]
    purposes: frozenset[str]
    not_before: datetime
    not_after: datetime
    revoked_at: datetime | None
    keychain_service: str | None = None
    keychain_account: str | None = None


def _purpose_matches_role(purpose: str, role: str) -> bool:
    if role == "owner":
        return purpose in OWNER_PURPOSES
    if role == "automation":
        return purpose in AUTOMATION_PURPOSES
    return False


def _validate_release_key_binding(service: str, account: str) -> tuple[str, str]:
    try:
        service, account = validate_secret_identifier(service, account)
    except ValueError as error:
        raise ValueError("release evidence signer service invalid") from error
    if RELEASE_SIGNER_SERVICE.fullmatch(service) is None:
        raise ValueError("release evidence signer service invalid")
    if RELEASE_SIGNER_ACCOUNT.fullmatch(account) is None:
        raise ValueError("release evidence signer account invalid")
    return service, account


def _public_key_bytes(private_key: Ed25519PrivateKey) -> bytes:
    return private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )


def _seed_public_key_bytes(seed: bytes) -> bytes:
    return _public_key_bytes(Ed25519PrivateKey.from_private_bytes(seed))


def _public_key_b64(private_key: Ed25519PrivateKey) -> str:
    return base64.b64encode(_public_key_bytes(private_key)).decode("ascii")


def _is_placeholder_public_key(material: bytes) -> bool:
    return len(set(material)) <= 1


def default_release_evidence_key_specs() -> tuple[ReleaseEvidenceKeySpec, ...]:
    return (
        ReleaseEvidenceKeySpec(
            "qualification-v1",
            "qualification",
            "automation",
            "tuntun.release.qualification",
            "ed25519-v1",
        ),
        ReleaseEvidenceKeySpec(
            "security-v1", "security", "automation", "tuntun.release.security", "ed25519-v1"
        ),
        ReleaseEvidenceKeySpec(
            "collection-request-v1",
            "collection_request",
            "automation",
            "tuntun.release.collection-request",
            "ed25519-v1",
        ),
        ReleaseEvidenceKeySpec(
            "target-commissioning-owner-v1",
            "target_commissioning",
            "owner",
            "tuntun.release.target-commissioning",
            "ed25519-v1",
        ),
        ReleaseEvidenceKeySpec(
            "target-runtime-v1",
            "target_runtime",
            "automation",
            "tuntun.release.target-runtime",
            "ed25519-v1",
        ),
        ReleaseEvidenceKeySpec(
            "network-scan-v1",
            "network_scan",
            "automation",
            "tuntun.release.network-scan",
            "ed25519-v1",
        ),
        ReleaseEvidenceKeySpec(
            "acceptance-v1",
            "acceptance",
            "automation",
            "tuntun.release.acceptance",
            "ed25519-v1",
        ),
        ReleaseEvidenceKeySpec(
            "bilingual-persona-score-v1",
            "bilingual_persona_score",
            "automation",
            "tuntun.release.bilingual-persona-score",
            "ed25519-v1",
        ),
        ReleaseEvidenceKeySpec(
            "private-data-scan-v1",
            "private_data_scan",
            "automation",
            "tuntun.release.private-data-scan",
            "ed25519-v1",
        ),
        ReleaseEvidenceKeySpec(
            "hardware-evidence-v1",
            "hardware",
            "automation",
            "tuntun.release.hardware-evidence",
            "ed25519-v1",
        ),
        ReleaseEvidenceKeySpec(
            "live-provider-evidence-v1",
            "live_provider",
            "automation",
            "tuntun.release.live-provider-evidence",
            "ed25519-v1",
        ),
        ReleaseEvidenceKeySpec(
            "soak-run-v1", "soak_run", "automation", "tuntun.release.soak-run", "ed25519-v1"
        ),
        ReleaseEvidenceKeySpec(
            "soak-bundle-v1",
            "soak_bundle",
            "automation",
            "tuntun.release.soak-bundle",
            "ed25519-v1",
        ),
        ReleaseEvidenceKeySpec(
            "latency-deviation-owner-v1",
            "latency_deviation",
            "owner",
            "tuntun.release.latency-deviation",
            "ed25519-v1",
        ),
        ReleaseEvidenceKeySpec(
            "family-stage-v1",
            "family_stage",
            "automation",
            "tuntun.release.family-stage",
            "ed25519-v1",
        ),
        ReleaseEvidenceKeySpec(
            "family-review-owner-v1",
            "family_review",
            "owner",
            "tuntun.release.family-review",
            "ed25519-v1",
        ),
        ReleaseEvidenceKeySpec(
            "family-trial-v1",
            "family_trial",
            "automation",
            "tuntun.release.family-trial",
            "ed25519-v1",
        ),
        ReleaseEvidenceKeySpec(
            "p1r0-approval-owner-v1",
            "p1r0_approval",
            "owner",
            "tuntun.release.p1r0-approval",
            "ed25519-v1",
        ),
        ReleaseEvidenceKeySpec(
            "publication-owner-v1",
            "publication",
            "owner",
            "tuntun.release.publication",
            "ed25519-v1",
        ),
    )


def _read_stable_file(path: Path, *, max_bytes: int) -> bytes:
    named = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(named.st_mode) or named.st_size > max_bytes:
        raise ValueError("control JSON path is not a bounded regular file")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        opened = os.fstat(fd)
        if (opened.st_dev, opened.st_ino, opened.st_size) != (
            named.st_dev,
            named.st_ino,
            named.st_size,
        ):
            raise ValueError("control JSON changed before read")
        chunks = []
        remaining = opened.st_size
        while remaining:
            chunk = os.read(fd, min(remaining, 1024 * 1024))
            if not chunk:
                raise ValueError("control JSON changed during read")
            chunks.append(chunk)
            remaining -= len(chunk)
        after = os.fstat(fd)
        named_after = path.stat(follow_symlinks=False)
        if (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
            after.st_ctime_ns,
        ) != (
            opened.st_dev,
            opened.st_ino,
            opened.st_size,
            opened.st_mtime_ns,
            opened.st_ctime_ns,
        ) or (named_after.st_dev, named_after.st_ino) != (opened.st_dev, opened.st_ino):
            raise ValueError("control JSON changed after read")
        return b"".join(chunks)
    finally:
        os.close(fd)


def read_stable_bytes(path: Path, *, max_bytes: int) -> bytes:
    return _read_stable_file(path, max_bytes=max_bytes)


def _canonical_compare(raw: bytes) -> bytes:
    return raw[:-1] if raw.endswith(b"\n") else raw


def parse_control_json_bytes(
    raw: bytes,
    *,
    max_bytes: int = MAX_CONTROL_JSON_BYTES,
    require_canonical: bool = False,
) -> Any:
    value = parse_bounded_json_value(
        raw,
        max_bytes=max_bytes,
        max_depth=32,
        max_containers=4096,
        max_structure_tokens=16_384,
    )
    if require_canonical and canonical(value) != _canonical_compare(raw):
        raise ValueError("control JSON is not canonical JCS")
    return value


def parse_control_json(
    path: Path,
    *,
    max_bytes: int = MAX_CONTROL_JSON_BYTES,
    require_canonical: bool = False,
) -> Any:
    return parse_control_json_bytes(
        _read_stable_file(path, max_bytes=max_bytes),
        max_bytes=max_bytes,
        require_canonical=require_canonical,
    )


class SignerRegistry:
    def __init__(self, records: Mapping[str, SignerRecord]) -> None:
        self.records = MappingProxyType(dict(records))

    @classmethod
    def load(cls, schema_path: Path, registry_path: Path) -> SignerRegistry:
        schema = parse_control_json(schema_path, max_bytes=262_144, require_canonical=False)
        raw = parse_control_json(registry_path, max_bytes=131_072, require_canonical=True)
        return cls._load_parsed(schema, raw)

    @classmethod
    def load_bytes(cls, schema_raw: bytes, registry_raw: bytes) -> SignerRegistry:
        schema = parse_control_json_bytes(
            schema_raw,
            max_bytes=262_144,
            require_canonical=False,
        )
        raw = parse_control_json_bytes(
            registry_raw,
            max_bytes=131_072,
            require_canonical=True,
        )
        return cls._load_parsed(schema, raw)

    @classmethod
    def _load_parsed(cls, schema: Any, raw: Any) -> SignerRegistry:
        try:
            jsonschema.Draft202012Validator.check_schema(schema)
            jsonschema.Draft202012Validator(
                schema, format_checker=jsonschema.FormatChecker()
            ).validate(raw)
        except jsonschema.ValidationError as error:
            raise ValueError("evidence signer registry schema rejected") from error
        records: dict[str, SignerRecord] = {}
        seen_material: set[bytes] = set()
        for item in raw["signers"]:
            material = base64.b64decode(item["public_key_b64"], validate=True)
            if len(material) != 32:
                raise ValueError("evidence public key must be Ed25519 raw key bytes")
            if _is_placeholder_public_key(material):
                raise ValueError("placeholder evidence public key")
            if material in seen_material:
                raise ValueError("duplicate evidence public-key alias")
            seen_material.add(material)
            purposes = frozenset(item["purposes"])
            if len(purposes) != 1:
                raise ValueError("one evidence purpose per key")
            role = item["key_role"]
            if (role == "owner" and not purposes <= OWNER_PURPOSES) or (
                role == "automation" and not purposes <= AUTOMATION_PURPOSES
            ):
                raise ValueError("evidence purpose/key-role mismatch")
            keychain_service = item.get("keychain_service")
            keychain_account = item.get("keychain_account")
            if (keychain_service is None) != (keychain_account is None):
                raise ValueError("release evidence signer keychain binding incomplete")
            if keychain_service is not None and keychain_account is not None:
                keychain_service, keychain_account = _validate_release_key_binding(
                    keychain_service, keychain_account
                )
            not_before = datetime.fromisoformat(item["not_before"])
            not_after = datetime.fromisoformat(item["not_after"])
            revoked = (
                None if item["revoked_at"] is None else datetime.fromisoformat(item["revoked_at"])
            )
            if not_before.tzinfo is None or not_after.tzinfo is None:
                raise ValueError("evidence key validity must be timezone-aware")
            if not_before >= not_after:
                raise ValueError("invalid evidence key validity window")
            if item["key_id"] in records:
                raise ValueError("duplicate evidence key id")
            records[item["key_id"]] = SignerRecord(
                key_id=item["key_id"],
                algorithm=item["algorithm"],
                public_key=Ed25519PublicKey.from_public_bytes(material),
                public_key_bytes=material,
                key_role=role,
                purposes=purposes,
                not_before=not_before,
                not_after=not_after,
                revoked_at=revoked,
                keychain_service=keychain_service,
                keychain_account=keychain_account,
            )
        return cls(records)


def _validated_key_spec(spec: ReleaseEvidenceKeySpec) -> ReleaseEvidenceKeySpec:
    service, account = _validate_release_key_binding(spec.service, spec.account)
    if not isinstance(spec.key_id, str) or not 8 <= len(spec.key_id) <= 128:
        raise ValueError("release evidence signer key id invalid")
    if not _purpose_matches_role(str(spec.purpose), spec.key_role):
        raise ValueError("evidence purpose/key-role mismatch")
    return ReleaseEvidenceKeySpec(spec.key_id, spec.purpose, spec.key_role, service, account)


def release_evidence_key_spec_for_service(
    service: str,
    purpose: EvidencePurpose | str,
) -> ReleaseEvidenceKeySpec:
    service, _ = _validate_release_key_binding(service, "ed25519-v1")
    for spec in default_release_evidence_key_specs():
        if spec.service == service and spec.purpose == purpose:
            return _validated_key_spec(spec)
    raise PermissionError("trusted release signing service is not configured")


def _load_seed(provider: SecretProvider, spec: ReleaseEvidenceKeySpec) -> bytes:
    try:
        seed = validate_secret_value(provider.get(spec.service, spec.account))
    except Exception as error:
        raise RuntimeError("missing release evidence signing key") from error
    if len(seed) != 32:
        raise RuntimeError("invalid release evidence signing key")
    try:
        _seed_public_key_bytes(seed)
    except Exception as error:
        raise RuntimeError("invalid release evidence signing key") from error
    return seed


def _new_seed() -> bytes:
    seed = secrets.token_bytes(32)
    if _is_placeholder_public_key(_seed_public_key_bytes(seed)):
        return _new_seed()
    return seed


def provision_keychain_signer_registry(
    provider: SecretProvider,
    specs: tuple[ReleaseEvidenceKeySpec, ...],
    *,
    registry_path: Path,
    now: datetime,
    not_after: datetime,
    rotate: bool = False,
) -> None:
    if now.tzinfo is None or not_after.tzinfo is None or not now < not_after:
        raise ValueError("release evidence signer validity window invalid")
    seen_ids: set[str] = set()
    seen_keychains: set[tuple[str, str]] = set()
    signers: list[dict[str, Any]] = []
    for raw_spec in specs:
        spec = _validated_key_spec(raw_spec)
        if spec.key_id in seen_ids:
            raise ValueError("duplicate evidence key id")
        keychain_id = (spec.service, spec.account)
        if keychain_id in seen_keychains:
            raise ValueError("duplicate release evidence keychain binding")
        seen_ids.add(spec.key_id)
        seen_keychains.add(keychain_id)
        if rotate or not provider.exists(spec.service, spec.account):
            provider.set(spec.service, spec.account, _new_seed())
        seed = _load_seed(provider, spec)
        public_key_b64 = base64.b64encode(_seed_public_key_bytes(seed)).decode("ascii")
        signers.append(
            {
                "key_id": spec.key_id,
                "algorithm": "Ed25519",
                "public_key_b64": public_key_b64,
                "key_role": spec.key_role,
                "purposes": [spec.purpose],
                "not_before": now.astimezone(UTC).isoformat().replace("+00:00", "Z"),
                "not_after": not_after.astimezone(UTC).isoformat().replace("+00:00", "Z"),
                "revoked_at": None,
                "keychain_service": spec.service,
                "keychain_account": spec.account,
            }
        )
    registry_value = {
        "schema_version": "tuntun.evidence-signers.v1",
        "signers": sorted(signers, key=lambda item: item["key_id"]),
    }
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    registry_path.write_bytes(canonical(registry_value))


def verify_keychain_signer_registry_binding(
    provider: SecretProvider,
    registry: SignerRegistry,
    specs: tuple[ReleaseEvidenceKeySpec, ...],
) -> None:
    for raw_spec in specs:
        spec = _validated_key_spec(raw_spec)
        record = registry.records.get(spec.key_id)
        if (
            record is None
            or record.key_role != spec.key_role
            or record.purposes != {str(spec.purpose)}
            or record.keychain_service != spec.service
            or record.keychain_account != spec.account
        ):
            raise RuntimeError("release evidence signer registry binding mismatch")
        seed = _load_seed(provider, spec)
        if _seed_public_key_bytes(seed) != record.public_key_bytes:
            raise RuntimeError("release evidence signer registry binding mismatch")


class EvidenceSigner:
    def __init__(
        self,
        key_id: str,
        purpose: EvidencePurpose | str,
        private_key: Ed25519PrivateKey,
        clock: Clock,
    ) -> None:
        self.key_id = key_id
        self.purpose = purpose
        self.private_key = private_key
        self.clock = clock

    def sign(self, payload: Mapping[str, Any]) -> SignedEvidence:
        encoded = canonical(payload)
        bounded = parse_bounded_json_value(
            encoded,
            max_bytes=MAX_SIGNED_EVIDENCE_BYTES,
            max_depth=32,
            max_containers=4096,
            max_structure_tokens=16_384,
        )
        if not isinstance(bounded, dict):
            raise ValueError("evidence payload must be an object")
        header = ProtectedEvidenceHeader(
            key_id=self.key_id,
            purpose=cast(EvidencePurpose, self.purpose),
            signed_at=self.clock.now(),
        )
        body = canonical({"protected": header.model_dump(mode="json"), "payload": bounded})
        signature = self.private_key.sign(DOMAIN + body)
        return SignedEvidence(
            protected=header,
            payload=bounded,
            signature_b64=base64.b64encode(signature).decode("ascii"),
        )


class KeychainEvidenceSigner:
    __slots__ = ("key_id", "purpose", "_provider", "_service", "_account", "_clock")

    def __init__(
        self,
        *,
        key_id: str,
        purpose: EvidencePurpose | str,
        provider: SecretProvider,
        service: str,
        account: str,
        clock: Clock,
    ) -> None:
        service, account = _validate_release_key_binding(service, account)
        self.key_id = key_id
        self.purpose = purpose
        self._provider = provider
        self._service = service
        self._account = account
        self._clock = clock

    def sign(self, payload: Mapping[str, Any]) -> SignedEvidence:
        try:
            seed = validate_secret_value(self._provider.get(self._service, self._account))
            if len(seed) != 32:
                raise ValueError("Ed25519 seed must be 32 bytes")
            private_key = Ed25519PrivateKey.from_private_bytes(seed)
        except Exception as error:
            raise RuntimeError("invalid release evidence signing key") from error
        return EvidenceSigner(self.key_id, self.purpose, private_key, self._clock).sign(payload)


def macos_keychain_evidence_signer(
    *,
    key_id: str,
    purpose: EvidencePurpose | str,
    service: str,
    account: str,
    clock: Clock,
) -> KeychainEvidenceSigner:
    from tuntun_core.adapters.keychain.macos import (
        MacOSKeychainSecretProvider,
    )

    return KeychainEvidenceSigner(
        key_id=key_id,
        purpose=purpose,
        provider=MacOSKeychainSecretProvider(),
        service=service,
        account=account,
        clock=clock,
    )


def signed_body(envelope: SignedEvidence) -> bytes:
    return canonical(
        {
            "protected": envelope.protected.model_dump(mode="json"),
            "payload": envelope.payload,
        }
    )


def _freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({str(key): _freeze(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value


def _validate_schema_first(envelope: SignedEvidence, schema: Mapping[str, Any]) -> None:
    try:
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(
            envelope.payload
        )
    except jsonschema.ValidationError as error:
        raise ValueError("invalid evidence envelope or payload schema") from error


def _detached_envelope(value: SignedEvidence | Mapping[str, Any]) -> SignedEvidence:
    try:
        raw = value.model_dump(mode="python") if isinstance(value, SignedEvidence) else dict(value)
        return SignedEvidence.model_validate(raw, strict=True)
    except Exception as error:
        raise ValueError("invalid evidence envelope or payload schema") from error


def open_signed_evidence(
    envelope: SignedEvidence | Mapping[str, Any],
    schema: Mapping[str, Any],
    registry: SignerRegistry,
    expected_purpose: EvidencePurpose | str,
    now: datetime,
) -> Mapping[str, Any]:
    checked = _detached_envelope(envelope)
    _validate_schema_first(checked, schema)
    record = registry.records.get(checked.protected.key_id)
    if record is None or checked.protected.algorithm != record.algorithm:
        raise ValueError("unauthorized evidence key or algorithm")
    if checked.protected.purpose != expected_purpose or expected_purpose not in record.purposes:
        raise ValueError("wrong evidence purpose")
    signed_at = checked.protected.signed_at
    if signed_at.tzinfo is None:
        raise ValueError("evidence signed_at must be timezone-aware")
    if record.revoked_at is not None:
        raise ValueError("revoked evidence key")
    if not record.not_before <= signed_at <= record.not_after or signed_at > now + timedelta(
        minutes=5
    ):
        raise ValueError("evidence outside signer validity")
    try:
        signature = base64.b64decode(checked.signature_b64, validate=True)
        record.public_key.verify(signature, DOMAIN + signed_body(checked))
    except (InvalidSignature, ValueError, binascii.Error) as error:
        raise ValueError("invalid evidence signature") from error
    payload = parse_bounded_json_value(
        canonical(checked.payload),
        max_bytes=MAX_SIGNED_EVIDENCE_BYTES,
        max_depth=32,
        max_containers=4096,
        max_structure_tokens=16_384,
    )
    if not isinstance(payload, dict):
        raise ValueError("evidence payload must be an object")
    return cast(Mapping[str, Any], _freeze(payload))


def signed_envelope_sha256(envelope: SignedEvidence) -> str:
    return sha256(canonical(envelope.model_dump(mode="json"))).hexdigest()


def parse_signed_evidence(raw: bytes) -> SignedEvidence:
    if type(raw) is not bytes:
        raise TypeError("signed evidence raw input must be bytes")
    value = parse_bounded_json_value(
        raw,
        max_bytes=MAX_SIGNED_EVIDENCE_BYTES,
        max_depth=32,
        max_containers=4096,
        max_structure_tokens=16_384,
    )
    if canonical(value) != raw:
        raise ContractParseError("signed evidence is not canonical JCS")
    return SignedEvidence.model_validate_json(raw, strict=True)
