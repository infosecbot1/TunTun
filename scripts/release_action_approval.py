from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol, cast
from uuid import UUID

import rfc8785
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    FamilyStageReviewActionDraft,
    ReleaseP1R0ActionDraft,
)
from tuntun_contracts.base import Commitment
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.services.actions.claims import ActionExecutionClaim
from tuntun_core.services.actions.parameter_binding import ActionParameterBindingVerifier
from tuntun_core.services.actions.proposals import StagedActionProposal
from tuntun_core.services.actions.providers.external import external_service_action_parameters
from tuntun_core.services.actions.receipts import ActionReceiptValidator
from tuntun_core.services.policy.action_registry import ActionRegistry

from scripts.evidence import canonical

if __package__ in {None, ""}:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    sys.modules.setdefault("scripts.release_action_approval", sys.modules[__name__])


type ReleaseActionDraftType = type[FamilyStageReviewActionDraft] | type[ReleaseP1R0ActionDraft]

_SUPPORTED_DRAFTS: dict[str, ReleaseActionDraftType] = {
    "release.family_stage.review": FamilyStageReviewActionDraft,
    "release.p1r0": ReleaseP1R0ActionDraft,
}
_RELEASE_ACTION_PROVIDER = "phase1_external_services"


@dataclass(frozen=True, slots=True, init=False)
class ReleaseActionExecution:
    receipt_id: UUID
    consumed_at: datetime

    def __init__(
        self,
        *,
        receipt_id: UUID,
        consumed_at: datetime | None = None,
        approved_at: datetime | None = None,
    ) -> None:
        if consumed_at is not None and approved_at is not None:
            raise ValueError("release action execution timestamp rejected")
        exact_consumed_at = consumed_at if consumed_at is not None else approved_at
        object.__setattr__(self, "receipt_id", receipt_id)
        object.__setattr__(self, "consumed_at", exact_consumed_at)
        self.__post_init__()

    def __post_init__(self) -> None:
        if type(self.receipt_id) is not UUID or self.receipt_id.int == 0:
            raise ValueError("release action execution receipt rejected")
        object.__setattr__(
            self,
            "consumed_at",
            _require_aware(self.consumed_at, name="consumed_at"),
        )


class _ReleaseUnitOfWorkFactory(Protocol):
    def __call__(self) -> Any: ...


class _ActionProposalReaderPort(Protocol):
    async def reload_validated_in_uow(
        self,
        uow: object,
        proposal_id: UUID,
    ) -> StagedActionProposal: ...


class _ConsumedAuthenticationReaderPort(Protocol):
    async def require_consumed_context_in_uow(
        self,
        uow: object,
        grant_id: UUID,
        binding: object,
    ) -> AuthContext: ...


class PersistedReleaseActionReceiptVerifier:
    """Reopen a persisted owner-passkey authority chain for one release action."""

    def __init__(
        self,
        *,
        uow_factory: _ReleaseUnitOfWorkFactory,
        proposals: _ActionProposalReaderPort,
        authentication: _ConsumedAuthenticationReaderPort,
        parameter_verifier: ActionParameterBindingVerifier,
        receipt_validator: ActionReceiptValidator,
        parameter_commitment_root: bytes,
        parameter_commitment_key_id: str,
        action_policy_version: str,
        commitment_purposes: frozenset[str],
        action_name: str,
        draft_type: ReleaseActionDraftType,
        current_candidate: tuple[str, str] | None,
    ) -> None:
        if (
            not callable(uow_factory)
            or not callable(getattr(proposals, "reload_validated_in_uow", None))
            or not callable(getattr(authentication, "require_consumed_context_in_uow", None))
            or type(parameter_verifier) is not ActionParameterBindingVerifier
            or type(receipt_validator) is not ActionReceiptValidator
            or type(parameter_commitment_root) is not bytes
            or len(parameter_commitment_root) != 32
            or type(parameter_commitment_key_id) is not str
            or not parameter_commitment_key_id
            or type(action_policy_version) is not str
            or action_policy_version != ActionRegistry.default().version
            or type(commitment_purposes) is not frozenset
            or not commitment_purposes
            or any(type(purpose) is not str or not purpose for purpose in commitment_purposes)
            or type(action_name) is not str
            or _SUPPORTED_DRAFTS.get(action_name) is not draft_type
            or action_name not in commitment_purposes
            or (
                current_candidate is not None
                and (
                    type(current_candidate) is not tuple
                    or len(current_candidate) != 2
                    or type(current_candidate[0]) is not str
                    or type(current_candidate[1]) is not str
                    or not current_candidate[0]
                    or not current_candidate[1]
                )
            )
        ):
            raise TypeError("production release action receipt verifier dependencies required")
        self._uow_factory = uow_factory
        self._proposals = proposals
        self._authentication = authentication
        self._parameters = parameter_verifier
        self._receipts = receipt_validator
        self._parameter_commitment_root = parameter_commitment_root
        self._parameter_commitment_key_id = parameter_commitment_key_id
        self._action_policy_version = action_policy_version
        self._commitment_purposes = commitment_purposes
        self._action_name = action_name
        self._draft_type = draft_type
        self._current_candidate = current_candidate
        self._runner: asyncio.Runner | None = None
        self._closed = False

    def commitment(self, purpose: str, parameters: Mapping[str, Any]) -> Commitment:
        try:
            if type(purpose) is not str or purpose not in self._commitment_purposes:
                raise PermissionError("release_action_receipt_invalid")
            return commit_private(
                self._parameter_commitment_root,
                self._parameter_commitment_key_id,
                "action.parameters",
                rfc8785.dumps(dict(parameters)),
            )
        except PermissionError:
            raise PermissionError("release action receipt invalid") from None
        except (TypeError, ValueError):
            raise PermissionError("release action receipt invalid") from None

    def verify_owner(
        self,
        receipt_id: UUID,
        expected_binding: ActionBinding,
        approved_at: datetime,
    ) -> AuthContext:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            try:
                return self._require_runner().run(
                    self._verify(
                        receipt_id,
                        expected_binding=expected_binding,
                        approved_at=approved_at,
                    )
                )
            except PermissionError:
                raise PermissionError("release action receipt invalid") from None
            except (AttributeError, KeyError, RuntimeError, TypeError, ValueError):
                raise PermissionError("release action receipt invalid") from None
        raise PermissionError("release action receipt invalid")

    async def verify(
        self,
        receipt_id: UUID,
        expected_binding: ActionBinding,
        approved_at: datetime,
    ) -> AuthContext:
        try:
            return await asyncio.to_thread(
                self._run_verify_on_runner,
                receipt_id,
                expected_binding,
                approved_at,
            )
        except PermissionError:
            raise PermissionError("release action receipt invalid") from None
        except (AttributeError, KeyError, RuntimeError, TypeError, ValueError):
            raise PermissionError("release action receipt invalid") from None

    def _run_verify_on_runner(
        self,
        receipt_id: UUID,
        expected_binding: ActionBinding,
        approved_at: datetime,
    ) -> AuthContext:
        return self._require_runner().run(
            self._verify(
                receipt_id,
                expected_binding=expected_binding,
                approved_at=approved_at,
            )
        )

    async def aclose(self) -> None:
        if self._closed:
            return
        runner = self._runner
        if runner is not None:
            await asyncio.to_thread(self._close_runner, runner)
            return
        await self._close_dependencies()

    async def _close_dependencies(self) -> asyncio.Runner | None:
        if self._closed:
            return None
        self._closed = True
        closer = getattr(self._uow_factory, "aclose", None)
        if callable(closer):
            await closer()
        runner = self._runner
        self._runner = None
        return runner

    def close(self) -> None:
        if self._closed:
            return
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            runner = self._runner
            if runner is None:
                runner = asyncio.Runner()
            self._close_runner(runner)
            return
        raise RuntimeError("release action verifier close requires aclose inside an event loop")

    def _require_runner(self) -> asyncio.Runner:
        runner = self._runner
        if self._closed:
            raise PermissionError("release_action_receipt_invalid")
        if runner is None:
            runner = asyncio.Runner()
            self._runner = runner
        return runner

    def _close_runner(self, runner: asyncio.Runner) -> None:
        try:
            closed_runner = runner.run(self._close_dependencies())
        finally:
            if self._runner is runner:
                self._runner = None
        (closed_runner or runner).close()

    async def _verify(
        self,
        receipt_id: UUID,
        *,
        expected_binding: ActionBinding,
        approved_at: datetime,
    ) -> AuthContext:
        if self._closed:
            raise PermissionError("release_action_receipt_invalid")
        if type(receipt_id) is not UUID or type(expected_binding) is not ActionBinding:
            raise PermissionError("release_action_receipt_invalid")
        approved_at = _require_aware(approved_at, name="approved_at")
        async with self._uow_factory() as uow:
            proposal_id = await uow.run_sync(lambda tx: _proposal_id_for_receipt(tx, receipt_id))
            proposal = await self._proposals.reload_validated_in_uow(uow, proposal_id)
            draft = self._require_exact_draft(proposal, expected_binding=expected_binding)
            claim = await uow.action_execution_claims.get_by_proposal(proposal_id)
            receipt = await uow.action_receipts.get_by_proposal(proposal_id)
            exact_receipt = self._receipts.require_exact(
                receipt,
                proposal_id=proposal.proposal_id,
                household_id=expected_binding.household_id,
                action_name=expected_binding.action_name,
                resource_scope=proposal.validated.resource_scope,
                resource_id=expected_binding.resource_id,
                idempotency_key=expected_binding.idempotency_key,
            )
            self._require_execution_chain(
                proposal,
                claim,
                exact_receipt,
                receipt_id=receipt_id,
                approved_at=approved_at,
            )
            if claim is None:
                raise PermissionError("release_action_receipt_invalid")
            auth = await self._authentication.require_consumed_context_in_uow(
                uow,
                claim.grant_id,
                expected_binding,
            )
            await self._require_auth_chain(
                uow,
                auth,
                expected_binding=expected_binding,
                approved_at=approved_at,
                claim=claim,
            )
            self._parameters.require(
                expected_binding,
                action_name=expected_binding.action_name,
                resource_type=expected_binding.resource_type,
                resource_id=expected_binding.resource_id,
                actor_id=auth.subject_id,
                parameters=dict(external_service_action_parameters(draft)),
            )
            await uow.rollback()
            return auth

    def _require_exact_draft(
        self,
        proposal: object,
        *,
        expected_binding: ActionBinding,
    ) -> FamilyStageReviewActionDraft | ReleaseP1R0ActionDraft:
        if type(proposal) is not StagedActionProposal:
            raise PermissionError("release_action_receipt_invalid")
        checked_proposal = cast(Any, proposal)
        draft = checked_proposal.validated.draft
        binding = checked_proposal.validated.binding
        if (
            type(draft) is not self._draft_type
            or binding.action_name != self._action_name
            or expected_binding.action_name != self._action_name
            or draft.action_name != self._action_name
            or binding.resource_type != draft.resource_type
            or expected_binding.resource_type != draft.resource_type
            or binding.resource_id != draft.resource_id
            or expected_binding.resource_id != draft.resource_id
            or binding.policy_version != self._action_policy_version
            or expected_binding.policy_version != self._action_policy_version
            or draft.proposal_id != expected_binding.proposal_id
            or draft.idempotency_key != expected_binding.idempotency_key
            or draft.parameters_commitment != expected_binding.parameter_commitment
            or checked_proposal.validated.resource_scope
            != _resource_scope(expected_binding.resource_type, expected_binding.resource_id)
            or canonical(binding.model_dump(mode="json"))
            != canonical(expected_binding.model_dump(mode="json"))
            or (
                self._current_candidate is not None
                and (
                    draft.candidate_version != self._current_candidate[0]
                    or draft.candidate_commit != self._current_candidate[1]
                )
            )
        ):
            raise PermissionError("release_action_receipt_invalid")
        return draft

    @staticmethod
    def _require_execution_chain(
        proposal: StagedActionProposal,
        claim: ActionExecutionClaim | None,
        receipt: ActionReceipt,
        *,
        receipt_id: UUID,
        approved_at: datetime,
    ) -> None:
        if (
            type(claim) is not ActionExecutionClaim
            or proposal.status != "executed"
            or proposal.execution_receipt_id != receipt_id
            or receipt.receipt_id != receipt_id
            or receipt.outcome != "executed"
        ):
            raise PermissionError("release_action_receipt_invalid")
        checked_claim = cast(Any, claim)
        if (
            checked_claim.proposal_id != proposal.proposal_id
            or checked_claim.provider_name != _RELEASE_ACTION_PROVIDER
            or checked_claim.state != "succeeded"
            or checked_claim.receipt_id != receipt_id
            or receipt.reason_code != f"{proposal.validated.binding.action_name}.executed"
            or checked_claim.sent_at is None
            or checked_claim.finished_at is None
            or not proposal.created_at
            <= approved_at
            <= checked_claim.sent_at
            <= receipt.occurred_at
            <= checked_claim.finished_at
            or receipt.occurred_at > proposal.expires_at
            or checked_claim.finished_at > proposal.expires_at
        ):
            raise PermissionError("release_action_receipt_invalid")

    @staticmethod
    async def _require_auth_chain(
        uow: object,
        auth: AuthContext,
        *,
        expected_binding: ActionBinding,
        approved_at: datetime,
        claim: ActionExecutionClaim,
    ) -> None:
        if (
            type(auth) is not AuthContext
            or auth.grant_id != claim.grant_id
            or auth.assurance is not AssuranceLevel.PASSKEY_VERIFIED
            or auth.assurance_source != "passkey"
            or auth.subject_id is None
            or auth.subject_id != expected_binding.subject_id
            or auth.consumed_at != approved_at
            or canonical(auth.binding.model_dump(mode="json"))
            != canonical(expected_binding.model_dump(mode="json"))
        ):
            raise PermissionError("release_action_receipt_invalid")
        current = await cast(Any, uow).run_sync(
            lambda tx: _current_owner_matches(
                tx,
                expected_binding.household_id,
                auth.subject_id,
            )
        )
        if not current:
            raise PermissionError("release_action_receipt_invalid")


def _proposal_id_for_receipt(tx: Any, receipt_id: UUID) -> UUID:
    row = tx.exec_driver_sql(
        "SELECT proposal_id FROM action_receipts WHERE id=?",
        (str(receipt_id),),
    ).fetchone()
    mapping = getattr(row, "_mapping", None)
    if mapping is None:
        raise PermissionError("release_action_receipt_invalid")
    value = mapping.get("proposal_id")
    if type(value) is not str or len(value) != 36:
        raise PermissionError("release_action_receipt_invalid")
    try:
        proposal_id = UUID(value)
    except ValueError:
        raise PermissionError("release_action_receipt_invalid") from None
    if str(proposal_id) != value:
        raise PermissionError("release_action_receipt_invalid")
    return proposal_id


def _current_owner_matches(tx: Any, household_id: UUID, subject_id: UUID) -> bool:
    row = tx.exec_driver_sql(
        "SELECT s.id FROM subjects AS s "
        "JOIN current_owner_authority AS owner "
        "ON owner.household_id=s.household_id AND owner.subject_id=s.id "
        "WHERE s.household_id=? AND s.id=? AND s.profile_class='owner' "
        "AND s.active=1 AND s.revoked_at IS NULL",
        (str(household_id), str(subject_id)),
    ).fetchone()
    mapping = getattr(row, "_mapping", None)
    return mapping is not None and mapping.get("id") == str(subject_id)


def _require_aware(value: datetime, *, name: str) -> datetime:
    if type(value) is not datetime or value.tzinfo is None:
        raise ValueError(f"{name} must be timezone-aware")
    return value.astimezone(UTC)


def _resource_scope(resource_type: str, resource_id: UUID | None) -> str:
    return f"{resource_type}:{'singleton' if resource_id is None else resource_id}"


__all__ = ["PersistedReleaseActionReceiptVerifier", "ReleaseActionExecution"]
