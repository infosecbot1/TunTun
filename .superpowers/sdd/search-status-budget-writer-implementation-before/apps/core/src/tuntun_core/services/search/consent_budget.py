from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from tuntun_contracts.budget import BudgetReservationRequest, TransportProof, WebSearchUsageUnits


class BudgetReservePort(Protocol):
    async def reserve(self, request: BudgetReservationRequest) -> object: ...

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
    def __init__(self, budget: BudgetReservePort) -> None:
        self._budget = budget

    async def reserve_one_call(
        self,
        *,
        context: SearchBudgetContext,
        input_token_ceiling: int,
        output_token_ceiling: int,
    ) -> object:
        usage = WebSearchUsageUnits(
            category="web_search",
            input_tokens=input_token_ceiling,
            output_tokens=output_token_ceiling,
            web_search_calls=1,
        )
        return await self._budget.reserve(
            BudgetReservationRequest(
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
