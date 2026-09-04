from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    TimerCreateActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Commitment
from tuntun_contracts.memory import ProposalContext
from tuntun_core.adapters.sqlcipher.action_claim_repositories import (
    action_claim_repository_facades,
)
from tuntun_core.adapters.sqlcipher.action_proposal_crypto import ActionProposalCrypto
from tuntun_core.adapters.sqlcipher.action_repositories import (
    action_receipt_repository_facades,
    action_repository_facades,
)
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.services.actions.claims import ActionExecutionClaimAuthenticator
from tuntun_core.services.actions.proposals import PersistedActionProposal
from tuntun_core.services.actions.provenance import ActionProposalProvenance
from tuntun_core.services.actions.receipts import ActionReceiptAuthenticator
from tuntun_core.services.storage_time import utc_storage

_NOW = datetime(2026, 9, 4, 20, 0, tzinfo=UTC)


def _seed_authority(engine):
    household_id = uuid4()
    subject_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households (id,display_label_ciphertext,timezone,created_at) "
            "VALUES (?,?,?,?)",
            (str(household_id), b"encrypted-household", "Asia/Singapore", utc_storage(_NOW)),
        )
        connection.exec_driver_sql(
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
                utc_storage(_NOW),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO sessions "
            "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
            "last_activity_at,closed_at) VALUES (?,?,?,?,?,?,?,NULL)",
            (
                str(session_id),
                str(household_id),
                str(device_id),
                "active",
                str(subject_id),
                utc_storage(_NOW),
                utc_storage(_NOW),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES (?,?,NULL,0,'adult',?,NULL,?,1,7,1,NULL,?,?,NULL)",
            (
                str(subject_id),
                str(household_id),
                b"encrypted-profile-label",
                b"[]",
                utc_storage(_NOW),
                utc_storage(_NOW),
            ),
        )
    return household_id, subject_id, session_id


def _persisted(household_id, subject_id, session_id, *, idempotency_key=None, timer_id=None):
    proposal_id = uuid4()
    timer_id = timer_id or uuid4()
    idempotency_key = idempotency_key or uuid4()
    commitment = Commitment(
        algorithm="HMAC-SHA-256",
        key_id="action-parameters-test-v1",
        value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
    )
    draft = TimerCreateActionDraft(
        proposal_id=proposal_id,
        schema_version="1.0",
        action_name="timer.create",
        resource_type="timer",
        resource_id=timer_id,
        parameters_commitment=commitment,
        uncertainty_micros=10_000,
        expires_at=_NOW + timedelta(minutes=5),
        idempotency_key=idempotency_key,
        duration_seconds=60,
        label="chai",
    )
    turn_id = uuid4()
    validated = ValidatedActionProposal(
        draft=draft,
        binding=ActionBinding(
            household_id=household_id,
            proposal_id=proposal_id,
            turn_id=turn_id,
            idempotency_key=idempotency_key,
            action_name="timer.create",
            resource_type="timer",
            resource_id=timer_id,
            parameter_commitment=commitment,
            policy_version="phase1-v1",
            session_id=session_id,
            subject_id=subject_id,
        ),
        resource_scope=f"timer:{timer_id}",
        required_assurance="confirmed",
    )
    context = ProposalContext(
        household_id=household_id,
        subject_id=subject_id,
        actor_subject_id=subject_id,
        session_id=session_id,
        turn_id=turn_id,
    )
    provenance = ActionProposalProvenance(b"p" * 32, key_id="provenance-test-v1")
    attestation = provenance.attach_local(
        draft,
        context,
        source_receipt_id=uuid4(),
        origin="local",
    )
    crypto = ActionProposalCrypto(
        bytes(range(32)),
        source_key_id="action-parameters-root-test-v1",
    )
    return PersistedActionProposal(
        proposal_id=proposal_id,
        household_id=household_id,
        subject_id=subject_id,
        subject_authority_generation=7,
        session_id=session_id,
        turn_id=turn_id,
        origin="local",
        schema_version="1.0",
        action_name="timer.create",
        resource_type="timer",
        resource_id=timer_id,
        resource_scope=f"timer:{timer_id}",
        encrypted_draft=crypto.seal(validated),
        parameter_commitment=commitment,
        provenance=attestation,
        uncertainty_micros=10_000,
        idempotency_key=idempotency_key,
        policy_version="phase1-v1",
        required_assurance="confirmed",
        status="pending",
        execution_receipt_id=None,
        created_at=_NOW,
        expires_at=draft.expires_at,
    )


@pytest.mark.asyncio
async def test_action_proposal_repository_round_trips_exact_encrypted_row(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    factory = AsyncUnitOfWorkFactory(engine, action_repository_facades())
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate)
            by_scope = await uow.action_proposals.find_scope_locked(candidate.idempotency_scope)
            assert by_scope == candidate
            await uow.commit()

        async with factory() as uow:
            assert await uow.action_proposals.lock(candidate.proposal_id) == candidate
            await uow.rollback()
    finally:
        await factory.aclose()

    with engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT draft_ciphertext,draft_nonce,wrapped_dek,"
            "parameter_commitment_hmac,draft_commitment_hmac,"
            "provenance_commitment_hmac FROM action_proposals WHERE id=?",
            (str(candidate.proposal_id),),
        ).one()
    assert b"chai" not in bytes(row[0])
    assert tuple(len(bytes(value)) for value in row[1:]) == (24, 48, 32, 32, 32)


@pytest.mark.asyncio
async def test_action_proposal_repository_enforces_exact_scoped_idempotency(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    first = _persisted(household_id, subject_id, session_id)
    conflict = _persisted(
        household_id,
        subject_id,
        session_id,
        idempotency_key=first.idempotency_key,
        timer_id=first.resource_id,
    )
    independent = _persisted(
        household_id,
        subject_id,
        session_id,
        idempotency_key=first.idempotency_key,
    )
    factory = AsyncUnitOfWorkFactory(engine, action_repository_facades())
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(first)
            await uow.action_proposals.insert(independent)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(IntegrityError):
                await uow.action_proposals.insert(conflict)
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_proposal_repository_rejects_non_integer_storage_projection(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    factory = AsyncUnitOfWorkFactory(engine, action_repository_facades())
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate)
            await uow.commit()
        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
            connection.exec_driver_sql(
                "UPDATE action_proposals SET uncertainty_micros=1.5 WHERE id=?",
                (str(candidate.proposal_id),),
            )
        async with factory() as uow:
            with pytest.raises(ValueError, match="row integer"):
                await uow.action_proposals.lock(candidate.proposal_id)
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_proposal_repository_rejects_noncanonical_uuid_storage(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    factory = AsyncUnitOfWorkFactory(engine, action_repository_facades())
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate)
            await uow.commit()
        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
            connection.exec_driver_sql(
                "UPDATE action_proposals SET turn_id=? WHERE id=?",
                (str(candidate.turn_id).upper(), str(candidate.proposal_id)),
            )
        async with factory() as uow:
            with pytest.raises(ValueError, match="row UUID"):
                await uow.action_proposals.lock(candidate.proposal_id)
            await uow.rollback()
    finally:
        await factory.aclose()


def _receipt(candidate: PersistedActionProposal, *, reason_code: str = "timer_created"):
    return ActionReceipt(
        receipt_id=uuid4(),
        proposal_id=candidate.proposal_id,
        household_id=candidate.household_id,
        action_name=candidate.action_name,
        resource_scope=candidate.resource_scope,
        resource_id=candidate.resource_id,
        idempotency_key=candidate.idempotency_key,
        outcome="executed",
        reason_code=reason_code,
        occurred_at=_NOW,
    )


def _receipt_authenticator() -> ActionReceiptAuthenticator:
    return ActionReceiptAuthenticator(
        bytes((index + 17) % 251 for index in range(32)),
        key_id="action-receipt-test-v1",
    )


def _claim_authenticator() -> ActionExecutionClaimAuthenticator:
    return ActionExecutionClaimAuthenticator(
        bytes((index + 17) % 251 for index in range(32)),
        key_id="action-receipt-test-v1",
    )


def _seed_grant(
    engine,
    candidate: PersistedActionProposal,
    *,
    consumed: bool = True,
):
    challenge_id = uuid4()
    grant_id = uuid4()
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO authentication_challenges "
            "(id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at) "
            "VALUES (?,?,?,NULL,?,?,?,'confirmed','confirmation','verified',?,?,?)",
            (
                str(challenge_id),
                str(candidate.household_id),
                str(candidate.subject_id),
                b"{}",
                "action-binding-test-v1",
                b"b" * 32,
                utc_storage(_NOW - timedelta(seconds=1)),
                utc_storage(_NOW + timedelta(minutes=5)),
                utc_storage(_NOW),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO authentication_grants "
            "(id,challenge_id,household_id,subject_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,assurance,assurance_source,issued_at,expires_at,consumed_at) "
            "VALUES (?,?,?,?,?,?,?,'confirmed','explicit_confirmation',?,?,?)",
            (
                str(grant_id),
                str(challenge_id),
                str(candidate.household_id),
                str(candidate.subject_id),
                b"{}",
                "action-binding-test-v1",
                b"g" * 32,
                utc_storage(_NOW - timedelta(seconds=1)),
                utc_storage(_NOW + timedelta(minutes=5)),
                utc_storage(_NOW) if consumed else None,
            ),
        )
    return grant_id


@pytest.mark.asyncio
async def test_action_receipt_repository_authenticates_exact_idempotent_retry(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    receipt = _receipt(candidate)
    authenticator = _receipt_authenticator()
    facades = dict(action_repository_facades())
    facades.update(action_receipt_repository_facades(authenticator))
    factory = AsyncUnitOfWorkFactory(engine, facades)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate)
            stored, created = await uow.action_receipts.add_or_get_exact(receipt)
            assert (stored, created) == (receipt, True)
            same, created_again = await uow.action_receipts.add_or_get_exact(receipt)
            assert (same, created_again) == (receipt, False)
            await uow.commit()

        async with factory() as uow:
            assert await uow.action_receipts.get_by_proposal(candidate.proposal_id) == receipt
            await uow.rollback()
    finally:
        await factory.aclose()

    with engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT receipt_hmac_key_id,receipt_hmac FROM action_receipts WHERE id=?",
            (str(receipt.receipt_id),),
        ).one()
    assert row[0] == "action-receipt-test-v1"
    assert len(bytes(row[1])) == 32


@pytest.mark.asyncio
async def test_action_receipt_repository_rejects_scope_or_body_conflict(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    receipt = _receipt(candidate)
    authenticator = _receipt_authenticator()
    facades = dict(action_repository_facades())
    facades.update(action_receipt_repository_facades(authenticator))
    factory = AsyncUnitOfWorkFactory(engine, facades)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate)
            await uow.action_receipts.add_or_get_exact(receipt)
            await uow.commit()

        conflicting = receipt.model_copy(
            update={"receipt_id": uuid4(), "reason_code": "substituted"}
        )
        async with factory() as uow:
            with pytest.raises(PermissionError, match="action_receipt_scope_conflict"):
                await uow.action_receipts.add_or_get_exact(conflicting)
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field",
    ("household_id", "action_name", "resource_scope", "resource_id", "idempotency_key"),
)
async def test_action_receipt_repository_rejects_first_receipt_projection_substitution(
    migrated_sqlcipher_engine,
    field: str,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    substitutions = {
        "household_id": uuid4(),
        "action_name": "timer.cancel",
        "resource_scope": f"timer:{uuid4()}",
        "resource_id": uuid4(),
        "idempotency_key": uuid4(),
    }
    receipt = _receipt(candidate).model_copy(update={field: substitutions[field]})
    authenticator = _receipt_authenticator()
    facades = dict(action_repository_facades())
    facades.update(action_receipt_repository_facades(authenticator))
    factory = AsyncUnitOfWorkFactory(engine, facades)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate)
            with pytest.raises(PermissionError, match="action_receipt_scope_conflict"):
                await uow.action_receipts.add_or_get_exact(receipt)
            count = await uow.run_sync(
                lambda tx: tx.exec_driver_sql("SELECT count(*) FROM action_receipts").scalar_one()
            )
            assert count == 0
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_receipt_repository_rejects_tampered_authenticated_row(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    receipt = _receipt(candidate)
    authenticator = _receipt_authenticator()
    facades = dict(action_repository_facades())
    facades.update(action_receipt_repository_facades(authenticator))
    factory = AsyncUnitOfWorkFactory(engine, facades)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate)
            await uow.action_receipts.add_or_get_exact(receipt)
            await uow.commit()
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE action_receipts SET reason_code='tampered' WHERE id=?",
                (str(receipt.receipt_id),),
            )
        async with factory() as uow:
            with pytest.raises(PermissionError, match="action_receipt_authentication_failed"):
                await uow.action_receipts.get_by_proposal(candidate.proposal_id)
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_proposal_mark_executed_requires_its_authenticated_receipt(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    receipt = _receipt(candidate)
    facades = dict(action_repository_facades())
    facades.update(action_receipt_repository_facades(_receipt_authenticator()))
    factory = AsyncUnitOfWorkFactory(engine, facades)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate)
            with pytest.raises(PermissionError, match="action_proposal_receipt_mismatch"):
                await uow.action_proposals.mark_executed(
                    candidate.proposal_id,
                    receipt.receipt_id,
                )
            await uow.action_receipts.add_or_get_exact(receipt)
            executed = await uow.action_proposals.mark_executed(
                candidate.proposal_id,
                receipt.receipt_id,
            )
            assert executed.status == "executed"
            assert executed.execution_receipt_id == receipt.receipt_id
            assert (
                await uow.action_proposals.mark_executed(
                    candidate.proposal_id,
                    receipt.receipt_id,
                )
                == executed
            )
            await uow.commit()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_execution_claim_repository_authenticates_idempotent_claim(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    grant_id = _seed_grant(engine, candidate)
    facades = dict(action_repository_facades())
    facades.update(action_claim_repository_facades(_claim_authenticator()))
    factory = AsyncUnitOfWorkFactory(engine, facades)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate)
            claim, created = await uow.action_execution_claims.claim(
                proposal_id=candidate.proposal_id,
                grant_id=grant_id,
                provider_name="cloud_provider",
                now=_NOW,
            )
            assert created is True
            assert claim.state == "pending"
            same, created_again = await uow.action_execution_claims.claim(
                proposal_id=candidate.proposal_id,
                grant_id=grant_id,
                provider_name="cloud_provider",
                now=_NOW,
            )
            assert (same, created_again) == (claim, False)
            await uow.commit()

        async with factory() as uow:
            assert await uow.action_execution_claims.lock(claim.claim_id) == claim
            assert await uow.action_execution_claims.get_by_proposal(candidate.proposal_id) == claim
            await uow.rollback()
    finally:
        await factory.aclose()

    with engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT claim_hmac_key_id,claim_hmac FROM action_execution_claims WHERE id=?",
            (str(claim.claim_id),),
        ).one()
    assert row[0] == "action-receipt-test-v1"
    assert len(bytes(row[1])) == 32


@pytest.mark.asyncio
async def test_action_execution_claim_repository_rejects_conflicting_retry(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    first_grant = _seed_grant(engine, candidate)
    second_grant = _seed_grant(engine, candidate)
    facades = dict(action_repository_facades())
    facades.update(action_claim_repository_facades(_claim_authenticator()))
    factory = AsyncUnitOfWorkFactory(engine, facades)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate)
            await uow.action_execution_claims.claim(
                proposal_id=candidate.proposal_id,
                grant_id=first_grant,
                provider_name="cloud_provider",
                now=_NOW,
            )
            with pytest.raises(PermissionError, match="action_execution_claim_conflict"):
                await uow.action_execution_claims.claim(
                    proposal_id=candidate.proposal_id,
                    grant_id=second_grant,
                    provider_name="cloud_provider",
                    now=_NOW,
                )
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ("wrong_authority", "unconsumed"))
async def test_action_execution_claim_rejects_invalid_grant_authority_before_insert(
    migrated_sqlcipher_engine,
    case: str,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    if case == "wrong_authority":
        other_household, other_subject, other_session = _seed_authority(engine)
        grant_candidate = _persisted(other_household, other_subject, other_session)
        grant_id = _seed_grant(engine, grant_candidate)
    else:
        grant_id = _seed_grant(engine, candidate, consumed=False)
    facades = dict(action_repository_facades())
    facades.update(action_claim_repository_facades(_claim_authenticator()))
    factory = AsyncUnitOfWorkFactory(engine, facades)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate)
            with pytest.raises(PermissionError, match="action_execution_claim_authority_mismatch"):
                await uow.action_execution_claims.claim(
                    proposal_id=candidate.proposal_id,
                    grant_id=grant_id,
                    provider_name="cloud_provider",
                    now=_NOW,
                )
            count = await uow.run_sync(
                lambda tx: tx.exec_driver_sql(
                    "SELECT count(*) FROM action_execution_claims"
                ).scalar_one()
            )
            assert count == 0
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_execution_claim_transitions_are_authenticated_and_cas_guarded(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    grant_id = _seed_grant(engine, candidate)
    facades = dict(action_repository_facades())
    facades.update(action_receipt_repository_facades(_receipt_authenticator()))
    facades.update(action_claim_repository_facades(_claim_authenticator()))
    factory = AsyncUnitOfWorkFactory(engine, facades)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate)
            claim, _created = await uow.action_execution_claims.claim(
                proposal_id=candidate.proposal_id,
                grant_id=grant_id,
                provider_name="cloud_provider",
                now=_NOW,
            )
            sent = await uow.action_execution_claims.mark_sent(
                claim.claim_id,
                _NOW + timedelta(seconds=1),
            )
            assert sent.state == "sent" and sent.sent_at == _NOW + timedelta(seconds=1)
            ambiguous, changed = await uow.action_execution_claims.mark_ambiguous_once(
                claim.claim_id,
                _NOW + timedelta(seconds=2),
            )
            assert changed is True and ambiguous.state == "ambiguous"
            same, changed_again = await uow.action_execution_claims.mark_ambiguous_once(
                claim.claim_id,
                _NOW + timedelta(seconds=3),
            )
            assert (same, changed_again) == (ambiguous, False)
            receipt = _receipt(candidate)
            await uow.action_receipts.add_or_get_exact(receipt)
            succeeded = await uow.action_execution_claims.mark_succeeded(
                claim.claim_id,
                receipt.receipt_id,
                _NOW + timedelta(seconds=3),
            )
            assert succeeded.state == "succeeded"
            assert succeeded.receipt_id == receipt.receipt_id
            await uow.commit()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_action_execution_claim_repository_rejects_tampered_state(
    migrated_sqlcipher_engine,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    grant_id = _seed_grant(engine, candidate)
    facades = dict(action_repository_facades())
    facades.update(action_claim_repository_facades(_claim_authenticator()))
    factory = AsyncUnitOfWorkFactory(engine, facades)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate)
            claim, _created = await uow.action_execution_claims.claim(
                proposal_id=candidate.proposal_id,
                grant_id=grant_id,
                provider_name="cloud_provider",
                now=_NOW,
            )
            await uow.commit()
        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
            connection.exec_driver_sql(
                "UPDATE action_execution_claims SET provider_name='substituted' WHERE id=?",
                (str(claim.claim_id),),
            )
        async with factory() as uow:
            with pytest.raises(
                PermissionError,
                match="action_execution_claim_authentication_failed",
            ):
                await uow.action_execution_claims.lock(claim.claim_id)
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("sent_first", "expected_state"),
    ((False, "cancelled_subject_revoked"), (True, "settled_subject_revoked")),
)
async def test_action_execution_claim_subject_revocation_preserves_send_boundary(
    migrated_sqlcipher_engine,
    sent_first: bool,
    expected_state: str,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    household_id, subject_id, session_id = _seed_authority(engine)
    candidate = _persisted(household_id, subject_id, session_id)
    grant_id = _seed_grant(engine, candidate)
    facades = dict(action_repository_facades())
    facades.update(action_claim_repository_facades(_claim_authenticator()))
    factory = AsyncUnitOfWorkFactory(engine, facades)
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate)
            claim, _created = await uow.action_execution_claims.claim(
                proposal_id=candidate.proposal_id,
                grant_id=grant_id,
                provider_name="cloud_provider",
                now=_NOW,
            )
            if sent_first:
                await uow.action_execution_claims.mark_sent(
                    claim.claim_id,
                    _NOW + timedelta(seconds=1),
                )
            disposed = await uow.action_execution_claims.dispose_subject_revoked(
                claim.claim_id,
                _NOW + timedelta(seconds=2),
            )
            assert disposed.state == expected_state
            assert (disposed.sent_at is not None) is sent_first
            assert disposed.finished_at == _NOW + timedelta(seconds=2)
            await uow.commit()
    finally:
        await factory.aclose()
