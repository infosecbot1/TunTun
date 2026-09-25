from __future__ import annotations

import asyncio
import base64
import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast
from uuid import UUID

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.services.policy.action_registry import ActionRegistry

from scripts.approve_p1r0 import (
    P1R0ApprovalRequest,
    P1R0ReceiptApproval,
    approve_p1r0,
)
from scripts.evidence import EvidenceSigner, SignerRecord, SignerRegistry, canonical
from scripts.release_evidence_gate import (
    ReleaseEvidenceError,
    VerificationDependencies,
    VerifiedEvidenceSet,
)
from scripts.verify_p1r0 import (
    P1R0BindingContext,
    P1R0Decision,
    build_p1r0_binding,
    verify_p1r0,
)

NOW = datetime(2026, 9, 11, 8, 0, tzinfo=UTC)
APPROVED_AT = NOW - timedelta(minutes=1)
STARTED_AT = APPROVED_AT
EXPIRES_AT = NOW + timedelta(minutes=4)
VERSION = "0.1.0-beta.1"
COMMIT = "a" * 40
OWNER = UUID("10000000-0000-4000-8000-000000000001")
HOUSEHOLD = UUID("20000000-0000-4000-8000-000000000001")
SESSION = UUID("30000000-0000-4000-8000-000000000001")
RECEIPT = UUID("40000000-0000-4000-8000-000000000001")
GRANT = UUID("50000000-0000-4000-8000-000000000001")
HASHES = {
    "acceptance_report_sha256": "b" * 64,
    "security_evidence_sha256": "c" * 64,
    "soak_evidence_sha256": "d" * 64,
    "family_trial_sha256": "e" * 64,
}


class _Clock:
    def now(self) -> datetime:
        return NOW


class _CountingSigner:
    def __init__(self) -> None:
        self.key_id = "p1r0-approval-owner-v1"
        self.purpose = "p1r0_approval"
        self.calls = 0
        self._delegate = EvidenceSigner(
            self.key_id,
            self.purpose,
            Ed25519PrivateKey.from_private_bytes(bytes([7]) * 32),
            _Clock(),
        )

    def sign(self, payload: dict[str, Any]) -> object:
        self.calls += 1
        return self._delegate.sign(payload)


class _ReceiptVerifier:
    def __init__(
        self,
        *,
        reject: bool = False,
        wrong_binding: bool = False,
        cancelled: bool = False,
        wrong_subject: bool = False,
        wrong_consumed_at: bool = False,
    ) -> None:
        self.reject = reject
        self.wrong_binding = wrong_binding
        self.cancelled = cancelled
        self.wrong_subject = wrong_subject
        self.wrong_consumed_at = wrong_consumed_at
        self.commitment_calls: list[tuple[str, dict[str, Any]]] = []
        self.calls: list[tuple[UUID, ActionBinding, datetime]] = []

    def commitment(self, purpose: str, parameters: dict[str, Any]) -> Commitment:
        self.commitment_calls.append((purpose, parameters))
        assert purpose in {"release.p1r0", "release.p1r0.evidence"}
        assert parameters
        marker = b"p" if purpose == "release.p1r0" else b"e"
        return Commitment(
            algorithm="HMAC-SHA-256",
            key_id="p1r0-test-key-v1",
            value_b64=base64.b64encode(marker * 32).decode("ascii"),
        )

    async def verify(
        self,
        receipt_id: UUID,
        expected_binding: ActionBinding,
        approved_at: datetime,
    ) -> AuthContext:
        self.calls.append((receipt_id, expected_binding, approved_at))
        if self.cancelled:
            raise asyncio.CancelledError
        if self.reject:
            raise PermissionError("denied")
        binding = expected_binding
        if self.wrong_binding:
            binding = binding.model_copy(
                update={"idempotency_key": UUID("60000000-0000-4000-8000-000000000001")}
            )
        return AuthContext(
            grant_id=GRANT,
            subject_id=UUID("10000000-0000-4000-8000-000000000002")
            if self.wrong_subject
            else OWNER,
            binding=binding,
            assurance=AssuranceLevel.PASSKEY_VERIFIED,
            assurance_source="passkey",
            consumed_at=(approved_at + timedelta(seconds=1))
            if self.wrong_consumed_at
            else approved_at,
        )


class _ApprovalService(_ReceiptVerifier):
    def __init__(self, *, substitute_binding: bool = False) -> None:
        super().__init__()
        self.substitute_binding = substitute_binding
        self.approval_calls: list[tuple[P1R0ApprovalRequest, ActionBinding]] = []

    async def approve(
        self,
        request: P1R0ApprovalRequest,
        expected_binding: ActionBinding,
    ) -> P1R0ReceiptApproval:
        self.approval_calls.append((request, expected_binding))
        binding = expected_binding
        if self.substitute_binding:
            binding = binding.model_copy(
                update={"idempotency_key": UUID("60000000-0000-4000-8000-000000000001")}
            )
        auth = AuthContext(
            grant_id=GRANT,
            subject_id=OWNER,
            binding=binding,
            assurance=AssuranceLevel.PASSKEY_VERIFIED,
            assurance_source="passkey",
            consumed_at=APPROVED_AT,
        )
        return P1R0ReceiptApproval(RECEIPT, binding, auth)


def _context() -> P1R0BindingContext:
    return P1R0BindingContext(
        household_id=HOUSEHOLD,
        policy_version=ActionRegistry.default().version,
        owner_session_id=SESSION,
        owner_subject_id=OWNER,
    )


def _schema() -> dict[str, Any]:
    path = Path(__file__).resolve().parents[2] / "evals/reports/p1r0-approval-v1.schema.json"
    return json.loads(path.read_text())


def test_p1r0_schema_requires_bounded_action_policy_version() -> None:
    policy = _schema()["$defs"]["actionBinding"]["properties"]["policy_version"]

    assert policy["pattern"] == "^[A-Za-z0-9][A-Za-z0-9._+-]{0,127}$"


def _registry() -> SignerRegistry:
    private = Ed25519PrivateKey.from_private_bytes(bytes([7]) * 32)
    public = private.public_key()
    material = public.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return SignerRegistry(
        {
            "p1r0-approval-owner-v1": SignerRecord(
                key_id="p1r0-approval-owner-v1",
                algorithm="Ed25519",
                public_key=public,
                public_key_bytes=material,
                key_role="owner",
                purposes=frozenset({"p1r0_approval"}),
                not_before=NOW - timedelta(days=1),
                not_after=NOW + timedelta(days=1),
                revoked_at=None,
            )
        }
    )


def _envelope(
    verifier: _ReceiptVerifier,
    *,
    hashes: dict[str, str] | None = None,
    context: P1R0BindingContext | None = None,
    updates: dict[str, Any] | None = None,
) -> object:
    selected_hashes = HASHES if hashes is None else hashes
    selected_context = _context() if context is None else context
    binding = build_p1r0_binding(
        VERSION,
        COMMIT,
        selected_hashes,
        selected_context,
        verifier,
        expires_at=EXPIRES_AT,
    )
    payload: dict[str, Any] = {
        "schema_version": "tuntun.p1r0-approval.v1",
        "decision": "approve",
        "candidate_version": VERSION,
        "candidate_commit": COMMIT,
        **selected_hashes,
        "approved_at": APPROVED_AT.isoformat().replace("+00:00", "Z"),
        "expires_at": EXPIRES_AT.isoformat().replace("+00:00", "Z"),
        "auth_receipt_id": str(RECEIPT),
        "auth_binding": binding.model_dump(mode="json"),
    }
    payload.update(updates or {})
    return EvidenceSigner(
        "p1r0-approval-owner-v1",
        "p1r0_approval",
        Ed25519PrivateKey.from_private_bytes(bytes([7]) * 32),
        _Clock(),
    ).sign(payload)


async def _verify(envelope: object, verifier: _ReceiptVerifier) -> P1R0Decision:
    return await verify_p1r0(
        envelope,
        _schema(),
        _registry(),
        HASHES,
        VERSION,
        COMMIT,
        NOW,
        verifier,
        _context(),
    )


@pytest.mark.asyncio
async def test_valid_p1r0_reconstructs_binding_and_reopens_consumed_owner_passkey() -> None:
    verifier = _ReceiptVerifier()
    envelope = _envelope(verifier)

    decision = await _verify(envelope, verifier)

    assert decision == P1R0Decision(True, (), VERSION, COMMIT, HASHES)
    assert len(verifier.calls) == 1
    assert verifier.calls[0][0] == RECEIPT


@pytest.mark.asyncio
@pytest.mark.parametrize("wrong_binding", (False, True))
async def test_denied_or_wrong_passkey_receipt_fails_closed(wrong_binding: bool) -> None:
    verifier = _ReceiptVerifier(reject=not wrong_binding, wrong_binding=wrong_binding)

    decision = await _verify(_envelope(verifier), verifier)

    assert decision.allowed is False
    assert decision.failures == ("passkey_receipt",)


@pytest.mark.asyncio
async def test_release_hash_transplant_is_rejected_before_passkey_use() -> None:
    verifier = _ReceiptVerifier()
    envelope = _envelope(verifier, updates={"soak_evidence_sha256": "f" * 64})
    commitment_calls = len(verifier.commitment_calls)

    decision = await _verify(envelope, verifier)

    assert decision.allowed is False
    assert "soak_evidence_sha256" in decision.failures
    assert len(verifier.commitment_calls) == commitment_calls
    assert verifier.calls == []


@pytest.mark.asyncio
async def test_auth_binding_for_another_release_commit_is_rejected() -> None:
    verifier = _ReceiptVerifier()
    other = build_p1r0_binding(
        VERSION,
        "f" * 40,
        HASHES,
        _context(),
        verifier,
        expires_at=EXPIRES_AT,
    )
    envelope = _envelope(verifier, updates={"auth_binding": other.model_dump(mode="json")})

    decision = await _verify(envelope, verifier)

    assert decision.allowed is False
    assert "auth_binding" in decision.failures
    assert verifier.calls == []


@pytest.mark.asyncio
async def test_embedded_signature_verified_field_is_schema_rejected() -> None:
    verifier = _ReceiptVerifier()
    envelope = _envelope(verifier, updates={"signature_verified": True})

    decision = await _verify(envelope, verifier)

    assert decision == P1R0Decision(False, ("approval_envelope",))
    assert verifier.calls == []


@pytest.mark.asyncio
async def test_approval_time_after_envelope_signature_is_rejected() -> None:
    verifier = _ReceiptVerifier()
    future = (NOW + timedelta(seconds=1)).isoformat().replace("+00:00", "Z")
    envelope = _envelope(verifier, updates={"approved_at": future})
    commitment_calls = len(verifier.commitment_calls)

    decision = await _verify(envelope, verifier)

    assert decision.allowed is False
    assert "approval_time" in decision.failures
    assert len(verifier.commitment_calls) == commitment_calls
    assert verifier.calls == []


@pytest.mark.asyncio
async def test_passkey_verifier_cancellation_is_preserved() -> None:
    verifier = _ReceiptVerifier(cancelled=True)

    with pytest.raises(asyncio.CancelledError):
        await _verify(_envelope(verifier), verifier)


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ("subject", "consumed_at"))
async def test_passkey_receipt_must_return_exact_owner_and_consumption_time(fault: str) -> None:
    verifier = _ReceiptVerifier(
        wrong_subject=fault == "subject",
        wrong_consumed_at=fault == "consumed_at",
    )

    decision = await _verify(_envelope(verifier), verifier)

    assert decision.allowed is False
    assert decision.failures == ("passkey_receipt",)


def test_binding_ids_are_deterministic_but_release_specific() -> None:
    verifier = _ReceiptVerifier()
    first = build_p1r0_binding(VERSION, COMMIT, HASHES, _context(), verifier, expires_at=EXPIRES_AT)
    repeat = build_p1r0_binding(
        VERSION,
        COMMIT,
        dict(reversed(tuple(HASHES.items()))),
        _context(),
        verifier,
        expires_at=EXPIRES_AT,
    )
    changed = build_p1r0_binding(
        VERSION,
        "f" * 40,
        HASHES,
        _context(),
        verifier,
        expires_at=EXPIRES_AT,
    )

    assert first == repeat
    assert first.proposal_id != changed.proposal_id
    assert first.resource_id != changed.resource_id


def test_p1r0_parameter_commitment_matches_foundation_external_action_shape() -> None:
    verifier = _ReceiptVerifier()

    build_p1r0_binding(
        VERSION,
        COMMIT,
        HASHES,
        _context(),
        verifier,
        expires_at=EXPIRES_AT,
    )

    assert verifier.commitment_calls[0] == (
        "release.p1r0.evidence",
        dict(sorted(HASHES.items())),
    )
    assert verifier.commitment_calls[1] == (
        "release.p1r0",
        {
            "candidate_commit": COMMIT,
            "candidate_version": VERSION,
            "evidence_commitment": {
                "algorithm": "HMAC-SHA-256",
                "key_id": "p1r0-test-key-v1",
                "value_b64": base64.b64encode(b"e" * 32).decode("ascii"),
            },
            "expires_at": EXPIRES_AT.isoformat().replace("+00:00", "Z"),
        },
    )


def test_approval_request_accepts_hash_agile_commit_and_rejects_bad_version() -> None:
    request = P1R0ApprovalRequest(
        candidate_version=VERSION,
        candidate_commit="a" * 64,
        evidence_hashes=HASHES,
        expires_at=EXPIRES_AT,
    )

    assert request.candidate_commit == "a" * 64
    with pytest.raises(ValueError, match="request"):
        P1R0ApprovalRequest(
            candidate_version="bad version",
            candidate_commit=COMMIT,
            evidence_hashes=HASHES,
            expires_at=EXPIRES_AT,
        )


@pytest.mark.asyncio
async def test_missing_receipt_verifier_method_fails_closed() -> None:
    envelope = _envelope(_ReceiptVerifier())

    decision = await verify_p1r0(
        envelope,
        _schema(),
        _registry(),
        HASHES,
        VERSION,
        COMMIT,
        NOW,
        cast(Any, object()),
        _context(),
    )

    assert decision.allowed is False
    assert decision.failures == ("auth_binding",)


def test_p1r0_schema_and_binding_include_explicit_action_expiry() -> None:
    verifier = _ReceiptVerifier()
    schema = _schema()
    first = build_p1r0_binding(
        VERSION,
        COMMIT,
        HASHES,
        _context(),
        verifier,
        expires_at=EXPIRES_AT,
    )
    changed = build_p1r0_binding(
        VERSION,
        COMMIT,
        HASHES,
        _context(),
        verifier,
        expires_at=EXPIRES_AT + timedelta(seconds=1),
    )

    assert "expires_at" in schema["required"]
    assert first.proposal_id != changed.proposal_id


@pytest.mark.asyncio
async def test_approval_verifies_exact_evidence_before_owner_passkey_and_round_trips(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from scripts import approve_p1r0 as module

    verified = _verified_evidence()
    gate_calls: list[tuple[object, ...]] = []

    async def verified_gate(*args: object, **kwargs: object) -> VerifiedEvidenceSet:
        gate_calls.append((*args, kwargs))
        return verified

    monkeypatch.setattr(module, "verify_evidence_set_async", verified_gate, raising=False)
    monkeypatch.setattr(
        module,
        "verify_evidence_set",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("synchronous evidence gate must not be used")
        ),
        raising=False,
    )
    service = _ApprovalService()
    signer = _CountingSigner()

    envelope = await approve_p1r0(
        {
            role: Path(f"{role}.json")
            for role in ("security", "acceptance", "soak_bundle", "family_trial")
        },
        {"p1r0_approval": _schema()},
        _registry(),
        version=VERSION,
        commit=COMMIT,
        now=STARTED_AT,
        expires_at=EXPIRES_AT,
        verification_dependencies=cast(VerificationDependencies, object()),
        binding_context=_context(),
        approval_service=service,
        signer=signer,
    )

    assert len(gate_calls) == 1
    assert len(service.approval_calls) == 1
    assert len(service.calls) == 2
    assert envelope.payload["approved_at"] == APPROVED_AT.isoformat().replace("+00:00", "Z")
    assert envelope.payload["expires_at"] == EXPIRES_AT.isoformat().replace("+00:00", "Z")
    assert envelope.payload["auth_receipt_id"] == str(RECEIPT)
    decision = await verify_p1r0(
        envelope,
        _schema(),
        _registry(),
        HASHES,
        VERSION,
        COMMIT,
        NOW,
        service,
        _context(),
    )
    assert decision.allowed


@pytest.mark.asyncio
async def test_failed_evidence_gate_never_offers_passkey_or_signs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from scripts import approve_p1r0 as module

    async def failed_gate(*args: object, **kwargs: object) -> VerifiedEvidenceSet:
        del args, kwargs
        raise ReleaseEvidenceError("family_trial semantic gate rejected")

    monkeypatch.setattr(module, "verify_evidence_set_async", failed_gate, raising=False)
    monkeypatch.setattr(
        module,
        "verify_evidence_set",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("synchronous evidence gate must not be used")
        ),
        raising=False,
    )
    service = _ApprovalService()
    signer = _CountingSigner()

    with pytest.raises(ReleaseEvidenceError, match="family_trial"):
        await approve_p1r0(
            {
                role: Path(f"{role}.json")
                for role in ("security", "acceptance", "soak_bundle", "family_trial")
            },
            {"p1r0_approval": _schema()},
            _registry(),
            version=VERSION,
            commit=COMMIT,
            now=STARTED_AT,
            expires_at=EXPIRES_AT,
            verification_dependencies=cast(VerificationDependencies, object()),
            binding_context=_context(),
            approval_service=service,
            signer=signer,
        )

    assert service.approval_calls == []
    assert signer.calls == 0


@pytest.mark.asyncio
async def test_cancelled_evidence_gate_never_offers_passkey_or_signs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from scripts import approve_p1r0 as module

    async def cancelled_gate(*_args: object, **_kwargs: object) -> VerifiedEvidenceSet:
        raise asyncio.CancelledError

    monkeypatch.setattr(module, "verify_evidence_set_async", cancelled_gate)
    service = _ApprovalService()
    signer = _CountingSigner()

    with pytest.raises(asyncio.CancelledError):
        await approve_p1r0(
            {
                role: Path(f"{role}.json")
                for role in ("security", "acceptance", "soak_bundle", "family_trial")
            },
            {"p1r0_approval": _schema()},
            _registry(),
            version=VERSION,
            commit=COMMIT,
            now=STARTED_AT,
            expires_at=EXPIRES_AT,
            verification_dependencies=cast(VerificationDependencies, object()),
            binding_context=_context(),
            approval_service=service,
            signer=signer,
        )

    assert service.approval_calls == []
    assert signer.calls == 0


@pytest.mark.asyncio
async def test_unreopenable_persisted_receipt_blocks_before_signing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from scripts import approve_p1r0 as module

    async def verified_gate(*_args: object, **_kwargs: object) -> VerifiedEvidenceSet:
        return _verified_evidence()

    monkeypatch.setattr(module, "verify_evidence_set_async", verified_gate, raising=False)
    monkeypatch.setattr(
        module,
        "verify_evidence_set",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("synchronous evidence gate must not be used")
        ),
        raising=False,
    )
    service = _ApprovalService()
    service.reject = True
    signer = _CountingSigner()

    with pytest.raises(PermissionError, match="receipt"):
        await approve_p1r0(
            {
                role: Path(f"{role}.json")
                for role in ("security", "acceptance", "soak_bundle", "family_trial")
            },
            {"p1r0_approval": _schema()},
            _registry(),
            version=VERSION,
            commit=COMMIT,
            now=STARTED_AT,
            expires_at=EXPIRES_AT,
            verification_dependencies=cast(VerificationDependencies, object()),
            binding_context=_context(),
            approval_service=service,
            signer=signer,
        )

    assert len(service.approval_calls) == 1
    assert len(service.calls) == 1
    assert signer.calls == 0


@pytest.mark.asyncio
async def test_approval_rejects_substituted_persisted_binding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from scripts import approve_p1r0 as module

    async def verified_gate(*_args: object, **_kwargs: object) -> VerifiedEvidenceSet:
        return _verified_evidence()

    monkeypatch.setattr(module, "verify_evidence_set_async", verified_gate, raising=False)
    monkeypatch.setattr(
        module,
        "verify_evidence_set",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("synchronous evidence gate must not be used")
        ),
        raising=False,
    )
    service = _ApprovalService(substitute_binding=True)
    signer = EvidenceSigner(
        "p1r0-approval-owner-v1",
        "p1r0_approval",
        Ed25519PrivateKey.from_private_bytes(bytes([7]) * 32),
        _Clock(),
    )

    with pytest.raises(PermissionError, match="receipt"):
        await approve_p1r0(
            {
                role: Path(f"{role}.json")
                for role in ("security", "acceptance", "soak_bundle", "family_trial")
            },
            {"p1r0_approval": _schema()},
            _registry(),
            version=VERSION,
            commit=COMMIT,
            now=STARTED_AT,
            expires_at=EXPIRES_AT,
            verification_dependencies=cast(VerificationDependencies, object()),
            binding_context=_context(),
            approval_service=service,
            signer=signer,
        )


def _verified_evidence() -> VerifiedEvidenceSet:
    return VerifiedEvidenceSet(
        version=VERSION,
        commit=COMMIT,
        evidence_hashes=HASHES,
        security={},
        acceptance={},
        artifact_inventory={},
        frozen_component_hashes={},
        qualification_manifest_sha256="f" * 64,
    )


@pytest.mark.parametrize(
    ("updates", "message"),
    (
        ({"household_id": UUID(int=0)}, "context"),
        ({"owner_session_id": UUID(int=0)}, "context"),
        ({"owner_subject_id": UUID(int=0)}, "context"),
        ({"policy_version": "-phase1-v1"}, "context"),
    ),
)
def test_p1r0_binding_context_rejects_nil_authorities_and_malformed_policy(
    updates: dict[str, Any], message: str
) -> None:
    values: dict[str, Any] = {
        "household_id": HOUSEHOLD,
        "policy_version": ActionRegistry.default().version,
        "owner_session_id": SESSION,
        "owner_subject_id": OWNER,
        **updates,
    }

    with pytest.raises(ValueError, match=message):
        P1R0BindingContext(**values)


def test_documented_p1r0_cli_fails_closed_without_production_config(tmp_path: Path) -> None:
    env = os.environ.copy()
    env.pop("TUNTUN_RELEASE_CEREMONY_CONFIG", None)
    output = tmp_path / "p1r0.json"

    result = subprocess.run(
        [
            sys.executable,
            "scripts/approve_p1r0.py",
            "--version",
            VERSION,
            "--commit",
            COMMIT,
            "--security",
            "security.json",
            "--acceptance",
            "acceptance.json",
            "--soak-bundle",
            "soak.json",
            "--trial",
            "trial.json",
            "--evidence-schema-paths",
            "schema-paths.json",
            "--evidence-schema-paths-schema",
            "schema-paths-schema.json",
            "--signer-registry",
            "signers.json",
            "--signer-registry-schema",
            "signers-schema.json",
            "--signer-service",
            "tuntun.release.p1r0",
            "--decision",
            "approve",
            "--output",
            str(output),
        ],
        cwd=Path.cwd(),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 2
    assert "configured" in result.stderr
    assert not output.exists()


def test_checked_in_evidence_schema_path_registry_is_closed_and_loadable() -> None:
    from scripts.evidence_schema_paths import (
        EVIDENCE_SCHEMA_ROLES,
        load_evidence_schema_paths,
    )

    paths = load_evidence_schema_paths(
        Path("release/evidence-schema-paths-v1.json"),
        Path("release/schemas/evidence-schema-paths-v1.schema.json"),
    )

    assert set(paths) == EVIDENCE_SCHEMA_ROLES
    assert all(path.is_file() for path in paths.values())


def test_evidence_schema_path_registry_rejects_parent_traversal(tmp_path: Path) -> None:
    from scripts.evidence_schema_paths import load_evidence_schema_paths

    schema = Path("release/schemas/evidence-schema-paths-v1.schema.json")
    value = json.loads(Path("release/evidence-schema-paths-v1.json").read_bytes())
    security = next(row for row in value["schemas"] if row["role"] == "security")
    security["path"] = "../security-evidence-v1.schema.json"
    registry = tmp_path / "schema-paths.json"
    registry.write_bytes(canonical(value))

    with pytest.raises(ValueError, match="schema path registry"):
        load_evidence_schema_paths(registry, schema)


@pytest.mark.parametrize("mutation", ("hash_drift", "pending", "duplicate_role"))
def test_evidence_schema_path_registry_rejects_untrusted_rows(
    tmp_path: Path,
    mutation: str,
) -> None:
    from scripts.evidence_schema_paths import load_evidence_schema_paths

    schema = Path("release/schemas/evidence-schema-paths-v1.schema.json")
    value = json.loads(Path("release/evidence-schema-paths-v1.json").read_bytes())
    security = next(row for row in value["schemas"] if row["role"] == "security")
    if mutation == "hash_drift":
        security["sha256"] = "0" * 64
    elif mutation == "pending":
        security.clear()
        security.update(
            {
                "path": "security/schemas/security-evidence-v1.schema.json",
                "pending_on": "Task8 integration",
                "role": "security",
                "status": "pending_task8",
            }
        )
    elif mutation == "duplicate_role":
        security["role"] = "acceptance"
    else:  # pragma: no cover - parametrization is closed above
        raise AssertionError(mutation)
    registry = tmp_path / f"schema-paths-{mutation}.json"
    registry.write_bytes(canonical(value))

    with pytest.raises(ValueError, match="schema path registry"):
        load_evidence_schema_paths(registry, schema)
