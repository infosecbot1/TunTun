from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from tuntun_contracts.memory import ProposalContext
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.services.actions.source_receipts import AuditActionSourceReceiptService
from tuntun_testing.fake_clock import FakeClock  # type: ignore[import-untyped]

from tests.identity_support import task1_test_identity_keys

_NOW = datetime(2026, 9, 4, 21, 0, tzinfo=UTC)


def _context() -> ProposalContext:
    subject_id = uuid4()
    return ProposalContext(
        household_id=uuid4(),
        subject_id=subject_id,
        actor_subject_id=subject_id,
        session_id=uuid4(),
        turn_id=uuid4(),
    )


def _service(clock: FakeClock | None = None) -> AuditActionSourceReceiptService:
    keys = task1_test_identity_keys()
    return AuditActionSourceReceiptService(
        chain_key_id=keys.audit_chain.key_id,
        chain_root=keys.audit_chain.root_key,
        payload_key_id=keys.audit_payload.key_id,
        payload_root=keys.audit_payload.root_key,
        clock=clock or FakeClock(_NOW),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("origin", ("admin", "local"))
async def test_local_source_receipt_is_issued_and_reverified_in_same_uow(
    migrated_sqlcipher_engine,
    origin: str,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    service = _service()
    context = _context()
    try:
        async with factory() as uow:
            receipt_id = await service.issue_in_uow(uow, context, origin=origin)
            await service.require_persisted_source_in_uow(
                uow,
                receipt_id,
                origin=origin,
                household_id=context.household_id,
                subject_id=context.subject_id,
                session_id=context.session_id,
                turn_id=context.turn_id,
            )
            await uow.commit()

        async with factory() as reopened:
            await service.require_persisted_source_in_uow(
                reopened,
                receipt_id,
                origin=origin,
                household_id=context.household_id,
                subject_id=context.subject_id,
                session_id=context.session_id,
                turn_id=context.turn_id,
            )
            await reopened.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "substitution",
    ("origin", "household_id", "subject_id", "session_id", "turn_id"),
)
async def test_local_source_receipt_rejects_every_scope_substitution(
    migrated_sqlcipher_engine,
    substitution: str,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    service = _service()
    context = _context()
    try:
        async with factory() as uow:
            receipt_id = await service.issue_in_uow(uow, context, origin="local")
            await uow.commit()

        values = {
            "origin": "local",
            "household_id": context.household_id,
            "subject_id": context.subject_id,
            "session_id": context.session_id,
            "turn_id": context.turn_id,
        }
        values[substitution] = "admin" if substitution == "origin" else uuid4()
        async with factory() as uow:
            with pytest.raises(PermissionError, match="local_action_source_receipt_invalid"):
                await service.require_persisted_source_in_uow(
                    uow,
                    receipt_id,
                    **values,
                )
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_local_source_receipt_rejects_tampered_audit_body(
    migrated_sqlcipher_engine,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    service = _service()
    context = _context()
    try:
        async with factory() as uow:
            receipt_id = await service.issue_in_uow(uow, context, origin="local")
            await uow.commit()

        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql("DROP TRIGGER IF EXISTS audit_receipts_no_update")
            connection.exec_driver_sql(
                "UPDATE audit_receipts SET canonical_body_json=? WHERE id=?",
                ("{}", str(receipt_id)),
            )

        async with factory() as uow:
            with pytest.raises(PermissionError, match="local_action_source_receipt_invalid"):
                await service.require_persisted_source_in_uow(
                    uow,
                    receipt_id,
                    origin="local",
                    household_id=context.household_id,
                    subject_id=context.subject_id,
                    session_id=context.session_id,
                    turn_id=context.turn_id,
                )
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_local_source_receipt_rolls_back_with_caller_transaction(
    migrated_sqlcipher_engine,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    service = _service()
    context = _context()
    try:
        async with factory() as uow:
            receipt_id = await service.issue_in_uow(uow, context, origin="local")
            await uow.rollback()

        async with factory() as uow:
            with pytest.raises(PermissionError, match="local_action_source_receipt_invalid"):
                await service.require_persisted_source_in_uow(
                    uow,
                    receipt_id,
                    origin="local",
                    household_id=context.household_id,
                    subject_id=context.subject_id,
                    session_id=context.session_id,
                    turn_id=context.turn_id,
                )
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_local_source_receipt_expires_after_five_minutes(
    migrated_sqlcipher_engine,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    clock = FakeClock(_NOW)
    service = _service(clock)
    context = _context()
    try:
        async with factory() as uow:
            receipt_id = await service.issue_in_uow(uow, context, origin="local")
            await uow.commit()
        clock.advance(301)
        async with factory() as uow:
            with pytest.raises(PermissionError, match="local_action_source_receipt_invalid"):
                await service.require_persisted_source_in_uow(
                    uow,
                    receipt_id,
                    origin="local",
                    household_id=context.household_id,
                    subject_id=context.subject_id,
                    session_id=context.session_id,
                    turn_id=context.turn_id,
                )
            await uow.rollback()
    finally:
        await factory.aclose()
