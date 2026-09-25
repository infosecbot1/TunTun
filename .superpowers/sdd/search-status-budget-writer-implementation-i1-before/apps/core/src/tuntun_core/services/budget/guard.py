from __future__ import annotations

import json
from dataclasses import dataclass, fields
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Literal, Protocol, cast
from uuid import UUID, uuid4

import rfc8785
from tuntun_contracts.base import (
    Commitment,
    ContractModel,
    ContractParseError,
    canonical_bytes,
    parse_bounded_json_value,
    parse_contract_json,
)
from tuntun_contracts.budget import (
    MAX_CHARGE_MICROS_SGD,
    BudgetAccountingContext,
    BudgetReconciliationRequest,
    BudgetReservation,
    BudgetReservationRequest,
    BudgetSettlement,
    BudgetSettlementRequest,
    ProviderUsageReceiptV1,
    TransportProof,
    TtsUsageUnits,
)
from tuntun_core.services.budget.accounting import (
    BudgetAccountingUnavailable,
    select_monthly_commitments,
)
from tuntun_core.services.budget.evidence import (
    MAX_PRICING_SNAPSHOT_BYTES,
    BudgetEvidenceQuarantined,
    PricingSnapshotV1,
    SignedPricingSnapshot,
    parse_usage_units_json,
)
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.budget.pricing import PriceQuote, PriceTier, Pricing, checked_add
from tuntun_core.services.search.status_lifecycle import SearchOperationKey
from tuntun_core.services.search.status_writes import SearchStatusMutationPermit, _WorkerFacet
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

BudgetOutcome = Literal[
    "allow",
    "allow_soft_warning",
    "deny_hard_limit",
    "deny_unknown_price",
    "deny_cloud_egress_frozen",
]
DEFAULT_RESERVATION_EXPIRY_SECONDS = 900
MAX_RESERVATION_EXPIRY_SECONDS = 900

if TYPE_CHECKING:
    from tuntun_core.services.search.operation_handoff import _OperationHandoff, _Record


@dataclass(frozen=True, slots=True)
class _PreparedReservation:
    reservation_id: UUID
    request_json: bytes
    created_at: datetime
    expires_at: datetime
    pricing_json: bytes | None
    commitment_json: bytes | None


class _ReservationStatusWriter(Protocol):
    def bind_reservation_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        expected_revision: int,
        ownership: SearchStatusMutationPermit,
        reservation_id: UUID,
        recorded_at: datetime,
    ) -> int: ...

    def verify_bound_reservation_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        resulting_revision: int,
        reservation_id: UUID,
        recorded_at: datetime,
    ) -> None: ...


def _prepared_reservation_input(prepared: _PreparedReservation) -> bytes:
    if type(prepared) is not _PreparedReservation:
        raise PermissionError("budget_prepared_input_invalid")
    payload = rfc8785.dumps(
        {
            "version": "tuntun.budget-prepared.v1",
            "reservation_id": str(prepared.reservation_id),
            "request": prepared.request_json.decode("utf-8"),
            "created_at": utc_storage(prepared.created_at),
            "expires_at": utc_storage(prepared.expires_at),
            "quote_succeeded": prepared.pricing_json is not None,
            "pricing_snapshot": None
            if prepared.pricing_json is None
            else prepared.pricing_json.decode("utf-8"),
            "pricing_commitment": None
            if prepared.commitment_json is None
            else prepared.commitment_json.decode("utf-8"),
        }
    )
    _prepared_reservation_from_input(payload)
    return payload


def _prepared_reservation_from_input(payload: bytes) -> _PreparedReservation:
    try:
        if type(payload) is not bytes or not 1 <= len(payload) <= 1_048_576:
            raise ValueError("envelope")
        value = parse_bounded_json_value(
            payload, max_bytes=1_048_576, max_depth=4, max_containers=4, max_structure_tokens=64
        )
        if (
            type(value) is not dict
            or set(value)
            != {
                "version",
                "reservation_id",
                "request",
                "created_at",
                "expires_at",
                "quote_succeeded",
                "pricing_snapshot",
                "pricing_commitment",
            }
            or rfc8785.dumps(cast(Any, value)) != payload
            or value["version"] != "tuntun.budget-prepared.v1"
        ):
            raise ValueError("schema")
        for name in ("reservation_id", "request", "created_at", "expires_at"):
            if type(value[name]) is not str:
                raise ValueError("field type")
        identity = UUID(cast(str, value["reservation_id"]))
        if identity.int == 0 or str(identity) != value["reservation_id"]:
            raise ValueError("identity")
        request_json = cast(str, value["request"]).encode("utf-8")
        parse_contract_json(
            BudgetReservationRequest, request_json, max_bytes=16_384, require_canonical=True
        )
        created, expires = (
            parse_utc_storage(cast(str, value["created_at"])),
            parse_utc_storage(cast(str, value["expires_at"])),
        )
        if not timedelta(0) < expires - created <= timedelta(seconds=900):
            raise ValueError("expiry")
        success = value["quote_succeeded"]
        if type(success) is not bool:
            raise ValueError("quote outcome")
        pricing = commitment = None
        if success:
            if (
                type(value["pricing_snapshot"]) is not str
                or type(value["pricing_commitment"]) is not str
            ):
                raise ValueError("pricing type")
            pricing, commitment = (
                value["pricing_snapshot"].encode(),
                value["pricing_commitment"].encode(),
            )
            parsed = parse_contract_json(
                PricingSnapshotV1,
                pricing,
                max_bytes=MAX_PRICING_SNAPSHOT_BYTES,
                require_canonical=True,
            )
            quote_fields = {field.name: field.type for field in fields(PriceQuote)}
            if set(parsed.quote) != set(quote_fields):
                raise ValueError("quote fields")
            for name, annotation in quote_fields.items():
                if name == "tier_schedule":
                    continue
                expected_type = int if annotation in ("int", int) else str
                if type(parsed.quote[name]) is not expected_type:
                    raise ValueError("quote primitive")
            tiers = parsed.quote["tier_schedule"]
            if type(tiers) is not list or not tiers:
                raise ValueError("quote tiers")
            tier_fields = {field.name: field.type for field in fields(PriceTier)}
            for tier in tiers:
                if type(tier) is not dict or set(tier) != set(tier_fields):
                    raise ValueError("tier fields")
                for name, annotation in tier_fields.items():
                    expected_type = int if annotation in ("int", int) else str
                    if type(tier[name]) is not expected_type:
                        raise ValueError("tier primitive")
            PriceQuote.from_mapping(parsed.quote)
            parse_contract_json(Commitment, commitment, max_bytes=4096, require_canonical=True)
        elif value["pricing_snapshot"] is not None or value["pricing_commitment"] is not None:
            raise ValueError("absent quote")
        return _PreparedReservation(identity, request_json, created, expires, pricing, commitment)
    except (TypeError, ValueError, KeyError, ContractParseError) as error:
        raise PermissionError("budget_prepared_input_invalid") from error


class _ReservationNotSettleable(PermissionError):
    def __init__(self) -> None:
        super().__init__("reservation_not_settleable")


class _SentReservationRequiresSettlement(PermissionError):
    def __init__(self) -> None:
        super().__init__("sent_reservation_requires_settlement")


class BudgetTurnBindingV1(ContractModel):
    household_id: UUID
    turn_id: UUID
    request_id: UUID
    attempt_id: UUID


def _require_prepared_reservation_source(
    db: UnitOfWorkProtocol,
    *,
    prepared: _PreparedReservation,
    evidence: Any,
) -> BudgetReservation:
    """Compare represented immutable input; authenticate the actual stored pricing."""
    _prepared_reservation_input(prepared)
    request = parse_contract_json(
        BudgetReservationRequest, prepared.request_json, max_bytes=16_384, require_canonical=True
    )
    row = (
        db.exec_driver_sql(
            "SELECT * FROM budget_reservations WHERE id=?", (str(prepared.reservation_id),)
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise PermissionError("budget_reservation_source_missing")
    expected = {
        "id": str(prepared.reservation_id),
        "request_id": str(request.request_id),
        "attempt_id": str(request.attempt_id),
        "month_key": request.month_key,
        "category": request.category,
        "provider": request.provider,
        "model": request.model,
        "usage_ceiling_json": canonical_bytes(request.usage_ceiling).decode(),
        "created_at": utc_storage(prepared.created_at),
        "expires_at": utc_storage(prepared.expires_at),
    }
    if any(row[name] != value for name, value in expected.items()):
        raise PermissionError("budget_reservation_input_mismatch")
    raw_binding = db.exec_driver_sql(
        "SELECT value_json FROM runtime_settings WHERE key=?",
        (f"budget.turn.{prepared.reservation_id}",),
    ).scalar_one_or_none()
    binding = BudgetTurnBindingV1(
        household_id=request.household_id,
        turn_id=request.turn_id,
        request_id=request.request_id,
        attempt_id=request.attempt_id,
    )
    if raw_binding != canonical_bytes(binding).decode():
        raise PermissionError("budget_reservation_input_mismatch")
    commitment = None
    outcome = row["outcome"]
    if outcome in {"deny_unknown_price", "deny_cloud_egress_frozen"}:
        if outcome == "deny_unknown_price" and prepared.pricing_json is not None:
            raise PermissionError("budget_reservation_input_mismatch")
        if any(
            row[name] is not None
            for name in (
                "price_snapshot_json",
                "pricing_commitment_key_id",
                "pricing_commitment_hmac_b64",
                "primary_accounting_basis",
                "missing_evidence_policy",
                "pricing_version",
                "price_source_sha256",
                "fx_version",
                "fx_source_sha256",
            )
        ):
            raise PermissionError("budget_reservation_input_mismatch")
    else:
        if prepared.pricing_json is None or prepared.commitment_json is None:
            raise PermissionError("budget_reservation_input_mismatch")
        commitment = parse_contract_json(
            Commitment, prepared.commitment_json, max_bytes=4096, require_canonical=True
        )
        if (
            row["price_snapshot_json"] != prepared.pricing_json.decode()
            or row["pricing_commitment_key_id"] != commitment.key_id
            or row["pricing_commitment_hmac_b64"] != commitment.value_b64
        ):
            raise PermissionError("budget_reservation_input_mismatch")
        if outcome == "deny_hard_limit":
            evidence.require_denied_hard_limit_pricing_snapshot(row)
        elif outcome in {"allow", "allow_soft_warning"}:
            evidence.require_pricing_snapshot(row)
        else:
            raise PermissionError("budget_reservation_outcome_invalid")
    return BudgetReservation(
        reservation_id=prepared.reservation_id,
        request_id=request.request_id,
        attempt_id=request.attempt_id,
        outcome=outcome,
        amount_micros_sgd=row["reserved_micros_sgd"],
        pricing_commitment=commitment,
        pricing_version=row["pricing_version"],
        expires_at=prepared.expires_at,
    )


def require_recorded_budget_settlement(
    db: Any,
    request: BudgetSettlementRequest,
    evidence: Any,
) -> BudgetSettlement:
    """Read the existing settlement proof without policy reevaluation or mutation."""
    reservation = (
        db.exec_driver_sql(
            "SELECT * FROM budget_reservations WHERE id=? AND attempt_id=?",
            (str(request.reservation_id), str(request.attempt_id)),
        )
        .mappings()
        .one_or_none()
    )
    calls = (
        db.exec_driver_sql(
            "SELECT * FROM provider_calls WHERE budget_reservation_id=? AND attempt_id=?",
            (str(request.reservation_id), str(request.attempt_id)),
        )
        .mappings()
        .all()
    )
    ledger_rows = (
        db.exec_driver_sql(
            "SELECT * FROM cost_ledger WHERE reservation_id=?",
            (str(request.reservation_id),),
        )
        .mappings()
        .all()
    )
    if (
        reservation is None
        or reservation["state"] != "settled"
        or reservation["transport_phase"] != "finished"
        or reservation["outcome"] not in {"allow", "allow_soft_warning"}
        or reservation["gateway_ordering_version"] != 1
        or len(calls) != 1
        or len(ledger_rows) != 1
    ):
        raise PermissionError("budget_terminal_settlement_unproven")
    call = calls[0]
    ledger = ledger_rows[0]
    if (
        call["gateway_ordering_version"] != 1
        or call["transport_phase"] != "finished"
        or call["outcome"] not in {"succeeded", "failed", "cancelled", "ambiguous"}
        or call["finished_at"] is None
        or call["request_id"] != reservation["request_id"]
        or call["attempt_id"] != reservation["attempt_id"]
        or call["budget_reservation_id"] != reservation["id"]
        or call["provider"] != reservation["provider"]
        or call["model"] != reservation["model"]
        or call["category"] != reservation["category"]
    ):
        raise PermissionError("budget_terminal_settlement_unproven")
    snapshot = evidence.require_pricing_snapshot(reservation)
    try:
        settled_at = parse_utc_storage(str(reservation["settled_at"]))
        reconciled_at = parse_utc_storage(str(reservation["reconciled_at"]))
        ledger_settled_at = parse_utc_storage(str(ledger["settled_at"]))
        reserved = int(reservation["reserved_micros_sgd"])
        charged = int(reservation["charged_micros_sgd"])
        ledger_reserved = int(ledger["reserved_micros_sgd"])
        ledger_charged = int(ledger["charged_micros_sgd"])
        reservation_overrun = int(reservation["estimate_overrun"])
        ledger_overrun = int(ledger["estimate_overrun"])
        ledger_conservative = int(ledger["conservative_estimate_used"])
        ledger_hard_cap = int(ledger["hard_cap_exceeded"])
    except (TypeError, ValueError):
        raise PermissionError("budget_terminal_settlement_unproven") from None
    if (
        settled_at != ledger_settled_at
        or reconciled_at != settled_at
        or ledger["reservation_id"] != reservation["id"]
        or ledger["month_key"] != reservation["month_key"]
        or ledger_reserved != reserved
        or ledger_charged != charged
        or ledger["reservation_primary_accounting_basis"] != reservation["primary_accounting_basis"]
        or ledger["reservation_missing_evidence_policy"] != reservation["missing_evidence_policy"]
        or ledger["pricing_version"] != reservation["pricing_version"]
        or ledger["price_source_sha256"] != reservation["price_source_sha256"]
        or ledger["fx_version"] != reservation["fx_version"]
        or ledger["fx_source_sha256"] != reservation["fx_source_sha256"]
        or reservation_overrun not in {0, 1}
        or ledger_overrun not in {0, 1}
        or ledger_conservative not in {0, 1}
        or ledger_hard_cap not in {0, 1}
    ):
        raise PermissionError("budget_terminal_settlement_unproven")

    receipt_columns = (
        "provider_usage_json",
        "provider_usage_receipt_key_id",
        "provider_usage_receipt_hmac_b64",
    )
    if call["outcome"] == "succeeded":
        if any(call[name] is None for name in receipt_columns):
            raise PermissionError("budget_terminal_settlement_unproven")
        receipt = evidence.require_provider_usage_receipt(call, reservation, settled_at)
        actual = (
            reserved
            if receipt.accounting_basis == "conservative_full_reservation"
            else Pricing.amount_from_snapshot(snapshot, receipt.billable_usage)
        )
        conservative = receipt.accounting_basis == "conservative_full_reservation"
        expected_charged = max(reserved, actual) if conservative else actual
        expected_usage_json = evidence.canonical_usage(receipt.billable_usage)
        expected_receipt_json = evidence.canonical_receipt(receipt)
        expected_receipt_key = receipt.receipt_commitment.key_id
        expected_receipt_hmac = receipt.receipt_commitment.value_b64
        expected_accounting_basis = receipt.accounting_basis
    else:
        if any(call[name] is not None for name in receipt_columns):
            raise PermissionError("budget_terminal_settlement_unproven")
        conservative = True
        expected_charged = reserved
        expected_usage_json = "null"
        expected_receipt_json = None
        expected_receipt_key = None
        expected_receipt_hmac = None
        expected_accounting_basis = None
    expected_overrun = expected_charged > reserved
    if (
        charged != expected_charged
        or bool(ledger_conservative) is not conservative
        or bool(reservation_overrun) is not expected_overrun
        or bool(ledger_overrun) is not expected_overrun
        or ledger["usage_json"] != expected_usage_json
        or ledger["provider_usage_receipt_json"] != expected_receipt_json
        or ledger["provider_usage_receipt_key_id"] != expected_receipt_key
        or ledger["provider_usage_receipt_hmac_b64"] != expected_receipt_hmac
        or ledger["accounting_basis"] != expected_accounting_basis
    ):
        raise PermissionError("budget_terminal_settlement_unproven")
    return BudgetSettlement(
        reservation_id=request.reservation_id,
        charged_micros_sgd=charged,
        conservative_estimate_used=conservative,
        estimate_overrun=expected_overrun,
        cloud_egress_frozen=bool(ledger_hard_cap or ledger_overrun),
    )


class BudgetGuard:
    def __init__(
        self,
        uow_factory: Any,
        clock: Any,
        catalog: Any,
        reviews: Any,
        evidence: Any,
        hard_limit: int,
        soft_limit: int = 100_000_000,
        reservation_expiry_seconds: int = DEFAULT_RESERVATION_EXPIRY_SECONDS,
    ) -> None:
        if (
            type(reservation_expiry_seconds) is not int
            or not 1 <= reservation_expiry_seconds <= MAX_RESERVATION_EXPIRY_SECONDS
        ):
            raise ValueError("reservation_expiry_seconds must be between 1 and 900")
        self._uow_factory = uow_factory
        self._clock = clock
        self._catalog = catalog
        self._reviews = reviews
        self._pricing = Pricing(catalog, clock)
        self._evidence = evidence
        self._hard_limit = hard_limit
        self._soft_limit = soft_limit
        self._reservation_expiry = timedelta(seconds=reservation_expiry_seconds)

    _prepared_reservation_input = staticmethod(_prepared_reservation_input)
    _prepared_reservation_from_input = staticmethod(_prepared_reservation_from_input)

    def _prepare_reservation(
        self, request: BudgetReservationRequest, *, reservation_id: UUID
    ) -> _PreparedReservation:
        now = self._clock.now()
        if request.month_key != singapore_month_key(now):
            raise PermissionError("budget_month_mismatch")
        if request.category not in {"stt", "llm", "tts", "web_search"}:
            raise PermissionError("budget_category_not_activated")
        try:
            quote = self._pricing.quote(request.provider, request.model, request.usage_ceiling)
            snapshot = self._evidence.issue_pricing_snapshot(request, quote)
        except (BudgetEvidenceQuarantined, PermissionError, ValueError, OverflowError):
            snapshot = None
        prepared = _PreparedReservation(
            reservation_id,
            canonical_bytes(request),
            now,
            now + self._reservation_expiry,
            None if snapshot is None else snapshot.canonical_json.encode(),
            None if snapshot is None else canonical_bytes(snapshot.commitment),
        )
        _prepared_reservation_input(prepared)
        return prepared

    async def _reserve_search(
        self,
        prepared: _PreparedReservation,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        ownership: SearchStatusMutationPermit,
        status: _WorkerFacet,
        status_repository: _ReservationStatusWriter,
    ) -> BudgetReservation:
        handoff.check(record)
        if (
            type(ownership) is not SearchStatusMutationPermit
            or ownership._event != "bind_reservation"
            or ownership._owner_kind != "body"
            or ownership._sources.reservation_id != prepared.reservation_id
            or ownership._reservation_input != _prepared_reservation_input(prepared)
            or ownership._key is None
        ):
            raise PermissionError("budget_reservation_ownership_mismatch")
        request = parse_contract_json(
            BudgetReservationRequest,
            prepared.request_json,
            max_bytes=16_384,
            require_canonical=True,
        )
        if (
            request.category != "web_search"
            or request.household_id != ownership._key.household_id
            or request.turn_id != ownership._turn_id
        ):
            raise PermissionError("budget_reservation_ownership_mismatch")

        def write(db: UnitOfWorkProtocol) -> BudgetReservation:
            status.claim(ownership, db)
            result = self._reserve_prepared_in_uow(db, prepared=prepared)
            assert ownership._key is not None
            status_repository.bind_reservation_in_uow(
                db,
                key=ownership._key,
                expected_revision=ownership._expected_revision,
                ownership=ownership,
                reservation_id=prepared.reservation_id,
                recorded_at=prepared.created_at,
            )
            return result

        original = self._uow_factory()
        primary: BaseException | None = None
        bound = entered = False
        result: BudgetReservation | None = None
        acknowledgment = "unclaimed"
        try:
            await original.__aenter__()
            entered = True
            handoff.status_bind_transaction(record, ownership, original)
            bound = True
            result = await original.run_sync(write)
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
                        BaseException.add_note(
                            primary, "search reservation original exit also failed"
                        )
                outcome = original.transaction_outcome
                if outcome is None or not outcome.exit_complete:
                    try:
                        await original.aclose()
                    except BaseException as error:
                        if primary is None:
                            primary = error
                        else:
                            BaseException.add_note(
                                primary, "search reservation original close also failed"
                            )
            if bound:
                try:
                    acknowledgment = handoff.status_acknowledge(record, ownership)
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        BaseException.add_note(
                            primary, "search reservation acknowledgment also failed"
                        )
        if primary is not None:
            raise primary
        if acknowledgment != "committed" or result is None:
            raise PermissionError("search_reservation_pending_recovery")
        return result

    def _prepared_finance(
        self,
        prepared: _PreparedReservation,
    ) -> tuple[BudgetReservationRequest, PriceQuote | None, SignedPricingSnapshot | None]:
        request = parse_contract_json(
            BudgetReservationRequest,
            prepared.request_json,
            max_bytes=16_384,
            require_canonical=True,
        )
        if prepared.pricing_json is None:
            return request, None, None
        parsed = parse_contract_json(
            PricingSnapshotV1,
            prepared.pricing_json,
            max_bytes=MAX_PRICING_SNAPSHOT_BYTES,
            require_canonical=True,
        )
        assert prepared.commitment_json is not None
        commitment = parse_contract_json(
            Commitment, prepared.commitment_json, max_bytes=4096, require_canonical=True
        )
        quote = PriceQuote.from_mapping(parsed.quote)
        row = {
            "request_id": str(request.request_id),
            "attempt_id": str(request.attempt_id),
            "provider": request.provider,
            "model": request.model,
            "category": request.category,
            "usage_ceiling_json": canonical_bytes(request.usage_ceiling).decode(),
            "price_snapshot_json": prepared.pricing_json.decode(),
            "pricing_commitment_key_id": commitment.key_id,
            "pricing_commitment_hmac_b64": commitment.value_b64,
            "reserved_micros_sgd": quote.amount_micros_sgd,
        }
        for name in (
            "primary_accounting_basis",
            "missing_evidence_policy",
            "pricing_version",
            "price_source_sha256",
            "fx_version",
            "fx_source_sha256",
        ):
            row[name] = getattr(quote, name)
        verified = self._evidence.require_pricing_snapshot(row)
        if verified.amount_micros_sgd != Pricing.amount_from_snapshot(
            verified, request.usage_ceiling
        ):
            raise PermissionError("budget_pricing_snapshot_invalid")
        return request, verified, SignedPricingSnapshot(prepared.pricing_json.decode(), commitment)

    async def _read_committed_search_reservation(
        self,
        prepared: _PreparedReservation,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        ownership: SearchStatusMutationPermit,
        status_repository: _ReservationStatusWriter,
    ) -> BudgetReservation:
        retained, outcome = handoff._status_reservation_attempt(record)
        if (
            retained is not ownership
            or outcome != "committed"
            or ownership._key is None
            or ownership._reservation_input != _prepared_reservation_input(prepared)
        ):
            raise PermissionError("budget_reservation_ownership_mismatch")

        def read(db: UnitOfWorkProtocol) -> BudgetReservation:
            assert ownership._key is not None
            status_repository.verify_bound_reservation_in_uow(
                db,
                key=ownership._key,
                resulting_revision=ownership._expected_revision + 1,
                reservation_id=prepared.reservation_id,
                recorded_at=prepared.created_at,
            )
            return _require_prepared_reservation_source(
                db, prepared=prepared, evidence=self._evidence
            )

        original = self._uow_factory()
        primary: BaseException | None = None
        entered = False
        result: BudgetReservation | None = None
        try:
            await original.__aenter__()
            entered = True
            result = await original.run_sync(read)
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
                        BaseException.add_note(primary, "search reservation read exit also failed")
                observed = original.transaction_outcome
                if observed is None or not observed.exit_complete:
                    try:
                        await original.aclose()
                    except BaseException as error:
                        if primary is None:
                            primary = error
                        else:
                            BaseException.add_note(
                                primary, "search reservation read close also failed"
                            )
        if primary is not None:
            raise primary
        observed = original.transaction_outcome
        if observed is None or not observed.exit_complete or result is None:
            raise PermissionError("search_reservation_read_incomplete")
        retained, outcome = handoff._status_reservation_attempt(record)
        if retained is not ownership or outcome != "committed":
            raise PermissionError("budget_reservation_ownership_mismatch")
        return result

    async def reserve(self, request: BudgetReservationRequest) -> BudgetReservation:
        if request.category == "web_search":
            raise PermissionError("owned_search_reservation_required")
        prepared = self._prepare_reservation(request, reservation_id=uuid4())
        async with self._uow_factory() as uow:
            result = await uow.run_sync(
                lambda db: self._reserve_prepared_in_uow(db, prepared=prepared)
            )
            await uow.commit()
        return cast(BudgetReservation, result)

    def _reserve_prepared_in_uow(
        self, db: UnitOfWorkProtocol, *, prepared: _PreparedReservation
    ) -> BudgetReservation:
        _prepared_reservation_input(prepared)
        request, quote, snapshot = self._prepared_finance(prepared)
        now, expires_at, reservation_id = (
            prepared.created_at,
            prepared.expires_at,
            prepared.reservation_id,
        )
        live_now = self._clock.now()
        if request.month_key != singapore_month_key(live_now):
            raise PermissionError("budget_month_mismatch")
        if not now <= live_now < expires_at:
            raise PermissionError("budget_reservation_expired_or_future")
        purpose = {
            "stt": "cloud_stt",
            "llm": "cloud_reasoning",
            "tts": "cloud_tts",
            "web_search": "web_search",
        }.get(request.category)
        if purpose is None:
            raise PermissionError("budget_category_not_activated")
        self._reviews.require_current(db, request.provider, request.model, purpose, live_now)
        freeze_key = f"budget.cloud_egress_freeze.{request.month_key}"
        frozen = (
            db.exec_driver_sql(
                "SELECT 1 FROM runtime_settings WHERE key=?",
                (freeze_key,),
            ).fetchone()
            is not None
        )
        total = select_monthly_commitments(db, month_key=request.month_key).committed_micros_sgd
        authoritative = 0 if quote is None else quote.amount_micros_sgd
        if not 0 <= authoritative <= MAX_CHARGE_MICROS_SGD:
            raise OverflowError("budget_arithmetic_out_of_bounds")
        projected = checked_add(total, authoritative)
        warning_key = f"budget.soft_warning.{request.month_key}"
        warned = (
            db.exec_driver_sql(
                "SELECT 1 FROM runtime_settings WHERE key=?",
                (warning_key,),
            ).fetchone()
            is not None
        )
        outcome: BudgetOutcome = (
            "deny_cloud_egress_frozen"
            if frozen
            else "deny_unknown_price"
            if quote is None
            else "deny_hard_limit"
            if projected > self._hard_limit
            else "allow_soft_warning"
            if projected > self._soft_limit and not warned
            else "allow"
        )
        state = "reserved" if outcome in {"allow", "allow_soft_warning"} else "denied"
        reserved = authoritative if state == "reserved" else 0
        persisted_snapshot = (
            None if outcome in {"deny_unknown_price", "deny_cloud_egress_frozen"} else snapshot
        )
        if persisted_snapshot is None:
            snapshot_json = None
            primary_accounting_basis = None
            missing_evidence_policy = None
            pricing_version = None
            price_source_sha256 = None
            fx_version = None
            fx_source_sha256 = None
            pricing_commitment_key_id = None
            pricing_commitment_hmac_b64 = None
        else:
            if quote is None:
                raise PermissionError("budget_pricing_snapshot_invalid")
            snapshot_json = persisted_snapshot.canonical_json
            primary_accounting_basis = quote.primary_accounting_basis
            missing_evidence_policy = quote.missing_evidence_policy
            pricing_version = quote.pricing_version
            price_source_sha256 = quote.price_source_sha256
            fx_version = quote.fx_version
            fx_source_sha256 = quote.fx_source_sha256
            pricing_commitment_key_id = persisted_snapshot.commitment.key_id
            pricing_commitment_hmac_b64 = persisted_snapshot.commitment.value_b64
        reservation_insert = db.exec_driver_sql(
            "INSERT INTO budget_reservations "
            "(id,request_id,attempt_id,month_key,category,provider,model,outcome,"
            "usage_ceiling_json,reserved_micros_sgd,charged_micros_sgd,"
            "price_snapshot_json,primary_accounting_basis,missing_evidence_policy,"
            "pricing_version,price_source_sha256,fx_version,fx_source_sha256,"
            "pricing_commitment_key_id,pricing_commitment_hmac_b64,estimate_overrun,"
            "state,gateway_ordering_version,transport_phase,created_at,expires_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0,?,1,'not_claimed',?,?)",
            (
                str(reservation_id),
                str(request.request_id),
                str(request.attempt_id),
                request.month_key,
                request.category,
                request.provider,
                request.model,
                outcome,
                rfc8785.dumps(request.usage_ceiling.model_dump(mode="json")).decode("utf-8"),
                reserved,
                None,
                snapshot_json,
                primary_accounting_basis,
                missing_evidence_policy,
                pricing_version,
                price_source_sha256,
                fx_version,
                fx_source_sha256,
                pricing_commitment_key_id,
                pricing_commitment_hmac_b64,
                state,
                utc_storage(now),
                utc_storage(expires_at),
            ),
        )
        if reservation_insert.rowcount != 1:
            raise PermissionError("budget_reservation_insert_failed")
        mapping = canonical_bytes(
            BudgetTurnBindingV1(
                household_id=request.household_id,
                turn_id=request.turn_id,
                request_id=request.request_id,
                attempt_id=request.attempt_id,
            )
        ).decode("utf-8")
        binding_insert = db.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (f"budget.turn.{reservation_id}", mapping, utc_storage(now)),
        )
        if binding_insert.rowcount != 1:
            raise PermissionError("budget_turn_binding_insert_failed")
        if outcome == "allow_soft_warning":
            warning_insert = db.exec_driver_sql(
                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
                (warning_key, '{"emitted":true}', utc_storage(now)),
            )
            if warning_insert.rowcount != 1:
                raise PermissionError("budget_soft_warning_insert_failed")
        return BudgetReservation(
            reservation_id=reservation_id,
            request_id=request.request_id,
            attempt_id=request.attempt_id,
            outcome=outcome,
            amount_micros_sgd=reserved,
            pricing_commitment=None
            if persisted_snapshot is None
            else persisted_snapshot.commitment,
            pricing_version=pricing_version,
            expires_at=expires_at,
        )

    async def require_accounting_context(
        self,
        route: Any,
        consumption: Any,
    ) -> BudgetAccountingContext:
        async with self._uow_factory() as uow:

            def require(db: Any) -> BudgetAccountingContext:
                row = (
                    db.exec_driver_sql(
                        "SELECT * FROM budget_reservations WHERE id=?",
                        (str(route.budget_reservation_id),),
                    )
                    .mappings()
                    .one_or_none()
                )
                expected_category = cast(
                    Literal["stt", "llm", "tts", "web_search"] | None,
                    {
                        "cloud_stt": "stt",
                        "cloud_reasoning": "llm",
                        "cloud_tts": "tts",
                        "web_search": "web_search",
                    }.get(route.purpose),
                )
                if row is None or expected_category is None:
                    raise PermissionError("budget_accounting_context_missing")
                if (
                    row["request_id"] != str(route.request_id)
                    or row["attempt_id"] != str(route.attempt_id)
                    or row["provider"] != route.provider
                    or row["model"] != route.model
                    or row["category"] != expected_category
                    or row["state"] != "sent"
                    or row["transport_phase"] != "marked_sent"
                    or consumption.request_id != route.request_id
                    or consumption.attempt_id != route.attempt_id
                    or consumption.provider != route.provider
                    or consumption.model != route.model
                    or consumption.purpose != route.purpose
                ):
                    raise PermissionError("budget_accounting_context_binding_mismatch")
                quote = self._evidence.require_pricing_snapshot(row)
                usage = parse_usage_units_json(row["usage_ceiling_json"])
                if isinstance(usage, TtsUsageUnits) and (
                    consumption.input_units != usage.characters
                    or route.max_input_units != usage.characters
                ):
                    raise PermissionError("tts_request_character_binding_mismatch")
                return BudgetAccountingContext(
                    category=expected_category,
                    usage_ceiling=usage,
                    primary_accounting_basis=quote.primary_accounting_basis,
                    missing_evidence_policy=quote.missing_evidence_policy,
                )

            result = await uow.run_sync(require)
            await uow.rollback()
            return cast(BudgetAccountingContext, result)

    async def mark_sent(self, reservation_id: UUID, attempt_id: UUID) -> None:
        now = self._clock.now()

        def mark_pair(db: Any) -> None:
            reservation_month = db.exec_driver_sql(
                "SELECT month_key FROM budget_reservations WHERE id=? AND attempt_id=?",
                (str(reservation_id), str(attempt_id)),
            ).fetchone()
            if reservation_month is None:
                raise PermissionError("reservation_not_markable_sent")
            frozen = db.exec_driver_sql(
                "SELECT 1 FROM runtime_settings WHERE key=?",
                (f"budget.cloud_egress_freeze.{reservation_month[0]}",),
            ).fetchone()
            if frozen is not None:
                raise PermissionError("budget_cloud_egress_frozen")
            call = db.exec_driver_sql(
                "SELECT id,provider_usage_json,provider_usage_receipt_key_id,"
                "provider_usage_receipt_hmac_b64 FROM provider_calls "
                "WHERE budget_reservation_id=? AND attempt_id=? "
                "AND gateway_ordering_version=1 AND transport_phase='claim_begun' "
                "AND outcome='started'",
                (str(reservation_id), str(attempt_id)),
            ).fetchone()
            if call is None or any(value is not None for value in call[1:]):
                raise PermissionError("provider_claim_proof_missing")
            reservation = db.exec_driver_sql(
                "UPDATE budget_reservations SET state='sent',transport_phase='marked_sent' "
                "WHERE id=? AND attempt_id=? AND state='reserved' AND expires_at>? "
                "AND gateway_ordering_version=1 AND transport_phase='claim_begun'",
                (str(reservation_id), str(attempt_id), utc_storage(now)),
            )
            if reservation.rowcount != 1:
                raise PermissionError("reservation_not_markable_sent")
            provider = db.exec_driver_sql(
                "UPDATE provider_calls SET transport_phase='marked_sent' WHERE id=? "
                "AND budget_reservation_id=? AND attempt_id=? AND outcome='started' "
                "AND gateway_ordering_version=1 AND transport_phase='claim_begun'",
                (call[0], str(reservation_id), str(attempt_id)),
            )
            if provider.rowcount != 1:
                raise PermissionError("provider_claim_phase_race")

        async with self._uow_factory() as uow:
            await uow.run_sync(mark_pair)
            await uow.commit()

    @staticmethod
    def _record_freeze(
        db: Any,
        *,
        month_key: str,
        reason: str,
        total: int | None,
        hard_limit: int,
        reservation_id: UUID,
        now: datetime,
    ) -> None:
        payload = json.dumps(
            {
                "reason_code": reason,
                "month_key": month_key,
                "overage_known": total is not None,
                "effective_micros_sgd": total,
                "hard_limit_micros_sgd": hard_limit,
                "reservation_id": str(reservation_id),
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        freeze_key = f"budget.cloud_egress_freeze.{month_key}"
        freeze_insert = db.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) "
            "VALUES(?,?,1,?) ON CONFLICT(key) DO NOTHING",
            (freeze_key, payload, utc_storage(now)),
        )
        if freeze_insert.rowcount != 1:
            freeze_exists = db.exec_driver_sql(
                "SELECT 1 FROM runtime_settings WHERE key=?",
                (freeze_key,),
            ).fetchone()
            if freeze_exists is None:
                raise PermissionError("budget_cloud_egress_freeze_insert_failed")

        alert_key = f"budget.owner_alert.{month_key}.{reservation_id}"
        alert_insert = db.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) "
            "VALUES(?,?,1,?) ON CONFLICT(key) DO NOTHING",
            (alert_key, payload, utc_storage(now)),
        )
        if alert_insert.rowcount != 1:
            existing_alert = db.exec_driver_sql(
                "SELECT value_json FROM runtime_settings WHERE key=?",
                (alert_key,),
            ).fetchone()
            if existing_alert is None or existing_alert[0] != payload:
                raise PermissionError("budget_owner_alert_insert_failed")

    async def freeze_evidence_quarantine(
        self,
        request: BudgetSettlementRequest,
        now: datetime,
        reason: str,
    ) -> None:
        async with self._uow_factory() as uow:

            def freeze(db: Any) -> None:
                row = db.exec_driver_sql(
                    "SELECT month_key FROM budget_reservations WHERE id=? AND attempt_id=?",
                    (str(request.reservation_id), str(request.attempt_id)),
                ).fetchone()
                if row is not None:
                    self._record_freeze(
                        db,
                        month_key=row[0],
                        reason=reason,
                        total=None,
                        hard_limit=self._hard_limit,
                        reservation_id=request.reservation_id,
                        now=now,
                    )

            await uow.run_sync(freeze)
            await uow.commit()

    def settle_in_transaction(
        self,
        db: Any,
        request: BudgetSettlementRequest,
        now: datetime,
    ) -> BudgetSettlement:
        reservation = (
            db.exec_driver_sql(
                "SELECT * FROM budget_reservations WHERE id=? AND attempt_id=?",
                (str(request.reservation_id), str(request.attempt_id)),
            )
            .mappings()
            .one_or_none()
        )
        if (
            reservation is None
            or reservation["state"] not in {"reserved", "sent"}
            or reservation["outcome"] not in {"allow", "allow_soft_warning"}
        ):
            raise _ReservationNotSettleable()
        snapshot = self._evidence.require_pricing_snapshot(reservation)
        calls = (
            db.exec_driver_sql(
                "SELECT * FROM provider_calls WHERE budget_reservation_id=? AND attempt_id=?",
                (str(request.reservation_id), str(request.attempt_id)),
            )
            .mappings()
            .all()
        )
        if reservation["gateway_ordering_version"] != 1 or len(calls) > 1:
            raise PermissionError("budget_transport_proof_quarantined")
        call = None if not calls else calls[0]
        receipt: ProviderUsageReceiptV1 | None = None
        force_conservative = False
        receipt_columns = (
            "provider_usage_json",
            "provider_usage_receipt_key_id",
            "provider_usage_receipt_hmac_b64",
        )
        if call is None:
            if (
                reservation["state"] == "reserved"
                and reservation["transport_phase"] == "not_claimed"
            ):
                raise PermissionError("proven_unsent_requires_release")
            raise PermissionError("budget_transport_proof_quarantined")
        if (
            call["gateway_ordering_version"] != 1
            or call["request_id"] != reservation["request_id"]
            or call["attempt_id"] != reservation["attempt_id"]
            or call["budget_reservation_id"] != reservation["id"]
            or call["provider"] != reservation["provider"]
            or call["model"] != reservation["model"]
            or call["category"] != reservation["category"]
        ):
            raise PermissionError("budget_transport_proof_quarantined")
        if call["outcome"] == "started":
            if (
                reservation["state"] == "reserved"
                and reservation["transport_phase"] == "claim_begun"
                and call["transport_phase"] == "claim_begun"
                and all(call[name] is None for name in receipt_columns)
            ):
                raise PermissionError("proven_unsent_requires_release")
            if (
                reservation["state"] != "sent"
                or call["transport_phase"] != reservation["transport_phase"]
                or call["transport_phase"] not in {"marked_sent", "network_invocation_starting"}
                or any(call[name] is not None for name in receipt_columns)
            ):
                raise PermissionError("budget_transport_proof_quarantined")
            force_conservative = True
            closed = db.exec_driver_sql(
                "UPDATE provider_calls SET outcome='ambiguous',"
                "transport_phase='finished',finished_at=? "
                "WHERE id=? AND outcome='started' AND gateway_ordering_version=1 "
                "AND transport_phase=?",
                (utc_storage(now), call["id"], call["transport_phase"]),
            )
            if closed.rowcount != 1:
                raise PermissionError("budget_transport_proof_quarantined")
        elif (
            call["outcome"] not in {"succeeded", "failed", "cancelled", "ambiguous"}
            or call["transport_phase"] != "finished"
            or call["finished_at"] is None
            or reservation["transport_phase"] != "finished"
        ):
            raise PermissionError("budget_transport_proof_quarantined")
        else:
            force_conservative = call["outcome"] != "succeeded"
            present = tuple(call[name] is not None for name in receipt_columns)
            if len(set(present)) != 1:
                raise BudgetEvidenceQuarantined("provider_usage_partial_unknown_overage")
            if call["outcome"] != "succeeded" and any(present):
                raise PermissionError("budget_transport_proof_quarantined")
            if call["outcome"] == "succeeded" and all(present):
                receipt = self._evidence.require_provider_usage_receipt(call, reservation, now)
            elif call["outcome"] == "succeeded":
                raise BudgetEvidenceQuarantined("provider_usage_missing_unknown_overage")
        receipt_is_full_reservation = (
            receipt is not None and receipt.accounting_basis == "conservative_full_reservation"
        )
        reserved = int(reservation["reserved_micros_sgd"])
        if receipt is None:
            actual: int | None = None
        elif receipt_is_full_reservation:
            actual = reserved
        else:
            actual = self._pricing.amount_from_snapshot(snapshot, receipt.billable_usage)
        conservative = force_conservative or actual is None or receipt_is_full_reservation
        if conservative:
            charged = max(reserved, 0 if actual is None else actual)
        elif actual is None:
            raise BudgetEvidenceQuarantined("provider_usage_missing_unknown_overage")
        else:
            charged = actual
        if not 0 <= charged <= MAX_CHARGE_MICROS_SGD:
            raise BudgetEvidenceQuarantined("provider_usage_out_of_range_unknown_overage")
        try:
            other_commitments = select_monthly_commitments(
                db,
                month_key=reservation["month_key"],
                exclude_reservation_id=request.reservation_id,
            )
        except BudgetAccountingUnavailable as error:
            reason = (
                "budget_total_missing_unknown_overage"
                if str(error) == "budget_terminal_amount_missing"
                else "budget_total_invalid_unknown_overage"
            )
            raise BudgetEvidenceQuarantined(reason) from error
        monthly_after = checked_add(charged, other_commitments.committed_micros_sgd)
        estimate_overrun = charged > reserved
        hard_cap_exceeded = monthly_after > self._hard_limit
        freeze_reason = (
            "hard_cap_actual_exceeded"
            if hard_cap_exceeded
            else "estimate_overrun"
            if estimate_overrun
            else None
        )
        changed = db.exec_driver_sql(
            "UPDATE budget_reservations SET state='settled',transport_phase='finished',"
            "charged_micros_sgd=?,estimate_overrun=?,settled_at=?,reconciled_at=? "
            "WHERE id=? AND attempt_id=? AND state IN ('reserved','sent')",
            (
                charged,
                int(estimate_overrun),
                utc_storage(now),
                utc_storage(now),
                str(request.reservation_id),
                str(request.attempt_id),
            ),
        )
        if changed.rowcount != 1:
            raise _ReservationNotSettleable()
        usage_json = (
            "null" if receipt is None else self._evidence.canonical_usage(receipt.billable_usage)
        )
        receipt_json = None if receipt is None else self._evidence.canonical_receipt(receipt)
        receipt_key = None if receipt is None else receipt.receipt_commitment.key_id
        receipt_hmac = None if receipt is None else receipt.receipt_commitment.value_b64
        ledger_insert = db.exec_driver_sql(
            "INSERT INTO cost_ledger "
            "(id,reservation_id,month_key,reserved_micros_sgd,charged_micros_sgd,"
            "usage_json,provider_usage_receipt_json,provider_usage_receipt_key_id,"
            "provider_usage_receipt_hmac_b64,accounting_basis,"
            "reservation_primary_accounting_basis,reservation_missing_evidence_policy,"
            "conservative_estimate_used,estimate_overrun,hard_cap_exceeded,"
            "pricing_version,price_source_sha256,fx_version,fx_source_sha256,settled_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(uuid4()),
                str(request.reservation_id),
                reservation["month_key"],
                reserved,
                charged,
                usage_json,
                receipt_json,
                receipt_key,
                receipt_hmac,
                None if receipt is None else receipt.accounting_basis,
                reservation["primary_accounting_basis"],
                reservation["missing_evidence_policy"],
                int(conservative),
                int(estimate_overrun),
                int(hard_cap_exceeded),
                reservation["pricing_version"],
                reservation["price_source_sha256"],
                reservation["fx_version"],
                reservation["fx_source_sha256"],
                utc_storage(now),
            ),
        )
        if ledger_insert.rowcount != 1:
            raise PermissionError("budget_ledger_insert_failed")
        if freeze_reason is not None:
            self._record_freeze(
                db,
                month_key=reservation["month_key"],
                reason=freeze_reason,
                total=monthly_after,
                hard_limit=self._hard_limit,
                reservation_id=request.reservation_id,
                now=now,
            )
        return BudgetSettlement(
            reservation_id=request.reservation_id,
            charged_micros_sgd=charged,
            conservative_estimate_used=conservative,
            estimate_overrun=estimate_overrun,
            cloud_egress_frozen=freeze_reason is not None,
        )

    def require_releasable_in_transaction(
        self,
        db: Any,
        request: BudgetSettlementRequest,
    ) -> str:
        reservation = (
            db.exec_driver_sql(
                "SELECT * FROM budget_reservations WHERE id=? AND attempt_id=?",
                (str(request.reservation_id), str(request.attempt_id)),
            )
            .mappings()
            .one_or_none()
        )
        calls = (
            db.exec_driver_sql(
                "SELECT * FROM provider_calls WHERE budget_reservation_id=? AND attempt_id=?",
                (str(request.reservation_id), str(request.attempt_id)),
            )
            .mappings()
            .all()
        )
        ledger_count = db.exec_driver_sql(
            "SELECT count(*) FROM cost_ledger WHERE reservation_id=?",
            (str(request.reservation_id),),
        ).scalar_one()
        if (
            reservation is None
            or reservation["state"] != "reserved"
            or reservation["transport_phase"] != "claim_begun"
            or reservation["outcome"] not in {"allow", "allow_soft_warning"}
            or reservation["gateway_ordering_version"] != 1
            or reservation["charged_micros_sgd"] is not None
            or reservation["settled_at"] is not None
            or reservation["reconciled_at"] is not None
            or len(calls) != 1
            or ledger_count != 0
        ):
            raise RuntimeError("provider_budget_reservation_release_unproven")
        call = calls[0]
        if (
            call["outcome"] != "started"
            or call["transport_phase"] != "claim_begun"
            or call["finished_at"] is not None
            or call["gateway_ordering_version"] != 1
            or call["request_id"] != reservation["request_id"]
            or call["attempt_id"] != reservation["attempt_id"]
            or call["budget_reservation_id"] != reservation["id"]
            or call["provider"] != reservation["provider"]
            or call["model"] != reservation["model"]
            or call["category"] != reservation["category"]
            or any(
                call[name] is not None
                for name in (
                    "provider_usage_json",
                    "provider_usage_receipt_key_id",
                    "provider_usage_receipt_hmac_b64",
                )
            )
        ):
            raise RuntimeError("provider_budget_reservation_release_unproven")
        self._evidence.require_pricing_snapshot(reservation)
        return str(call["id"])

    def require_settlement_in_transaction(
        self,
        db: Any,
        request: BudgetSettlementRequest,
    ) -> BudgetSettlement:
        return require_recorded_budget_settlement(db, request, self._evidence)

    def require_released_in_transaction(
        self,
        db: Any,
        request: BudgetSettlementRequest,
    ) -> None:
        reservation = (
            db.exec_driver_sql(
                "SELECT * FROM budget_reservations WHERE id=? AND attempt_id=?",
                (str(request.reservation_id), str(request.attempt_id)),
            )
            .mappings()
            .one_or_none()
        )
        calls = (
            db.exec_driver_sql(
                "SELECT * FROM provider_calls WHERE budget_reservation_id=? AND attempt_id=?",
                (str(request.reservation_id), str(request.attempt_id)),
            )
            .mappings()
            .all()
        )
        ledger_count = db.exec_driver_sql(
            "SELECT count(*) FROM cost_ledger WHERE reservation_id=?",
            (str(request.reservation_id),),
        ).scalar_one()
        if (
            reservation is None
            or reservation["state"] != "released"
            or reservation["transport_phase"] != "finished"
            or reservation["outcome"] not in {"allow", "allow_soft_warning"}
            or reservation["gateway_ordering_version"] != 1
            or reservation["charged_micros_sgd"] is not None
            or reservation["settled_at"] is not None
            or reservation["reconciled_at"] is None
            or len(calls) != 1
            or ledger_count != 0
        ):
            raise PermissionError("budget_terminal_release_unproven")
        call = calls[0]
        if (
            call["outcome"] != "cancelled"
            or call["transport_phase"] != "finished"
            or call["finished_at"] != reservation["reconciled_at"]
            or call["gateway_ordering_version"] != 1
            or call["request_id"] != reservation["request_id"]
            or call["attempt_id"] != reservation["attempt_id"]
            or call["budget_reservation_id"] != reservation["id"]
            or call["provider"] != reservation["provider"]
            or call["model"] != reservation["model"]
            or call["category"] != reservation["category"]
            or any(
                call[name] is not None
                for name in (
                    "provider_usage_json",
                    "provider_usage_receipt_key_id",
                    "provider_usage_receipt_hmac_b64",
                )
            )
        ):
            raise PermissionError("budget_terminal_release_unproven")
        self._evidence.require_pricing_snapshot(reservation)

    async def settle(self, request: BudgetSettlementRequest) -> BudgetSettlement:
        now = self._clock.now()
        try:
            async with self._uow_factory() as uow:
                result = await uow.run_sync(lambda db: self.settle_in_transaction(db, request, now))
                await uow.commit()
                return cast(BudgetSettlement, result)
        except BudgetEvidenceQuarantined as error:
            await self.freeze_evidence_quarantine(request, now, error.reason_code)
            raise PermissionError(error.reason_code) from error
        except OverflowError as error:
            reason = "budget_total_invalid_unknown_overage"
            await self.freeze_evidence_quarantine(request, now, reason)
            raise PermissionError(reason) from error

    def _release_unsent_locked(
        self,
        db: Any,
        reservation_id: UUID,
        attempt_id: UUID,
        now: datetime,
    ) -> None:
        reservation = db.exec_driver_sql(
            "SELECT state,gateway_ordering_version,transport_phase,outcome "
            "FROM budget_reservations WHERE id=? AND attempt_id=?",
            (str(reservation_id), str(attempt_id)),
        ).fetchone()
        calls = db.exec_driver_sql(
            "SELECT id,gateway_ordering_version,transport_phase,outcome,"
            "provider_usage_json,provider_usage_receipt_key_id,"
            "provider_usage_receipt_hmac_b64 "
            "FROM provider_calls WHERE budget_reservation_id=? AND attempt_id=?",
            (str(reservation_id), str(attempt_id)),
        ).fetchall()
        proven = (
            reservation is not None
            and tuple(reservation[:2]) == ("reserved", 1)
            and reservation[3] in {"allow", "allow_soft_warning"}
            and (
                (reservation[2] == "not_claimed" and calls == [])
                or (
                    reservation[2] == "claim_begun"
                    and len(calls) == 1
                    and tuple(calls[0][1:4]) == (1, "claim_begun", "started")
                    and all(value is None for value in calls[0][4:])
                )
            )
        )
        if not proven:
            raise _SentReservationRequiresSettlement()
        if calls:
            closed = db.exec_driver_sql(
                "UPDATE provider_calls SET outcome='cancelled',"
                "transport_phase='finished',finished_at=? "
                "WHERE id=? AND outcome='started' AND gateway_ordering_version=1 "
                "AND transport_phase='claim_begun'",
                (utc_storage(now), calls[0][0]),
            )
            if closed.rowcount != 1:
                raise _SentReservationRequiresSettlement()
        cursor = db.exec_driver_sql(
            "UPDATE budget_reservations SET state='released',"
            "transport_phase='finished',reconciled_at=? "
            "WHERE id=? AND attempt_id=? AND state='reserved' "
            "AND gateway_ordering_version=1 AND transport_phase=?",
            (utc_storage(now), str(reservation_id), str(attempt_id), reservation[2]),
        )
        if cursor.rowcount != 1:
            raise _SentReservationRequiresSettlement()

    async def _release_proven_unsent(self, reservation_id: UUID, attempt_id: UUID) -> None:
        now = self._clock.now()
        async with self._uow_factory() as uow:
            await uow.run_sync(
                lambda db: self._release_unsent_locked(db, reservation_id, attempt_id, now)
            )
            await uow.commit()

    async def _reservation_is_terminal(self, reservation_id: UUID, attempt_id: UUID) -> bool:
        async with self._uow_factory() as uow:

            def load_state(db: Any) -> str | None:
                state = db.exec_driver_sql(
                    "SELECT state FROM budget_reservations WHERE id=? AND attempt_id=?",
                    (str(reservation_id), str(attempt_id)),
                ).scalar_one_or_none()
                return None if state is None else str(state)

            state = await uow.run_sync(load_state)
            await uow.rollback()
        return state in {"settled", "released", "denied"}

    async def release_unsent(
        self,
        reservation_id: UUID,
        attempt_id: UUID,
        proof: TransportProof,
    ) -> None:
        if (
            proof.reservation_id != reservation_id
            or proof.attempt_id != attempt_id
            or proof.disposition != "never_sent"
        ):
            raise PermissionError("proof_does_not_establish_unsent")
        await self._release_proven_unsent(reservation_id, attempt_id)

    async def reconcile_turn(
        self,
        request: BudgetReconciliationRequest,
    ) -> tuple[BudgetSettlement, ...]:
        supplied = {(proof.reservation_id, proof.attempt_id): proof for proof in request.proofs}
        if len(supplied) != len(request.proofs):
            raise PermissionError("duplicate_turn_reconciliation_proof")
        async with self._uow_factory() as uow:

            def load_bound(db: Any) -> tuple[tuple[UUID, UUID, str], ...]:
                rows = db.exec_driver_sql(
                    "SELECT key,value_json FROM runtime_settings "
                    "WHERE key LIKE 'budget.turn.%' AND json_extract(value_json,'$.turn_id')=?",
                    (str(request.turn_id),),
                ).fetchall()
                bound = []
                for key, value_json in rows:
                    try:
                        if type(key) is not str or type(value_json) is not str:
                            raise ValueError("budget turn binding row shape invalid")
                        binding = parse_contract_json(
                            BudgetTurnBindingV1,
                            value_json.encode("utf-8", errors="strict"),
                            max_bytes=1_024,
                            require_canonical=True,
                        )
                        reservation_id = UUID(key.removeprefix("budget.turn."))
                    except (ContractParseError, UnicodeError, ValueError):
                        raise PermissionError("reservation_turn_binding_corrupt") from None
                    row = db.exec_driver_sql(
                        "SELECT request_id,attempt_id,state FROM budget_reservations WHERE id=?",
                        (str(reservation_id),),
                    ).fetchone()
                    if row is None:
                        raise PermissionError("reservation_turn_binding_corrupt")
                    try:
                        if type(row[0]) is not str or type(row[1]) is not str:
                            raise ValueError("budget reservation binding row shape invalid")
                        request_id = UUID(row[0])
                        attempt_id = UUID(row[1])
                    except ValueError:
                        raise PermissionError("reservation_turn_binding_corrupt") from None
                    if (
                        request_id != binding.request_id
                        or attempt_id != binding.attempt_id
                        or binding.turn_id != request.turn_id
                    ):
                        raise PermissionError("reservation_turn_binding_corrupt")
                    bound.append((reservation_id, attempt_id, row[2]))
                return tuple(bound)

            bound = await uow.run_sync(load_bound)
            await uow.rollback()
        bound_pairs = {(reservation_id, attempt_id) for reservation_id, attempt_id, _ in bound}
        if not set(supplied).issubset(bound_pairs):
            raise PermissionError("reservation_turn_mismatch")
        settlements = []
        for reservation_id, attempt_id, state in bound:
            if state in {"settled", "released", "denied"}:
                continue
            try:
                await self._release_proven_unsent(reservation_id, attempt_id)
            except _SentReservationRequiresSettlement:
                if await self._reservation_is_terminal(reservation_id, attempt_id):
                    continue
                try:
                    settlements.append(
                        await self.settle(
                            BudgetSettlementRequest(
                                reservation_id=reservation_id,
                                attempt_id=attempt_id,
                            )
                        )
                    )
                except _ReservationNotSettleable:
                    if not await self._reservation_is_terminal(reservation_id, attempt_id):
                        raise
        return tuple(settlements)
