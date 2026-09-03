from __future__ import annotations

from collections.abc import Mapping
from typing import Literal, Protocol, cast
from uuid import UUID, uuid4

from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.memory import (
    ApprovedMemory,
    DecideMemoryProposal,
    MemoryAudience,
    MemoryContent,
    MemoryProposal,
    MemoryProposalDraft,
    ProposalContext,
)
from tuntun_contracts.policy import AuthContext
from tuntun_contracts.ports import ClockPort, MemoryRepositoryPort
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.memory_repository import (
    _ensure_active_subject,
    _insert_memory_record,
    _memory_content_from_json,
    _memory_content_json,
    _memory_kind,
    _optional_uuid_field,
    _receipt_ids_from_json,
    _receipt_ids_json,
    _replace_memory_record,
    _require_elevated_memory_auth,
)
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_ProposalStatus = Literal["pending", "approved", "rejected", "expired"]
_ProposalOperation = Literal["create", "replace", "delete"]
_PROPOSAL_COLUMNS = (
    "proposal_id,proposal_version,status,operation,household_id,subject_id,"
    "session_id,turn_id,actor_subject_id,idempotency_key,target_memory_id,"
    "expected_memory_version,kind,audience,sensitivity,content_json,"
    "confidence_micros,reason,claim_commitment_json,source_receipt_ids_json,"
    "expires_at,created_at,decided_at,decided_by_subject_id,decision_grant_id"
)


class LocalMemoryProposalService:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        repository: MemoryRepositoryPort,
        clock: ClockPort,
    ) -> None:
        self._uow_factory = uow_factory
        self._repository = repository
        self._clock = clock

    async def stage(
        self,
        draft: MemoryProposalDraft,
        context: ProposalContext,
    ) -> MemoryProposal:
        if type(draft) is not MemoryProposalDraft or type(context) is not ProposalContext:
            raise TypeError("memory proposal stage requires exact contract values")
        if (
            context.household_id != draft.household_id
            or context.subject_id != draft.subject_id
            or context.session_id != draft.session_id
            or context.turn_id != draft.turn_id
            or context.actor_subject_id != draft.subject_id
        ):
            raise PermissionError("memory proposal authorization denied")
        now = self._clock.now()

        def stage_in_tx(tx: UnitOfWorkProtocol) -> MemoryProposal:
            _ensure_active_subject(tx, draft.household_id, draft.subject_id)
            existing = _proposal_row_by_idempotency(tx, draft)
            if existing is not None:
                if (
                    _uuid_field(existing["proposal_id"], "memory proposal id corrupt")
                    != draft.proposal_id
                ):
                    raise PermissionError("memory proposal idempotency conflict")
                return MemoryProposal(
                    draft=_proposal_draft_from_row(existing),
                    status=cast(_ProposalStatus, str(existing["status"])),
                )
            if draft.expires_at <= now:
                return MemoryProposal(draft=draft, status="expired")
            content_json = None if draft.content is None else _memory_content_json(draft.content)
            kind = None if draft.content is None else _memory_kind(draft.content).value
            tx.exec_driver_sql(
                "INSERT INTO memory_proposals "
                "(proposal_id,proposal_version,status,operation,household_id,subject_id,"
                "session_id,turn_id,actor_subject_id,idempotency_key,target_memory_id,"
                "expected_memory_version,kind,audience,sensitivity,content_json,"
                "confidence_micros,reason,claim_commitment_json,source_receipt_ids_json,"
                "expires_at,created_at,decided_at,decided_by_subject_id,decision_grant_id) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(draft.proposal_id),
                    1,
                    "pending",
                    draft.operation,
                    str(draft.household_id),
                    str(draft.subject_id),
                    str(draft.session_id),
                    str(draft.turn_id),
                    str(context.actor_subject_id),
                    str(draft.idempotency_key),
                    None if draft.target_memory_id is None else str(draft.target_memory_id),
                    draft.expected_version,
                    kind,
                    None if draft.audience is None else draft.audience.value,
                    draft.sensitivity.value,
                    content_json,
                    draft.confidence_micros,
                    draft.reason,
                    draft.claim_commitment.model_dump_json(),
                    _receipt_ids_json(draft.source_receipt_ids),
                    utc_storage(draft.expires_at),
                    utc_storage(now),
                    None,
                    None,
                    None,
                ),
            )
            return MemoryProposal(draft=draft, status="pending")

        async with self._uow_factory() as uow:
            proposal = await uow.run_sync(stage_in_tx)
            await uow.commit()
        return proposal

    async def decide(
        self,
        command: DecideMemoryProposal,
        auth: AuthContext,
    ) -> MemoryProposal:
        if type(command) is not DecideMemoryProposal or type(auth) is not AuthContext:
            raise TypeError("memory proposal decision requires exact contract values")

        def decide_in_tx(tx: UnitOfWorkProtocol) -> MemoryProposal:
            row = _proposal_row(tx, command.proposal_id)
            if row is None:
                raise PermissionError("memory decision authorization denied")
            draft = _proposal_draft_from_row(row)
            _ensure_active_subject(tx, draft.household_id, draft.subject_id)
            if row["status"] != "pending":
                raise PermissionError("memory decision authorization denied")
            action_name = _decision_action_name(command)
            _require_elevated_memory_auth(
                auth=auth,
                household_id=draft.household_id,
                subject_id=draft.subject_id,
                action_name=action_name,
                proposal_id=draft.proposal_id,
                resource_id=draft.proposal_id,
                parameter_commitment=draft.claim_commitment,
                session_id=draft.session_id,
                turn_id=draft.turn_id,
            )
            if int(str(row["proposal_version"])) != command.expected_version:
                raise PermissionError("memory proposal version mismatch")
            now = self._clock.now()
            now_text = utc_storage(now)
            if draft.expires_at <= now:
                _update_proposal_status(tx, draft, auth, "expired", now_text)
                return MemoryProposal(draft=draft, status="expired")
            if command.decision == "reject":
                _update_proposal_status(tx, draft, auth, "rejected", now_text)
                return MemoryProposal(draft=draft, status="rejected")
            _apply_approved_memory_decision(tx, draft, command, now_text)
            _update_proposal_status(tx, draft, auth, "approved", now_text)
            return MemoryProposal(draft=draft, status="approved")

        async with self._uow_factory() as uow:
            proposal = await uow.run_sync(decide_in_tx)
            await uow.commit()
        return proposal


def _proposal_row(
    tx: UnitOfWorkProtocol,
    proposal_id: UUID,
) -> dict[str, object] | None:
    row = tx.exec_driver_sql(
        f"SELECT {_PROPOSAL_COLUMNS} FROM memory_proposals WHERE proposal_id=?",
        (str(proposal_id),),
    ).fetchone()
    if row is None:
        return None
    return dict(cast(_RowMappingSource, row)._mapping)


def _proposal_row_by_idempotency(
    tx: UnitOfWorkProtocol,
    draft: MemoryProposalDraft,
) -> dict[str, object] | None:
    row = tx.exec_driver_sql(
        f"SELECT {_PROPOSAL_COLUMNS} FROM memory_proposals "
        "WHERE household_id=? AND subject_id=? AND idempotency_key=?",
        (str(draft.household_id), str(draft.subject_id), str(draft.idempotency_key)),
    ).fetchone()
    if row is None:
        return None
    return dict(cast(_RowMappingSource, row)._mapping)


class _RowMappingSource(Protocol):
    @property
    def _mapping(self) -> Mapping[str, object]: ...


def _proposal_draft_from_row(row: Mapping[str, object]) -> MemoryProposalDraft:
    content: MemoryContent | None = (
        None if row["content_json"] is None else _memory_content_from_json(row["content_json"])
    )
    return MemoryProposalDraft(
        proposal_id=_uuid_field(row["proposal_id"], "memory proposal id corrupt"),
        schema_version="1.0",
        operation=cast(_ProposalOperation, str(row["operation"])),
        household_id=_uuid_field(row["household_id"], "memory proposal household id corrupt"),
        subject_id=_uuid_field(row["subject_id"], "memory proposal subject id corrupt"),
        session_id=_uuid_field(row["session_id"], "memory proposal session id corrupt"),
        turn_id=_uuid_field(row["turn_id"], "memory proposal turn id corrupt"),
        idempotency_key=_uuid_field(
            row["idempotency_key"],
            "memory proposal idempotency key corrupt",
        ),
        content=content,
        audience=(None if row["audience"] is None else MemoryAudience(str(row["audience"]))),
        target_memory_id=_optional_uuid_field(
            row["target_memory_id"],
            "memory proposal target id corrupt",
        ),
        expected_version=(
            None
            if row["expected_memory_version"] is None
            else int(str(row["expected_memory_version"]))
        ),
        sensitivity=_sensitivity_from_row(row),
        confidence_micros=int(str(row["confidence_micros"])),
        reason=str(row["reason"]),
        claim_commitment=Commitment.model_validate_json(
            _json_field(row["claim_commitment_json"], "memory proposal commitment corrupt"),
            strict=True,
        ),
        source_receipt_ids=_receipt_ids_from_json(row["source_receipt_ids_json"]),
        expires_at=parse_utc_storage(str(row["expires_at"])),
    )


def _uuid_field(value: object, reason: str) -> UUID:
    if type(value) is not str or len(value) != 36:
        raise ValueError(reason)
    try:
        return UUID(value)
    except ValueError:
        raise ValueError(reason) from None


def _json_field(value: object, reason: str) -> str:
    if type(value) is not str or not value:
        raise ValueError(reason)
    return value


def _sensitivity_from_row(row: Mapping[str, object]) -> Sensitivity:
    return Sensitivity(str(row["sensitivity"]))


def _decision_action_name(command: DecideMemoryProposal) -> str:
    if command.decision == "reject":
        return "memory.reject"
    if command.edited_content is not None:
        return "memory.edit_approve"
    return "memory.approve"


def _update_proposal_status(
    tx: UnitOfWorkProtocol,
    draft: MemoryProposalDraft,
    auth: AuthContext,
    status: _ProposalStatus,
    now_text: str,
) -> None:
    if status == "pending":
        raise ValueError("pending proposal status cannot be written as a decision")
    updated = tx.exec_driver_sql(
        "UPDATE memory_proposals SET status=?,decided_at=?,decided_by_subject_id=?,"
        "decision_grant_id=? WHERE proposal_id=? AND proposal_version=? AND status='pending'",
        (
            status,
            now_text,
            str(auth.subject_id),
            None if auth.grant_id is None else str(auth.grant_id),
            str(draft.proposal_id),
            1,
        ),
    )
    if updated.rowcount != 1:
        raise PermissionError("memory decision authorization denied")


def _apply_approved_memory_decision(
    tx: UnitOfWorkProtocol,
    draft: MemoryProposalDraft,
    command: DecideMemoryProposal,
    now_text: str,
) -> None:
    if draft.operation == "delete":
        if command.edited_content is not None or draft.target_memory_id is None:
            raise PermissionError("memory decision authorization denied")
        _delete_memory_from_approved_proposal(tx, draft, now_text)
        return
    content = command.edited_content or draft.content
    if content is None or draft.audience is None:
        raise PermissionError("memory decision authorization denied")
    if draft.operation == "replace":
        if draft.target_memory_id is None:
            raise PermissionError("memory decision authorization denied")
        memory_id = draft.target_memory_id
    else:
        memory_id = uuid4()
    memory = ApprovedMemory(
        memory_id=memory_id,
        household_id=draft.household_id,
        subject_id=draft.subject_id,
        content=content,
        audience=draft.audience,
        sensitivity=draft.sensitivity,
        approved_proposal_id=draft.proposal_id,
        source_receipt_ids=draft.source_receipt_ids,
        valid_until=None,
    )
    if draft.operation == "create":
        _insert_memory_record(tx, memory, now_text=now_text)
        return
    if (
        draft.operation == "replace"
        and draft.target_memory_id is not None
        and draft.expected_version is not None
    ):
        _replace_memory_record(
            tx,
            draft.target_memory_id,
            draft.expected_version,
            memory,
            now_text=now_text,
        )
        return
    raise PermissionError("memory decision authorization denied")


def _delete_memory_from_approved_proposal(
    tx: UnitOfWorkProtocol,
    draft: MemoryProposalDraft,
    now_text: str,
) -> None:
    if draft.target_memory_id is None or draft.expected_version is None:
        raise PermissionError("memory decision authorization denied")
    row = tx.exec_driver_sql(
        "SELECT household_id,subject_id,version FROM memory_records "
        "WHERE memory_id=? AND deleted_at IS NULL",
        (str(draft.target_memory_id),),
    ).fetchone()
    if row is None:
        raise PermissionError("memory record authorization denied")
    target = dict(cast(_RowMappingSource, row)._mapping)
    if (
        _uuid_field(target["household_id"], "memory household id corrupt") != draft.household_id
        or _uuid_field(target["subject_id"], "memory subject id corrupt") != draft.subject_id
        or int(str(target["version"])) != draft.expected_version
    ):
        raise PermissionError("memory record authorization denied")
    updated = tx.exec_driver_sql(
        "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,deleted_proposal_id=?,"
        "updated_at=? WHERE memory_id=? AND version=? AND deleted_at IS NULL",
        (
            now_text,
            str(draft.subject_id),
            str(draft.proposal_id),
            now_text,
            str(draft.target_memory_id),
            draft.expected_version,
        ),
    )
    if updated.rowcount != 1:
        raise PermissionError("memory record authorization denied")
