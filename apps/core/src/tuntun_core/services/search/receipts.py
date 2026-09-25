from __future__ import annotations

import hmac
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from types import TracebackType
from typing import TYPE_CHECKING, Literal, Protocol, Self, cast, get_args
from uuid import UUID, uuid5

from pydantic import Field
from sqlalchemy.exc import SQLAlchemyError
from tuntun_contracts.base import (
    Commitment,
    ContractModel,
    ContractParseError,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_contract_json,
)
from tuntun_contracts.budget import (
    MAX_CHARGE_MICROS_SGD,
    BudgetSettlementRequest,
    ProviderUsageReceiptV1,
    UsageUnits,
    WebSearchUsageUnits,
)
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.search import (
    NormalizedSearchExcerpt,
    SearchAnswer,
    SearchReceipt,
    SearchRouteAuthorization,
)
from tuntun_core.services.budget.evidence import BudgetEvidenceQuarantined, parse_usage_units_json
from tuntun_core.services.budget.guard import (
    BudgetTurnBindingV1,
    require_recorded_budget_settlement,
)
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.budget.pricing import PriceQuote, Pricing
from tuntun_core.services.search.route_authorization import (
    _require_issued_route_source_in_uow,
    parse_persisted_search_route_authorization,
)
from tuntun_core.services.search.status_lifecycle import SearchOperationKey
from tuntun_core.services.search.status_writes import (
    SearchStatusMutationPermit,
    _AsyncOutcomeUoW,
    _SourceIds,
    _WorkerFacet,
)

if TYPE_CHECKING:
    from tuntun_core.services.search.operation_handoff import _OperationHandoff, _Record
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import (
    AsyncUnitOfWorkProtocol,
    UnitOfWorkProtocol,
)

_RECEIPT_PREFIX = "search.receipt."
_RECEIPT_MAX_BYTES = 32_768
_SOURCE_SET_PURPOSE = "search.receipt.source-set.v1"
_RESULT_PURPOSE = "search.receipt.result.v1"
_RECEIPT_ID_NAME = "tuntun.search-receipt.v1"

SearchReservationState = Literal["denied", "reserved", "sent", "settled", "released"]
SearchReservationOutcome = Literal[
    "allow",
    "allow_soft_warning",
    "deny_hard_limit",
    "deny_unknown_price",
    "deny_cloud_egress_frozen",
]
SearchTransportPhase = Literal[
    "not_claimed",
    "claim_begun",
    "marked_sent",
    "network_invocation_starting",
    "finished",
]
SearchProviderCallOutcome = Literal["started", "succeeded", "failed", "cancelled", "ambiguous"]
SearchReceiptOutcome = Literal["answered_with_citations", "no_accepted_public_sources"]
SearchSourceFailureReason = Literal[
    "source_missing",
    "source_corrupt",
    "source_binding",
    "accounting_unavailable",
    "unsupported_source_contract",
]


class SearchSourceVerificationError(PermissionError):
    def __init__(self, reason: SearchSourceFailureReason) -> None:
        if type(reason) is not str or reason not in {
            "source_missing",
            "source_corrupt",
            "source_binding",
            "accounting_unavailable",
            "unsupported_source_contract",
        }:
            raise ValueError("invalid search source failure reason")
        self.reason = reason
        super().__init__(reason)


@dataclass(frozen=True, slots=True)
class VerifiedSearchAccounting:
    reservation_id: UUID
    provider_call_id: UUID | None
    cost_ledger_id: UUID | None
    reservation_state: SearchReservationState
    reservation_outcome: SearchReservationOutcome
    transport_phase: SearchTransportPhase
    provider_call_outcome: SearchProviderCallOutcome | None
    reservation_created_at: datetime
    provider_call_finished_at: datetime | None
    settled_at: datetime | None
    reserved_micros_sgd: int
    charged_micros_sgd: int | None


@dataclass(frozen=True, slots=True)
class VerifiedSearchReceipt:
    receipt_id: UUID
    route_authorization_id: UUID
    turn_id: UUID
    reservation_id: UUID
    provider_call_id: UUID
    cost_ledger_id: UUID
    outcome: SearchReceiptOutcome
    occurred_at: datetime


def _value_literal(value: object, choices: tuple[object, ...]) -> None:
    if type(value) is not str or value not in choices:
        raise ValueError("search evidence state is invalid")


def verify_search_accounting_in_uow(
    uow: UnitOfWorkProtocol,
    *,
    reservation_id: UUID,
    household_id: UUID,
    turn_id: UUID,
    route: SearchRouteAuthorization | None,
    budget_evidence: _BudgetEvidence,
    now: datetime,
) -> VerifiedSearchAccounting:
    """Verify retained financial sources using only the caller's transaction."""
    try:
        return _verify_search_accounting(
            uow,
            reservation_id=reservation_id,
            household_id=household_id,
            turn_id=turn_id,
            route=route,
            budget_evidence=budget_evidence,
            now=now,
        )
    except SearchSourceVerificationError:
        raise
    except (BudgetEvidenceQuarantined, SQLAlchemyError):
        raise SearchSourceVerificationError("accounting_unavailable") from None
    except (PermissionError, TypeError, ValueError, KeyError, OverflowError):
        raise SearchSourceVerificationError("source_corrupt") from None


def verify_persisted_search_receipt_in_uow(
    uow: UnitOfWorkProtocol,
    *,
    route: SearchRouteAuthorization,
    budget_evidence: _BudgetEvidence,
    now: datetime,
) -> VerifiedSearchReceipt | None:
    """Reopen success-only receipt proof; absence never bypasses accounting."""
    try:
        if type(route) is not SearchRouteAuthorization:
            raise SearchSourceVerificationError("source_corrupt")
        accounting = verify_search_accounting_in_uow(
            uow,
            reservation_id=route.budget_reservation_id,
            household_id=route.household_id,
            turn_id=route.turn_id,
            route=route,
            budget_evidence=budget_evidence,
            now=now,
        )
        if (
            accounting.reservation_state != "settled"
            or accounting.provider_call_outcome != "succeeded"
        ):
            raise SearchSourceVerificationError("accounting_unavailable")
        raw = _select_setting(uow, search_receipt_key_for_turn(route.turn_id))
        if raw is None:
            return None
        receipt = parse_persisted_search_receipt(raw)
        if receipt.mode != "controlled" or receipt.pass_count != 1:
            raise SearchSourceVerificationError("unsupported_source_contract")
        if (
            receipt.receipt_id != uuid5(route.route_authorization_id, _RECEIPT_ID_NAME)
            or receipt.route_authorization_ids != (route.route_authorization_id,)
            or receipt.turn_id != route.turn_id
            or receipt.budget_reservation_ids != (route.budget_reservation_id,)
            or receipt.budget_settlement_ids != (accounting.cost_ledger_id,)
            or receipt.request_commitment != route.request_commitment
            or receipt.provider_id != route.provider
            or receipt.provider_review_version != route.provider_review_version
            or receipt.actual_cost_micro_sgd != accounting.charged_micros_sgd
            or receipt.occurred_at != accounting.settled_at
        ):
            raise SearchSourceVerificationError("source_binding")
        if receipt.decision_code == "answered_with_citations":
            if not 1 <= receipt.citation_count <= receipt.source_count <= route.source_cap:
                raise SearchSourceVerificationError("source_corrupt")
        elif receipt.decision_code == "no_accepted_public_sources":
            if receipt.source_count != 0 or receipt.citation_count != 0:
                raise SearchSourceVerificationError("source_corrupt")
        else:
            raise SearchSourceVerificationError("unsupported_source_contract")
        assert accounting.provider_call_id is not None
        assert accounting.cost_ledger_id is not None
        assert accounting.settled_at is not None
        return VerifiedSearchReceipt(
            receipt.receipt_id,
            route.route_authorization_id,
            route.turn_id,
            route.budget_reservation_id,
            accounting.provider_call_id,
            accounting.cost_ledger_id,
            cast(SearchReceiptOutcome, receipt.decision_code),
            accounting.settled_at,
        )
    except SearchSourceVerificationError:
        raise
    except SQLAlchemyError:
        raise SearchSourceVerificationError("accounting_unavailable") from None
    except (PermissionError, TypeError, ValueError, KeyError, OverflowError):
        raise SearchSourceVerificationError("source_corrupt") from None


def _source_uuid(value: object) -> UUID:
    if type(value) is not UUID or value.int == 0:
        raise SearchSourceVerificationError("source_corrupt")
    return value


def _stored_uuid(value: object) -> UUID:
    if type(value) is not str:
        raise SearchSourceVerificationError("source_corrupt")
    parsed = _source_uuid(UUID(value))
    if str(parsed) != value:
        raise SearchSourceVerificationError("source_corrupt")
    return parsed


def _source_time(value: object, now: datetime) -> datetime:
    if type(value) is not str:
        raise SearchSourceVerificationError("source_corrupt")
    parsed = parse_utc_storage(value)
    if parsed > now:
        raise SearchSourceVerificationError("source_corrupt")
    return parsed


def _source_amount(row: Mapping[str, object], name: str) -> int:
    value = _terminal_int(row, name)
    if not 0 <= value <= MAX_CHARGE_MICROS_SGD:
        raise SearchSourceVerificationError("source_corrupt")
    return value


def _source_flag(row: Mapping[str, object], name: str) -> int:
    value = _terminal_int(row, name)
    if value not in {0, 1}:
        raise SearchSourceVerificationError("source_corrupt")
    return value


def _verify_search_accounting(
    uow: UnitOfWorkProtocol,
    *,
    reservation_id: UUID,
    household_id: UUID,
    turn_id: UUID,
    route: SearchRouteAuthorization | None,
    budget_evidence: _BudgetEvidence,
    now: datetime,
) -> VerifiedSearchAccounting:
    for identifier in (reservation_id, household_id, turn_id):
        _source_uuid(identifier)
    if type(now) is not datetime or now.tzinfo is None or now.utcoffset() is None:
        raise SearchSourceVerificationError("source_corrupt")
    now = now.astimezone(UTC)
    row = (
        uow.exec_driver_sql(
            "SELECT * FROM budget_reservations WHERE id=?",
            (str(reservation_id),),
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise SearchSourceVerificationError("source_missing")
    budget = cast(Mapping[str, object], row)
    request_id = _stored_uuid(budget["request_id"])
    attempt_id = _stored_uuid(budget["attempt_id"])
    if _stored_uuid(budget["id"]) != reservation_id:
        raise SearchSourceVerificationError("source_binding")
    binding_raw = _select_setting(uow, f"budget.turn.{reservation_id}")
    if binding_raw is None:
        raise SearchSourceVerificationError("source_missing")
    binding = parse_contract_json(
        BudgetTurnBindingV1,
        binding_raw.encode("utf-8"),
        max_bytes=8192,
        require_canonical=True,
    )
    if (binding.household_id, binding.turn_id, binding.request_id, binding.attempt_id) != (
        household_id,
        turn_id,
        request_id,
        attempt_id,
    ):
        raise SearchSourceVerificationError("source_binding")
    created_at = _source_time(budget["created_at"], now)
    expires_at = parse_utc_storage(_terminal_str(budget, "expires_at"))
    if expires_at <= created_at or budget["month_key"] != singapore_month_key(created_at):
        raise SearchSourceVerificationError("source_corrupt")
    if budget["category"] != "web_search" or _terminal_int(budget, "gateway_ordering_version") != 1:
        raise SearchSourceVerificationError("unsupported_source_contract")
    ceiling = parse_usage_units_json(_terminal_str(budget, "usage_ceiling_json"))
    if type(ceiling) is not WebSearchUsageUnits or ceiling.web_search_calls != 1:
        raise SearchSourceVerificationError("unsupported_source_contract")
    if route is not None:
        if type(route) is not SearchRouteAuthorization:
            raise SearchSourceVerificationError("source_corrupt")
        for identifier in (
            route.route_authorization_id,
            route.subject_id,
            route.session_id,
            route.consent_receipt_id,
            route.idempotency_key,
        ):
            _source_uuid(identifier)
        route_raw = _select_setting(
            uow, f"search.route.authorization.{route.route_authorization_id}"
        )
        if route_raw is None:
            raise SearchSourceVerificationError("source_missing")
        persisted = parse_persisted_search_route_authorization(route_raw)
        if not _same_contract(route, persisted) or (
            route.household_id,
            route.turn_id,
            route.request_id,
            route.attempt_id,
            route.budget_reservation_id,
            route.purpose,
            route.provider,
            route.model,
            route.pricing_version,
        ) != (
            household_id,
            turn_id,
            request_id,
            attempt_id,
            reservation_id,
            "web_search",
            budget["provider"],
            budget["model"],
            budget["pricing_version"],
        ):
            raise SearchSourceVerificationError("source_binding")
        if (
            route.pass_number != 1
            or route.pass_cap != 1
            or route.experimental_parent_capability_id is not None
        ):
            raise SearchSourceVerificationError("unsupported_source_contract")
        if not created_at <= route.issued_at <= now:
            raise SearchSourceVerificationError("source_corrupt")
    calls = (
        uow.exec_driver_sql(
            "SELECT * FROM provider_calls WHERE budget_reservation_id=? OR attempt_id=? "
            "OR authorization_id=?",
            (
                str(reservation_id),
                str(attempt_id),
                None if route is None else str(route.route_authorization_id),
            ),
        )
        .mappings()
        .all()
    )
    ledgers = (
        uow.exec_driver_sql(
            "SELECT * FROM cost_ledger WHERE reservation_id=?",
            (str(reservation_id),),
        )
        .mappings()
        .all()
    )
    reserved = _source_amount(budget, "reserved_micros_sgd")
    overrun = _source_flag(budget, "estimate_overrun")
    state = _terminal_str(budget, "state")
    outcome = _terminal_str(budget, "outcome")
    phase = _terminal_str(budget, "transport_phase")
    _value_literal(state, get_args(SearchReservationState))
    _value_literal(outcome, get_args(SearchReservationOutcome))
    _value_literal(phase, get_args(SearchTransportPhase))
    if (
        _terminal_str(budget, "provider") not in {"openai", "qwen"}
        or not 1 <= len(_terminal_str(budget, "model")) <= 128
        or len(calls) > 1
        or len(ledgers) > 1
    ):
        raise SearchSourceVerificationError("source_corrupt")
    call = None if not calls else cast(Mapping[str, object], calls[0])
    call_id: UUID | None = None
    call_outcome: SearchProviderCallOutcome | None = None
    finished_at: datetime | None = None
    if call is not None:
        call_id, call_outcome, finished_at = _verify_search_call(
            call,
            budget,
            route,
            budget_evidence,
            now,
            created_at,
        )

    if state == "denied":
        if (
            outcome not in {"deny_hard_limit", "deny_unknown_price", "deny_cloud_egress_frozen"}
            or reserved != 0
            or phase != "not_claimed"
            or call is not None
            or ledgers
            or overrun != 0
            or any(
                budget[name] is not None
                for name in (
                    "charged_micros_sgd",
                    "settled_at",
                    "reconciled_at",
                )
            )
        ):
            raise SearchSourceVerificationError("accounting_unavailable")
        if outcome == "deny_hard_limit":
            snapshot = budget_evidence.require_denied_hard_limit_pricing_snapshot(budget)
            if snapshot.fx_effective_date_value() > created_at.date():
                raise SearchSourceVerificationError("source_corrupt")
        elif any(
            budget[name] is not None
            for name in (
                "price_snapshot_json",
                "primary_accounting_basis",
                "missing_evidence_policy",
                "pricing_version",
                "price_source_sha256",
                "fx_version",
                "fx_source_sha256",
                "pricing_commitment_key_id",
                "pricing_commitment_hmac_b64",
            )
        ):
            raise SearchSourceVerificationError("source_corrupt")
    else:
        if outcome not in {"allow", "allow_soft_warning"} or reserved <= 0:
            raise SearchSourceVerificationError("accounting_unavailable")
        snapshot = budget_evidence.require_pricing_snapshot(budget)
        if (
            type(snapshot.amount_micros_sgd) is not int
            or snapshot.amount_micros_sgd != Pricing.amount_from_snapshot(snapshot, ceiling)
            or snapshot.fx_effective_date_value() > created_at.date()
            or budget["primary_accounting_basis"] != "provider_reported_exact"
            or budget["missing_evidence_policy"] != "conservative_full_reservation"
        ):
            raise SearchSourceVerificationError("accounting_unavailable")

    if route is not None:
        markers = uow.exec_driver_sql(
            "SELECT id,idempotency_key,state,expires_at FROM idempotency_receipts "
            "WHERE operation='search.route.consume' AND scope=?",
            (str(route.route_authorization_id),),
        ).fetchall()
        if call is None:
            if markers:
                raise SearchSourceVerificationError("source_binding")
        elif (
            len(markers) != 1
            or _stored_uuid(markers[0][0]).int == 0
            or markers[0][1] != str(attempt_id)
            or markers[0][2] != "consumed"
            or parse_utc_storage(markers[0][3]) != route.expires_at
        ):
            raise SearchSourceVerificationError("source_binding")

    charged: int | None = None
    settled_at: datetime | None = None
    ledger_id: UUID | None = None
    if state == "settled":
        if call is None or finished_at is None or len(ledgers) != 1 or phase != "finished":
            raise SearchSourceVerificationError("accounting_unavailable")
        ledger = cast(Mapping[str, object], ledgers[0])
        ledger_id = _stored_uuid(ledger["id"])
        settled_at = _source_time(budget["settled_at"], now)
        if finished_at > settled_at:
            raise SearchSourceVerificationError("source_corrupt")
        _source_time(budget["reconciled_at"], now)
        _source_time(ledger["settled_at"], now)
        charged = _source_amount(budget, "charged_micros_sgd")
        _source_amount(ledger, "reserved_micros_sgd")
        _source_amount(ledger, "charged_micros_sgd")
        for name in ("estimate_overrun", "hard_cap_exceeded", "conservative_estimate_used"):
            _source_flag(ledger, name)
        require_recorded_budget_settlement(
            uow,
            BudgetSettlementRequest(reservation_id=reservation_id, attempt_id=attempt_id),
            budget_evidence,
        )
    elif state != "denied":
        if (
            ledgers
            or budget["charged_micros_sgd"] is not None
            or budget["settled_at"] is not None
            or overrun
        ):
            raise SearchSourceVerificationError("accounting_unavailable")
        if state == "released":
            reconciled_at = _source_time(budget["reconciled_at"], now)
            if (
                phase != "finished"
                or reconciled_at < created_at
                or (
                    call is not None
                    and (call_outcome != "cancelled" or finished_at != reconciled_at)
                )
            ):
                raise SearchSourceVerificationError("accounting_unavailable")
        elif (
            budget["reconciled_at"] is not None
            or (
                state == "reserved"
                and not (
                    (phase == "not_claimed" and call is None)
                    or (phase == "claim_begun" and call is not None and call_outcome == "started")
                )
            )
            or (
                state == "sent"
                and not (
                    call is not None
                    and phase in {"marked_sent", "network_invocation_starting", "finished"}
                )
            )
        ):
            raise SearchSourceVerificationError("accounting_unavailable")
    return VerifiedSearchAccounting(
        reservation_id,
        call_id,
        ledger_id,
        cast(SearchReservationState, state),
        cast(SearchReservationOutcome, outcome),
        cast(SearchTransportPhase, phase),
        call_outcome,
        created_at,
        finished_at,
        settled_at,
        reserved,
        charged,
    )


def _verify_search_call(
    call: Mapping[str, object],
    budget: Mapping[str, object],
    route: SearchRouteAuthorization | None,
    budget_evidence: _BudgetEvidence,
    now: datetime,
    created_at: datetime,
) -> tuple[UUID, SearchProviderCallOutcome, datetime | None]:
    call_id = _stored_uuid(call["id"])
    _stored_uuid(call["authorization_id"])
    for name in ("request_id", "attempt_id", "budget_reservation_id"):
        _stored_uuid(call[name])
    if (
        tuple(
            call[name]
            for name in (
                "request_id",
                "attempt_id",
                "budget_reservation_id",
                "provider",
                "model",
                "category",
            )
        )
        != (
            budget["request_id"],
            budget["attempt_id"],
            budget["id"],
            budget["provider"],
            budget["model"],
            "web_search",
        )
        or call["purpose"] != "web_search"
        or call["redaction_receipt_id"] is not None
        or _terminal_int(call, "gateway_ordering_version") != 1
        or call["transport_phase"] != budget["transport_phase"]
    ):
        raise SearchSourceVerificationError("source_binding")
    request_commitment = Commitment(
        algorithm="HMAC-SHA-256",
        key_id=_terminal_str(call, "request_hmac_key_id"),
        value_b64=_terminal_str(call, "request_hmac_b64"),
    )
    if route is not None and (
        call["authorization_id"] != str(route.route_authorization_id)
        or request_commitment != route.request_commitment
    ):
        raise SearchSourceVerificationError("source_binding")
    if call["response_hmac_key_id"] is not None or call["response_hmac_b64"] is not None:
        Commitment(
            algorithm="HMAC-SHA-256",
            key_id=_terminal_str(call, "response_hmac_key_id"),
            value_b64=_terminal_str(call, "response_hmac_b64"),
        )
    started_at = _source_time(call["started_at"], now)
    if started_at < created_at or (route is not None and started_at < route.issued_at):
        raise SearchSourceVerificationError("source_corrupt")
    outcome = _terminal_str(call, "outcome")
    _value_literal(outcome, get_args(SearchProviderCallOutcome))
    phase = _terminal_str(call, "transport_phase")
    finished_at = None
    if outcome == "started":
        if (
            phase not in {"claim_begun", "marked_sent", "network_invocation_starting"}
            or call["finished_at"] is not None
        ):
            raise SearchSourceVerificationError("source_corrupt")
    else:
        if phase != "finished":
            raise SearchSourceVerificationError("source_corrupt")
        finished_at = _source_time(call["finished_at"], now)
        if finished_at < started_at:
            raise SearchSourceVerificationError("source_corrupt")
    if outcome == "succeeded":
        assert finished_at is not None
        receipt = budget_evidence.require_provider_usage_receipt(call, budget, finished_at)
        if receipt.observed_at < started_at:
            raise SearchSourceVerificationError("source_corrupt")
    elif any(
        call[name] is not None
        for name in (
            "provider_usage_json",
            "provider_usage_receipt_key_id",
            "provider_usage_receipt_hmac_b64",
        )
    ):
        raise SearchSourceVerificationError("source_corrupt")
    return call_id, cast(SearchProviderCallOutcome, outcome), finished_at


class _AsyncUnitOfWorkContext(_AsyncOutcomeUoW, Protocol):
    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool | None: ...

    async def aclose(self) -> None: ...


class _AsyncUnitOfWorkFactory(Protocol):
    def __call__(self) -> _AsyncUnitOfWorkContext: ...


class _Clock(Protocol):
    def now(self) -> datetime: ...


class _SearchRoutes(Protocol):
    async def require_issued_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        route_authorization_id: UUID,
    ) -> SearchRouteAuthorization: ...


class _BudgetEvidence(Protocol):
    def require_provider_usage_receipt(
        self,
        call: Mapping[str, object],
        reservation: Mapping[str, object],
        now: datetime,
    ) -> ProviderUsageReceiptV1: ...

    def require_pricing_snapshot(self, reservation: Mapping[str, object]) -> PriceQuote: ...

    def require_denied_hard_limit_pricing_snapshot(
        self,
        reservation: Mapping[str, object],
    ) -> PriceQuote: ...

    def canonical_receipt(self, receipt: ProviderUsageReceiptV1) -> str: ...

    def canonical_usage(self, billable_usage: UsageUnits) -> str: ...


class SearchReceiptConflict(RuntimeError):
    """A turn already has different immutable controlled-search evidence."""


class _ReceiptStatusWriter(Protocol):
    def bind_receipt_in_uow(
        self,
        db: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        expected_revision: int,
        ownership: SearchStatusMutationPermit,
        route_authorization_id: UUID,
        receipt_id: UUID,
        decision_code: SearchReceiptOutcome,
        occurred_at: datetime,
    ) -> int: ...

    def verify_bound_receipt_in_uow(
        self,
        db: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        resulting_revision: int,
        route_authorization_id: UUID,
        receipt_id: UUID,
        decision_code: SearchReceiptOutcome,
        occurred_at: datetime,
    ) -> None: ...


@dataclass(frozen=True, slots=True, repr=False)
class SearchReceiptDraft:
    """Transient inputs used to derive a content-minimized durable receipt."""

    route: SearchRouteAuthorization
    excerpts: tuple[NormalizedSearchExcerpt, ...]
    answer: SearchAnswer
    decision_code: Literal["answered_with_citations", "no_accepted_public_sources"]
    first_pass_response_commitment: Commitment

    def __post_init__(self) -> None:
        if type(self.route) is not SearchRouteAuthorization:
            raise TypeError("search receipt route must be an exact SearchRouteAuthorization")
        if type(self.excerpts) is not tuple or any(
            type(excerpt) is not NormalizedSearchExcerpt for excerpt in self.excerpts
        ):
            raise TypeError("search receipt excerpts must be an exact excerpt tuple")
        if type(self.answer) is not SearchAnswer:
            raise TypeError("search receipt answer must be an exact SearchAnswer")
        if type(self.decision_code) is not str or self.decision_code not in {
            "answered_with_citations",
            "no_accepted_public_sources",
        }:
            raise ValueError("search receipt decision code is invalid")
        if type(self.first_pass_response_commitment) is not Commitment:
            raise TypeError("exact first-pass response commitment required")


@dataclass(frozen=True, slots=True)
class _TerminalSettlement:
    ledger_id: UUID
    charged_micros_sgd: int
    settled_at: datetime
    provider_call_id: UUID


class _ReceiptDraftEnvelope(ContractModel):
    route: SearchRouteAuthorization = Field(repr=False)
    excerpts: tuple[NormalizedSearchExcerpt, ...] = Field(max_length=8, repr=False)
    answer: SearchAnswer = Field(repr=False)
    decision_code: SearchReceiptOutcome = Field(repr=False)
    first_pass_response_commitment: Commitment = Field(repr=False)


class _ReceiptEnvelope(ContractModel):
    version: Literal["receipt-input-v1"] = Field(repr=False)
    draft: _ReceiptDraftEnvelope = Field(repr=False)
    captured_now: datetime = Field(repr=False)
    provider_call_id: UUID = Field(repr=False)
    expected_receipt: SearchReceipt = Field(repr=False)


@dataclass(frozen=True, slots=True, repr=False)
class _PreparedReceipt:
    draft: SearchReceiptDraft
    captured_now: datetime
    provider_call_id: UUID
    expected_receipt: SearchReceipt


def _draft_mapping(draft: SearchReceiptDraft) -> dict[str, object]:
    return {
        "route": draft.route.model_dump(mode="python"),
        "excerpts": tuple(item.model_dump(mode="python") for item in draft.excerpts),
        "answer": draft.answer.model_dump(mode="python"),
        "decision_code": draft.decision_code,
        "first_pass_response_commitment": draft.first_pass_response_commitment.model_dump(
            mode="python"
        ),
    }


def _receipt_input(prepared: _PreparedReceipt) -> bytes:
    if type(prepared) is not _PreparedReceipt:
        raise TypeError("search_receipt_prepared_required")
    raw = canonical_mapping_bytes(
        {
            "version": "receipt-input-v1",
            "draft": _draft_mapping(prepared.draft),
            "captured_now": prepared.captured_now,
            "provider_call_id": prepared.provider_call_id,
            "expected_receipt": prepared.expected_receipt.model_dump(mode="python"),
        }
    )
    _receipt_from_input(raw)
    return raw


def _receipt_from_input(payload: bytes) -> _PreparedReceipt:
    if type(payload) is not bytes:
        raise TypeError("search_receipt_input_required")
    envelope = parse_contract_json(
        _ReceiptEnvelope,
        payload,
        max_bytes=1_048_576,
        max_depth=32,
        max_containers=4096,
        max_structure_tokens=16384,
        require_canonical=True,
    )
    draft = SearchReceiptDraft(
        route=envelope.draft.route,
        excerpts=envelope.draft.excerpts,
        answer=envelope.draft.answer,
        decision_code=envelope.draft.decision_code,
        first_pass_response_commitment=envelope.draft.first_pass_response_commitment,
    )
    expected, route, now = envelope.expected_receipt, draft.route, envelope.captured_now
    if now.tzinfo is None or now.utcoffset() is None:
        raise PermissionError("search_receipt_input_time")
    if (
        len(canonical_bytes(expected)) > _RECEIPT_MAX_BYTES
        or envelope.provider_call_id.int == 0
        or expected.receipt_id != uuid5(route.route_authorization_id, _RECEIPT_ID_NAME)
        or expected.route_authorization_ids != (route.route_authorization_id,)
        or expected.budget_reservation_ids != (route.budget_reservation_id,)
        or expected.turn_id != route.turn_id
        or expected.mode != "controlled"
        or expected.provider_id != route.provider
        or expected.provider_review_version != route.provider_review_version
        or expected.request_commitment != route.request_commitment
        or expected.source_count != len(draft.excerpts)
        or expected.citation_count != len(draft.answer.citation_ids)
        or expected.decision_code != draft.decision_code
        or expected.pass_count != 1
        or len(expected.budget_settlement_ids) != 1
        or expected.budget_settlement_ids[0].int == 0
        or not 0 <= expected.actual_cost_micro_sgd <= MAX_CHARGE_MICROS_SGD
        or expected.occurred_at > now
        or expected.source_set_commitment.key_id != expected.result_commitment.key_id
    ):
        raise PermissionError("search_receipt_input_mismatch")
    _require_controlled_result_shape(draft, now)
    return _PreparedReceipt(draft, now, envelope.provider_call_id, expected)


def _require_receipt_ownership(
    prepared: _PreparedReceipt, ownership: SearchStatusMutationPermit
) -> None:
    expected, route = prepared.expected_receipt, prepared.draft.route
    if (
        type(ownership) is not SearchStatusMutationPermit
        or ownership._event != "bind_receipt"
        or ownership._owner_kind != "body"
        or ownership._key is None
        or ownership._key.household_id != route.household_id
        or ownership._turn_id != route.turn_id
        or ownership._context_session_id != route.session_id
        or ownership._sources
        != _SourceIds(
            reservation_id=route.budget_reservation_id,
            route_authorization_id=route.route_authorization_id,
            receipt_id=expected.receipt_id,
            provider_call_id=prepared.provider_call_id,
            cost_ledger_id=expected.budget_settlement_ids[0],
        )
    ):
        raise PermissionError("search_receipt_owner_mismatch")


def _receipt_note(primary: BaseException, note: str) -> None:
    with suppress(BaseException):
        BaseException.add_note(primary, note)


class ControlledSearchReceiptStore:
    """Persist one safe receipt for an authoritative controlled-search lifecycle."""

    def __init__(
        self,
        *,
        uow_factory: _AsyncUnitOfWorkFactory,
        routes: _SearchRoutes,
        clock: _Clock,
        budget_evidence: _BudgetEvidence,
        commitment_root: bytes,
        commitment_key_id: str,
        status: _WorkerFacet,
        status_repository: _ReceiptStatusWriter,
    ) -> None:
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("search receipt commitment root must be exactly 32 bytes")
        # Validate the key identifier at composition time rather than on the first turn.
        commit_private(
            commitment_root,
            commitment_key_id,
            _SOURCE_SET_PURPOSE,
            b"",
        )
        self._uow_factory = uow_factory
        self._routes = routes
        self._clock = clock
        self._budget_evidence = budget_evidence
        self._commitment_root = commitment_root
        self._commitment_key_id = commitment_key_id
        self._status = status
        self._status_repository = status_repository

    @staticmethod
    def key_for_turn(turn_id: UUID) -> str:
        return search_receipt_key_for_turn(turn_id)

    async def load_for_turn(self, turn_id: UUID) -> SearchReceipt | None:
        key = self.key_for_turn(turn_id)
        async with self._uow_factory() as uow:
            raw = await uow.run_sync(lambda db: _select_setting(db, key))
            await uow.rollback()
        if raw is None:
            return None
        return parse_persisted_search_receipt(raw)

    async def _prepare_input(
        self, draft: SearchReceiptDraft, *, validation_sources: _SourceIds
    ) -> bytes:
        if type(draft) is not SearchReceiptDraft:
            raise TypeError("search receipt draft must be exact")
        now = _trusted_now(self._clock)

        def read(db: UnitOfWorkProtocol) -> bytes:
            route = _require_issued_route_source_in_uow(db, draft.route.route_authorization_id)
            if not _same_contract(route, draft.route):
                raise PermissionError("search_receipt_route_binding")
            if (
                verify_persisted_search_receipt_in_uow(
                    db, route=route, budget_evidence=self._budget_evidence, now=now
                )
                is not None
            ):
                raise SearchReceiptConflict("search_receipt_conflict")
            _require_controlled_result_shape(draft, now)
            settlement = _require_terminal_settlement(db, route, self._budget_evidence, now)
            if (
                validation_sources
                != _SourceIds(
                    reservation_id=route.budget_reservation_id,
                    route_authorization_id=route.route_authorization_id,
                    provider_call_id=settlement.provider_call_id,
                    cost_ledger_id=settlement.ledger_id,
                )
                or settlement.settled_at > now
            ):
                raise PermissionError("search_receipt_validation_sources")
            return _receipt_input(
                _PreparedReceipt(
                    draft, now, settlement.provider_call_id, self._build_receipt(draft, settlement)
                )
            )

        original = self._uow_factory()
        primary: BaseException | None = None
        entered = False
        payload: bytes | None = None
        try:
            await original.__aenter__()
            entered = True
            payload = await original.run_sync(read)
            await original.rollback()
        except BaseException as error:
            primary = error
        finally:
            if entered:
                try:
                    await original.__aexit__(
                        None if primary is None else type(primary),
                        primary,
                        None if primary is None else primary.__traceback__,
                    )
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _receipt_note(primary, "search receipt preparation exit also failed")
            outcome = original.transaction_outcome
            if outcome is None or not outcome.exit_complete:
                try:
                    await original.aclose()
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _receipt_note(primary, "search receipt preparation close also failed")
        if primary is not None:
            raise primary
        outcome = original.transaction_outcome
        if outcome is None or not outcome.exit_complete or outcome.state != "rolled_back":
            raise PermissionError("search_receipt_preparation_pending")
        assert payload is not None
        return payload

    def _rebuild_in_uow(self, db: UnitOfWorkProtocol, prepared: _PreparedReceipt) -> SearchReceipt:
        draft, expected = prepared.draft, prepared.expected_receipt
        route = _require_issued_route_source_in_uow(db, draft.route.route_authorization_id)
        if not _same_contract(route, draft.route):
            raise PermissionError("search_receipt_route_binding")
        _require_controlled_result_shape(draft, prepared.captured_now)
        settlement = _require_terminal_settlement(
            db, route, self._budget_evidence, prepared.captured_now
        )
        if (
            settlement.provider_call_id != prepared.provider_call_id
            or expected.budget_settlement_ids != (settlement.ledger_id,)
            or expected.actual_cost_micro_sgd != settlement.charged_micros_sgd
            or expected.occurred_at != settlement.settled_at
            or expected.source_set_commitment.key_id != self._commitment_key_id
        ):
            raise PermissionError("search_receipt_settlement_binding")
        rebuilt = self._build_receipt(draft, settlement)
        if not hmac.compare_digest(canonical_bytes(rebuilt), canonical_bytes(expected)):
            raise PermissionError("search_receipt_signing_binding")
        return rebuilt

    async def record(
        self,
        draft: SearchReceiptDraft,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        ownership: SearchStatusMutationPermit,
    ) -> SearchReceipt:
        handoff.check(record)
        if (
            type(draft) is not SearchReceiptDraft
            or type(ownership) is not SearchStatusMutationPermit
        ):
            raise TypeError("search_receipt_exact_input_required")
        if ownership._receipt_input is None:
            raise PermissionError("search_receipt_input_required")
        prepared = _receipt_from_input(ownership._receipt_input)
        _require_receipt_ownership(prepared, ownership)
        if not hmac.compare_digest(
            canonical_mapping_bytes(_draft_mapping(draft)),
            canonical_mapping_bytes(_draft_mapping(prepared.draft)),
        ):
            raise PermissionError("search_receipt_draft_binding")
        key = ownership._key
        assert key is not None
        status, repository = self._status, self._status_repository

        def write(db: UnitOfWorkProtocol) -> bytes:
            status.claim(ownership, db)
            if (
                _select_setting(db, search_receipt_key_for_turn(prepared.draft.route.turn_id))
                is not None
            ):
                raise SearchReceiptConflict("search_receipt_conflict")
            receipt = self._rebuild_in_uow(db, prepared)
            _insert_receipt_in_uow(db, receipt=receipt)
            repository.bind_receipt_in_uow(
                db,
                key=key,
                expected_revision=ownership._expected_revision,
                ownership=ownership,
                route_authorization_id=prepared.draft.route.route_authorization_id,
                receipt_id=receipt.receipt_id,
                decision_code=prepared.draft.decision_code,
                occurred_at=receipt.occurred_at,
            )
            payload = canonical_bytes(receipt)
            status._record_inserted_receipt(ownership, db, canonical_receipt=payload)
            return payload

        original = self._uow_factory()
        primary: BaseException | None = None
        entered = bound = False
        acknowledgment = "unclaimed"
        payload: bytes | None = None
        try:
            await original.__aenter__()
            entered = True
            handoff.status_bind_transaction(record, ownership, original)
            bound = True
            payload = await original.run_sync(write)
            await original.commit()
        except BaseException as error:
            primary = error
        finally:
            if entered:
                try:
                    await original.__aexit__(
                        None if primary is None else type(primary),
                        primary,
                        None if primary is None else primary.__traceback__,
                    )
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _receipt_note(primary, "search receipt original exit also failed")
            outcome = original.transaction_outcome
            if outcome is None or not outcome.exit_complete:
                try:
                    await original.aclose()
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _receipt_note(primary, "search receipt original close also failed")
            if bound:
                try:
                    acknowledgment = handoff.status_acknowledge(record, ownership)
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _receipt_note(primary, "search receipt acknowledgment also failed")
        if primary is not None:
            raise primary
        if acknowledgment != "committed":
            raise PermissionError("search_receipt_pending_recovery")
        assert payload is not None
        return parse_persisted_search_receipt(payload.decode("utf-8"))

    async def _resume_receipt(
        self, *, handoff: _OperationHandoff, record: _Record
    ) -> SearchReceipt:
        ownership, outcome = handoff._status_receipt_attempt(record)
        if outcome == "committed":
            return await self._read_committed_receipt(
                handoff=handoff, record=record, ownership=ownership
            )
        assert ownership._receipt_input is not None
        prepared = _receipt_from_input(ownership._receipt_input)
        _require_receipt_ownership(prepared, ownership)
        handoff.status_retry(record, ownership)
        return await self.record(
            prepared.draft, handoff=handoff, record=record, ownership=ownership
        )

    async def _read_committed_receipt(
        self, *, handoff: _OperationHandoff, record: _Record, ownership: SearchStatusMutationPermit
    ) -> SearchReceipt:
        if handoff._status_receipt_attempt(record) != (ownership, "committed"):
            raise PermissionError("search_receipt_committed_owner")
        assert ownership._receipt_input is not None
        prepared = _receipt_from_input(ownership._receipt_input)
        _require_receipt_ownership(prepared, ownership)
        key = ownership._key
        assert key is not None

        def read(db: UnitOfWorkProtocol) -> bytes:
            rebuilt = self._rebuild_in_uow(db, prepared)
            raw = _select_setting(db, search_receipt_key_for_turn(prepared.draft.route.turn_id))
            persisted = parse_persisted_search_receipt(raw)
            if not hmac.compare_digest(canonical_bytes(persisted), canonical_bytes(rebuilt)):
                raise PermissionError("search_receipt_committed_binding")
            self._status_repository.verify_bound_receipt_in_uow(
                db,
                key=key,
                resulting_revision=ownership._expected_revision + 1,
                route_authorization_id=prepared.draft.route.route_authorization_id,
                receipt_id=persisted.receipt_id,
                decision_code=prepared.draft.decision_code,
                occurred_at=persisted.occurred_at.astimezone(UTC),
            )
            return canonical_bytes(persisted)

        original = self._uow_factory()
        primary: BaseException | None = None
        entered = False
        payload: bytes | None = None
        try:
            await original.__aenter__()
            entered = True
            payload = await original.run_sync(read)
            await original.rollback()
        except BaseException as error:
            primary = error
        finally:
            if entered:
                try:
                    await original.__aexit__(
                        None if primary is None else type(primary),
                        primary,
                        None if primary is None else primary.__traceback__,
                    )
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _receipt_note(primary, "search receipt committed read exit also failed")
            outcome = original.transaction_outcome
            if outcome is None or not outcome.exit_complete:
                try:
                    await original.aclose()
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _receipt_note(primary, "search receipt committed read close also failed")
        if primary is not None:
            raise primary
        outcome = original.transaction_outcome
        if outcome is None or not outcome.exit_complete or outcome.state != "rolled_back":
            raise PermissionError("search_receipt_committed_read_pending")
        if handoff._status_receipt_attempt(record) != (ownership, "committed"):
            raise PermissionError("search_receipt_committed_owner")
        assert payload is not None
        return parse_persisted_search_receipt(payload.decode("utf-8"))

    def _build_receipt(
        self,
        draft: SearchReceiptDraft,
        settlement: _TerminalSettlement,
    ) -> SearchReceipt:
        return _build_search_receipt(
            draft,
            settlement,
            commitment_root=self._commitment_root,
            commitment_key_id=self._commitment_key_id,
        )


def _build_search_receipt(
    draft: SearchReceiptDraft,
    settlement: _TerminalSettlement,
    *,
    commitment_root: bytes,
    commitment_key_id: str,
) -> SearchReceipt:
    """Pure signing kernel; no ownership, source verification, or write authority."""
    route = draft.route
    source_body = canonical_mapping_bytes(
        {
            "schema_version": "1.0",
            "route_authorization_id": route.route_authorization_id,
            "turn_id": route.turn_id,
            "first_pass_response_commitment": (
                draft.first_pass_response_commitment.model_dump(mode="python")
            ),
            "excerpts": tuple(excerpt.model_dump(mode="python") for excerpt in draft.excerpts),
        }
    )
    source_set_commitment = commit_private(
        commitment_root,
        commitment_key_id,
        _SOURCE_SET_PURPOSE,
        source_body,
    )
    result_body = canonical_mapping_bytes(
        {
            "schema_version": "1.0",
            "route_authorization_id": route.route_authorization_id,
            "turn_id": route.turn_id,
            "first_pass_response_commitment": (
                draft.first_pass_response_commitment.model_dump(mode="python")
            ),
            "source_set_commitment": source_set_commitment.model_dump(mode="python"),
            "answer": draft.answer.model_dump(mode="python"),
            "decision_code": draft.decision_code,
        }
    )
    return SearchReceipt(
        schema_version="1.0",
        receipt_id=uuid5(route.route_authorization_id, _RECEIPT_ID_NAME),
        route_authorization_ids=(route.route_authorization_id,),
        turn_id=route.turn_id,
        mode="controlled",
        provider_id=route.provider,
        provider_review_version=route.provider_review_version,
        source_count=len(draft.excerpts),
        citation_count=len(draft.answer.citation_ids),
        pass_count=1,
        request_commitment=route.request_commitment,
        source_set_commitment=source_set_commitment,
        result_commitment=commit_private(
            commitment_root,
            commitment_key_id,
            _RESULT_PURPOSE,
            result_body,
        ),
        budget_reservation_ids=(route.budget_reservation_id,),
        budget_settlement_ids=(settlement.ledger_id,),
        actual_cost_micro_sgd=settlement.charged_micros_sgd,
        decision_code=draft.decision_code,
        occurred_at=settlement.settled_at,
    )


def _require_controlled_result_shape(draft: SearchReceiptDraft, now: datetime) -> None:
    route = draft.route
    if (
        route.experimental_parent_capability_id is not None
        or route.pass_number != 1
        or route.pass_cap != 1
    ):
        raise PermissionError("search_receipt_controlled_mode_required")
    if len(draft.excerpts) > route.source_cap:
        raise PermissionError("search_receipt_source_cap_exceeded")
    excerpt_ids = tuple(excerpt.citation_id for excerpt in draft.excerpts)
    if len(excerpt_ids) != len(set(excerpt_ids)):
        raise PermissionError("search_receipt_duplicate_source_citation")
    source_commitments = tuple(
        canonical_bytes(excerpt.source_commitment) for excerpt in draft.excerpts
    )
    if len(source_commitments) != len(set(source_commitments)):
        raise PermissionError("search_receipt_duplicate_source")
    answer_ids = draft.answer.citation_ids
    if len(answer_ids) != len(set(answer_ids)) or not set(answer_ids).issubset(excerpt_ids):
        raise PermissionError("search_receipt_citation_binding")
    if draft.decision_code == "answered_with_citations":
        if not draft.excerpts or not answer_ids:
            raise PermissionError("search_receipt_decision_binding")
    elif draft.excerpts or answer_ids:
        raise PermissionError("search_receipt_decision_binding")
    route_issued_at = route.issued_at.astimezone(UTC)
    for excerpt in draft.excerpts:
        observed_at = excerpt.observed_at.astimezone(UTC)
        if (
            observed_at < route_issued_at
            or observed_at > now
            or now >= excerpt.valid_until.astimezone(UTC)
        ):
            raise PermissionError("search_receipt_excerpt_expired")


def _require_terminal_settlement(
    db: UnitOfWorkProtocol,
    route: SearchRouteAuthorization,
    budget_evidence: _BudgetEvidence,
    now: datetime,
) -> _TerminalSettlement:
    # Receipt creation remains success-only even though the shared accounting
    # verifier also recognizes genuine conservative non-success settlements.
    try:
        verified = verify_search_accounting_in_uow(
            db,
            reservation_id=route.budget_reservation_id,
            household_id=route.household_id,
            turn_id=route.turn_id,
            route=route,
            budget_evidence=budget_evidence,
            now=now,
        )
        if (
            verified.reservation_state != "settled"
            or verified.transport_phase != "finished"
            or verified.provider_call_outcome != "succeeded"
            or verified.provider_call_id is None
            or verified.cost_ledger_id is None
            or verified.charged_micros_sgd is None
            or verified.settled_at is None
        ):
            raise SearchSourceVerificationError("accounting_unavailable")
    except SearchSourceVerificationError:
        raise PermissionError("search_receipt_terminal_settlement") from None
    return _TerminalSettlement(
        verified.cost_ledger_id,
        verified.charged_micros_sgd,
        verified.settled_at,
        verified.provider_call_id,
    )


def _terminal_int(row: Mapping[str, object], name: str) -> int:
    try:
        value = row[name]
    except KeyError:
        raise PermissionError("search_receipt_terminal_settlement") from None
    if type(value) is not int:
        raise PermissionError("search_receipt_terminal_settlement")
    return value


def _terminal_str(row: Mapping[str, object], name: str) -> str:
    try:
        value = row[name]
    except KeyError:
        raise PermissionError("search_receipt_terminal_settlement") from None
    if type(value) is not str:
        raise PermissionError("search_receipt_terminal_settlement")
    return value


def _insert_receipt_in_uow(db: UnitOfWorkProtocol, *, receipt: SearchReceipt) -> None:
    raw = canonical_bytes(receipt).decode("utf-8")
    result = db.exec_driver_sql(
        "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
        (search_receipt_key_for_turn(receipt.turn_id), raw, utc_storage(receipt.occurred_at)),
    )
    if result.rowcount != 1:
        raise SearchReceiptConflict("search_receipt_conflict")


def _select_setting(db: UnitOfWorkProtocol, key: str) -> str | None:
    row = db.exec_driver_sql(
        "SELECT value_json FROM runtime_settings WHERE key=?",
        (key,),
    ).fetchone()
    if row is None:
        return None
    if type(row[0]) is not str:
        raise PermissionError("search_receipt_binding")
    return row[0]


def search_receipt_key_for_turn(turn_id: UUID) -> str:
    if type(turn_id) is not UUID:
        raise TypeError("search receipt turn id must be an exact UUID")
    return f"{_RECEIPT_PREFIX}{turn_id}"


def parse_persisted_search_receipt(raw: object) -> SearchReceipt:
    return _parse_receipt(raw)


def _parse_receipt(raw: object) -> SearchReceipt:
    if type(raw) is not str:
        raise PermissionError("search_receipt_binding")
    try:
        return parse_contract_json(
            SearchReceipt,
            raw.encode("utf-8"),
            max_bytes=_RECEIPT_MAX_BYTES,
            require_canonical=True,
        )
    except (ContractParseError, UnicodeError, ValueError):
        raise PermissionError("search_receipt_binding") from None


def _same_contract(left: SearchRouteAuthorization, right: SearchRouteAuthorization) -> bool:
    return left == right and hmac.compare_digest(canonical_bytes(left), canonical_bytes(right))


def _trusted_now(clock: _Clock) -> datetime:
    value = clock.now()
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise TypeError("search receipt clock must return an aware datetime")
    return value.astimezone(UTC)
