from __future__ import annotations

from collections.abc import Mapping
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
    ProposalContext,
)
from tuntun_contracts.policy import AuthContext
from tuntun_contracts.ports import ClockPort, MemoryRepositoryPort
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.memory_projection import (
    MemoryProjectionAuthorization as MemoryProjectionAuthorization,
)
from tuntun_core.adapters.sqlcipher.memory_projection import (
    MemoryProjectionPurpose as MemoryProjectionPurpose,
)
from tuntun_core.adapters.sqlcipher.memory_projection import (
    MemoryProjectionReader,
)
from tuntun_core.adapters.sqlcipher.memory_projection import (
    MemoryReadMetadata as MemoryReadMetadata,
)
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
    _require_non_child_memory_target,
    _require_non_child_subject,
)
from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, ProfileClass
from tuntun_core.services.actions.approval_evidence import (
    ApprovalEvidenceCommitments,
    ApprovalRequestEvidence,
    ApprovalRequestKey,
    ApprovalSensitivityBand,
)
from tuntun_core.services.actions.approval_evidence_port import ApprovalEventEvidencePort
from tuntun_core.services.actions.parameter_binding import ActionParameterBindingVerifier
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.data_lifecycle.retention import default_memory_lifecycle
from tuntun_core.services.memory.child_authority import (
    AuthenticatedChildMemoryProposalAuthority,
    ChildMemoryProposalAuthority,
    MemoryChildAuthorityCommitments,
)
from tuntun_core.services.memory.direct_approval_history import DirectMemoryApprovalHistoryPort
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
        approval_evidence: ApprovalEventEvidencePort,
        approval_commitments: ApprovalEvidenceCommitments,
        authentication: LocalAuthenticationService,
        direct_history: DirectMemoryApprovalHistoryPort,
        decision_parameter_verifier: ActionParameterBindingVerifier | None = None,
        child_memory_consents: ChildMemoryConsentVerifierPort | None = None,
        child_authority_commitments: MemoryChildAuthorityCommitments | None = None,
        child_decisions: object | None = None,
    ) -> None:
        if type(authentication) is not LocalAuthenticationService:
            raise TypeError("real local authentication required")
        self._uow_factory = uow_factory
        self._repository = repository
        self._clock = clock
        self._approval_evidence = approval_evidence
        self._approval_commitments = approval_commitments
        self._authentication = authentication
        self._direct_history = direct_history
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
                original = self._approval_evidence.require_existing_request_in_tx(
                    tx,
                    key=ApprovalRequestKey("memory", existing_draft.proposal_id, 1),
                    household_id=existing_draft.household_id,
                )
                if original is not None and original != self._approval_request(
                    existing_draft,
                    stored_context,
                    parse_utc_storage(cast(str, existing["created_at"])),
                ):
                    raise ValueError("memory approval evidence differs from original draft")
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
            self._approval_evidence.put_request_in_tx(
                tx, self._approval_request(draft, context, now)
            )
            return MemoryProposal(draft=draft, status="pending")

        return await uow.run_sync(stage_in_tx)

    def _approval_request(
        self, draft: MemoryProposalDraft, context: ProposalContext, created_at: datetime
    ) -> ApprovalRequestEvidence:
        return ApprovalRequestEvidence(
            key=ApprovalRequestKey("memory", draft.proposal_id, 1),
            household_id=draft.household_id,
            actor_subject_id=context.actor_subject_id,
            actor_authority_generation=None,
            target_subject_id=draft.subject_id,
            resource_type="memory",
            resource_id=draft.target_memory_id,
            resource_scope=None,
            session_id=draft.session_id,
            turn_id=draft.turn_id,
            idempotency_key=draft.idempotency_key,
            origin=None,
            created_at=created_at,
            expires_at=draft.expires_at,
            action=f"memory.{draft.operation}",
            kind="memory",
            required_assurance=None,
            parameter_commitment=None,
            policy_version=None,
            policy_digest=None,
            risk="unavailable",
            sensitivity=cast(
                ApprovalSensitivityBand,
                {
                    "public": "low",
                    "household": "moderate",
                    "personal": "moderate",
                    "sensitive": "high",
                    "restricted": "restricted",
                }[draft.sensitivity.value],
            ),
            storage_impact="unavailable",
            direct_target_count=1,
            memory_request=None,
            memory_link_kind=None,
            memory_draft_commitment=self._approval_commitments.commit_memory_draft(draft),
            memory_target_version=draft.expected_version,
            memory_source_sensitivity=draft.sensitivity.value,
        )

    async def decide(
        self,
        command: DecideMemoryProposal,
        auth: AuthContext,
    ) -> MemoryProposal:
        if type(command) is not DecideMemoryProposal or type(auth) is not AuthContext:
            raise TypeError("memory proposal decision requires exact contract values")

        exact_command = DecideMemoryProposal.model_validate(
            command.model_dump(mode="python"), strict=True
        )
        exact_auth_input = AuthContext.model_validate(auth.model_dump(mode="python"), strict=True)
        if exact_command != command or exact_auth_input != auth:
            raise PermissionError("memory decision authorization denied")
        command = exact_command
        auth = exact_auth_input

        def admit(tx: UnitOfWorkProtocol) -> dict[str, object]:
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
            return row

        async with self._uow_factory() as uow:
            captured = await uow.run_sync(admit)
            captured_draft = _proposal_draft_from_row(captured)
            if auth.grant_id is None:
                raise PermissionError("auth_grant_required")
            returned = await self._authentication.require_consumed_context_in_uow(
                cast(IdentityUnitOfWork, uow), auth.grant_id, auth.binding
            )
            if type(returned) is not AuthContext:
                raise PermissionError("memory consumed grant mismatch")
            try:
                exact_auth = AuthContext.model_validate(
                    returned.model_dump(mode="python"), strict=True
                )
            except (TypeError, ValueError) as error:
                raise PermissionError("memory consumed grant mismatch") from error
            if exact_auth != auth:
                raise PermissionError("memory consumed grant mismatch")
            await self._approval_evidence.require_initial_request_in_uow(
                uow,
                key=ApprovalRequestKey("memory", command.proposal_id, command.expected_version),
                household_id=captured_draft.household_id,
            )

            def persist(tx: UnitOfWorkProtocol) -> MemoryProposal:
                current = admit(tx)
                if current != captured:
                    raise PermissionError("memory proposal changed")
                draft = _proposal_draft_from_row(current)
                assert exact_auth.subject_id is not None
                assert exact_auth.grant_id is not None
                now = self._clock.now()
                now_text = utc_storage(now)
                if draft.expires_at <= now:
                    _update_proposal_status(tx, draft, exact_auth, "expired", now_text)
                    return MemoryProposal(draft=draft, status="expired")
                if command.decision == "reject":
                    _update_proposal_status(tx, draft, exact_auth, "rejected", now_text)
                    self._direct_history.record_direct_memory_decision_in_tx(
                        tx,
                        key=ApprovalRequestKey(
                            "memory", command.proposal_id, command.expected_version
                        ),
                        household_id=draft.household_id,
                        decision="rejected",
                        actor_subject_id=exact_auth.subject_id,
                        reviewed_at=now,
                        grant_consumed_at=exact_auth.consumed_at,
                        grant_id=exact_auth.grant_id,
                    )
                    return MemoryProposal(draft=draft, status="rejected")
                _apply_approved_memory_decision(tx, draft, command, now_text)
                _update_proposal_status(tx, draft, exact_auth, "approved", now_text)
                self._direct_history.record_direct_memory_decision_in_tx(
                    tx,
                    key=ApprovalRequestKey("memory", command.proposal_id, command.expected_version),
                    household_id=draft.household_id,
                    decision="approved",
                    actor_subject_id=exact_auth.subject_id,
                    reviewed_at=now,
                    grant_consumed_at=exact_auth.consumed_at,
                    grant_id=exact_auth.grant_id,
                )
                return MemoryProposal(draft=draft, status="approved")

            proposal = await uow.run_sync(persist)
            await uow.commit()
        return proposal


class LocalMemoryQueryService(MemoryProjectionReader):
    """Canonical shared metadata-first memory query and export boundary."""


def _proposal_admission_metadata(
    tx: UnitOfWorkProtocol,
    proposal_id: UUID,
) -> dict[str, object] | None:
    """Load only the pending proposal scope needed before child body admission."""
    row = (
        tx.exec_driver_sql(
            "SELECT proposal_id,household_id,subject_id,proposal_version,status,expires_at,kind "
            "FROM memory_proposals WHERE proposal_id=?",
            (str(proposal_id),),
        )
        .mappings()
        .first()
    )
    return None if row is None else dict(row)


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
