from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from tuntun_contracts.actions import DiagnosticActionDraft
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthenticationRequest,
    AuthenticationResponse,
)
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_original, require_owner_observation
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True),
]


def _assert_precomposition(case):
    assert case.phase == "action_evidence"
    assert case.custody["factory"] is case.factory
    assert case.custody["originals"] == []
    assert not case.factory._registration_closed
    assert "owner_lockout" not in case.factory._repository_facades
    assert "action_results" not in case.factory._repository_facades
    assert not hasattr(case, "identity") and not hasattr(case, "services")
    assert case.evidence.authentication is case.authentication
    case.authentication.require_uow_factory(case.factory)
    require_owner_observation(case.custody)


async def _persist_evidence(case):
    runtime, clock = case.evidence, case.clock
    device_id, session_id = uuid4(), uuid4()
    context = ProposalContext(
        household_id=case.household_id,
        subject_id=case.owner_subject_id,
        actor_subject_id=case.owner_subject_id,
        session_id=session_id,
        turn_id=uuid4(),
    )
    draft = DiagnosticActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name="reachy.gesture_test",
        resource_type="reachy",
        resource_id=device_id,
        parameters_commitment=runtime.action_parameter_commitments.commit_private(
            "action.parameters",
            canonical_mapping_bytes({"registered_asset_id": "accepted-evidence-wave-v1"}),
        ),
        uncertainty_micros=0,
        expires_at=clock.now() + timedelta(minutes=5),
        idempotency_key=uuid4(),
        registered_asset_id="accepted-evidence-wave-v1",
    )

    def seed_session(tx):
        now = utc_storage(clock.now())
        tx.exec_driver_sql(
            "INSERT INTO devices(id,household_id,kind,certificate_fingerprint,"
            "signing_public_key,signing_key_id,last_sequence,paired_at,revoked_at) "
            "VALUES(?,?,'reachy-mini',?,?,?,0,?,NULL)",
            (
                str(device_id),
                str(case.household_id),
                f"accepted-evidence-{device_id}",
                b"p" * 32,
                "accepted-evidence-device-v1",
                now,
            ),
        )
        tx.exec_driver_sql(
            "INSERT INTO sessions(id,household_id,device_id,state,speaker_subject_id,"
            "opened_at,last_activity_at,closed_at) VALUES(?,?,?,'active',?,?,?,NULL)",
            (
                str(session_id),
                str(case.household_id),
                str(device_id),
                str(case.owner_subject_id),
                now,
                now,
            ),
        )

    async with owner_original(case.factory) as original:
        await original.run_sync(seed_session)
        source = await runtime.local_action_sources.issue_in_uow(original, context, origin="local")
        runtime.action_provenance.attach_local(
            draft, context, source_receipt_id=source, origin="local"
        )
        proposal = await runtime.action_proposals.stage_in_uow(original, draft, context)
        assert proposal.validated.draft == draft
        assert proposal.provenance_receipt_id == source and proposal.status == "pending"
        await original.commit()
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete

    challenge = await case.authentication.start(
        AuthenticationRequest(
            subject_id=case.owner_subject_id,
            binding=proposal.validated.binding,
            requested_assurance=AssuranceLevel.CONFIRMED,
        )
    )
    grant = await case.authentication.verify(
        AuthenticationResponse(
            challenge_id=challenge.challenge_id, response="CONFIRM", occurred_at=clock.now()
        )
    )
    async with owner_original(case.factory) as original:
        auth = await case.authentication.consume_in_uow(
            original, grant.grant_id, proposal.validated.binding
        )
        assert auth.grant_id == grant.grant_id and auth.assurance is AssuranceLevel.CONFIRMED
        claim, created = await original.action_execution_claims.claim(
            proposal_id=proposal.proposal_id,
            grant_id=grant.grant_id,
            provider_name="accepted_evidence",
            now=clock.now(),
        )
        assert created and claim.state == "pending"
        assert await original.action_execution_claims.claim(
            proposal_id=proposal.proposal_id,
            grant_id=grant.grant_id,
            provider_name="accepted_evidence",
            now=clock.now(),
        ) == (claim, False)
        sent = await original.action_execution_claims.mark_sent(claim.claim_id, clock.now())
        assert sent.state == "sent" and sent.sent_at == clock.now()
        # Real signed-storage evidence only: no robot/provider execution is claimed.
        receipt = runtime.action_receipts.executed(
            proposal.validated, provider_name="accepted_evidence"
        )
        assert await original.action_receipts.add_or_get_exact(receipt) == (receipt, True)
        assert await original.action_receipts.add_or_get_exact(receipt) == (receipt, False)
        succeeded = await original.action_execution_claims.mark_succeeded(
            claim.claim_id, receipt.receipt_id, clock.now()
        )
        assert succeeded.state == "succeeded" and succeeded.receipt_id == receipt.receipt_id
        await original.action_proposals.mark_executed(proposal.proposal_id, receipt.receipt_id)
        await original.commit()
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    return SimpleNamespace(
        proposal=proposal, grant=grant, auth=auth, claim=succeeded, receipt=receipt
    )


async def _read_surface(case, original, record, surface):
    if surface == "proposal":
        return await case.evidence.action_proposals.reload_validated_in_uow(
            original, record.proposal.proposal_id
        )
    if surface == "authentication":
        return await case.authentication.require_consumed_context_in_uow(
            original, record.grant.grant_id, record.proposal.validated.binding
        )
    if surface == "claim":
        return await original.action_execution_claims.lock(record.claim.claim_id)
    assert surface == "receipt"
    return await original.action_receipts.get_by_proposal(record.proposal.proposal_id)


async def _assert_round_trip(case, record):
    async with owner_original(case.factory) as original:
        loaded = await _read_surface(case, original, record, "proposal")
        assert loaded.validated == record.proposal.validated
        assert loaded.status == "executed"
        assert loaded.execution_receipt_id == record.receipt.receipt_id
        assert await _read_surface(case, original, record, "authentication") == record.auth
        assert await _read_surface(case, original, record, "claim") == record.claim
        assert await _read_surface(case, original, record, "receipt") == record.receipt

        def signed_rows_and_nonfamily(tx):
            signed = tuple(
                tx.exec_driver_sql(query, (str(identifier),)).one()
                for query, identifier in (
                    (
                        "SELECT provenance_commitment_key_id,length(provenance_commitment_hmac) "
                        "FROM action_proposals WHERE id=?",
                        record.proposal.proposal_id,
                    ),
                    (
                        "SELECT binding_hmac_key_id,length(binding_hmac) "
                        "FROM authentication_grants WHERE id=?",
                        record.grant.grant_id,
                    ),
                    (
                        "SELECT claim_hmac_key_id,length(claim_hmac) "
                        "FROM action_execution_claims WHERE id=?",
                        record.claim.claim_id,
                    ),
                    (
                        "SELECT receipt_hmac_key_id,length(receipt_hmac) "
                        "FROM action_receipts WHERE id=?",
                        record.receipt.receipt_id,
                    ),
                )
            )
            counts = tuple(
                tx.exec_driver_sql(
                    "SELECT (SELECT count(*) FROM owner_lockout_runs),"
                    "(SELECT count(*) FROM owner_lockout_qualifications)"
                ).one()
            )
            owner = tuple(
                tx.exec_driver_sql(
                    "SELECT subject_id,owner_generation FROM current_owner_authority "
                    "WHERE household_id=?",
                    (str(case.household_id),),
                ).one()
            )
            return tuple(tuple(row) for row in signed), counts, owner

        signed, counts, owner = await original.run_sync(signed_rows_and_nonfamily)
        assert signed == (
            (case.keys.audit_payload.key_id, 32),
            (case.keys.action_parameters.key_id, 32),
            (case.keys.receipt.key_id, 32),
            (case.keys.receipt.key_id, 32),
        )
        assert counts == (0, 0)
        assert owner == (str(case.owner_subject_id), 1)
        await original.rollback()
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete


async def test_narrow_action_evidence_real_signed_round_trip(lockout_case):
    case = lockout_case
    _assert_precomposition(case)
    record = await _canonical_await(case.factory, _persist_evidence(case))
    before = await _canonical_await(case.factory, case.snapshot())
    await _canonical_await(case.factory, _assert_round_trip(case, record))
    assert await _canonical_await(case.factory, case.snapshot()) == before
    require_owner_observation(case.custody)


async def test_narrow_action_evidence_tamper_denials_preserve_accepted_store(lockout_case):
    case = lockout_case
    _assert_precomposition(case)
    record = await _canonical_await(case.factory, _persist_evidence(case))
    before = await _canonical_await(case.factory, case.snapshot())
    checks = (
        (
            "proposal",
            "action_proposals",
            "provenance_commitment_hmac",
            record.proposal.proposal_id,
            "action_proposal_provenance_mismatch",
        ),
        (
            "authentication",
            "authentication_grants",
            "binding_hmac",
            record.grant.grant_id,
            "auth_binding_hmac_invalid",
        ),
        (
            "claim",
            "action_execution_claims",
            "claim_hmac",
            record.claim.claim_id,
            "action_execution_claim_authentication_failed",
        ),
        (
            "receipt",
            "action_receipts",
            "receipt_hmac",
            record.receipt.receipt_id,
            "action_receipt_authentication_failed",
        ),
    )
    for surface, table, column, identifier, reason in checks:

        async def deny(
            surface=surface, table=table, column=column, identifier=identifier, reason=reason
        ):
            def corrupt(tx):
                # All identifiers come from the fixed local table above.
                current = bytes(
                    tx.exec_driver_sql(
                        f"SELECT {column} FROM {table} WHERE id=?", (str(identifier),)
                    ).scalar_one()
                )
                assert len(current) == 32
                changed = bytes((current[0] ^ 1,)) + current[1:]
                return tx.exec_driver_sql(
                    f"UPDATE {table} SET {column}=? WHERE id=?", (changed, str(identifier))
                ).rowcount

            async with owner_original(case.factory) as original:
                assert await original.run_sync(corrupt) == 1
                with pytest.raises(PermissionError, match=f"^{reason}$"):
                    await _read_surface(case, original, record, surface)
                await original.rollback()
            assert original.transaction_outcome.state == "rolled_back"
            assert original.transaction_outcome.exit_complete and original.terminal_release_complete

        await _canonical_await(case.factory, deny())
        assert await _canonical_await(case.factory, case.snapshot()) == before
    await _canonical_await(case.factory, _assert_round_trip(case, record))
    assert await _canonical_await(case.factory, case.snapshot()) == before
    require_owner_observation(case.custody)
