from __future__ import annotations

import asyncio
import math
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any, TypeVar, cast
from uuid import UUID

from tuntun_contracts.base import ContractParseError, parse_contract_json
from tuntun_contracts.budget import BudgetSettlementRequest
from tuntun_core.services.budget.evidence import BudgetEvidenceQuarantined
from tuntun_core.services.budget.guard import BudgetTurnBindingV1
from tuntun_core.services.storage_time import utc_storage

if TYPE_CHECKING:
    from tuntun_core.services.privacy.reconciliation_boundary import (
        ClosedGlobalQuiescenceProof,
    )

_T = TypeVar("_T")


class ReconciliationEvidenceQuarantined(Exception):
    def __init__(self, request: BudgetSettlementRequest, reason_code: str) -> None:
        super().__init__(reason_code)
        self.request = request
        self.reason_code = reason_code


@dataclass(frozen=True, slots=True)
class BudgetAllOpenCompletion:
    quiescence: ClosedGlobalQuiescenceProof
    selected: int
    released: int
    settled: int
    remaining_open: int


class ExpiredBudgetReconciler:
    def __init__(
        self,
        uow_factory: Any,
        clock: Any,
        guard: Any,
        batch_size: int = 1000,
        interval_seconds: float = 60.0,
    ) -> None:
        if (
            isinstance(interval_seconds, bool)
            or not isinstance(interval_seconds, (int, float))
            or not 0.001 <= interval_seconds <= 60.0
        ):
            raise ValueError("budget_reconciliation_interval_invalid")
        self._uow_factory = uow_factory
        self._clock = clock
        self._guard = guard
        self._batch_size = batch_size
        self._interval_seconds = float(interval_seconds)

    def _reconcile_rows_locked(
        self,
        db: Any,
        rows: Any,
        now: datetime,
    ) -> tuple[int, int]:
        released = 0
        settled = 0
        for reservation_id, attempt_id, state, outcome, ordering, phase in rows:
            calls = db.exec_driver_sql(
                "SELECT gateway_ordering_version,transport_phase,outcome,"
                "provider_usage_json,provider_usage_receipt_key_id,"
                "provider_usage_receipt_hmac_b64 "
                "FROM provider_calls WHERE budget_reservation_id=? AND attempt_id=?",
                (reservation_id, attempt_id),
            ).fetchall()
            invalid_shape = (
                outcome not in {"allow", "allow_soft_warning"} or ordering != 1 or len(calls) > 1
            )
            if invalid_shape:
                raise PermissionError("budget_transport_proof_quarantined")
            proven_unsent = state == "reserved" and (
                (phase == "not_claimed" and calls == [])
                or (
                    phase == "claim_begun"
                    and len(calls) == 1
                    and tuple(calls[0][:3]) == (1, "claim_begun", "started")
                    and all(value is None for value in calls[0][3:])
                )
            )
            reservation_uuid = UUID(reservation_id)
            attempt_uuid = UUID(attempt_id)
            if proven_unsent:
                self._guard._release_unsent_locked(
                    db,
                    reservation_uuid,
                    attempt_uuid,
                    now,
                )
                released += 1
            else:
                request = BudgetSettlementRequest(
                    reservation_id=reservation_uuid,
                    attempt_id=attempt_uuid,
                )
                try:
                    self._guard.settle_in_transaction(db, request, now)
                except BudgetEvidenceQuarantined as error:
                    raise ReconciliationEvidenceQuarantined(
                        request,
                        error.reason_code,
                    ) from error
                except OverflowError as error:
                    raise ReconciliationEvidenceQuarantined(
                        request,
                        "budget_total_invalid_unknown_overage",
                    ) from error
                settled += 1
        return released, settled

    async def _reconcile_batch(self, *, restart_cutoff: datetime | None = None) -> int:
        now = self._clock.now()
        boundary_column = "expires_at" if restart_cutoff is None else "created_at"
        boundary = now if restart_cutoff is None else restart_cutoff
        try:
            async with self._uow_factory() as uow:

                def reconcile_locked(db: Any) -> int:
                    rows = db.exec_driver_sql(
                        "SELECT id,attempt_id,state,outcome,"
                        "gateway_ordering_version,transport_phase "
                        "FROM budget_reservations WHERE state IN ('reserved','sent') "
                        f"AND {boundary_column}<=? ORDER BY {boundary_column},id LIMIT ?",
                        (utc_storage(boundary), self._batch_size),
                    ).fetchall()
                    released, settled = self._reconcile_rows_locked(db, rows, now)
                    return released + settled

                changed = await uow.run_sync(reconcile_locked)
                await uow.commit()
                return cast(int, changed)
        except ReconciliationEvidenceQuarantined as error:
            await self._guard.freeze_evidence_quarantine(
                error.request,
                now,
                error.reason_code,
            )
            raise RuntimeError(error.reason_code) from error

    async def reconcile_batch(self) -> int:
        return await self._reconcile_batch()

    async def reconcile_restart_batch(self, cutoff: datetime) -> int:
        return await self._reconcile_batch(restart_cutoff=cutoff)

    @staticmethod
    def _canonical_uuid(value: object) -> UUID:
        if type(value) is not str:
            raise ValueError("uuid text must be exact str")
        parsed = UUID(value)
        if str(parsed) != value:
            raise ValueError("uuid text must be canonical")
        return parsed

    def _validated_all_open_rows_locked(
        self,
        db: Any,
        rows: Any,
    ) -> tuple[tuple[object, ...], ...]:
        validated: list[tuple[object, ...]] = []
        for row in rows:
            reservation_id, request_id, attempt_id, state, outcome, ordering, phase = row
            try:
                reservation_uuid = self._canonical_uuid(reservation_id)
                attempt_uuid = self._canonical_uuid(attempt_id)
            except (TypeError, ValueError):
                raise PermissionError("budget_reservation_identity_corrupt") from None
            request = BudgetSettlementRequest(
                reservation_id=reservation_uuid,
                attempt_id=attempt_uuid,
            )
            try:
                request_uuid = self._canonical_uuid(request_id)
                mapping = db.exec_driver_sql(
                    "SELECT value_json FROM runtime_settings WHERE key=?",
                    (f"budget.turn.{reservation_id}",),
                ).fetchone()
                if mapping is None or type(mapping[0]) is not str:
                    raise ValueError("budget turn binding missing")
                binding = parse_contract_json(
                    BudgetTurnBindingV1,
                    mapping[0].encode("utf-8", errors="strict"),
                    max_bytes=1_024,
                    require_canonical=True,
                )
                if binding.request_id != request_uuid or binding.attempt_id != attempt_uuid:
                    raise ValueError("budget turn binding mismatch")
            except (ContractParseError, TypeError, UnicodeError, ValueError) as error:
                raise ReconciliationEvidenceQuarantined(
                    request,
                    "reservation_turn_binding_corrupt",
                ) from error
            validated.append((reservation_id, attempt_id, state, outcome, ordering, phase))
        return tuple(validated)

    async def _checked_all_open_transaction(
        self,
        *,
        quiescence: ClosedGlobalQuiescenceProof,
        operation: Callable[[Any], _T],
    ) -> _T:
        async with self._uow_factory() as uow:
            quiescence.require_current(reconciler=self)
            result = cast(_T, await uow.run_sync(operation))
            quiescence.require_current(reconciler=self)
            await uow.commit()
            quiescence.require_current(reconciler=self)
        quiescence.require_current(reconciler=self)
        return result

    async def reconcile_all_open(
        self,
        *,
        quiescence: ClosedGlobalQuiescenceProof,
        deadline: float,
    ) -> BudgetAllOpenCompletion:
        from tuntun_core.services.privacy.reconciliation_boundary import (
            ClosedGlobalQuiescenceProof,
        )

        if type(quiescence) is not ClosedGlobalQuiescenceProof:
            raise TypeError("privacy_global_proof_invalid")
        if (
            type(deadline) not in (int, float)
            or not math.isfinite(deadline)
            or deadline != quiescence.scope.deadline
        ):
            raise ValueError("privacy_effect_deadline_invalid")
        if type(self._batch_size) is not int or not 1 <= self._batch_size <= 1_000:
            raise ValueError("budget_reconciliation_batch_size_invalid")
        quiescence.require_current(reconciler=self)
        now = self._clock.now()
        selected = 0
        released = 0
        settled = 0

        async with asyncio.timeout_at(deadline):

            def snapshot_locked(db: Any) -> tuple[int, object]:
                quiescence.require_native_current()
                count, high_water = db.exec_driver_sql(
                    "SELECT COUNT(*),MAX(id) FROM budget_reservations "
                    "WHERE state IN ('reserved','sent')"
                ).one()
                quiescence.require_native_current()
                return count, high_water

            count, high_water = await self._checked_all_open_transaction(
                quiescence=quiescence,
                operation=snapshot_locked,
            )
            quiescence.require_current(reconciler=self)
            if type(count) is not int or count < 0:
                raise RuntimeError("privacy_budget_open_snapshot_invalid")
            if count == 0:
                if high_water is not None:
                    raise RuntimeError("privacy_budget_open_snapshot_invalid")
                snapshot_high_water = None
            elif type(high_water) is not str:
                raise RuntimeError("privacy_budget_open_snapshot_invalid")
            else:
                snapshot_high_water = high_water

            cursor = ""
            page_limit = (count + self._batch_size - 1) // self._batch_size + 1
            page_calls = 0
            try:
                while snapshot_high_water is not None and cursor < snapshot_high_water:
                    page_calls += 1
                    if page_calls > page_limit:
                        raise RuntimeError("privacy_budget_page_limit_exceeded")

                    def page_locked(
                        db: Any,
                        *,
                        page_cursor: str = cursor,
                        page_high_water: str = cast(str, snapshot_high_water),
                    ) -> tuple[int, int, int, str | None]:
                        quiescence.require_native_current()
                        rows = db.exec_driver_sql(
                            "SELECT id,request_id,attempt_id,state,outcome,"
                            "gateway_ordering_version,transport_phase "
                            "FROM budget_reservations WHERE state IN ('reserved','sent') "
                            "AND id>? AND id<=? ORDER BY id LIMIT ?",
                            (page_cursor, page_high_water, self._batch_size),
                        ).fetchall()
                        validated = self._validated_all_open_rows_locked(db, rows)
                        page_released, page_settled = self._reconcile_rows_locked(
                            db,
                            validated,
                            now,
                        )
                        quiescence.require_native_current()
                        last_id = None if not rows else rows[-1][0]
                        return len(rows), page_released, page_settled, last_id

                    (
                        page_selected,
                        page_released,
                        page_settled,
                        next_cursor,
                    ) = await self._checked_all_open_transaction(
                        quiescence=quiescence,
                        operation=page_locked,
                    )
                    quiescence.require_current(reconciler=self)
                    if page_selected == 0:
                        break
                    if (
                        type(next_cursor) is not str
                        or next_cursor <= cursor
                        or next_cursor > snapshot_high_water
                    ):
                        raise RuntimeError("privacy_budget_page_nonprogress")
                    selected += page_selected
                    if selected > count:
                        raise RuntimeError("privacy_budget_selected_above_snapshot")
                    released += page_released
                    settled += page_settled
                    cursor = next_cursor
            except ReconciliationEvidenceQuarantined as error:
                await self._guard.freeze_evidence_quarantine(
                    error.request,
                    now,
                    error.reason_code,
                )
                quiescence.require_current(reconciler=self)
                raise RuntimeError(error.reason_code) from error

            def final_absence_locked(db: Any) -> int:
                quiescence.require_native_current()
                remaining = db.exec_driver_sql(
                    "SELECT COUNT(*) FROM budget_reservations WHERE state IN ('reserved','sent')"
                ).scalar_one()
                if remaining != 0:
                    raise RuntimeError("privacy_budget_open_reservations_remain")
                quiescence.require_native_current()
                return cast(int, remaining)

            remaining = await self._checked_all_open_transaction(
                quiescence=quiescence,
                operation=final_absence_locked,
            )
            quiescence.require_current(reconciler=self)
            completion = BudgetAllOpenCompletion(
                quiescence=quiescence,
                selected=selected,
                released=released,
                settled=settled,
                remaining_open=remaining,
            )
        return completion

    async def drain_before_ready(self) -> None:
        while await self.reconcile_batch() == self._batch_size:
            pass

    async def drain_restart_open_attempts(self, cutoff: datetime) -> None:
        while await self.reconcile_restart_batch(cutoff) == self._batch_size:
            pass

    async def run_periodically(self, stop: Any) -> None:
        while not stop.is_set():
            await self.reconcile_batch()
            with suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=self._interval_seconds)
