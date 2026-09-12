from __future__ import annotations

import hmac
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Literal, Protocol, cast

from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import parse_contract_json
from tuntun_contracts.budget import usage_total
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.services.audit.retention_view import (
    AuditChainHealth,
    AuditRetentionRecord,
    AuditRetentionResult,
    AuditRetentionViewQuery,
)
from tuntun_core.services.audit.verifier import AuditVerifier
from tuntun_core.services.budget.catalog import PriceCatalog
from tuntun_core.services.budget.evidence import BudgetEvidenceService, parse_usage_units_json
from tuntun_core.services.budget.pricing import PriceQuote
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
from tuntun_core.services.usage import ProviderUsageBucket, UsageLabelRegistry, UsageQuery

_MAX_PROVIDER_USAGE_ROWS = 5_000
_AUDIT_RETENTION_SCAN_CHUNK_ROWS = 512
_MAX_AUDIT_RETENTION_SCAN_ROWS = 50_000
_USAGE_CATEGORIES = frozenset(("stt", "llm", "tts", "web_search"))
UsageCategory = Literal["stt", "llm", "tts", "web_search"]


class Clock(Protocol):
    def now(self) -> datetime: ...


class SqlAuditRetentionReader:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        *,
        verifier: AuditVerifier,
        clock: Clock,
    ) -> None:
        if type(uow_factory) is not AsyncUnitOfWorkFactory:
            raise TypeError("SQL audit retention reader requires SQLCipher unit of work")
        if type(verifier) is not AuditVerifier:
            raise TypeError("SQL audit retention reader requires audit verifier")
        self._uow_factory = uow_factory
        self._verifier = verifier
        self._clock = clock

    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        if type(query) is not AuditRetentionViewQuery:
            raise TypeError("audit retention SQL query must be exact")
        async with self._uow_factory() as uow:
            snapshot = await uow.run_sync(lambda tx: self._read_snapshot(tx, query))
            await uow.rollback()
        return self._result_from_snapshot(snapshot, query)

    def _read_snapshot(
        self,
        tx: UnitOfWorkProtocol,
        query: AuditRetentionViewQuery,
    ) -> tuple[bool, int, str, tuple[dict[str, object], ...]]:
        verification = self._verifier.verify(cast(Any, tx))
        if not verification.valid:
            return verification.valid, verification.count, verification.reason, ()
        return (
            verification.valid,
            verification.count,
            verification.reason,
            self._load_audit_rows(
                tx,
                query,
            ),
        )

    def _result_from_snapshot(
        self,
        snapshot: tuple[bool, int, str, tuple[dict[str, object], ...]],
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        valid, count, reason, rows = snapshot
        chain_health = self._chain_health(valid=valid, count=count, reason=reason)
        if not valid:
            return AuditRetentionResult(records=(), chain_health=chain_health)
        try:
            records = self._project_records(rows, query)
        except Exception:
            return AuditRetentionResult(
                records=(),
                chain_health=AuditChainHealth(
                    status="degraded",
                    failure_reason="chain_health_invalid",
                    verified_through_ordinal=count,
                    evidence_at=self._clock.now(),
                    verifier_version="audit-verifier-v1",
                ),
            )
        return AuditRetentionResult(records=records, chain_health=chain_health)

    def _chain_health(self, *, valid: bool, count: int, reason: str) -> AuditChainHealth:
        if valid:
            return AuditChainHealth(
                status="healthy",
                failure_reason=None,
                verified_through_ordinal=count,
                evidence_at=self._clock.now(),
                verifier_version="audit-verifier-v1",
            )
        return AuditChainHealth(
            status="degraded",
            failure_reason=_chain_failure_reason(reason),
            verified_through_ordinal=max(0, count),
            evidence_at=self._clock.now(),
            verifier_version="audit-verifier-v1",
        )

    def _load_audit_rows(
        self,
        tx: UnitOfWorkProtocol,
        query: AuditRetentionViewQuery,
    ) -> tuple[dict[str, object], ...]:
        if query.start_at is None or query.end_at is None:
            raise TypeError("audit retention SQL query must be resolved")
        after_ordinal = 0 if query.after_ordinal is None else query.after_ordinal
        start_at = utc_storage(query.start_at)
        end_at = utc_storage(query.end_at)
        matches: list[dict[str, object]] = []
        scanned = 0
        chunk_size = (
            query.limit if not query.retention_classes else _AUDIT_RETENTION_SCAN_CHUNK_ROWS
        )
        while len(matches) < query.limit:
            rows = (
                tx.exec_driver_sql(
                    "SELECT ordinal, canonical_body_json, occurred_at "
                    "FROM audit_receipts "
                    "WHERE ordinal > ? AND occurred_at >= ? AND occurred_at <= ? "
                    "ORDER BY ordinal "
                    "LIMIT ?",
                    (
                        after_ordinal,
                        start_at,
                        end_at,
                        chunk_size,
                    ),
                )
                .mappings()
                .all()
            )
            if not rows:
                break
            for row in rows:
                row_dict = dict(row)
                ordinal = _exact_int(row_dict["ordinal"])
                if ordinal <= after_ordinal:
                    raise RuntimeError("audit retention cursor did not advance")
                after_ordinal = ordinal
                scanned += 1
                if scanned > _MAX_AUDIT_RETENTION_SCAN_ROWS:
                    raise RuntimeError("audit retention scan bound exceeded")
                if query.retention_classes:
                    record = _audit_record_from_row(row_dict)
                    if record.retention_class not in query.retention_classes:
                        continue
                matches.append(row_dict)
                if len(matches) >= query.limit:
                    break
            if len(rows) < chunk_size:
                break
        return tuple(matches)

    def _project_records(
        self,
        rows: tuple[dict[str, object], ...],
        query: AuditRetentionViewQuery,
    ) -> tuple[AuditRetentionRecord, ...]:
        records: list[AuditRetentionRecord] = []
        for row in rows:
            record = _audit_record_from_row(row)
            if query.retention_classes and record.retention_class not in query.retention_classes:
                continue
            records.append(record)
            if len(records) >= query.limit:
                break
        return tuple(records)


@dataclass(slots=True)
class _UsageAccumulator:
    provider: str
    model: str
    category: UsageCategory
    outcome: str
    price_version: str
    fx_date: date
    call_count: int = 0
    actual_micros_sgd: int = 0
    reserved_micros_sgd: int = 0
    projected_micros_sgd: int = 0
    unit_count: int = 0
    search_micros_sgd: int = 0
    tool_micros_sgd: int = 0
    unpriced_attempt_count: int = 0
    uncertain_attempt_count: int = 0

    def bucket(self) -> ProviderUsageBucket:
        return ProviderUsageBucket(
            provider=self.provider,
            model=self.model,
            category=self.category,
            outcome=self.outcome,
            call_count=self.call_count,
            actual_micros_sgd=self.actual_micros_sgd,
            reserved_micros_sgd=self.reserved_micros_sgd,
            projected_micros_sgd=self.projected_micros_sgd,
            unit_count=self.unit_count,
            price_version=self.price_version,
            fx_date=self.fx_date,
            search_micros_sgd=self.search_micros_sgd,
            tool_micros_sgd=self.tool_micros_sgd,
            unpriced_attempt_count=self.unpriced_attempt_count,
            uncertain_attempt_count=self.uncertain_attempt_count,
        )


class SqlProviderUsageLedger:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        *,
        usage_evidence: BudgetEvidenceService,
        price_catalog: PriceCatalog,
        clock: Clock,
    ) -> None:
        if type(uow_factory) is not AsyncUnitOfWorkFactory:
            raise TypeError("SQL provider usage ledger requires SQLCipher unit of work")
        if type(usage_evidence) is not BudgetEvidenceService:
            raise TypeError("SQL provider usage ledger requires budget usage evidence")
        if type(price_catalog) is not PriceCatalog:
            raise TypeError("SQL provider usage ledger requires trusted price catalog")
        self._uow_factory = uow_factory
        self._usage_evidence = usage_evidence
        self._price_catalog = price_catalog
        self._clock = clock

    async def list_provider_buckets(
        self,
        query: UsageQuery,
    ) -> tuple[ProviderUsageBucket, ...]:
        if type(query) is not UsageQuery:
            raise TypeError("usage SQL query must be exact")
        async with self._uow_factory() as uow:
            rows = await uow.run_sync(lambda tx: self._load_rows(tx, query.month_key))
            await uow.rollback()
        return self._buckets(rows)

    async def trusted_usage_labels(
        self,
        query: UsageQuery,
    ) -> UsageLabelRegistry:
        if type(query) is not UsageQuery:
            raise TypeError("usage SQL query must be exact")
        async with self._uow_factory() as uow:
            rows = await uow.run_sync(lambda tx: self._load_rows(tx, query.month_key))
            await uow.rollback()
        providers: set[str] = set()
        models: set[str] = set()
        price_versions: set[str] = set()
        for row in rows:
            snapshot = self._snapshot_quote(row)
            providers.add(snapshot.provider)
            models.add(snapshot.model)
            price_versions.add(snapshot.pricing_version)
        return UsageLabelRegistry(
            providers=tuple(sorted(providers)),
            models=tuple(sorted(models)),
            price_versions=tuple(sorted(price_versions)),
        )

    def _load_rows(
        self,
        tx: UnitOfWorkProtocol,
        month_key: str | None,
    ) -> tuple[dict[str, object], ...]:
        if type(month_key) is not str:
            raise TypeError("usage SQL query month must be resolved")
        rows = (
            tx.exec_driver_sql(
                "SELECT "
                "cl.reservation_id AS ledger_reservation_id,"
                "cl.month_key AS ledger_month_key,"
                "cl.reserved_micros_sgd AS ledger_reserved_micros_sgd,"
                "cl.charged_micros_sgd AS ledger_charged_micros_sgd,"
                "cl.usage_json AS ledger_usage_json,"
                "cl.provider_usage_receipt_json AS ledger_receipt_json,"
                "cl.provider_usage_receipt_key_id AS ledger_receipt_key_id,"
                "cl.provider_usage_receipt_hmac_b64 AS ledger_receipt_hmac_b64,"
                "cl.accounting_basis AS ledger_accounting_basis,"
                "cl.conservative_estimate_used AS ledger_conservative_estimate_used,"
                "cl.pricing_version AS ledger_pricing_version,"
                "cl.price_source_sha256 AS ledger_price_source_sha256,"
                "cl.fx_version AS ledger_fx_version,"
                "cl.fx_source_sha256 AS ledger_fx_source_sha256,"
                "cl.settled_at AS ledger_settled_at,"
                "br.id AS reservation_id,"
                "br.request_id AS reservation_request_id,"
                "br.attempt_id AS reservation_attempt_id,"
                "br.provider AS reservation_provider,"
                "br.model AS reservation_model,"
                "br.category AS reservation_category,"
                "br.reserved_micros_sgd AS reservation_reserved_micros_sgd,"
                "br.usage_ceiling_json AS reservation_usage_ceiling_json,"
                "br.price_snapshot_json AS reservation_price_snapshot_json,"
                "br.primary_accounting_basis AS reservation_primary_accounting_basis,"
                "br.missing_evidence_policy AS reservation_missing_evidence_policy,"
                "br.pricing_version AS reservation_pricing_version,"
                "br.price_source_sha256 AS reservation_price_source_sha256,"
                "br.fx_version AS reservation_fx_version,"
                "br.fx_source_sha256 AS reservation_fx_source_sha256,"
                "br.pricing_commitment_key_id AS reservation_pricing_commitment_key_id,"
                "br.pricing_commitment_hmac_b64 AS reservation_pricing_commitment_hmac_b64,"
                "br.state AS reservation_state,"
                "pc.id AS provider_call_id,"
                "pc.request_id AS provider_call_request_id,"
                "pc.attempt_id AS provider_call_attempt_id,"
                "pc.authorization_id AS provider_call_authorization_id,"
                "pc.budget_reservation_id AS provider_call_budget_reservation_id,"
                "pc.provider AS provider_call_provider,"
                "pc.model AS provider_call_model,"
                "pc.category AS provider_call_category,"
                "pc.outcome AS provider_call_outcome,"
                "pc.provider_usage_json AS provider_usage_json,"
                "pc.provider_usage_receipt_key_id AS provider_usage_receipt_key_id,"
                "pc.provider_usage_receipt_hmac_b64 AS provider_usage_receipt_hmac_b64 "
                "FROM cost_ledger cl "
                "JOIN budget_reservations br ON br.id = cl.reservation_id "
                "LEFT JOIN provider_calls pc ON pc.budget_reservation_id = br.id "
                "WHERE cl.month_key = ? "
                "ORDER BY cl.settled_at, cl.reservation_id "
                "LIMIT ?",
                (month_key, _MAX_PROVIDER_USAGE_ROWS + 1),
            )
            .mappings()
            .all()
        )
        if len(rows) > _MAX_PROVIDER_USAGE_ROWS:
            raise RuntimeError("provider usage ledger row bound exceeded")
        return tuple(dict(row) for row in rows)

    def _buckets(self, rows: tuple[dict[str, object], ...]) -> tuple[ProviderUsageBucket, ...]:
        accumulators: dict[tuple[str, str, UsageCategory, str, str, date], _UsageAccumulator] = {}
        now = self._clock.now()
        for row in rows:
            snapshot = self._snapshot_quote(row)
            provider = snapshot.provider
            model = snapshot.model
            category = _category(snapshot.category)
            price_version = snapshot.pricing_version
            fx_date = self._snapshot_fx_date(row, snapshot)
            receipt_present = (
                row["provider_usage_json"] is not None or row["ledger_receipt_json"] is not None
            )
            conservative = _exact_int(row["ledger_conservative_estimate_used"]) == 1
            outcome = _semantic_outcome(row["provider_call_outcome"], conservative)
            usage_units = 0
            if receipt_present:
                receipt = self._usage_evidence.require_provider_usage_receipt(
                    _provider_call_mapping(row),
                    _reservation_mapping(row),
                    now,
                )
                canonical_usage = self._usage_evidence.canonical_usage(receipt.billable_usage)
                if canonical_usage != row["ledger_usage_json"]:
                    raise ValueError("provider usage ledger usage mismatch")
                canonical_receipt = self._usage_evidence.canonical_receipt(receipt)
                if (
                    _exact_text(row["provider_usage_json"]) != canonical_receipt
                    or _exact_text(row["ledger_receipt_json"]) != canonical_receipt
                    or _exact_text(row["ledger_receipt_key_id"])
                    != receipt.receipt_commitment.key_id
                    or not hmac.compare_digest(
                        _exact_text(row["ledger_receipt_hmac_b64"]),
                        receipt.receipt_commitment.value_b64,
                    )
                    or _exact_text(row["ledger_accounting_basis"]) != receipt.accounting_basis
                ):
                    raise ValueError("provider usage ledger receipt evidence mismatch")
                usage_units = usage_total(receipt.billable_usage)
            elif row["ledger_usage_json"] == "null" and conservative:
                if (
                    row["ledger_receipt_json"] is not None
                    or row["ledger_receipt_key_id"] is not None
                    or row["ledger_receipt_hmac_b64"] is not None
                    or row["ledger_accounting_basis"] is not None
                ):
                    raise ValueError("provider usage conservative evidence mismatch")
                usage_units = 0
            else:
                usage_units = usage_total(
                    parse_usage_units_json(_exact_text(row["ledger_usage_json"]))
                )
            key = (provider, model, category, outcome, price_version, fx_date)
            accumulator = accumulators.get(key)
            if accumulator is None:
                accumulator = _UsageAccumulator(
                    provider=provider,
                    model=model,
                    category=category,
                    outcome=outcome,
                    price_version=price_version,
                    fx_date=fx_date,
                )
                accumulators[key] = accumulator
            charged = _exact_int(row["ledger_charged_micros_sgd"])
            reserved = _exact_int(row["ledger_reserved_micros_sgd"])
            accumulator.call_count += 1
            accumulator.actual_micros_sgd += charged
            accumulator.reserved_micros_sgd += reserved
            accumulator.projected_micros_sgd += charged
            accumulator.unit_count += usage_units
            if category == "web_search":
                accumulator.search_micros_sgd += charged
            if not receipt_present:
                accumulator.unpriced_attempt_count += 1
            if conservative or outcome == "uncertain":
                accumulator.uncertain_attempt_count += 1
        return tuple(
            accumulator.bucket()
            for _, accumulator in sorted(accumulators.items(), key=lambda item: item[0])
        )

    def _snapshot_quote(self, row: dict[str, object]) -> PriceQuote:
        snapshot = self._usage_evidence.require_pricing_snapshot(_reservation_mapping(row))
        ledger_reserved = _exact_int(row["ledger_reserved_micros_sgd"])
        ledger_pricing_version = _exact_text(row["ledger_pricing_version"])
        ledger_price_source_sha256 = _exact_text(row["ledger_price_source_sha256"])
        ledger_fx_version = _exact_text(row["ledger_fx_version"])
        ledger_fx_source_sha256 = _exact_text(row["ledger_fx_source_sha256"])
        if (
            snapshot.amount_micros_sgd != ledger_reserved
            or snapshot.pricing_version != ledger_pricing_version
            or snapshot.price_source_sha256 != ledger_price_source_sha256
            or snapshot.fx_version != ledger_fx_version
            or snapshot.fx_source_sha256 != ledger_fx_source_sha256
        ):
            raise ValueError("provider usage pricing snapshot evidence mismatch")
        return snapshot

    def _snapshot_fx_date(
        self,
        row: dict[str, object],
        snapshot: PriceQuote,
    ) -> date:
        parse_utc_storage(_exact_text(row["ledger_settled_at"]))
        return snapshot.fx_effective_date_value()


def _provider_call_mapping(row: dict[str, object]) -> dict[str, object]:
    return {
        "id": _exact_text(row["provider_call_id"]),
        "request_id": _exact_text(row["provider_call_request_id"]),
        "attempt_id": _exact_text(row["provider_call_attempt_id"]),
        "authorization_id": _exact_text(row["provider_call_authorization_id"]),
        "budget_reservation_id": _exact_text(row["provider_call_budget_reservation_id"]),
        "provider": _exact_text(row["provider_call_provider"]),
        "model": _exact_text(row["provider_call_model"]),
        "category": _exact_text(row["provider_call_category"]),
        "provider_usage_json": _exact_text(row["provider_usage_json"]),
        "provider_usage_receipt_key_id": _exact_text(row["provider_usage_receipt_key_id"]),
        "provider_usage_receipt_hmac_b64": _exact_text(row["provider_usage_receipt_hmac_b64"]),
    }


def _reservation_mapping(row: dict[str, object]) -> dict[str, object]:
    return {
        "id": _exact_text(row["reservation_id"]),
        "request_id": _exact_text(row["reservation_request_id"]),
        "attempt_id": _exact_text(row["reservation_attempt_id"]),
        "provider": _exact_text(row["reservation_provider"]),
        "model": _exact_text(row["reservation_model"]),
        "category": _exact_text(row["reservation_category"]),
        "primary_accounting_basis": _exact_text(row["reservation_primary_accounting_basis"]),
        "missing_evidence_policy": _exact_text(row["reservation_missing_evidence_policy"]),
        "reserved_micros_sgd": _exact_int(row["reservation_reserved_micros_sgd"]),
        "usage_ceiling_json": _exact_text(row["reservation_usage_ceiling_json"]),
        "price_snapshot_json": _exact_text(row["reservation_price_snapshot_json"]),
        "pricing_version": _exact_text(row["reservation_pricing_version"]),
        "price_source_sha256": _exact_text(row["reservation_price_source_sha256"]),
        "fx_version": _exact_text(row["reservation_fx_version"]),
        "fx_source_sha256": _exact_text(row["reservation_fx_source_sha256"]),
        "pricing_commitment_key_id": _exact_text(row["reservation_pricing_commitment_key_id"]),
        "pricing_commitment_hmac_b64": _exact_text(row["reservation_pricing_commitment_hmac_b64"]),
    }


def _exact_text(value: object) -> str:
    if type(value) is not str:
        raise ValueError("provider usage row text field corrupt")
    return value


def _exact_int(value: object) -> int:
    if type(value) is not int:
        raise ValueError("provider usage row integer field corrupt")
    return value


def _category(value: object) -> UsageCategory:
    if value == "stt":
        return "stt"
    if value == "llm":
        return "llm"
    if value == "tts":
        return "tts"
    if value == "web_search":
        return "web_search"
    raise ValueError("provider usage category invalid")


def _semantic_outcome(value: object, conservative: bool) -> str:
    if conservative:
        return "uncertain"
    if value == "succeeded":
        return "settled"
    if value == "failed":
        return "failed"
    if value in {"cancelled", "ambiguous"}:
        return "uncertain"
    raise ValueError("provider usage outcome invalid")


def _audit_record_from_row(row: dict[str, object]) -> AuditRetentionRecord:
    body = _exact_text(row["canonical_body_json"])
    draft = parse_contract_json(
        AuditDraft,
        body.encode("utf-8", errors="strict"),
        max_bytes=65_536,
        require_canonical=True,
    )
    occurred_at = parse_utc_storage(_exact_text(row["occurred_at"]))
    if occurred_at != draft.occurred_at:
        raise ValueError("audit retention occurred_at mismatch")
    return AuditRetentionRecord(
        ordinal=_exact_int(row["ordinal"]),
        occurred_at=draft.occurred_at,
        action_code=draft.action_code,
        outcome=draft.outcome,
        reason_code=draft.reason_code,
        actor_pseudonym=draft.actor_pseudonym,
        resource_pseudonym="resource:unknown",
        assurance="system_verified",
        policy_version="phase1-policy-v1",
        config_version="phase1-config-v1",
        retention_class=_retention_class(draft.action_code),
    )


def _retention_class(action_code: str) -> str:
    if action_code.startswith("provider."):
        return "provider_usage"
    if action_code.startswith("privacy."):
        return "privacy_receipt"
    if action_code in {"profile.export", "profile.delete"} or action_code.startswith("memory."):
        return "data_lifecycle"
    if action_code.startswith("timer") or action_code.startswith("action."):
        return "retention_action"
    if action_code.startswith("identity") or action_code.startswith("auth."):
        return "security_event"
    return "security_event"


def _chain_failure_reason(reason: str) -> str:
    if reason == "ordinal-or-link-mismatch":
        return "ordinal_gap"
    return "chain_health_invalid"


__all__ = ["SqlAuditRetentionReader", "SqlProviderUsageLedger"]
