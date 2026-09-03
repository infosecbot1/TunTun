from __future__ import annotations

from typing import Protocol

from pydantic import ValidationError
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    TimerCreateActionDraft,
    TimerTargetActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.policy import AuthContext
from tuntun_core.domain.timer import TimerCancel, TimerCreate, TimerView
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol


class TimerActionServicePort(Protocol):
    async def create_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        request: TimerCreate,
        auth: AuthContext,
    ) -> TimerView: ...

    async def cancel_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        request: TimerCancel,
        auth: AuthContext,
    ) -> TimerView: ...


class ActionReceiptFactoryPort(Protocol):
    def executed(
        self,
        proposal: ValidatedActionProposal,
        *,
        provider_name: str,
    ) -> ActionReceipt: ...


class TimerCommandMapperPort(Protocol):
    def timer(
        self,
        draft: TimerCreateActionDraft | TimerTargetActionDraft,
        binding: ActionBinding,
    ) -> TimerCreate | TimerCancel: ...


class TimerActionCommandMapper:
    """Reconstruct complete internal timer commands without performing any I/O."""

    def timer(
        self,
        draft: TimerCreateActionDraft | TimerTargetActionDraft,
        binding: ActionBinding,
    ) -> TimerCreate | TimerCancel:
        if type(draft) is TimerCreateActionDraft and draft.action_name == "timer.create":
            assert draft.resource_id is not None
            return TimerCreate(
                timer_id=draft.resource_id,
                household_id=binding.household_id,
                session_id=binding.session_id,
                subject_id=binding.subject_id,
                duration_seconds=draft.duration_seconds,
                label=draft.label,
                idempotency_key=binding.idempotency_key,
            )
        if type(draft) is TimerTargetActionDraft and draft.action_name == "timer.cancel":
            return TimerCancel(
                timer_id=draft.timer_id,
                household_id=binding.household_id,
                session_id=binding.session_id,
                subject_id=binding.subject_id,
                idempotency_key=binding.idempotency_key,
            )
        raise PermissionError("action_provider_operation_mismatch")


class TimerLocalActionProvider:
    provider_name = "timer"
    action_names = frozenset({"timer.create", "timer.cancel"})

    def __init__(
        self,
        timers: TimerActionServicePort,
        command_mapper: TimerCommandMapperPort,
        receipts: ActionReceiptFactoryPort,
    ) -> None:
        self._timers = timers
        self._commands = command_mapper
        self._receipts = receipts

    async def execute_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> ActionReceipt:
        closed = self._require_closed_operation(proposal)
        draft = closed.draft
        if type(draft) is TimerCreateActionDraft:
            command = self._commands.timer(draft, closed.binding)
            if type(command) is not TimerCreate:
                raise PermissionError("action_provider_operation_mismatch")
            await self._timers.create_in_uow(uow, command, auth)
        elif type(draft) is TimerTargetActionDraft:
            command = self._commands.timer(draft, closed.binding)
            if type(command) is not TimerCancel:
                raise PermissionError("action_provider_operation_mismatch")
            await self._timers.cancel_in_uow(uow, command, auth)
        else:
            raise PermissionError("action_provider_operation_mismatch")
        return self._receipts.executed(closed, provider_name=self.provider_name)

    @staticmethod
    def _require_closed_operation(
        proposal: ValidatedActionProposal,
    ) -> ValidatedActionProposal:
        if type(proposal) is not ValidatedActionProposal:
            raise PermissionError("action_provider_operation_mismatch")
        draft = proposal.draft
        valid_operation = (
            type(draft) is TimerCreateActionDraft and draft.action_name == "timer.create"
        ) or (type(draft) is TimerTargetActionDraft and draft.action_name == "timer.cancel")
        if not valid_operation:
            raise PermissionError("action_provider_operation_mismatch")
        try:
            closed = ValidatedActionProposal.model_validate(
                proposal.model_dump(mode="python"),
                strict=True,
            )
        except (TypeError, ValueError, ValidationError) as exc:
            raise PermissionError("action_provider_operation_mismatch") from exc
        if closed.resource_scope != f"timer:{closed.draft.resource_id}":
            raise PermissionError("action_provider_operation_mismatch")
        return closed


__all__ = ["TimerActionCommandMapper", "TimerLocalActionProvider"]
