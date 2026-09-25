# Shared Commissioning Public Contracts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Root retains sole runtime ownership; workers edit or review source only unless root explicitly transfers that ownership.

**Goal:** Move the five existing public commissioning models into contracts while preserving their exact schemas, accepted values, errors, and runtime identity through the existing Edge import path.

**Architecture:** Copy the existing public models and their common aliases and three pure helpers into `tuntun_contracts.reachy_commissioning`. Edge imports and explicitly reexports those same objects, retaining all private material, proof, assurance, state, artifact, protocol, and lifecycle implementation. A new contract test module freezes the pre-edit schemas and semantics and proves the real Edge consumers use the shared classes.

**Tech Stack:** Existing `.venv`, Python, Pydantic v2, pytest, Ruff, strict mypy. Contracts remain Python `>=3.11,<3.13`; the existing workspace runtime is Python 3.12.

## Global Constraints

- Adopted specification: `docs/superpowers/specs/2026-09-23-shared-commissioning-public-contracts-design.md`.
- "Do not widen accepted values, change error strings, add fields, change schema versions, or normalize inputs differently."
- "The `KeyId` compatibility alias may remain Edge-local."
- "No dependency, lock, installed state, Git state, existing broad regression or other production file may change."
- "Root remains the sole Python/test/static runtime owner until an explicit transfer."
- "Use only the existing `.venv`, synthetic fixture keys and temporary test paths."
- "No installation, dependency resolution, external network, actual SSH/listener, Reachy/VPN, provider, native capture, installed credentials or Git writes."
- "Record before/final source identity and terminal command results."
- "Do not infer whole Phase 1, complete commissioning, or home-play readiness from this change."
- Change exactly the three implementation paths listed below. This plan is the only planning artifact authored by the plan worker. Do not edit package exports, registration, dependencies, existing tests, builders, local-console gates, or unrelated files.
- Preserve current validation rather than strengthening it: RFC1918 network/broadcast-looking addresses remain accepted; PEM validation remains wrapper/length/token validation; endpoint legacy IDs remain accepted; digest-to-key correspondence and additional uniqueness checks are not added.
- No commit, branch, worktree, installation, deployment, or other external action is part of this task. Skill defaults suggesting commits do not apply.

---

### Task 1: Share the existing commissioning public models without changing their contracts

**Files:**

- Create: `packages/contracts/src/tuntun_contracts/reachy_commissioning.py` — five public models, existing shared field aliases and pattern constants, three existing pure helpers.
- Modify: `apps/edge/src/tuntun_edge/transport/commissioning.py` — imports/reexports and exact removal of moved definitions only.
- Create: `tests/contract/reachy/test_commissioning_public_contracts.py` — ownership, real consumer identity, schema, validation, canonical wire, and import-isolation tests.

**Interfaces:**

- Consumes unchanged `ContractModel`, `canonical_bytes`, `canonical_mapping_bytes`, `parse_contract_json`, and `validate_canonical_base64` from `tuntun_contracts.base`.
- Produces `ReachyCommissioningRequestV1`, `ReachyCoreEndpointV1`, `GeneratedReachyMaterialV1`, `CorePublicCommissioningMaterialV1`, and `IssuedClientMaterialV1` at `tuntun_contracts.reachy_commissioning`, with the complete definitions below.
- Preserves every existing `tuntun_edge.transport.commissioning` import name moved by this task, using identical object reexports. `KeyId = ArtifactHandle` remains Edge-local.
- Shared helper signatures remain `_canonical_rfc1918_ipv4(value: str, *, label: str) -> str`, `_canonical_unicast_mac(value: str, *, label: str) -> str`, and `_endpoint_key_ids(endpoint: ReachyCoreEndpointV1) -> tuple[str, str, str, str]`.
- Edge generator/service/protocol signatures and `GeneratedReachyMaterialBundle.public` / `CommissioningStateV1.endpoint` remain unchanged, resolving to the shared class objects.

- [ ] **Step 1: Root records and confirms the exact starting state.**

All commands in this plan run from:

```text
/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition
```

Root has already captured the production Edge baseline and its beforeimage:

```text
apps/edge/src/tuntun_edge/transport/commissioning.py
8310b4b901bf1757bc90adbe7f84a268d4d5e0f34d87269a24c5f00a89f1cae1
.superpowers/sdd/shared-commissioning-before.py
```

Before editing, root reconfirms that source identity and that both implementation destinations are absent. If another worker has changed the source, stop and reconcile that overlap before applying the patch; do not replace another worker's work.

```bash
shasum -a 256 apps/edge/src/tuntun_edge/transport/commissioning.py .superpowers/sdd/shared-commissioning-before.py
test ! -e packages/contracts/src/tuntun_contracts/reachy_commissioning.py
test ! -e tests/contract/reachy/test_commissioning_public_contracts.py
```

Expected: matching Edge/beforeimage SHA-256 shown above, followed by two successful absence checks. Retain terminal results with root's existing task evidence. Root's pre-edit baselines already passed: 340 tests with two distribution tests deselected and two inherited warnings; existing `tests/contract/reachy` passed 244 tests with two inherited warnings. Edge strict mypy also passed, with its inherited unused-override note. The extra hardening checks below must also be included in final verification.

- [ ] **Step 2: Add the complete new test module, leaving production source untouched.**

Use `apply_patch` to create `tests/contract/reachy/test_commissioning_public_contracts.py` with exactly the following content. All references to the new shared module are inside test functions or helpers called by those tests. Collection and the first ownership test therefore use only the existing Edge import.

```python
from __future__ import annotations

import ast
import base64
import hashlib
import importlib
import json
import subprocess
import sys
import sysconfig
from pathlib import Path
from types import ModuleType
from typing import cast, get_args, get_type_hints

import pytest
import tuntun_edge.transport as transport_exports
from pydantic import ValidationError
from tuntun_contracts.base import (
    ContractModel,
    ContractParseError,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_contract_json,
)
from tuntun_edge.transport import commissioning as edge

SHARED_MODULE = "tuntun_contracts.reachy_commissioning"
SCHEMA_SHA256 = {
    "ReachyCommissioningRequestV1": (
        "a6c00c4ad8599d39229dae1c6e35fd9c9d5ab8c2039270c89013ce7d5b15ac8c"
    ),
    "ReachyCoreEndpointV1": (
        "993805a7f2025350f5deaf67b4d7ff4f76003a7c0cd7ef0d12a9a33d9f913838"
    ),
    "GeneratedReachyMaterialV1": (
        "59446b51808f84ae51f6ca354ee6e51bbaf9b0fe3992719cc638a378d5a09a0c"
    ),
    "CorePublicCommissioningMaterialV1": (
        "105856d904148f19b3ac50bd4ba304d740841ce2e2d24b06470c676244d73fca"
    ),
    "IssuedClientMaterialV1": (
        "1b3fd7cb79229638660c13195213c1d4958304e3189de542ba0a04478cacc155"
    ),
}
PUBLIC_MODEL_NAMES = tuple(SCHEMA_SHA256)
ADDRESS_MODELS = (
    "ReachyCommissioningRequestV1",
    "ReachyCoreEndpointV1",
    "CorePublicCommissioningMaterialV1",
)
SHARED_COMPATIBILITY_NAMES = (
    "SHA256_PATTERN",
    "ARTIFACT_HANDLE_PATTERN",
    "ED25519_KEY_ID_PATTERN",
    "PUBLIC_KEY_ID_PATTERN",
    "CANONICAL_UUID_PATTERN",
    "Sha256Hex",
    "ArtifactHandle",
    "Ed25519KeyId",
    "PublicKeyId",
    "ArtifactSafePublicKeyId",
    "MacAddress",
    "_canonical_rfc1918_ipv4",
    "_canonical_unicast_mac",
    "_endpoint_key_ids",
)
PUBLIC_KEY_B64 = base64.b64encode(bytes(range(32))).decode("ascii")
CSR_PEM = (
    "-----BEGIN CERTIFICATE REQUEST-----\n"
    "synthetic-public-csr-body\n"
    "-----END CERTIFICATE REQUEST-----\n"
)
CERTIFICATE_PEM = (
    "-----BEGIN CERTIFICATE-----\n"
    "synthetic-public-certificate-body\n"
    "-----END CERTIFICATE-----\n"
)


def _model(name: str) -> type[ContractModel]:
    return cast(type[ContractModel], getattr(edge, name))


def _shared() -> ModuleType:
    return importlib.import_module(SHARED_MODULE)


def _values(name: str) -> dict[str, object]:
    request: dict[str, object] = {
        "schema_version": "tuntun.reachy-commissioning-request.v1",
        "commissioning_uuid": "00000000-0000-4000-8000-000000000001",
        "core_ipv4": "192.168.50.2",
        "core_link_address": "02:00:00:00:00:02",
        "port": 7443,
        "boot_identity_sha256": "1" * 64,
        "capability_evidence_sha256": "2" * 64,
        "dhcp_reservation_receipt_sha256": "3" * 64,
    }
    if name == "ReachyCommissioningRequestV1":
        return request
    endpoint: dict[str, object] = {
        **request,
        "schema_version": "tuntun.reachy-core-endpoint.v1",
        "generation": 1,
        "certificate_generation": 1,
        "server_key_generation": 1,
        "trust_digest_generation": 1,
        "client_tls_key_generation": 1,
        "device_signing_key_generation": 1,
        "hmac_key_generation": 1,
        "household_ca_sha256": "4" * 64,
        "server_leaf_sha256": "5" * 64,
        "server_key_id": "ed25519:core-server:v1",
        "server_public_key_sha256": "6" * 64,
        "server_ip_sans": ("192.168.50.2",),
        "client_certificate_sha256": "7" * 64,
        "client_tls_key_id": "reachy-client-tls-id-g1",
        "client_tls_public_key_sha256": "8" * 64,
        "device_signing_key_id": "ed25519:reachy-device:v1",
        "device_signing_public_key_sha256": "9" * 64,
        "hmac_key_id": "reachy-frame-hmac-id-g1",
        "hmac_key_sha256": "a" * 64,
        "hmac_agreement_public_key_sha256": "b" * 64,
    }
    if name == "ReachyCoreEndpointV1":
        return endpoint
    if name == "GeneratedReachyMaterialV1":
        return {
            "schema_version": "tuntun.reachy-generated-public-material.v1",
            "generation": 1,
            "client_tls_key_id": "reachy-client-tls-id-g1",
            "client_tls_csr_pem": CSR_PEM,
            "client_tls_public_key_sha256": "8" * 64,
            "device_signing_key_id": "ed25519:reachy-device:v1",
            "device_signing_public_key_b64": PUBLIC_KEY_B64,
            "device_signing_public_key_sha256": "9" * 64,
            "hmac_key_id": "reachy-frame-hmac-id-g1",
            "hmac_agreement_public_key_b64": PUBLIC_KEY_B64,
            "hmac_agreement_public_key_sha256": "b" * 64,
            "hmac_key_sha256": "a" * 64,
        }
    if name == "CorePublicCommissioningMaterialV1":
        return {
            **request,
            "schema_version": "tuntun.core-public-commissioning-material.v1",
            "generation": 1,
            "household_ca_sha256": "4" * 64,
            "certificate_generation": 1,
            "server_key_generation": 1,
            "trust_digest_generation": 1,
            "server_leaf_sha256": "5" * 64,
            "server_key_id": "ed25519:core-server:v1",
            "server_public_key_sha256": "6" * 64,
            "core_hmac_agreement_public_key_b64": PUBLIC_KEY_B64,
            "core_hmac_agreement_public_key_sha256": "c" * 64,
        }
    if name == "IssuedClientMaterialV1":
        return {
            "schema_version": "tuntun.issued-client-commissioning-material.v1",
            "generation": 1,
            "client_certificate_pem": CERTIFICATE_PEM,
            "client_certificate_sha256": "7" * 64,
            "hmac_key_sha256": "a" * 64,
        }
    raise AssertionError(f"unknown public model: {name}")


@pytest.mark.parametrize("name", PUBLIC_MODEL_NAMES)
def test_public_models_are_owned_by_contracts(name: str) -> None:
    assert _model(name).__module__ == SHARED_MODULE


@pytest.mark.parametrize("name", PUBLIC_MODEL_NAMES)
def test_shared_model_identity_at_both_import_paths(name: str) -> None:
    assert getattr(_shared(), name) is _model(name)
    assert getattr(transport_exports, name) is _model(name)


@pytest.mark.parametrize("name", SHARED_COMPATIBILITY_NAMES)
def test_shared_alias_and_helper_identity(name: str) -> None:
    assert getattr(edge, name) is getattr(_shared(), name)
    assert edge.KeyId is edge.ArtifactHandle


def test_shared_model_identity_at_real_edge_boundaries() -> None:
    shared = _shared()
    boundaries = (
        (
            edge.CoreCommissioningIssuerPort.begin_generation,
            "request",
            "ReachyCommissioningRequestV1",
        ),
        (
            edge.CoreCommissioningIssuerPort.begin_generation,
            "return",
            "CorePublicCommissioningMaterialV1",
        ),
        (
            edge.CoreCommissioningIssuerPort.complete_generation,
            "prepared",
            "CorePublicCommissioningMaterialV1",
        ),
        (
            edge.CoreCommissioningIssuerPort.complete_generation,
            "reachy_material",
            "GeneratedReachyMaterialV1",
        ),
        (
            edge.CoreCommissioningIssuerPort.complete_generation,
            "return",
            "IssuedClientMaterialV1",
        ),
        (
            edge.CoreCommissioningIssuerPort.activate_staged_generation,
            "endpoint",
            "ReachyCoreEndpointV1",
        ),
        (
            edge.ReachyPrivateMaterialGeneratorPort.generate,
            "request",
            "ReachyCommissioningRequestV1",
        ),
        (
            edge.ReachyPrivateMaterialGenerator.generate,
            "request",
            "ReachyCommissioningRequestV1",
        ),
        (
            edge.ReachyCommissioningRequestFactoryPort.current_rfc1918_request,
            "return",
            "ReachyCommissioningRequestV1",
        ),
    )
    for boundary, parameter, name in boundaries:
        assert get_type_hints(boundary)[parameter] is getattr(shared, name)
    assert get_type_hints(edge.GeneratedReachyMaterialBundle)["public"] is getattr(
        shared, "GeneratedReachyMaterialV1"
    )
    assert edge.CommissioningStateV1.model_fields["endpoint"].annotation is getattr(
        shared, "ReachyCoreEndpointV1"
    )
    request_types = get_args(
        get_type_hints(edge.ReachyCommissioningService.commission_local)["request"]
    )
    assert getattr(shared, "ReachyCommissioningRequestV1") in request_types
    assert type(None) in request_types


@pytest.mark.parametrize("name", PUBLIC_MODEL_NAMES)
def test_schema_matches_pre_edit_sha256(name: str) -> None:
    schema = _model(name).model_json_schema()
    encoded = json.dumps(schema, sort_keys=True, separators=(",", ":")).encode()
    assert hashlib.sha256(encoded).hexdigest() == SCHEMA_SHA256[name]


@pytest.mark.parametrize("name", PUBLIC_MODEL_NAMES)
def test_canonical_public_round_trip_is_strict_and_frozen(name: str) -> None:
    model_type = _model(name)
    values = _values(name)
    model = model_type.model_validate(values, strict=True)
    assert model.model_dump(mode="python") == values
    raw = canonical_bytes(model)
    parsed = parse_contract_json(model_type, raw, max_bytes=16_384, require_canonical=True)
    assert type(parsed) is model_type
    assert parsed == model
    assert canonical_bytes(parsed) == raw
    with pytest.raises(ValidationError, match="frozen"):
        model.__setattr__("schema_version", values["schema_version"])


@pytest.mark.parametrize("name", PUBLIC_MODEL_NAMES)
@pytest.mark.parametrize("field", ("private_key_pem", "frame_hmac_root", "artifact_map"))
def test_rejects_extra_private_fields(name: str, field: str) -> None:
    values = _values(name)
    values[field] = "synthetic-private-value"
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        _model(name).model_validate(values)
    with pytest.raises(ContractParseError):
        parse_contract_json(
            _model(name), canonical_mapping_bytes(values), max_bytes=16_384, require_canonical=True
        )


@pytest.mark.parametrize("name", PUBLIC_MODEL_NAMES)
def test_rejects_duplicate_json_keys_and_noncanonical_wire(name: str) -> None:
    values = _values(name)
    raw = canonical_bytes(_model(name).model_validate(values))
    duplicate = (
        b'{"schema_version":'
        + json.dumps(values["schema_version"]).encode()
        + b","
        + raw[1:]
    )
    for invalid in (duplicate, b" " + raw, raw + b"\n"):
        with pytest.raises(ContractParseError):
            parse_contract_json(_model(name), invalid, max_bytes=16_384, require_canonical=True)


@pytest.mark.parametrize("name", PUBLIC_MODEL_NAMES)
def test_rejects_non_strict_numeric_input(name: str) -> None:
    values = _values(name)
    field = "port" if name in ADDRESS_MODELS else "generation"
    values[field] = str(values[field])
    with pytest.raises(ValidationError):
        _model(name).model_validate(values)


@pytest.mark.parametrize("name", ADDRESS_MODELS)
@pytest.mark.parametrize(
    "address",
    (
        "127.0.0.1",
        "169.254.1.2",
        "100.64.0.1",
        "192.0.2.1",
        "198.18.0.1",
        "224.0.0.1",
        "0.0.0.0",
        "255.255.255.255",
        "8.8.8.8",
        "172.15.0.1",
        "172.32.0.1",
        "192.169.0.1",
        "10.00.0.1",
        "10.0.0.256",
        "10.0.0.1 ",
        "١٠.0.0.1",
        "core.local",
        "::1",
    ),
)
def test_rejects_special_use_or_noncanonical_address(name: str, address: str) -> None:
    values = _values(name)
    values["core_ipv4"] = address
    with pytest.raises(ValidationError):
        _model(name).model_validate(values)


@pytest.mark.parametrize("name", ADDRESS_MODELS)
@pytest.mark.parametrize(
    "address",
    (
        "10.0.0.0",
        "10.255.255.255",
        "172.16.0.0",
        "172.31.255.255",
        "192.168.0.0",
        "192.168.255.255",
    ),
)
def test_accepted_rfc1918_values_are_not_narrowed(name: str, address: str) -> None:
    values = _values(name)
    values["core_ipv4"] = address
    if name == "ReachyCoreEndpointV1":
        values["server_ip_sans"] = (address,)
    assert _model(name).model_validate(values).model_dump()["core_ipv4"] == address


@pytest.mark.parametrize("name", ADDRESS_MODELS)
@pytest.mark.parametrize(
    "address",
    (
        "00:00:00:00:00:00",
        "ff:ff:ff:ff:ff:ff",
        "01:00:00:00:00:02",
        "02:00:00:00:00:AA",
        "02-00-00-00-00-02",
        "2:0:0:0:0:2",
    ),
)
def test_rejects_invalid_or_noncanonical_mac(name: str, address: str) -> None:
    values = _values(name)
    values["core_link_address"] = address
    with pytest.raises(ValidationError):
        _model(name).model_validate(values)


@pytest.mark.parametrize(
    "sans",
    ((), ("192.168.50.3",), ("192.168.50.2", "192.168.50.2")),
)
def test_rejects_wrong_or_multiple_sans(sans: tuple[str, ...]) -> None:
    values = _values("ReachyCoreEndpointV1")
    values["server_ip_sans"] = sans
    with pytest.raises(ValidationError, match="sole exact numeric Mac IP SAN"):
        edge.ReachyCoreEndpointV1.model_validate(values)


@pytest.mark.parametrize("address", ("127.0.0.1", "192.168.050.2", "core.local"))
def test_rejects_noncanonical_san(address: str) -> None:
    values = _values("ReachyCoreEndpointV1")
    values["server_ip_sans"] = (address,)
    with pytest.raises(ValidationError, match="server certificate SAN"):
        edge.ReachyCoreEndpointV1.model_validate(values)


@pytest.mark.parametrize(
    ("name", "field"),
    (
        ("ReachyCoreEndpointV1", "generation"),
        ("ReachyCoreEndpointV1", "certificate_generation"),
        ("ReachyCoreEndpointV1", "server_key_generation"),
        ("ReachyCoreEndpointV1", "trust_digest_generation"),
        ("ReachyCoreEndpointV1", "client_tls_key_generation"),
        ("ReachyCoreEndpointV1", "device_signing_key_generation"),
        ("ReachyCoreEndpointV1", "hmac_key_generation"),
        ("CorePublicCommissioningMaterialV1", "generation"),
        ("CorePublicCommissioningMaterialV1", "certificate_generation"),
        ("CorePublicCommissioningMaterialV1", "server_key_generation"),
        ("CorePublicCommissioningMaterialV1", "trust_digest_generation"),
    ),
)
def test_rejects_mixed_generations(name: str, field: str) -> None:
    values = _values(name)
    values[field] = 2
    with pytest.raises(ValidationError, match="mixed generations"):
        _model(name).model_validate(values)


def test_rejects_duplicate_endpoint_key_ids_and_certificate_digests() -> None:
    values = _values("ReachyCoreEndpointV1")
    values["hmac_key_id"] = values["client_tls_key_id"]
    with pytest.raises(ValidationError, match="key identifiers must be unique"):
        edge.ReachyCoreEndpointV1.model_validate(values)
    values = _values("ReachyCoreEndpointV1")
    values["client_certificate_sha256"] = values["server_leaf_sha256"]
    with pytest.raises(ValidationError, match="certificate digests must be distinct"):
        edge.ReachyCoreEndpointV1.model_validate(values)


def test_accepted_legacy_endpoint_ids_remain_valid() -> None:
    values = _values("ReachyCoreEndpointV1")
    values["server_key_id"] = "legacy-server-key"
    values["device_signing_key_id"] = "legacy-device-key"
    model = edge.ReachyCoreEndpointV1.model_validate(values)
    assert model.server_key_id == "legacy-server-key"
    assert model.device_signing_key_id == "legacy-device-key"


@pytest.mark.parametrize(
    ("name", "field"),
    (
        ("GeneratedReachyMaterialV1", "device_signing_key_id"),
        ("CorePublicCommissioningMaterialV1", "server_key_id"),
    ),
)
def test_rejects_legacy_ids_where_ed25519_is_required(name: str, field: str) -> None:
    values = _values(name)
    values[field] = "legacy-signing-key"
    with pytest.raises(ValidationError):
        _model(name).model_validate(values)


@pytest.mark.parametrize(
    ("name", "field"),
    (
        ("GeneratedReachyMaterialV1", "device_signing_public_key_b64"),
        ("GeneratedReachyMaterialV1", "hmac_agreement_public_key_b64"),
        ("CorePublicCommissioningMaterialV1", "core_hmac_agreement_public_key_b64"),
    ),
)
@pytest.mark.parametrize("encoded", ("A" * 42 + "B=", "A" * 44, "!" * 43 + "="))
def test_rejects_noncanonical_public_keys(name: str, field: str, encoded: str) -> None:
    values = _values(name)
    values[field] = encoded
    with pytest.raises(ValidationError, match="public key"):
        _model(name).model_validate(values)


@pytest.mark.parametrize(
    ("name", "field"),
    (
        ("GeneratedReachyMaterialV1", "client_tls_csr_pem"),
        ("IssuedClientMaterialV1", "client_certificate_pem"),
    ),
)
@pytest.mark.parametrize("token", ("PRIVATE", "private", "SYMMETRIC", "sYmMeTrIc"))
def test_rejects_private_tokens_inside_public_pem(name: str, field: str, token: str) -> None:
    values = _values(name)
    original = cast(str, values[field])
    values[field] = original.replace("synthetic-public", f"synthetic-{token}")
    with pytest.raises(ValidationError, match="cannot contain private material"):
        _model(name).model_validate(values)


@pytest.mark.parametrize(
    ("name", "field"),
    (
        ("GeneratedReachyMaterialV1", "client_tls_csr_pem"),
        ("IssuedClientMaterialV1", "client_certificate_pem"),
    ),
)
@pytest.mark.parametrize("mutation", ("prefix", "suffix", "crlf"))
def test_rejects_noncanonical_pem_wrappers(name: str, field: str, mutation: str) -> None:
    values = _values(name)
    original = cast(str, values[field])
    invalid = {
        "prefix": " " + original,
        "suffix": original.rstrip("\n"),
        "crlf": original.replace("\n", "\r\n"),
    }
    values[field] = invalid[mutation]
    with pytest.raises(ValidationError, match="must be PEM encoded"):
        _model(name).model_validate(values)


def test_accepted_public_payloads_keep_existing_validation_scope() -> None:
    generated = _values("GeneratedReachyMaterialV1")
    generated["hmac_key_id"] = generated["client_tls_key_id"]
    generated["device_signing_public_key_b64"] = base64.b64encode(bytes(32)).decode("ascii")
    model = edge.GeneratedReachyMaterialV1.model_validate(generated)
    assert model.client_tls_csr_pem == CSR_PEM
    assert model.client_tls_key_id == model.hmac_key_id
    assert model.device_signing_public_key_sha256 == "9" * 64
    issued = edge.IssuedClientMaterialV1.model_validate(_values("IssuedClientMaterialV1"))
    assert issued.client_certificate_pem == CERTIFICATE_PEM
    core_values = _values("CorePublicCommissioningMaterialV1")
    core_values["core_hmac_agreement_public_key_b64"] = base64.b64encode(bytes(32)).decode("ascii")
    core = edge.CorePublicCommissioningMaterialV1.model_validate(core_values)
    assert core.core_hmac_agreement_public_key_sha256 == "c" * 64


def test_shared_module_contains_only_public_contract_definitions() -> None:
    module_file = _shared().__file__
    assert module_file is not None
    tree = ast.parse(Path(module_file).read_text(encoding="utf-8"))
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    helpers = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    assert classes == set(PUBLIC_MODEL_NAMES)
    assert helpers == {
        "_canonical_rfc1918_ipv4",
        "_canonical_unicast_mac",
        "_endpoint_key_ids",
    }
    imports: set[str] = set()
    forbidden_calls = {"open", "exec", "eval", "compile", "__import__"}
    forbidden_attributes = {"generate", "read", "write", "socket", "connect", "system", "Popen"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            assert node.module is not None
            imports.add(node.module)
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                assert node.func.id not in forbidden_calls
            elif isinstance(node.func, ast.Attribute):
                assert node.func.attr not in forbidden_attributes
    assert imports == {"__future__", "typing", "pydantic", "tuntun_contracts.base"}


def test_contracts_only_import_isolated_from_application_packages(tmp_path: Path) -> None:
    repository_root = Path(__file__).resolve().parents[3]
    contracts_source = repository_root / "packages/contracts/src"
    dependency_directories = sorted(
        {sysconfig.get_paths()["purelib"], sysconfig.get_paths()["platlib"]}
    )
    probe = r'''
import importlib.abc
import json
import sys
from pathlib import Path

blocked_roots = {"tuntun_core", "tuntun_edge"}
assert not any(name.split(".", 1)[0] in blocked_roots for name in sys.modules)

class ApplicationImportBlocker(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".", 1)[0] in blocked_roots:
            raise AssertionError("application import attempted: " + fullname)
        return None

sys.meta_path.insert(0, ApplicationImportBlocker())
sys.path[:0] = sys.argv[1:]
import tuntun_contracts.reachy_commissioning as shared

expected = Path(sys.argv[1]) / "tuntun_contracts/reachy_commissioning.py"
assert Path(shared.__file__).resolve() == expected.resolve()
assert not any(name.split(".", 1)[0] in blocked_roots for name in sys.modules)
print(json.dumps({"module": shared.__name__, "applications_loaded": False}))
'''
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-S",
            "-c",
            probe,
            str(contracts_source),
            *dependency_directories,
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {
        "module": SHARED_MODULE,
        "applications_loaded": False,
    }
```

The PEM bodies deliberately are synthetic public wrapper fixtures; cryptographic decoding is outside the current DTO validation contract. Step 7 applies the existing repository formatter without changing values or behavior.

- [ ] **Step 3: Root obtains the required behavioral RED, then checks existing compatibility expectations.**

First run exactly:

```bash
.venv/bin/python -m pytest -q tests/contract/reachy/test_commissioning_public_contracts.py::test_public_models_are_owned_by_contracts --tb=short
```

Expected: five ordinary assertion failures comparing `tuntun_edge.transport.commissioning` with `tuntun_contracts.reachy_commissioning`; collection succeeds. Missing imports, exceptions during collection, or a pass do not count as RED. Do not create the shared module or edit Edge before recording this result.

Next verify that the new schema and behavioral expectations already hold through the existing Edge definitions:

```bash
.venv/bin/python -m pytest -q tests/contract/reachy/test_commissioning_public_contracts.py -k 'schema or canonical or rejects or accepted' --tb=short
```

Expected: all selected tests pass on unchanged production source. A failure here means the test overstates existing semantics; reconcile the test with the adopted specification and existing code before the move. Never change production validation to make this baseline pass. The schema hashes are the exact pre-edit values from root command88ec59, not recalculated replacement expectations.

- [ ] **Step 4: Create the complete shared public module.**

Use `apply_patch` to create `packages/contracts/src/tuntun_contracts/reachy_commissioning.py` with the following complete content. Keep the helper code, field annotations, validation order, strings, and return values exactly as shown.

```python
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
```

- [ ] **Step 5: Apply the exact Edge import/reexport and deletion changes.**

Use `apply_patch` for every source edit. Replace the `pydantic` import with:

```python
from pydantic import Field, field_validator, model_validator
```

Immediately after the existing `from tuntun_contracts.base import (...)` block, add:

```python
from tuntun_contracts.reachy_commissioning import (
    ARTIFACT_HANDLE_PATTERN as ARTIFACT_HANDLE_PATTERN,
    CANONICAL_UUID_PATTERN as CANONICAL_UUID_PATTERN,
    ED25519_KEY_ID_PATTERN as ED25519_KEY_ID_PATTERN,
    PUBLIC_KEY_ID_PATTERN as PUBLIC_KEY_ID_PATTERN,
    SHA256_PATTERN as SHA256_PATTERN,
    ArtifactHandle as ArtifactHandle,
    ArtifactSafePublicKeyId as ArtifactSafePublicKeyId,
    CorePublicCommissioningMaterialV1 as CorePublicCommissioningMaterialV1,
    Ed25519KeyId as Ed25519KeyId,
    GeneratedReachyMaterialV1 as GeneratedReachyMaterialV1,
    IssuedClientMaterialV1 as IssuedClientMaterialV1,
    MacAddress as MacAddress,
    PublicKeyId as PublicKeyId,
    ReachyCommissioningRequestV1 as ReachyCommissioningRequestV1,
    ReachyCoreEndpointV1 as ReachyCoreEndpointV1,
    Sha256Hex as Sha256Hex,
    _canonical_rfc1918_ipv4 as _canonical_rfc1918_ipv4,
    _canonical_unicast_mac as _canonical_unicast_mac,
    _endpoint_key_ids as _endpoint_key_ids,
)
```

Replace the entire existing top-level constant/alias block from `SHA256_PATTERN = ...` through `_LocalPhysicalTransitionResultT = ...` with exactly:

```python
FRAME_HMAC_INFO = b"tuntun/reachy/frame-hmac/v1"
REACHY_GENERATOR_CLEANUP_STATE_ID = "reachy-generator-cleanup.v1"
MAX_REACHY_GENERATOR_CLEANUP_STATE_BYTES = 16_384
MAX_REACHY_GENERATOR_PENDING_ARTIFACT_DELETIONS = 16
_RESERVED_COMMISSIONING_ARTIFACT_STATE_IDS = frozenset({REACHY_GENERATOR_CLEANUP_STATE_ID})

KeyId = ArtifactHandle
_LocalPhysicalTransitionResultT = TypeVar("_LocalPhysicalTransitionResultT")
```

Remove exactly the eight top-level definitions listed below, including their attached method bodies and separating blank lines. Their full removed content is byte-for-byte the corresponding definitions in Step 4; no editing of the bodies is needed. These exact opening/closing boundaries are against the SHA-pinned pre-edit source, so there is no ambiguity with legacy definitions or adjacent private classes:

| Remove complete definition | Pre-edit lines | Following boundary in pre-edit source |
| --- | --- | --- |
| `class ReachyCommissioningRequestV1(ContractModel):` | 257–275 | `class ReachyCoreEndpointV1(ContractModel):` (also removed) |
| `class ReachyCoreEndpointV1(ContractModel):` | 278–344 | `class ReachyCommissioningArtifactMapV1(ContractModel):` |
| `class GeneratedReachyMaterialV1(ContractModel):` | 665–693 | `@dataclass(frozen=True, slots=True)` on `GeneratedReachyMaterialBundle` |
| `class CorePublicCommissioningMaterialV1(ContractModel):` | 702–746 | `class IssuedClientMaterialV1(ContractModel):` (also removed) |
| `class IssuedClientMaterialV1(ContractModel):` | 749–765 | `@dataclass(frozen=True, slots=True)` on `_PendingReachyPublicationReconciliation` |
| `def _canonical_rfc1918_ipv4(value: str, *, label: str) -> str:` | 1897–1914 | `def _canonical_unicast_mac(...)` (also removed) |
| `def _canonical_unicast_mac(value: str, *, label: str) -> str:` | 1917–1928 | `def _is_ed25519_key_id(identifier: str) -> bool:` |
| `def _endpoint_key_ids(endpoint: ReachyCoreEndpointV1) -> tuple[str, str, str, str]:` | 1993–1999 | `def _endpoint_certificate_digests(...)` |

For executable patch construction, use the full definitions supplied in Step 4 as the `-` deletion lines in `apply_patch`; the table identifies every source block exactly. After removing the two separated public-material class blocks, the retained private bundle section must be exactly:

```python
@dataclass(frozen=True, slots=True)
class GeneratedReachyMaterialBundle:
    public: GeneratedReachyMaterialV1
    artifacts: ReachyCommissioningArtifactMapV1


@dataclass(frozen=True, slots=True)
class _PendingReachyPublicationReconciliation:
    generation: int
    state: CommissioningStateV1
    material: GeneratedReachyMaterialBundle | None
```

Do not change any other Edge source. In particular, `_is_ed25519_key_id`, `_public_ed25519_key_id`, `_artifact_handle`, `_artifact_map_handles`, `_endpoint_certificate_digests`, all legacy helpers, and private generation/proof/assurance/state/artifact classes remain in Edge. Retain `base64`, `hashlib`, `hmac`, `re`, `secrets`, cryptography imports, `dataclass`, `Protocol`, and the base helpers: the unchanged implementation still uses them. Do not add exports to `tuntun_contracts/__init__.py` or alter its registered-model tuple.

- [ ] **Step 6: Root runs the new tests through GREEN and the existing non-installing regression suites.**

Run the complete new test module first:

```bash
.venv/bin/python -m pytest -q tests/contract/reachy/test_commissioning_public_contracts.py --tb=short
```

Expected: all new tests pass, including five ownership checks, exact class/alias/helper identity, actual protocol/generator/service/state consumers, all five frozen schema digests, compatibility fixtures, and isolated import guard. The child uses `-I -S`, a temporary working directory, the contracts source directory, and only existing `.venv` dependency directories; it neither processes editable `.pth` files nor builds/installs wheels.

Run existing commissioning, production generator, repository, ceremony, CLI, and pairing regressions:

```bash
.venv/bin/python -m pytest -q tests/security/test_reachy_endpoint_commissioning.py tests/security/test_reachy_local_ceremony.py tests/security/test_reachy_ceremony_hardening.py tests/security/test_reachy_pairing.py tests/unit/edge/test_edge_cli_commissioning.py -k 'not test_edge_distributions_ship_no_core_private_issuer_surface and not test_edge_wheel_registers_only_the_tuntun_edge_dispatcher' -m 'not live_cloud and not reachy_hardware' --tb=short
```

Expected: all selected tests pass. The endpoint suite contains the real generator, owner-only repository, durable cleanup, publication, proof, and lifecycle tests. The ceremony hardening suite includes `test_production_builder_fails_closed_before_filesystem_or_synthetic_wiring`; CLI coverage includes both remote-invocation and non-TTY rejection before prompting or composition. Preserve inherited warnings/diagnostics in the terminal evidence.

The two named distribution tests are deliberately excluded because their `edge_distributions` fixture runs `uv build`, dependency resolution, and wheel extraction. This is an execution-boundary disclosure, not a test edit, waiver, or claim that distribution testing passed.

Run the relevant contract regressions, including the new module:

```bash
.venv/bin/python -m pytest -q tests/contract/reachy tests/contract/test_event_canonicalization.py -m 'not live_cloud and not reachy_hardware' --tb=short
```

Expected: all selected tests pass. Existing Reachy contract tests exercise pairing/control/event serialization consumers; schema/canonicalization coverage catches changes to base contract behavior. Do not expand to build/install or hardware suites.

- [ ] **Step 7: Root formats and runs scoped static checks with the existing environment.**

First format only the three implementation paths. This is a mechanical formatting command, not authority to change semantics or unrelated files:

```bash
.venv/bin/python -m ruff format packages/contracts/src/tuntun_contracts/reachy_commissioning.py apps/edge/src/tuntun_edge/transport/commissioning.py tests/contract/reachy/test_commissioning_public_contracts.py
```

Then run:

```bash
.venv/bin/python -m ruff check packages/contracts/src/tuntun_contracts/reachy_commissioning.py apps/edge/src/tuntun_edge/transport/commissioning.py tests/contract/reachy/test_commissioning_public_contracts.py
.venv/bin/python -m ruff format --check packages/contracts/src/tuntun_contracts/reachy_commissioning.py apps/edge/src/tuntun_edge/transport/commissioning.py tests/contract/reachy/test_commissioning_public_contracts.py
.venv/bin/python -m mypy --strict --follow-imports=silent packages/contracts/src/tuntun_contracts/reachy_commissioning.py apps/edge/src/tuntun_edge/transport/commissioning.py tests/contract/reachy/test_commissioning_public_contracts.py
.venv/bin/python -m ruff check --target-version py311 packages/contracts/src/tuntun_contracts/reachy_commissioning.py
.venv/bin/python -m mypy --strict --python-version 3.11 --follow-imports=silent packages/contracts/src/tuntun_contracts/reachy_commissioning.py
```

Expected: scoped lint, formatting, and strict typing pass; the shared module is statically compatible with the contracts Python 3.11 floor. Do not claim an actual Python 3.11 runtime was executed. If inherited diagnostics exist, preserve and distinguish them from task-introduced diagnostics; do not change other files, configuration, exclusions, or dependencies to hide them. If import sorting requires a change, make that exact scoped import ordering correction with `apply_patch`, then rerun the affected scoped checks.

- [ ] **Step 8: Independent source review, fresh root verification, and exact handoff.**

Root dispatches an independent read-only source reviewer after the edit. The reviewer checks the full spec and all three implementation files, compares each moved definition with `.superpowers/sdd/shared-commissioning-before.py`, and confirms only the listed imports/reexports/deletions changed in Edge. The review must specifically confirm the private generator/proof/assurance/state/artifact/issuer boundary, unchanged local-console gate and fail-closed builder, no newly strengthened validation, all old shared helper import names, and no Python 3.12-only syntax in contracts. The reviewer does not execute runtime/static commands.

Root resolves any in-scope findings using `apply_patch` and records fresh verification after the final source change. Reuse the Step 6 commands and Step 7 read-only checks; repeat broader tests only if a new source change or finding requires them. End with the final source identities:

```bash
shasum -a 256 packages/contracts/src/tuntun_contracts/reachy_commissioning.py apps/edge/src/tuntun_edge/transport/commissioning.py tests/contract/reachy/test_commissioning_public_contracts.py
```

Report the actual ownership RED, final new/regression test totals, exact static results, inherited diagnostics, two unexecuted distribution tests and their build/install reason, independent review result, and final source identities. State that this task shares existing public commissioning contracts only; the Mac producer, authenticated broker exchange, physical collectors, and attended qualification remain outstanding. No commit or external action follows this task.
