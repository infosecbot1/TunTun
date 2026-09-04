from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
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
    _sensitivity_values_up_to,
)
from tuntun_core.domain.profile import ConsentPurpose, ProfileClass
from tuntun_core.services.actions.parameter_binding import ActionParameterBindingVerifier
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol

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


class ChildMemoryConsentVerifierPort(Protocol):
    async def require_current_in_uow(
        self,
        uow: IdentityUnitOfWork,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> object: ...


class LocalMemoryProposalService:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        repository: MemoryRepositoryPort,
        clock: ClockPort,
        *,
        decision_parameter_verifier: ActionParameterBindingVerifier | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._repository = repository
        self._clock = clock
        self._decision_parameter_verifier = decision_parameter_verifier

    async def stage(
        self,
        draft: MemoryProposalDraft,
        context: ProposalContext,
    ) -> MemoryProposal:
        async with self._uow_factory() as uow:
            proposal = await self.stage_in_uow(uow, draft, context)
            await uow.commit()
        return proposal

    async def stage_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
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
                existing_draft = _proposal_draft_from_row(existing)
                if existing_draft != draft:
                    raise PermissionError("memory proposal idempotency conflict")
                return MemoryProposal(
                    draft=existing_draft,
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

        return await uow.run_sync(stage_in_tx)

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
            parameter_commitment = _decision_parameter_commitment(
                draft,
                command,
                auth,
                action_name=action_name,
                verifier=self._decision_parameter_verifier,
            )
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
        *,
        child_memory_consents: ChildMemoryConsentVerifierPort | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._clock = clock
        self._child_memory_consents = child_memory_consents

    async def query(
        self,
        query: MemoryQuery,
        context: MemoryReadContext,
    ) -> tuple[MemoryRecord, ...]:
        if type(query) is not MemoryQuery or type(context) is not MemoryReadContext:
            raise TypeError("memory query service requires exact contract values")
        if query.household_id != context.household_id:
            raise PermissionError("memory query authorization denied")
        now = self._clock.now()
        now_text = utc_storage(now)

        def authorize_in_tx(
            tx: UnitOfWorkProtocol,
        ) -> tuple[tuple[MemoryAudience, ...], UUID | None]:
            actor = _subject_profile_row(tx, context.household_id, context.actor_subject_id)
            target = _subject_profile_row(tx, query.household_id, query.subject_id)
            if actor is None or target is None:
                raise PermissionError("memory query authorization denied")
            _require_active_profile(actor)
            _require_active_profile(target)
            return _memory_query_authorization(actor, target)

        def query_in_tx(tx: UnitOfWorkProtocol) -> tuple[MemoryRecord, ...]:
            actor = _subject_profile_row(tx, context.household_id, context.actor_subject_id)
            target = _subject_profile_row(tx, query.household_id, query.subject_id)
            if actor is None or target is None:
                raise PermissionError("memory query authorization denied")
            _require_active_profile(actor)
            _require_active_profile(target)
            current_audiences, current_child_consent_subject_id = _memory_query_authorization(
                actor,
                target,
            )
            if current_child_consent_subject_id is not None and child_consent_subject_id is None:
                raise PermissionError("child durable memory consent required")
            if not current_audiences:
                return ()
            kind_placeholders = ",".join("?" for _ in query.kinds)
            audience_placeholders = ",".join("?" for _ in current_audiences)
            sensitivity_values = _sensitivity_values_up_to(query.maximum_sensitivity)
            sensitivity_placeholders = ",".join("?" for _ in sensitivity_values)
            rows = tx.exec_driver_sql(
                f"SELECT {_RECORD_COLUMNS} FROM memory_records "
                "WHERE household_id=? AND subject_id=? AND deleted_at IS NULL "
                f"AND kind IN ({kind_placeholders}) "
                f"AND audience IN ({audience_placeholders}) "
                f"AND sensitivity IN ({sensitivity_placeholders}) "
                "AND (valid_until IS NULL OR valid_until > ?) "
                "ORDER BY updated_at DESC, memory_id DESC LIMIT ?",
                (
                    str(query.household_id),
                    str(query.subject_id),
                    *(kind.value for kind in query.kinds),
                    *(audience.value for audience in current_audiences),
                    *sensitivity_values,
                    now_text,
                    query.limit,
                ),
            ).fetchall()
            return tuple(
                _memory_row_to_record(cast(_RowMappingSource, row)._mapping) for row in rows
            )

        async with self._uow_factory() as uow:
            allowed_audiences, child_consent_subject_id = await uow.run_sync(authorize_in_tx)
            if child_consent_subject_id is not None:
                await _require_child_memory_consent(
                    self._child_memory_consents,
                    uow=cast(IdentityUnitOfWork, uow),
                    child_subject_id=child_consent_subject_id,
                    now=now,
                )
            if not allowed_audiences:
                await uow.rollback()
                return ()
            records = await uow.run_sync(query_in_tx)
            await uow.rollback()
        return records

    async def authorize_record_body(
        self,
        record: MemoryRecord,
        context: MemoryReadContext,
    ) -> bool:
        """Authorize body decryption for one already-selected memory record.

        Export reads a single encrypted row before decrypting its body.  This
        method reuses the same actor/target/audience/child-consent policy as
        ``query`` and then rechecks that the exact record version is still live
        before the caller is allowed to decrypt the previously fetched body.
        """
        if type(record) is not MemoryRecord or type(context) is not MemoryReadContext:
            raise TypeError("memory record authorization requires exact contract values")
        if record.household_id != context.household_id:
            raise PermissionError("memory query authorization denied")
        now = self._clock.now()
        now_text = utc_storage(now)

        def authorize_in_tx(tx: UnitOfWorkProtocol) -> tuple[bool, UUID | None]:
            actor = _subject_profile_row(tx, context.household_id, context.actor_subject_id)
            target = _subject_profile_row(tx, record.household_id, record.subject_id)
            if actor is None or target is None:
                raise PermissionError("memory query authorization denied")
            _require_active_profile(actor)
            _require_active_profile(target)
            audiences, child_consent_subject_id = _memory_query_authorization(actor, target)
            return record.audience in audiences, child_consent_subject_id

        def recheck_in_tx(tx: UnitOfWorkProtocol) -> bool:
            actor = _subject_profile_row(tx, context.household_id, context.actor_subject_id)
            target = _subject_profile_row(tx, record.household_id, record.subject_id)
            if actor is None or target is None:
                raise PermissionError("memory query authorization denied")
            _require_active_profile(actor)
            _require_active_profile(target)
            current_audiences, _current_child_consent_subject_id = _memory_query_authorization(
                actor,
                target,
            )
            if record.audience not in current_audiences:
                return False
            row = tx.exec_driver_sql(
                f"SELECT {_RECORD_COLUMNS} FROM memory_records "
                "WHERE household_id=? AND subject_id=? AND memory_id=? AND version=? "
                "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?)",
                (
                    str(record.household_id),
                    str(record.subject_id),
                    str(record.memory_id),
                    record.version,
                    now_text,
                ),
            ).fetchone()
            if row is None:
                return False
            current = _memory_row_to_record(cast(_RowMappingSource, row)._mapping)
            return current.audience == record.audience

        async with self._uow_factory() as uow:
            may_read, child_consent_subject_id = await uow.run_sync(authorize_in_tx)
            if not may_read:
                await uow.rollback()
                return False
            if child_consent_subject_id is not None:
                await _require_child_memory_consent(
                    self._child_memory_consents,
                    uow=cast(IdentityUnitOfWork, uow),
                    child_subject_id=child_consent_subject_id,
                    now=now,
                )
            may_read_after_recheck = await uow.run_sync(recheck_in_tx)
            await uow.rollback()
        return may_read_after_recheck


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
    auth: AuthContext,
    *,
    action_name: str,
    verifier: ActionParameterBindingVerifier | None,
) -> Commitment:
    if command.edited_content is None:
        return draft.claim_commitment
    if command.decision_parameter_commitment is None or verifier is None:
        raise PermissionError("memory decision authorization denied")
    if command.decision_parameter_commitment != auth.binding.parameter_commitment:
        raise PermissionError("memory decision authorization denied")
    verifier.require(
        auth.binding,
        action_name=action_name,
        resource_type="memory",
        resource_id=draft.proposal_id,
        actor_id=draft.subject_id,
        parameters=_decision_parameters(command),
    )
    return auth.binding.parameter_commitment


def _decision_parameters(command: DecideMemoryProposal) -> dict[str, object]:
    return {
        "decision": command.decision,
        "edited_content": None
        if command.edited_content is None
        else command.edited_content.model_dump(mode="json"),
        "expected_version": command.expected_version,
        "proposal_id": str(command.proposal_id),
    }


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


async def _require_child_memory_consent(
    verifier: ChildMemoryConsentVerifierPort | None,
    *,
    uow: IdentityUnitOfWork,
    child_subject_id: UUID,
    now: datetime,
) -> None:
    if verifier is None:
        raise PermissionError("child durable memory consent required")
    try:
        await verifier.require_current_in_uow(
            uow,
            child_subject_id,
            ConsentPurpose.CHILD_DURABLE_MEMORY,
            now,
        )
    except Exception as error:
        raise PermissionError("child durable memory consent required") from error


def _memory_query_authorization(
    actor: Mapping[str, object],
    target: Mapping[str, object],
) -> tuple[tuple[MemoryAudience, ...], UUID | None]:
    actor_id = _uuid_field(actor["id"], "memory query actor id corrupt")
    target_id = _uuid_field(target["id"], "memory query target id corrupt")
    actor_class = str(actor["profile_class"])
    target_class = str(target["profile_class"])
    target_is_child = target_class in _CHILD_PROFILE_CLASSES
    actor_is_adult = actor_class in _ADULT_PROFILE_CLASSES
    same_subject = actor_id == target_id
    audiences: list[MemoryAudience] = []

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

    return tuple(dict.fromkeys(audiences)), target_id if target_is_child else None


def _is_exact_current_guardian(actor_id: UUID, target: Mapping[str, object]) -> bool:
    guardian_id = _optional_uuid_field(target["guardian_id"], "memory query guardian id corrupt")
    return guardian_id == actor_id and int(str(target["guardian_generation"])) >= 1
