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
    MemoryQuery,
    MemoryReadContext,
    MemoryRecord,
    ProposalContext,
)
from tuntun_contracts.policy import AuthContext
from tuntun_contracts.ports import ClockPort, MemoryRepositoryPort
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.memory_repository import (
    _RECORD_COLUMNS,
    _ensure_active_subject,
    _insert_memory_record,
    _memory_content_from_json,
    _memory_content_json,
    _memory_kind,
    _memory_row_to_record,
    _optional_uuid_field,
    _receipt_ids_from_json,
    _receipt_ids_json,
    _replace_memory_record,
    _require_elevated_memory_auth,
)
from tuntun_core.domain.profile import ConsentPurpose, ProfileClass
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
_ADULT_PROFILE_CLASSES = frozenset({ProfileClass.OWNER.value, ProfileClass.ADULT.value})
_CHILD_PROFILE_CLASSES = frozenset({ProfileClass.K2.value, ProfileClass.N1.value})
_SUBJECT_PROFILE_COLUMNS = (
    "id,household_id,profile_class,guardian_id,guardian_generation,active,revoked_at"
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
            parameter_commitment = _decision_parameter_commitment(draft, command)
            _require_elevated_memory_auth(
                auth=auth,
                household_id=draft.household_id,
                subject_id=draft.subject_id,
                action_name=action_name,
                proposal_id=draft.proposal_id,
                resource_id=draft.proposal_id,
                parameter_commitment=parameter_commitment,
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


class LocalMemoryQueryService:
    """Authorized memory projection service.

    ``SqlMemoryRepository.query`` is storage-internal: this service is the public
    read boundary that evaluates actor profile, target profile, audience, and
    child durable-memory consent before any memory body is returned.
    """

    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        clock: ClockPort,
    ) -> None:
        self._uow_factory = uow_factory
        self._clock = clock

    async def query(
        self,
        query: MemoryQuery,
        context: MemoryReadContext,
    ) -> tuple[MemoryRecord, ...]:
        if type(query) is not MemoryQuery or type(context) is not MemoryReadContext:
            raise TypeError("memory query service requires exact contract values")
        if query.household_id != context.household_id:
            raise PermissionError("memory query authorization denied")
        now_text = utc_storage(self._clock.now())

        def query_in_tx(tx: UnitOfWorkProtocol) -> tuple[MemoryRecord, ...]:
            actor = _subject_profile_row(tx, context.household_id, context.actor_subject_id)
            target = _subject_profile_row(tx, query.household_id, query.subject_id)
            if actor is None or target is None:
                raise PermissionError("memory query authorization denied")
            _require_active_profile(actor)
            _require_active_profile(target)
            allowed_audiences = _authorized_memory_audiences(
                tx,
                actor,
                target,
                now_text=now_text,
            )
            if not allowed_audiences:
                return ()
            kind_placeholders = ",".join("?" for _ in query.kinds)
            audience_placeholders = ",".join("?" for _ in allowed_audiences)
            rows = tx.exec_driver_sql(
                f"SELECT {_RECORD_COLUMNS} FROM memory_records "
                "WHERE household_id=? AND subject_id=? AND deleted_at IS NULL "
                f"AND kind IN ({kind_placeholders}) "
                f"AND audience IN ({audience_placeholders}) "
                "AND sensitivity <= ? "
                "AND (valid_until IS NULL OR valid_until > ?) "
                "ORDER BY updated_at DESC, memory_id DESC LIMIT ?",
                (
                    str(query.household_id),
                    str(query.subject_id),
                    *(kind.value for kind in query.kinds),
                    *(audience.value for audience in allowed_audiences),
                    query.maximum_sensitivity.value,
                    now_text,
                    query.limit,
                ),
            ).fetchall()
            return tuple(
                _memory_row_to_record(cast(_RowMappingSource, row)._mapping) for row in rows
            )

        async with self._uow_factory() as uow:
            records = await uow.run_sync(query_in_tx)
            await uow.rollback()
        return records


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


def _decision_parameter_commitment(
    draft: MemoryProposalDraft,
    command: DecideMemoryProposal,
) -> Commitment:
    if command.edited_content is None:
        return draft.claim_commitment
    if (
        command.decision_parameter_commitment is None
        or command.decision_parameter_commitment == draft.claim_commitment
    ):
        raise PermissionError("memory decision authorization denied")
    return command.decision_parameter_commitment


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


def _subject_profile_row(
    tx: UnitOfWorkProtocol,
    household_id: UUID,
    subject_id: UUID,
) -> dict[str, object] | None:
    row = tx.exec_driver_sql(
        f"SELECT {_SUBJECT_PROFILE_COLUMNS} FROM subjects WHERE household_id=? AND id=?",
        (str(household_id), str(subject_id)),
    ).fetchone()
    if row is None:
        return None
    return dict(cast(_RowMappingSource, row)._mapping)


def _require_active_profile(row: Mapping[str, object]) -> None:
    if int(str(row["active"])) != 1 or row["revoked_at"] is not None:
        raise PermissionError("memory query authorization denied")


def _authorized_memory_audiences(
    tx: UnitOfWorkProtocol,
    actor: Mapping[str, object],
    target: Mapping[str, object],
    *,
    now_text: str,
) -> tuple[MemoryAudience, ...]:
    actor_id = _uuid_field(actor["id"], "memory query actor id corrupt")
    target_id = _uuid_field(target["id"], "memory query target id corrupt")
    actor_class = str(actor["profile_class"])
    target_class = str(target["profile_class"])
    target_is_child = target_class in _CHILD_PROFILE_CLASSES
    actor_is_adult = actor_class in _ADULT_PROFILE_CLASSES
    same_subject = actor_id == target_id
    audiences: list[MemoryAudience] = []

    if target_is_child:
        _require_current_child_durable_memory_consent(tx, target, now_text)

    if same_subject:
        audiences.append(MemoryAudience.SUBJECT_PRIVATE)
    if not target_is_child:
        if same_subject or actor_is_adult:
            audiences.append(MemoryAudience.HOUSEHOLD_ADULTS)
        audiences.append(MemoryAudience.HOUSEHOLD_ALL)
    elif same_subject:
        audiences.append(MemoryAudience.HOUSEHOLD_ALL)
    elif _is_exact_current_guardian(actor_id, target):
        audiences.extend((MemoryAudience.GUARDIAN_CHILD, MemoryAudience.HOUSEHOLD_ALL))

    return tuple(dict.fromkeys(audiences))


def _is_exact_current_guardian(actor_id: UUID, target: Mapping[str, object]) -> bool:
    guardian_id = _optional_uuid_field(target["guardian_id"], "memory query guardian id corrupt")
    return (
        guardian_id == actor_id
        and int(str(target["guardian_generation"])) >= 1
    )


def _require_current_child_durable_memory_consent(
    tx: UnitOfWorkProtocol,
    target: Mapping[str, object],
    now_text: str,
) -> None:
    target_id = _uuid_field(target["id"], "memory query target id corrupt")
    household_id = _uuid_field(target["household_id"], "memory query household id corrupt")
    guardian_id = _optional_uuid_field(target["guardian_id"], "memory query guardian id corrupt")
    guardian_generation = int(str(target["guardian_generation"]))
    if guardian_id is None or guardian_generation < 1:
        raise PermissionError("child durable memory consent required")
    row = tx.exec_driver_sql(
        "SELECT granted,actor_id,guardian_id,guardian_generation,created_at,expires_at "
        "FROM consent_receipts "
        "WHERE household_id=? AND subject_id=? AND purpose=? "
        "ORDER BY created_at DESC, id DESC LIMIT 1",
        (
            str(household_id),
            str(target_id),
            ConsentPurpose.CHILD_DURABLE_MEMORY.value,
        ),
    ).fetchone()
    if row is None:
        raise PermissionError("child durable memory consent required")
    current = dict(cast(_RowMappingSource, row)._mapping)
    if (
        int(str(current["granted"])) != 1
        or _uuid_field(current["actor_id"], "memory consent actor id corrupt") != guardian_id
        or _optional_uuid_field(current["guardian_id"], "memory consent guardian id corrupt")
        != guardian_id
        or int(str(current["guardian_generation"])) != guardian_generation
        or str(current["created_at"]) > now_text
        or current["expires_at"] is None
        or str(current["expires_at"]) <= now_text
    ):
        raise PermissionError("child durable memory consent required")
