from __future__ import annotations

import hmac
from datetime import datetime, timedelta
from typing import Annotated, Literal, Protocol, cast
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from tuntun_contracts.actions import ProfileActionDraft
from tuntun_contracts.base import Commitment, canonical_mapping_bytes
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.api.mutations import MappedOwnerMutation
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.domain.profile import Profile
from tuntun_core.services.actions.parameter_binding import ActionResourceScopeBuilder
from tuntun_core.services.actions.provenance import ActionProposalProvenance
from tuntun_core.services.data_lifecycle.export import (
    profile_delete_parameters,
    profile_export_parameters,
)
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol


class _ProfileIntent(BaseModel):
    # Exact confirmation must preserve the encrypted label's UTF-8 representation.
    # ContractModel normalizes strings and therefore is not suitable here.
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)

    profile_id: UUID
    exact_label: Annotated[str, Field(min_length=1, max_length=128)]

    @field_validator("exact_label")
    @classmethod
    def usable_label(cls, value: str) -> str:
        if any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in value):
            raise ValueError("profile confirmation label is invalid")
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:
            raise ValueError("profile confirmation label is invalid") from None
        return value


class ProfileExportIntent(_ProfileIntent):
    action_name: Literal["profile.export"] = "profile.export"
    format: Literal["ttbk"] = "ttbk"
    scope: Literal["whole_profile"] = "whole_profile"


class ProfileDeleteIntent(_ProfileIntent):
    action_name: Literal["profile.delete"] = "profile.delete"


type ProfileLifecycleIntent = ProfileExportIntent | ProfileDeleteIntent


class _Authority(Protocol):
    async def require_current_in_uow(
        self, uow: object, context: OwnerRequestContext, now: datetime
    ) -> OwnerRequestContext: ...


class _ProfileCrypto(Protocol):
    def open_display_label(
        self,
        household_id: UUID,
        subject_id: UUID,
        profile_version: int,
        encrypted_display_label: bytes,
    ) -> str: ...


class _Commitments(Protocol):
    def commit_private(self, purpose: str, payload: bytes) -> Commitment: ...


class _Sources(Protocol):
    async def issue_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        context: ProposalContext,
        *,
        origin: Literal["admin", "local"],
    ) -> UUID: ...


class _Profiles(Protocol):
    async def get_scoped(self, household_id: UUID, subject_id: UUID) -> Profile: ...


class _ProfileUow(AsyncUnitOfWorkProtocol, Protocol):
    profiles: _Profiles


class _Clock(Protocol):
    def now(self) -> datetime: ...


class _Ids(Protocol):
    def uuid4(self) -> UUID: ...


class ProfileLifecycleActionMapper:
    """Server-authoritative profile intents for the existing owner coordinator.

    The actor is the current owner; the draft subject is the selected profile.
    Label confirmation is committed in the prepared intent, while the frozen
    action binds the server-loaded target version through the canonical builder.
    All reads and source auditing use the caller's transaction.
    """

    def __init__(
        self,
        *,
        authority: _Authority,
        profile_crypto: _ProfileCrypto,
        commitments: _Commitments,
        provenance: ActionProposalProvenance,
        sources: _Sources,
        clock: _Clock,
        ids: _Ids,
    ) -> None:
        self._authority = authority
        self._crypto = profile_crypto
        self._commitments = commitments
        self._provenance = provenance
        self._sources = sources
        self._clock = clock
        self._ids = ids
        self._scopes = ActionResourceScopeBuilder()

    def intent_commitment(
        self,
        context: OwnerRequestContext,
        idempotency_key: UUID,
        intent: object,
    ) -> Commitment:
        closed = _require_intent(intent)
        _require_context(context, idempotency_key)
        committed_intent = closed.model_dump(mode="json", exclude={"exact_label"})
        # Canonical JSON normalizes strings; bind bytes to distinguish canonically
        # equivalent labels as required by exact confirmation.
        committed_intent["exact_label_utf8"] = closed.exact_label.encode("utf-8")
        return self._commitments.commit_private(
            "owner.profile-lifecycle.intent.v1",
            canonical_mapping_bytes(
                {
                    "principal": context.principal.model_dump(mode="json"),
                    "lan_origin_generation": context.lan_origin_generation,
                    "idempotency_key": idempotency_key,
                    "intent": committed_intent,
                }
            ),
        )

    async def map_in_uow(
        self,
        uow: object,
        context: OwnerRequestContext,
        intent: object,
        idempotency_key: UUID,
    ) -> MappedOwnerMutation:
        closed = _require_intent(intent)
        commitment = self.intent_commitment(context, idempotency_key, closed)
        now = self._clock.now()
        if type(now) is not datetime or now.utcoffset() != timedelta(0):
            raise PermissionError("owner_mutation_clock_invalid")
        current = await self._authority.require_current_in_uow(uow, context, now)
        if type(current) is not OwnerRequestContext or current != context:
            raise PermissionError("owner_mutation_authority_mismatch")
        principal = context.principal
        if (
            not principal.authenticated_at
            <= now
            < min(principal.idle_expires_at, principal.absolute_expires_at)
        ):
            raise PermissionError("owner_mutation_session_expired")
        transaction = cast(_ProfileUow, uow)
        try:
            profile = await transaction.profiles.get_scoped(
                principal.household_id, closed.profile_id
            )
            if type(profile) is not Profile:
                raise ValueError("invalid profile projection")
            profile = Profile.model_validate(profile.model_dump(mode="python"))
        except (KeyError, TypeError, ValueError):
            raise PermissionError("profile_mutation_target_unavailable") from None
        if (
            profile.id != closed.profile_id
            or profile.household_id != principal.household_id
            or not profile.active
            or profile.revoked_at is not None
        ):
            raise PermissionError("profile_mutation_target_unavailable")
        try:
            label = self._crypto.open_display_label(
                profile.household_id,
                profile.id,
                profile.version,
                profile.encrypted_display_label,
            )
            label = _ProfileIntent(profile_id=profile.id, exact_label=label).exact_label
        except (PermissionError, TypeError, ValueError):
            raise PermissionError("profile_mutation_target_unavailable") from None
        if not hmac.compare_digest(label.encode("utf-8"), closed.exact_label.encode("utf-8")):
            raise PermissionError("profile_confirmation_label_mismatch")
        parameters = (
            profile_export_parameters
            if type(closed) is ProfileExportIntent
            else profile_delete_parameters
        )(profile_id=profile.id, expected_version=profile.version)
        draft = ProfileActionDraft(
            proposal_id=self._ids.uuid4(),
            schema_version="1.0",
            action_name=closed.action_name,
            resource_type="profile",
            resource_id=profile.id,
            subject_id=profile.id,
            expected_version=profile.version,
            parameters_commitment=self._commitments.commit_private(
                "action.parameters",
                canonical_mapping_bytes(parameters),
            ),
            uncertainty_micros=0,
            expires_at=min(
                now + timedelta(minutes=5), principal.idle_expires_at, principal.absolute_expires_at
            ),
            idempotency_key=idempotency_key,
        )
        proposal_context = ProposalContext(
            household_id=principal.household_id,
            subject_id=principal.subject_id,
            actor_subject_id=principal.subject_id,
            session_id=principal.admin_session_id,
            turn_id=self._ids.uuid4(),
        )
        source_id = await self._sources.issue_in_uow(transaction, proposal_context, origin="admin")
        self._provenance.attach_local(
            draft, proposal_context, source_receipt_id=source_id, origin="admin"
        )
        display = (
            f"Export {label}. Exported copies cannot be remotely revoked."
            if type(closed) is ProfileExportIntent
            else f"Delete {label} and its managed data."
        )
        return MappedOwnerMutation(
            draft=draft,
            context=proposal_context,
            resource_scope=self._scopes.build(draft),
            intent_commitment=commitment,
            display_text=display,
        )


def _require_intent(intent: object) -> ProfileLifecycleIntent:
    if type(intent) not in {ProfileExportIntent, ProfileDeleteIntent}:
        raise PermissionError("profile_mutation_intent_invalid")
    typed = cast(ProfileLifecycleIntent, intent)
    try:
        closed = type(typed).model_validate(typed.model_dump(mode="python", warnings=False))
    except (TypeError, ValueError):
        raise PermissionError("profile_mutation_intent_invalid") from None
    if closed != typed or set(vars(typed)) != set(type(typed).model_fields):
        raise PermissionError("profile_mutation_intent_invalid")
    return closed


def _require_context(context: OwnerRequestContext, idempotency_key: UUID) -> None:
    if type(context) is not OwnerRequestContext or type(idempotency_key) is not UUID:
        raise PermissionError("owner_request_context_required")
    if (
        type(context.principal) is not AdminSessionPrincipal
        or context.lan_origin_generation is not None
    ):
        raise PermissionError("owner_request_context_required")
    try:
        current = AdminSessionPrincipal.model_validate(context.principal.model_dump(mode="python"))
    except ValidationError:
        raise PermissionError("owner_request_context_required") from None
    if current != context.principal or current.access_mode != "loopback":
        raise PermissionError("owner_request_context_required")
