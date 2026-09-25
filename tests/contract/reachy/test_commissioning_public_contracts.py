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

# Dynamic identity assertions intentionally use getattr for parametrized names.

SHARED_MODULE = "tuntun_contracts.reachy_commissioning"
SCHEMA_SHA256 = {
    "ReachyCommissioningRequestV1": (
        "a6c00c4ad8599d39229dae1c6e35fd9c9d5ab8c2039270c89013ce7d5b15ac8c"
    ),
    "ReachyCoreEndpointV1": ("993805a7f2025350f5deaf67b4d7ff4f76003a7c0cd7ef0d12a9a33d9f913838"),
    "GeneratedReachyMaterialV1": (
        "59446b51808f84ae51f6ca354ee6e51bbaf9b0fe3992719cc638a378d5a09a0c"
    ),
    "CorePublicCommissioningMaterialV1": (
        "105856d904148f19b3ac50bd4ba304d740841ce2e2d24b06470c676244d73fca"
    ),
    "IssuedClientMaterialV1": ("1b3fd7cb79229638660c13195213c1d4958304e3189de542ba0a04478cacc155"),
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
    "-----BEGIN CERTIFICATE-----\nsynthetic-public-certificate-body\n-----END CERTIFICATE-----\n"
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
    assert (
        get_type_hints(edge.GeneratedReachyMaterialBundle)["public"]
        is shared.GeneratedReachyMaterialV1
    )
    assert (
        edge.CommissioningStateV1.model_fields["endpoint"].annotation is shared.ReachyCoreEndpointV1
    )
    request_types = get_args(
        get_type_hints(edge.ReachyCommissioningService.commission_local)["request"]
    )
    assert shared.ReachyCommissioningRequestV1 in request_types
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
        b'{"schema_version":' + json.dumps(values["schema_version"]).encode() + b"," + raw[1:]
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
    probe = r"""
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
"""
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
