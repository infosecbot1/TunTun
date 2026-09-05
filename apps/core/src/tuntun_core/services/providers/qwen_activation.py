from __future__ import annotations

import hmac
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol, Self, cast

import rfc8785
from rfc8785._impl import _Value as Rfc8785Value
from tuntun_contracts.base import (
    Commitment,
    ContractParseError,
    canonical_mapping_bytes,
    parse_contract_json,
)
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.qwen import (
    QWEN_MODEL,
    QWEN_MODEL_SNAPSHOT,
    QWEN_PRICE_SOURCE_URL,
    QwenEndpointAuthorityV1,
    QwenWorkspaceProbeReceiptV1,
)
from tuntun_core.services.budget.catalog import FxRecord, PriceCatalog, PriceRecord
from tuntun_core.services.providers.route_authorization import QwenRouteActivationBindingV1
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_VERIFIED_QWEN_MATERIAL = object()
_EXPECTED_PRICE_ROWS = (
    (0, 256_000, 400_000, 1_600_000),
    (256_001, 1_000_000, 1_200_000, 4_800_000),
)
_MATERIAL_MAX_BYTES = 65_536


class QwenWorkspaceProbeStore(Protocol):
    def require_current_exact(
        self,
        authority: QwenEndpointAuthorityV1,
        now: datetime,
    ) -> QwenWorkspaceProbeReceiptV1: ...


class QwenEvaluationReportStore(Protocol):
    def require_current_exact(
        self,
        authority: QwenEndpointAuthorityV1,
        now: datetime,
    ) -> Commitment: ...


@dataclass(frozen=True, slots=True)
class VerifiedQwenActivationMaterial:
    authority: QwenEndpointAuthorityV1
    price_schedule: tuple[PriceRecord, ...]
    fx: FxRecord
    _seal: object

    def __post_init__(self) -> None:
        if self._seal is not _VERIFIED_QWEN_MATERIAL:
            raise PermissionError("unverified qwen activation material")

    @classmethod
    def _from_verified(
        cls,
        *,
        authority: QwenEndpointAuthorityV1,
        price_schedule: tuple[PriceRecord, ...],
        fx: FxRecord,
    ) -> Self:
        return cls(authority, price_schedule, fx, _VERIFIED_QWEN_MATERIAL)

    @property
    def model(self) -> str:
        return self.authority.model

    @property
    def resolved_model_snapshot(self) -> str:
        return self.authority.resolved_model_snapshot


def _now_utc(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise PermissionError("qwen_activation_material_not_current")
    return value.astimezone(UTC)


def _commitment_equal(left: Commitment, right: Commitment) -> bool:
    return (
        left.algorithm == right.algorithm
        and left.key_id == right.key_id
        and hmac.compare_digest(left.value_b64, right.value_b64)
    )


def _jsonable_price_rows(rows: tuple[PriceRecord, ...]) -> tuple[dict[str, object], ...]:
    return tuple(
        {
            "provider": row.provider,
            "model": row.model,
            "category": row.category,
            "native_currency": row.native_currency,
            "tier_basis": row.tier_basis,
            "tier_min_input_tokens": row.tier_min_input_tokens,
            "tier_max_input_tokens": row.tier_max_input_tokens,
            "input_micro_usd_per_million": row.input_micro_usd_per_million,
            "output_micro_usd_per_million": row.output_micro_usd_per_million,
            "audio_micro_usd_per_minute": row.audio_micro_usd_per_minute,
            "web_search_micro_usd_per_call": row.web_search_micro_usd_per_call,
            "primary_accounting_basis": row.primary_accounting_basis,
            "missing_evidence_policy": row.missing_evidence_policy,
            "source_url": row.source_url,
            "source_sha256": row.source_sha256,
        }
        for row in rows
    )


def _jsonable_fx(fx: FxRecord) -> dict[str, object]:
    return {
        "micros_sgd_per_usd": fx.micros_sgd_per_usd,
        "fx_version": fx.fx_version,
        "source": fx.source,
        "source_sha256": fx.source_sha256,
        "effective_at": utc_storage(fx.effective_at),
        "expires_at": utc_storage(fx.expires_at),
    }


def _verify_commitment(
    *,
    root: bytes,
    expected: Commitment,
    purpose: str,
    body: object,
) -> None:
    actual = commit_private(root, expected.key_id, purpose, rfc8785.dumps(cast(Rfc8785Value, body)))
    if not _commitment_equal(actual, expected):
        raise PermissionError("qwen_activation_material_not_current")


def _verify_mapping_commitment(
    *,
    root: bytes,
    expected: Commitment,
    purpose: str,
    body: dict[str, object],
) -> None:
    actual = commit_private(root, expected.key_id, purpose, canonical_mapping_bytes(body))
    if not _commitment_equal(actual, expected):
        raise PermissionError("qwen_activation_material_not_current")


class SqlQwenWorkspaceProbeStore:
    def __init__(self, transaction: UnitOfWorkProtocol, commitment_root: bytes) -> None:
        self._transaction = transaction
        self._root = commitment_root

    def require_current_exact(
        self,
        authority: QwenEndpointAuthorityV1,
        now: datetime,
    ) -> QwenWorkspaceProbeReceiptV1:
        row = self._transaction.exec_driver_sql(
            "SELECT value_json FROM runtime_settings WHERE key = ?",
            (f"provider.qwen.workspace-probe.{authority.workspace_probe_receipt_id}",),
        ).fetchone()
        if row is None:
            raise PermissionError("qwen_workspace_probe_not_current")
        try:
            receipt = parse_contract_json(
                QwenWorkspaceProbeReceiptV1,
                row[0].encode("utf-8", errors="strict"),
                max_bytes=_MATERIAL_MAX_BYTES,
                require_canonical=True,
            )
        except (AttributeError, ContractParseError, UnicodeError, ValueError):
            raise PermissionError("qwen_workspace_probe_not_current") from None
        if _now_utc(now) >= receipt.expires_at.astimezone(UTC):
            raise PermissionError("qwen_workspace_probe_not_current")
        body = receipt.model_dump(mode="json", exclude={"receipt_commitment"})
        _verify_mapping_commitment(
            root=self._root,
            expected=receipt.receipt_commitment,
            purpose="qwen.workspace-probe.v1",
            body=body,
        )
        return receipt


class QwenActivationMaterialVerifier:
    def __init__(
        self,
        *,
        commitment_root: bytes,
        key_id: str,
        workspace_probes: QwenWorkspaceProbeStore,
        evaluation_reports: QwenEvaluationReportStore,
    ) -> None:
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("qwen activation commitment root must be 32 bytes")
        if type(key_id) is not str or not key_id:
            raise ValueError("qwen activation key id required")
        self._root = commitment_root
        self._key_id = key_id
        self._workspace_probes = workspace_probes
        self._evaluation_reports = evaluation_reports

    def require_current(
        self,
        authority: QwenEndpointAuthorityV1,
        catalog: PriceCatalog,
        now: datetime,
    ) -> VerifiedQwenActivationMaterial:
        try:
            current = _now_utc(now)
            if type(authority) is not QwenEndpointAuthorityV1:
                raise TypeError("wrong authority type")
            if current >= authority.expires_at.astimezone(UTC):
                raise ValueError("authority expired")
            prices = catalog.current_prices("qwen", QWEN_MODEL, "llm", current)
            fx = catalog.current_fx(current)
            self._require_exact_schedule(authority, prices)
            self._require_exact_fx(authority, fx)
            probe = self._workspace_probes.require_current_exact(authority, current)
            self._require_exact_probe(authority, probe, current)
            self._require_exact_evaluation_report(authority, current)
            authority_body = authority.model_dump(mode="json", exclude={"authority_commitment"})
            _verify_mapping_commitment(
                root=self._root,
                expected=authority.authority_commitment,
                purpose="qwen.endpoint-authority.v1",
                body=authority_body,
            )
            return VerifiedQwenActivationMaterial._from_verified(
                authority=authority,
                price_schedule=prices,
                fx=fx,
            )
        except Exception as error:
            raise PermissionError("qwen_activation_material_not_current") from error

    def _require_exact_schedule(
        self,
        authority: QwenEndpointAuthorityV1,
        rows: tuple[PriceRecord, ...],
    ) -> None:
        facts = tuple(
            (
                row.tier_min_input_tokens,
                row.tier_max_input_tokens,
                row.input_micro_usd_per_million,
                row.output_micro_usd_per_million,
            )
            for row in rows
        )
        if facts != _EXPECTED_PRICE_ROWS:
            raise PermissionError("qwen_activation_material_not_current")
        for row in rows:
            if (
                row.provider != "qwen"
                or row.model != QWEN_MODEL
                or row.category != "llm"
                or row.native_currency != "USD"
                or row.tier_basis != "llm_input_tokens"
                or row.audio_micro_usd_per_minute != 0
                or row.web_search_micro_usd_per_call != 0
                or row.primary_accounting_basis != "provider_reported_exact"
                or row.missing_evidence_policy != "freeze_unknown_overage"
                or row.pricing_version != authority.pricing_version
                or row.source_url != QWEN_PRICE_SOURCE_URL
                or row.source_sha256 != authority.price_source_sha256
                or not row.effective_at <= authority.reviewed_at <= row.expires_at
                or authority.expires_at > row.expires_at
            ):
                raise PermissionError("qwen_activation_material_not_current")
        _verify_commitment(
            root=self._root,
            expected=authority.pricing_schedule_commitment,
            purpose="qwen.pricing-schedule.v1",
            body=_jsonable_price_rows(rows),
        )

    def _require_exact_fx(self, authority: QwenEndpointAuthorityV1, fx: FxRecord) -> None:
        if (
            fx.micros_sgd_per_usd != authority.fx_micros_sgd_per_usd
            or fx.fx_version != authority.fx_version
            or fx.source != authority.fx_source
            or fx.source_sha256 != authority.fx_source_sha256
            or fx.effective_at != authority.fx_effective_at
            or fx.expires_at != authority.fx_expires_at
            or authority.expires_at > fx.expires_at
        ):
            raise PermissionError("qwen_activation_material_not_current")
        _verify_commitment(
            root=self._root,
            expected=authority.fx_record_commitment,
            purpose="qwen.fx-record.v1",
            body=_jsonable_fx(fx),
        )

    def _require_exact_probe(
        self,
        authority: QwenEndpointAuthorityV1,
        probe: QwenWorkspaceProbeReceiptV1,
        now: datetime,
    ) -> None:
        if (
            type(probe) is not QwenWorkspaceProbeReceiptV1
            or now >= probe.expires_at.astimezone(UTC)
            or probe.receipt_id != authority.workspace_probe_receipt_id
            or probe.generation != authority.workspace_probe_generation
            or probe.workspace_id != authority.workspace_id
            or probe.base_url != authority.base_url
            or probe.region != authority.region
            or probe.model != authority.model
            or probe.resolved_model_snapshot != authority.resolved_model_snapshot
            or probe.receipt_commitment != authority.workspace_probe_commitment
            or probe.expires_at != authority.workspace_probe_expires_at
        ):
            raise PermissionError("qwen_activation_material_not_current")

    def _require_exact_evaluation_report(
        self,
        authority: QwenEndpointAuthorityV1,
        now: datetime,
    ) -> None:
        if now >= authority.evaluation_report_expires_at.astimezone(UTC):
            raise PermissionError("qwen_activation_material_not_current")
        current = self._evaluation_reports.require_current_exact(authority, now)
        if not _commitment_equal(current, authority.evaluation_report_commitment):
            raise PermissionError("qwen_activation_material_not_current")


class QwenActivationStore:
    def __init__(
        self,
        verifier: QwenActivationMaterialVerifier,
        catalog: PriceCatalog,
    ) -> None:
        self._verifier = verifier
        self._catalog = catalog

    def require_current_in_transaction(
        self,
        transaction: UnitOfWorkProtocol,
        *,
        model: str,
        purpose: str,
        expected: QwenRouteActivationBindingV1 | None,
        now: datetime,
    ) -> QwenRouteActivationBindingV1:
        if model != QWEN_MODEL or purpose != "cloud_reasoning":
            raise PermissionError("qwen_activation_material_not_current")
        row = transaction.exec_driver_sql(
            "SELECT value_json FROM runtime_settings WHERE key = ?",
            ("provider.qwen.activation.current",),
        ).fetchone()
        if row is None:
            raise PermissionError("qwen_activation_material_not_current")
        try:
            authority = parse_contract_json(
                QwenEndpointAuthorityV1,
                row[0].encode("utf-8", errors="strict"),
                max_bytes=_MATERIAL_MAX_BYTES,
                require_canonical=True,
            )
        except (AttributeError, ContractParseError, UnicodeError, ValueError):
            raise PermissionError("qwen_activation_material_not_current") from None
        material = self._verifier.require_current(authority, self._catalog, now)
        actual = QwenRouteActivationBindingV1(
            schema_version="tuntun.qwen-route-activation.v1",
            owner_activation_commitment=material.authority.authority_commitment,
            evaluation_report_commitment=material.authority.evaluation_report_commitment,
            endpoint_authority_commitment=material.authority.authority_commitment,
            pricing_schedule_commitment=material.authority.pricing_schedule_commitment,
            workspace_probe_receipt_id=material.authority.workspace_probe_receipt_id,
            workspace_probe_generation=material.authority.workspace_probe_generation,
            workspace_probe_commitment=material.authority.workspace_probe_commitment,
            workspace_probe_expires_at=material.authority.workspace_probe_expires_at,
            workspace_id=material.authority.workspace_id,
            region=material.authority.region,
            base_url=material.authority.base_url,
            resolved_model_snapshot=QWEN_MODEL_SNAPSHOT,
            endpoint_review_version=material.authority.endpoint_review_version,
            endpoint_source_sha256=material.authority.endpoint_source_sha256,
            pricing_version=material.authority.pricing_version,
            price_source_url=material.authority.price_source_url,
            price_source_sha256=material.authority.price_source_sha256,
            fx_version=material.authority.fx_version,
            fx_micros_sgd_per_usd=material.authority.fx_micros_sgd_per_usd,
            fx_source=material.authority.fx_source,
            fx_source_sha256=material.authority.fx_source_sha256,
            fx_record_commitment=material.authority.fx_record_commitment,
            terms_review_version=material.authority.endpoint_review_version,
            terms_source_sha256=material.authority.terms_source_sha256,
            expires_at=material.authority.expires_at,
        )
        if expected is not None and actual != expected:
            raise PermissionError("qwen_activation_material_not_current")
        return actual


def parse_qwen_authority(raw: bytes) -> QwenEndpointAuthorityV1:
    try:
        return parse_contract_json(
            QwenEndpointAuthorityV1,
            raw,
            max_bytes=_MATERIAL_MAX_BYTES,
            require_canonical=True,
        )
    except (ContractParseError, UnicodeError, ValueError):
        raise PermissionError("qwen_activation_material_not_current") from None


def ensure_verified_qwen_material(value: object) -> VerifiedQwenActivationMaterial:
    if type(value) is not VerifiedQwenActivationMaterial:
        raise PermissionError("verified_qwen_activation_material_required")
    return value
