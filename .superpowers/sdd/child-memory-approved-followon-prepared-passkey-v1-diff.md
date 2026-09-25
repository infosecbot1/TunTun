# child-memory-approved-followon incremental review prepared-passkey-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
index e69de29..c19a36c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
@@ -0,0 +1,297 @@
+from __future__ import annotations
+
+import hmac
+import secrets
+from dataclasses import dataclass
+from datetime import datetime, timedelta
+from typing import Protocol, cast
+from uuid import UUID
+
+from pydantic import TypeAdapter
+from tuntun_contracts.base import canonical_mapping_bytes
+from tuntun_contracts.memory import MemoryProposalDraft
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.local_memory import (
+    _CHILD_PROFILE_CLASSES,
+    ChildMemoryConsentVerifierPort,
+    _child_proposal_authority,
+    _load_current_active_guardian,
+    _load_exact_scoped_profile,
+    _proposal_context_from_row,
+    _proposal_draft_from_row,
+    _proposal_row,
+    _require_child_proposal_draft,
+    _require_exact_child_consent,
+    _require_exact_child_replacement_target,
+)
+from tuntun_core.api.owner_admin_dtos import ApprovalHandle
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.domain.profile import ConsentPurpose
+from tuntun_core.services.identity.consent import ConsentDenied
+from tuntun_core.services.identity.runtime import PrivateCommitmentService
+from tuntun_core.services.memory.child_authority import (
+    AuthenticatedChildMemoryProposalAuthority,
+    MemoryChildAuthorityCommitments,
+)
+from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
+from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
+from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol
+
+
+class OwnerAuthorityPort(Protocol):
+    async def require_current_in_uow(
+        self, uow: object, context: OwnerRequestContext, now: datetime
+    ) -> OwnerRequestContext: ...
+
+
+class _Clock(Protocol):
+    def now(self) -> datetime: ...
+
+
+@dataclass(frozen=True, slots=True)
+class CurrentMemoryApproval:
+    proposal: MemoryProposalDraft
+    captured: AuthenticatedChildMemoryProposalAuthority
+    target_valid_until: datetime | None
+    locator_expires_at: datetime
+
+
+class SqlMemoryApprovalLocatorService:
+    """Authenticated internal issuance. A handle locates, but never authorizes."""
+
+    def __init__(
+        self,
+        *,
+        factory: AsyncUnitOfWorkFactory,
+        authority: OwnerAuthorityPort,
+        consents: ChildMemoryConsentVerifierPort,
+        commitments: PrivateCommitmentService,
+        clock: _Clock,
+    ) -> None:
+        self._factory = factory
+        self._authority = authority
+        self._consents = consents
+        self._commitments = commitments
+        self._child_commitments = MemoryChildAuthorityCommitments(commitments)
+        self._clock = clock
+
+    async def issue(
+        self,
+        context: OwnerRequestContext,
+        proposal_id: UUID,
+        *,
+        proposal_version: int = 1,
+    ) -> str:
+        if (
+            type(proposal_id) is not UUID
+            or type(proposal_version) is not int
+            or proposal_version < 1
+        ):
+            raise PermissionError("memory_approval_locator_invalid")
+        async with self._factory() as uow:
+            now = self._clock.now()
+            current = await self._load_current(uow, context, proposal_id, proposal_version, now)
+            handle = "appr_" + secrets.token_urlsafe(32)
+            digest = self._digest(handle)
+            expires_at = min(
+                current.proposal.expires_at,
+                now + timedelta(minutes=5),
+                context.principal.idle_expires_at,
+                context.principal.absolute_expires_at,
+            )
+            values = {
+                "digest": digest,
+                "key_id": self._commitments.key_id,
+                "household_id": str(context.principal.household_id),
+                "guardian_id": str(context.principal.subject_id),
+                "proposal_id": str(proposal_id),
+                "proposal_version": proposal_version,
+                "created_at": utc_storage(now),
+                "expires_at": utc_storage(expires_at),
+            }
+            scope_hmac = self._scope_hmac(values)
+
+            def insert(tx: UnitOfWorkProtocol) -> None:
+                tx.exec_driver_sql(
+                    "DELETE FROM child_memory_approval_locators WHERE expires_at<=?",
+                    (utc_storage(now),),
+                )
+                tx.exec_driver_sql(
+                    "INSERT INTO child_memory_approval_locators "
+                    "(digest,key_id,household_id,guardian_id,proposal_id,proposal_version,"
+                    "created_at,expires_at,scope_hmac) "
+                    "VALUES(?,?,?,?,?,?,?,?,?)",
+                    (*values.values(), scope_hmac),
+                )
+
+            await uow.run_sync(insert)
+            await self._require_owner(uow, context, self._clock.now())
+            await uow.commit()
+            return handle
+        raise PermissionError("memory_approval_issuance_incomplete")
+
+    async def resolve_in_uow(
+        self,
+        uow: AsyncUnitOfWorkProtocol,
+        context: OwnerRequestContext,
+        handle: str,
+    ) -> CurrentMemoryApproval:
+        now = self._clock.now()
+        await self._require_owner(uow, context, now)
+        digest = self._digest(handle)
+
+        def load(tx: UnitOfWorkProtocol) -> dict[str, object] | None:
+            row = (
+                tx.exec_driver_sql(
+                    "SELECT * FROM child_memory_approval_locators WHERE digest=?", (digest,)
+                )
+                .mappings()
+                .first()
+            )
+            return None if row is None else dict(row)
+
+        row = await uow.run_sync(load)
+        if row is None:
+            raise PermissionError("memory_approval_locator_unavailable")
+        signature = row.pop("scope_hmac")
+        if (
+            type(signature) is not str
+            or not hmac.compare_digest(signature, self._scope_hmac(row))
+            or row["key_id"] != self._commitments.key_id
+            or row["household_id"] != str(context.principal.household_id)
+            or row["guardian_id"] != str(context.principal.subject_id)
+            or not parse_utc_storage(str(row["created_at"]))
+            <= now
+            < parse_utc_storage(str(row["expires_at"]))
+        ):
+            raise PermissionError("memory_approval_locator_unavailable")
+        current = await self._load_current(
+            uow, context, UUID(str(row["proposal_id"])), cast(int, row["proposal_version"]), now
+        )
+        return CurrentMemoryApproval(
+            current.proposal,
+            current.captured,
+            current.target_valid_until,
+            parse_utc_storage(str(row["expires_at"])),
+        )
+
+    def _digest(self, handle: str) -> str:
+        try:
+            TypeAdapter(ApprovalHandle).validate_python(handle, strict=True)
+        except (TypeError, ValueError):
+            raise PermissionError("memory_approval_locator_invalid") from None
+        return self._commitments.commit_private(
+            "memory.child.approval.locator.v1", handle.encode("ascii")
+        ).value_b64
+
+    def _scope_hmac(self, values: dict[str, object]) -> str:
+        return self._commitments.commit_private(
+            "memory.child.approval.locator.scope.v1", canonical_mapping_bytes(values)
+        ).value_b64
+
+    async def _require_owner(
+        self, uow: object, context: OwnerRequestContext, now: datetime
+    ) -> None:
+        if (
+            type(context) is not OwnerRequestContext
+            or type(now) is not datetime
+            or now.utcoffset() != timedelta(0)
+        ):
+            raise PermissionError("memory_approval_authority_required")
+        current = await self._authority.require_current_in_uow(uow, context, now)
+        if type(current) is not OwnerRequestContext or current != context:
+            raise PermissionError("memory_approval_authority_required")
+
+    async def _load_current(
+        self,
+        uow: AsyncUnitOfWorkProtocol,
+        context: OwnerRequestContext,
+        proposal_id: UUID,
+        version: int,
+        now: datetime,
+    ) -> CurrentMemoryApproval:
+        await self._require_owner(uow, context, now)
+
+        def load_metadata(tx: UnitOfWorkProtocol) -> dict[str, object] | None:
+            row = (
+                tx.exec_driver_sql(
+                    "SELECT household_id,subject_id,proposal_version,status,expires_at "
+                    "FROM memory_proposals WHERE proposal_id=?",
+                    (str(proposal_id),),
+                )
+                .mappings()
+                .first()
+            )
+            return None if row is None else dict(row)
+
+        metadata = await uow.run_sync(load_metadata)
+        if (
+            metadata is None
+            or metadata["status"] != "pending"
+            or metadata["proposal_version"] != version
+            or metadata["household_id"] != str(context.principal.household_id)
+            or parse_utc_storage(str(metadata["expires_at"])) <= now
+        ):
+            raise PermissionError("memory_approval_proposal_unavailable")
+        child = await _load_exact_scoped_profile(
+            uow, context.principal.household_id, UUID(str(metadata["subject_id"]))
+        )
+        guardian = await _load_current_active_guardian(uow, child)
+        if (
+            child.profile_class not in _CHILD_PROFILE_CLASSES
+            or guardian.id != context.principal.subject_id
+        ):
+            raise PermissionError("memory_approval_guardian_required")
+        try:
+            receipt = await self._consents.require_current_in_uow(
+                cast(IdentityUnitOfWork, uow), child.id, ConsentPurpose.CHILD_DURABLE_MEMORY, now
+            )
+        except ConsentDenied as error:
+            raise PermissionError("memory_approval_consent_required") from error
+        _require_exact_child_consent(receipt, child, guardian, now)
+
+        def capture(tx: UnitOfWorkProtocol) -> str:
+            authority = _child_proposal_authority(tx, proposal_id, version)
+            if authority is None:
+                raise PermissionError("memory_approval_capture_required")
+            return authority.model_dump_json()
+
+        captured = AuthenticatedChildMemoryProposalAuthority.model_validate_json(
+            await uow.run_sync(capture), strict=True
+        )
+        if (
+            captured.household_id != child.household_id
+            or captured.subject_id != child.id
+            or captured.guardian_id != guardian.id
+            or captured.guardian_generation != child.guardian_generation
+            or captured.subject_authority_generation != child.authority_generation
+            or captured.child_consent_receipt_id != receipt.id
+        ):
+            raise PermissionError("memory_approval_authority_changed")
+        # Only current guardian/child/receipt metadata may admit the pending body.
+        row = await uow.run_sync(lambda tx: _proposal_row(tx, proposal_id))
+        if row is None or any(row[name] != value for name, value in metadata.items()):
+            raise PermissionError("memory_approval_proposal_changed")
+        proposal = _proposal_draft_from_row(row)
+        _require_child_proposal_draft(proposal)
+        self._child_commitments.require_proposal(
+            proposal, _proposal_context_from_row(row), captured
+        )
+
+        def target_deadline(tx: UnitOfWorkProtocol) -> str | None:
+            _require_exact_child_replacement_target(tx, proposal)
+            if proposal.operation == "replace":
+                value = tx.exec_driver_sql(
+                    "SELECT valid_until FROM memory_records WHERE memory_id=?",
+                    (str(proposal.target_memory_id),),
+                ).scalar_one()
+                return cast(str | None, value)
+            return None
+
+        target_expiry = await uow.run_sync(target_deadline)
+        return CurrentMemoryApproval(
+            proposal,
+            captured,
+            None if target_expiry is None else parse_utc_storage(target_expiry),
+            proposal.expires_at,
+        )

## apps/core/src/tuntun_core/api/memory_action_mapper.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/api/memory_action_mapper.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/memory_action_mapper.py
index e69de29..09653c1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/api/memory_action_mapper.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/memory_action_mapper.py
@@ -0,0 +1,337 @@
+from __future__ import annotations
+
+import hmac
+from datetime import datetime, timedelta
+from typing import Annotated, Literal, Protocol, cast
+from uuid import UUID
+
+from pydantic import BaseModel, ConfigDict, Field, field_validator
+from tuntun_contracts.actions import (
+    ChildMemoryDecisionEvidence,
+    MemoryActionDraft,
+    ValidatedActionProposal,
+)
+from tuntun_contracts.base import Commitment, canonical_mapping_bytes
+from tuntun_contracts.memory import (
+    MemoryContent,
+    MemoryProposalDraft,
+    PreferenceContent,
+    ProposalContext,
+)
+from tuntun_core.adapters.sqlcipher.memory_approval_locators import SqlMemoryApprovalLocatorService
+from tuntun_core.api.memory_review import PreparedMemoryReview
+from tuntun_core.api.mutations import MappedOwnerMutation
+from tuntun_core.api.owner_admin_dtos import ApprovalHandle
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.api.profile_action_mapper import (
+    ProfileDeleteIntent,
+    ProfileExportIntent,
+    ProfileLifecycleActionMapper,
+    _require_context,
+)
+from tuntun_core.services.actions.parameter_binding import (
+    ActionResourceScopeBuilder,
+    child_memory_decision_parameters,
+)
+from tuntun_core.services.actions.provenance import ActionProposalProvenance
+from tuntun_core.services.identity.runtime import PrivateCommitmentService
+from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol
+
+
+class _MemoryIntent(BaseModel):
+    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
+    approval_id: ApprovalHandle
+    confirmed: Literal[True]
+
+    @field_validator("confirmed", mode="before")
+    @classmethod
+    def exact_confirmation(cls, value: object) -> Literal[True]:
+        if value is not True:
+            raise ValueError("exact true confirmation required")
+        return True
+
+
+class MemoryApproveIntent(_MemoryIntent):
+    action_name: Literal["memory.approve"] = "memory.approve"
+
+
+class MemoryRejectIntent(_MemoryIntent):
+    action_name: Literal["memory.reject"] = "memory.reject"
+
+
+class MemoryEditApproveIntent(_MemoryIntent):
+    action_name: Literal["memory.edit_approve"] = "memory.edit_approve"
+    replacement_value: Annotated[str, Field(min_length=1, max_length=512)]
+
+
+type MemoryDecisionIntent = MemoryApproveIntent | MemoryRejectIntent | MemoryEditApproveIntent
+_INTENTS = {MemoryApproveIntent, MemoryRejectIntent, MemoryEditApproveIntent}
+
+
+class _Sources(Protocol):
+    async def issue_in_uow(
+        self,
+        uow: AsyncUnitOfWorkProtocol,
+        context: ProposalContext,
+        *,
+        origin: Literal["admin", "local"],
+    ) -> UUID: ...
+
+
+class _Clock(Protocol):
+    def now(self) -> datetime: ...
+
+
+class _Ids(Protocol):
+    def uuid4(self) -> UUID: ...
+
+
+class MemoryDecisionActionMapper:
+    def __init__(
+        self,
+        *,
+        locators: SqlMemoryApprovalLocatorService,
+        commitments: PrivateCommitmentService,
+        provenance: ActionProposalProvenance,
+        sources: _Sources,
+        clock: _Clock,
+        ids: _Ids,
+    ) -> None:
+        self._locators = locators
+        self._commitments = commitments
+        self._provenance = provenance
+        self._sources = sources
+        self._clock = clock
+        self._ids = ids
+
+    def intent_commitment(
+        self, context: OwnerRequestContext, idempotency_key: UUID, intent: object
+    ) -> Commitment:
+        closed = _require_intent(intent)
+        _require_context(context, idempotency_key)
+        return self._commitments.commit_private(
+            "owner.memory-decision.intent.v1",
+            canonical_mapping_bytes(
+                {
+                    "principal": context.principal.model_dump(mode="json"),
+                    "lan_origin_generation": context.lan_origin_generation,
+                    "idempotency_key": idempotency_key,
+                    "intent": closed.model_dump(mode="json"),
+                }
+            ),
+        )
+
+    async def map_in_uow(
+        self, uow: object, context: OwnerRequestContext, intent: object, idempotency_key: UUID
+    ) -> MappedOwnerMutation:
+        closed = _require_intent(intent)
+        commitment = self.intent_commitment(context, idempotency_key, closed)
+        transaction = cast(AsyncUnitOfWorkProtocol, uow)
+        current = await self._locators.resolve_in_uow(transaction, context, closed.approval_id)
+        proposal, captured = current.proposal, current.captured
+        final_content = _final_content(closed, proposal.content)
+        evidence = ChildMemoryDecisionEvidence(
+            subject_authority_generation=captured.subject_authority_generation,
+            guardian_id=captured.guardian_id,
+            guardian_generation=captured.guardian_generation,
+            child_consent_receipt_id=captured.child_consent_receipt_id,
+            proposal_authority_commitment=captured.commitment,
+            result_memory_id=None
+            if type(closed) is MemoryRejectIntent
+            else (
+                proposal.target_memory_id if proposal.operation == "replace" else self._ids.uuid4()
+            ),
+            target_valid_until=current.target_valid_until,
+        )
+        principal = context.principal
+        draft = MemoryActionDraft(
+            proposal_id=self._ids.uuid4(),
+            schema_version="1.0",
+            action_name=closed.action_name,
+            resource_type="memory",
+            resource_id=proposal.proposal_id,
+            subject_id=proposal.subject_id,
+            proposal_id_ref=proposal.proposal_id,
+            expected_version=captured.proposal_version,
+            decision="reject" if type(closed) is MemoryRejectIntent else "approve",
+            edited_content=final_content if type(closed) is MemoryEditApproveIntent else None,
+            child_decision_evidence=evidence,
+            parameters_commitment=commitment,
+            uncertainty_micros=0,
+            expires_at=min(
+                current.locator_expires_at,
+                proposal.expires_at,
+                self._clock.now() + timedelta(minutes=5),
+                principal.idle_expires_at,
+                principal.absolute_expires_at,
+            ),
+            idempotency_key=idempotency_key,
+        )
+        draft = MemoryActionDraft.model_validate(
+            {
+                **draft.model_dump(mode="python"),
+                "parameters_commitment": self._parameters(draft, proposal, final_content),
+            },
+            strict=True,
+        )
+        proposal_context = ProposalContext(
+            household_id=principal.household_id,
+            subject_id=principal.subject_id,
+            actor_subject_id=principal.subject_id,
+            session_id=principal.admin_session_id,
+            turn_id=self._ids.uuid4(),
+        )
+        source_id = await self._sources.issue_in_uow(transaction, proposal_context, origin="admin")
+        self._provenance.attach_local(
+            draft, proposal_context, source_receipt_id=source_id, origin="admin"
+        )
+        return MappedOwnerMutation(
+            draft=draft,
+            context=proposal_context,
+            resource_scope=ActionResourceScopeBuilder().build(draft),
+            intent_commitment=commitment,
+            display_text="Review the exact child memory decision.",
+        )
+
+    def _parameters(
+        self, draft: MemoryActionDraft, proposal: MemoryProposalDraft, content: MemoryContent | None
+    ) -> Commitment:
+        if type(proposal) is not MemoryProposalDraft:
+            raise PermissionError("memory_approval_proposal_invalid")
+        return self._commitments.commit_private(
+            "action.parameters",
+            canonical_mapping_bytes(
+                child_memory_decision_parameters(
+                    draft=draft, memory_proposal=proposal, final_content=content
+                )
+            ),
+        )
+
+    async def review_in_uow(
+        self,
+        uow: object,
+        context: OwnerRequestContext,
+        intent: object,
+        action: ValidatedActionProposal,
+    ) -> PreparedMemoryReview:
+        closed = _require_intent(intent)
+        current = await self._locators.resolve_in_uow(
+            cast(AsyncUnitOfWorkProtocol, uow), context, closed.approval_id
+        )
+        draft = action.draft
+        if type(draft) is not MemoryActionDraft or draft.child_decision_evidence is None:
+            raise PermissionError("memory_approval_review_invalid")
+        proposal, captured, evidence = (
+            current.proposal,
+            current.captured,
+            draft.child_decision_evidence,
+        )
+        final_content = _final_content(closed, proposal.content)
+        expected = self._parameters(draft, proposal, final_content)
+        if (
+            draft.action_name != closed.action_name
+            or draft.proposal_id_ref != proposal.proposal_id
+            or draft.expected_version != captured.proposal_version
+            or draft.subject_id != proposal.subject_id
+            or action.binding.subject_id != context.principal.subject_id
+            or evidence.guardian_id != captured.guardian_id
+            or evidence.guardian_generation != captured.guardian_generation
+            or evidence.subject_authority_generation != captured.subject_authority_generation
+            or evidence.child_consent_receipt_id != captured.child_consent_receipt_id
+            or evidence.proposal_authority_commitment != captured.commitment
+            or evidence.target_valid_until != current.target_valid_until
+            or draft.edited_content
+            != (final_content if type(closed) is MemoryEditApproveIntent else None)
+            or expected.algorithm != draft.parameters_commitment.algorithm
+            or expected.key_id != draft.parameters_commitment.key_id
+            or not hmac.compare_digest(expected.value_b64, draft.parameters_commitment.value_b64)
+            or action.binding.parameter_commitment != draft.parameters_commitment
+            or draft.expires_at <= self._clock.now()
+        ):
+            raise PermissionError("memory_approval_review_changed")
+        content = final_content if final_content is not None else proposal.content
+        if content is None or proposal.audience is None or proposal.operation == "delete":
+            raise PermissionError("memory_approval_review_invalid")
+        return PreparedMemoryReview(
+            approval_id=closed.approval_id,
+            child_profile_id=proposal.subject_id,
+            decision=cast(
+                Literal["approve", "edit_approve", "reject"],
+                closed.action_name.removeprefix("memory."),
+            ),
+            operation=proposal.operation,
+            proposal_version=captured.proposal_version,
+            target_version=proposal.expected_version,
+            content=content,
+            audience=proposal.audience,
+            sensitivity=proposal.sensitivity,
+            expires_at=draft.expires_at,
+            target_valid_until=current.target_valid_until,
+        )
+
+
+class OwnerActionMapper:
+    """Exact-type dispatch keeps every profile operation on its existing mapper."""
+
+    def __init__(
+        self, *, profiles: ProfileLifecycleActionMapper, memory: MemoryDecisionActionMapper
+    ) -> None:
+        self._profiles, self._memory = profiles, memory
+
+    def _mapper(self, intent: object) -> ProfileLifecycleActionMapper | MemoryDecisionActionMapper:
+        if type(intent) in {ProfileExportIntent, ProfileDeleteIntent}:
+            return self._profiles
+        if type(intent) in _INTENTS:
+            return self._memory
+        raise PermissionError("owner_mutation_intent_invalid")
+
+    def intent_commitment(
+        self, context: OwnerRequestContext, idempotency_key: UUID, intent: object
+    ) -> Commitment:
+        return self._mapper(intent).intent_commitment(context, idempotency_key, intent)
+
+    async def map_in_uow(
+        self, uow: object, context: OwnerRequestContext, intent: object, idempotency_key: UUID
+    ) -> MappedOwnerMutation:
+        return await self._mapper(intent).map_in_uow(uow, context, intent, idempotency_key)
+
+    async def review_in_uow(
+        self,
+        uow: object,
+        context: OwnerRequestContext,
+        intent: object,
+        action: ValidatedActionProposal,
+    ) -> PreparedMemoryReview | None:
+        mapper = self._mapper(intent)
+        if mapper is self._profiles:
+            return None
+        return await self._memory.review_in_uow(uow, context, intent, action)
+
+
+def _require_intent(intent: object) -> MemoryDecisionIntent:
+    if type(intent) not in _INTENTS:
+        raise PermissionError("memory_mutation_intent_invalid")
+    typed = cast(MemoryDecisionIntent, intent)
+    try:
+        closed = type(typed).model_validate(typed.model_dump(mode="python", warnings=False))
+    except (TypeError, ValueError):
+        raise PermissionError("memory_mutation_intent_invalid") from None
+    if closed != typed or set(vars(typed)) != set(type(typed).model_fields):
+        raise PermissionError("memory_mutation_intent_invalid")
+    return closed
+
+
+def _final_content(
+    intent: MemoryDecisionIntent, content: MemoryContent | None
+) -> MemoryContent | None:
+    if content is None or content.kind == "working":
+        raise PermissionError("memory_approval_content_invalid")
+    if type(intent) is MemoryRejectIntent:
+        return None
+    if type(intent) is MemoryEditApproveIntent:
+        if type(content) is not PreferenceContent:
+            raise PermissionError("memory_approval_edit_requires_preference")
+        return PreferenceContent.model_validate(
+            {**content.model_dump(mode="python"), "value": intent.replacement_value}, strict=True
+        )
+    return content

## apps/core/src/tuntun_core/api/memory_review.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/api/memory_review.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/memory_review.py
index e69de29..b5662be 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/api/memory_review.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/memory_review.py
@@ -0,0 +1,26 @@
+from __future__ import annotations
+
+from typing import Literal
+from uuid import UUID
+
+from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
+from tuntun_contracts.base import Sensitivity
+from tuntun_contracts.memory import MemoryAudience, MemoryContent
+from tuntun_core.api.owner_admin_dtos import ApprovalHandle
+
+
+class PreparedMemoryReview(BaseModel):
+    """Internal exact review; public transport requires closed content views."""
+
+    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
+    approval_id: ApprovalHandle
+    child_profile_id: UUID
+    decision: Literal["approve", "edit_approve", "reject"]
+    operation: Literal["create", "replace"]
+    proposal_version: int = Field(ge=1)
+    target_version: int | None = Field(default=None, ge=1)
+    content: MemoryContent
+    audience: MemoryAudience
+    sensitivity: Sensitivity
+    expires_at: AwareDatetime
+    target_valid_until: AwareDatetime | None

## apps/core/src/tuntun_core/api/mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/api/mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/mutations.py
index 4b0d422..2c3f58f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/api/mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/mutations.py
@@ -5,20 +5,21 @@ import hmac
 from collections.abc import AsyncIterator
 from contextlib import AbstractAsyncContextManager, asynccontextmanager
 from dataclasses import dataclass, replace
 from datetime import datetime, timedelta
 from typing import Protocol
 from uuid import UUID
 
 from tuntun_contracts.actions import ActionBinding, ActionReceipt, ValidatedActionProposal
 from tuntun_contracts.base import Commitment
 from tuntun_contracts.memory import ProposalContext
+from tuntun_core.api.memory_review import PreparedMemoryReview
 from tuntun_core.api.owner_auth import OwnerRequestContext
 from tuntun_core.services.actions.executor import (
     ActionMutationCoordinatorPort,
     PreparedExternalExecution,
 )
 from tuntun_core.services.actions.proposals import StagedActionProposal
 from tuntun_core.services.auth.persistence import (
     EncryptedPreparedMutationDisplay,
     PreparedMutationRecord,
     PreparedMutationRepositoryPort,
@@ -47,20 +48,21 @@ class MappedOwnerMutation:
         if type(self.display_text) is not str or not 1 <= len(self.display_text) <= 256:
             raise ValueError("mapped owner mutation display text is invalid")
 
 
 @dataclass(frozen=True, slots=True)
 class PreparedMutation:
     id: UUID
     proposal: ValidatedActionProposal
     display_text: str
     expires_at: datetime
+    prepared_review: PreparedMemoryReview | None = None
 
     def __post_init__(self) -> None:
         if type(self.id) is not UUID:
             raise TypeError("prepared mutation id must be an exact UUID")
         if type(self.proposal) is not ValidatedActionProposal:
             raise TypeError("prepared mutation proposal must be exact")
         if type(self.display_text) is not str or not 1 <= len(self.display_text) <= 256:
             raise ValueError("prepared mutation display text is invalid")
         if type(self.expires_at) is not datetime:
             raise TypeError("prepared mutation expiry must be an exact datetime")
@@ -81,20 +83,28 @@ class _IdPort(Protocol):
 class _AuthorityPort(Protocol):
     async def require_current_in_uow(
         self,
         uow: object,
         context: OwnerRequestContext,
         now: datetime,
     ) -> OwnerRequestContext: ...
 
 
 class _MapperPort(Protocol):
+    async def review_in_uow(
+        self,
+        uow: object,
+        context: OwnerRequestContext,
+        intent: object,
+        action: ValidatedActionProposal,
+    ) -> PreparedMemoryReview | None: ...
+
     def intent_commitment(
         self,
         context: OwnerRequestContext,
         idempotency_key: UUID,
         intent: object,
     ) -> Commitment: ...
 
     async def map_in_uow(
         self,
         uow: object,
@@ -263,20 +273,21 @@ class MutationCoordinator:
                 )
             except KeyError:
                 existing = None
             if existing is not None:
                 prepared = await self._project_existing(
                     uow,
                     context,
                     idempotency_key,
                     supplied_commitment,
                     existing,
+                    intent,
                 )
                 await self._require_current(uow, context, _require_now(self._clock.now()))
                 await uow.commit()
                 return prepared
 
             mapped = await self._mapper.map_in_uow(uow, context, intent, idempotency_key)
             if type(mapped) is not MappedOwnerMutation:
                 raise PermissionError("mapped_owner_mutation_invalid")
             _require_exact_commitment(
                 supplied_commitment,
@@ -314,27 +325,29 @@ class MutationCoordinator:
                 provider_name=None,
                 receipt_id=None,
                 created_at=now,
                 expires_at=expiry,
                 executed_at=None,
             )
             stored = await uow.prepared_mutations.insert_once_in_uow(candidate, now=now)
             if type(stored) is not PreparedMutationRecord or stored != candidate:
                 raise PermissionError("prepared_mutation_record_mismatch")
             display_text = self._open_display(stored)
+            review = await self._mapper.review_in_uow(uow, context, intent, staged.validated)
             await self._require_current(uow, context, _require_now(self._clock.now()))
             await uow.commit()
             return PreparedMutation(
                 id=stored.id,
                 proposal=staged.validated,
                 display_text=display_text,
                 expires_at=stored.expires_at,
+                prepared_review=review,
             )
 
     async def execute(
         self,
         context: OwnerRequestContext,
         intent: object,
         idempotency_key: UUID,
         step_up_grant_id: UUID,
     ) -> ActionReceipt:
         _require_context(context)
@@ -601,34 +614,37 @@ class MutationCoordinator:
         if type(current) is not OwnerRequestContext or current != context:
             raise PermissionError("owner_mutation_authority_mismatch")
 
     async def _project_existing(
         self,
         uow: object,
         context: OwnerRequestContext,
         idempotency_key: UUID,
         supplied_commitment: Commitment,
         stored: PreparedMutationRecord,
+        intent: object,
     ) -> PreparedMutation:
         self._require_record_scope(stored, context, idempotency_key)
         _require_exact_commitment(
             stored.intent_commitment,
             supplied_commitment,
             reason="prepared_mutation_intent_mismatch",
         )
         staged = await self._proposals.reload_validated_in_uow(uow, stored.proposal_id)
         self._require_persisted_proposal(staged, stored)
+        review = await self._mapper.review_in_uow(uow, context, intent, staged.validated)
         return PreparedMutation(
             id=stored.id,
             proposal=staged.validated,
             display_text=self._open_display(stored),
             expires_at=stored.expires_at,
+            prepared_review=review,
         )
 
     def _open_display(self, stored: PreparedMutationRecord) -> str:
         display_text = self._display.open(
             stored.encrypted_display,
             prepared_mutation_id=stored.id,
             proposal_id=stored.proposal_id,
             admin_session_id=stored.admin_session_id,
         )
         if type(display_text) is not str or not 1 <= len(display_text) <= _MAX_DISPLAY_TEXT_CHARS:

## apps/core/src/tuntun_core/bootstrap/owner_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
index 7a2a56a..489471d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
@@ -1,22 +1,24 @@
 from __future__ import annotations
 
 from dataclasses import dataclass
 from datetime import datetime
 from typing import Any, cast
 from uuid import UUID
 
 from tuntun_contracts.ports import ClockPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.memory_approval_locators import SqlMemoryApprovalLocatorService
 from tuntun_core.adapters.sqlcipher.prepared_display_crypto import PreparedMutationDisplayCipher
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.api.downloads import OwnerDownloadPorts
+from tuntun_core.api.memory_action_mapper import MemoryDecisionActionMapper, OwnerActionMapper
 from tuntun_core.api.mutations import MutationCoordinator
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.api.profile_action_mapper import ProfileLifecycleActionMapper
 from tuntun_core.api.profile_mutations import OwnerProfileMutationPorts
 from tuntun_core.api.profile_results import OwnerProfileExportResults
 from tuntun_core.bootstrap.action_memory import (
     ActionMemoryRuntime,
     UuidFactory,
     require_lifecycle_external_action_provider_ready,
@@ -33,20 +35,21 @@ from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
 from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope
 
 
 @dataclass(frozen=True, slots=True)
 class OwnerProfileMutationRuntime:
     auth: OwnerAuthPorts
     reads: OwnerReadPorts
     mutations: MutationCoordinator
     profile_mutations: OwnerProfileMutationPorts
     downloads: OwnerDownloadPorts
+    memory_approvals: SqlMemoryApprovalLocatorService
 
 
 class _HouseholdOwnerAuthority:
     def __init__(self, household_id: UUID, service: ProductionOwnerPasskeyAuthService) -> None:
         self._household_id = household_id
         self._service = service
 
     async def require_current_in_uow(
         self,
         uow: object,
@@ -102,29 +105,47 @@ def build_owner_profile_mutation_runtime(
         raise TypeError("owner profile composition authority is incomplete")
     reads = build_owner_read_ports(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         keys=keys,
         auth=ports,
     )
     authority = _HouseholdOwnerAuthority(household_id, ports.sessions)
     ids = UuidFactory()
-    mapper = ProfileLifecycleActionMapper(
+    profiles_mapper = ProfileLifecycleActionMapper(
         authority=authority,
         profile_crypto=ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id),
         commitments=action_memory.action_parameter_commitments,
         provenance=action_memory.action_provenance,
         sources=action_memory.local_action_sources,
         clock=clock,
         ids=ids,
     )
+    locators = SqlMemoryApprovalLocatorService(
+        factory=async_uow_factory,
+        authority=authority,
+        consents=action_memory.child_memory_consents,
+        commitments=action_memory.action_parameter_commitments,
+        clock=clock,
+    )
+    mapper = OwnerActionMapper(
+        profiles=profiles_mapper,
+        memory=MemoryDecisionActionMapper(
+            locators=locators,
+            commitments=action_memory.action_parameter_commitments,
+            provenance=action_memory.action_provenance,
+            sources=action_memory.local_action_sources,
+            clock=clock,
+            ids=ids,
+        ),
+    )
     mutation_scope = AtomicMutationScope(async_uow_factory)
     coordinator = MutationCoordinator(
         # The SQLCipher factory has registered the concrete repositories for these
         # narrower structural UoW protocols in the existing identity/action builders.
         proposals=cast(Any, action_memory.action_proposals),
         prepared_display=PreparedMutationDisplayCipher(
             keys.profile.root_key,
             source_key_id=keys.profile.key_id,
             household_id=household_id,
         ),
@@ -144,11 +165,12 @@ def build_owner_profile_mutation_runtime(
         clock=clock,
     )
     return OwnerProfileMutationRuntime(
         auth=ports,
         reads=reads,
         mutations=coordinator,
         profile_mutations=OwnerProfileMutationPorts(
             mutations=coordinator, export_view=results.view_for_receipt
         ),
         downloads=OwnerDownloadPorts(consume_once=results.consume_once, monotonic=clock.monotonic),
+        memory_approvals=locators,
     )

## tests/integration/storage/test_owner_memory_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/storage/test_owner_memory_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_mutations.py
index e69de29..d2c26a1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/storage/test_owner_memory_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_mutations.py
@@ -0,0 +1,936 @@
+from __future__ import annotations
+
+import base64
+import json
+from contextlib import asynccontextmanager
+from dataclasses import dataclass
+from datetime import timedelta
+from typing import Any
+from uuid import uuid4
+
+import pytest
+from cryptography.hazmat.primitives.asymmetric import ec
+from sqlalchemy import event
+from tuntun_contracts.actions import MemoryActionDraft
+from tuntun_contracts.base import Sensitivity, canonical_bytes
+from tuntun_contracts.commitments import commit_private
+from tuntun_contracts.provider import RouteAuthorization
+from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
+from tuntun_core.api.auth_dtos import (
+    BoundActionRequest,
+    BoundPasskeyAssertionRequest,
+    PinChallengeRequest,
+    PreparedMutationConfirmationRequest,
+)
+from tuntun_core.api.memory_action_mapper import (
+    MemoryApproveIntent,
+    MemoryEditApproveIntent,
+    MemoryRejectIntent,
+)
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.bootstrap.action_memory import (
+    build_sqlcipher_action_memory_runtime,
+    build_sqlcipher_lifecycle_external_action_provider,
+    install_lifecycle_external_action_provider,
+)
+from tuntun_core.bootstrap.container import (
+    build_task1_identity_container,
+    build_task1_sqlcipher_uow_factory,
+)
+from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime
+from tuntun_core.domain.profile import ConsentPurpose
+from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.budget.evidence import BudgetEvidenceService
+from tuntun_core.services.providers.output_pipeline import OutputContext, ValidatedAssistantOutput
+from tuntun_core.services.providers.output_validator import AssistantTurn
+from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt
+from tuntun_core.services.storage_time import utc_storage
+
+from tests.identity_support import task1_test_identity_keys
+from tests.integration.data_lifecycle.test_export_delete import (
+    _CompletingManagedBackupCatalog,
+    _insert_lifecycle_subject,
+    _profile_export_verifier,
+    _profile_export_writer,
+)
+from tests.integration.storage import test_child_trial_consent as consent_support
+from tests.integration.storage import test_production_owner_passkeys as passkeys
+from tests.integration.storage.test_owner_profile_mutations import Clock
+
+
+@dataclass
+class OwnerMemoryHarness:
+    database: Any
+    private_key: Any
+    context: Any
+    child_id: Any
+    keys: Any
+    clock: Any
+    factory: Any
+    identity: Any
+    actions: Any
+    owner: Any
+    consent: Any
+    proposal_id: Any
+    sign_count: int = 0
+
+
+@asynccontextmanager
+async def _owner_memory_runtime(database, profile_class="k2"):
+    private_key = ec.generate_private_key(ec.SECP256R1())
+    household_id, owner_id = passkeys._seed_owner_and_passkey(database.engine, private_key)
+    principal = passkeys._principal(household_id, owner_id)
+    context = OwnerRequestContext(principal=principal)
+    passkeys._seed_admin_session(database.engine, principal)
+    passkeys._seed_webauthn_session_authority(database.engine, principal)
+    child_id = uuid4()
+    keys, clock = task1_test_identity_keys(), Clock()
+    with database.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
+            (
+                ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id).seal_display_label(
+                    household_id, owner_id, 1, "Owner"
+                ),
+                str(owner_id),
+            ),
+        )
+        _insert_lifecycle_subject(
+            connection,
+            household_id=household_id,
+            subject_id=child_id,
+            profile_class=profile_class,
+            guardian_id=owner_id,
+            guardian_generation=1,
+            authority_generation=1,
+            version=1,
+        )
+    factory = build_task1_sqlcipher_uow_factory(database.engine, clock, keys)
+    try:
+        identity = build_task1_identity_container(
+            factory, clock, keys, action_authorities_installed=True
+        )
+        actions = build_sqlcipher_action_memory_runtime(
+            factory,
+            clock,
+            keys,
+            identity_services=identity.identity_services,
+            budget_evidence=BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", clock),
+        )
+        command = consent_support._runtime_grant_command(
+            keys,
+            household_id=household_id,
+            guardian_id=owner_id,
+            child_id=child_id,
+            purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
+        )
+        consent = await identity.identity_services.consents.grant(
+            command,
+            consent_support._runtime_auth(command, clock.now()),
+        )
+        assert (
+            await identity.identity_services.consents.require_current(
+                child_id, ConsentPurpose.CHILD_DURABLE_MEMORY, clock.now()
+            )
+            == consent
+        )
+        lifecycle = build_sqlcipher_lifecycle_external_action_provider(
+            factory,
+            clock,
+            keys,
+            receipts=actions.action_receipts,
+            action_results=actions.action_results,
+            memory_queries=actions.memory_queries,
+            subject_revocations=identity.subject_revocation_cascade,
+            backups=_CompletingManagedBackupCatalog(),
+            profile_export_verifier=_profile_export_verifier(),
+            profile_export_writer=_profile_export_writer(database.path.parent),
+        )
+        install_lifecycle_external_action_provider(actions.action_provider_registry, lifecycle)
+        owner = build_owner_profile_mutation_runtime(
+            household_id=household_id,
+            async_uow_factory=factory,
+            clock=clock,
+            keys=keys,
+            action_memory=actions,
+            authentication=identity.identity_services.authentication,
+            relying_party=WebAuthnRelyingParty(
+                rp_id=passkeys._RP_ID, origin=passkeys._ORIGIN, rp_name="Tuntun"
+            ),
+        )
+        harness = OwnerMemoryHarness(
+            database,
+            private_key,
+            context,
+            child_id,
+            keys,
+            clock,
+            factory,
+            identity,
+            actions,
+            owner,
+            consent,
+            None,
+        )
+        harness.proposal_id = await _stage_preference(harness)
+        with database.engine.connect() as connection:
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM authentication_grants"
+                ).scalar_one()
+                == 0
+            )
+            assert (
+                connection.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one() == 0
+            )
+        yield harness
+    finally:
+        await factory.aclose()
+
+
+async def _stage_preference(harness):
+    principal = harness.context.principal
+    session_id, turn_id = uuid4(), uuid4()
+    route = RouteAuthorization(
+        authorization_id=uuid4(),
+        request_id=uuid4(),
+        attempt_id=uuid4(),
+        purpose="cloud_reasoning",
+        household_id=principal.household_id,
+        subject_id=harness.child_id,
+        session_id=session_id,
+        turn_id=turn_id,
+        provider="openai",
+        model="gpt-5.6-sol",
+        request_commitment=commit_private(
+            harness.keys.action_parameters.root_key,
+            harness.keys.action_parameters.key_id,
+            "test.request",
+            b"request",
+        ),
+        max_input_bytes=32000,
+        max_input_units=8000,
+        privacy_receipt_id=uuid4(),
+        consent_receipt_ids=(harness.consent.id,),
+        budget_reservation_id=uuid4(),
+        maximum_sensitivity=Sensitivity.PERSONAL,
+        expires_at=harness.clock.now() + timedelta(minutes=5),
+    )
+    turn = AssistantTurn.model_validate(
+        {
+            "answer_text": "Okay",
+            "answer_language": "en",
+            "memory_proposals": (
+                {
+                    "kind": "remember_preference",
+                    "subject_ref": "subject:current",
+                    "category": "voice",
+                    "key": "detail",
+                    "value": "brief",
+                    "confidence_micros": 900000,
+                    "reason": "asked",
+                },
+            ),
+            "action_proposals": (),
+            "uncertainty_micros": 100000,
+        }
+    )
+    commitment = commit_private(
+        harness.keys.receipt.root_key,
+        harness.keys.receipt.key_id,
+        "provider.response.assistant-turn.v1",
+        canonical_bytes(turn),
+    )
+    receipt = harness.actions.provider_response_receipts._build_receipt(
+        route, commitment, harness.clock.now()
+    )
+    raw = harness.database.engine.raw_connection()
+    try:
+        raw.execute("PRAGMA foreign_keys=OFF")
+        raw.execute(
+            "INSERT INTO provider_response_receipts "
+            "(id,request_id,attempt_id,authorization_id,household_id,subject_id,session_id,"
+            "turn_id,provider,model,output_schema_version,response_hmac_key_id,"
+            "response_hmac_b64,receipt_hmac_key_id,receipt_hmac_b64,produced_at) "
+            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(receipt.receipt_id),
+                str(receipt.request_id),
+                str(receipt.attempt_id),
+                str(receipt.authorization_id),
+                str(receipt.household_id),
+                str(receipt.subject_id),
+                str(receipt.session_id),
+                str(receipt.turn_id),
+                receipt.provider,
+                receipt.model,
+                receipt.output_schema_version,
+                receipt.response_commitment.key_id,
+                receipt.response_commitment.value_b64,
+                receipt.receipt_hmac_key_id,
+                receipt.receipt_hmac_b64,
+                utc_storage(receipt.produced_at),
+            ),
+        )
+        raw.commit()
+    finally:
+        raw.close()
+    staged = await harness.actions.proposal_stager.stage(
+        ValidatedAssistantOutput(
+            turn=turn, route=route, response_receipt=VerifiedProviderResponseReceipt(receipt)
+        ),
+        OutputContext(
+            household_id=principal.household_id,
+            subject_id=harness.child_id,
+            session_id=session_id,
+            turn_id=turn_id,
+        ),
+    )
+    (proposal_id,) = staged.memory_proposal_ids
+    return proposal_id
+
+
+@pytest.mark.asyncio
+async def test_owner_memory_preparation_routes_to_exact_child_review(migrated_database):
+    async with _owner_memory_runtime(migrated_database) as harness:
+        handle = await harness.owner.memory_approvals.issue(harness.context, harness.proposal_id)
+        intent = MemoryApproveIntent(approval_id=handle, confirmed=True)
+        prepared = await harness.owner.mutations.prepare(harness.context, intent, uuid4())
+        assert prepared.prepared_review.content.value == "brief"
+
+
+async def _prepare(harness, *, intent_type=MemoryApproveIntent, replacement_value=None):
+    handle = await harness.owner.memory_approvals.issue(harness.context, harness.proposal_id)
+    fields = {"approval_id": handle, "confirmed": True}
+    if replacement_value is not None:
+        fields["replacement_value"] = replacement_value
+    intent = intent_type(**fields)
+    idempotency_key = uuid4()
+    prepared = await harness.owner.mutations.prepare(harness.context, intent, idempotency_key)
+    return intent, idempotency_key, prepared
+
+
+async def _verify(harness, prepared, idempotency_key):
+    harness.sign_count += 1
+    authentication = harness.owner.auth.step_up
+    assert authentication is not None
+    options = await authentication.create_passkey_options(
+        BoundActionRequest(prepared_mutation_id=prepared.id, idempotency_key=idempotency_key),
+        harness.context,
+    )
+    payload = json.loads(base64.b64decode(options.public_key_options_json_b64))
+    return await authentication.verify_passkey_assertion(
+        BoundPasskeyAssertionRequest(
+            prepared_mutation_id=prepared.id,
+            idempotency_key=idempotency_key,
+            assertion=passkeys._assertion(
+                private_key=harness.private_key,
+                sign_count=harness.sign_count,
+                challenge=passkeys._unb64url(payload["challenge"]),
+                user_handle=passkeys._user_handle(
+                    harness.context.principal.household_id, harness.context.principal.subject_id
+                ),
+            ),
+        ),
+        harness.context,
+    )
+
+
+def _counts(harness):
+    with harness.database.engine.connect() as connection:
+        return tuple(
+            connection.exec_driver_sql(
+                "SELECT (SELECT count(*) FROM memory_records),"
+                "(SELECT count(*) FROM action_proposals),"
+                "(SELECT count(*) FROM memory_record_child_authorities),"
+                "(SELECT count(*) FROM action_receipts),"
+                "(SELECT count(*) FROM audit_receipts)"
+            ).one()
+        )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("profile_class", ("k2", "n1"))
+@pytest.mark.parametrize("decision", ("approve", "edit_approve", "reject"))
+async def test_real_webauthn_child_decision_and_exact_replay(
+    migrated_database, profile_class, decision
+):
+    async with _owner_memory_runtime(migrated_database, profile_class) as h:
+        assert h.actions.child_memory_consents is h.identity.identity_services.consents
+        assert (
+            h.owner.auth.step_up._local_authentication
+            is h.identity.identity_services.authentication
+        )
+        intent_type = {
+            "approve": MemoryApproveIntent,
+            "edit_approve": MemoryEditApproveIntent,
+            "reject": MemoryRejectIntent,
+        }[decision]
+        intent, key, prepared = await _prepare(
+            h,
+            intent_type=intent_type,
+            replacement_value="concise please" if decision == "edit_approve" else None,
+        )
+        draft, review = prepared.proposal.draft, prepared.prepared_review
+        assert type(draft) is MemoryActionDraft
+        assert draft.proposal_id != h.proposal_id
+        assert draft.proposal_id_ref == draft.resource_id == h.proposal_id
+        assert draft.subject_id == h.child_id
+        assert prepared.binding.subject_id == h.context.principal.subject_id
+        assert prepared.binding.session_id == h.context.principal.admin_session_id
+        assert prepared.proposal.required_assurance == "passkey_verified"
+        assert review.child_profile_id == h.child_id
+        assert review.content.value == ("concise please" if decision == "edit_approve" else "brief")
+        assert review.approval_id == intent.approval_id
+        for hidden in (
+            h.consent.id,
+            h.proposal_id,
+            draft.proposal_id,
+            h.context.principal.subject_id,
+        ):
+            assert str(hidden) not in review.model_dump_json()
+        assert await h.owner.mutations.prepare(h.context, intent, key) == prepared
+        with h.database.engine.connect() as connection:
+            stored_locator = str(
+                connection.exec_driver_sql("SELECT * FROM child_memory_approval_locators").all()
+            )
+            assert intent.approval_id not in stored_locator
+            assert "brief" not in stored_locator
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM authentication_grants"
+                ).scalar_one()
+                == 0
+            )
+        grant = await _verify(h, prepared, key)
+        with h.database.engine.connect() as connection:
+            row = connection.exec_driver_sql(
+                "SELECT binding_json,assurance,assurance_source,consumed_at "
+                "FROM authentication_grants WHERE id=?",
+                (str(grant.step_up_grant_id),),
+            ).one()
+            assert tuple(row) == (
+                canonical_bytes(prepared.binding),
+                "passkey_verified",
+                "passkey",
+                None,
+            )
+            before_audits = {
+                row[0] for row in connection.exec_driver_sql("SELECT id FROM audit_receipts")
+            }
+        receipt = await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
+        assert receipt.outcome == "executed"
+        assert receipt.proposal_id == draft.proposal_id
+        with h.database.engine.connect() as connection:
+            assert tuple(
+                connection.exec_driver_sql(
+                    "SELECT status,decided_by_subject_id,decision_grant_id "
+                    "FROM memory_proposals WHERE proposal_id=?",
+                    (str(h.proposal_id),),
+                ).one()
+            ) == (
+                "rejected" if decision == "reject" else "approved",
+                str(h.context.principal.subject_id),
+                str(grant.step_up_grant_id),
+            )
+            assert tuple(
+                connection.exec_driver_sql(
+                    "SELECT state,grant_id,receipt_id FROM prepared_mutations WHERE id=?",
+                    (str(prepared.id),),
+                ).one()
+            ) == ("executed", str(grant.step_up_grant_id), str(receipt.receipt_id))
+            assert tuple(
+                connection.exec_driver_sql(
+                    "SELECT status,execution_receipt_id FROM action_proposals WHERE id=?",
+                    (str(draft.proposal_id),),
+                ).one()
+            ) == ("executed", str(receipt.receipt_id))
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
+                    (str(grant.step_up_grant_id),),
+                ).scalar_one()
+                is not None
+            )
+            audits = [
+                json.loads(row[1])
+                for row in connection.exec_driver_sql(
+                    "SELECT id,canonical_body_json FROM audit_receipts"
+                )
+                if row[0] not in before_audits
+            ]
+            assert any(
+                item["action_code"] == "memory.child.decision"
+                and item["outcome"] == ("rejected" if decision == "reject" else "approved")
+                and item["correlation_id"] == str(draft.proposal_id)
+                for item in audits
+            )
+            assert any(
+                item["reason_code"] == "memory.executed"
+                and item["correlation_id"] == str(draft.proposal_id)
+                for item in audits
+            )
+            if decision != "reject":
+                record = connection.exec_driver_sql(
+                    "SELECT memory_id,content_json FROM memory_records"
+                ).one()
+                assert record[0] == str(draft.child_decision_evidence.result_memory_id)
+                assert json.loads(record[1])["value"] == review.content.value
+        before_replay = _counts(h)
+        assert before_replay[0] == before_replay[2] == (0 if decision == "reject" else 1)
+        assert (
+            await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
+            == receipt
+        )
+        assert _counts(h) == before_replay
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("fault_phase", ("proposal_read", "record_authority", "decision_audit"))
+async def test_real_grant_consumption_and_all_effects_roll_back(migrated_database, fault_phase):
+    async with _owner_memory_runtime(migrated_database) as h:
+        intent, key, prepared = await _prepare(h)
+        grant = await _verify(h, prepared, key)
+        before = _counts(h)
+        consumed = False
+        fault = False
+
+        def observe(_connection, _cursor, statement, _parameters, _context, _many):
+            nonlocal consumed, fault
+            if " ".join(statement.split()).startswith(
+                "UPDATE authentication_grants SET consumed_at="
+            ):
+                consumed = True
+            if consumed and (
+                (
+                    fault_phase == "record_authority"
+                    and "INSERT INTO memory_record_child_authorities" in statement
+                )
+                or (fault_phase == "decision_audit" and "INSERT INTO audit_receipts" in statement)
+            ):
+                fault = True
+                raise RuntimeError("synthetic_post_consumption_failure")
+
+        def fail(_connection, _cursor, statement, _parameters, _context, _many):
+            nonlocal fault
+            if fault_phase == "proposal_read" and consumed and "FROM memory_proposals" in statement:
+                fault = True
+                raise RuntimeError("synthetic_post_consumption_failure")
+
+        event.listen(h.database.engine, "after_cursor_execute", observe)
+        event.listen(h.database.engine, "before_cursor_execute", fail)
+        try:
+            with pytest.raises(RuntimeError, match="synthetic_post_consumption_failure"):
+                await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
+        finally:
+            event.remove(h.database.engine, "after_cursor_execute", observe)
+            event.remove(h.database.engine, "before_cursor_execute", fail)
+        assert consumed and fault
+        assert _counts(h) == before
+        with h.database.engine.connect() as connection:
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
+                    (str(grant.step_up_grant_id),),
+                ).scalar_one()
+                is None
+            )
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT status FROM memory_proposals WHERE proposal_id=?", (str(h.proposal_id),)
+                ).scalar_one()
+                == "pending"
+            )
+            assert tuple(
+                connection.exec_driver_sql(
+                    "SELECT state,grant_id,receipt_id FROM prepared_mutations"
+                ).one()
+            ) == ("open", None, None)
+            assert tuple(
+                connection.exec_driver_sql(
+                    "SELECT status,execution_receipt_id FROM action_proposals"
+                ).one()
+            ) == ("pending", None)
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT consumed_at FROM webauthn_challenges"
+                ).scalar_one()
+                is not None
+            )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("factor", ("confirmation", "pin"))
+async def test_actual_prepared_child_floor_rejects_weaker_factor(migrated_database, factor):
+    async with _owner_memory_runtime(migrated_database) as h:
+        _, key, prepared = await _prepare(h)
+        auth = h.owner.auth.step_up
+        with pytest.raises(PermissionError):
+            if factor == "confirmation":
+                await auth.confirm(
+                    PreparedMutationConfirmationRequest(
+                        prepared_mutation_id=prepared.id, idempotency_key=key, response="confirm"
+                    ),
+                    h.context,
+                )
+            else:
+                await auth.verify_pin(
+                    PinChallengeRequest(
+                        prepared_mutation_id=prepared.id,
+                        idempotency_key=key,
+                        pin="correct horse battery staple",
+                    ),
+                    h.context,
+                )
+        with h.database.engine.connect() as connection:
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM authentication_grants"
+                ).scalar_one()
+                == 0
+            )
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM authentication_challenges"
+                ).scalar_one()
+                == 0
+            )
+            assert (
+                connection.exec_driver_sql("SELECT count(*) FROM webauthn_challenges").scalar_one()
+                == 0
+            )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "change",
+    ("child_generation", "guardian_generation", "guardian", "proposal_body", "consent", "expiry"),
+)
+async def test_fresh_review_and_real_execution_reject_changed_authority(
+    migrated_database, monkeypatch, change
+):
+    async with _owner_memory_runtime(migrated_database) as h:
+        intent, key, prepared = await _prepare(h)
+        grant = await _verify(h, prepared, key)
+        if change == "consent":
+            command = consent_support._runtime_grant_command(
+                h.keys,
+                household_id=h.context.principal.household_id,
+                guardian_id=h.context.principal.subject_id,
+                child_id=h.child_id,
+                purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
+                expected_latest_receipt_id=h.consent.id,
+            )
+            newer = await h.identity.identity_services.consents.grant(
+                command, consent_support._runtime_auth(command, h.clock.now())
+            )
+            assert newer.id != h.consent.id
+        elif change == "expiry":
+            later = h.clock.now() + timedelta(minutes=6)
+            monkeypatch.setattr(h.clock, "now", lambda: later)
+        else:
+            with h.database.engine.begin() as db:
+                if change == "child_generation":
+                    db.exec_driver_sql(
+                        "UPDATE subjects SET authority_generation=authority_generation+1 "
+                        "WHERE id=?",
+                        (str(h.child_id),),
+                    )
+                elif change == "guardian_generation":
+                    db.exec_driver_sql(
+                        "UPDATE subjects SET guardian_generation=guardian_generation+1 WHERE id=?",
+                        (str(h.child_id),),
+                    )
+                elif change == "guardian":
+                    other = uuid4()
+                    _insert_lifecycle_subject(
+                        db, household_id=h.context.principal.household_id, subject_id=other
+                    )
+                    db.exec_driver_sql(
+                        "UPDATE subjects SET guardian_id=? WHERE id=?",
+                        (str(other), str(h.child_id)),
+                    )
+                else:
+                    db.exec_driver_sql(
+                        "UPDATE memory_proposals SET "
+                        "content_json=json_set(content_json,'$.value','changed') "
+                        "WHERE proposal_id=?",
+                        (str(h.proposal_id),),
+                    )
+        before = _counts(h)
+        with pytest.raises((PermissionError, KeyError)):
+            await h.owner.mutations.prepare(h.context, intent, key)
+        with pytest.raises((PermissionError, KeyError)):
+            await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
+        assert _counts(h) == before
+        with h.database.engine.connect() as db:
+            assert (
+                db.exec_driver_sql(
+                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
+                    (str(grant.step_up_grant_id),),
+                ).scalar_one()
+                is None
+            )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "substitution",
+    (
+        "unknown_handle",
+        "scope_mac",
+        "version",
+        "household",
+        "guardian",
+        "wrong_session",
+        "intent_edit",
+        "grant",
+    ),
+)
+async def test_locator_and_prepared_exact_scope_denials(migrated_database, substitution):
+    async with _owner_memory_runtime(migrated_database) as h:
+        intent, key, prepared = await _prepare(h)
+        if substitution == "grant":
+            grant = await _verify(h, prepared, key)
+            second_intent, second_key, _ = await _prepare(h)
+            with pytest.raises((PermissionError, KeyError)):
+                await h.owner.mutations.execute(
+                    h.context, second_intent, second_key, grant.step_up_grant_id
+                )
+            with h.database.engine.connect() as db:
+                assert (
+                    db.exec_driver_sql(
+                        "SELECT consumed_at FROM authentication_grants WHERE id=?",
+                        (str(grant.step_up_grant_id),),
+                    ).scalar_one()
+                    is None
+                )
+            return
+        supplied_context = h.context
+        supplied_intent = intent
+        if substitution == "unknown_handle":
+            supplied_intent = MemoryApproveIntent(approval_id="appr_" + "Z" * 43, confirmed=True)
+            key = uuid4()
+        elif substitution == "wrong_session":
+            from dataclasses import replace
+
+            supplied_context = replace(
+                h.context,
+                principal=h.context.principal.model_copy(update={"admin_session_id": uuid4()}),
+            )
+        elif substitution == "intent_edit":
+            supplied_intent = MemoryEditApproveIntent(
+                approval_id=intent.approval_id, confirmed=True, replacement_value="changed"
+            )
+        else:
+            # A privileged storage fault is not sufficient to mint a usable locator.
+            raw = h.database.engine.raw_connection()
+            try:
+                raw.execute("PRAGMA foreign_keys=OFF")
+                if substitution == "scope_mac":
+                    raw.execute(
+                        "UPDATE child_memory_approval_locators SET scope_hmac=?",
+                        (base64.b64encode(b"x" * 32).decode(),),
+                    )
+                elif substitution == "version":
+                    raw.execute("UPDATE child_memory_approval_locators SET proposal_version=2")
+                else:
+                    column = "household_id" if substitution == "household" else "guardian_id"
+                    raw.execute(
+                        f"UPDATE child_memory_approval_locators SET {column}=?", (str(uuid4()),)
+                    )
+                raw.commit()
+            finally:
+                raw.close()
+        before = _counts(h)
+        with pytest.raises((PermissionError, KeyError)):
+            await h.owner.mutations.prepare(supplied_context, supplied_intent, key)
+        assert _counts(h) == before
+
+
+async def _stage_internal_variant(h, **changes):
+    """Supplemental internal kinds fixture; provider mapper remains preference-only."""
+    from tuntun_contracts.memory import MemoryProposalDraft
+    from tuntun_core.adapters.sqlcipher.local_memory import (
+        _proposal_context_from_row,
+        _proposal_draft_from_row,
+        _proposal_row,
+    )
+
+    async with h.factory() as uow:
+        row = await uow.run_sync(lambda tx: _proposal_row(tx, h.proposal_id))
+    original = _proposal_draft_from_row(row)
+    context = _proposal_context_from_row(row)
+    variant = MemoryProposalDraft.model_validate(
+        {
+            **original.model_dump(mode="python"),
+            "proposal_id": uuid4(),
+            "idempotency_key": uuid4(),
+            **changes,
+        },
+        strict=True,
+    )
+    await h.actions.memory_proposals.stage(variant, context)
+    h.proposal_id = variant.proposal_id
+    return variant
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("scope", ("guardian", "household"))
+async def test_locator_denied_scope_never_selects_pending_claim_body(migrated_database, scope):
+    async with _owner_memory_runtime(migrated_database) as h:
+        with h.database.engine.begin() as db:
+            if scope == "guardian":
+                other = uuid4()
+                _insert_lifecycle_subject(
+                    db, household_id=h.context.principal.household_id, subject_id=other
+                )
+                db.exec_driver_sql(
+                    "UPDATE subjects SET guardian_id=? WHERE id=?", (str(other), str(h.child_id))
+                )
+            else:
+                other = uuid4()
+                db.exec_driver_sql(
+                    "INSERT INTO households (id,display_label_ciphertext,timezone,created_at) "
+                    "VALUES(?,?,?,?)",
+                    (
+                        str(other),
+                        b"synthetic-household",
+                        "Asia/Singapore",
+                        utc_storage(h.clock.now()),
+                    ),
+                )
+                db.exec_driver_sql(
+                    "UPDATE memory_proposals SET household_id=? WHERE proposal_id=?",
+                    (str(other), str(h.proposal_id)),
+                )
+        bodies = []
+
+        def observe(_connection, _cursor, statement, _parameters, _context, _many):
+            if (
+                statement.lstrip().upper().startswith("SELECT")
+                and "content_json" in statement
+                and "memory_proposals" in statement
+            ):
+                bodies.append(statement)
+
+        event.listen(h.database.engine, "before_cursor_execute", observe)
+        try:
+            with pytest.raises(PermissionError):
+                await h.owner.memory_approvals.issue(h.context, h.proposal_id)
+        finally:
+            event.remove(h.database.engine, "before_cursor_execute", observe)
+        assert bodies == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "kind", ("episodic", "semantic", "preference", "procedural", "relational", "policy")
+)
+async def test_full_typed_review_all_durable_kinds_and_preference_only_edit(
+    migrated_database, kind
+):
+    from tuntun_contracts.memory import (
+        EpisodicContent,
+        PolicyContent,
+        PreferenceContent,
+        ProceduralContent,
+        RelationalContent,
+        SemanticContent,
+    )
+
+    async with _owner_memory_runtime(migrated_database) as h:
+        long_value = "A detailed final memory claim. " * 50
+        contents = {
+            "episodic": EpisodicContent(
+                kind="episodic",
+                event_summary=long_value,
+                occurred_at=h.clock.now(),
+                participant_ids=(h.child_id,),
+            ),
+            "semantic": SemanticContent(
+                kind="semantic", subject="child", predicate="likes", object=long_value
+            ),
+            "preference": PreferenceContent(
+                category="voice", key="detail", value=long_value, strength_micros=900000
+            ),
+            "procedural": ProceduralContent(
+                kind="procedural",
+                name="bedtime",
+                steps=tuple("Step " + str(i) + " " + "x" * 400 for i in range(8)),
+            ),
+            "relational": RelationalContent(
+                kind="relational",
+                subject_id=h.child_id,
+                relation="guardian",
+                object_subject_id=h.context.principal.subject_id,
+            ),
+            "policy": PolicyContent(kind="policy", key="volume", value=3),
+        }
+        content = contents[kind]
+        await _stage_internal_variant(h, content=content)
+        intent, key, prepared = await _prepare(h)
+        assert prepared.prepared_review.content == content
+        assert len(prepared.display_text) <= 256
+        assert await h.owner.mutations.prepare(h.context, intent, key) == prepared
+        if kind != "preference":
+            with pytest.raises(PermissionError, match="edit_requires_preference"):
+                await _prepare(h, intent_type=MemoryEditApproveIntent, replacement_value="bounded")
+        grant = await _verify(h, prepared, key)
+        await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
+        with h.database.engine.connect() as db:
+            assert json.loads(
+                db.exec_driver_sql("SELECT content_json FROM memory_records").scalar_one()
+            ) == content.model_dump(mode="json")
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("deadline", (None, "past", "future"))
+async def test_prepared_replace_freezes_deadline_and_preserves_authority_history(
+    migrated_database, deadline
+):
+    async with _owner_memory_runtime(migrated_database) as h:
+        intent, key, prepared = await _prepare(h)
+        grant = await _verify(h, prepared, key)
+        await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
+        result_id = prepared.proposal.draft.child_decision_evidence.result_memory_id
+        exact_deadline = (
+            None
+            if deadline is None
+            else h.clock.now() + timedelta(days=-1 if deadline == "past" else 30)
+        )
+        with h.database.engine.begin() as db:
+            db.exec_driver_sql(
+                "UPDATE memory_records SET valid_until=? WHERE memory_id=?",
+                (None if exact_deadline is None else utc_storage(exact_deadline), str(result_id)),
+            )
+            history = tuple(
+                db.exec_driver_sql("SELECT * FROM memory_record_child_authorities").one()
+            )
+        await _stage_internal_variant(
+            h, operation="replace", target_memory_id=result_id, expected_version=1
+        )
+        intent, key, prepared = await _prepare(h)
+        assert prepared.prepared_review.target_valid_until == exact_deadline
+        assert prepared.prepared_review.target_version == 1
+        assert prepared.proposal.draft.child_decision_evidence.result_memory_id == result_id
+        grant = await _verify(h, prepared, key)
+        await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
+        with h.database.engine.connect() as db:
+            assert tuple(
+                db.exec_driver_sql("SELECT version,valid_until FROM memory_records").one()
+            ) == (2, None if exact_deadline is None else utc_storage(exact_deadline))
+            assert (
+                tuple(
+                    db.exec_driver_sql(
+                        "SELECT * FROM memory_record_child_authorities WHERE memory_version=1"
+                    ).one()
+                )
+                == history
+            )
+            assert (
+                db.exec_driver_sql(
+                    "SELECT count(*) FROM memory_record_child_authorities"
+                ).scalar_one()
+                == 2
+            )

## tests/unit/api/test_memory_action_mapper.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/unit/api/test_memory_action_mapper.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_memory_action_mapper.py
index e69de29..ac1b2a4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/unit/api/test_memory_action_mapper.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_memory_action_mapper.py
@@ -0,0 +1,40 @@
+from __future__ import annotations
+
+from uuid import uuid4
+
+import pytest
+from pydantic import ValidationError
+from tuntun_core.api.memory_action_mapper import (
+    MemoryApproveIntent,
+    MemoryEditApproveIntent,
+    _require_intent,
+)
+
+
+@pytest.mark.parametrize("value", (False, 1, "true", None))
+def test_constructed_intent_requires_exact_true_confirmation(value):
+    intent = MemoryApproveIntent.model_construct(approval_id="appr_" + "A" * 43, confirmed=value)
+    with pytest.raises(PermissionError):
+        _require_intent(intent)
+
+
+def test_intent_rejects_subclass_extra_authority_and_raw_uuid():
+    class Subclass(MemoryApproveIntent):
+        pass
+
+    with pytest.raises(PermissionError):
+        _require_intent(Subclass(approval_id="appr_" + "A" * 43, confirmed=True))
+    with pytest.raises(ValidationError):
+        MemoryApproveIntent(approval_id=str(uuid4()), confirmed=True)
+    valid = MemoryApproveIntent(approval_id="appr_" + "A" * 43, confirmed=True)
+    with pytest.raises(PermissionError):
+        _require_intent(valid.model_copy(update={"child_profile_id": uuid4()}))
+
+
+def test_preference_edit_keeps_existing_512_character_bound():
+    values = {"approval_id": "appr_" + "A" * 43, "confirmed": True}
+    assert (
+        len(MemoryEditApproveIntent(**values, replacement_value="x" * 512).replacement_value) == 512
+    )
+    with pytest.raises(ValidationError):
+        MemoryEditApproveIntent(**values, replacement_value="x" * 513)

## tests/unit/api/test_owner_mutation_coordinator.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/unit/api/test_owner_mutation_coordinator.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_mutation_coordinator.py
index d3b5bc7..199f646 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/unit/api/test_owner_mutation_coordinator.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_mutation_coordinator.py
@@ -196,20 +196,23 @@ class _LockCheckingAuthority(_Authority):
         self,
         uow: object,
         context: OwnerRequestContext,
         now: datetime,
     ) -> OwnerRequestContext:
         assert self._locks.active
         return await super().require_current_in_uow(uow, context, now)
 
 
 class _Mapper:
+    async def review_in_uow(self, uow, context, intent, action):
+        return None
+
     def __init__(self, mapped: MappedOwnerMutation) -> None:
         self.mapped = mapped
         self.intent_calls: list[tuple[OwnerRequestContext, UUID, object]] = []
         self.calls: list[tuple[object, OwnerRequestContext, object, UUID]] = []
 
     def intent_commitment(
         self,
         context: OwnerRequestContext,
         idempotency_key: UUID,
         intent: object,

## tests/integration/storage/test_owner_profile_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/storage/test_owner_profile_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_mutations.py
index 0d473c8..f7107a6 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/storage/test_owner_profile_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_mutations.py
@@ -165,20 +165,21 @@ async def test_owner_profile_lifecycle_uses_real_admin_session_without_conversat
         with pytest.raises(PermissionError, match="profile_confirmation_label_mismatch"):
             await coordinator.prepare(
                 context, intent.model_copy(update={"exact_label": "wrong"}), idempotency_key
             )
         with migrated_database.engine.connect() as connection:
             assert (
                 connection.exec_driver_sql("SELECT count(*) FROM prepared_mutations").scalar_one()
                 == 0
             )
         prepared = await coordinator.prepare(context, intent, idempotency_key)
+        assert prepared.prepared_review is None
         repeated = await coordinator.prepare(context, intent, idempotency_key)
         assert repeated == prepared
         with pytest.raises(PermissionError, match="prepared_mutation_intent_mismatch"):
             await coordinator.prepare(
                 context, intent.model_copy(update={"exact_label": "changed"}), idempotency_key
             )
         assert prepared.binding.subject_id == owner_id != profile_id
         assert prepared.binding.session_id == principal.admin_session_id
         assert prepared.binding.resource_id == profile_id
         assert prepared.proposal.required_assurance == "passkey_verified"
