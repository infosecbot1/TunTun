from __future__ import annotations

import re
import shutil
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast
from uuid import UUID

import pytest
from pydantic import ValidationError
from tuntun_contracts import actions as action_contracts
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import Commitment, canonical_mapping_bytes
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.services.policy.action_registry import ActionRegistry

from scripts import control_files, security_gate
from scripts.security_gate import (
    Finding,
    FindingSuppression,
    ReleaseCandidateBinding,
    SecurityPolicy,
    main,
    security_finding_resource_id,
)

NOW = datetime(2026, 9, 7, 12, 0, tzinfo=UTC)
SUBJECT_ID = UUID("00000000-0000-0000-0000-000000000001")
OTHER_SUBJECT_ID = UUID("00000000-0000-0000-0000-000000000099")
CURRENT_CANDIDATE = ReleaseCandidateBinding("p1-r0", "a" * 40)


def _suppression(**changes: object) -> FindingSuppression:
    values: dict[str, object] = {
        "finding_id": "S-17",
        "finding_fingerprint": "f" * 64,
        "receipt_id": UUID("00000000-0000-0000-0000-000000000017"),
        "candidate_version": "p1-r0",
        "candidate_commit": "a" * 40,
        "issued_at": NOW - timedelta(minutes=1),
        "expires_at": NOW + timedelta(days=1),
        "revoked_at": None,
    }
    values.update(changes)
    return FindingSuppression(**values)  # type: ignore[arg-type]


def _auth(
    finding: Finding,
    policy_version: str,
    *,
    action_name: str = "security.finding.suppress",
    resource_type: str = "security_finding",
    resource_id: UUID | None = None,
    assurance: AssuranceLevel = AssuranceLevel.PASSKEY_VERIFIED,
    assurance_source: str = "passkey",
    binding_policy_version: str | None = None,
    auth_subject_id: UUID = SUBJECT_ID,
    binding_subject_id: UUID | None = SUBJECT_ID,
    consumed_at: datetime = NOW,
) -> AuthContext:
    binding = ActionBinding(
        household_id=UUID("00000000-0000-0000-0000-000000000002"),
        proposal_id=UUID("00000000-0000-0000-0000-000000000003"),
        turn_id=UUID("00000000-0000-0000-0000-000000000004"),
        idempotency_key=UUID("00000000-0000-0000-0000-000000000005"),
        action_name=action_name,
        resource_type=resource_type,
        resource_id=resource_id or security_finding_resource_id(finding.finding_id),
        parameter_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="security-policy-v1",
            value_b64="A" * 43 + "=",
        ),
        policy_version=binding_policy_version or "phase1-v1",
        session_id=UUID("00000000-0000-0000-0000-000000000006"),
        subject_id=binding_subject_id,
    )
    return AuthContext(
        grant_id=UUID("00000000-0000-0000-0000-000000000007"),
        subject_id=auth_subject_id,
        binding=binding,
        assurance=assurance,
        assurance_source=assurance_source,  # type: ignore[arg-type]
        consumed_at=consumed_at,
    )


class _Verifier:
    def __init__(self, *, reject: bool = False, auth_changes: dict[str, object] | None = None):
        self.reject = reject
        self.auth_changes = auth_changes or {}
        self.calls = 0

    async def verify(
        self,
        suppression: FindingSuppression,
        finding: Finding,
        policy_version: str,
        now: datetime,
    ) -> AuthContext:
        self.calls += 1
        assert suppression.receipt_id is not None
        assert now == NOW
        if self.reject:
            raise PermissionError("receipt rejected")
        return _auth(finding, policy_version, **self.auth_changes)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_suppression_without_current_candidate_binding_blocks_before_verification() -> None:
    finding = Finding("S-17", "f" * 64, "high", "failed_authentication", _suppression())
    verifier = _Verifier()

    decision = await _policy().evaluate((finding,), verifier, NOW)

    assert decision.allowed is False
    assert decision.blockers == ("S-17",)
    assert decision.suppressed == ()
    assert verifier.calls == 0


def _policy() -> SecurityPolicy:
    return SecurityPolicy.load(
        Path("security/policy-v1.schema.json"),
        Path("security/policy-v1.yaml"),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "suppression",
    [
        None,
        _suppression(finding_id="S-18"),
        _suppression(finding_fingerprint="e" * 64),
        _suppression(expires_at=NOW),
        _suppression(revoked_at=NOW - timedelta(seconds=1)),
        _suppression(receipt_id=None),
        _suppression(issued_at=NOW + timedelta(seconds=1)),
        _suppression(expires_at=NOW + timedelta(days=31)),
    ],
)
async def test_missing_mismatched_expired_or_revoked_suppressions_block(
    suppression: FindingSuppression | None,
) -> None:
    finding = Finding("S-17", "f" * 64, "high", "failed_authentication", suppression)

    decision = await _policy().evaluate(
        (finding,),
        _Verifier(),
        NOW,
        current_candidate=CURRENT_CANDIDATE,
    )

    assert decision.allowed is False
    assert decision.blockers == ("S-17",)
    assert decision.suppressed == ()


@pytest.mark.asyncio
async def test_exact_finding_bound_owner_passkey_receipt_can_suppress_for_at_most_30_days() -> None:
    finding = Finding(
        "S-17",
        "f" * 64,
        "high",
        "failed_authentication",
        _suppression(),
    )
    verifier = _Verifier()

    decision = await _policy().evaluate(
        (finding,),
        verifier,
        NOW,
        current_candidate=CURRENT_CANDIDATE,
    )

    assert decision.allowed is True
    assert decision.blockers == ()
    assert decision.suppressed == ("S-17",)
    assert verifier.calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "auth_changes",
    [
        {"action_name": "backup.create"},
        {"resource_type": "backup"},
        {"resource_id": UUID("00000000-0000-0000-0000-000000000099")},
        {"binding_policy_version": "0.9"},
        {
            "assurance": AssuranceLevel.PIN_VERIFIED,
            "assurance_source": "pin",
        },
    ],
)
async def test_wrong_binding_or_non_passkey_authentication_cannot_suppress(
    auth_changes: dict[str, object],
) -> None:
    finding = Finding(
        "S-17",
        "f" * 64,
        "critical",
        "secret",
        _suppression(),
    )

    decision = await _policy().evaluate(
        (finding,),
        _Verifier(auth_changes=auth_changes),
        NOW,
        current_candidate=CURRENT_CANDIDATE,
    )

    assert decision.allowed is False
    assert decision.blockers == ("S-17",)


@pytest.mark.asyncio
async def test_rejected_receipt_blocks_and_low_non_block_code_does_not_call_verifier() -> None:
    blocking = Finding("S-17", "f" * 64, "high", "failed_authentication", _suppression())
    informational = Finding("S-18", "e" * 64, "low", "informational", _suppression())
    verifier = _Verifier(reject=True)

    decision = await _policy().evaluate(
        (informational, blocking),
        verifier,
        NOW,
        current_candidate=CURRENT_CANDIDATE,
    )

    assert decision.allowed is False
    assert decision.blockers == ("S-17",)
    assert verifier.calls == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"finding_id": ""},
        {"finding_fingerprint": "F" * 64},
        {"receipt_id": "receipt"},
        {"candidate_version": ""},
        {"candidate_commit": "A" * 40},
        {"issued_at": datetime(2026, 9, 7)},
        {"expires_at": "2026-09-08T00:00:00Z"},
        {"revoked_at": datetime(2026, 9, 7)},
    ],
)
def test_finding_suppression_rejects_invalid_closed_fields(changes: dict[str, object]) -> None:
    values: dict[str, object] = {
        "finding_id": "S-17",
        "finding_fingerprint": "f" * 64,
        "receipt_id": UUID(int=17),
        "candidate_version": "p1-r0",
        "candidate_commit": "a" * 40,
        "issued_at": NOW - timedelta(minutes=1),
        "expires_at": NOW + timedelta(days=1),
        "revoked_at": None,
    }

    with pytest.raises(ValueError, match="invalid security finding suppression"):
        FindingSuppression(**(values | changes))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "changes",
    [
        {"finding_id": ""},
        {"fingerprint": "F" * 64},
        {"severity": "urgent"},
        {"code": "INVALID-CODE"},
        {"suppression": object()},
    ],
)
def test_finding_rejects_invalid_closed_fields(changes: dict[str, object]) -> None:
    values: dict[str, object] = {
        "finding_id": "S-17",
        "fingerprint": "f" * 64,
        "severity": "high",
        "code": "failed_authentication",
        "suppression": None,
    }

    with pytest.raises(ValueError, match="invalid security finding"):
        Finding(**(values | changes))  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_security_policy_rejects_invalid_evaluation_boundaries() -> None:
    policy = _policy()
    verifier = _Verifier()
    with pytest.raises(TypeError, match="exact tuple"):
        await policy.evaluate([], verifier, NOW)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="verifier unavailable"):
        await policy.evaluate((), object(), NOW)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="time must be aware"):
        await policy.evaluate((), verifier, datetime(2026, 9, 7))
    assert (await policy.evaluate((), verifier)).allowed is True


def test_security_gate_helper_boundaries_reject_malformed_inputs() -> None:
    with pytest.raises(ValueError, match="must be an object"):
        security_gate._require_object([], label="fixture")
    with pytest.raises(ValueError, match="keys must be text"):
        security_gate._require_object({1: "value"}, label="fixture")
    with pytest.raises(ValueError, match="bounded list"):
        security_gate._require_list((), label="fixture", maximum=1)
    with pytest.raises(ValueError, match="bounded list"):
        security_gate._require_list([1, 2], label="fixture", maximum=1)
    with pytest.raises(ValueError, match="flow id"):
        security_gate._flow_id("invalid")


def test_checked_in_security_policy_is_strict_and_loadable() -> None:
    policy = _policy()

    assert policy.schema_version == "tuntun.security-policy.v1"
    assert policy.policy_version == "1.0"
    assert policy.action_policy_version == ActionRegistry.default().version == "phase1-v1"
    assert policy.maximum_suppression_days == 30
    inventory_ids = tuple(
        re.findall(
            r"^\| (DF-[A-Z0-9][A-Z0-9._-]*) \|",
            Path("docs/privacy/data-flow-inventory.md").read_text(encoding="utf-8"),
            flags=re.MULTILINE,
        )
    )
    assert policy.documented_flow_ids == inventory_ids


@pytest.mark.parametrize("target", ["schema", "policy"])
def test_security_policy_rejects_symlink_control_files(tmp_path: Path, target: str) -> None:
    schema = tmp_path / "policy.schema.json"
    policy = tmp_path / "policy.yaml"
    shutil.copyfile("security/policy-v1.schema.json", schema)
    shutil.copyfile("security/policy-v1.yaml", policy)
    selected = schema if target == "schema" else policy
    real = selected.with_suffix(selected.suffix + ".real")
    selected.rename(real)
    selected.symlink_to(real)

    with pytest.raises((PermissionError, TypeError, ValueError)):
        SecurityPolicy.load(schema, policy)


def test_security_policy_rejects_duplicate_yaml_keys(tmp_path: Path) -> None:
    schema = tmp_path / "policy.schema.json"
    policy = tmp_path / "policy.yaml"
    shutil.copyfile("security/policy-v1.schema.json", schema)
    policy.write_text(
        "schema_version: tuntun.security-policy.v1\nschema_version: tuntun.security-policy.v1\n",
        encoding="utf-8",
    )

    with pytest.raises((PermissionError, TypeError, ValueError)):
        SecurityPolicy.load(schema, policy)


def test_security_policy_rejects_group_writable_control(tmp_path: Path) -> None:
    schema = tmp_path / "policy.schema.json"
    policy = tmp_path / "policy.yaml"
    shutil.copyfile("security/policy-v1.schema.json", schema)
    shutil.copyfile("security/policy-v1.yaml", policy)
    policy.chmod(0o620)

    with pytest.raises((PermissionError, TypeError, ValueError)):
        SecurityPolicy.load(schema, policy)


@pytest.mark.parametrize(
    ("path", "max_bytes"),
    [
        ("not-a-path", 1),
        (Path("unused"), True),
        (Path("unused"), 0),
        (Path("unused"), 1_048_577),
    ],
)
def test_frozen_control_rejects_invalid_boundary_types_and_limits(
    path: object,
    max_bytes: object,
) -> None:
    with pytest.raises((TypeError, ValueError)):
        control_files.read_frozen_control(path, max_bytes=max_bytes)  # type: ignore[arg-type]


def test_control_json_rejects_non_boolean_canonical_flag_and_noncanonical_bytes() -> None:
    with pytest.raises(TypeError, match="canonical control flag"):
        control_files.parse_control_json_bytes(
            b"{}",
            max_bytes=16,
            require_canonical=1,  # type: ignore[arg-type]
        )
    with pytest.raises(ValueError, match="not canonical"):
        control_files.parse_control_json_bytes(
            b'{"b":1,"a":2}',
            max_bytes=32,
            require_canonical=True,
        )


@pytest.mark.parametrize("mutation", ["short_read", "trailing_read", "identity"])
def test_frozen_control_detects_descriptor_read_and_identity_changes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mutation: str,
) -> None:
    control = tmp_path / "control.json"
    _write_control(control, {"value": "bounded"})
    inode = control.stat().st_ino
    original_read = control_files.os.read
    original_identity = control_files._stable_identity

    if mutation in {"short_read", "trailing_read"}:
        target_reads = 0

        def changed_read(descriptor: int, size: int) -> bytes:
            nonlocal target_reads
            if control_files.os.fstat(descriptor).st_ino == inode:
                target_reads += 1
                if mutation == "short_read" and target_reads == 1:
                    return b""
                if mutation == "trailing_read" and size == 1:
                    return b"x"
            return original_read(descriptor, size)

        monkeypatch.setattr(control_files.os, "read", changed_read)
    else:
        identity_calls = 0

        def changed_identity(value: object) -> tuple[int, int, int, int, int, int]:
            nonlocal identity_calls
            identity_calls += 1
            result = original_identity(value)  # type: ignore[arg-type]
            if identity_calls == 2:
                return (*result[:-1], result[-1] + 1)
            return result

        monkeypatch.setattr(control_files, "_stable_identity", changed_identity)

    with pytest.raises(PermissionError, match="changed during read"):
        control_files.read_frozen_control(control, max_bytes=1_024)


@pytest.mark.parametrize(
    "mutation",
    ["schema_root", "policy_root", "invalid_schema", "invalid_policy"],
)
def test_security_policy_rejects_invalid_schema_and_policy_documents(
    tmp_path: Path,
    mutation: str,
) -> None:
    schema = tmp_path / "policy.schema.json"
    policy = tmp_path / "policy.yaml"
    shutil.copyfile("security/policy-v1.schema.json", schema)
    shutil.copyfile("security/policy-v1.yaml", policy)
    if mutation == "schema_root":
        schema.write_bytes(b"[]")
    elif mutation == "policy_root":
        policy.write_bytes(b"[]\n")
    elif mutation == "invalid_schema":
        schema.write_bytes(b'{"type":1}')
    else:
        policy.write_text("schema_version: tuntun.security-policy.v1\n", encoding="utf-8")
    schema.chmod(0o600)
    policy.chmod(0o600)

    with pytest.raises(ValueError):
        SecurityPolicy.load(schema, policy)


@pytest.mark.parametrize(
    "mutation",
    [
        "duplicate_schema_key",
        "yaml_alias",
        "yaml_explicit_tag",
        "overdeep_yaml",
        "oversized_policy",
        "change_during_read",
    ],
)
def test_security_policy_controls_are_bounded_strict_and_frozen(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mutation: str,
) -> None:
    schema = tmp_path / "policy.schema.json"
    policy = tmp_path / "policy.yaml"
    shutil.copyfile("security/policy-v1.schema.json", schema)
    shutil.copyfile("security/policy-v1.yaml", policy)
    schema.chmod(0o600)
    policy.chmod(0o600)

    if mutation == "duplicate_schema_key":
        schema.write_bytes(
            b'{"$schema":"https://json-schema.org/draft/2020-12/schema",'
            b'"$schema":"https://json-schema.org/draft/2020-12/schema"}'
        )
    elif mutation == "yaml_alias":
        policy.write_text(
            policy.read_text(encoding="utf-8").replace(
                'policy_version: "1.0"',
                'policy_version: &version "1.0"\nschema_version_copy: *version',
            ),
            encoding="utf-8",
        )
    elif mutation == "yaml_explicit_tag":
        policy.write_text(
            policy.read_text(encoding="utf-8").replace(
                'policy_version: "1.0"',
                'policy_version: !!str "1.0"',
            ),
            encoding="utf-8",
        )
    elif mutation == "overdeep_yaml":
        policy.write_text(
            "unknown: " + "[" * 33 + "0" + "]" * 33 + "\n",
            encoding="utf-8",
        )
    elif mutation == "oversized_policy":
        policy.write_bytes(b"#" * 65_537)
    else:
        replacement = policy.with_name("replacement.yaml")
        shutil.copyfile(policy, replacement)
        replacement.chmod(0o600)
        original = policy.with_name("original.yaml")
        identity = (policy.stat().st_dev, policy.stat().st_ino)
        original_read = control_files.os.read
        swapped = False

        def replacing_read(descriptor: int, size: int) -> bytes:
            nonlocal swapped
            chunk = original_read(descriptor, size)
            metadata = control_files.os.fstat(descriptor)
            if chunk and not swapped and (metadata.st_dev, metadata.st_ino) == identity:
                swapped = True
                policy.replace(original)
                replacement.replace(policy)
            return chunk

        monkeypatch.setattr(control_files.os, "read", replacing_read)

    schema.chmod(0o600)
    policy.chmod(0o600)
    with pytest.raises((PermissionError, TypeError, ValueError)):
        SecurityPolicy.load(schema, policy)


def test_finding_resource_uuid_is_stable_and_domain_separated() -> None:
    assert security_finding_resource_id("S-17") == security_finding_resource_id("S-17")
    assert security_finding_resource_id("S-17") != security_finding_resource_id("S-18")
    with pytest.raises(ValueError):
        security_finding_resource_id("")
    with pytest.raises(TypeError):
        security_finding_resource_id(17)  # type: ignore[arg-type]


def test_suppression_action_contract_pins_the_finding_resource_uuid() -> None:
    resource_id = action_contracts.security_finding_resource_id("S-17")
    values = {
        "proposal_id": UUID(int=30),
        "schema_version": "1.0",
        "action_name": "security.finding.suppress",
        "resource_type": "security_finding",
        "resource_id": resource_id,
        "parameters_commitment": Commitment(
            algorithm="HMAC-SHA-256",
            key_id="security-policy-v1",
            value_b64="A" * 43 + "=",
        ),
        "uncertainty_micros": 0,
        "expires_at": NOW + timedelta(minutes=5),
        "idempotency_key": UUID(int=31),
        "finding_id": "S-17",
        "finding_fingerprint": "f" * 64,
        "finding_code": "failed_authentication",
        "finding_severity": "high",
        "candidate_version": "p1-r0",
        "candidate_commit": "a" * 40,
        "security_policy_version": "1.0",
        "suppression_issued_at": NOW - timedelta(minutes=1),
        "suppression_expires_at": NOW + timedelta(days=1),
    }

    draft = action_contracts.SecurityFindingActionDraft.model_validate(values)

    assert draft.resource_id == security_finding_resource_id("S-17")
    with pytest.raises(ValidationError, match="finding resource"):
        action_contracts.SecurityFindingActionDraft.model_validate(
            values | {"resource_id": UUID(int=99)}
        )


@pytest.mark.asyncio
async def test_policy_rejects_duplicate_finding_ids_before_receipt_verification() -> None:
    first = Finding("S-17", "f" * 64, "high", "secret", _suppression())
    second = Finding("S-17", "e" * 64, "high", "secret", _suppression())

    with pytest.raises(ValueError, match="duplicate security finding id"):
        await _policy().evaluate(
            (first, second),
            _Verifier(),
            NOW,
            current_candidate=CURRENT_CANDIDATE,
        )


class _NonContextVerifier:
    async def verify(
        self,
        suppression: FindingSuppression,
        finding: Finding,
        policy_version: str,
        now: datetime,
    ) -> object:
        _ = (suppression, finding, policy_version, now)
        return object()


@pytest.mark.asyncio
async def test_non_context_receipt_verifier_result_blocks() -> None:
    finding = Finding("S-17", "f" * 64, "high", "secret", _suppression())

    decision = await _policy().evaluate(
        (finding,),
        _NonContextVerifier(),  # type: ignore[arg-type]
        NOW,
        current_candidate=CURRENT_CANDIDATE,
    )

    assert decision.allowed is False
    assert decision.blockers == ("S-17",)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "consumed_at",
    [NOW - timedelta(minutes=2), NOW + timedelta(seconds=1)],
)
async def test_receipt_consumption_outside_suppression_window_blocks(
    consumed_at: datetime,
) -> None:
    finding = Finding("S-17", "f" * 64, "high", "secret", _suppression())

    decision = await _policy().evaluate(
        (finding,),
        _Verifier(auth_changes={"consumed_at": consumed_at}),
        NOW,
        current_candidate=CURRENT_CANDIDATE,
    )

    assert decision.allowed is False
    assert decision.blockers == ("S-17",)


class _ArgumentRecordingVerifier(_Verifier):
    def __init__(self) -> None:
        super().__init__()
        self.arguments: tuple[FindingSuppression, Finding, str, datetime] | None = None

    async def verify(
        self,
        suppression: FindingSuppression,
        finding: Finding,
        policy_version: str,
        now: datetime,
    ) -> AuthContext:
        self.arguments = (suppression, finding, policy_version, now)
        return await super().verify(suppression, finding, policy_version, now)


@pytest.mark.asyncio
async def test_receipt_verifier_receives_exact_suppression_finding_policy_and_time() -> None:
    suppression = _suppression()
    finding = Finding("S-17", "f" * 64, "high", "secret", suppression)
    verifier = _ArgumentRecordingVerifier()

    decision = await _policy().evaluate(
        (finding,),
        verifier,
        NOW,
        current_candidate=CURRENT_CANDIDATE,
    )

    assert decision.allowed is True
    assert verifier.arguments == (suppression, finding, "1.0", NOW)


def _write_control(path: Path, value: dict[str, object]) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.write_bytes(canonical_mapping_bytes(value))
    path.chmod(0o600)


def _valid_findings() -> dict[str, object]:
    return {
        "schema_version": "tuntun.security-findings.v1",
        "policy_version": "1.0",
        "findings": [],
    }


def _valid_candidate_binding(
    *,
    candidate_version: str = "p1-r0",
    commit: str = "a" * 40,
) -> dict[str, object]:
    return {
        "schema_version": "tuntun.release-candidate-binding.v1",
        "candidate_version": candidate_version,
        "commit": commit,
        "source_date_epoch": 1_777_777_777,
        "installed_artifact_sha256": "c" * 64,
        "config_sha256": "d" * 64,
        "verification_monotonic_ns": 123_456,
    }


def _valid_flows() -> dict[str, object]:
    return {
        "schema_version": "tuntun.observed-network-surface.v1",
        "resolved_interface": "192.168.50.10",
        "lan_console": False,
        "listeners": [
            {"flow_id": "DF-03", "endpoint": "127.0.0.1:8787"},
            {"flow_id": "DF-01", "endpoint": "192.168.50.10:7443"},
        ],
        "egress": [],
        "observed_egress_phases": ["model_install", "provider_turn", "startup"],
        "documented_flow_ids": ["DF-01", "DF-03"],
        "covered_boundaries": [
            "reachy_hardware_daemon_edge",
            "lan_pairing_ssh",
            "mac_account_keychain_filesystem_process",
            "browser_admin_session",
            "sqlcipher_backup",
            "model_weights",
            "openai",
            "qwen_disabled",
            "prompts_model_outputs",
            "source_supply_chain_ci",
        ],
    }


def test_security_gate_cli_requires_zero_blockers_and_exact_observed_surface(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    findings = tmp_path / "controls" / "findings.json"
    flows = tmp_path / "controls" / "flows.json"
    _write_control(findings, _valid_findings())
    _write_control(flows, _valid_flows())

    result = main(
        (
            "--policy",
            "security/policy-v1.yaml",
            "--schema",
            "security/policy-v1.schema.json",
            "--findings",
            str(findings),
            "--flows",
            str(flows),
        )
    )

    assert result == 0
    assert capsys.readouterr().out == "security-gate: PASS\n"


def test_documented_direct_security_gate_command_executes(
    tmp_path: Path,
) -> None:
    findings = tmp_path / "controls" / "findings.json"
    flows = tmp_path / "controls" / "flows.json"
    _write_control(findings, _valid_findings())
    _write_control(flows, _valid_flows())
    root = Path(__file__).resolve().parents[2]

    completed = subprocess.run(
        (
            sys.executable,
            "scripts/security_gate.py",
            "--policy",
            "security/policy-v1.yaml",
            "--schema",
            "security/policy-v1.schema.json",
            "--findings",
            str(findings),
            "--flows",
            str(flows),
        ),
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )

    assert completed.returncode == 0, completed.stderr
    assert completed.stdout == "security-gate: PASS\n"


@pytest.mark.parametrize(
    "failure",
    [
        "finding",
        "unknown_flow",
        "undocumented_flow",
        "missing_boundary",
        "listener_surface",
    ],
)
def test_security_gate_cli_fails_closed_on_release_blockers(
    tmp_path: Path,
    failure: str,
) -> None:
    findings_value = _valid_findings()
    flows_value = _valid_flows()
    if failure == "finding":
        findings_value["findings"] = [
            {
                "finding_id": "S-17",
                "fingerprint": "f" * 64,
                "severity": "high",
                "code": "failed_authentication",
            }
        ]
    elif failure == "unknown_flow":
        flows_value["egress"] = [
            {
                "flow_id": "DF-99",
                "phase": "startup",
                "endpoint": "telemetry.example:443",
            }
        ]
        flows_value["documented_flow_ids"] = ["DF-01", "DF-03", "DF-99"]
    elif failure == "undocumented_flow":
        cast(list[dict[str, object]], flows_value["listeners"])[0]["flow_id"] = "DF-99"
        flows_value["documented_flow_ids"] = ["DF-01", "DF-99"]
    elif failure == "missing_boundary":
        flows_value["covered_boundaries"] = cast(
            list[str],
            flows_value["covered_boundaries"],
        )[:-1]
    else:
        cast(list[dict[str, object]], flows_value["listeners"])[1]["endpoint"] = (
            "192.168.50.11:7443"
        )
    findings = tmp_path / failure / "findings.json"
    flows = tmp_path / failure / "flows.json"
    _write_control(findings, findings_value)
    _write_control(flows, flows_value)

    result = main(
        (
            "--policy",
            "security/policy-v1.yaml",
            "--schema",
            "security/policy-v1.schema.json",
            "--findings",
            str(findings),
            "--flows",
            str(flows),
        )
    )

    assert result == 1


@pytest.mark.parametrize(
    "mutation",
    [
        "finding_version",
        "surface_version",
        "network_config",
        "listener_endpoint",
        "egress_record",
        "phase_type",
        "boundary_code",
    ],
)
def test_security_gate_cli_rejects_malformed_evidence_fields(
    tmp_path: Path,
    mutation: str,
) -> None:
    findings_value = _valid_findings()
    flows_value = _valid_flows()
    if mutation == "finding_version":
        findings_value["policy_version"] = "0.9"
    elif mutation == "surface_version":
        flows_value["schema_version"] = "tuntun.observed-network-surface.v2"
    elif mutation == "network_config":
        flows_value["lan_console"] = 1
    elif mutation == "listener_endpoint":
        cast(list[dict[str, object]], flows_value["listeners"])[0]["endpoint"] = 443
    elif mutation == "egress_record":
        flows_value["egress"] = [
            {
                "flow_id": "DF-04",
                "phase": "citation_preflight",
                "endpoint": "example.com:443",
            }
        ]
        cast(list[str], flows_value["documented_flow_ids"]).append("DF-04")
    elif mutation == "phase_type":
        flows_value["observed_egress_phases"] = ["model_install", "provider_turn", 1]
    else:
        cast(list[object], flows_value["covered_boundaries"])[0] = "INVALID-BOUNDARY"
    findings = tmp_path / mutation / "findings.json"
    flows = tmp_path / mutation / "flows.json"
    _write_control(findings, findings_value)
    _write_control(flows, flows_value)

    result = main(
        (
            "--policy",
            "security/policy-v1.yaml",
            "--schema",
            "security/policy-v1.schema.json",
            "--findings",
            str(findings),
            "--flows",
            str(flows),
        )
    )

    assert result == 2


def test_security_gate_cli_rejects_caller_authored_suppression(
    tmp_path: Path,
) -> None:
    findings_value = _valid_findings()
    findings_value["findings"] = [
        {
            "finding_id": "S-17",
            "fingerprint": "f" * 64,
            "severity": "high",
            "code": "failed_authentication",
            "suppression": {
                "receipt_id": "00000000-0000-0000-0000-000000000017",
                "expires_at": "2026-09-08T00:00:00Z",
            },
        }
    ]
    findings = tmp_path / "caller-suppression" / "findings.json"
    flows = tmp_path / "caller-suppression" / "flows.json"
    _write_control(findings, findings_value)
    _write_control(flows, _valid_flows())

    result = main(
        (
            "--policy",
            "security/policy-v1.yaml",
            "--schema",
            "security/policy-v1.schema.json",
            "--findings",
            str(findings),
            "--flows",
            str(flows),
        )
    )

    assert result == 2


class _LiveSuppressionVerifier:
    def __init__(self) -> None:
        self.calls = 0

    async def verify(
        self,
        suppression: FindingSuppression,
        finding: Finding,
        policy_version: str,
        now: datetime,
    ) -> AuthContext:
        self.calls += 1
        assert suppression.receipt_id is not None
        return _auth(finding, policy_version, consumed_at=now)


def test_security_gate_requires_candidate_binding_for_complete_suppression(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    current = datetime.now(UTC)
    findings_value = _valid_findings()
    findings_value["findings"] = [
        {
            "finding_id": "S-17",
            "fingerprint": "f" * 64,
            "severity": "high",
            "code": "failed_authentication",
            "suppression": {
                "receipt_id": "00000000-0000-0000-0000-000000000017",
                "candidate_version": "p1-r0",
                "candidate_commit": "a" * 40,
                "issued_at": (current - timedelta(minutes=1))
                .isoformat(timespec="microseconds")
                .replace("+00:00", "Z"),
                "expires_at": (current + timedelta(days=1))
                .isoformat(timespec="microseconds")
                .replace("+00:00", "Z"),
                "revoked_at": None,
            },
        }
    ]
    findings = tmp_path / "missing-candidate" / "findings.json"
    flows = tmp_path / "missing-candidate" / "flows.json"
    _write_control(findings, findings_value)
    _write_control(flows, _valid_flows())

    result = main(
        (
            "--policy",
            "security/policy-v1.yaml",
            "--schema",
            "security/policy-v1.schema.json",
            "--findings",
            str(findings),
            "--flows",
            str(flows),
        )
    )

    assert result == 2
    assert capsys.readouterr().err == "security-gate: INVALID\n"


def test_security_gate_rejects_old_candidate_suppression_before_receipt_verifier(
    tmp_path: Path,
) -> None:
    current = datetime.now(UTC)
    findings_value = _valid_findings()
    findings_value["findings"] = [
        {
            "finding_id": "S-17",
            "fingerprint": "f" * 64,
            "severity": "high",
            "code": "failed_authentication",
            "suppression": {
                "receipt_id": "00000000-0000-0000-0000-000000000017",
                "candidate_version": "p1-r0",
                "candidate_commit": "a" * 40,
                "issued_at": (current - timedelta(minutes=1))
                .isoformat(timespec="microseconds")
                .replace("+00:00", "Z"),
                "expires_at": (current + timedelta(days=1))
                .isoformat(timespec="microseconds")
                .replace("+00:00", "Z"),
                "revoked_at": None,
            },
        }
    ]
    findings = tmp_path / "candidate-replay" / "findings.json"
    flows = tmp_path / "candidate-replay" / "flows.json"
    candidate = tmp_path / "candidate-replay" / "candidate-binding.json"
    _write_control(findings, findings_value)
    _write_control(flows, _valid_flows())
    _write_control(
        candidate,
        _valid_candidate_binding(candidate_version="p1-r1", commit="b" * 40),
    )
    verifier = _LiveSuppressionVerifier()

    result = main(
        (
            "--policy",
            "security/policy-v1.yaml",
            "--schema",
            "security/policy-v1.schema.json",
            "--findings",
            str(findings),
            "--flows",
            str(flows),
            "--candidate-binding",
            str(candidate),
        ),
        receipt_verifier=verifier,
    )

    assert result == 2
    assert verifier.calls == 0


def test_security_gate_accepts_complete_current_suppression_with_injected_verifier(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    current = datetime.now(UTC)
    findings_value = _valid_findings()
    findings_value["findings"] = [
        {
            "finding_id": "S-17",
            "fingerprint": "f" * 64,
            "severity": "high",
            "code": "failed_authentication",
            "suppression": {
                "receipt_id": "00000000-0000-0000-0000-000000000017",
                "candidate_version": "p1-r0",
                "candidate_commit": "a" * 40,
                "issued_at": (current - timedelta(minutes=1))
                .isoformat(timespec="microseconds")
                .replace("+00:00", "Z"),
                "expires_at": (current + timedelta(days=1))
                .isoformat(timespec="microseconds")
                .replace("+00:00", "Z"),
                "revoked_at": None,
            },
        }
    ]
    findings = tmp_path / "complete-suppression" / "findings.json"
    flows = tmp_path / "complete-suppression" / "flows.json"
    candidate = tmp_path / "complete-suppression" / "candidate-binding.json"
    _write_control(findings, findings_value)
    _write_control(flows, _valid_flows())
    _write_control(candidate, _valid_candidate_binding())
    arguments = (
        "--policy",
        "security/policy-v1.yaml",
        "--schema",
        "security/policy-v1.schema.json",
        "--findings",
        str(findings),
        "--flows",
        str(flows),
        "--candidate-binding",
        str(candidate),
    )
    verifier = _LiveSuppressionVerifier()

    assert main(arguments, receipt_verifier=verifier) == 0
    assert capsys.readouterr().out == "security-gate: PASS\n"
    assert verifier.calls == 1


@pytest.mark.parametrize(
    "mutation",
    [
        "missing_phase_measurement",
        "duplicate_listener_endpoint",
        "duplicate_egress_endpoint",
    ],
)
def test_security_gate_cli_rejects_incomplete_or_ambiguous_network_evidence(
    tmp_path: Path,
    mutation: str,
) -> None:
    findings = tmp_path / mutation / "findings.json"
    flows = tmp_path / mutation / "flows.json"
    flows_value = _valid_flows()
    if mutation == "missing_phase_measurement":
        flows_value["observed_egress_phases"] = ["provider_turn", "model_install"]
    elif mutation == "duplicate_listener_endpoint":
        cast(list[object], flows_value["listeners"]).append(
            {"flow_id": "DF-03", "endpoint": "127.0.0.1:8787"}
        )
        cast(list[str], flows_value["documented_flow_ids"]).append("DF-03")
    else:
        flows_value["egress"] = [
            {
                "flow_id": "DF-04",
                "phase": "provider_turn",
                "endpoint": "api.openai.com:443",
            },
            {
                "flow_id": "DF-05",
                "phase": "provider_turn",
                "endpoint": "api.openai.com:443",
            },
        ]
        cast(list[str], flows_value["documented_flow_ids"]).extend(["DF-04", "DF-05"])
    _write_control(findings, _valid_findings())
    _write_control(flows, flows_value)

    result = main(
        (
            "--policy",
            "security/policy-v1.yaml",
            "--schema",
            "security/policy-v1.schema.json",
            "--findings",
            str(findings),
            "--flows",
            str(flows),
        )
    )

    assert result == 2
