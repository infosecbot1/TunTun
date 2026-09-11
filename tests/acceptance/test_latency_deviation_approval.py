from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
import rfc8785
from sqlalchemy.engine import Engine
from tuntun_contracts.actions import (
    ActionReceipt,
    LatencyDeviationActionDraft,
    latency_deviation_action_parameters,
)
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthenticationRequest,
    AuthenticationResponse,
)
from tuntun_core.services.actions.parameter_binding import ActionParameterBindingVerifier
from tuntun_core.services.actions.providers.external import external_service_action_parameters
from tuntun_core.services.actions.receipts import ActionReceiptValidator
from tuntun_core.services.auth.local import LocalCredentialBootstrapService
from tuntun_core.services.policy.action_registry import ActionRegistry

import scripts.evidence as evidence
from scripts.approve_latency_deviation import (
    LatencyDeviationApprovalRequest,
    PersistedLatencyDeviationApprovalService,
    PersistedLatencyDeviationReceiptVerifier,
    approve_latency_deviation,
)
from scripts.verify_soak_evidence import latency_deviation_parameters, verify_soaks
from tests.acceptance.test_soak_evidence import (
    COMMIT,
    NOW,
    VERSION,
    SignedKey,
    _schema,
    _sign_soak,
    _signed_key,
    _soak_payload,
)
from tests.integration.actions.test_external_execution import (
    _NOW as ACTION_NOW,
)
from tests.integration.actions.test_external_execution import (
    _OWNER_PASSKEY_SECRET,
    _build_environment,
    _seed_owner_authority,
)

_PARAMETER_ROOT = bytes(range(32))
_PARAMETER_KEY_ID = "action-parameters-root-test-v1"
_APPROVED_AT = ACTION_NOW + timedelta(seconds=30)
_EXPIRES_AT = ACTION_NOW + timedelta(days=7)


def test_approval_signs_only_after_reopening_persisted_owner_passkey_receipt(
    migrated_sqlcipher_engine: object,
    valid_latency_run: evidence.SignedEvidence,
    keys: dict[str, SignedKey],
) -> None:
    state = asyncio.run(
        _executed_latency_authority(
            migrated_sqlcipher_engine.engine,
            run=valid_latency_run.payload,
            release_notes_sha256="c" * 64,
            expires_at=_EXPIRES_AT,
        )
    )
    flow = _FixedReceiptFlow(state.receipt.receipt_id)
    service = PersistedLatencyDeviationApprovalService(
        action_flow=flow,
        receipt_verifier=state.verifier,
    )
    try:
        envelope = approve_latency_deviation(
            valid_latency_run.payload,
            release_notes_sha256="c" * 64,
            expires_at=_EXPIRES_AT,
            approval_service=service,
            signer=keys["latency_deviation"].signer,
            approved_at=_APPROVED_AT,
        )

        assert flow.calls == 1
        assert envelope.payload["auth_receipt_id"] == str(state.receipt.receipt_id)
        assert envelope.payload["auth_binding"] == state.proposal.validated.binding.model_dump(
            mode="json"
        )
    finally:
        state.verifier.close()


def test_latency_verifier_close_is_idempotent_and_fail_closed_after_close(
    migrated_sqlcipher_engine: object,
    valid_latency_run: evidence.SignedEvidence,
) -> None:
    state = asyncio.run(
        _executed_latency_authority(
            migrated_sqlcipher_engine.engine,
            run=valid_latency_run.payload,
            release_notes_sha256="c" * 64,
            expires_at=_EXPIRES_AT,
        )
    )

    state.verifier.close()
    state.verifier.close()

    with pytest.raises(PermissionError, match="latency deviation receipt"):
        state.verifier.verify_owner(
            state.receipt.receipt_id,
            state.proposal.validated.binding,
            _APPROVED_AT,
        )


def test_persisted_latency_adapter_rejects_replayed_or_missing_receipts(
    migrated_sqlcipher_engine: object,
    valid_latency_run: evidence.SignedEvidence,
    keys: dict[str, SignedKey],
) -> None:
    state = asyncio.run(
        _executed_latency_authority(
            migrated_sqlcipher_engine.engine,
            run=valid_latency_run.payload,
            release_notes_sha256="c" * 64,
            expires_at=_EXPIRES_AT,
        )
    )
    service = PersistedLatencyDeviationApprovalService(
        action_flow=_FixedReceiptFlow(state.receipt.receipt_id),
        receipt_verifier=state.verifier,
    )
    try:
        approve_latency_deviation(
            valid_latency_run.payload,
            release_notes_sha256="c" * 64,
            expires_at=_EXPIRES_AT,
            approval_service=service,
            signer=keys["latency_deviation"].signer,
            approved_at=_APPROVED_AT,
        )
        with pytest.raises(PermissionError, match="latency deviation receipt"):
            approve_latency_deviation(
                valid_latency_run.payload,
                release_notes_sha256="c" * 64,
                expires_at=_EXPIRES_AT,
                approval_service=service,
                signer=keys["latency_deviation"].signer,
                approved_at=_APPROVED_AT,
            )

        missing = PersistedLatencyDeviationApprovalService(
            action_flow=_FixedReceiptFlow(uuid4()),
            receipt_verifier=state.verifier,
        )
        with pytest.raises(PermissionError, match="latency deviation receipt"):
            approve_latency_deviation(
                valid_latency_run.payload,
                release_notes_sha256="c" * 64,
                expires_at=_EXPIRES_AT,
                approval_service=missing,
                signer=keys["latency_deviation"].signer,
                approved_at=_APPROVED_AT,
            )
    finally:
        state.verifier.close()


def test_persisted_latency_receipt_rejects_revoke_expiry_and_transplant(
    migrated_sqlcipher_engine: object,
    valid_latency_run: evidence.SignedEvidence,
    keys: dict[str, SignedKey],
    signer_registry: evidence.SignerRegistry,
) -> None:
    state = asyncio.run(
        _executed_latency_authority(
            migrated_sqlcipher_engine.engine,
            run=valid_latency_run.payload,
            release_notes_sha256="c" * 64,
            expires_at=_EXPIRES_AT,
        )
    )
    service = PersistedLatencyDeviationApprovalService(
        action_flow=_FixedReceiptFlow(state.receipt.receipt_id),
        receipt_verifier=state.verifier,
    )
    try:
        envelope = approve_latency_deviation(
            valid_latency_run.payload,
            release_notes_sha256="c" * 64,
            expires_at=_EXPIRES_AT,
            approval_service=service,
            signer=keys["latency_deviation"].signer,
            approved_at=_APPROVED_AT,
        )

        for mutation in (
            {"release_notes_sha256": "d" * 64},
            {"expires_at": _EXPIRES_AT + timedelta(days=1)},
        ):
            changed_state = asyncio.run(
                _executed_latency_authority(
                    migrated_sqlcipher_engine.engine,
                    run=valid_latency_run.payload,
                    release_notes_sha256=mutation.get("release_notes_sha256", "c" * 64),
                    expires_at=mutation.get("expires_at", _EXPIRES_AT),
                    seed_owner=False,
                )
            )
            try:
                changed_service = PersistedLatencyDeviationApprovalService(
                    action_flow=_FixedReceiptFlow(changed_state.receipt.receipt_id),
                    receipt_verifier=changed_state.verifier,
                )
                with pytest.raises(PermissionError, match="latency deviation receipt"):
                    approve_latency_deviation(
                        valid_latency_run.payload,
                        release_notes_sha256="c" * 64,
                        expires_at=_EXPIRES_AT,
                        approval_service=changed_service,
                        signer=keys["latency_deviation"].signer,
                        approved_at=_APPROVED_AT,
                    )
            finally:
                changed_state.verifier.close()

        other_run = _sign_soak(
            keys["soak_run"],
            {**_soak_payload("mixed_500_turns"), "first_audio_p95_ms": 4_001},
        )
        transplanted_state = asyncio.run(
            _executed_latency_authority(
                migrated_sqlcipher_engine.engine,
                run=other_run.payload,
                release_notes_sha256="c" * 64,
                expires_at=_EXPIRES_AT,
                seed_owner=False,
            )
        )
        try:
            transplanted_service = PersistedLatencyDeviationApprovalService(
                action_flow=_FixedReceiptFlow(transplanted_state.receipt.receipt_id),
                receipt_verifier=transplanted_state.verifier,
            )
            with pytest.raises(PermissionError, match="latency deviation receipt"):
                approve_latency_deviation(
                    valid_latency_run.payload,
                    release_notes_sha256="c" * 64,
                    expires_at=_EXPIRES_AT,
                    approval_service=transplanted_service,
                    signer=keys["latency_deviation"].signer,
                    approved_at=_APPROVED_AT,
                )
        finally:
            transplanted_state.verifier.close()

        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql("DELETE FROM current_owner_authority")
        decision = verify_soaks(
            (valid_latency_run, *_passing_other_runs(keys)),
            _schema("soak-evidence-v1.schema.json"),
            signer_registry,
            VERSION,
            COMMIT,
            NOW,
            {str(valid_latency_run.payload["run_id"]): envelope},
            state.verifier,
            _schema("latency-deviation-v1.schema.json"),
        )
        assert not decision.allowed
        assert "mixed_500_turns:latency_deviation" in decision.failures
    finally:
        state.verifier.close()


def test_latency_deviation_uses_one_canonical_parameter_set(
    valid_latency_run: evidence.SignedEvidence,
) -> None:
    request = LatencyDeviationApprovalRequest.from_run(
        valid_latency_run.payload,
        release_notes_sha256="c" * 64,
        expires_at=_EXPIRES_AT,
        approved_at=_APPROVED_AT,
    )
    draft = _latency_draft(request)
    payload = {
        "candidate_version": request.candidate_version,
        "candidate_commit": request.candidate_commit,
        "run_id": str(request.run_id),
        "metric": "first_audio_p95_ms",
        "observed_ms": request.observed_ms,
        "limit_ms": request.limit_ms,
        "release_notes_sha256": request.release_notes_sha256,
        "expires_at": request.action_parameters()["expires_at"],
    }

    expected = request.action_parameters()
    assert (
        latency_deviation_action_parameters(
            {
                "candidate_version": request.candidate_version,
                "candidate_commit": request.candidate_commit,
                "run_id": str(request.run_id),
                "metric": "first_audio_p95_ms",
                "observed_ms": request.observed_ms,
                "limit_ms": request.limit_ms,
                "release_notes_sha256": request.release_notes_sha256,
                "expires_at": request.action_parameters()["expires_at"],
            }
        )
        == expected
    )
    assert external_service_action_parameters(draft) == expected
    assert latency_deviation_parameters(payload) == expected


def test_latency_approval_cli_rejects_caller_supplied_receipts(
    tmp_path,
    valid_latency_run: evidence.SignedEvidence,
) -> None:
    run_path = tmp_path / "run.json"
    output_path = tmp_path / "deviation.json"
    run_path.write_bytes(evidence.canonical(valid_latency_run.model_dump(mode="json")))

    result = subprocess.run(
        [
            sys.executable,
            "scripts/approve_latency_deviation.py",
            "--run",
            str(run_path),
            "--release-notes-sha256",
            "c" * 64,
            "--auth-receipt-id",
            str(uuid4()),
            "--output",
            str(output_path),
        ],
        cwd=Path.cwd(),
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode != 0
    assert not output_path.exists()


def test_documented_latency_approval_cli_accepts_ceremony_shape_and_fails_closed(
    tmp_path: Path,
    valid_latency_run: evidence.SignedEvidence,
) -> None:
    failed_verification = tmp_path / "soak-verification.json"
    release_notes = tmp_path / "CHANGELOG.md"
    output_dir = tmp_path / "latency-deviations"
    failed_verification.write_bytes(
        evidence.canonical(
            {
                "schema_version": "tuntun.soak-verification.v1",
                "allowed": False,
                "candidate_version": VERSION,
                "candidate_commit": COMMIT,
                "failures": ["mixed_500_turns:latency_deviation"],
                "runs": [valid_latency_run.model_dump(mode="json")],
            },
        )
    )
    release_notes.write_text("Phase 1 preview notes\n", encoding="utf-8")
    env = os.environ.copy()
    env.pop("TUNTUN_RELEASE_CEREMONY_CONFIG", None)

    result = subprocess.run(
        [
            sys.executable,
            "scripts/approve_latency_deviation.py",
            "--failed-verification",
            str(failed_verification),
            "--version",
            VERSION,
            "--commit",
            COMMIT,
            "--release-notes",
            str(release_notes),
            "--signer-service",
            "tuntun.release.latency-deviation",
            "--output-dir",
            str(output_dir),
        ],
        cwd=Path.cwd(),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 2
    assert "usage:" not in result.stderr
    assert "configured" in result.stderr
    assert not output_dir.exists()


def test_documented_latency_approval_cli_executes_persisted_flow_and_writes_deviation(
    tmp_path: Path,
    migrated_sqlcipher_engine: object,
    valid_latency_run: evidence.SignedEvidence,
    keys: dict[str, SignedKey],
) -> None:
    from tests.acceptance.test_soak_thresholds import (
        _production_composition_config_for_keys,
        _registry_for_keys,
    )

    household_id, subject_id, session_id = _seed_owner_authority(migrated_sqlcipher_engine.engine)
    environment = _build_environment(
        migrated_sqlcipher_engine.engine,
        action_authorities_installed=True,
    )
    asyncio.run(_provision_owner_passkey(environment, household_id, subject_id))

    failed_verification = tmp_path / "soak-verification.json"
    release_notes = tmp_path / "CHANGELOG.md"
    output_dir = tmp_path / "latency-deviations"
    passkey_response = tmp_path / "owner-passkey.txt"
    registry_path = _registry_for_keys(tmp_path, keys)
    config_path = _production_composition_config_for_keys(
        tmp_path,
        keys,
        registry_path=registry_path,
        database_path=Path(str(migrated_sqlcipher_engine.engine.url.database)),
        passkey_response_path=passkey_response,
        household_id=household_id,
        subject_id=subject_id,
        session_id=session_id,
    )
    failed_verification.write_bytes(
        evidence.canonical(
            {
                "schema_version": "tuntun.soak-verification.v1",
                "allowed": False,
                "candidate_version": VERSION,
                "candidate_commit": COMMIT,
                "failures": ["mixed_500_turns:latency_deviation"],
                "runs": [valid_latency_run.model_dump(mode="json")],
            }
        )
    )
    release_notes.write_text("Phase 1 preview notes\n", encoding="utf-8")
    passkey_response.write_text(_OWNER_PASSKEY_SECRET, encoding="utf-8")
    env = os.environ.copy()
    env["TUNTUN_RELEASE_CEREMONY_CONFIG"] = str(config_path)

    result = subprocess.run(
        [
            sys.executable,
            "scripts/approve_latency_deviation.py",
            "--failed-verification",
            str(failed_verification),
            "--version",
            VERSION,
            "--commit",
            COMMIT,
            "--release-notes",
            str(release_notes),
            "--signer-service",
            "tuntun.release.latency-deviation",
            "--output-dir",
            str(output_dir),
        ],
        cwd=Path.cwd(),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    outputs = sorted(output_dir.glob("*.json"))
    assert len(outputs) == 1
    envelope = evidence.SignedEvidence.model_validate_json(outputs[0].read_bytes(), strict=True)
    registry = evidence.SignerRegistry.load(
        Path("security/schemas/evidence-signers-v1.schema.json"),
        registry_path,
    )
    opened = evidence.open_signed_evidence(
        envelope,
        _schema("latency-deviation-v1.schema.json"),
        registry,
        "latency_deviation",
        envelope.protected.signed_at + timedelta(minutes=5),
    )
    assert opened["run_id"] == valid_latency_run.payload["run_id"]
    assert opened["candidate_version"] == VERSION
    assert opened["candidate_commit"] == COMMIT
    assert opened["observed_ms"] == valid_latency_run.payload["first_audio_p95_ms"]

    run_paths: list[Path] = []
    for run in (valid_latency_run, *_passing_other_runs(keys)):
        path = tmp_path / f"{run.payload['kind']}.json"
        path.write_bytes(evidence.canonical(run.model_dump(mode="json")))
        run_paths.append(path)
    bundle_output = tmp_path / "soak-bundle.json"
    bundled = subprocess.run(
        [
            sys.executable,
            "scripts/verify_soak_evidence.py",
            "bundle",
            "--run-schema",
            "evals/reports/soak-evidence-v1.schema.json",
            "--bundle-schema",
            "evals/reports/soak-bundle-v1.schema.json",
            "--latency-deviation-schema",
            "evals/reports/latency-deviation-v1.schema.json",
            "--signer-registry",
            str(registry_path),
            "--signer-registry-schema",
            "security/schemas/evidence-signers-v1.schema.json",
            "--version",
            VERSION,
            "--commit",
            COMMIT,
            "--latency-deviation-dir",
            str(output_dir),
            "--bundle-signer-service",
            "tuntun.release.soak-bundle",
            "--bundle-output",
            str(bundle_output),
            str(run_paths[0]),
            str(run_paths[1]),
            str(run_paths[2]),
        ],
        cwd=Path.cwd(),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    assert bundled.returncode == 0, bundled.stderr
    bundle = evidence.SignedEvidence.model_validate_json(bundle_output.read_bytes(), strict=True)
    assert bundle.protected.purpose == "soak_bundle"
    assert bundle.payload["latency_deviation_sha256_by_run"] == {
        str(valid_latency_run.payload["run_id"]): evidence.signed_envelope_sha256(envelope)
    }


@pytest.fixture
def keys() -> dict[str, SignedKey]:
    return {
        "soak_run": _signed_key("soak-run-v1", "soak_run"),
        "soak_bundle": _signed_key("soak-bundle-v1", "soak_bundle"),
        "latency_deviation": _signed_key("latency-deviation-owner-v1", "latency_deviation"),
    }


@pytest.fixture
def signer_registry(tmp_path, keys: dict[str, SignedKey]) -> evidence.SignerRegistry:
    from tests.acceptance.test_soak_thresholds import _registry_for_keys

    return evidence.SignerRegistry.load(
        Path("security/schemas/evidence-signers-v1.schema.json"),
        _registry_for_keys(tmp_path, keys),
    )


@pytest.fixture
def valid_latency_run(keys: dict[str, SignedKey]) -> evidence.SignedEvidence:
    return _sign_soak(
        keys["soak_run"],
        {**_soak_payload("mixed_500_turns"), "first_audio_p95_ms": 4_001},
    )


@dataclass(slots=True)
class _FixedReceiptFlow:
    receipt_id: UUID
    calls: int = 0

    def execute_latency_deviation(self, request: LatencyDeviationApprovalRequest) -> UUID:
        assert request.action_name == "release.latency.accept"
        self.calls += 1
        return self.receipt_id


async def _executed_latency_authority(
    engine: Engine,
    *,
    run: dict[str, object],
    release_notes_sha256: str,
    expires_at: datetime,
    seed_owner: bool = True,
) -> SimpleNamespace:
    if seed_owner:
        household_id, subject_id, session_id = _seed_owner_authority(engine)
    else:
        household_id, subject_id, session_id = _current_owner(engine)
    environment = _build_environment(engine, action_authorities_installed=True)
    try:
        await LocalCredentialBootstrapService(environment.authentication).provision_credential(
            household_id=household_id,
            subject_id=subject_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
        context = ProposalContext(
            household_id=household_id,
            subject_id=subject_id,
            actor_subject_id=subject_id,
            session_id=session_id,
            turn_id=uuid4(),
        )
        request = LatencyDeviationApprovalRequest.from_run(
            run,
            release_notes_sha256=release_notes_sha256,
            expires_at=expires_at,
            approved_at=_APPROVED_AT,
        )
        draft = _latency_draft(request)
        async with environment.factory() as uow:
            source_receipt_id = await environment.source_receipts.issue_in_uow(
                uow,
                context,
                origin="local",
            )
            await uow.commit()
        environment.provenance.attach_local(
            draft,
            context,
            source_receipt_id=source_receipt_id,
            origin="local",
        )
        proposal = await environment.proposals.stage(draft, context)
        challenge = await environment.authentication.start(
            AuthenticationRequest(
                subject_id=subject_id,
                binding=proposal.validated.binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        grant = await environment.authentication.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=_OWNER_PASSKEY_SECRET,
                occurred_at=ACTION_NOW,
            )
        )
        receipt = ActionReceipt(
            receipt_id=uuid4(),
            proposal_id=proposal.proposal_id,
            household_id=household_id,
            action_name="release.latency.accept",
            resource_scope=proposal.validated.resource_scope,
            resource_id=proposal.validated.binding.resource_id,
            idempotency_key=proposal.validated.binding.idempotency_key,
            outcome="executed",
            reason_code="release.latency.accept.executed",
            occurred_at=_APPROVED_AT,
        )
        async with environment.factory() as uow:
            auth = await environment.authentication.consume_in_uow(
                uow,
                grant.grant_id,
                proposal.validated.binding,
            )
            assert auth.assurance is AssuranceLevel.PASSKEY_VERIFIED
            claim, created = await uow.action_execution_claims.claim(
                proposal_id=proposal.proposal_id,
                grant_id=grant.grant_id,
                provider_name="phase1_external_services",
                now=ACTION_NOW,
            )
            assert created is True
            claim = await uow.action_execution_claims.mark_sent(claim.claim_id, _APPROVED_AT)
            stored_receipt, inserted = await uow.action_receipts.add_or_get_exact(receipt)
            assert inserted is True
            await uow.action_execution_claims.mark_succeeded(
                claim.claim_id,
                stored_receipt.receipt_id,
                _APPROVED_AT,
            )
            await uow.action_proposals.mark_executed(
                proposal.proposal_id,
                stored_receipt.receipt_id,
            )
            await uow.commit()
        await environment.factory.aclose()
        verifier_environment = _build_environment(engine, action_authorities_installed=True)
        verifier = PersistedLatencyDeviationReceiptVerifier(
            uow_factory=verifier_environment.factory,
            proposals=verifier_environment.proposals,
            authentication=verifier_environment.authentication,
            parameter_verifier=ActionParameterBindingVerifier(
                _PARAMETER_ROOT,
                key_id=_PARAMETER_KEY_ID,
            ),
            receipt_validator=ActionReceiptValidator(),
            parameter_commitment_root=_PARAMETER_ROOT,
            parameter_commitment_key_id=_PARAMETER_KEY_ID,
            action_policy_version=ActionRegistry.default().version,
            current_candidate=(VERSION, COMMIT),
        )
        return SimpleNamespace(
            environment=verifier_environment,
            proposal=proposal,
            receipt=receipt,
            verifier=verifier,
        )
    except Exception:
        await environment.factory.aclose()
        raise


def _latency_draft(request: LatencyDeviationApprovalRequest) -> LatencyDeviationActionDraft:
    parameters = request.action_parameters()
    parameter_commitment = commit_private(
        _PARAMETER_ROOT,
        _PARAMETER_KEY_ID,
        "action.parameters",
        rfc8785.dumps(parameters),
    )
    return LatencyDeviationActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name="release.latency.accept",
        resource_type="soak_run",
        resource_id=request.run_id,
        parameters_commitment=parameter_commitment,
        uncertainty_micros=0,
        expires_at=request.expires_at,
        idempotency_key=uuid4(),
        candidate_version=request.candidate_version,
        candidate_commit=request.candidate_commit,
        run_id=request.run_id,
        metric="first_audio_p95_ms",
        observed_ms=request.observed_ms,
        limit_ms=request.limit_ms,
        release_notes_sha256=request.release_notes_sha256,
    )


async def _provision_owner_passkey(
    environment: object,
    household_id: UUID,
    subject_id: UUID,
) -> None:
    try:
        await LocalCredentialBootstrapService(environment.authentication).provision_credential(
            household_id=household_id,
            subject_id=subject_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
    finally:
        await environment.factory.aclose()


def _current_owner(engine: Engine) -> tuple[UUID, UUID, UUID]:
    with engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT s.household_id, s.id AS subject_id, sess.id AS session_id "
            "FROM subjects AS s "
            "JOIN current_owner_authority AS owner "
            "ON owner.household_id=s.household_id AND owner.subject_id=s.id "
            "JOIN sessions AS sess ON sess.household_id=s.household_id "
            "WHERE s.profile_class='owner' AND s.active=1 "
            "ORDER BY sess.opened_at DESC LIMIT 1"
        ).fetchone()
    mapping = getattr(row, "_mapping", None)
    if mapping is None:
        raise AssertionError("expected seeded owner")
    return (
        UUID(str(mapping["household_id"])),
        UUID(str(mapping["subject_id"])),
        UUID(str(mapping["session_id"])),
    )


def _passing_other_runs(keys: dict[str, SignedKey]) -> tuple[evidence.SignedEvidence, ...]:
    return (
        _sign_soak(keys["soak_run"], _soak_payload("representative_noise_8h")),
        _sign_soak(keys["soak_run"], _soak_payload("thermal_memory_8h")),
    )
