from __future__ import annotations

import base64
import binascii
from typing import Annotated, Final, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, Field, field_validator, model_validator
from tuntun_core.api.dtos import BoundMutationRequest as _BoundMutationRequest
from tuntun_core.api.dtos import OwnerApiModel

type OwnerCredentialCapability = Literal["owner_admin", "adult_self_consent", "profile_persona"]
type OwnerSessionAccessMode = Literal["loopback", "lan_https"]
type PasskeyTransport = Literal["ble", "hybrid", "internal", "nfc", "usb"]

type AuthenticatorDataB64 = Annotated[str, Field(min_length=1, max_length=4_096)]
type AttestationObjectB64 = Annotated[str, Field(min_length=1, max_length=16_384)]
type ClientDataJsonB64 = Annotated[str, Field(min_length=1, max_length=8_192)]
type CredentialIdB64 = Annotated[str, Field(min_length=1, max_length=2_048)]
type CredentialPin = Annotated[str, Field(min_length=1, max_length=128)]
type LoopbackProofKeyB64 = Annotated[str, Field(min_length=32, max_length=2_048)]
type OneTimeRecoveryCode = Annotated[str, Field(min_length=8, max_length=128)]
type OpaqueCsrfToken = Annotated[str, Field(min_length=43, max_length=128)]
type OpaqueLoopbackToken = Annotated[str, Field(min_length=43, max_length=512)]
type OpaqueProofNonce = Annotated[str, Field(min_length=43, max_length=512)]
type PasskeyOptionsJsonB64 = Annotated[str, Field(min_length=1, max_length=16_384)]
type SignatureB64 = Annotated[str, Field(min_length=1, max_length=4_096)]
type UserHandleB64 = Annotated[str, Field(min_length=1, max_length=2_048)]


def _validate_canonical_base64(value: str, *, label: str) -> str:
    try:
        decoded = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as error:
        raise ValueError(f"{label} must be canonical base64") from error
    if base64.b64encode(decoded).decode("ascii") != value:
        raise ValueError(f"{label} must be canonical base64")
    return value


def _validate_credential_pin(value: str) -> str:
    encoded = value.encode("utf-8")
    if value != value.strip() or not 8 <= len(encoded) <= 128:
        raise ValueError("local auth secret must be bounded canonical text")
    return value


class AuthCredentialRouteModel(OwnerApiModel):
    """Base class for auth and credential route DTOs."""


class AuthCredentialDomainMutationRequest(_BoundMutationRequest):
    """Credential mutation DTOs retain the required-nullable grant firewall."""


class PasskeyAssertionApi(AuthCredentialRouteModel):
    credential_id_b64: CredentialIdB64
    client_data_json_b64: ClientDataJsonB64
    authenticator_data_b64: AuthenticatorDataB64
    signature_b64: SignatureB64
    user_handle_b64: UserHandleB64 | None = None

    @field_validator(
        "credential_id_b64",
        "client_data_json_b64",
        "authenticator_data_b64",
        "signature_b64",
        "user_handle_b64",
    )
    @classmethod
    def canonical_assertion_b64(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_canonical_base64(value, label="passkey assertion")


class PasskeyRegistrationApi(AuthCredentialRouteModel):
    credential_id_b64: CredentialIdB64
    client_data_json_b64: ClientDataJsonB64
    attestation_object_b64: AttestationObjectB64
    transports: Annotated[tuple[PasskeyTransport, ...], Field(max_length=5)] = ()

    @field_validator("credential_id_b64", "client_data_json_b64", "attestation_object_b64")
    @classmethod
    def canonical_registration_b64(cls, value: str) -> str:
        return _validate_canonical_base64(value, label="passkey registration")


class PasskeyOptionsRequest(AuthCredentialRouteModel):
    pass


class PasskeyOptionsView(AuthCredentialRouteModel):
    public_key_options_json_b64: PasskeyOptionsJsonB64
    expires_at: AwareDatetime

    @field_validator("public_key_options_json_b64")
    @classmethod
    def canonical_options_b64(cls, value: str) -> str:
        return _validate_canonical_base64(value, label="passkey options")


class PasskeyAssertionRequest(AuthCredentialRouteModel):
    assertion: PasskeyAssertionApi
    proof_public_key_p256_jwk_b64: LoopbackProofKeyB64

    @field_validator("proof_public_key_p256_jwk_b64")
    @classmethod
    def canonical_proof_key_b64(cls, value: str) -> str:
        return _validate_canonical_base64(value, label="loopback proof key")


class LoopbackOrLanSessionView(AuthCredentialRouteModel):
    access_mode: OwnerSessionAccessMode
    loopback_token: OpaqueLoopbackToken | None
    proof_nonce: OpaqueProofNonce | None
    csrf_token: OpaqueCsrfToken | None
    idle_expires_at: AwareDatetime
    absolute_expires_at: AwareDatetime

    @model_validator(mode="after")
    def exact_transport_shape(self) -> Self:
        if self.absolute_expires_at < self.idle_expires_at:
            raise ValueError("session idle expiry must not exceed absolute expiry")
        if self.access_mode == "loopback":
            if (
                self.loopback_token is None
                or self.proof_nonce is None
                or self.csrf_token is not None
            ):
                raise ValueError("loopback session view shape")
            return self
        if (
            self.loopback_token is not None
            or self.proof_nonce is not None
            or self.csrf_token is None
        ):
            raise ValueError("lan session view shape")
        return self


class BoundActionRequest(AuthCredentialRouteModel):
    prepared_mutation_id: UUID
    idempotency_key: UUID


class PreparedMutationConfirmationRequest(BoundActionRequest):
    response: Literal["confirm"]


class PinChallengeRequest(BoundActionRequest):
    pin: CredentialPin

    @field_validator("pin")
    @classmethod
    def pin_matches_domain_secret_shape(cls, value: str) -> str:
        return _validate_credential_pin(value)


class BoundPasskeyAssertionRequest(BoundActionRequest):
    assertion: PasskeyAssertionApi


class PasskeyRegistrationOptionsRequest(AuthCredentialDomainMutationRequest):
    capability: OwnerCredentialCapability
    ceremony_id: UUID


class PasskeyRegistrationRequest(AuthCredentialDomainMutationRequest):
    attestation: PasskeyRegistrationApi


class PasskeyView(AuthCredentialRouteModel):
    credential_id: UUID
    capability: OwnerCredentialCapability
    factor: Literal["passkey"]
    created_at: AwareDatetime
    last_used_at: AwareDatetime | None


class PasskeyListView(AuthCredentialRouteModel):
    passkeys: Annotated[tuple[PasskeyView, ...], Field(max_length=32)]


class PinSetRequest(AuthCredentialDomainMutationRequest):
    pin: CredentialPin

    @field_validator("pin")
    @classmethod
    def pin_matches_domain_secret_shape(cls, value: str) -> str:
        return _validate_credential_pin(value)


class CredentialStatusView(AuthCredentialRouteModel):
    pin_configured: bool
    passkey_count: Annotated[int, Field(ge=0, le=32)]
    recovery_codes_remaining: Annotated[int, Field(ge=0, le=32)]


class OneTimeRecoveryCodesView(AuthCredentialRouteModel):
    recovery_codes: Annotated[tuple[OneTimeRecoveryCode, ...], Field(min_length=1, max_length=32)]


AUTH_CREDENTIAL_DOMAIN_MUTATION_REQUEST_MODELS: Final[
    tuple[type[AuthCredentialDomainMutationRequest], ...]
] = (
    PasskeyRegistrationOptionsRequest,
    PasskeyRegistrationRequest,
    PinSetRequest,
)

AUTH_CREDENTIAL_ROUTE_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    PasskeyOptionsRequest,
    PasskeyOptionsView,
    PasskeyAssertionRequest,
    LoopbackOrLanSessionView,
    PreparedMutationConfirmationRequest,
    PinChallengeRequest,
    BoundActionRequest,
    BoundPasskeyAssertionRequest,
    PasskeyListView,
    PasskeyRegistrationOptionsRequest,
    PasskeyRegistrationRequest,
    PasskeyView,
    PinSetRequest,
    CredentialStatusView,
    OneTimeRecoveryCodesView,
)

__all__ = (
    "AUTH_CREDENTIAL_DOMAIN_MUTATION_REQUEST_MODELS",
    "AUTH_CREDENTIAL_ROUTE_MODELS",
    "AuthenticatorDataB64",
    "AttestationObjectB64",
    "AuthCredentialDomainMutationRequest",
    "AuthCredentialRouteModel",
    "BoundActionRequest",
    "BoundPasskeyAssertionRequest",
    "ClientDataJsonB64",
    "CredentialIdB64",
    "CredentialPin",
    "CredentialStatusView",
    "LoopbackOrLanSessionView",
    "LoopbackProofKeyB64",
    "OneTimeRecoveryCode",
    "OneTimeRecoveryCodesView",
    "OpaqueCsrfToken",
    "OpaqueLoopbackToken",
    "OpaqueProofNonce",
    "OwnerCredentialCapability",
    "OwnerSessionAccessMode",
    "PasskeyAssertionApi",
    "PasskeyAssertionRequest",
    "PasskeyOptionsJsonB64",
    "PasskeyOptionsRequest",
    "PasskeyOptionsView",
    "PasskeyRegistrationApi",
    "PasskeyRegistrationOptionsRequest",
    "PasskeyRegistrationRequest",
    "PasskeyTransport",
    "PasskeyView",
    "PinChallengeRequest",
    "PinSetRequest",
    "PreparedMutationConfirmationRequest",
    "SignatureB64",
    "UserHandleB64",
)
