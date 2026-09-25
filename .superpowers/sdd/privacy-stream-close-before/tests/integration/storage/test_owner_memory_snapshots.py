from __future__ import annotations

import importlib
import json
from dataclasses import FrozenInstanceError
from datetime import timedelta
from typing import Any, Literal
from uuid import UUID, uuid4

import pytest
import sqlalchemy as sa
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_contracts.actions import MemoryActionDraft
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.memory import ProposalContext
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.owner_memory_tokens import MemoryPageBoundary
from tuntun_core.api.identity_memory_dtos import MemoryFilter
from tuntun_core.services.storage_time import utc_storage

from tests.integration.storage import test_production_owner_passkeys as passkeys
from tests.integration.storage.test_owner_memory_mutations import (
    _owner_memory_runtime,
    _prepare,
    _verify,
)

pytestmark = pytest.mark.asyncio

_SNAPSHOT_MODULE = "tuntun_core.adapters.sqlcipher.owner_memory_snapshots"
_PREFERENCE_CONTENT = json.dumps(
    {
        "category": "voice",
        "key": "detail",
        "kind": "preference",
        "strength_micros": 900000,
        "value": "brief",
    },
    separators=(",", ":"),
    sort_keys=True,
)


def _snapshots() -> Any:
    return importlib.import_module(_SNAPSHOT_MODULE)


def _is_dml(statement: str) -> bool:
    return statement.lstrip().split(maxsplit=1)[0].upper() in {
        "DELETE",
        "INSERT",
        "REPLACE",
        "UPDATE",
    }


def _projects_memory_or_proposal_body(statement: str) -> bool:
    normalized = " ".join(statement.lower().split())
    if not normalized.startswith(("select ", "with ")):
        return False
    projection = normalized.split(" from ", maxsplit=1)[0]
    if "memory_records" in normalized:
        return "content_json" in projection or "*" in projection
    if "memory_proposals" in normalized:
        return any(
            field in projection
            for field in (
                "claim_commitment_json",
                "content_json",
                "reason",
                "source_receipt_ids_json",
                "*",
            )
        )
    # Authenticated direct-action reload is intentionally allowed to open its
    # encrypted envelope through the existing repository's wildcard projection.
    return False


def _clone_subject(
    connection: Any,
    *,
    source_id: UUID,
    subject_id: UUID,
    household_id: UUID | None = None,
    active: bool = True,
    revoked_at: str | None = None,
) -> None:
    connection.exec_driver_sql(
        "INSERT INTO subjects "
        "(id,household_id,guardian_id,guardian_generation,profile_class,"
        "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
        "active,authority_generation,version,next_reenrollment_reminder_at,created_at,"
        "updated_at,revoked_at) SELECT ?,COALESCE(?,household_id),NULL,0,'adult',"
        "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
        "?,authority_generation,version,next_reenrollment_reminder_at,created_at,updated_at,? "
        "FROM subjects WHERE id=?",
        (
            str(subject_id),
            None if household_id is None else str(household_id),
            int(active),
            revoked_at,
            str(source_id),
        ),
    )


def _insert_memory_record(
    connection: Any,
    *,
    memory_id: UUID,
    household_id: UUID,
    subject_id: UUID,
    created_at: Any,
    version: int = 1,
    kind: str = "preference",
    sensitivity: str = "personal",
    valid_until: Any | None = None,
    deleted: bool = False,
) -> None:
    deleted_at = utc_storage(created_at + timedelta(seconds=1)) if deleted else None
    connection.exec_driver_sql(
        "INSERT INTO memory_records "
        "(memory_id,household_id,subject_id,version,kind,audience,sensitivity,content_json,"
        "approved_proposal_id,source_receipt_ids_json,valid_until,created_at,updated_at,"
        "deleted_at,deleted_by_subject_id,deleted_proposal_id) "
        "VALUES(?,?,?,?,?,'subject_private',?,?,?,'[]',?,?,?,?,?,?)",
        (
            str(memory_id),
            str(household_id),
            str(subject_id),
            version,
            kind,
            sensitivity,
            _PREFERENCE_CONTENT,
            str(uuid4()),
            None if valid_until is None else utc_storage(valid_until),
            utc_storage(created_at),
            utc_storage(created_at),
            deleted_at,
            str(subject_id) if deleted else None,
            str(uuid4()) if deleted else None,
        ),
    )


def _insert_memory_proposal(
    connection: Any,
    *,
    proposal_id: UUID,
    household_id: UUID,
    subject_id: UUID,
    actor_id: UUID,
    target_memory_id: UUID | None,
    expected_memory_version: int | None,
    operation: str,
    status: str,
    created_at: Any,
    expires_at: Any,
) -> None:
    decision_fields = (
        (None, None, None)
        if status == "pending"
        else (utc_storage(created_at), str(actor_id), None)
    )
    is_delete = operation == "delete"
    is_create = operation == "create"
    connection.exec_driver_sql(
        "INSERT INTO memory_proposals "
        "(proposal_id,proposal_version,status,operation,household_id,subject_id,session_id,"
        "turn_id,actor_subject_id,idempotency_key,target_memory_id,expected_memory_version,"
        "kind,audience,sensitivity,content_json,confidence_micros,reason,claim_commitment_json,"
        "source_receipt_ids_json,expires_at,created_at,decided_at,decided_by_subject_id,"
        "decision_grant_id) VALUES(?,1,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            str(proposal_id),
            status,
            operation,
            str(household_id),
            str(subject_id),
            str(uuid4()),
            str(uuid4()),
            str(actor_id),
            str(uuid4()),
            None if is_create else str(target_memory_id),
            None if is_create else expected_memory_version,
            None if is_delete else "preference",
            None if is_delete else "subject_private",
            "personal",
            None if is_delete else _PREFERENCE_CONTENT,
            900000,
            "pending lifecycle",
            "{}",
            "[]",
            utc_storage(expires_at),
            utc_storage(created_at),
            *decision_fields,
        ),
    )


def _seed_subjectless_conversation_session(harness: Any) -> UUID:
    device_id, session_id = uuid4(), uuid4()
    with harness.database.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO devices "
            "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
            "signing_key_id,last_sequence,paired_at,revoked_at) "
            "VALUES(?,?,?,?,?,?,0,?,NULL)",
            (
                str(device_id),
                str(harness.context.principal.household_id),
                "reachy-mini",
                f"subjectless-{device_id}",
                b"s" * 32,
                "subjectless-action-test-v1",
                utc_storage(harness.clock.now()),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO sessions "
            "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
            "last_activity_at,closed_at) VALUES(?,?,?,'active',NULL,?,?,NULL)",
            (
                str(session_id),
                str(harness.context.principal.household_id),
                str(device_id),
                utc_storage(harness.clock.now()),
                utc_storage(harness.clock.now()),
            ),
        )
    return session_id


async def _stage_direct_deletes(
    harness: Any,
    memory_id: UUID,
    *,
    proposal_ids: tuple[UUID, ...],
    target_subject_id: UUID | None = None,
    expected_version: int = 1,
    expires_in: timedelta = timedelta(minutes=5),
    subjectless_actor: bool = False,
    origin: Literal["admin", "local"] = "admin",
    session_id: UUID | None = None,
) -> tuple[Any, ...]:
    principal = harness.context.principal
    target = harness.child_id if target_subject_id is None else target_subject_id
    actor = None if subjectless_actor else principal.subject_id
    staged: list[Any] = []
    async with harness.factory() as uow:
        for proposal_id in proposal_ids:
            proposal_context = ProposalContext(
                household_id=principal.household_id,
                subject_id=actor,
                actor_subject_id=actor,
                session_id=principal.admin_session_id if session_id is None else session_id,
                turn_id=uuid4(),
            )
            parameters = {
                "subject_id": target,
                "memory_id": memory_id,
                "expected_version": expected_version,
            }
            draft = MemoryActionDraft(
                proposal_id=proposal_id,
                schema_version="1.0",
                action_name="memory.delete",
                resource_type="memory",
                resource_id=memory_id,
                parameters_commitment=(
                    harness.actions.action_parameter_commitments.commit_private(
                        "action.parameters",
                        canonical_mapping_bytes(parameters),
                    )
                ),
                uncertainty_micros=0,
                expires_at=harness.clock.now() + expires_in,
                idempotency_key=uuid4(),
                subject_id=target,
                memory_id=memory_id,
                expected_version=expected_version,
            )
            source_id = await harness.actions.local_action_sources.issue_in_uow(
                uow,
                proposal_context,
                origin=origin,
            )
            harness.actions.action_provenance.attach_local(
                draft,
                proposal_context,
                source_receipt_id=source_id,
                origin=origin,
            )
            staged.append(
                await harness.actions.action_proposals.stage_in_uow(
                    uow,
                    draft,
                    proposal_context,
                )
            )
        await uow.commit()
    return tuple(staged)


async def test_candidate_rows_are_body_free_bounded_and_strictly_keyset_ordered(
    migrated_database: Any,
) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = passkeys._seed_owner_and_passkey(
        migrated_database.engine,
        private_key,
    )
    created_at = passkeys._NOW - timedelta(days=2)
    valid_until = passkeys._NOW + timedelta(days=2)
    inactive_id, revoked_id = UUID(int=50_001), UUID(int=50_002)
    other_household_id, other_subject_id = UUID(int=50_003), UUID(int=50_004)
    with migrated_database.engine.begin() as connection:
        _clone_subject(
            connection,
            source_id=subject_id,
            subject_id=inactive_id,
            active=False,
        )
        _clone_subject(
            connection,
            source_id=subject_id,
            subject_id=revoked_id,
            active=False,
            revoked_at=utc_storage(passkeys._NOW),
        )
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (
                str(other_household_id),
                b"other-household",
                "Asia/Singapore",
                utc_storage(passkeys._NOW),
            ),
        )
        _clone_subject(
            connection,
            source_id=subject_id,
            subject_id=other_subject_id,
            household_id=other_household_id,
        )
        for offset in range(130):
            _insert_memory_record(
                connection,
                memory_id=UUID(int=10_000 + offset),
                household_id=household_id,
                subject_id=subject_id,
                created_at=created_at,
                valid_until=valid_until,
            )
        for memory_id, row_household, row_subject, deleted in (
            (UUID(int=20_001), household_id, subject_id, True),
            (UUID(int=20_002), household_id, inactive_id, False),
            (UUID(int=20_003), household_id, revoked_id, False),
            (UUID(int=20_004), other_household_id, other_subject_id, False),
        ):
            _insert_memory_record(
                connection,
                memory_id=memory_id,
                household_id=row_household,
                subject_id=row_subject,
                created_at=created_at,
                valid_until=valid_until,
                deleted=deleted,
            )

    snapshots = _snapshots()
    filters = MemoryFilter(
        profile_id=subject_id,
        kinds=("preference",),
        sensitivity_bands=("personal",),
        created_after=created_at - timedelta(microseconds=1),
        created_before=created_at + timedelta(microseconds=1),
        expires_before=valid_until + timedelta(microseconds=1),
    )
    statements: list[str] = []

    def observe(
        connection: object,
        cursor: object,
        statement: str,
        parameters: object,
        context: object,
        executemany: bool,
    ) -> None:
        del connection, cursor, parameters, context, executemany
        statements.append(statement)

    sa.event.listen(migrated_database.engine, "before_cursor_execute", observe)
    try:
        async with AsyncUnitOfWorkFactory(migrated_database.engine)() as uow:
            first = await uow.run_sync(
                lambda tx: snapshots.select_memory_candidate_rows(
                    tx,
                    household_id,
                    filters,
                    None,
                )
            )
            boundary = MemoryPageBoundary(
                created_at=created_at,
                memory_id=UUID(first[-1][0]),
            )
            second = await uow.run_sync(
                lambda tx: snapshots.select_memory_candidate_rows(
                    tx,
                    household_id,
                    filters,
                    boundary,
                )
            )
            await uow.rollback()
    finally:
        sa.event.remove(migrated_database.engine, "before_cursor_execute", observe)

    assert type(first) is tuple and len(first) == 128
    assert type(second) is tuple and len(second) == 2
    assert all(
        type(row) is tuple and len(row) == 2 and type(row[0]) is str and type(row[1]) is str
        for row in first + second
    )
    assert [UUID(row[0]) for row in first + second] == [
        UUID(int=10_000 + offset) for offset in range(130)
    ]
    assert all(row[1] == utc_storage(created_at) for row in first + second)
    selects = [
        statement for statement in statements if statement.lstrip().upper().startswith("SELECT")
    ]
    assert len(selects) == 2
    assert not any(_projects_memory_or_proposal_body(statement) for statement in statements)
    normalized = " ".join(selects[0].lower().split())
    assert "select m.memory_id,m.created_at" in normalized
    assert "content_json" not in normalized
    assert "reason" not in normalized
    assert "claim" not in normalized
    assert "receipt" not in normalized


async def test_candidate_rows_honor_safe_filters_and_empty_authorityless_projections(
    migrated_database: Any,
) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = passkeys._seed_owner_and_passkey(
        migrated_database.engine,
        private_key,
    )
    created_at = passkeys._NOW - timedelta(days=1)
    with migrated_database.engine.begin() as connection:
        for offset, (kind, sensitivity, expiry) in enumerate(
            (
                ("preference", "public", None),
                ("semantic", "household", passkeys._NOW + timedelta(days=1)),
                ("preference", "personal", passkeys._NOW + timedelta(days=2)),
                ("preference", "sensitive", passkeys._NOW + timedelta(days=3)),
                ("preference", "restricted", passkeys._NOW + timedelta(days=4)),
            )
        ):
            _insert_memory_record(
                connection,
                memory_id=UUID(int=30_000 + offset),
                household_id=household_id,
                subject_id=subject_id,
                created_at=created_at + timedelta(seconds=offset),
                kind=kind,
                sensitivity=sensitivity,
                valid_until=expiry,
            )

    snapshots = _snapshots()
    async with AsyncUnitOfWorkFactory(migrated_database.engine)() as uow:
        high = await uow.run_sync(
            lambda tx: snapshots.select_memory_candidate_rows(
                tx,
                household_id,
                MemoryFilter(
                    profile_id=subject_id,
                    kinds=("preference",),
                    sensitivity_bands=("high",),
                    created_after=created_at + timedelta(seconds=2),
                    created_before=created_at + timedelta(seconds=5),
                    expires_before=passkeys._NOW + timedelta(days=5),
                ),
                None,
            )
        )
        review_empty = await uow.run_sync(
            lambda tx: snapshots.select_memory_candidate_rows(
                tx,
                household_id,
                MemoryFilter(review_before=passkeys._NOW),
                None,
            )
        )
        suspended_empty = await uow.run_sync(
            lambda tx: snapshots.select_memory_candidate_rows(
                tx,
                household_id,
                MemoryFilter(states=("suspended",)),
                None,
            )
        )
        await uow.rollback()
    assert tuple(UUID(row[0]) for row in high) == (UUID(int=30_003), UUID(int=30_004))
    assert review_empty == ()
    assert suspended_empty == ()


async def test_pending_direct_delete_uses_authenticated_actor_target_envelope(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as harness:
        intent, idempotency_key, prepared = await _prepare(harness)
        grant = await _verify(harness, prepared, idempotency_key)
        receipt = await harness.owner.mutations.execute(
            harness.context,
            intent,
            idempotency_key,
            grant.step_up_grant_id,
        )
        assert receipt.outcome == "executed"
        evidence = prepared.proposal.draft.child_decision_evidence
        assert evidence is not None
        memory_id = evidence.result_memory_id
        assert type(memory_id) is UUID

        principal = harness.context.principal
        proposal_context = ProposalContext(
            household_id=principal.household_id,
            subject_id=principal.subject_id,
            actor_subject_id=principal.subject_id,
            session_id=principal.admin_session_id,
            turn_id=uuid4(),
        )
        expected_version = 1
        parameters = {
            "subject_id": harness.child_id,
            "memory_id": memory_id,
            "expected_version": expected_version,
        }
        draft = MemoryActionDraft(
            proposal_id=uuid4(),
            schema_version="1.0",
            action_name="memory.delete",
            resource_type="memory",
            resource_id=memory_id,
            parameters_commitment=harness.actions.action_parameter_commitments.commit_private(
                "action.parameters",
                canonical_mapping_bytes(parameters),
            ),
            uncertainty_micros=0,
            expires_at=harness.clock.now() + timedelta(minutes=2),
            idempotency_key=uuid4(),
            subject_id=harness.child_id,
            memory_id=memory_id,
            expected_version=expected_version,
        )
        async with harness.factory() as uow:
            source_id = await harness.actions.local_action_sources.issue_in_uow(
                uow,
                proposal_context,
                origin="admin",
            )
            await uow.commit()
        harness.actions.action_provenance.attach_local(
            draft,
            proposal_context,
            source_receipt_id=source_id,
            origin="admin",
        )
        staged = await harness.actions.action_proposals.stage(draft, proposal_context)

        async with harness.factory() as uow:
            reloaded = await harness.actions.action_proposals.reload_validated_in_uow(
                uow,
                staged.proposal_id,
            )
            metadata = await harness.actions.memory_queries.load_metadata_in_uow(
                uow,
                memory_id,
            )
            await uow.rollback()
        assert reloaded == staged
        assert reloaded.status == "pending"
        assert reloaded.validated.binding.subject_id == principal.subject_id
        assert reloaded.validated.draft.subject_id == harness.child_id
        assert reloaded.validated.binding.subject_id != reloaded.validated.draft.subject_id
        assert reloaded.validated.draft.memory_id == memory_id
        assert reloaded.validated.draft.expected_version == expected_version
        assert metadata is not None
        assert metadata.memory_id == memory_id
        assert metadata.subject_id == harness.child_id
        assert metadata.version == expected_version

        memory_proposal_expiry = harness.clock.now() + timedelta(minutes=1)
        with harness.database.engine.begin() as connection:
            _insert_memory_proposal(
                connection,
                proposal_id=staged.proposal_id,
                household_id=principal.household_id,
                subject_id=harness.child_id,
                actor_id=principal.subject_id,
                target_memory_id=memory_id,
                expected_memory_version=expected_version,
                operation="delete",
                status="pending",
                created_at=harness.clock.now(),
                expires_at=memory_proposal_expiry,
            )

        snapshots = _snapshots()
        load_pending = snapshots.load_memory_pending_facts_in_uow
        statements: list[str] = []
        rollbacks = 0

        def observe(
            connection: object,
            cursor: object,
            statement: str,
            parameters: object,
            context: object,
            executemany: bool,
        ) -> None:
            del connection, cursor, parameters, context, executemany
            statements.append(statement)

        def record_rollback(connection: object) -> None:
            nonlocal rollbacks
            del connection
            rollbacks += 1

        sa.event.listen(harness.database.engine, "before_cursor_execute", observe)
        sa.event.listen(harness.database.engine, "rollback", record_rollback)
        try:
            async with harness.factory() as uow:
                pending = await load_pending(
                    uow,
                    metadata,
                    now=harness.clock.now(),
                    action_proposals=harness.actions.action_proposals,
                )
                await uow.rollback()
        finally:
            sa.event.remove(harness.database.engine, "before_cursor_execute", observe)
            sa.event.remove(harness.database.engine, "rollback", record_rollback)

        assert type(pending).__name__ == "MemoryPendingFacts"
        assert pending.pending_erasure is True
        assert pending.pending_lifecycle_actions == 2
        assert pending.next_change_at == memory_proposal_expiry
        with pytest.raises(FrozenInstanceError):
            pending.pending_erasure = False
        assert rollbacks == 1
        assert statements
        assert not any(_is_dml(statement) for statement in statements)
        assert not any(_projects_memory_or_proposal_body(statement) for statement in statements)


async def test_pending_direct_delete_accepts_authenticated_subjectless_actor_target(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as harness:
        intent, idempotency_key, prepared = await _prepare(harness)
        grant = await _verify(harness, prepared, idempotency_key)
        receipt = await harness.owner.mutations.execute(
            harness.context,
            intent,
            idempotency_key,
            grant.step_up_grant_id,
        )
        assert receipt.outcome == "executed"
        evidence = prepared.proposal.draft.child_decision_evidence
        assert evidence is not None and type(evidence.result_memory_id) is UUID
        memory_id = evidence.result_memory_id
        proposal_id = uuid4()
        session_id = _seed_subjectless_conversation_session(harness)

        (staged,) = await _stage_direct_deletes(
            harness,
            memory_id,
            proposal_ids=(proposal_id,),
            subjectless_actor=True,
            origin="local",
            session_id=session_id,
        )
        assert staged.proposal_id == proposal_id
        assert staged.validated.binding.subject_id is None
        assert staged.subject_authority_generation is None
        draft = staged.validated.draft
        assert type(draft) is MemoryActionDraft
        assert draft.subject_id == harness.child_id
        assert draft.memory_id == memory_id
        assert draft.expected_version == 1

        snapshots = _snapshots()
        async with harness.factory() as uow:
            metadata = await harness.actions.memory_queries.load_metadata_in_uow(
                uow,
                memory_id,
            )
            assert metadata is not None
            pending = await snapshots.load_memory_pending_facts_in_uow(
                uow,
                metadata,
                now=harness.clock.now(),
                action_proposals=harness.actions.action_proposals,
            )
            await uow.rollback()

        assert pending.pending_erasure is True
        assert pending.pending_lifecycle_actions == 1
        assert pending.next_change_at == staged.expires_at


async def test_memory_proposal_pending_facts_are_exact_and_capture_future_boundaries(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as harness:
        intent, idempotency_key, prepared = await _prepare(harness)
        grant = await _verify(harness, prepared, idempotency_key)
        await harness.owner.mutations.execute(
            harness.context,
            intent,
            idempotency_key,
            grant.step_up_grant_id,
        )
        evidence = prepared.proposal.draft.child_decision_evidence
        assert evidence is not None and type(evidence.result_memory_id) is UUID
        memory_id = evidence.result_memory_id
        principal = harness.context.principal
        now = harness.clock.now()
        other_memory_id = uuid4()
        other_household_id, other_subject_id = uuid4(), uuid4()
        with harness.database.engine.begin() as connection:
            _insert_memory_record(
                connection,
                memory_id=other_memory_id,
                household_id=principal.household_id,
                subject_id=harness.child_id,
                created_at=now - timedelta(days=1),
            )
            connection.exec_driver_sql(
                "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                "VALUES(?,?,?,?)",
                (
                    str(other_household_id),
                    b"other-household",
                    "Asia/Singapore",
                    utc_storage(now),
                ),
            )
            _clone_subject(
                connection,
                source_id=principal.subject_id,
                subject_id=other_subject_id,
                household_id=other_household_id,
            )
            other_household_memory = uuid4()
            _insert_memory_record(
                connection,
                memory_id=other_household_memory,
                household_id=other_household_id,
                subject_id=other_subject_id,
                created_at=now - timedelta(days=1),
            )
            cases = (
                # Included at creation equality; replace does not imply erasure.
                (
                    principal.household_id,
                    harness.child_id,
                    memory_id,
                    1,
                    "replace",
                    "pending",
                    now,
                    now + timedelta(seconds=20),
                ),
                # Included delete supplies pending erasure.
                (
                    principal.household_id,
                    harness.child_id,
                    memory_id,
                    1,
                    "delete",
                    "pending",
                    now,
                    now + timedelta(seconds=30),
                ),
                # Future creation is excluded from count but is a time boundary.
                (
                    principal.household_id,
                    harness.child_id,
                    memory_id,
                    1,
                    "replace",
                    "pending",
                    now + timedelta(seconds=10),
                    now + timedelta(seconds=40),
                ),
                # Old version.
                (
                    principal.household_id,
                    harness.child_id,
                    memory_id,
                    2,
                    "delete",
                    "pending",
                    now,
                    now + timedelta(seconds=40),
                ),
                # Wrong target.
                (
                    principal.household_id,
                    harness.child_id,
                    other_memory_id,
                    1,
                    "delete",
                    "pending",
                    now,
                    now + timedelta(seconds=40),
                ),
                # Wrong target subject.
                (
                    principal.household_id,
                    principal.subject_id,
                    memory_id,
                    1,
                    "delete",
                    "pending",
                    now,
                    now + timedelta(seconds=40),
                ),
                # Wrong household.
                (
                    other_household_id,
                    other_subject_id,
                    other_household_memory,
                    1,
                    "delete",
                    "pending",
                    now,
                    now + timedelta(seconds=40),
                ),
                # Closed proposal.
                (
                    principal.household_id,
                    harness.child_id,
                    memory_id,
                    1,
                    "delete",
                    "approved",
                    now - timedelta(seconds=1),
                    now + timedelta(seconds=40),
                ),
                # Expiry equality is excluded.
                (
                    principal.household_id,
                    harness.child_id,
                    memory_id,
                    1,
                    "delete",
                    "pending",
                    now - timedelta(seconds=10),
                    now,
                ),
            )
            for case in cases:
                _insert_memory_proposal(
                    connection,
                    proposal_id=uuid4(),
                    household_id=case[0],
                    subject_id=case[1],
                    actor_id=principal.subject_id,
                    target_memory_id=case[2],
                    expected_memory_version=case[3],
                    operation=case[4],
                    status=case[5],
                    created_at=case[6],
                    expires_at=case[7],
                )
            _insert_memory_proposal(
                connection,
                proposal_id=uuid4(),
                household_id=principal.household_id,
                subject_id=harness.child_id,
                actor_id=principal.subject_id,
                target_memory_id=None,
                expected_memory_version=None,
                operation="create",
                status="pending",
                created_at=now,
                expires_at=now + timedelta(seconds=40),
            )
            for offset in range(129):
                _insert_memory_proposal(
                    connection,
                    proposal_id=UUID(int=600_000 + offset),
                    household_id=principal.household_id,
                    subject_id=harness.child_id,
                    actor_id=principal.subject_id,
                    target_memory_id=memory_id,
                    expected_memory_version=1,
                    operation="replace",
                    status="pending",
                    created_at=now + timedelta(seconds=15),
                    expires_at=now + timedelta(seconds=50),
                )

        statements: list[str] = []

        def observe(
            connection: object,
            cursor: object,
            statement: str,
            parameters: object,
            context: object,
            executemany: bool,
        ) -> None:
            del connection, cursor, parameters, context, executemany
            statements.append(" ".join(statement.lower().split()))

        sa.event.listen(harness.database.engine, "before_cursor_execute", observe)
        async with harness.factory() as uow:
            try:
                metadata = await harness.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
                assert metadata is not None
                pending = await _snapshots().load_memory_pending_facts_in_uow(
                    uow,
                    metadata,
                    now=now,
                    action_proposals=harness.actions.action_proposals,
                )
                await uow.rollback()
            finally:
                sa.event.remove(harness.database.engine, "before_cursor_execute", observe)
        assert pending.pending_lifecycle_actions == 2
        assert pending.pending_erasure is True
        assert pending.next_change_at == now + timedelta(seconds=10)
        proposal_batches = [
            statement
            for statement in statements
            if statement.startswith("select proposal_id,household_id,subject_id,target_memory_id")
        ]
        assert len(proposal_batches) >= 2


async def test_direct_delete_scan_has_no_raw_cap_and_fails_on_sixty_fifth_exact_item(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as harness:
        intent, idempotency_key, prepared = await _prepare(harness)
        grant = await _verify(harness, prepared, idempotency_key)
        await harness.owner.mutations.execute(
            harness.context,
            intent,
            idempotency_key,
            grant.step_up_grant_id,
        )
        evidence = prepared.proposal.draft.child_decision_evidence
        assert evidence is not None and type(evidence.result_memory_id) is UUID
        memory_id = evidence.result_memory_id
        stale_ids = tuple(UUID(int=100_000 + offset) for offset in range(129))
        wrong_subject_id = UUID(int=200_000)
        closed_id = UUID(int=200_001)
        await _stage_direct_deletes(
            harness,
            memory_id,
            proposal_ids=stale_ids,
            expected_version=2,
        )
        await _stage_direct_deletes(
            harness,
            memory_id,
            proposal_ids=(wrong_subject_id,),
            target_subject_id=harness.context.principal.subject_id,
        )
        await _stage_direct_deletes(
            harness,
            memory_id,
            proposal_ids=(closed_id,),
        )
        with harness.database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE action_proposals SET status='expired' WHERE id=?",
                (str(closed_id),),
            )
        first_qualifying_id = UUID(int=300_000)
        await _stage_direct_deletes(
            harness,
            memory_id,
            proposal_ids=(first_qualifying_id,),
        )

        async with harness.factory() as uow:
            metadata = await harness.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
            assert metadata is not None
            statements: list[str] = []

            def observe(
                connection: object,
                cursor: object,
                statement: str,
                parameters: object,
                context: object,
                executemany: bool,
            ) -> None:
                del connection, cursor, parameters, context, executemany
                statements.append(" ".join(statement.lower().split()))

            sa.event.listen(harness.database.engine, "before_cursor_execute", observe)
            try:
                pending = await _snapshots().load_memory_pending_facts_in_uow(
                    uow,
                    metadata,
                    now=harness.clock.now(),
                    action_proposals=harness.actions.action_proposals,
                )
            finally:
                sa.event.remove(harness.database.engine, "before_cursor_execute", observe)
            await uow.rollback()
        assert pending.pending_lifecycle_actions == 1
        assert pending.pending_erasure is True
        assert pending.next_change_at == harness.clock.now() + timedelta(minutes=5)
        candidate_batches = [
            statement
            for statement in statements
            if statement.startswith("select id from action_proposals")
        ]
        assert len(candidate_batches) >= 2

        with harness.database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE action_proposals SET status='expired' WHERE id>=? AND id<=?",
                (str(stale_ids[0]), str(stale_ids[-1])),
            )
        qualifying_ids = tuple(UUID(int=300_001 + offset) for offset in range(63))
        await _stage_direct_deletes(
            harness,
            memory_id,
            proposal_ids=qualifying_ids,
        )
        async with harness.factory() as uow:
            pending = await _snapshots().load_memory_pending_facts_in_uow(
                uow,
                metadata,
                now=harness.clock.now(),
                action_proposals=harness.actions.action_proposals,
            )
            await uow.rollback()
        assert pending.pending_lifecycle_actions == 64
        assert pending.pending_erasure is True

        await _stage_direct_deletes(
            harness,
            memory_id,
            proposal_ids=(UUID(int=400_000),),
        )
        async with harness.factory() as uow:
            with pytest.raises(ValueError, match="pending.*64|64.*pending"):
                await _snapshots().load_memory_pending_facts_in_uow(
                    uow,
                    metadata,
                    now=harness.clock.now(),
                    action_proposals=harness.actions.action_proposals,
                )
            await uow.rollback()


async def test_direct_delete_future_start_and_index_envelope_contradiction(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as harness:
        intent, idempotency_key, prepared = await _prepare(harness)
        grant = await _verify(harness, prepared, idempotency_key)
        await harness.owner.mutations.execute(
            harness.context,
            intent,
            idempotency_key,
            grant.step_up_grant_id,
        )
        evidence = prepared.proposal.draft.child_decision_evidence
        assert evidence is not None and type(evidence.result_memory_id) is UUID
        memory_id = evidence.result_memory_id
        future_id, contradictory_id = UUID(int=500_000), UUID(int=500_001)
        await _stage_direct_deletes(
            harness,
            memory_id,
            proposal_ids=(future_id,),
            expires_in=timedelta(seconds=20),
        )
        now = harness.clock.now()
        with harness.database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE action_proposals SET created_at=? WHERE id=?",
                (utc_storage(now + timedelta(seconds=10)), str(future_id)),
            )
        async with harness.factory() as uow:
            metadata = await harness.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
            assert metadata is not None
            pending = await _snapshots().load_memory_pending_facts_in_uow(
                uow,
                metadata,
                now=now,
                action_proposals=harness.actions.action_proposals,
            )
            await uow.rollback()
        assert pending.pending_lifecycle_actions == 0
        assert pending.pending_erasure is False
        assert pending.next_change_at == now + timedelta(seconds=10)

        await _stage_direct_deletes(
            harness,
            memory_id,
            proposal_ids=(contradictory_id,),
        )
        with harness.database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE action_proposals SET policy_version='contradictory' WHERE id=?",
                (str(contradictory_id),),
            )
        async with harness.factory() as uow:
            with pytest.raises(PermissionError, match="action_(binding|proposal)"):
                await _snapshots().load_memory_pending_facts_in_uow(
                    uow,
                    metadata,
                    now=now,
                    action_proposals=harness.actions.action_proposals,
                )
            await uow.rollback()


async def test_snapshot_boundaries_reject_constructed_invalid_values(
    migrated_database: Any,
) -> None:
    snapshots = _snapshots()
    now = passkeys._NOW
    exact = snapshots.MemoryPendingFacts(
        pending_erasure=False,
        pending_lifecycle_actions=0,
        next_change_at=None,
    )
    assert type(exact) is snapshots.MemoryPendingFacts
    with pytest.raises(FrozenInstanceError):
        exact.pending_lifecycle_actions = 1
    for values in (
        {"pending_erasure": 0, "pending_lifecycle_actions": 0, "next_change_at": None},
        {"pending_erasure": False, "pending_lifecycle_actions": True, "next_change_at": None},
        {"pending_erasure": False, "pending_lifecycle_actions": -1, "next_change_at": None},
        {"pending_erasure": False, "pending_lifecycle_actions": 65, "next_change_at": None},
        {
            "pending_erasure": False,
            "pending_lifecycle_actions": 0,
            "next_change_at": now.replace(tzinfo=None),
        },
    ):
        with pytest.raises((TypeError, ValueError)):
            snapshots.MemoryPendingFacts(**values)

    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, _subject_id = passkeys._seed_owner_and_passkey(
        migrated_database.engine,
        private_key,
    )
    async with AsyncUnitOfWorkFactory(migrated_database.engine)() as uow:
        for invalid in (0, 129, True):
            with pytest.raises((TypeError, ValueError)):
                await uow.run_sync(
                    lambda tx, invalid=invalid: snapshots.select_memory_candidate_rows(
                        tx,
                        household_id,
                        MemoryFilter(),
                        None,
                        batch_size=invalid,
                    )
                )
        await uow.rollback()
