from __future__ import annotations

import hmac
from dataclasses import dataclass
from datetime import UTC, datetime
from types import TracebackType
from typing import Literal, Protocol, Self
from uuid import UUID, uuid5

from tuntun_contracts.base import (
    Commitment,
    ContractParseError,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_contract_json,
)
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.search import (
    NormalizedSearchExcerpt,
    SearchAnswer,
    SearchReceipt,
    SearchRouteAuthorization,
)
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


class _AsyncUnitOfWorkContext(AsyncUnitOfWorkProtocol, Protocol):
    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool: ...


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


class SearchReceiptConflict(RuntimeError):
    """A turn already has different immutable controlled-search evidence."""


@dataclass(frozen=True, slots=True)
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


class ControlledSearchReceiptStore:
    """Persist one safe receipt for an authoritative controlled-search lifecycle."""

    def __init__(
        self,
        *,
        uow_factory: _AsyncUnitOfWorkFactory,
        routes: _SearchRoutes,
        clock: _Clock,
        commitment_root: bytes,
        commitment_key_id: str,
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
        self._commitment_root = commitment_root
        self._commitment_key_id = commitment_key_id

    @staticmethod
    def key_for_turn(turn_id: UUID) -> str:
        if type(turn_id) is not UUID:
            raise TypeError("search receipt turn id must be an exact UUID")
        return f"{_RECEIPT_PREFIX}{turn_id}"

    async def load_for_turn(self, turn_id: UUID) -> SearchReceipt | None:
        key = self.key_for_turn(turn_id)
        async with self._uow_factory() as uow:
            raw = await uow.run_sync(lambda db: _select_setting(db, key))
            await uow.rollback()
        if raw is None:
            return None
        return _parse_receipt(raw)

    async def record(self, draft: SearchReceiptDraft) -> SearchReceipt:
        if type(draft) is not SearchReceiptDraft:
            raise TypeError("search receipt draft must be exact")
        now = _trusted_now(self._clock)

        async with self._uow_factory() as uow:
            persisted_route = await self._routes.require_issued_in_uow(
                uow,
                draft.route.route_authorization_id,
            )
            if not _same_contract(persisted_route, draft.route):
                raise PermissionError("search_receipt_route_binding")
            _require_controlled_result_shape(draft, now)
            settlement = await uow.run_sync(
                lambda db: _require_terminal_settlement(db, persisted_route)
            )
            if now < settlement.settled_at:
                raise RuntimeError("search receipt clock moved backwards")
            receipt = self._build_receipt(draft, settlement)
            stored = await uow.run_sync(
                lambda db: _insert_or_require_same_receipt(
                    db,
                    key=self.key_for_turn(draft.route.turn_id),
                    receipt=receipt,
                    updated_at=settlement.settled_at,
                )
            )
            await uow.commit()
        return stored

    def _build_receipt(
        self,
        draft: SearchReceiptDraft,
        settlement: _TerminalSettlement,
    ) -> SearchReceipt:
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
            self._commitment_root,
            self._commitment_key_id,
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
                self._commitment_root,
                self._commitment_key_id,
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
) -> _TerminalSettlement:
    budget = db.exec_driver_sql(
        "SELECT request_id,attempt_id,category,provider,model,outcome,state,"
        "gateway_ordering_version,transport_phase,charged_micros_sgd,pricing_version,"
        "settled_at FROM budget_reservations WHERE id=?",
        (str(route.budget_reservation_id),),
    ).fetchone()
    expected_budget = (
        str(route.request_id),
        str(route.attempt_id),
        "web_search",
        route.provider,
        route.model,
    )
    if (
        budget is None
        or tuple(budget[:5]) != expected_budget
        or budget[5] not in {"allow", "allow_soft_warning"}
        or tuple(budget[6:9]) != ("settled", 1, "finished")
        or type(budget[9]) is not int
        or budget[9] < 0
        or budget[10] != route.pricing_version
        or type(budget[11]) is not str
    ):
        raise PermissionError("search_receipt_terminal_settlement")

    calls = db.exec_driver_sql(
        "SELECT request_id,attempt_id,authorization_id,budget_reservation_id,purpose,"
        "provider,model,category,outcome,gateway_ordering_version,transport_phase,"
        "request_hmac_key_id,request_hmac_b64,finished_at,provider_usage_json,"
        "provider_usage_receipt_key_id,provider_usage_receipt_hmac_b64 FROM provider_calls "
        "WHERE budget_reservation_id=?",
        (str(route.budget_reservation_id),),
    ).fetchall()
    expected_call = (
        str(route.request_id),
        str(route.attempt_id),
        str(route.route_authorization_id),
        str(route.budget_reservation_id),
        "web_search",
        route.provider,
        route.model,
        "web_search",
        "succeeded",
        1,
        "finished",
        route.request_commitment.key_id,
        route.request_commitment.value_b64,
    )
    if (
        len(calls) != 1
        or tuple(calls[0][:13]) != expected_call
        or type(calls[0][13]) is not str
        or any(type(value) is not str for value in calls[0][14:17])
    ):
        raise PermissionError("search_receipt_terminal_settlement")

    ledger = db.exec_driver_sql(
        "SELECT id,reservation_id,charged_micros_sgd,pricing_version,settled_at,"
        "provider_usage_receipt_json,provider_usage_receipt_key_id,"
        "provider_usage_receipt_hmac_b64,accounting_basis "
        "FROM cost_ledger WHERE reservation_id=?",
        (str(route.budget_reservation_id),),
    ).fetchall()
    if (
        len(ledger) != 1
        or ledger[0][1] != str(route.budget_reservation_id)
        or type(ledger[0][2]) is not int
        or ledger[0][2] != budget[9]
        or ledger[0][3] != route.pricing_version
        or ledger[0][4] != budget[11]
        or tuple(ledger[0][5:8]) != tuple(calls[0][14:17])
        or ledger[0][8] not in {"provider_reported_exact", "conservative_full_reservation"}
    ):
        raise PermissionError("search_receipt_terminal_settlement")
    try:
        ledger_id = UUID(str(ledger[0][0]))
        settled_at = parse_utc_storage(budget[11])
    except (TypeError, ValueError):
        raise PermissionError("search_receipt_terminal_settlement") from None
    return _TerminalSettlement(
        ledger_id=ledger_id,
        charged_micros_sgd=budget[9],
        settled_at=settled_at,
    )


def _insert_or_require_same_receipt(
    db: UnitOfWorkProtocol,
    *,
    key: str,
    receipt: SearchReceipt,
    updated_at: datetime,
) -> SearchReceipt:
    raw = canonical_bytes(receipt).decode("utf-8")
    db.exec_driver_sql(
        "INSERT OR IGNORE INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
        (key, raw, utc_storage(updated_at)),
    )
    persisted_raw = _select_setting(db, key)
    if persisted_raw is None:
        raise RuntimeError("search receipt persistence lost ownership")
    try:
        persisted = _parse_receipt(persisted_raw)
    except PermissionError:
        raise SearchReceiptConflict("search_receipt_conflict") from None
    if not hmac.compare_digest(persisted_raw, raw) or persisted != receipt:
        raise SearchReceiptConflict("search_receipt_conflict")
    return persisted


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
