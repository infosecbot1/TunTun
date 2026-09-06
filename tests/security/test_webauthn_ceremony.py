from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import replace

import cbor2
import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.api.auth_dtos import PasskeyAssertionApi, PasskeyRegistrationApi
from tuntun_core.services.auth.webauthn import (
    StoredWebAuthnCredential,
    WebAuthnCeremonyRejected,
    WebAuthnCeremonyVerifier,
    WebAuthnRelyingParty,
)

RP_ID = "localhost"
ORIGIN = "http://localhost:8787"
USER_HANDLE = bytes.fromhex("11" * 32)
REGISTER_CHALLENGE = b"registration challenge bytes 1234"
ASSERT_CHALLENGE = b"assertion challenge bytes 123456"
CREDENTIAL_ID = bytes(range(1, 33))


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _json_bytes(payload: dict[str, object]) -> bytes:
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _client_data(*, ceremony_type: str, challenge: bytes, origin: str) -> bytes:
    return _json_bytes(
        {
            "type": ceremony_type,
            "challenge": _b64url(challenge),
            "origin": origin,
            "crossOrigin": False,
        }
    )


def _cose_p256_public_key(private_key: ec.EllipticCurvePrivateKey) -> bytes:
    numbers = private_key.public_key().public_numbers()
    return cbor2.dumps(
        {
            1: 2,
            3: -7,
            -1: 1,
            -2: numbers.x.to_bytes(32, "big"),
            -3: numbers.y.to_bytes(32, "big"),
        }
    )


def _registration_attestation(
    *,
    private_key: ec.EllipticCurvePrivateKey,
    challenge: bytes = REGISTER_CHALLENGE,
    origin: str = ORIGIN,
    credential_id: bytes = CREDENTIAL_ID,
    flags: int = 0x45,
) -> PasskeyRegistrationApi:
    client_data_json = _client_data(
        ceremony_type="webauthn.create",
        challenge=challenge,
        origin=origin,
    )
    authenticator_data = (
        hashlib.sha256(RP_ID.encode("ascii")).digest()
        + bytes([flags])
        + (0).to_bytes(4, "big")
        + bytes(16)
        + len(credential_id).to_bytes(2, "big")
        + credential_id
        + _cose_p256_public_key(private_key)
    )
    attestation_object = cbor2.dumps(
        {
            "fmt": "none",
            "attStmt": {},
            "authData": authenticator_data,
        }
    )
    return PasskeyRegistrationApi(
        credential_id_b64=_b64(credential_id),
        client_data_json_b64=_b64(client_data_json),
        attestation_object_b64=_b64(attestation_object),
        transports=("internal", "hybrid"),
    )


def _assertion(
    *,
    private_key: ec.EllipticCurvePrivateKey,
    challenge: bytes = ASSERT_CHALLENGE,
    origin: str = ORIGIN,
    credential_id: bytes = CREDENTIAL_ID,
    user_handle: bytes | None = USER_HANDLE,
    sign_count: int = 2,
    flags: int = 0x05,
) -> PasskeyAssertionApi:
    client_data_json = _client_data(
        ceremony_type="webauthn.get",
        challenge=challenge,
        origin=origin,
    )
    authenticator_data = (
        hashlib.sha256(RP_ID.encode("ascii")).digest()
        + bytes([flags])
        + sign_count.to_bytes(4, "big")
    )
    signature = private_key.sign(
        authenticator_data + hashlib.sha256(client_data_json).digest(),
        ec.ECDSA(hashes.SHA256()),
    )
    return PasskeyAssertionApi(
        credential_id_b64=_b64(credential_id),
        client_data_json_b64=_b64(client_data_json),
        authenticator_data_b64=_b64(authenticator_data),
        signature_b64=_b64(signature),
        user_handle_b64=_b64(user_handle) if user_handle is not None else None,
    )


def _verifier() -> WebAuthnCeremonyVerifier:
    return WebAuthnCeremonyVerifier(
        WebAuthnRelyingParty(
            rp_id=RP_ID,
            origin=ORIGIN,
            rp_name="Tuntun Owner Console",
        )
    )


@pytest.mark.parametrize(
    ("rp_id", "origin"),
    (
        ("10.evil.example", "https://10.evil.example:8443"),
        ("console.local", "https://console.local:8443"),
        ("192.168.1.20", "https://192.168.1.20:8443"),
        ("tuntun.home.arpa", "https://tuntun.home.arpa:443"),
        ("other.home.arpa", "https://other.home.arpa:8443"),
        ("wrong-rp", "http://localhost:8787"),
    ),
)
def test_relying_party_rejects_noncanonical_or_uncommissionable_phase1_origins(
    rp_id: str,
    origin: str,
) -> None:
    with pytest.raises(ValueError, match="WebAuthn|webauthn"):
        WebAuthnRelyingParty(rp_id=rp_id, origin=origin, rp_name="Tuntun Owner Console")


def test_relying_party_accepts_exact_phase1_loopback_and_lan_origins() -> None:
    assert (
        WebAuthnRelyingParty(
            rp_id="127.0.0.1",
            origin="http://127.0.0.1:8787",
            rp_name="Tuntun Owner Console",
        ).origin
        == "http://127.0.0.1:8787"
    )
    assert (
        WebAuthnRelyingParty(
            rp_id="localhost",
            origin="http://localhost:8787",
            rp_name="Tuntun Owner Console",
        ).origin
        == "http://localhost:8787"
    )
    assert (
        WebAuthnRelyingParty(
            rp_id="tuntun.home.arpa",
            origin="https://tuntun.home.arpa:8443",
            rp_name="Tuntun Owner Console",
        ).origin
        == "https://tuntun.home.arpa:8443"
    )


def test_registration_options_request_platform_resident_passkeys_without_attestation() -> None:
    options = _verifier().registration_options(
        challenge=REGISTER_CHALLENGE,
        user_handle=USER_HANDLE,
        user_name="owner",
        user_display_name="Owner",
        exclude_credential_ids=(CREDENTIAL_ID,),
    )

    payload = json.loads(options.public_key_options_json)

    assert payload["rp"]["id"] == RP_ID
    assert payload["attestation"] == "none"
    assert payload["challenge"] == _b64url(REGISTER_CHALLENGE)
    assert payload["user"]["id"] == _b64url(USER_HANDLE)
    assert payload["authenticatorSelection"]["residentKey"] == "preferred"
    assert payload["authenticatorSelection"]["userVerification"] == "required"
    assert payload["excludeCredentials"][0]["id"] == _b64url(CREDENTIAL_ID)
    assert payload["excludeCredentials"][0]["transports"] == ["internal", "hybrid"]


def test_registration_and_assertion_verify_real_client_and_authenticator_bytes() -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    registration = _verifier().verify_registration(
        attestation=_registration_attestation(private_key=private_key),
        expected_challenge=REGISTER_CHALLENGE,
        expected_user_handle=USER_HANDLE,
    )
    stored = StoredWebAuthnCredential(
        credential_id=registration.credential_id,
        public_key_cose=registration.public_key_cose,
        current_sign_count=registration.sign_count,
        user_handle=USER_HANDLE,
    )

    assertion = _verifier().verify_assertion(
        assertion=_assertion(private_key=private_key),
        expected_challenge=ASSERT_CHALLENGE,
        credential=stored,
    )

    assert registration.credential_id == CREDENTIAL_ID
    assert registration.sign_count == 0
    assert registration.transports == ("internal", "hybrid")
    assert assertion.credential_id == CREDENTIAL_ID
    assert assertion.new_sign_count == 2
    assert assertion.user_handle == USER_HANDLE


def test_assertion_rejects_mismatched_challenge_origin_user_and_flags() -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    registration = _verifier().verify_registration(
        attestation=_registration_attestation(private_key=private_key),
        expected_challenge=REGISTER_CHALLENGE,
        expected_user_handle=USER_HANDLE,
    )
    stored = StoredWebAuthnCredential(
        credential_id=registration.credential_id,
        public_key_cose=registration.public_key_cose,
        current_sign_count=registration.sign_count,
        user_handle=USER_HANDLE,
    )

    for assertion, code in (
        (_assertion(private_key=private_key, challenge=b"wrong"), "challenge"),
        (_assertion(private_key=private_key, origin="https://evil.example"), "origin"),
        (_assertion(private_key=private_key, user_handle=b"other-user"), "user_handle"),
        (_assertion(private_key=private_key, flags=0x01), "user_verification"),
    ):
        with pytest.raises(WebAuthnCeremonyRejected, match=code):
            _verifier().verify_assertion(
                assertion=assertion,
                expected_challenge=ASSERT_CHALLENGE,
                credential=stored,
            )


def test_assertion_rejects_replayed_or_regressed_sign_counter_but_allows_zero_zero() -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    registration = _verifier().verify_registration(
        attestation=_registration_attestation(private_key=private_key),
        expected_challenge=REGISTER_CHALLENGE,
        expected_user_handle=USER_HANDLE,
    )
    stored = StoredWebAuthnCredential(
        credential_id=registration.credential_id,
        public_key_cose=registration.public_key_cose,
        current_sign_count=5,
        user_handle=USER_HANDLE,
    )

    with pytest.raises(WebAuthnCeremonyRejected, match="sign_counter"):
        _verifier().verify_assertion(
            assertion=_assertion(private_key=private_key, sign_count=5),
            expected_challenge=ASSERT_CHALLENGE,
            credential=stored,
        )

    sync_passkey = replace(stored, current_sign_count=0)
    verified = _verifier().verify_assertion(
        assertion=_assertion(private_key=private_key, sign_count=0),
        expected_challenge=ASSERT_CHALLENGE,
        credential=sync_passkey,
    )

    assert verified.new_sign_count == 0
