from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import Field, StringConstraints, field_validator, model_validator

from tuntun_contracts.base import ContractModel, validate_canonical_base64

SHA256_PATTERN = r"^[0-9a-f]{64}$"
ARTIFACT_HANDLE_PATTERN = r"^[A-Za-z0-9_.-]{8,128}$"
ED25519_KEY_ID_PATTERN = r"^ed25519:[a-z0-9][a-z0-9._-]{0,63}:v[1-9][0-9]{0,8}$"
PUBLIC_KEY_ID_PATTERN = (
    r"^(?:[A-Za-z0-9_.-]{8,128}|ed25519:[a-z0-9][a-z0-9._-]{0,63}:v[1-9][0-9]{0,8})$"
)
CANONICAL_UUID_PATTERN = r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"

Sha256Hex = Annotated[str, Field(pattern=SHA256_PATTERN)]
ArtifactHandle = Annotated[
    str,
    Field(min_length=8, max_length=128, pattern=ARTIFACT_HANDLE_PATTERN),
]
Ed25519KeyId = Annotated[
    str,
    Field(min_length=12, max_length=83, pattern=ED25519_KEY_ID_PATTERN),
]
PublicKeyId = Annotated[
    str,
    Field(min_length=8, max_length=128, pattern=PUBLIC_KEY_ID_PATTERN),
]
ArtifactSafePublicKeyId = ArtifactHandle
MacAddress = Annotated[
    str,
    StringConstraints(strict=True, pattern=r"^(?:[0-9a-f]{2}:){5}[0-9a-f]{2}$"),
]


class ReachyCommissioningRequestV1(ContractModel):
    schema_version: Literal["tuntun.reachy-commissioning-request.v1"]
    commissioning_uuid: Annotated[str, Field(pattern=CANONICAL_UUID_PATTERN)]
    core_ipv4: Annotated[str, Field(min_length=7, max_length=15)]
    core_link_address: MacAddress
    port: Literal[7443]
    boot_identity_sha256: Sha256Hex
    capability_evidence_sha256: Sha256Hex
    dhcp_reservation_receipt_sha256: Sha256Hex

    @field_validator("core_ipv4")
    @classmethod
    def canonical_rfc1918_core_ipv4(cls, value: str) -> str:
        return _canonical_rfc1918_ipv4(value, label="core endpoint")

    @field_validator("core_link_address")
    @classmethod
    def canonical_unicast_link_address(cls, value: str) -> str:
        return _canonical_unicast_mac(value, label="core link address")


class ReachyCoreEndpointV1(ContractModel):
    schema_version: Literal["tuntun.reachy-core-endpoint.v1"]
    commissioning_uuid: Annotated[str, Field(pattern=CANONICAL_UUID_PATTERN)]
    generation: Annotated[int, Field(ge=1)]
    certificate_generation: Annotated[int, Field(ge=1)]
    server_key_generation: Annotated[int, Field(ge=1)]
    trust_digest_generation: Annotated[int, Field(ge=1)]
    client_tls_key_generation: Annotated[int, Field(ge=1)]
    device_signing_key_generation: Annotated[int, Field(ge=1)]
    hmac_key_generation: Annotated[int, Field(ge=1)]
    core_ipv4: Annotated[str, Field(min_length=7, max_length=15)]
    core_link_address: MacAddress
    port: Literal[7443]
    household_ca_sha256: Sha256Hex
    server_leaf_sha256: Sha256Hex
    server_key_id: PublicKeyId
    server_public_key_sha256: Sha256Hex
    server_ip_sans: tuple[str, ...]
    client_certificate_sha256: Sha256Hex
    client_tls_key_id: ArtifactSafePublicKeyId
    client_tls_public_key_sha256: Sha256Hex
    device_signing_key_id: PublicKeyId
    device_signing_public_key_sha256: Sha256Hex
    hmac_key_id: ArtifactSafePublicKeyId
    hmac_key_sha256: Sha256Hex
    hmac_agreement_public_key_sha256: Sha256Hex
    dhcp_reservation_receipt_sha256: Sha256Hex
    boot_identity_sha256: Sha256Hex
    capability_evidence_sha256: Sha256Hex

    @field_validator("core_ipv4")
    @classmethod
    def canonical_rfc1918_core_ipv4(cls, value: str) -> str:
        return _canonical_rfc1918_ipv4(value, label="core endpoint")

    @field_validator("core_link_address")
    @classmethod
    def canonical_unicast_link_address(cls, value: str) -> str:
        return _canonical_unicast_mac(value, label="core link address")

    @field_validator("server_ip_sans")
    @classmethod
    def canonical_numeric_ip_sans(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        for address in value:
            _canonical_rfc1918_ipv4(address, label="server certificate SAN")
        return value

    @model_validator(mode="after")
    def exact_endpoint_binding(self) -> Self:
        if self.server_ip_sans != (self.core_ipv4,):
            raise ValueError("server certificate requires sole exact numeric Mac IP SAN")
        generations = {
            self.generation,
            self.certificate_generation,
            self.server_key_generation,
            self.trust_digest_generation,
            self.client_tls_key_generation,
            self.device_signing_key_generation,
            self.hmac_key_generation,
        }
        if len(generations) != 1:
            raise ValueError("commissioning endpoint contains mixed generations")
        if len(set(_endpoint_key_ids(self))) != 4:
            raise ValueError("commissioning endpoint key identifiers must be unique")
        if self.server_leaf_sha256 == self.client_certificate_sha256:
            raise ValueError("commissioning endpoint certificate digests must be distinct")
        return self


class GeneratedReachyMaterialV1(ContractModel):
    schema_version: Literal["tuntun.reachy-generated-public-material.v1"]
    generation: Annotated[int, Field(ge=1)]
    client_tls_key_id: ArtifactSafePublicKeyId
    client_tls_csr_pem: Annotated[str, Field(min_length=64, max_length=4096)]
    client_tls_public_key_sha256: Sha256Hex
    device_signing_key_id: Ed25519KeyId
    device_signing_public_key_b64: Annotated[str, Field(min_length=44, max_length=44)]
    device_signing_public_key_sha256: Sha256Hex
    hmac_key_id: ArtifactSafePublicKeyId
    hmac_agreement_public_key_b64: Annotated[str, Field(min_length=44, max_length=44)]
    hmac_agreement_public_key_sha256: Sha256Hex
    hmac_key_sha256: Sha256Hex

    @field_validator("device_signing_public_key_b64", "hmac_agreement_public_key_b64")
    @classmethod
    def canonical_public_key_b64(cls, value: str) -> str:
        return validate_canonical_base64(value, expected_bytes=32, label="Reachy public key")

    @field_validator("client_tls_csr_pem")
    @classmethod
    def public_csr_only(cls, value: str) -> str:
        if "PRIVATE" in value.upper() or "SYMMETRIC" in value.upper():
            raise ValueError("Reachy public exchange cannot contain private material")
        if not value.startswith("-----BEGIN CERTIFICATE REQUEST-----\n"):
            raise ValueError("Reachy client TLS CSR must be PEM encoded")
        if not value.endswith("\n-----END CERTIFICATE REQUEST-----\n"):
            raise ValueError("Reachy client TLS CSR must be PEM encoded")
        return value


class CorePublicCommissioningMaterialV1(ContractModel):
    schema_version: Literal["tuntun.core-public-commissioning-material.v1"]
    generation: Annotated[int, Field(ge=1)]
    commissioning_uuid: Annotated[str, Field(pattern=CANONICAL_UUID_PATTERN)]
    core_ipv4: Annotated[str, Field(min_length=7, max_length=15)]
    core_link_address: MacAddress
    port: Literal[7443]
    boot_identity_sha256: Sha256Hex
    capability_evidence_sha256: Sha256Hex
    dhcp_reservation_receipt_sha256: Sha256Hex
    household_ca_sha256: Sha256Hex
    certificate_generation: Annotated[int, Field(ge=1)]
    server_key_generation: Annotated[int, Field(ge=1)]
    trust_digest_generation: Annotated[int, Field(ge=1)]
    server_leaf_sha256: Sha256Hex
    server_key_id: Ed25519KeyId
    server_public_key_sha256: Sha256Hex
    core_hmac_agreement_public_key_b64: Annotated[str, Field(min_length=44, max_length=44)]
    core_hmac_agreement_public_key_sha256: Sha256Hex

    @field_validator("core_ipv4")
    @classmethod
    def canonical_rfc1918_core_ipv4(cls, value: str) -> str:
        return _canonical_rfc1918_ipv4(value, label="core endpoint")

    @field_validator("core_link_address")
    @classmethod
    def canonical_unicast_link_address(cls, value: str) -> str:
        return _canonical_unicast_mac(value, label="core link address")

    @field_validator("core_hmac_agreement_public_key_b64")
    @classmethod
    def canonical_core_public_key_b64(cls, value: str) -> str:
        return validate_canonical_base64(value, expected_bytes=32, label="Core public key")

    @model_validator(mode="after")
    def generations_match(self) -> Self:
        if {
            self.generation,
            self.certificate_generation,
            self.server_key_generation,
            self.trust_digest_generation,
        } != {self.generation}:
            raise ValueError("core commissioning material contains mixed generations")
        return self


class IssuedClientMaterialV1(ContractModel):
    schema_version: Literal["tuntun.issued-client-commissioning-material.v1"]
    generation: Annotated[int, Field(ge=1)]
    client_certificate_pem: Annotated[str, Field(min_length=64, max_length=4096)]
    client_certificate_sha256: Sha256Hex
    hmac_key_sha256: Sha256Hex

    @field_validator("client_certificate_pem")
    @classmethod
    def public_certificate_only(cls, value: str) -> str:
        if "PRIVATE" in value.upper() or "SYMMETRIC" in value.upper():
            raise ValueError("issued certificate cannot contain private material")
        if not value.startswith("-----BEGIN CERTIFICATE-----\n"):
            raise ValueError("issued client certificate must be PEM encoded")
        if not value.endswith("\n-----END CERTIFICATE-----\n"):
            raise ValueError("issued client certificate must be PEM encoded")
        return value


def _canonical_rfc1918_ipv4(value: str, *, label: str) -> str:
    if type(value) is not str:
        raise ValueError(f"{label} must be canonical RFC1918 IPv4")
    pieces = value.split(".")
    if len(pieces) != 4:
        raise ValueError(f"{label} must be canonical RFC1918 IPv4")
    octets: list[int] = []
    for piece in pieces:
        if not piece.isdecimal() or (len(piece) > 1 and piece.startswith("0")):
            raise ValueError(f"{label} must be canonical RFC1918 IPv4")
        number = int(piece)
        if number > 255 or str(number) != piece:
            raise ValueError(f"{label} must be canonical RFC1918 IPv4")
        octets.append(number)
    first, second = octets[0], octets[1]
    if first == 10 or (first == 172 and 16 <= second <= 31) or (first == 192 and second == 168):
        return value
    raise ValueError(f"{label} must be canonical RFC1918 IPv4")


def _canonical_unicast_mac(value: str, *, label: str) -> str:
    if type(value) is not str:
        raise ValueError(f"{label} must be a canonical unicast MAC address")
    pieces = value.split(":")
    if len(pieces) != 6:
        raise ValueError(f"{label} must be a canonical unicast MAC address")
    octets = tuple(int(piece, 16) for piece in pieces)
    if all(octet == 0 for octet in octets) or all(octet == 0xFF for octet in octets):
        raise ValueError(f"{label} must be a canonical unicast MAC address")
    if octets[0] & 0x01:
        raise ValueError(f"{label} must be a canonical unicast MAC address")
    return value


def _endpoint_key_ids(endpoint: ReachyCoreEndpointV1) -> tuple[str, str, str, str]:
    return (
        endpoint.server_key_id,
        endpoint.client_tls_key_id,
        endpoint.device_signing_key_id,
        endpoint.hmac_key_id,
    )
