from __future__ import annotations

import base64
import binascii
import hashlib
import json
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlparse

import cbor2
from tuntun_core.api.auth_dtos import PasskeyAssertionApi, PasskeyRegistrationApi
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers.cose import COSEAlgorithmIdentifier
from webauthn.helpers.exceptions import WebAuthnException
from webauthn.helpers.structs import (
    AttestationConveyancePreference,
    AuthenticatorSelectionCriteria,
    AuthenticatorTransport,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

_MAX_CHALLENGE_BYTES = 128
_MIN_CHALLENGE_BYTES = 16
_MAX_CREDENTIAL_ID_BYTES = 1_024
_MAX_USER_HANDLE_BYTES = 64
_ASSERTION_AUTH_DATA_BYTES = 37
_FLAG_USER_PRESENT = 0x01
_FLAG_USER_VERIFIED = 0x04
_FLAG_ATTESTED_CREDENTIAL_DATA = 0x40


class WebAuthnCeremonyRejected(PermissionError):
    """A WebAuthn ceremony failed a production policy or cryptographic check."""


@dataclass(frozen=True, slots=True)
class WebAuthnRelyingParty:
    rp_id: str
    origin: str
    rp_name: str

    def __post_init__(self) -> None:
        _require_visible_text(self.rp_id, "rp_id", maximum=253)
        _require_visible_text(self.rp_name, "rp_name", maximum=128)
        parsed = urlparse(self.origin)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("webauthn origin must be an absolute http(s) origin")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("webauthn origin must not carry credentials")
        host = parsed.hostname
        if host is None:
            raise ValueError("webauthn origin host is required")
        if parsed.query or parsed.fragment or parsed.path not in {"", "/"}:
            raise ValueError("webauthn origin must not carry path, query, or fragment")
        if parsed.scheme == "http" and host not in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError("plain-http WebAuthn origins are restricted to loopback")
        if parsed.scheme == "https" and (
            host.endswith(".local") or host.endswith(".home.arpa") or _is_private_host(host)
        ):
            return
        if parsed.scheme == "http":
            return
        raise ValueError("WebAuthn LAN origins must be commissioned HTTPS private origins")


@dataclass(frozen=True, slots=True)
class WebAuthnOptions:
    public_key_options_json: str
    challenge: bytes

    def __post_init__(self) -> None:
        _require_visible_text(
            self.public_key_options_json,
            "public_key_options_json",
            maximum=16_384,
        )
        _require_challenge(self.challenge)


@dataclass(frozen=True, slots=True)
class StoredWebAuthnCredential:
    credential_id: bytes
    public_key_cose: bytes
    current_sign_count: int
    user_handle: bytes | None

    def __post_init__(self) -> None:
        _require_bytes(
            self.credential_id,
            "credential_id",
            minimum=1,
            maximum=_MAX_CREDENTIAL_ID_BYTES,
        )
        _require_bytes(self.public_key_cose, "public_key_cose", minimum=16, maximum=8192)
        if type(self.current_sign_count) is not int or self.current_sign_count < 0:
            raise ValueError("current_sign_count must be a non-negative integer")
        if self.user_handle is not None:
            _require_bytes(
                self.user_handle,
                "user_handle",
                minimum=1,
                maximum=_MAX_USER_HANDLE_BYTES,
            )


@dataclass(frozen=True, slots=True)
class VerifiedWebAuthnRegistration:
    credential_id: bytes
    public_key_cose: bytes
    sign_count: int
    aaguid: str
    attestation_format: str
    device_type: str
    backed_up: bool
    user_verified: bool
    transports: tuple[Literal["ble", "hybrid", "internal", "nfc", "usb"], ...]


@dataclass(frozen=True, slots=True)
class VerifiedWebAuthnAssertion:
    credential_id: bytes
    new_sign_count: int
    user_handle: bytes | None
    device_type: str
    backed_up: bool
    user_verified: bool


class WebAuthnCeremonyVerifier:
    """Thin policy wrapper around Duo Labs py_webauthn."""

    def __init__(self, relying_party: WebAuthnRelyingParty) -> None:
        if type(relying_party) is not WebAuthnRelyingParty:
            raise TypeError("relying_party must be WebAuthnRelyingParty")
        self._rp = relying_party

    def registration_options(
        self,
        *,
        challenge: bytes,
        user_handle: bytes,
        user_name: str,
        user_display_name: str,
        exclude_credential_ids: tuple[bytes, ...] = (),
    ) -> WebAuthnOptions:
        _require_challenge(challenge)
        _require_bytes(user_handle, "user_handle", minimum=1, maximum=_MAX_USER_HANDLE_BYTES)
        _require_visible_text(user_name, "user_name", maximum=128)
        _require_visible_text(user_display_name, "user_display_name", maximum=128)
        descriptors = [
            PublicKeyCredentialDescriptor(
                id=credential_id,
                transports=[AuthenticatorTransport.INTERNAL, AuthenticatorTransport.HYBRID],
            )
            for credential_id in exclude_credential_ids
        ]
        options = generate_registration_options(
            rp_id=self._rp.rp_id,
            rp_name=self._rp.rp_name,
            user_id=user_handle,
            user_name=user_name,
            user_display_name=user_display_name,
            challenge=challenge,
            timeout=120_000,
            attestation=AttestationConveyancePreference.NONE,
            authenticator_selection=AuthenticatorSelectionCriteria(
                resident_key=ResidentKeyRequirement.PREFERRED,
                require_resident_key=False,
                user_verification=UserVerificationRequirement.REQUIRED,
            ),
            exclude_credentials=descriptors,
            supported_pub_key_algs=[COSEAlgorithmIdentifier.ECDSA_SHA_256],
        )
        return WebAuthnOptions(
            public_key_options_json=options_to_json(options),
            challenge=challenge,
        )

    def authentication_options(
        self,
        *,
        challenge: bytes,
        allow_credential_ids: tuple[bytes, ...] = (),
    ) -> WebAuthnOptions:
        _require_challenge(challenge)
        descriptors = [
            PublicKeyCredentialDescriptor(
                id=credential_id,
                transports=[AuthenticatorTransport.INTERNAL, AuthenticatorTransport.HYBRID],
            )
            for credential_id in allow_credential_ids
        ]
        options = generate_authentication_options(
            rp_id=self._rp.rp_id,
            challenge=challenge,
            timeout=120_000,
            allow_credentials=descriptors or None,
            user_verification=UserVerificationRequirement.REQUIRED,
        )
        return WebAuthnOptions(
            public_key_options_json=options_to_json(options),
            challenge=challenge,
        )

    def verify_registration(
        self,
        *,
        attestation: PasskeyRegistrationApi,
        expected_challenge: bytes,
        expected_user_handle: bytes,
    ) -> VerifiedWebAuthnRegistration:
        _require_challenge(expected_challenge)
        _require_bytes(expected_user_handle, "expected_user_handle", minimum=1, maximum=64)
        if type(attestation) is not PasskeyRegistrationApi:
            raise TypeError("attestation must be PasskeyRegistrationApi")
        credential_id = _decode_b64(attestation.credential_id_b64, "credential_id")
        client_data_json = _decode_b64(attestation.client_data_json_b64, "client_data_json")
        attestation_object = _decode_b64(attestation.attestation_object_b64, "attestation_object")
        _require_bytes(credential_id, "credential_id", minimum=1, maximum=_MAX_CREDENTIAL_ID_BYTES)
        _verify_client_data(
            client_data_json,
            ceremony_type="webauthn.create",
            expected_challenge=expected_challenge,
            expected_origin=self._rp.origin,
        )
        authenticator_data = _authenticator_data_from_attestation(attestation_object)
        _verify_authenticator_data_header(
            authenticator_data,
            expected_rp_id=self._rp.rp_id,
            require_user_verification=True,
        )
        if authenticator_data[32] & _FLAG_ATTESTED_CREDENTIAL_DATA == 0:
            raise WebAuthnCeremonyRejected("attested_credential_data_required")
        try:
            verified = verify_registration_response(
                credential=_registration_response_json(
                    credential_id=credential_id,
                    client_data_json=client_data_json,
                    attestation_object=attestation_object,
                ),
                expected_challenge=expected_challenge,
                expected_origin=self._rp.origin,
                expected_rp_id=self._rp.rp_id,
                require_user_presence=True,
                require_user_verification=True,
                supported_pub_key_algs=[COSEAlgorithmIdentifier.ECDSA_SHA_256],
            )
        except WebAuthnException as error:
            raise WebAuthnCeremonyRejected(_error_code(str(error))) from error
        if verified.credential_id != credential_id:
            raise WebAuthnCeremonyRejected("credential_id")
        if not verified.user_verified:
            raise WebAuthnCeremonyRejected("user_verification")
        return VerifiedWebAuthnRegistration(
            credential_id=verified.credential_id,
            public_key_cose=verified.credential_public_key,
            sign_count=verified.sign_count,
            aaguid=verified.aaguid,
            attestation_format=_enum_value(verified.fmt),
            device_type=_enum_value(verified.credential_device_type),
            backed_up=verified.credential_backed_up,
            user_verified=verified.user_verified,
            transports=attestation.transports,
        )

    def verify_assertion(
        self,
        *,
        assertion: PasskeyAssertionApi,
        expected_challenge: bytes,
        credential: StoredWebAuthnCredential,
    ) -> VerifiedWebAuthnAssertion:
        _require_challenge(expected_challenge)
        if type(assertion) is not PasskeyAssertionApi:
            raise TypeError("assertion must be PasskeyAssertionApi")
        if type(credential) is not StoredWebAuthnCredential:
            raise TypeError("credential must be StoredWebAuthnCredential")
        credential_id = _decode_b64(assertion.credential_id_b64, "credential_id")
        client_data_json = _decode_b64(assertion.client_data_json_b64, "client_data_json")
        authenticator_data = _decode_b64(assertion.authenticator_data_b64, "authenticator_data")
        signature = _decode_b64(assertion.signature_b64, "signature")
        if credential_id != credential.credential_id:
            raise WebAuthnCeremonyRejected("credential_id")
        _verify_client_data(
            client_data_json,
            ceremony_type="webauthn.get",
            expected_challenge=expected_challenge,
            expected_origin=self._rp.origin,
        )
        _verify_authenticator_data_header(
            authenticator_data,
            expected_rp_id=self._rp.rp_id,
            require_user_verification=True,
        )
        user_handle = (
            _decode_b64(assertion.user_handle_b64, "user_handle")
            if assertion.user_handle_b64
            else None
        )
        if credential.user_handle is not None and user_handle != credential.user_handle:
            raise WebAuthnCeremonyRejected("user_handle")
        new_sign_count = int.from_bytes(authenticator_data[33:37], "big")
        _require_acceptable_sign_counter(credential.current_sign_count, new_sign_count)
        try:
            verified = verify_authentication_response(
                credential=_authentication_response_json(
                    credential_id=credential_id,
                    client_data_json=client_data_json,
                    authenticator_data=authenticator_data,
                    signature=signature,
                    user_handle=user_handle,
                ),
                expected_challenge=expected_challenge,
                expected_origin=self._rp.origin,
                expected_rp_id=self._rp.rp_id,
                credential_public_key=credential.public_key_cose,
                credential_current_sign_count=credential.current_sign_count,
                require_user_verification=True,
            )
        except WebAuthnException as error:
            raise WebAuthnCeremonyRejected(_error_code(str(error))) from error
        if verified.credential_id != credential_id:
            raise WebAuthnCeremonyRejected("credential_id")
        if not verified.user_verified:
            raise WebAuthnCeremonyRejected("user_verification")
        return VerifiedWebAuthnAssertion(
            credential_id=verified.credential_id,
            new_sign_count=verified.new_sign_count,
            user_handle=user_handle,
            device_type=_enum_value(verified.credential_device_type),
            backed_up=verified.credential_backed_up,
            user_verified=verified.user_verified,
        )


def _registration_response_json(
    *,
    credential_id: bytes,
    client_data_json: bytes,
    attestation_object: bytes,
) -> str:
    return json.dumps(
        {
            "id": _b64url(credential_id),
            "rawId": _b64url(credential_id),
            "type": "public-key",
            "response": {
                "clientDataJSON": _b64url(client_data_json),
                "attestationObject": _b64url(attestation_object),
            },
            "clientExtensionResults": {},
        },
        separators=(",", ":"),
    )


def _authentication_response_json(
    *,
    credential_id: bytes,
    client_data_json: bytes,
    authenticator_data: bytes,
    signature: bytes,
    user_handle: bytes | None,
) -> str:
    response: dict[str, str] = {
        "clientDataJSON": _b64url(client_data_json),
        "authenticatorData": _b64url(authenticator_data),
        "signature": _b64url(signature),
    }
    if user_handle is not None:
        response["userHandle"] = _b64url(user_handle)
    return json.dumps(
        {
            "id": _b64url(credential_id),
            "rawId": _b64url(credential_id),
            "type": "public-key",
            "response": response,
            "clientExtensionResults": {},
        },
        separators=(",", ":"),
    )


def _decode_b64(value: str | None, label: str) -> bytes:
    if value is None:
        raise WebAuthnCeremonyRejected(label)
    try:
        decoded = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as error:
        raise WebAuthnCeremonyRejected(label) from error
    if base64.b64encode(decoded).decode("ascii") != value:
        raise WebAuthnCeremonyRejected(label)
    return decoded


def _verify_client_data(
    client_data_json: bytes,
    *,
    ceremony_type: Literal["webauthn.create", "webauthn.get"],
    expected_challenge: bytes,
    expected_origin: str,
) -> None:
    try:
        payload = json.loads(client_data_json.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise WebAuthnCeremonyRejected("client_data_json") from error
    if type(payload) is not dict:
        raise WebAuthnCeremonyRejected("client_data_json")
    if payload.get("type") != ceremony_type:
        raise WebAuthnCeremonyRejected("type")
    if payload.get("origin") != expected_origin:
        raise WebAuthnCeremonyRejected("origin")
    if payload.get("challenge") != _b64url(expected_challenge):
        raise WebAuthnCeremonyRejected("challenge")


def _authenticator_data_from_attestation(attestation_object: bytes) -> bytes:
    try:
        payload = cbor2.loads(attestation_object)
    except (ValueError, cbor2.CBORDecodeError) as error:
        raise WebAuthnCeremonyRejected("attestation_object") from error
    if type(payload) is not dict:
        raise WebAuthnCeremonyRejected("attestation_object")
    auth_data = payload.get("authData")
    if type(auth_data) is not bytes:
        raise WebAuthnCeremonyRejected("authenticator_data")
    return auth_data


def _verify_authenticator_data_header(
    authenticator_data: bytes,
    *,
    expected_rp_id: str,
    require_user_verification: bool,
) -> None:
    _require_bytes(
        authenticator_data,
        "authenticator_data",
        minimum=_ASSERTION_AUTH_DATA_BYTES,
        maximum=8192,
    )
    rp_hash = authenticator_data[:32]
    if rp_hash != hashlib.sha256(expected_rp_id.encode("ascii")).digest():
        raise WebAuthnCeremonyRejected("rp_id_hash")
    flags = authenticator_data[32]
    if flags & _FLAG_USER_PRESENT == 0:
        raise WebAuthnCeremonyRejected("user_presence")
    if require_user_verification and flags & _FLAG_USER_VERIFIED == 0:
        raise WebAuthnCeremonyRejected("user_verification")


def _require_acceptable_sign_counter(current: int, incoming: int) -> None:
    if current == 0 and incoming == 0:
        return
    if incoming <= current:
        raise WebAuthnCeremonyRejected("sign_counter")


def _error_code(message: str) -> str:
    lowered = message.lower()
    if "challenge" in lowered:
        return "challenge"
    if "origin" in lowered:
        return "origin"
    if "rp id" in lowered or "rp_id" in lowered or "rpidhash" in lowered:
        return "rp_id_hash"
    if "user verification" in lowered or "uv" in lowered:
        return "user_verification"
    if "sign count" in lowered or "counter" in lowered:
        return "sign_counter"
    if "signature" in lowered:
        return "signature"
    return "webauthn"


def _enum_value(value: object) -> str:
    raw = getattr(value, "value", value)
    if type(raw) is not str:
        raise WebAuthnCeremonyRejected("webauthn")
    return raw


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _require_challenge(value: bytes) -> None:
    _require_bytes(value, "challenge", minimum=_MIN_CHALLENGE_BYTES, maximum=_MAX_CHALLENGE_BYTES)


def _require_bytes(value: bytes, label: str, *, minimum: int, maximum: int) -> None:
    if type(value) is not bytes:
        raise TypeError(f"{label} must be exact bytes")
    if not minimum <= len(value) <= maximum:
        raise ValueError(f"{label} must be between {minimum} and {maximum} bytes")


def _require_visible_text(value: str, label: str, *, maximum: int) -> None:
    if type(value) is not str or not value:
        raise TypeError(f"{label} must be non-empty text")
    encoded = value.encode("utf-8")
    if len(encoded) > maximum or any(ord(character) < 32 for character in value):
        raise ValueError(f"{label} must be bounded visible text")


def _is_private_host(host: str) -> bool:
    return (
        host.startswith("10.")
        or host.startswith("192.168.")
        or any(host.startswith(f"172.{second}.") for second in range(16, 32))
        or host == "::1"
    )


__all__ = (
    "StoredWebAuthnCredential",
    "VerifiedWebAuthnAssertion",
    "VerifiedWebAuthnRegistration",
    "WebAuthnCeremonyRejected",
    "WebAuthnCeremonyVerifier",
    "WebAuthnOptions",
    "WebAuthnRelyingParty",
)
