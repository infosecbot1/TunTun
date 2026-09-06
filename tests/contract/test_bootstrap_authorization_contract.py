from __future__ import annotations

import base64
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from jsonschema import Draft202012Validator  # type: ignore[import-untyped]
from jsonschema.exceptions import (  # type: ignore[import-untyped]
    ValidationError as JsonSchemaValidationError,
)
from pydantic import ValidationError
from tuntun_contracts.base import canonical_bytes, parse_contract_json
from tuntun_contracts.bootstrap_authorization import (
    BootstrapAuthorizationRecord,
    SignedBootstrapAuthorization,
)
from tuntun_contracts.host_approval import (
    DarwinTrustedExecutionClosure,
    DarwinTrustedSystemExecutableDigests,
)

NOW = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)


def _execution_closure() -> DarwinTrustedExecutionClosure:
    return DarwinTrustedExecutionClosure(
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
    )


def _record(**updates: Any) -> BootstrapAuthorizationRecord:
    data: dict[str, Any] = {
        "schema_version": "1.0",
        "purpose": "phase1.household-core.bootstrap.v1",
        "candidate_version": "0.1.0-beta.1",
        "release_tag": "v0.1.0-beta.1",
        "authority_generation": 7,
        "target_id": "target:opaque-01",
        "target_public_key_sha256": "a" * 64,
        "candidate_commit": "1" * 40,
        "candidate_tree": "2" * 40,
        "candidate_manifest_sha256": "b" * 64,
        "source_policy_sha256": "c" * 64,
        "preflight_runtime_manifest_sha256": "d" * 64,
        "preflight_runtime_tar_sha256": "e" * 64,
        "approval_commitment_sha256": "f" * 64,
        "execution_closure": _execution_closure(),
        "one_use_nonce": "nonce:bootstrap-opaque-01",
        "valid_from": NOW - timedelta(minutes=1),
        "valid_until": NOW + timedelta(minutes=10),
    }
    data.update(updates)
    return BootstrapAuthorizationRecord(**data)


def _signed(record: BootstrapAuthorizationRecord) -> SignedBootstrapAuthorization:
    private = Ed25519PrivateKey.generate()
    signature = private.sign(b"tuntun:bootstrap-authorization:v1\0" + canonical_bytes(record))
    return SignedBootstrapAuthorization(
        record=record,
        owner_credential_id="owner:external:v1",
        owner_presence_receipt_sha256="1" * 64,
        signature_b64=base64.b64encode(signature).decode("ascii"),
    )


def _schema() -> dict[str, Any]:
    return cast(
        dict[str, Any],
        json.loads(Path("docs/evidence/bootstrap-authorization.schema.json").read_text()),
    )


def _record_schema(schema: dict[str, Any]) -> dict[str, Any]:
    for value in schema["$defs"].values():
        if isinstance(value, dict) and value.get("title") == "BootstrapAuthorizationRecord":
            return cast(dict[str, Any], value)
    raise AssertionError("BootstrapAuthorizationRecord schema missing")


def test_bootstrap_authorization_is_short_lived_signed_and_schema_valid() -> None:
    signed = _signed(_record())
    schema = _schema()

    assert signed.signing_bytes() == b"tuntun:bootstrap-authorization:v1\0" + canonical_bytes(
        signed.record
    )
    assert schema["additionalProperties"] is False
    assert _record_schema(schema)["additionalProperties"] is False
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(
        signed.model_dump(mode="json")
    )
    assert (
        parse_contract_json(
            SignedBootstrapAuthorization,
            canonical_bytes(signed),
            max_bytes=65_536,
            require_canonical=True,
        )
        == signed
    )


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("purpose", "phase1.household-core.preflight.v1"),
        ("purpose", "diagnostic.host-probe"),
        ("candidate_version", "0.1.0.dev0"),
        ("release_tag", "release-candidate"),
        ("authority_generation", 0),
        ("target_id", "Mac15,7"),
        ("candidate_commit", "not-a-commit"),
        ("candidate_tree", "not-a-tree"),
        ("candidate_manifest_sha256", "not-a-digest"),
        ("one_use_nonce", "nonce:short"),
        ("valid_until", NOW + timedelta(minutes=16)),
        (
            "execution_closure",
            _execution_closure().model_copy(update={"runtime_manifest_sha256": "9" * 64}),
        ),
    ),
)
def test_bootstrap_authorization_rejects_unbound_or_stale_fields(
    field: str,
    value: object,
) -> None:
    with pytest.raises(ValidationError):
        _record(**{field: value})


def test_bootstrap_authorization_schema_requires_every_binding() -> None:
    schema = _schema()
    required = set(_record_schema(schema)["required"])
    assert required == {
        "schema_version",
        "purpose",
        "candidate_version",
        "release_tag",
        "authority_generation",
        "target_id",
        "target_public_key_sha256",
        "candidate_commit",
        "candidate_tree",
        "candidate_manifest_sha256",
        "source_policy_sha256",
        "preflight_runtime_manifest_sha256",
        "preflight_runtime_tar_sha256",
        "approval_commitment_sha256",
        "execution_closure",
        "one_use_nonce",
        "valid_from",
        "valid_until",
    }
    payload = _signed(_record()).model_dump(mode="json")
    payload["record"].pop("source_policy_sha256")
    with pytest.raises(JsonSchemaValidationError):
        Draft202012Validator(
            schema,
            format_checker=Draft202012Validator.FORMAT_CHECKER,
        ).validate(payload)


def test_bootstrap_signature_must_be_canonical_ed25519_length() -> None:
    signed = _signed(_record())
    with pytest.raises(ValidationError):
        signed.model_copy(update={"signature_b64": base64.b64encode(b"x" * 65).decode("ascii")})
