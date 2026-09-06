from __future__ import annotations

import base64
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from jsonschema import Draft202012Validator  # type: ignore[import-untyped]
from pydantic import ValidationError
from tuntun_contracts.base import canonical_bytes, parse_contract_json
from tuntun_contracts.host_approval import (
    DarwinTrustedExecutionClosure,
    DarwinTrustedSystemExecutableDigests,
    LinuxTrustedExecutionClosure,
    LinuxTrustedSystemExecutableDigests,
    SignedTrustedHostAuthorityRecord,
    TrustedHostAuthorityRecord,
)

NOW = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
DIGEST = "a" * 64
DARWIN_COMMANDS = (
    "uname",
    "id",
    "fdesetup",
    "security",
    "route",
    "ipconfig",
    "stat",
    "plutil",
    "lsof",
)
LINUX_COMMANDS = ("uname", "id", "stat")


def _darwin_closure() -> DarwinTrustedExecutionClosure:
    return DarwinTrustedExecutionClosure(
        platform_id="darwin-arm64",
        system_executable_sha256=DarwinTrustedSystemExecutableDigests(
            **{name: DIGEST for name in DARWIN_COMMANDS}
        ),
        python_sha256="b" * 64,
        runtime_manifest_sha256="c" * 64,
        preflight_runtime_tar_sha256="d" * 64,
        native_spawn_bridge_sha256="e" * 64,
    )


def _record(**updates: Any) -> TrustedHostAuthorityRecord:
    data: dict[str, Any] = {
        "schema_version": "1.0",
        "purpose": "phase1.household-core.preflight.v1",
        "authority_generation": 7,
        "target_id": "target:opaque-01",
        "approval_commitment_sha256": "f" * 64,
        "target_public_key_sha256": "1" * 64,
        "valid_from": NOW - timedelta(minutes=1),
        "valid_until": NOW + timedelta(days=30),
        "source_policy_sha256": "2" * 64,
        "execution_closure": _darwin_closure(),
    }
    data.update(updates)
    return TrustedHostAuthorityRecord(**data)


def _signed(record: TrustedHostAuthorityRecord) -> SignedTrustedHostAuthorityRecord:
    private = Ed25519PrivateKey.generate()
    signature = private.sign(b"tuntun:trusted-host-authority:v1\0" + canonical_bytes(record))
    return SignedTrustedHostAuthorityRecord(
        record=record,
        owner_key_id="owner:authority:v7",
        signature_b64=base64.b64encode(signature).decode("ascii"),
    )


def _schema() -> dict[str, Any]:
    return cast(
        dict[str, Any],
        json.loads(Path("docs/evidence/trusted-host-approval.schema.json").read_text()),
    )


def _all_object_schemas(schema: object) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    if isinstance(schema, dict):
        if schema.get("type") == "object":
            found.append(schema)
        for value in schema.values():
            found.extend(_all_object_schemas(value))
    elif isinstance(schema, list):
        for value in schema:
            found.extend(_all_object_schemas(value))
    return found


def _def_by_title(schema: dict[str, Any], title: str) -> dict[str, Any]:
    for value in schema["$defs"].values():
        if isinstance(value, dict) and value.get("title") == title:
            return cast(dict[str, Any], value)
    raise AssertionError(f"{title} schema missing")


def test_signed_host_approval_is_closed_signed_and_schema_valid() -> None:
    signed = _signed(_record())
    schema = _schema()

    assert signed.signing_bytes() == b"tuntun:trusted-host-authority:v1\0" + canonical_bytes(
        signed.record
    )
    assert {item.get("additionalProperties") for item in _all_object_schemas(schema)} == {False}
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(
        signed.model_dump(mode="json")
    )
    assert (
        parse_contract_json(
            SignedTrustedHostAuthorityRecord,
            canonical_bytes(signed),
            max_bytes=65_536,
            require_canonical=True,
        )
        == signed
    )


def test_trusted_host_schema_publishes_exact_platform_command_sets() -> None:
    schema = _schema()
    darwin_system = _def_by_title(schema, "DarwinTrustedSystemExecutableDigests")
    linux_system = _def_by_title(schema, "LinuxTrustedSystemExecutableDigests")
    darwin_closure = _def_by_title(schema, "DarwinTrustedExecutionClosure")
    linux_closure = _def_by_title(schema, "LinuxTrustedExecutionClosure")
    assert darwin_system["required"] == list(DARWIN_COMMANDS)
    assert linux_system["required"] == list(LINUX_COMMANDS)
    assert darwin_closure["properties"]["platform_id"]["enum"] == [
        "darwin-arm64",
        "darwin-x86_64",
    ]
    assert linux_closure["properties"]["platform_id"]["const"] == "linux-x86_64"


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("purpose", "diagnostic.host-probe"),
        ("authority_generation", 0),
        ("target_id", "Mac15,7"),
        ("target_public_key_sha256", "not-a-digest"),
        ("valid_until", NOW + timedelta(days=91)),
    ),
)
def test_trusted_host_record_rejects_non_authoritative_or_stale_fields(
    field: str,
    value: object,
) -> None:
    with pytest.raises(ValidationError):
        _record(**{field: value})


def test_trusted_host_record_rejects_cross_platform_command_sets() -> None:
    with pytest.raises(ValidationError):
        DarwinTrustedExecutionClosure(
            platform_id="darwin-arm64",
            system_executable_sha256=DarwinTrustedSystemExecutableDigests(
                **{name: DIGEST for name in LINUX_COMMANDS}
            ),
            python_sha256=DIGEST,
            runtime_manifest_sha256=DIGEST,
            preflight_runtime_tar_sha256=DIGEST,
            native_spawn_bridge_sha256=DIGEST,
        )
    with pytest.raises(ValidationError):
        LinuxTrustedExecutionClosure(
            platform_id="linux-x86_64",
            system_executable_sha256=LinuxTrustedSystemExecutableDigests(
                **{name: DIGEST for name in DARWIN_COMMANDS}
            ),
            python_sha256=DIGEST,
            runtime_manifest_sha256=DIGEST,
            preflight_runtime_tar_sha256=DIGEST,
            native_spawn_bridge_sha256=DIGEST,
        )


def test_signature_must_be_canonical_ed25519_length() -> None:
    signed = _signed(_record())
    with pytest.raises(ValidationError):
        signed.model_copy(update={"signature_b64": base64.b64encode(b"x" * 63).decode("ascii")})
