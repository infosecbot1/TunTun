from __future__ import annotations

import asyncio
import hmac
from collections.abc import Awaitable, Callable, Coroutine
from datetime import UTC, datetime
from typing import Any, Protocol, TypeVar, cast
from uuid import UUID

import httpx
from openai import OpenAIError
from tuntun_contracts.base import ContractParseError, parse_contract_json
from tuntun_contracts.budget import (
    BudgetAccountingContext,
    BudgetSettlementRequest,
    TransportProof,
    WebSearchUsageUnits,
)
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.search import SanitizedSearchRequest, SearchRouteAuthorization
from tuntun_core.services.budget.evidence import parse_usage_units_json
from tuntun_core.services.budget.guard import BudgetTurnBindingV1
from tuntun_core.services.providers.attempts import TransientProviderError
from tuntun_core.services.providers.gateway import GatewayResult, ProviderUsageObservation
from tuntun_core.services.resilience import CircuitBreaker
from tuntun_core.services.search.route_authorization import (
    SqlSearchRouteAuthorizations,
    derive_search_route_adapter_mode,
)
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_SEARCH_MODEL = "gpt-5.6-sol"
_MAX_SEARCH_WIRE_BYTES = 16_384
ResultT = TypeVar("ResultT")


class SearchDispatchPrerequisitesPort(Protocol):
    async def require_current_for_dispatch_in_uow(
        self,
        uow: Any,
        route: SearchRouteAuthorization,
        now: datetime,
    ) -> None: ...


class SearchBudgetLifecyclePort(Protocol):
    async def release_unsent(
        self,
        reservation_id: UUID,
        attempt_id: UUID,
        proof: TransportProof,
    ) -> None: ...

    async def settle(self, request: BudgetSettlementRequest) -> object: ...


class SearchPreclaimedGatewayPort(Protocol):
    async def send_preclaimed(
        self,
        route: SearchRouteAuthorization,
        call_id: UUID,
        accounting: BudgetAccountingContext,
        invoke: Callable[[], Awaitable[Any]],
        observe: Callable[[Any], Awaitable[ProviderUsageObservation]],
    ) -> GatewayResult[Any]: ...


def _trusted_now(value: object) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise TypeError("search dispatch clock must be timezone-aware")
    return value.astimezone(UTC)


def _require_exact_request_binding(
    request: SanitizedSearchRequest,
    route: SearchRouteAuthorization,
    now: datetime,
    *,
    enforce_time: bool = True,
) -> None:
    claim = request.route_consumption
    if (
        type(route) is not SearchRouteAuthorization
        or route.purpose != "web_search"
        or route.provider != "openai"
        or route.model != _SEARCH_MODEL
        or request.route_authorization_id != route.route_authorization_id
        or request.turn_id != route.turn_id
        or request.pass_number != route.pass_number
        or request.mode != derive_search_route_adapter_mode(route)
        or request.experimental_parent_capability_id != route.experimental_parent_capability_id
        or request.result_cap > route.source_cap
        or claim.route_authorization_id != route.route_authorization_id
        or claim.request_id != route.request_id
        or claim.attempt_id != route.attempt_id
        or claim.budget_reservation_id != route.budget_reservation_id
        or claim.mode != request.mode
        or claim.pass_number != route.pass_number
        or claim.experimental_parent_capability_id != route.experimental_parent_capability_id
        or claim.expires_at != route.expires_at
        or (
            enforce_time
            and (
                now < route.issued_at.astimezone(UTC)
                or now < claim.consumed_at.astimezone(UTC)
                or now >= route.expires_at.astimezone(UTC)
                or now >= claim.expires_at.astimezone(UTC)
            )
        )
    ):
        raise PermissionError("search_dispatch_request_route_binding_mismatch")


def _parse_turn_binding(raw: object) -> BudgetTurnBindingV1:
    if type(raw) is not str:
        raise PermissionError("search_dispatch_budget_turn_binding_mismatch")
    try:
        return parse_contract_json(
            BudgetTurnBindingV1,
            raw.encode("utf-8"),
            max_bytes=4_096,
            require_canonical=True,
        )
    except (ContractParseError, UnicodeError, ValueError):
        raise PermissionError("search_dispatch_budget_turn_binding_mismatch") from None


class SearchProviderExecutionAuthority:
    """Owns the final, durable authorization boundary immediately before search I/O."""

    def __init__(
        self,
        *,
        uow_factory: Callable[[], Any],
        routes: SqlSearchRouteAuthorizations,
        prerequisites: SearchDispatchPrerequisitesPort,
        budget: SearchBudgetLifecyclePort,
        gateway: SearchPreclaimedGatewayPort,
        budget_evidence: Any,
        clock: Any,
        commitment_root: bytes,
        provider_circuit_breaker: CircuitBreaker,
    ) -> None:
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("search dispatch commitment root must be 32 bytes")
        if type(routes) is not SqlSearchRouteAuthorizations:
            raise TypeError("exact search route repository required")
        if type(provider_circuit_breaker) is not CircuitBreaker:
            raise TypeError("search dispatch provider circuit breaker required")
        if not callable(getattr(prerequisites, "require_current_for_dispatch_in_uow", None)):
            raise TypeError("search dispatch prerequisites required")
        for dependency, operation in (
            (budget, "release_unsent"),
            (budget, "settle"),
            (gateway, "send_preclaimed"),
            (budget_evidence, "require_pricing_snapshot"),
        ):
            if not callable(getattr(dependency, operation, None)):
                raise TypeError(f"search execution dependency missing {operation}")
        if not callable(getattr(clock, "now", None)):
            raise TypeError("search execution clock required")
        self._uow_factory = uow_factory
        self._routes = routes
        self._prerequisites = prerequisites
        self._budget = budget
        self._gateway = gateway
        self._budget_evidence = budget_evidence
        self._clock = clock
        self._root = commitment_root
        self._provider_circuit_breaker = provider_circuit_breaker

    @staticmethod
    def _require_consumption_and_call_scope(
        db: UnitOfWorkProtocol,
        request: SanitizedSearchRequest,
        route: SearchRouteAuthorization,
        *,
        expected_phase: str,
    ) -> None:
        claim = request.route_consumption
        consumed = db.exec_driver_sql(
            "SELECT state,expires_at FROM idempotency_receipts "
            "WHERE id=? AND operation='search.route.consume' AND scope=? AND idempotency_key=?",
            (
                str(claim.consumption_receipt_id),
                str(route.route_authorization_id),
                str(route.attempt_id),
            ),
        ).fetchone()
        if consumed is None or consumed[0] != "consumed":
            raise PermissionError("search_dispatch_consumption_receipt_mismatch")
        try:
            consumed_expires = parse_utc_storage(consumed[1])
        except (TypeError, ValueError):
            raise PermissionError("search_dispatch_consumption_receipt_mismatch") from None
        if consumed_expires != route.expires_at.astimezone(UTC):
            raise PermissionError("search_dispatch_consumption_receipt_mismatch")

        call = db.exec_driver_sql(
            "SELECT request_id,attempt_id,authorization_id,budget_reservation_id,purpose,"
            "provider,model,redaction_receipt_id,request_hmac_key_id,request_hmac_b64,"
            "category,outcome,gateway_ordering_version,transport_phase,finished_at,"
            "provider_usage_json,provider_usage_receipt_key_id,"
            "provider_usage_receipt_hmac_b64 FROM provider_calls WHERE id=?",
            (str(claim.provider_call_id),),
        ).fetchone()
        expected = (
            str(route.request_id),
            str(route.attempt_id),
            str(route.route_authorization_id),
            str(route.budget_reservation_id),
            "web_search",
            "openai",
            _SEARCH_MODEL,
            None,
            route.request_commitment.key_id,
            route.request_commitment.value_b64,
            "web_search",
            "started",
            1,
            expected_phase,
            None,
            None,
            None,
            None,
        )
        if call is None or tuple(call) != expected:
            raise PermissionError("search_dispatch_provider_call_binding_mismatch")

    def _require_budget_and_accounting(
        self,
        db: UnitOfWorkProtocol,
        route: SearchRouteAuthorization,
        now: datetime,
        *,
        expected_phase: str,
    ) -> BudgetAccountingContext:
        reservation = (
            db.exec_driver_sql(
                "SELECT * FROM budget_reservations WHERE id=?",
                (str(route.budget_reservation_id),),
            )
            .mappings()
            .one_or_none()
        )
        if reservation is None:
            raise PermissionError("search_dispatch_budget_binding_mismatch")
        try:
            expires_at = parse_utc_storage(reservation["expires_at"])
            usage = parse_usage_units_json(reservation["usage_ceiling_json"])
        except (KeyError, TypeError, ValueError, PermissionError):
            raise PermissionError("search_dispatch_budget_binding_mismatch") from None
        if (
            reservation["request_id"] != str(route.request_id)
            or reservation["attempt_id"] != str(route.attempt_id)
            or reservation["provider"] != "openai"
            or reservation["model"] != _SEARCH_MODEL
            or reservation["category"] != "web_search"
            or reservation["pricing_version"] != route.pricing_version
            or reservation["outcome"] not in {"allow", "allow_soft_warning"}
            or reservation["state"] != "reserved"
            or reservation["gateway_ordering_version"] != 1
            or reservation["transport_phase"] != expected_phase
            or reservation["charged_micros_sgd"] is not None
            or reservation["settled_at"] is not None
            or reservation["reconciled_at"] is not None
            or expires_at <= now
            or not isinstance(usage, WebSearchUsageUnits)
            or usage.web_search_calls != 1
        ):
            raise PermissionError("search_dispatch_budget_binding_mismatch")
        turn_row = db.exec_driver_sql(
            "SELECT value_json FROM runtime_settings WHERE key=?",
            (f"budget.turn.{route.budget_reservation_id}",),
        ).fetchone()
        if turn_row is None:
            raise PermissionError("search_dispatch_budget_turn_binding_mismatch")
        turn = _parse_turn_binding(turn_row[0])
        if (
            turn.household_id != route.household_id
            or turn.turn_id != route.turn_id
            or turn.request_id != route.request_id
            or turn.attempt_id != route.attempt_id
        ):
            raise PermissionError("search_dispatch_budget_turn_binding_mismatch")
        frozen = db.exec_driver_sql(
            "SELECT 1 FROM runtime_settings WHERE key=?",
            (f"budget.cloud_egress_freeze.{reservation['month_key']}",),
        ).fetchone()
        if frozen is not None:
            raise PermissionError("budget_cloud_egress_frozen")
        quote = self._budget_evidence.require_pricing_snapshot(reservation)
        return BudgetAccountingContext(
            category="web_search",
            usage_ceiling=usage,
            primary_accounting_basis=quote.primary_accounting_basis,
            missing_evidence_policy=quote.missing_evidence_policy,
        )

    async def _require_bound_route(
        self,
        request: SanitizedSearchRequest,
        now: datetime,
    ) -> SearchRouteAuthorization:
        async with self._uow_factory() as uow:
            route = await self._routes.require_issued_in_uow(
                uow,
                request.route_authorization_id,
            )
            _require_exact_request_binding(request, route, now, enforce_time=False)
            await uow.run_sync(
                lambda db: self._require_consumption_and_call_scope(
                    db,
                    request,
                    route,
                    expected_phase="claim_begun",
                )
            )
            await uow.rollback()
        return route

    async def _mark_sent(
        self,
        request: SanitizedSearchRequest,
        route: SearchRouteAuthorization,
        request_body: bytes,
    ) -> BudgetAccountingContext:
        now = _trusted_now(self._clock.now())
        expected_commitment = commit_private(
            self._root,
            route.request_commitment.key_id,
            "provider.request.web_search",
            request_body,
        )
        if (
            expected_commitment.algorithm != route.request_commitment.algorithm
            or expected_commitment.key_id != route.request_commitment.key_id
            or not hmac.compare_digest(
                expected_commitment.value_b64,
                route.request_commitment.value_b64,
            )
        ):
            raise PermissionError("search_wire_commitment_mismatch")

        async with self._uow_factory() as uow:
            persisted = await self._routes.require_issued_in_uow(
                uow,
                route.route_authorization_id,
            )
            if persisted != route:
                raise PermissionError("search_dispatch_route_changed")
            _require_exact_request_binding(request, persisted, now)
            await self._prerequisites.require_current_for_dispatch_in_uow(
                uow,
                persisted,
                now,
            )

            def mark(db: UnitOfWorkProtocol) -> BudgetAccountingContext:
                self._require_consumption_and_call_scope(
                    db,
                    request,
                    persisted,
                    expected_phase="claim_begun",
                )
                accounting = self._require_budget_and_accounting(
                    db,
                    persisted,
                    now,
                    expected_phase="claim_begun",
                )
                reservation = db.exec_driver_sql(
                    "UPDATE budget_reservations SET state='sent',transport_phase='marked_sent' "
                    "WHERE id=? AND request_id=? AND attempt_id=? AND provider='openai' "
                    "AND model=? AND category='web_search' AND pricing_version=? "
                    "AND outcome IN ('allow','allow_soft_warning') AND state='reserved' "
                    "AND gateway_ordering_version=1 AND transport_phase='claim_begun' "
                    "AND expires_at>?",
                    (
                        str(persisted.budget_reservation_id),
                        str(persisted.request_id),
                        str(persisted.attempt_id),
                        _SEARCH_MODEL,
                        persisted.pricing_version,
                        utc_storage(now),
                    ),
                )
                if reservation.rowcount != 1:
                    raise PermissionError("search_dispatch_budget_mark_race")
                call = db.exec_driver_sql(
                    "UPDATE provider_calls SET transport_phase='marked_sent' "
                    "WHERE id=? AND request_id=? AND attempt_id=? AND authorization_id=? "
                    "AND budget_reservation_id=? AND purpose='web_search' AND provider='openai' "
                    "AND model=? AND request_hmac_key_id=? AND request_hmac_b64=? "
                    "AND category='web_search' AND outcome='started' "
                    "AND gateway_ordering_version=1 AND transport_phase='claim_begun'",
                    (
                        str(request.route_consumption.provider_call_id),
                        str(persisted.request_id),
                        str(persisted.attempt_id),
                        str(persisted.route_authorization_id),
                        str(persisted.budget_reservation_id),
                        _SEARCH_MODEL,
                        persisted.request_commitment.key_id,
                        persisted.request_commitment.value_b64,
                    ),
                )
                if call.rowcount != 1:
                    raise PermissionError("search_dispatch_provider_call_mark_race")
                return accounting

            accounting = await uow.run_sync(mark)
            await uow.commit()
        return cast(BudgetAccountingContext, accounting)

    async def _settle(self, route: SearchRouteAuthorization) -> None:
        await self._budget.settle(
            BudgetSettlementRequest(
                reservation_id=route.budget_reservation_id,
                attempt_id=route.attempt_id,
            )
        )

    async def _release_or_settle(
        self,
        route: SearchRouteAuthorization,
        evidence_code: str,
    ) -> None:
        async def release() -> None:
            await self._budget.release_unsent(
                route.budget_reservation_id,
                route.attempt_id,
                TransportProof(
                    reservation_id=route.budget_reservation_id,
                    attempt_id=route.attempt_id,
                    disposition="never_sent",
                    evidence_code=evidence_code,
                    observed_at=_trusted_now(self._clock.now()),
                ),
            )

        try:
            await self._shield_terminal(release())
        except PermissionError:
            await self._shield_terminal(self._settle(route))

    @staticmethod
    async def _shield_terminal(awaitable: Coroutine[Any, Any, Any]) -> Any:
        task = asyncio.create_task(awaitable)
        cancellation: asyncio.CancelledError | None = None
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError as error:
                if cancellation is None:
                    cancellation = error
        result = task.result()
        if cancellation is not None:
            raise cancellation
        return result

    @staticmethod
    async def _complete_scope_binding(
        awaitable: Coroutine[Any, Any, SearchRouteAuthorization],
    ) -> tuple[SearchRouteAuthorization, asyncio.CancelledError | None]:
        task = asyncio.create_task(awaitable)
        cancellation: asyncio.CancelledError | None = None
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError as error:
                if cancellation is None:
                    cancellation = error
        return task.result(), cancellation

    async def execute(
        self,
        request: SanitizedSearchRequest,
        *,
        request_body: bytes,
        invoke: Callable[[], Awaitable[Any]],
        observe: Callable[[Any], ProviderUsageObservation],
    ) -> GatewayResult[Any]:
        if type(request) is not SanitizedSearchRequest:
            raise TypeError("exact sanitized search request required")
        if not callable(invoke) or not callable(observe):
            raise TypeError("search invocation and observer required")
        now = _trusted_now(self._clock.now())
        permit = await self._provider_circuit_breaker.admit()
        try:
            route, binding_cancellation = await self._complete_scope_binding(
                self._require_bound_route(request, now)
            )
        except BaseException:
            await permit.record_aborted()
            raise
        if binding_cancellation is not None:
            try:
                await self._release_or_settle(
                    route,
                    "search_dispatch_cancelled_during_scope_binding",
                )
            finally:
                await permit.record_aborted()
            raise binding_cancellation
        try:
            if (
                type(request_body) is not bytes
                or not request_body
                or len(request_body) > _MAX_SEARCH_WIRE_BYTES
            ):
                raise ValueError("search wire body invalid")
            accounting = await self._mark_sent(request, route, request_body)
        except BaseException:
            try:
                await self._release_or_settle(route, "search_dispatch_rejected_before_network")
            finally:
                await permit.record_aborted()
            raise

        async def observe_async(value: Any) -> ProviderUsageObservation:
            observation = observe(value)
            if type(observation) is not ProviderUsageObservation:
                raise TypeError("exact provider usage observation required")
            return observation

        try:
            try:
                result = await self._gateway.send_preclaimed(
                    route,
                    request.route_consumption.provider_call_id,
                    accounting,
                    invoke,
                    observe_async,
                )
            except asyncio.CancelledError:
                await permit.record_aborted()
                raise
            except (httpx.TransportError, OpenAIError, TransientProviderError):
                await permit.record_transient_failure()
                raise
            except Exception:
                await permit.record_non_transient()
                raise
            except BaseException:
                await permit.record_aborted()
                raise
            await permit.record_success()
        except BaseException:
            await self._shield_terminal(self._settle(route))
            raise
        await self._shield_terminal(self._settle(route))
        if type(result) is not GatewayResult:
            raise RuntimeError("search gateway result invalid")
        return result


__all__ = ("SearchProviderExecutionAuthority",)
