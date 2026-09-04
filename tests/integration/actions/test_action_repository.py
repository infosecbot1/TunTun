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
from tuntun_core.adapters.sqlcipher.action_proposal_crypto import ActionProposalCrypto
from tuntun_core.adapters.sqlcipher.action_repositories import (
    action_receipt_repository_facades,
    action_repository_facades,
)
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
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
