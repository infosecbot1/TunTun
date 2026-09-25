from __future__ import annotations

from collections.abc import Callable, Mapping
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol, cast
from uuid import UUID, uuid4

from tuntun_contracts.actions import ValidatedActionProposal
from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.memory import (
    ApprovedMemory,
    DecideMemoryProposal,
    MemoryAudience,
    MemoryContent,
    MemoryKind,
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
    _require_non_child_memory_target,
    _require_non_child_subject,
    _sensitivity_values_up_to,
)
from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, ProfileClass
from tuntun_core.services.actions.parameter_binding import ActionParameterBindingVerifier
from tuntun_core.services.data_lifecycle.retention import default_memory_lifecycle
from tuntun_core.services.memory.child_authority import (
    AuthenticatedChildMemoryProposalAuthority,
    ChildMemoryProposalAuthority,
    MemoryChildAuthorityCommitments,
)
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
_MEMORY_EXPORT_METADATA_COLUMNS = (
    "memory_id,household_id,subject_id,version,kind,audience,sensitivity,valid_until"
)


@dataclass(frozen=True, slots=True)
class _MemoryExportRecordMetadata:
    memory_id: UUID
    household_id: UUID
    subject_id: UUID
    version: int
    kind: MemoryKind
    audience: MemoryAudience
    sensitivity: Sensitivity
    valid_until: datetime | None


@dataclass(frozen=True, slots=True)
class _ProfileAuthority:
    id: UUID
    household_id: UUID
    guardian_id: UUID | None
    guardian_generation: int
    profile_class: str
    authority_generation: int


class ChildMemoryConsentVerifierPort(Protocol):
    async def require_current_in_uow(
        self,
        uow: IdentityUnitOfWork,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> ConsentReceipt: ...


class LocalMemoryProposalService:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        repository: MemoryRepositoryPort,
        clock: ClockPort,
        *,
        decision_parameter_verifier: ActionParameterBindingVerifier | None = None,
        child_memory_consents: ChildMemoryConsentVerifierPort | None = None,
        child_authority_commitments: MemoryChildAuthorityCommitments | None = None,
        child_decisions: object | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._repository = repository
        self._clock = clock
        self._decision_parameter_verifier = decision_parameter_verifier
        self._child_memory_consents = child_memory_consents
        self._child_authority_commitments = child_authority_commitments
        self._child_decisions = child_decisions

    async def decide_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        command: DecideMemoryProposal,
        auth: AuthContext,
        *,
        action: ValidatedActionProposal,
    ) -> MemoryProposal:
        from .child_memory_decisions import SqlChildMemoryDecisionService

        if type(self._child_decisions) is not SqlChildMemoryDecisionService:
            raise PermissionError("child memory action-backed approval required")
        return await self._child_decisions.decide_in_uow(uow, command, auth, action=action)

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

        profile = await _load_exact_scoped_profile(
            uow,
            draft.household_id,
            draft.subject_id,
        )
        authority: AuthenticatedChildMemoryProposalAuthority | None = None
        if profile.profile_class in _CHILD_PROFILE_CLASSES:
            if self._child_memory_consents is None or self._child_authority_commitments is None:
                raise PermissionError("child memory proposal authority required")
            _require_child_proposal_draft(draft)
            guardian = await _load_current_active_guardian(uow, profile)
            try:
                receipt = await self._child_memory_consents.require_current_in_uow(
                    cast(IdentityUnitOfWork, uow),
                    profile.id,
                    ConsentPurpose.CHILD_DURABLE_MEMORY,
                    now,
                )
            except Exception as error:
                raise PermissionError("child durable memory consent required") from error
            _require_exact_child_consent(receipt, profile, guardian, now)
            unsigned = ChildMemoryProposalAuthority(
                proposal_id=draft.proposal_id,
                proposal_version=1,
                household_id=draft.household_id,
                subject_id=draft.subject_id,
                child_profile_class=cast(Literal["k2", "n1"], profile.profile_class),
                subject_authority_generation=profile.authority_generation,
                guardian_id=guardian.id,
                guardian_generation=profile.guardian_generation,
                child_consent_receipt_id=receipt.id,
                operation=cast(Literal["create", "replace"], draft.operation),
                audience=cast(
                    Literal["guardian_child", "household_all"],
                    cast(MemoryAudience, draft.audience).value,
                ),
                target_memory_id=draft.target_memory_id,
                target_memory_version=draft.expected_version,
                captured_at=now,
            )
            authority = AuthenticatedChildMemoryProposalAuthority(
                **unsigned.model_dump(mode="python"),
                commitment=self._child_authority_commitments.commit_proposal(
                    draft,
                    context,
                    unsigned,
                ),
            )

        def stage_in_tx(tx: UnitOfWorkProtocol) -> MemoryProposal:
            _ensure_active_subject(tx, draft.household_id, draft.subject_id)
            existing = _proposal_row_by_idempotency(tx, draft)
            if existing is not None:
                existing_draft = _proposal_draft_from_row(existing)
                if existing_draft != draft:
                    raise PermissionError("memory proposal idempotency conflict")
                stored_context = _proposal_context_from_row(existing)
                if stored_context != context:
                    raise PermissionError("memory proposal idempotency conflict")
                if authority is not None:
                    _require_current_stored_child_authority(
                        tx,
                        existing_draft,
                        stored_context,
                        authority,
                        cast(MemoryChildAuthorityCommitments, self._child_authority_commitments),
                    )
                elif _child_proposal_authority(tx, existing_draft.proposal_id, 1) is not None:
                    # Historical child capture cannot bypass current child
                    # eligibility by retrying through the adult branch.
                    raise PermissionError("child memory proposal authority changed")
                return MemoryProposal(
                    draft=existing_draft,
                    status=cast(_ProposalStatus, str(existing["status"])),
                )
            if draft.expires_at <= now:
                return MemoryProposal(draft=draft, status="expired")
            if authority is not None:
                _require_exact_child_replacement_target(tx, draft)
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
            if authority is not None:
                _insert_child_proposal_authority(tx, authority)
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
            _require_non_child_subject(tx, draft.household_id, draft.subject_id)
            if (
                _child_proposal_authority(tx, draft.proposal_id, command.expected_version)
                is not None
            ):
                raise PermissionError("child memory mutation requires action-backed approval")
            if draft.target_memory_id is not None:
                _require_non_child_memory_target(tx, draft.target_memory_id)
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

    async def query_for_profile_export(
        self,
        *,
        household_id: UUID,
        subject_id: UUID,
        actor_subject_id: UUID,
        limit: int = 64,
    ) -> tuple[MemoryRecord, ...]:
        if (
            type(household_id) is not UUID
            or type(subject_id) is not UUID
            or type(actor_subject_id) is not UUID
        ):
            raise TypeError("memory profile export requires exact UUID values")
        if type(limit) is not int or not 1 <= limit <= 64:
            raise ValueError("memory profile export limit invalid")
        now = self._clock.now()
        child_consent: ConsentReceipt | None = None

        def authorize_in_tx(
            tx: UnitOfWorkProtocol,
        ) -> tuple[tuple[MemoryAudience, ...], UUID | None]:
            actor = _subject_profile_row(tx, household_id, actor_subject_id)
            target = _subject_profile_row(tx, household_id, subject_id)
            if actor is None or target is None:
                raise PermissionError("memory query authorization denied")
            _require_active_profile(actor)
            _require_active_profile(target)
            return _memory_query_authorization(actor, target)

        def query_in_tx(tx: UnitOfWorkProtocol) -> tuple[_MemoryExportRecordMetadata, ...]:
            current_time = self._clock.now()
            now_text = utc_storage(current_time)
            actor = _subject_profile_row(tx, household_id, actor_subject_id)
            target = _subject_profile_row(tx, household_id, subject_id)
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
            if current_child_consent_subject_id is not None and not _child_consent_matches_in_tx(
                tx, target, child_consent, current_time
            ):
                return ()
            if not current_audiences:
                return ()
            audience_placeholders = ",".join("?" for _ in current_audiences)
            sensitivity_values = _sensitivity_values_up_to(Sensitivity.RESTRICTED)
            sensitivity_placeholders = ",".join("?" for _ in sensitivity_values)
            rows = tx.exec_driver_sql(
                f"SELECT {_MEMORY_EXPORT_METADATA_COLUMNS} FROM memory_records "
                "WHERE household_id=? AND subject_id=? AND deleted_at IS NULL "
                f"AND audience IN ({audience_placeholders}) "
                f"AND sensitivity IN ({sensitivity_placeholders}) "
                "AND (valid_until IS NULL OR valid_until > ?) "
                "ORDER BY updated_at DESC, memory_id DESC LIMIT ?",
                (
                    str(household_id),
                    str(subject_id),
                    *(audience.value for audience in current_audiences),
                    *sensitivity_values,
                    now_text,
                    limit,
                ),
            ).fetchall()
            return tuple(
                _memory_export_metadata_from_row(cast(_RowMappingSource, row)._mapping)
                for row in rows
            )

        async with self._uow_factory() as uow:
            allowed_audiences, child_consent_subject_id = await uow.run_sync(authorize_in_tx)
            await uow.rollback()
        if child_consent_subject_id is not None:
            child_consent = await _require_child_memory_consent_detached(
                self._child_memory_consents,
                household_id=household_id,
                child_subject_id=child_consent_subject_id,
                now=now,
            )
        async with self._uow_factory() as uow:
            if not allowed_audiences:
                await uow.rollback()
                return ()
            metadata_rows = await uow.run_sync(query_in_tx)
            await uow.rollback()
        records: list[MemoryRecord] = []
        for metadata in metadata_rows:
            record = await self._read_profile_export_record_body(
                metadata,
                actor_subject_id=actor_subject_id,
            )
            if record is not None:
                records.append(record)
        return tuple(records)

    async def _read_profile_export_record_body(
        self,
        metadata: _MemoryExportRecordMetadata,
        *,
        actor_subject_id: UUID,
    ) -> MemoryRecord | None:
        now = self._clock.now()
        child_consent: ConsentReceipt | None = None

        def authorize_in_tx(tx: UnitOfWorkProtocol) -> tuple[bool, UUID | None]:
            actor = _subject_profile_row(tx, metadata.household_id, actor_subject_id)
            target = _subject_profile_row(tx, metadata.household_id, metadata.subject_id)
            if actor is None or target is None:
                return False, None
            _require_active_profile(actor)
            _require_active_profile(target)
            audiences, child_consent_subject_id = _memory_query_authorization(actor, target)
            return metadata.audience in audiences, child_consent_subject_id

        def recheck_and_read_in_tx(tx: UnitOfWorkProtocol) -> MemoryRecord | None:
            current_time = self._clock.now()
            now_text = utc_storage(current_time)
            actor = _subject_profile_row(tx, metadata.household_id, actor_subject_id)
            target = _subject_profile_row(tx, metadata.household_id, metadata.subject_id)
            if actor is None or target is None:
                return None
            _require_active_profile(actor)
            _require_active_profile(target)
            current_audiences, current_child_consent_subject_id = _memory_query_authorization(
                actor,
                target,
            )
            if current_child_consent_subject_id is not None and child_consent_subject_id is None:
                return None
            if current_child_consent_subject_id is not None and not _child_consent_matches_in_tx(
                tx, target, child_consent, current_time
            ):
                return None
            if metadata.audience not in current_audiences:
                return None
            row = tx.exec_driver_sql(
                f"SELECT {_MEMORY_EXPORT_METADATA_COLUMNS} FROM memory_records "
                "WHERE household_id=? AND subject_id=? AND memory_id=? AND version=? "
                "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?)",
                (
                    str(metadata.household_id),
                    str(metadata.subject_id),
                    str(metadata.memory_id),
                    metadata.version,
                    now_text,
                ),
            ).fetchone()
            if row is None:
                return None
            current_metadata = _memory_export_metadata_from_row(
                cast(_RowMappingSource, row)._mapping,
            )
            if not _memory_export_metadata_matches(current_metadata, metadata):
                return None
            valid_until_clause = (
                "valid_until IS NULL" if metadata.valid_until is None else "valid_until=?"
            )
            valid_until_params: tuple[object, ...] = (
                () if metadata.valid_until is None else (utc_storage(metadata.valid_until),)
            )
            body_row = tx.exec_driver_sql(
                "SELECT content_json FROM memory_records "
                "WHERE household_id=? AND subject_id=? AND memory_id=? AND version=? "
                "AND kind=? AND audience=? AND sensitivity=? "
                f"AND {valid_until_clause} "
                "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?)",
                (
                    str(metadata.household_id),
                    str(metadata.subject_id),
                    str(metadata.memory_id),
                    metadata.version,
                    metadata.kind.value,
                    metadata.audience.value,
                    metadata.sensitivity.value,
                    *valid_until_params,
                    now_text,
                ),
            ).fetchone()
            if body_row is None:
                return None
            body = cast(_RowMappingSource, body_row)._mapping
            try:
                return _memory_row_to_record(
                    _memory_export_record_row(metadata, body["content_json"])
                )
            except ValueError:
                return None

        async with self._uow_factory() as uow:
            may_read, child_consent_subject_id = await uow.run_sync(authorize_in_tx)
            await uow.rollback()
        if not may_read:
            return None
        if child_consent_subject_id is not None:
            try:
                child_consent = await _require_child_memory_consent_detached(
                    self._child_memory_consents,
                    household_id=metadata.household_id,
                    child_subject_id=child_consent_subject_id,
                    now=now,
                )
            except PermissionError:
                return None
        async with self._uow_factory() as uow:
            record = await uow.run_sync(recheck_and_read_in_tx)
            await uow.rollback()
        return record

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
        expected_metadata = _memory_export_metadata_from_record(record)
        child_consent: ConsentReceipt | None = None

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
            return _memory_export_record_current_in_tx(
                tx, expected_metadata, context, child_consent, self._clock.now()
            )

        async with self._uow_factory() as uow:
            may_read, child_consent_subject_id = await uow.run_sync(authorize_in_tx)
            await uow.rollback()
        if not may_read:
            return False
        if child_consent_subject_id is not None:
            child_consent = await _require_child_memory_consent_detached(
                self._child_memory_consents,
                household_id=record.household_id,
                child_subject_id=child_consent_subject_id,
                now=now,
            )
        async with self._uow_factory() as uow:
            may_read_after_recheck = await uow.run_sync(recheck_in_tx)
            await uow.rollback()
        return may_read_after_recheck

    async def authorize_profile_export_records(
        self,
        records: tuple[MemoryRecord, ...],
        context: MemoryReadContext,
        *,
        revalidate_profile: Callable[[UnitOfWorkProtocol], None],
    ) -> tuple[MemoryRecord, ...]:
        """Validate the whole selected set in one snapshot after detached policy work."""
        if (
            type(context) is not MemoryReadContext
            or type(records) is not tuple
            or len(records) > 64
        ):
            raise TypeError("memory profile export authorization requires bounded exact values")
        if any(type(record) is not MemoryRecord for record in records):
            raise TypeError("memory profile export authorization requires exact records")
        if any(record.household_id != context.household_id for record in records):
            raise PermissionError("memory query authorization denied")

        def consent_subjects_in_tx(tx: UnitOfWorkProtocol) -> tuple[UUID | None, ...]:
            actor = _subject_profile_row(tx, context.household_id, context.actor_subject_id)
            if actor is None:
                raise PermissionError("memory query authorization denied")
            _require_active_profile(actor)
            subjects: list[UUID | None] = []
            for record in records:
                target = _subject_profile_row(tx, record.household_id, record.subject_id)
                if target is None:
                    raise PermissionError("memory query authorization denied")
                _require_active_profile(target)
                _, child_id = _memory_query_authorization(actor, target)
                subjects.append(child_id)
            return tuple(subjects)

        async with self._uow_factory() as uow:
            consent_subjects = await uow.run_sync(consent_subjects_in_tx)
            await uow.rollback()
        consents: list[ConsentReceipt | None] = []
        for child_id in consent_subjects:
            consent = None
            if child_id is not None:
                with suppress(PermissionError):
                    consent = await _require_child_memory_consent_detached(
                        self._child_memory_consents,
                        household_id=context.household_id,
                        child_subject_id=child_id,
                        now=self._clock.now(),
                    )
            consents.append(consent)

        def recheck_records_in_tx(tx: UnitOfWorkProtocol) -> tuple[MemoryRecord, ...]:
            now = self._clock.now()
            revalidate_profile(tx)
            return tuple(
                record
                for record, consent in zip(records, consents, strict=True)
                if _memory_export_record_current_in_tx(
                    tx, _memory_export_metadata_from_record(record), context, consent, now
                )
            )

        async with self._uow_factory() as uow:
            current_records = await uow.run_sync(recheck_records_in_tx)
            await uow.rollback()
        return current_records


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


async def _load_exact_scoped_profile(
    uow: AsyncUnitOfWorkProtocol,
    household_id: UUID,
    subject_id: UUID,
) -> _ProfileAuthority:
    profiles = getattr(uow, "profiles", None)
    if profiles is not None:
        try:
            profile = await profiles.get_scoped(household_id, subject_id)
        except KeyError:
            raise PermissionError("memory proposal authorization denied") from None
        if not profile.active or profile.revoked_at is not None:
            raise PermissionError("memory proposal authorization denied")
        return _ProfileAuthority(
            id=profile.id,
            household_id=profile.household_id,
            guardian_id=profile.guardian_id,
            guardian_generation=profile.guardian_generation,
            profile_class=profile.profile_class.value,
            authority_generation=profile.authority_generation,
        )

    def load(tx: UnitOfWorkProtocol) -> _ProfileAuthority:
        row = tx.exec_driver_sql(
            "SELECT id,household_id,guardian_id,guardian_generation,profile_class,"
            "active,authority_generation,revoked_at FROM subjects "
            "WHERE household_id=? AND id=?",
            (str(household_id), str(subject_id)),
        ).fetchone()
        if row is None:
            raise PermissionError("memory proposal authorization denied")
        value = dict(cast(_RowMappingSource, row)._mapping)
        if int(str(value["active"])) != 1 or value["revoked_at"] is not None:
            raise PermissionError("memory proposal authorization denied")
        return _ProfileAuthority(
            id=_uuid_field(value["id"], "memory proposal subject corrupt"),
            household_id=_uuid_field(
                value["household_id"],
                "memory proposal subject corrupt",
            ),
            guardian_id=_optional_uuid_field(
                value["guardian_id"],
                "memory proposal guardian corrupt",
            ),
            guardian_generation=int(str(value["guardian_generation"])),
            profile_class=str(value["profile_class"]),
            authority_generation=_positive_int_field(
                value["authority_generation"],
                "memory proposal authority generation corrupt",
            ),
        )

    return await uow.run_sync(load)


async def _load_current_active_guardian(
    uow: AsyncUnitOfWorkProtocol,
    child: _ProfileAuthority,
) -> _ProfileAuthority:
    guardian_id = child.guardian_id
    if guardian_id is None or child.guardian_generation < 1:
        raise PermissionError("current active child guardian required")
    guardian = await _load_exact_scoped_profile(uow, child.household_id, guardian_id)
    if guardian.profile_class not in _ADULT_PROFILE_CLASSES:
        raise PermissionError("current active child guardian required")
    return guardian


def _require_child_proposal_draft(draft: MemoryProposalDraft) -> None:
    if (
        draft.operation == "delete"
        or draft.content is None
        or _memory_kind(draft.content) is MemoryKind.WORKING
        or draft.audience not in {MemoryAudience.GUARDIAN_CHILD, MemoryAudience.HOUSEHOLD_ALL}
    ):
        raise PermissionError("child memory proposal authorization denied")


def _require_exact_child_consent(
    receipt: object,
    child: _ProfileAuthority,
    guardian: _ProfileAuthority,
    now: datetime,
) -> None:
    if (
        type(receipt) is not ConsentReceipt
        or receipt.household_id != child.household_id
        or receipt.subject_id != child.id
        or receipt.purpose is not ConsentPurpose.CHILD_DURABLE_MEMORY
        or not receipt.granted
        or receipt.created_at > now
        or (receipt.expires_at is not None and receipt.expires_at <= now)
        or receipt.actor_id != guardian.id
        or receipt.guardian_id != guardian.id
        or receipt.guardian_generation != child.guardian_generation
        or child.guardian_id != guardian.id
    ):
        raise PermissionError("child durable memory consent required")


def _proposal_context_from_row(row: Mapping[str, object]) -> ProposalContext:
    return ProposalContext(
        household_id=_uuid_field(row["household_id"], "memory proposal context corrupt"),
        subject_id=_uuid_field(row["subject_id"], "memory proposal context corrupt"),
        actor_subject_id=_uuid_field(
            row["actor_subject_id"],
            "memory proposal context corrupt",
        ),
        session_id=_uuid_field(row["session_id"], "memory proposal context corrupt"),
        turn_id=_uuid_field(row["turn_id"], "memory proposal context corrupt"),
    )


def _require_exact_child_replacement_target(
    tx: UnitOfWorkProtocol,
    draft: MemoryProposalDraft,
) -> None:
    if draft.operation != "replace":
        return
    row = tx.exec_driver_sql(
        "SELECT household_id,subject_id,version FROM memory_records "
        "WHERE memory_id=? AND deleted_at IS NULL",
        (str(draft.target_memory_id),),
    ).fetchone()
    if row is None:
        raise PermissionError("child memory replacement target invalid")
    target = dict(cast(_RowMappingSource, row)._mapping)
    if (
        target["household_id"] != str(draft.household_id)
        or target["subject_id"] != str(draft.subject_id)
        or type(target["version"]) is not int
        or target["version"] != draft.expected_version
    ):
        raise PermissionError("child memory replacement target invalid")


def _insert_child_proposal_authority(
    tx: UnitOfWorkProtocol,
    authority: AuthenticatedChildMemoryProposalAuthority,
) -> None:
    tx.exec_driver_sql(
        "INSERT INTO memory_proposal_child_authorities "
        "(proposal_id,proposal_version,household_id,subject_id,child_profile_class,"
        "subject_authority_generation,guardian_id,guardian_generation,"
        "child_consent_receipt_id,operation,audience,target_memory_id,"
        "target_memory_version,captured_at,commitment_json) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            str(authority.proposal_id),
            authority.proposal_version,
            str(authority.household_id),
            str(authority.subject_id),
            authority.child_profile_class,
            authority.subject_authority_generation,
            str(authority.guardian_id),
            authority.guardian_generation,
            str(authority.child_consent_receipt_id),
            authority.operation,
            authority.audience,
            None if authority.target_memory_id is None else str(authority.target_memory_id),
            authority.target_memory_version,
            utc_storage(authority.captured_at),
            authority.commitment.model_dump_json(),
        ),
    )


def _child_proposal_authority(
    tx: UnitOfWorkProtocol,
    proposal_id: UUID,
    proposal_version: int,
) -> AuthenticatedChildMemoryProposalAuthority | None:
    row = tx.exec_driver_sql(
        "SELECT * FROM memory_proposal_child_authorities "
        "WHERE proposal_id=? AND proposal_version=?",
        (str(proposal_id), proposal_version),
    ).fetchone()
    if row is None:
        return None
    value = dict(cast(_RowMappingSource, row)._mapping)
    try:
        return AuthenticatedChildMemoryProposalAuthority(
            proposal_id=_uuid_field(value["proposal_id"], "child authority corrupt"),
            proposal_version=_positive_int_field(
                value["proposal_version"],
                "child authority corrupt",
            ),
            household_id=_uuid_field(value["household_id"], "child authority corrupt"),
            subject_id=_uuid_field(value["subject_id"], "child authority corrupt"),
            child_profile_class=cast(Literal["k2", "n1"], str(value["child_profile_class"])),
            subject_authority_generation=_positive_int_field(
                value["subject_authority_generation"],
                "child authority corrupt",
            ),
            guardian_id=_uuid_field(value["guardian_id"], "child authority corrupt"),
            guardian_generation=_positive_int_field(
                value["guardian_generation"],
                "child authority corrupt",
            ),
            child_consent_receipt_id=_uuid_field(
                value["child_consent_receipt_id"],
                "child authority corrupt",
            ),
            operation=cast(Literal["create", "replace"], str(value["operation"])),
            audience=cast(
                Literal["guardian_child", "household_all"],
                str(value["audience"]),
            ),
            target_memory_id=_optional_uuid_field(
                value["target_memory_id"],
                "child authority corrupt",
            ),
            target_memory_version=(
                None
                if value["target_memory_version"] is None
                else _positive_int_field(value["target_memory_version"], "child authority corrupt")
            ),
            captured_at=parse_utc_storage(str(value["captured_at"])),
            commitment=Commitment.model_validate_json(
                _json_field(value["commitment_json"], "child authority corrupt"),
                strict=True,
            ),
        )
    except (TypeError, ValueError):
        raise PermissionError("child memory proposal authority invalid") from None


def _require_current_stored_child_authority(
    tx: UnitOfWorkProtocol,
    draft: MemoryProposalDraft,
    context: ProposalContext,
    current: AuthenticatedChildMemoryProposalAuthority,
    commitments: MemoryChildAuthorityCommitments,
) -> None:
    stored = _child_proposal_authority(tx, draft.proposal_id, 1)
    if stored is None:
        raise PermissionError("child memory proposal authority required")
    commitments.require_proposal(draft, context, stored)
    # Class remains authenticated historical data; current K2/N1 membership is
    # checked while capturing current authority, without requiring class equality.
    ignored = {"captured_at", "commitment", "child_profile_class"}
    if stored.model_dump(mode="python", exclude=ignored) != current.model_dump(
        mode="python",
        exclude=ignored,
    ):
        raise PermissionError("child memory proposal authority changed")


class _RowMappingSource(Protocol):
    @property
    def _mapping(self) -> Mapping[str, object]: ...


def _memory_export_metadata_from_record(record: MemoryRecord) -> _MemoryExportRecordMetadata:
    return _MemoryExportRecordMetadata(
        memory_id=record.memory_id,
        household_id=record.household_id,
        subject_id=record.subject_id,
        version=record.version,
        kind=_memory_kind(record.content),
        audience=record.audience,
        sensitivity=record.sensitivity,
        valid_until=record.valid_until,
    )


def _memory_export_metadata_from_row(
    row: Mapping[str, object],
) -> _MemoryExportRecordMetadata:
    reason = "memory export metadata corrupt"
    return _MemoryExportRecordMetadata(
        memory_id=_uuid_field(row["memory_id"], reason),
        household_id=_uuid_field(row["household_id"], reason),
        subject_id=_uuid_field(row["subject_id"], reason),
        version=_positive_int_field(row["version"], reason),
        kind=_memory_kind_field(row["kind"], reason),
        audience=_memory_audience_field(row["audience"], reason),
        sensitivity=_sensitivity_field(row["sensitivity"], reason),
        valid_until=_optional_utc_field(row["valid_until"], reason),
    )


def _memory_export_record_row(
    metadata: _MemoryExportRecordMetadata,
    content_json: object,
) -> Mapping[str, object]:
    return {
        "memory_id": str(metadata.memory_id),
        "household_id": str(metadata.household_id),
        "subject_id": str(metadata.subject_id),
        "version": metadata.version,
        "kind": metadata.kind.value,
        "audience": metadata.audience.value,
        "sensitivity": metadata.sensitivity.value,
        "content_json": content_json,
        "valid_until": None if metadata.valid_until is None else utc_storage(metadata.valid_until),
    }


def _memory_export_metadata_matches(
    current: _MemoryExportRecordMetadata,
    expected: _MemoryExportRecordMetadata,
) -> bool:
    return (
        current.memory_id == expected.memory_id
        and current.household_id == expected.household_id
        and current.subject_id == expected.subject_id
        and current.version == expected.version
        and current.kind == expected.kind
        and current.audience == expected.audience
        and current.sensitivity == expected.sensitivity
        and current.valid_until == expected.valid_until
    )


def _memory_export_record_current_in_tx(
    tx: UnitOfWorkProtocol,
    metadata: _MemoryExportRecordMetadata,
    context: MemoryReadContext,
    child_consent: ConsentReceipt | None,
    now: datetime,
) -> bool:
    actor = _subject_profile_row(tx, context.household_id, context.actor_subject_id)
    target = _subject_profile_row(tx, metadata.household_id, metadata.subject_id)
    if actor is None or target is None:
        return False
    _require_active_profile(actor)
    _require_active_profile(target)
    audiences, child_id = _memory_query_authorization(actor, target)
    if metadata.audience not in audiences:
        return False
    if child_id is not None and not _child_consent_matches_in_tx(tx, target, child_consent, now):
        return False
    row = tx.exec_driver_sql(
        f"SELECT {_MEMORY_EXPORT_METADATA_COLUMNS} FROM memory_records "
        "WHERE household_id=? AND subject_id=? AND memory_id=? AND version=? "
        "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?)",
        (
            str(metadata.household_id),
            str(metadata.subject_id),
            str(metadata.memory_id),
            metadata.version,
            utc_storage(now),
        ),
    ).fetchone()
    return row is not None and _memory_export_metadata_matches(
        _memory_export_metadata_from_row(cast(_RowMappingSource, row)._mapping), metadata
    )


def _child_consent_matches_in_tx(
    tx: UnitOfWorkProtocol,
    target: Mapping[str, object],
    receipt: ConsentReceipt | None,
    now: datetime,
) -> bool:
    if (
        receipt is None
        or receipt.household_id != _uuid_field(target["household_id"], "memory subject corrupt")
        or receipt.subject_id != _uuid_field(target["id"], "memory subject corrupt")
        or receipt.purpose is not ConsentPurpose.CHILD_DURABLE_MEMORY
        or not receipt.granted
        or receipt.created_at > now
        or (receipt.expires_at is not None and receipt.expires_at <= now)
        or receipt.guardian_id
        != _optional_uuid_field(target["guardian_id"], "memory guardian corrupt")
        or receipt.actor_id != receipt.guardian_id
        or receipt.guardian_generation
        != _positive_int_field(target["guardian_generation"], "memory guardian corrupt")
    ):
        return False
    # Retain and compare the verifier's evidence privately; none of these fields enter exports.
    expected: dict[str, object] = {
        "id": str(receipt.id),
        "household_id": str(receipt.household_id),
        "subject_id": str(receipt.subject_id),
        "actor_id": str(receipt.actor_id),
        "guardian_id": None if receipt.guardian_id is None else str(receipt.guardian_id),
        "guardian_generation": receipt.guardian_generation,
        "purpose": receipt.purpose.value,
        "granted": 1,
        "policy_version": receipt.policy_version,
        "disclosure_version": receipt.disclosure_version,
        "commitment_key_id": receipt.commitment_key_id,
        "receipt_hmac": receipt.receipt_hmac,
        "created_at": utc_storage(receipt.created_at),
        "expires_at": None if receipt.expires_at is None else utc_storage(receipt.expires_at),
    }
    row = tx.exec_driver_sql(
        f"SELECT {','.join(expected)} FROM consent_receipts "
        "WHERE household_id=? AND subject_id=? AND purpose=? ORDER BY created_at DESC LIMIT 1",
        (str(receipt.household_id), str(receipt.subject_id), receipt.purpose.value),
    ).fetchone()
    return row is not None and dict(cast(_RowMappingSource, row)._mapping) == expected


def _positive_int_field(value: object, reason: str) -> int:
    if type(value) is bool:
        raise ValueError(reason)
    try:
        result = int(str(value))
    except ValueError:
        raise ValueError(reason) from None
    if result < 1:
        raise ValueError(reason)
    return result


def _memory_kind_field(value: object, reason: str) -> MemoryKind:
    try:
        return MemoryKind(str(value))
    except ValueError:
        raise ValueError(reason) from None


def _memory_audience_field(value: object, reason: str) -> MemoryAudience:
    try:
        return MemoryAudience(str(value))
    except ValueError:
        raise ValueError(reason) from None


def _sensitivity_field(value: object, reason: str) -> Sensitivity:
    try:
        return Sensitivity(str(value))
    except ValueError:
        raise ValueError(reason) from None


def _optional_utc_field(value: object, reason: str) -> datetime | None:
    if value is None:
        return None
    if type(value) is not str:
        raise ValueError(reason)
    try:
        return parse_utc_storage(value)
    except ValueError:
        raise ValueError(reason) from None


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
    valid_until = None
    if draft.operation == "create" and content.kind == "episodic":
        valid_until = default_memory_lifecycle(
            "episodic", created_at=parse_utc_storage(now_text)
        ).expires_at
    memory = ApprovedMemory(
        memory_id=memory_id,
        household_id=draft.household_id,
        subject_id=draft.subject_id,
        content=content,
        audience=draft.audience,
        sensitivity=draft.sensitivity,
        approved_proposal_id=draft.proposal_id,
        source_receipt_ids=draft.source_receipt_ids,
        valid_until=valid_until,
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
            preserve_valid_until=True,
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


async def _require_child_memory_consent_detached(
    verifier: ChildMemoryConsentVerifierPort | None,
    *,
    household_id: UUID,
    child_subject_id: UUID,
    now: datetime,
) -> ConsentReceipt:
    if verifier is None:
        raise PermissionError("child durable memory consent required")
    try:
        require_current_hmac_valid = getattr(verifier, "require_current_hmac_valid", None)
        if callable(require_current_hmac_valid):
            receipt = await require_current_hmac_valid(
                household_id,
                child_subject_id,
                ConsentPurpose.CHILD_DURABLE_MEMORY,
                now,
            )
        else:
            require_current = getattr(verifier, "require_current", None)
            if not callable(require_current):
                raise PermissionError("child durable memory consent required")
            receipt = await require_current(
                child_subject_id, ConsentPurpose.CHILD_DURABLE_MEMORY, now
            )
        if (
            type(receipt) is not ConsentReceipt
            or receipt.household_id != household_id
            or receipt.subject_id != child_subject_id
            or receipt.purpose is not ConsentPurpose.CHILD_DURABLE_MEMORY
        ):
            raise PermissionError("child durable memory consent required")
        return receipt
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
