from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Literal, Protocol, cast
from uuid import UUID, uuid4

from tuntun_contracts.actions import MemoryActionDraft, ValidatedActionProposal
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.memory import (
    ApprovedMemory,
    DecideMemoryProposal,
    MemoryAudience,
    MemoryProposal,
)
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_contracts.ports import ClockPort
from tuntun_core.adapters.sqlcipher.memory_repository import (
    _ChildMemoryWriteProof,
    _insert_memory_record,
    _replace_memory_record,
)
from tuntun_core.domain.profile import ConsentPurpose
from tuntun_core.services.actions.approval_evidence import ApprovalRequestKey
from tuntun_core.services.actions.parameter_binding import (
    ActionParameterBindingVerifier,
    child_memory_decision_parameters,
)
from tuntun_core.services.actions.proposals import ActionProposalService, ActionProposalUnitOfWork
from tuntun_core.services.audit.ledger import AsyncAuditLedger
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.data_lifecycle.retention import default_memory_lifecycle
from tuntun_core.services.identity.consent import ConsentDenied
from tuntun_core.services.identity.runtime import PrivateCommitmentService
from tuntun_core.services.memory.approval_history import ActionBackedMemoryApprovalHistoryPort
from tuntun_core.services.memory.child_authority import (
    AuthenticatedChildMemoryProposalAuthority,
    AuthenticatedChildMemoryRecordAuthority,
    ChildMemoryRecordAuthority,
    MemoryChildAuthorityCommitments,
)
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol


class _Pseudonyms(Protocol):
    def for_subject(self, household_id: UUID, subject_id: UUID | None) -> str: ...


def child_memory_record_authority(
    tx: UnitOfWorkProtocol, memory_id: UUID, memory_version: int
) -> AuthenticatedChildMemoryRecordAuthority | None:
    """Metadata only. Serialize before leaving the SQL worker."""
    row = (
        tx.exec_driver_sql(
            "SELECT * FROM memory_record_child_authorities WHERE memory_id=? AND memory_version=?",
            (str(memory_id), memory_version),
        )
        .mappings()
        .first()
    )
    if row is None:
        return None
    try:
        payload = dict(row)
        for field in (
            "proposal_authority_commitment",
            "final_claim_commitment",
            "commitment",
            "source_receipt_ids",
        ):
            payload[field] = json.loads(payload.pop(f"{field}_json"))
        return AuthenticatedChildMemoryRecordAuthority.model_validate_json(
            json.dumps(payload), strict=True
        )
    except (TypeError, ValueError) as error:
        raise PermissionError("child memory record authority invalid") from error


def _insert_record_authority(
    tx: UnitOfWorkProtocol, authority: AuthenticatedChildMemoryRecordAuthority
) -> None:
    values = authority.model_dump(mode="json")
    for field in (
        "proposal_authority_commitment",
        "final_claim_commitment",
        "commitment",
        "source_receipt_ids",
    ):
        values[f"{field}_json"] = json.dumps(
            values.pop(field), sort_keys=True, separators=(",", ":")
        )
    values["approved_at"] = utc_storage(authority.approved_at)
    values["valid_until"] = (
        None if authority.valid_until is None else utc_storage(authority.valid_until)
    )
    tx.exec_driver_sql(
        f"INSERT INTO memory_record_child_authorities ({','.join(values)}) "
        f"VALUES ({','.join('?' for _ in values)})",
        tuple(values.values()),
    )


class SqlChildMemoryDecisionService:
    def __init__(
        self,
        *,
        authentication: LocalAuthenticationService,
        proposals: ActionProposalService,
        consents: object,
        commitments: MemoryChildAuthorityCommitments,
        history: ActionBackedMemoryApprovalHistoryPort,
        parameters: ActionParameterBindingVerifier,
        clock: ClockPort,
        audit: AsyncAuditLedger,
        audit_commitments: PrivateCommitmentService,
        pseudonyms: _Pseudonyms,
    ) -> None:
        if type(authentication) is not LocalAuthenticationService:
            raise TypeError("real local authentication required")
        self._authentication = authentication
        self._proposals = proposals
        self._consents = consents
        self._commitments = commitments
        self._history = history
        self._parameters = parameters
        self._clock = clock
        self._audit = audit
        self._audit_commitments = audit_commitments
        self._pseudonyms = pseudonyms

    async def decide_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        command: DecideMemoryProposal,
        auth: AuthContext,
        *,
        action: ValidatedActionProposal,
    ) -> MemoryProposal:
        # Imported here to preserve the existing proposal parser and avoid a module cycle.
        from .local_memory import (
            _CHILD_PROFILE_CLASSES,
            ChildMemoryConsentVerifierPort,
            _child_proposal_authority,
            _decision_action_name,
            _load_current_active_guardian,
            _load_exact_scoped_profile,
            _proposal_admission_metadata,
            _proposal_context_from_row,
            _proposal_draft_from_row,
            _proposal_row,
            _require_child_proposal_draft,
            _require_exact_child_consent,
            _require_exact_child_replacement_target,
            _update_proposal_status,
        )

        if (
            type(command) is not DecideMemoryProposal
            or type(auth) is not AuthContext
            or type(action) is not ValidatedActionProposal
        ):
            raise PermissionError("child memory decision authority required")
        command = DecideMemoryProposal.model_validate(
            command.model_dump(mode="python"), strict=True
        )
        action = ValidatedActionProposal.model_validate(
            action.model_dump(mode="python"), strict=True
        )
        auth = AuthContext.model_validate(auth.model_dump(mode="python"), strict=True)
        draft = action.draft
        if type(draft) is not MemoryActionDraft or draft.child_decision_evidence is None:
            raise PermissionError("child memory decision evidence required")
        evidence = draft.child_decision_evidence
        if (
            draft.proposal_id_ref != command.proposal_id
            or draft.expected_version != command.expected_version
            or draft.decision != command.decision
            or draft.edited_content != command.edited_content
            or draft.action_name != _decision_action_name(command)
            or draft.proposal_id == command.proposal_id
            or auth.binding != action.binding
            or command.decision_parameter_commitment != action.binding.parameter_commitment
        ):
            raise PermissionError("child memory decision binding mismatch")
        now = self._clock.now()
        if (
            auth.grant_id is None
            or auth.assurance is not AssuranceLevel.PASSKEY_VERIFIED
            or auth.assurance_source != "passkey"
            or action.required_assurance != "passkey_verified"
            or not timedelta(0) <= now - auth.consumed_at <= timedelta(seconds=120)
        ):
            raise PermissionError("fresh child guardian passkey required")
        exact_auth = await self._authentication.require_consumed_context_in_uow(
            cast(IdentityUnitOfWork, uow), auth.grant_id, action.binding
        )
        if exact_auth != auth:
            raise PermissionError("child memory consumed grant mismatch")
        stored_action = await self._proposals.require_pending_current_in_uow(
            cast(ActionProposalUnitOfWork, uow), draft.proposal_id, action.binding
        )
        if stored_action.validated != action:
            raise PermissionError("child memory stored action mismatch")
        metadata = await uow.run_sync(
            lambda tx: _proposal_admission_metadata(tx, command.proposal_id)
        )
        if (
            metadata is None
            or metadata["proposal_id"] != str(command.proposal_id)
            or metadata["status"] != "pending"
            or metadata["proposal_version"] != command.expected_version
            or metadata["household_id"] != str(action.binding.household_id)
            or metadata["subject_id"] != str(draft.subject_id)
        ):
            raise PermissionError("child memory proposal not pending")
        if parse_utc_storage(str(metadata["expires_at"])) <= now:
            raise PermissionError("child memory proposal expired")
        # The consumed grant and exact stored authenticated action were checked above.
        # Unsigned proposal metadata cannot change its frozen original classification.
        if metadata["kind"] != evidence.original_kind:
            raise PermissionError("child memory proposal kind changed")
        child = await _load_exact_scoped_profile(uow, action.binding.household_id, draft.subject_id)
        if child.profile_class not in _CHILD_PROFILE_CLASSES:
            raise PermissionError("current child authority required")
        guardian = await _load_current_active_guardian(uow, child)
        try:
            receipt = await cast(
                ChildMemoryConsentVerifierPort, self._consents
            ).require_current_in_uow(
                cast(IdentityUnitOfWork, uow), child.id, ConsentPurpose.CHILD_DURABLE_MEMORY, now
            )
        except ConsentDenied as error:
            raise PermissionError("child durable memory consent required") from error
        _require_exact_child_consent(receipt, child, guardian, now)

        def capture_json(tx: UnitOfWorkProtocol) -> str:
            captured = _child_proposal_authority(tx, command.proposal_id, command.expected_version)
            if captured is None:
                raise PermissionError("child memory proposal authority required")
            return captured.model_dump_json()

        captured = AuthenticatedChildMemoryProposalAuthority.model_validate_json(
            await uow.run_sync(capture_json), strict=True
        )
        if (
            draft.subject_id != child.id
            or action.binding.household_id != child.household_id
            or auth.subject_id != guardian.id
            or evidence.guardian_id != guardian.id
            or evidence.subject_authority_generation != child.authority_generation
            or captured.subject_authority_generation != child.authority_generation
            or evidence.guardian_generation != child.guardian_generation
            or captured.guardian_generation != child.guardian_generation
            or captured.guardian_id != guardian.id
            or captured.child_consent_receipt_id != receipt.id
            or evidence.child_consent_receipt_id != receipt.id
            or evidence.proposal_authority_commitment != captured.commitment
            or captured.proposal_id != command.proposal_id
            or captured.proposal_version != command.expected_version
            or captured.household_id != child.household_id
            or captured.subject_id != child.id
        ):
            raise PermissionError("child memory proposal authority changed")
        final_kind = (
            evidence.original_kind
            if command.edited_content is None
            else command.edited_content.kind
        )
        if evidence.original_kind == "policy" or (
            command.decision != "reject" and final_kind in {"procedural", "relational", "policy"}
        ):
            await cast(IdentityUnitOfWork, uow).profiles.require_current_owner_guardian_generation(
                child.household_id, guardian.id, now
            )
        # Current child/guardian/original-receipt authority admits the pending body.
        # Policy bodies additionally require actual ownership, including rejection.
        # Evidence and its stored commitment are not standalone read capabilities.
        row = await uow.run_sync(lambda tx: _proposal_row(tx, command.proposal_id))
        if row is None or any(row[name] != value for name, value in metadata.items()):
            raise PermissionError("child memory proposal changed")
        proposal = _proposal_draft_from_row(row)
        context = _proposal_context_from_row(row)
        _require_child_proposal_draft(proposal)
        if proposal.content is None or proposal.content.kind != metadata["kind"]:
            raise PermissionError("child memory proposal kind changed")
        self._commitments.require_proposal(proposal, context, captured)
        final_content = (
            None if command.decision == "reject" else command.edited_content or proposal.content
        )
        if final_content is not None and final_content.kind == "working":
            raise PermissionError("child durable memory required")
        self._parameters.require(
            action.binding,
            action_name=draft.action_name,
            resource_type="memory",
            resource_id=proposal.proposal_id,
            actor_id=guardian.id,
            parameters=child_memory_decision_parameters(
                draft=draft, memory_proposal=proposal, final_content=final_content
            ),
        )
        if final_content is not None and final_content.kind in {
            "procedural",
            "relational",
            "policy",
        }:
            await cast(IdentityUnitOfWork, uow).profiles.require_current_owner_guardian_generation(
                child.household_id, guardian.id, now
            )

        def record_decision(
            tx: UnitOfWorkProtocol, decision: Literal["approved", "rejected"]
        ) -> None:
            assert exact_auth.subject_id is not None and exact_auth.grant_id is not None
            self._history.record_action_backed_memory_decision_in_tx(
                tx,
                key=ApprovalRequestKey("memory", command.proposal_id, command.expected_version),
                household_id=action.binding.household_id,
                decision=decision,
                actor_subject_id=exact_auth.subject_id,
                reviewed_at=now,
                grant_consumed_at=exact_auth.consumed_at,
                grant_id=exact_auth.grant_id,
                decision_action_id=draft.proposal_id,
            )

        def persist(tx: UnitOfWorkProtocol) -> MemoryProposal:
            current = _proposal_row(tx, proposal.proposal_id)
            if current != row:
                raise PermissionError("child memory proposal changed")
            _require_exact_child_replacement_target(tx, proposal)
            valid_until: datetime | None = None
            version = 1
            if proposal.operation == "replace":
                target = tx.exec_driver_sql(
                    "SELECT valid_until FROM memory_records WHERE memory_id=?",
                    (str(proposal.target_memory_id),),
                ).one()
                valid_until = None if target[0] is None else parse_utc_storage(str(target[0]))
                if evidence.target_valid_until != valid_until:
                    raise PermissionError("child memory target validity changed")
                version = cast(int, proposal.expected_version) + 1
            elif evidence.target_valid_until is not None:
                raise PermissionError("child memory create target validity invalid")
            if command.decision == "reject":
                _update_proposal_status(tx, proposal, auth, "rejected", utc_storage(now))
                record_decision(tx, "rejected")
                return MemoryProposal(draft=proposal, status="rejected")
            memory_id = evidence.result_memory_id
            if memory_id is None or final_content is None or proposal.audience is None:
                raise PermissionError("child memory approval incomplete")
            if proposal.operation == "replace" and memory_id != proposal.target_memory_id:
                raise PermissionError("child memory result target mismatch")
            if proposal.operation == "create" and memory_id in {
                proposal.proposal_id,
                draft.proposal_id,
            }:
                raise PermissionError("child memory result identity reused")
            if proposal.operation == "create" and final_content.kind == "episodic":
                valid_until = default_memory_lifecycle("episodic", created_at=now).expires_at
            unsigned = ChildMemoryRecordAuthority(
                memory_id=memory_id,
                memory_version=version,
                household_id=child.household_id,
                subject_id=child.id,
                child_profile_class=captured.child_profile_class,
                subject_authority_generation=child.authority_generation,
                guardian_id=guardian.id,
                guardian_generation=child.guardian_generation,
                child_consent_receipt_id=receipt.id,
                kind=final_content.kind,
                audience=cast(Literal["guardian_child", "household_all"], proposal.audience.value),
                sensitivity=proposal.sensitivity,
                proposal_id=proposal.proposal_id,
                proposal_version=command.expected_version,
                proposal_authority_commitment=captured.commitment,
                action_proposal_id=draft.proposal_id,
                approval_grant_id=cast(UUID, auth.grant_id),
                child_safe_audience_approval_grant_id=auth.grant_id
                if proposal.audience is MemoryAudience.HOUSEHOLD_ALL
                else None,
                decision_kind="edit_approve" if command.edited_content is not None else "approve",
                decision_policy_version=action.binding.policy_version,
                approved_at=now,
                valid_until=valid_until,
                source_receipt_ids=proposal.source_receipt_ids,
                final_claim_commitment=captured.commitment,
            )
            unsigned = ChildMemoryRecordAuthority.model_validate(
                {
                    **unsigned.model_dump(mode="python"),
                    "final_claim_commitment": self._commitments.commit_final_claim(
                        final_content, unsigned
                    ),
                },
                strict=True,
            )
            signed = AuthenticatedChildMemoryRecordAuthority(
                **unsigned.model_dump(mode="python"),
                commitment=self._commitments.commit_record(unsigned),
            )
            memory = ApprovedMemory(
                memory_id=memory_id,
                household_id=child.household_id,
                subject_id=child.id,
                content=final_content,
                audience=proposal.audience,
                sensitivity=proposal.sensitivity,
                approved_proposal_id=proposal.proposal_id,
                source_receipt_ids=proposal.source_receipt_ids,
                valid_until=valid_until,
            )
            if proposal.operation == "create":
                _insert_memory_record(
                    tx,
                    memory,
                    now_text=utc_storage(now),
                    child_write_proof=_ChildMemoryWriteProof(
                        tx, memory, action, auth, self._parameters
                    ),
                )
            else:
                _replace_memory_record(
                    tx,
                    memory_id,
                    cast(int, proposal.expected_version),
                    memory,
                    now_text=utc_storage(now),
                    preserve_valid_until=True,
                    child_write_proof=_ChildMemoryWriteProof(
                        tx, memory, action, auth, self._parameters
                    ),
                )
            _insert_record_authority(tx, signed)
            _update_proposal_status(tx, proposal, auth, "approved", utc_storage(now))
            record_decision(tx, "approved")
            return MemoryProposal(draft=proposal, status="approved")

        result = await uow.run_sync(persist)
        await self._audit.append(
            uow,
            AuditDraft(
                event_id=uuid4(),
                occurred_at=now,
                actor_pseudonym=self._pseudonyms.for_subject(child.household_id, guardian.id),
                action_code="memory.child.decision",
                outcome=result.status,
                reason_code="guardian_decision_recorded",
                correlation_id=draft.proposal_id,
                payload_commitment=self._audit_commitments.commit_private(
                    "memory.child.decision.audit.v1",
                    canonical_mapping_bytes(
                        {
                            "action_proposal_id": str(draft.proposal_id),
                            "memory_proposal_id": str(proposal.proposal_id),
                            "decision": result.status,
                        }
                    ),
                ),
            ),
        )
        return result
