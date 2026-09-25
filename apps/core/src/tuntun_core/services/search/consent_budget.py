from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol
from uuid import UUID, uuid4

from tuntun_contracts.budget import (
    BudgetReservation,
    BudgetReservationRequest,
    TransportProof,
    WebSearchUsageUnits,
)
from tuntun_core.services.budget.guard import _PreparedReservation, _ReservationStatusWriter
from tuntun_core.services.search.status_writes import SearchStatusMutationPermit, _WorkerFacet

if TYPE_CHECKING:
    from tuntun_core.services.search.operation_handoff import _OperationHandoff, _Record


class BudgetReservePort(Protocol):
    def _prepare_reservation(
        self, request: BudgetReservationRequest, *, reservation_id: UUID
    ) -> _PreparedReservation: ...

    def _prepared_reservation_input(self, prepared: _PreparedReservation) -> bytes: ...

    def _prepared_reservation_from_input(self, payload: bytes) -> _PreparedReservation: ...

    async def _reserve_search(
        self,
        prepared: _PreparedReservation,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        ownership: SearchStatusMutationPermit,
        status: _WorkerFacet,
        status_repository: _ReservationStatusWriter,
    ) -> BudgetReservation: ...

    async def _read_committed_search_reservation(
        self,
        prepared: _PreparedReservation,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        ownership: SearchStatusMutationPermit,
        status_repository: _ReservationStatusWriter,
    ) -> BudgetReservation: ...

    async def release_unsent(
        self,
        reservation_id: UUID,
        attempt_id: UUID,
        proof: TransportProof,
    ) -> None: ...


class SearchBudgetContext(Protocol):
    household_id: UUID
    turn_id: UUID
    request_id: UUID
    attempt_id: UUID
    month_key: str


class SearchBudgetService:
    def __init__(
        self,
        budget: BudgetReservePort,
        *,
        status: _WorkerFacet,
        status_repository: _ReservationStatusWriter,
    ) -> None:
        self._budget = budget
        self._status = status
        self._repository = status_repository

    async def reserve_one_call(
        self,
        *,
        context: SearchBudgetContext,
        input_token_ceiling: int,
        output_token_ceiling: int,
        handoff: _OperationHandoff,
        record: _Record,
    ) -> BudgetReservation:
        usage = WebSearchUsageUnits(
            category="web_search",
            input_tokens=input_token_ceiling,
            output_tokens=output_token_ceiling,
            web_search_calls=1,
        )
        request = BudgetReservationRequest(
            household_id=context.household_id,
            turn_id=context.turn_id,
            request_id=context.request_id,
            attempt_id=context.attempt_id,
            provider="openai",
            model="gpt-5.6-sol",
            category="web_search",
            usage_ceiling=usage,
            month_key=context.month_key,
        )
        prepared = self._budget._prepare_reservation(request, reservation_id=uuid4())
        permit = handoff.status_reservation(
            record,
            reservation_id=prepared.reservation_id,
            prepared_input=self._budget._prepared_reservation_input(prepared),
        )
        return await self._budget._reserve_search(
            prepared,
            handoff=handoff,
            record=record,
            ownership=permit,
            status=self._status,
            status_repository=self._repository,
        )

    async def _resume_reservation(
        self, *, handoff: _OperationHandoff, record: _Record
    ) -> BudgetReservation:
        permit, outcome = handoff._status_reservation_attempt(record)
        assert permit._reservation_input is not None
        prepared = self._budget._prepared_reservation_from_input(permit._reservation_input)
        if outcome == "committed":
            return await self._budget._read_committed_search_reservation(
                prepared,
                handoff=handoff,
                record=record,
                ownership=permit,
                status_repository=self._repository,
            )
        handoff.status_retry(record, permit)
        return await self._budget._reserve_search(
            prepared,
            handoff=handoff,
            record=record,
            ownership=permit,
            status=self._status,
            status_repository=self._repository,
        )

    async def release_unsent_one_call(
        self,
        reservation_id: UUID,
        attempt_id: UUID,
        *,
        now: datetime,
    ) -> None:
        await self._budget.release_unsent(
            reservation_id,
            attempt_id,
            TransportProof(
                reservation_id=reservation_id,
                attempt_id=attempt_id,
                disposition="never_sent",
                evidence_code="search_route_persistence_failed_before_adapter_io",
                observed_at=now,
            ),
        )
