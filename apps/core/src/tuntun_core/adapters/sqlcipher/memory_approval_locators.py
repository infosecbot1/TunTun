from __future__ import annotations

import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol, cast
from uuid import UUID

from pydantic import TypeAdapter
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.memory import MemoryProposalDraft
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.local_memory import (
    _CHILD_PROFILE_CLASSES,
    ChildMemoryConsentVerifierPort,
    _child_proposal_authority,
    _load_current_active_guardian,
    _load_exact_scoped_profile,
    _proposal_admission_metadata,
    _proposal_context_from_row,
    _proposal_draft_from_row,
    _proposal_row,
    _require_child_proposal_draft,
    _require_exact_child_consent,
    _require_exact_child_replacement_target,
)
from tuntun_core.adapters.sqlcipher.owner_approval_tokens import OwnerApprovalTokenCipher
from tuntun_core.api.owner_admin_dtos import ApprovalHandle
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.domain.profile import ConsentPurpose
from tuntun_core.services.identity.consent import ConsentDenied
from tuntun_core.services.identity.runtime import PrivateCommitmentService
from tuntun_core.services.memory.child_authority import (
    AuthenticatedChildMemoryProposalAuthority,
    MemoryChildAuthorityCommitments,
)
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol


class OwnerAuthorityPort(Protocol):
    async def require_current_in_uow(
        self, uow: object, context: OwnerRequestContext, now: datetime
    ) -> OwnerRequestContext: ...


class _Clock(Protocol):
    def now(self) -> datetime: ...


@dataclass(frozen=True, slots=True)
class CurrentMemoryApproval:
    proposal: MemoryProposalDraft
    captured: AuthenticatedChildMemoryProposalAuthority
    target_valid_until: datetime | None
    locator_expires_at: datetime


class SqlMemoryApprovalLocatorService:
    """Authenticated internal issuance. A handle locates, but never authorizes."""

    def __init__(
        self,
        *,
        factory: AsyncUnitOfWorkFactory,
        authority: OwnerAuthorityPort,
        consents: ChildMemoryConsentVerifierPort,
        commitments: PrivateCommitmentService,
        approval_tokens: OwnerApprovalTokenCipher,
        clock: _Clock,
    ) -> None:
        self._factory = factory
        self._authority = authority
        self._consents = consents
        self._commitments = commitments
        self._child_commitments = MemoryChildAuthorityCommitments(commitments)
        self._approval_tokens = approval_tokens
        self._clock = clock

    async def issue(
        self,
        context: OwnerRequestContext,
        proposal_id: UUID,
        *,
        proposal_version: int = 1,
    ) -> str:
        if (
            type(proposal_id) is not UUID
            or type(proposal_version) is not int
            or proposal_version < 1
        ):
            raise PermissionError("memory_approval_locator_invalid")
        async with self._factory() as uow:
            now = self._clock.now()
            current = await self._load_current(uow, context, proposal_id, proposal_version, now)
            handle = "appr_" + secrets.token_urlsafe(32)
            digest = self._digest(handle)
            expires_at = min(
                current.proposal.expires_at,
                now + timedelta(minutes=5),
                context.principal.idle_expires_at,
                context.principal.absolute_expires_at,
            )
            values = {
                "digest": digest,
                "key_id": self._commitments.key_id,
                "household_id": str(context.principal.household_id),
                "guardian_id": str(context.principal.subject_id),
                "proposal_id": str(proposal_id),
                "proposal_version": proposal_version,
                "created_at": utc_storage(now),
                "expires_at": utc_storage(expires_at),
            }
            scope_hmac = self._scope_hmac(values)

            def insert(tx: UnitOfWorkProtocol) -> None:
                tx.exec_driver_sql(
                    "DELETE FROM child_memory_approval_locators WHERE expires_at<=?",
                    (utc_storage(now),),
                )
                tx.exec_driver_sql(
                    "INSERT INTO child_memory_approval_locators "
                    "(digest,key_id,household_id,guardian_id,proposal_id,proposal_version,"
                    "created_at,expires_at,scope_hmac) "
                    "VALUES(?,?,?,?,?,?,?,?,?)",
                    (*values.values(), scope_hmac),
                )

            await uow.run_sync(insert)
            await self._require_owner(uow, context, self._clock.now())
            await uow.commit()
            return handle
        raise PermissionError("memory_approval_issuance_incomplete")

    async def resolve_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        context: OwnerRequestContext,
        handle: str,
    ) -> CurrentMemoryApproval:
        now = self._clock.now()
        await self._require_owner(uow, context, now)
        if type(handle) is str and handle.startswith("appr_r1_"):
            target = self._approval_tokens.open_request(context, handle, now=now)
            if (
                target.key.namespace != "memory"
                or target.key.version != 1
                or target.pending_at_issuance is not True
                or type(target.target_id) is not UUID
            ):
                raise PermissionError("memory_approval_locator_unavailable")
            current = await self._load_current(
                uow,
                context,
                target.key.request_id,
                target.key.version,
                now,
                expected_subject_id=target.target_id,
            )
            fresh_now = self._clock.now()
            if (
                type(fresh_now) is not datetime
                or fresh_now.utcoffset() != timedelta(0)
                or fresh_now >= target.expires_at
                or fresh_now >= context.principal.idle_expires_at
                or fresh_now >= context.principal.absolute_expires_at
            ):
                raise PermissionError("memory_approval_locator_unavailable")
            return CurrentMemoryApproval(
                current.proposal,
                current.captured,
                current.target_valid_until,
                target.expires_at,
            )
        digest = self._digest(handle)

        def load(tx: UnitOfWorkProtocol) -> dict[str, object] | None:
            row = (
                tx.exec_driver_sql(
                    "SELECT * FROM child_memory_approval_locators WHERE digest=?", (digest,)
                )
                .mappings()
                .first()
            )
            return None if row is None else dict(row)

        row = await uow.run_sync(load)
        if row is None:
            raise PermissionError("memory_approval_locator_unavailable")
        signature = row.pop("scope_hmac")
        if (
            type(signature) is not str
            or not hmac.compare_digest(signature, self._scope_hmac(row))
            or row["key_id"] != self._commitments.key_id
            or row["household_id"] != str(context.principal.household_id)
            or row["guardian_id"] != str(context.principal.subject_id)
            or not parse_utc_storage(str(row["created_at"]))
            <= now
            < parse_utc_storage(str(row["expires_at"]))
        ):
            raise PermissionError("memory_approval_locator_unavailable")
        current = await self._load_current(
            uow, context, UUID(str(row["proposal_id"])), cast(int, row["proposal_version"]), now
        )
        return CurrentMemoryApproval(
            current.proposal,
            current.captured,
            current.target_valid_until,
            parse_utc_storage(str(row["expires_at"])),
        )

    def _digest(self, handle: str) -> str:
        try:
            TypeAdapter(ApprovalHandle).validate_python(handle, strict=True)
        except (TypeError, ValueError):
            raise PermissionError("memory_approval_locator_invalid") from None
        return self._commitments.commit_private(
            "memory.child.approval.locator.v1", handle.encode("ascii")
        ).value_b64

    def _scope_hmac(self, values: dict[str, object]) -> str:
        return self._commitments.commit_private(
            "memory.child.approval.locator.scope.v1", canonical_mapping_bytes(values)
        ).value_b64

    async def _require_owner(
        self, uow: object, context: OwnerRequestContext, now: datetime
    ) -> None:
        if (
            type(context) is not OwnerRequestContext
            or type(now) is not datetime
            or now.utcoffset() != timedelta(0)
        ):
            raise PermissionError("memory_approval_authority_required")
        current = await self._authority.require_current_in_uow(uow, context, now)
        if type(current) is not OwnerRequestContext or current != context:
            raise PermissionError("memory_approval_authority_required")

    async def _load_current(
        self,
        uow: AsyncUnitOfWorkProtocol,
        context: OwnerRequestContext,
        proposal_id: UUID,
        version: int,
        now: datetime,
        *,
        expected_subject_id: UUID | None = None,
    ) -> CurrentMemoryApproval:
        await self._require_owner(uow, context, now)

        metadata = await uow.run_sync(lambda tx: _proposal_admission_metadata(tx, proposal_id))
        if (
            (expected_subject_id is not None and type(expected_subject_id) is not UUID)
            or metadata is None
            or metadata["status"] != "pending"
            or metadata["proposal_version"] != version
            or metadata["household_id"] != str(context.principal.household_id)
            or (
                expected_subject_id is not None
                and metadata["subject_id"] != str(expected_subject_id)
            )
            or parse_utc_storage(str(metadata["expires_at"])) <= now
        ):
            raise PermissionError("memory_approval_proposal_unavailable")
        child = await _load_exact_scoped_profile(
            uow, context.principal.household_id, UUID(str(metadata["subject_id"]))
        )
        guardian = await _load_current_active_guardian(uow, child)
        if (
            child.profile_class not in _CHILD_PROFILE_CLASSES
            or guardian.id != context.principal.subject_id
        ):
            raise PermissionError("memory_approval_guardian_required")
        try:
            receipt = await self._consents.require_current_in_uow(
                cast(IdentityUnitOfWork, uow), child.id, ConsentPurpose.CHILD_DURABLE_MEMORY, now
            )
        except ConsentDenied as error:
            raise PermissionError("memory_approval_consent_required") from error
        _require_exact_child_consent(receipt, child, guardian, now)

        def capture(tx: UnitOfWorkProtocol) -> str:
            authority = _child_proposal_authority(tx, proposal_id, version)
            if authority is None:
                raise PermissionError("memory_approval_capture_required")
            return authority.model_dump_json()

        captured = AuthenticatedChildMemoryProposalAuthority.model_validate_json(
            await uow.run_sync(capture), strict=True
        )
        if (
            captured.household_id != child.household_id
            or captured.subject_id != child.id
            or captured.guardian_id != guardian.id
            or captured.guardian_generation != child.guardian_generation
            or captured.subject_authority_generation != child.authority_generation
            or captured.child_consent_receipt_id != receipt.id
        ):
            raise PermissionError("memory_approval_authority_changed")
        # Only current guardian/child/receipt metadata may admit the pending body.
        row = await uow.run_sync(lambda tx: _proposal_row(tx, proposal_id))
        if row is None or any(row[name] != value for name, value in metadata.items()):
            raise PermissionError("memory_approval_proposal_changed")
        proposal = _proposal_draft_from_row(row)
        _require_child_proposal_draft(proposal)
        self._child_commitments.require_proposal(
            proposal, _proposal_context_from_row(row), captured
        )

        def target_deadline(tx: UnitOfWorkProtocol) -> str | None:
            _require_exact_child_replacement_target(tx, proposal)
            if proposal.operation == "replace":
                value = tx.exec_driver_sql(
                    "SELECT valid_until FROM memory_records WHERE memory_id=?",
                    (str(proposal.target_memory_id),),
                ).scalar_one()
                return cast(str | None, value)
            return None

        target_expiry = await uow.run_sync(target_deadline)
        return CurrentMemoryApproval(
            proposal,
            captured,
            None if target_expiry is None else parse_utc_storage(target_expiry),
            proposal.expires_at,
        )
