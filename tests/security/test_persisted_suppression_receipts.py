from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
import rfc8785
from alembic import command
from alembic.config import Config
from tuntun_contracts.actions import (
    ActionReceipt,
    SecurityFindingActionDraft,
    security_finding_resource_id,
)
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthenticationRequest,
    AuthenticationResponse,
)
from tuntun_core.adapters.keychain.provider import InMemorySecretProvider
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.bootstrap.action_memory import build_sqlcipher_action_memory_runtime
from tuntun_core.bootstrap.container import (
    build_task1_identity_container,
)
from tuntun_core.services.actions.parameter_binding import ActionParameterBindingVerifier
from tuntun_core.services.actions.receipts import ActionReceiptValidator
from tuntun_core.services.auth.local import LocalCredentialBootstrapService
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
from tuntun_core.services.storage_time import utc_storage

from scripts.security_gate import (
    Finding,
    FindingSuppression,
    PersistedSuppressionReceiptVerifier,
    ReleaseCandidateBinding,
    main,
)
from tests.fixtures.owner_lockout_custody import owner_original
from tests.identity_support import (
    build_test_task1_accounting_factory,
    task1_test_identity_keys,
)
from tests.integration.actions.test_external_execution import (
    _NOW,
    _Clock,
    _seed_owner_authority,
)
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)

_PASSKEY_SECRET = "suppression-passkey-secret-0123456789-ABCDEFG"
_CANDIDATE_COMMIT = "a" * 40
_DATABASE_KEY = bytes(range(32))


def _provider_with_authority_secrets(keys: Task1IdentityKeyBundle) -> InMemorySecretProvider:
    provider = InMemorySecretProvider()
    provider.set("tuntun.database", "root-v1", _DATABASE_KEY)
    for service, root, key_id in (
        ("tuntun.identity.profile", keys.profile.root_key, keys.profile.key_id),
        ("tuntun.identity.receipts", keys.receipt.root_key, keys.receipt.key_id),
        (
            "tuntun.identity.action-parameters",
            keys.action_parameters.root_key,
            keys.action_parameters.key_id,
        ),
        ("tuntun.identity.audit-chain", keys.audit_chain.root_key, keys.audit_chain.key_id),
        ("tuntun.identity.audit-payload", keys.audit_payload.root_key, keys.audit_payload.key_id),
    ):
        provider.set(service, "root-v1", root)
        provider.set(service, "key-id-v1", key_id.encode("ascii"))
    return provider


def _write_control(path: Path, value: dict[str, object]) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.write_bytes(canonical_mapping_bytes(value))
    path.chmod(0o600)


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


def _candidate_binding(
    *,
    candidate_version: str = "p1-r0",
    commit: str = _CANDIDATE_COMMIT,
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


async def _executed_production_suppression_database(tmp_path: Path) -> SimpleNamespace:
    keys = task1_test_identity_keys()
    db_root = tmp_path / "private"
    db_root.mkdir(mode=0o700)
    db_root.chmod(0o700)
    db_path = db_root / "security-authority.db"
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = db_path
    config.attributes["sqlcipher_key"] = _DATABASE_KEY
    command.upgrade(config, "head")
    engine = create_sqlcipher_engine(db_path, _DATABASE_KEY)
    issued_at = datetime.now(UTC) - timedelta(minutes=1)
    expires_at = issued_at + timedelta(days=1)
    clock = _Clock(issued_at)
    factory, budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
    identity = build_task1_identity_container(
        factory,
        clock,
        keys,
        budget_guard=budget_guard,
        action_authorities_installed=True,
    )
    action_memory = build_sqlcipher_action_memory_runtime(
        factory,
        clock,
        keys,
        identity_services=identity.identity_services,
        budget_evidence=BudgetEvidenceService(b"e" * 32, "budget-evidence-v1", clock),
    )
    try:
        household_id, subject_id, session_id = _seed_owner_authority(engine)
        finding = Finding("S-17", "f" * 64, "high", "failed_authentication")
        parameters = {
            "candidate_commit": _CANDIDATE_COMMIT,
            "candidate_version": "p1-r0",
            "finding_code": finding.code,
            "finding_fingerprint": finding.fingerprint,
            "finding_id": finding.finding_id,
            "finding_severity": finding.severity,
            "security_policy_version": "1.0",
            "suppression_expires_at": expires_at.isoformat().replace("+00:00", "Z"),
            "suppression_issued_at": issued_at.isoformat().replace("+00:00", "Z"),
        }
        parameter_commitment = commit_private(
            keys.action_parameters.root_key,
            keys.action_parameters.key_id,
            "action.parameters",
            rfc8785.dumps(parameters),
        )
        context = ProposalContext(
            household_id=household_id,
            subject_id=subject_id,
            actor_subject_id=subject_id,
            session_id=session_id,
            turn_id=uuid4(),
        )
        draft = SecurityFindingActionDraft(
            proposal_id=uuid4(),
            schema_version="1.0",
            action_name="security.finding.suppress",
            resource_type="security_finding",
            resource_id=security_finding_resource_id(finding.finding_id),
            parameters_commitment=parameter_commitment,
            uncertainty_micros=0,
            expires_at=issued_at + timedelta(minutes=5),
            idempotency_key=uuid4(),
            finding_id=finding.finding_id,
            finding_fingerprint=finding.fingerprint,
            finding_code=finding.code,
            finding_severity=finding.severity,
            candidate_version="p1-r0",
            candidate_commit=_CANDIDATE_COMMIT,
            security_policy_version="1.0",
            suppression_issued_at=issued_at,
            suppression_expires_at=expires_at,
        )
        async with factory() as uow:
            source_receipt_id = await action_memory.local_action_sources.issue_in_uow(
                uow,
                context,
                origin="local",
            )
            await uow.commit()
        action_memory.action_provenance.attach_local(
            draft,
            context,
            source_receipt_id=source_receipt_id,
            origin="local",
        )
        proposal = await action_memory.action_proposals.stage(draft, context)
        bootstrap = LocalCredentialBootstrapService(identity.identity_services.authentication)
        await bootstrap.provision_credential(
            household_id=household_id,
            subject_id=subject_id,
            factor="passkey",
            capability="owner_admin",
            secret=_PASSKEY_SECRET,
        )
        challenge = await identity.identity_services.authentication.start(
            AuthenticationRequest(
                subject_id=subject_id,
                binding=proposal.validated.binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        grant = await identity.identity_services.authentication.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=_PASSKEY_SECRET,
                occurred_at=issued_at,
            )
        )
        receipt = action_memory.action_receipts.executed(
            proposal.validated,
            provider_name="phase1_external_services",
        )
        async with factory() as uow:
            auth = await identity.identity_services.authentication.consume_in_uow(
                uow,
                grant.grant_id,
                proposal.validated.binding,
            )
            assert auth.assurance is AssuranceLevel.PASSKEY_VERIFIED
            claim, created = await uow.action_execution_claims.claim(
                proposal_id=proposal.proposal_id,
                grant_id=grant.grant_id,
                provider_name="phase1_external_services",
                now=issued_at,
            )
            assert created is True
            claim = await uow.action_execution_claims.mark_sent(claim.claim_id, issued_at)
            stored_receipt, inserted = await uow.action_receipts.add_or_get_exact(receipt)
            assert inserted is True
            await uow.action_execution_claims.mark_succeeded(
                claim.claim_id,
                stored_receipt.receipt_id,
                issued_at,
            )
            await uow.action_proposals.mark_executed(
                proposal.proposal_id,
                stored_receipt.receipt_id,
            )
            await uow.commit()
        suppression = FindingSuppression(
            finding_id=finding.finding_id,
            finding_fingerprint=finding.fingerprint,
            receipt_id=receipt.receipt_id,
            candidate_version="p1-r0",
            candidate_commit=_CANDIDATE_COMMIT,
            issued_at=issued_at,
            expires_at=expires_at,
            revoked_at=None,
        )
        return SimpleNamespace(
            db_path=db_path,
            provider=_provider_with_authority_secrets(keys),
            finding=Finding(
                finding.finding_id,
                finding.fingerprint,
                finding.severity,
                finding.code,
                suppression,
            ),
            suppression=suppression,
        )
    finally:
        await factory.aclose()
        engine.dispose()


async def _executed_suppression(case: SimpleNamespace) -> SimpleNamespace:
    assert case.phase == "action_evidence"
    assert case.custody["factory"] is case.factory
    assert case.evidence.authentication is case.authentication
    case.authentication.require_uow_factory(case.factory)
    household_id, subject_id = case.household_id, case.owner_subject_id
    device_id, session_id = uuid4(), uuid4()
    evidence = case.evidence
    finding = Finding("S-17", "f" * 64, "high", "failed_authentication")
    issued_at = case.clock.now()
    expires_at = issued_at + timedelta(days=1)
    parameters = {
        "candidate_commit": _CANDIDATE_COMMIT,
        "candidate_version": "p1-r0",
        "finding_code": finding.code,
        "finding_fingerprint": finding.fingerprint,
        "finding_id": finding.finding_id,
        "finding_severity": finding.severity,
        "security_policy_version": "1.0",
        "suppression_expires_at": expires_at.isoformat().replace("+00:00", "Z"),
        "suppression_issued_at": issued_at.isoformat().replace("+00:00", "Z"),
    }
    parameter_commitment = commit_private(
        case.keys.action_parameters.root_key,
        case.keys.action_parameters.key_id,
        "action.parameters",
        rfc8785.dumps(parameters),
    )
    context = ProposalContext(
        household_id=household_id,
        subject_id=subject_id,
        actor_subject_id=subject_id,
        session_id=session_id,
        turn_id=uuid4(),
    )
    draft = SecurityFindingActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name="security.finding.suppress",
        resource_type="security_finding",
        resource_id=security_finding_resource_id(finding.finding_id),
        parameters_commitment=parameter_commitment,
        uncertainty_micros=0,
        expires_at=issued_at + timedelta(minutes=5),
        idempotency_key=uuid4(),
        finding_id=finding.finding_id,
        finding_fingerprint=finding.fingerprint,
        finding_code=finding.code,
        finding_severity=finding.severity,
        candidate_version="p1-r0",
        candidate_commit=_CANDIDATE_COMMIT,
        security_policy_version="1.0",
        suppression_issued_at=issued_at,
        suppression_expires_at=expires_at,
    )

    def seed_session(tx):
        now = utc_storage(issued_at)
        tx.exec_driver_sql(
            "INSERT INTO devices "
            "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
            "signing_key_id,last_sequence,paired_at,revoked_at) "
            "VALUES (?,?,?,?,?,?,0,?,NULL)",
            (
                str(device_id),
                str(household_id),
                "reachy-mini",
                f"fixture-{device_id}",
                b"p" * 32,
                "reachy-signing-test-v1",
                now,
            ),
        )
        tx.exec_driver_sql(
            "INSERT INTO sessions "
            "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
            "last_activity_at,closed_at) VALUES (?,?,?,?,?,?,?,NULL)",
            (
                str(session_id),
                str(household_id),
                str(device_id),
                "active",
                str(subject_id),
                now,
                now,
            ),
        )

    async with owner_original(case.factory) as uow:
        await uow.run_sync(seed_session)
        source_receipt_id = await evidence.local_action_sources.issue_in_uow(
            uow,
            context,
            origin="local",
        )
        await uow.commit()
    evidence.action_provenance.attach_local(
        draft,
        context,
        source_receipt_id=source_receipt_id,
        origin="local",
    )
    proposal = await evidence.action_proposals.stage(draft, context)

    # Existing offline/test local credential flow, not a WebAuthn ceremony.
    bootstrap = LocalCredentialBootstrapService(case.authentication)
    await bootstrap.provision_credential(
        household_id=household_id,
        subject_id=subject_id,
        factor="passkey",
        capability="owner_admin",
        secret=_PASSKEY_SECRET,
    )
    challenge = await case.authentication.start(
        AuthenticationRequest(
            subject_id=subject_id,
            binding=proposal.validated.binding,
            requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
        )
    )
    grant = await case.authentication.verify(
        AuthenticationResponse(
            challenge_id=challenge.challenge_id,
            response=_PASSKEY_SECRET,
            occurred_at=issued_at,
        )
    )
    receipt = ActionReceipt(
        receipt_id=uuid4(),
        proposal_id=proposal.proposal_id,
        household_id=household_id,
        action_name="security.finding.suppress",
        resource_scope=proposal.validated.resource_scope,
        resource_id=proposal.validated.binding.resource_id,
        idempotency_key=proposal.validated.binding.idempotency_key,
        outcome="executed",
        reason_code="security.finding.suppress.executed",
        occurred_at=issued_at,
    )
    async with owner_original(case.factory) as uow:
        auth = await case.authentication.consume_in_uow(
            uow,
            grant.grant_id,
            proposal.validated.binding,
        )
        assert auth.assurance is AssuranceLevel.PASSKEY_VERIFIED
        claim, created = await uow.action_execution_claims.claim(
            proposal_id=proposal.proposal_id,
            grant_id=grant.grant_id,
            provider_name="phase1_external_services",
            now=issued_at,
        )
        assert created is True
        claim = await uow.action_execution_claims.mark_sent(claim.claim_id, issued_at)
        stored_receipt, inserted = await uow.action_receipts.add_or_get_exact(receipt)
        assert inserted is True
        await uow.action_execution_claims.mark_succeeded(
            claim.claim_id,
            stored_receipt.receipt_id,
            issued_at,
        )
        await uow.action_proposals.mark_executed(
            proposal.proposal_id,
            stored_receipt.receipt_id,
        )
        await uow.commit()

    suppression = FindingSuppression(
        finding_id=finding.finding_id,
        finding_fingerprint=finding.fingerprint,
        receipt_id=receipt.receipt_id,
        candidate_version="p1-r0",
        candidate_commit=_CANDIDATE_COMMIT,
        issued_at=issued_at,
        expires_at=expires_at,
        revoked_at=None,
    )
    finding = Finding(
        finding.finding_id,
        finding.fingerprint,
        finding.severity,
        finding.code,
        suppression,
    )
    verifier = PersistedSuppressionReceiptVerifier(
        uow_factory=case.factory,
        proposals=evidence.action_proposals,
        authentication=case.authentication,
        parameter_verifier=ActionParameterBindingVerifier(
            case.keys.action_parameters.root_key,
            key_id=case.keys.action_parameters.key_id,
        ),
        receipt_validator=ActionReceiptValidator(),
        action_policy_version="phase1-v1",
    )
    return SimpleNamespace(
        finding=finding,
        suppression=suppression,
        verifier=verifier,
        receipt=receipt,
        grant_id=grant.grant_id,
    )


async def _positive_suppression_read_only(case: SimpleNamespace, state: SimpleNamespace):
    before = await _canonical_await(case.factory, case.snapshot())
    auth = await _canonical_await(
        case.factory,
        state.verifier.verify(state.suppression, state.finding, "1.0", case.clock.now()),
    )
    assert auth.grant_id == state.grant_id
    assert await _canonical_await(case.factory, case.snapshot()) == before
    return auth


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
async def test_persisted_suppression_reopens_exact_owner_passkey_execution_chain(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    state = await _canonical_await(case.factory, _executed_suppression(case))
    auth = await _positive_suppression_read_only(case, state)

    assert auth.assurance is AssuranceLevel.PASSKEY_VERIFIED
    assert auth.assurance_source == "passkey"
    assert auth.binding.action_name == "security.finding.suppress"
    assert auth.binding.policy_version == "phase1-v1"


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
@pytest.mark.parametrize(
    ("field", "replacement"),
    [
        ("candidate_version", "p1-other"),
        ("candidate_commit", "b" * 40),
        ("finding_id", "S-18"),
        ("finding_fingerprint", "e" * 64),
        ("issued_at", _NOW - timedelta(seconds=2)),
        ("expires_at", _NOW + timedelta(days=2)),
    ],
)
async def test_persisted_suppression_rejects_every_caller_binding_change(
    lockout_case: SimpleNamespace,
    field: str,
    replacement: object,
) -> None:
    case = lockout_case
    state = await _canonical_await(case.factory, _executed_suppression(case))
    await _positive_suppression_read_only(case, state)
    if isinstance(replacement, datetime):
        replacement = case.clock.now() + (replacement - _NOW)
    suppression = state.suppression.__class__(
        **(
            {
                name: getattr(state.suppression, name)
                for name in state.suppression.__dataclass_fields__
            }
            | {field: replacement}
        )
    )
    finding = state.finding
    if field in {"finding_id", "finding_fingerprint"}:
        finding = Finding(
            suppression.finding_id,
            suppression.finding_fingerprint,
            state.finding.severity,
            state.finding.code,
            suppression,
        )

    before = await _canonical_await(case.factory, case.snapshot())
    with pytest.raises(PermissionError, match="suppression receipt"):
        await _canonical_await(
            case.factory,
            state.verifier.verify(suppression, finding, "1.0", case.clock.now()),
        )
    assert await _canonical_await(case.factory, case.snapshot()) == before


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
@pytest.mark.parametrize(
    "mutation",
    [
        "receipt_hmac",
        "claim_hmac",
        "grant_binding_hmac",
        "proposal_ciphertext",
        "owner_authority",
    ],
)
async def test_persisted_suppression_rejects_tampered_or_revoked_authority(
    lockout_case: SimpleNamespace,
    mutation: str,
) -> None:
    case = lockout_case
    state = await _canonical_await(case.factory, _executed_suppression(case))
    await _positive_suppression_read_only(case, state)

    def mutate(tx):
        if mutation == "receipt_hmac":
            result = tx.exec_driver_sql(
                "UPDATE action_receipts SET receipt_hmac=? WHERE id=?",
                (b"x" * 32, str(state.receipt.receipt_id)),
            )
        elif mutation == "claim_hmac":
            result = tx.exec_driver_sql(
                "UPDATE action_execution_claims SET claim_hmac=? WHERE receipt_id=?",
                (b"x" * 32, str(state.receipt.receipt_id)),
            )
        elif mutation == "grant_binding_hmac":
            result = tx.exec_driver_sql(
                "UPDATE authentication_grants SET binding_hmac=? WHERE id=?",
                (b"x" * 32, str(state.grant_id)),
            )
        elif mutation == "proposal_ciphertext":
            result = tx.exec_driver_sql(
                "UPDATE action_proposals SET draft_ciphertext=? WHERE execution_receipt_id=?",
                (b"x" * 32, str(state.receipt.receipt_id)),
            )
        else:
            result = tx.exec_driver_sql(
                "DELETE FROM current_owner_authority WHERE household_id=? AND subject_id=?",
                (str(case.household_id), str(case.owner_subject_id)),
            )
        return result.rowcount

    assert (
        await _canonical_await(case.factory, _canonical_sql(case.factory, mutate, commit=True)) == 1
    )
    before = await _canonical_await(case.factory, case.snapshot())
    with pytest.raises(PermissionError, match="suppression receipt"):
        await _canonical_await(
            case.factory,
            state.verifier.verify(state.suppression, state.finding, "1.0", case.clock.now()),
        )
    assert await _canonical_await(case.factory, case.snapshot()) == before


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
async def test_persisted_suppression_rejects_policy_substitution(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    state = await _canonical_await(case.factory, _executed_suppression(case))
    await _positive_suppression_read_only(case, state)
    before = await _canonical_await(case.factory, case.snapshot())
    with pytest.raises(PermissionError, match="suppression receipt"):
        await _canonical_await(
            case.factory,
            state.verifier.verify(state.suppression, state.finding, "2.0", case.clock.now()),
        )

    with pytest.raises(TypeError, match="suppression receipt verifier"):
        PersistedSuppressionReceiptVerifier(
            uow_factory=case.factory,
            proposals=case.evidence.action_proposals,
            authentication=case.authentication,
            parameter_verifier=ActionParameterBindingVerifier(
                case.keys.action_parameters.root_key,
                key_id=case.keys.action_parameters.key_id,
            ),
            receipt_validator=ActionReceiptValidator(),
            action_policy_version="phase1-v2",
        )
    assert await _canonical_await(case.factory, case.snapshot()) == before


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
async def test_persisted_suppression_rejects_old_candidate_replay(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    state = await _canonical_await(case.factory, _executed_suppression(case))
    await _positive_suppression_read_only(case, state)
    verifier = PersistedSuppressionReceiptVerifier(
        uow_factory=case.factory,
        proposals=case.evidence.action_proposals,
        authentication=case.authentication,
        parameter_verifier=ActionParameterBindingVerifier(
            case.keys.action_parameters.root_key,
            key_id=case.keys.action_parameters.key_id,
        ),
        receipt_validator=ActionReceiptValidator(),
        action_policy_version="phase1-v1",
        current_candidate=ReleaseCandidateBinding("p1-r1", "b" * 40),
    )

    before = await _canonical_await(case.factory, case.snapshot())
    with pytest.raises(PermissionError, match="suppression receipt"):
        await _canonical_await(
            case.factory,
            verifier.verify(state.suppression, state.finding, "1.0", case.clock.now()),
        )
    assert await _canonical_await(case.factory, case.snapshot()) == before


def test_security_gate_cli_reopens_production_suppression_authority(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    state = asyncio.run(_executed_production_suppression_database(tmp_path))
    findings = tmp_path / "controls" / "findings.json"
    flows = tmp_path / "controls" / "flows.json"
    candidate = tmp_path / "controls" / "candidate-binding.json"
    _write_control(
        findings,
        {
            "schema_version": "tuntun.security-findings.v1",
            "policy_version": "1.0",
            "findings": [
                {
                    "finding_id": state.finding.finding_id,
                    "fingerprint": state.finding.fingerprint,
                    "severity": state.finding.severity,
                    "code": state.finding.code,
                    "suppression": {
                        "receipt_id": str(state.suppression.receipt_id),
                        "candidate_version": state.suppression.candidate_version,
                        "candidate_commit": state.suppression.candidate_commit,
                        "issued_at": state.suppression.issued_at.isoformat().replace("+00:00", "Z"),
                        "expires_at": state.suppression.expires_at.isoformat().replace(
                            "+00:00", "Z"
                        ),
                        "revoked_at": None,
                    },
                }
            ],
        },
    )
    _write_control(flows, _valid_flows())
    _write_control(candidate, _candidate_binding())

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
            "--authority-db",
            str(state.db_path),
        ),
        secret_provider=state.provider,
    )

    assert result == 0
    assert capsys.readouterr().out == "security-gate: PASS\n"


def test_security_gate_cli_fails_closed_when_suppression_authority_missing(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    current = _NOW
    findings = tmp_path / "missing-authority" / "findings.json"
    flows = tmp_path / "missing-authority" / "flows.json"
    candidate = tmp_path / "missing-authority" / "candidate-binding.json"
    _write_control(
        findings,
        {
            "schema_version": "tuntun.security-findings.v1",
            "policy_version": "1.0",
            "findings": [
                {
                    "finding_id": "S-17",
                    "fingerprint": "f" * 64,
                    "severity": "high",
                    "code": "failed_authentication",
                    "suppression": {
                        "receipt_id": "00000000-0000-0000-0000-000000000017",
                        "candidate_version": "p1-r0",
                        "candidate_commit": _CANDIDATE_COMMIT,
                        "issued_at": current.isoformat().replace("+00:00", "Z"),
                        "expires_at": (current + timedelta(days=1))
                        .isoformat()
                        .replace("+00:00", "Z"),
                        "revoked_at": None,
                    },
                }
            ],
        },
    )
    _write_control(flows, _valid_flows())
    _write_control(candidate, _candidate_binding())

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
            "--authority-db",
            str(tmp_path / "missing-authority" / "missing.db"),
        ),
        secret_provider=InMemorySecretProvider(),
    )

    assert result == 2
    assert capsys.readouterr().err == "security-gate: INVALID\n"


def test_security_gate_cli_fails_closed_when_suppression_authority_corrupt(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    current = datetime.now(UTC)
    root = tmp_path / "corrupt-authority"
    root.mkdir(mode=0o700)
    root.chmod(0o700)
    findings = root / "findings.json"
    flows = root / "flows.json"
    candidate = root / "candidate-binding.json"
    authority = root / "corrupt.db"
    authority.write_bytes(b"not-a-sqlcipher-authority")
    authority.chmod(0o600)
    _write_control(
        findings,
        {
            "schema_version": "tuntun.security-findings.v1",
            "policy_version": "1.0",
            "findings": [
                {
                    "finding_id": "S-17",
                    "fingerprint": "f" * 64,
                    "severity": "high",
                    "code": "failed_authentication",
                    "suppression": {
                        "receipt_id": "00000000-0000-0000-0000-000000000017",
                        "candidate_version": "p1-r0",
                        "candidate_commit": _CANDIDATE_COMMIT,
                        "issued_at": current.isoformat().replace("+00:00", "Z"),
                        "expires_at": (current + timedelta(days=1))
                        .isoformat()
                        .replace("+00:00", "Z"),
                        "revoked_at": None,
                    },
                }
            ],
        },
    )
    _write_control(flows, _valid_flows())
    _write_control(candidate, _candidate_binding())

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
            "--authority-db",
            str(authority),
        ),
        secret_provider=_provider_with_authority_secrets(task1_test_identity_keys()),
    )

    assert result == 2
    assert capsys.readouterr().err == "security-gate: INVALID\n"


def test_persisted_suppression_constructor_rejects_nonproduction_ports() -> None:
    with pytest.raises(TypeError, match="suppression receipt verifier"):
        PersistedSuppressionReceiptVerifier(
            uow_factory=object(),
            proposals=object(),
            authentication=object(),
            parameter_verifier=object(),
            receipt_validator=object(),
            action_policy_version="phase1-v1",
        )


def test_suppression_evidence_rejects_noncanonical_candidate_identity() -> None:
    with pytest.raises(ValueError, match="invalid security finding suppression"):
        FindingSuppression(
            finding_id="S-17",
            finding_fingerprint="f" * 64,
            receipt_id=UUID(int=17),
            candidate_version="",
            candidate_commit="A" * 40,
            issued_at=datetime(2026, 9, 7, tzinfo=UTC),
            expires_at=datetime(2026, 9, 8, tzinfo=UTC),
            revoked_at=None,
        )
