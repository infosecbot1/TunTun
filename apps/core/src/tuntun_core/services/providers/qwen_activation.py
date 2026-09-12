from __future__ import annotations

import base64
import hmac
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated, Literal, Protocol, Self, cast
from uuid import UUID

import rfc8785
from pydantic import AwareDatetime, Field, model_validator
from rfc8785._impl import _Value as Rfc8785Value
from tuntun_contracts.actions import ActionBinding, ActionReceipt
from tuntun_contracts.base import (
    Commitment,
    ContractModel,
    ContractParseError,
    canonical_bytes,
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
from tuntun_core.services.actions.receipts import ActionReceiptAuthenticator, PersistedActionReceipt
from tuntun_core.services.budget.catalog import FxRecord, PriceCatalog, PriceRecord
from tuntun_core.services.providers.route_authorization import QwenRouteActivationBindingV1
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

from evals.scorers.provider_comparison import QwenEvaluationReportV1

_VERIFIED_QWEN_MATERIAL = object()
_EXPECTED_PRICE_ROWS = (
    (0, 256_000, 400_000, 1_600_000),
    (256_001, 1_000_000, 1_200_000, 4_800_000),
)
_MATERIAL_MAX_BYTES = 65_536
_OWNER_PASSKEY_PURPOSE = "qwen.owner-passkey-activation.v1"
_PROVIDER_CONFIGURE_SCOPE = "provider:singleton"
_ACTION_BINDING_MAX_BYTES = 8_192


class QwenEvaluationReportReceiptV1(ContractModel):
    schema_version: Literal["tuntun.qwen-evaluation-report-receipt.v1"]
    report_commitment: Commitment
    accepted: Literal[True]
    case_count: Literal[240]
    candidate_snapshot: Literal["qwen3.7-plus-2026-05-26"]
    prompt_version: Annotated[str, Field(min_length=1, max_length=128)]
    prompt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy_version: Annotated[str, Field(min_length=1, max_length=128)]
    scorer_version: Annotated[str, Field(min_length=1, max_length=128)]
    issued_at: AwareDatetime
    expires_at: AwareDatetime
    receipt_commitment: Commitment

    @model_validator(mode="after")
    def current_window_is_bounded(self) -> Self:
        if not self.issued_at < self.expires_at:
            raise ValueError("qwen_evaluation_report_receipt_invalid")
        return self


class QwenOwnerPasskeyActivationReceiptV1(ContractModel):
    schema_version: Literal["tuntun.qwen-owner-passkey-activation.v1"]
    receipt_id: UUID
    action_receipt_id: UUID
    action_name: Literal["provider.configure"]
    provider: Literal["qwen"]
    purpose: Literal["cloud_reasoning"]
    provider_review_record_id: UUID
    expected_provider_version: Annotated[int, Field(ge=1)]
    action_parameters_commitment: Commitment
    household_id: UUID
    owner_subject_id: UUID
    session_id: UUID
    owner_activation_commitment: Commitment
    endpoint_authority_commitment: Commitment
    evaluation_report_commitment: Commitment
    pricing_schedule_commitment: Commitment
    workspace_probe_commitment: Commitment
    fx_record_commitment: Commitment
    terms_review_version: Annotated[int, Field(ge=1)]
    terms_reviewed_at: AwareDatetime
    terms_source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    issued_at: AwareDatetime
    expires_at: AwareDatetime
    consumed_at: AwareDatetime | None
    receipt_commitment: Commitment

    @model_validator(mode="after")
    def current_window_is_bounded(self) -> Self:
        if not self.issued_at < self.expires_at:
            raise ValueError("qwen_owner_passkey_activation_receipt_invalid")
        if (
            self.consumed_at is not None
            and not self.issued_at <= self.consumed_at < self.expires_at
        ):
            raise ValueError("qwen_owner_passkey_activation_receipt_invalid")
        return self


class QwenWorkspaceProbeStore(Protocol):
    def require_current_exact(
        self,
        authority: QwenEndpointAuthorityV1,
        now: datetime,
    ) -> QwenWorkspaceProbeReceiptV1: ...


class QwenOwnerPasskeyActivationStore(Protocol):
    def require_current_exact(
        self,
        authority: QwenEndpointAuthorityV1,
        now: datetime,
    ) -> QwenOwnerPasskeyActivationReceiptV1: ...

    def require_authenticated_action_receipt(
        self,
        receipt: QwenOwnerPasskeyActivationReceiptV1,
        authority: QwenEndpointAuthorityV1,
        now: datetime,
    ) -> None: ...


class QwenEvaluationReportStore(Protocol):
    def require_current_exact(
        self,
        authority: QwenEndpointAuthorityV1,
        now: datetime,
    ) -> QwenEvaluationReportV1: ...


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


def _row_text(row: Mapping[str, object], key: str, *, maximum: int = 256) -> str:
    value = row.get(key)
    if type(value) is not str or not 1 <= len(value) <= maximum:
        raise ValueError("qwen action receipt row text is invalid")
    return value


def _row_uuid(row: Mapping[str, object], key: str) -> UUID:
    value = _row_text(row, key, maximum=36)
    if len(value) != 36:
        raise ValueError("qwen action receipt row uuid is invalid")
    try:
        parsed = UUID(value)
    except ValueError:
        raise ValueError("qwen action receipt row uuid is invalid") from None
    if str(parsed) != value:
        raise ValueError("qwen action receipt row uuid is invalid")
    return parsed


def _optional_uuid(row: Mapping[str, object], key: str) -> UUID | None:
    return None if row.get(key) is None else _row_uuid(row, key)


def _blob(row: Mapping[str, object], key: str, *, size: int) -> bytes:
    value = row.get(key)
    if isinstance(value, bytes):
        result = value
    elif isinstance(value, bytearray):
        result = bytes(value)
    elif isinstance(value, memoryview):
        result = value.tobytes()
    else:
        raise ValueError("qwen action receipt row blob is invalid")
    if len(result) != size:
        raise ValueError("qwen action receipt row blob is invalid")
    return result


def _commitment_from_row(row: Mapping[str, object], prefix: str) -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id=_row_text(row, f"{prefix}_key_id", maximum=128),
        value_b64=base64.b64encode(_blob(row, f"{prefix}_hmac", size=32)).decode("ascii"),
    )


def _provider_configure_action_parameters(
    receipt: QwenOwnerPasskeyActivationReceiptV1,
) -> dict[str, object]:
    return {
        "enabled": True,
        "expected_provider_version": receipt.expected_provider_version,
        "provider": "qwen",
        "review_record_id": str(receipt.provider_review_record_id),
    }


def _action_parameters_commitment(
    *,
    root: bytes,
    receipt: QwenOwnerPasskeyActivationReceiptV1,
) -> Commitment:
    return commit_private(
        root,
        receipt.action_parameters_commitment.key_id,
        "action.parameters",
        rfc8785.dumps(cast(Rfc8785Value, _provider_configure_action_parameters(receipt))),
    )


def _binding_hmac(root: bytes, binding: ActionBinding) -> bytes:
    return hmac.new(root, b"auth.binding\0" + canonical_bytes(binding), "sha256").digest()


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

    def put_current_exact(self, receipt: QwenWorkspaceProbeReceiptV1, now: datetime) -> None:
        if type(receipt) is not QwenWorkspaceProbeReceiptV1:
            raise TypeError("receipt must be an exact QwenWorkspaceProbeReceiptV1")
        current = _now_utc(now)
        if current >= receipt.expires_at.astimezone(UTC):
            raise PermissionError("qwen_workspace_probe_not_current")
        if current < receipt.probed_at.astimezone(UTC):
            raise PermissionError("qwen_workspace_probe_not_current")
        body = receipt.model_dump(mode="json", exclude={"receipt_commitment"})
        _verify_mapping_commitment(
            root=self._root,
            expected=receipt.receipt_commitment,
            purpose="qwen.workspace-probe.v1",
            body=body,
        )
        result = self._transaction.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?) "
            "ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json,"
            "version=runtime_settings.version+1,updated_at=excluded.updated_at",
            (
                f"provider.qwen.workspace-probe.{receipt.receipt_id}",
                canonical_bytes(receipt).decode("utf-8"),
                utc_storage(current),
            ),
        )
        if result.rowcount != 1:
            raise PermissionError("qwen_workspace_probe_not_current")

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
        current = _now_utc(now)
        if current < receipt.probed_at.astimezone(UTC) or current >= receipt.expires_at.astimezone(
            UTC
        ):
            raise PermissionError("qwen_workspace_probe_not_current")
        body = receipt.model_dump(mode="json", exclude={"receipt_commitment"})
        _verify_mapping_commitment(
            root=self._root,
            expected=receipt.receipt_commitment,
            purpose="qwen.workspace-probe.v1",
            body=body,
        )
        return receipt


class SqlQwenEvaluationReportStore:
    def __init__(self, transaction: UnitOfWorkProtocol, commitment_root: bytes) -> None:
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("qwen evaluation report commitment root must be 32 bytes")
        self._transaction = transaction
        self._root = commitment_root

    def put_current_exact(self, report: QwenEvaluationReportV1, now: datetime) -> None:
        if type(report) is not QwenEvaluationReportV1:
            raise TypeError("report must be an exact QwenEvaluationReportV1")
        current = _now_utc(now)
        if (
            current < report.evaluated_at.astimezone(UTC)
            or current >= report.expires_at.astimezone(UTC)
            or report.accepted is not True
            or report.case_count != 240
            or report.critical_failures != 0
        ):
            raise PermissionError("qwen_evaluation_report_not_current")
        self._require_report_commitment(report)
        result = self._transaction.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?) "
            "ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json,"
            "version=runtime_settings.version+1,updated_at=excluded.updated_at",
            (
                "provider.qwen.evaluation-report.current",
                canonical_bytes(report).decode("utf-8"),
                utc_storage(current),
            ),
        )
        if result.rowcount != 1:
            raise PermissionError("qwen_evaluation_report_not_current")

    def require_current_exact(
        self,
        authority: QwenEndpointAuthorityV1,
        now: datetime,
    ) -> QwenEvaluationReportV1:
        row = self._transaction.exec_driver_sql(
            "SELECT value_json FROM runtime_settings WHERE key = ?",
            ("provider.qwen.evaluation-report.current",),
        ).fetchone()
        if row is None or type(row[0]) is not str:
            raise PermissionError("qwen_evaluation_report_not_current")
        try:
            report = parse_contract_json(
                QwenEvaluationReportV1,
                row[0].encode("utf-8", errors="strict"),
                max_bytes=_MATERIAL_MAX_BYTES,
                require_canonical=True,
            )
        except (ContractParseError, UnicodeError, ValueError):
            raise PermissionError("qwen_evaluation_report_not_current") from None
        current = _now_utc(now)
        if (
            current < report.evaluated_at.astimezone(UTC)
            or current >= report.expires_at.astimezone(UTC)
            or authority.expires_at > report.expires_at
            or not report.accepted
            or report.case_count != 240
            or report.critical_failures != 0
            or not _commitment_equal(
                report.report_commitment,
                authority.evaluation_report_commitment,
            )
            or report.candidate_snapshot != authority.resolved_model_snapshot
            or report.prompt_sha256 != authority.evaluation_prompt_sha256
        ):
            raise PermissionError("qwen_evaluation_report_not_current")
        self._require_report_commitment(report)
        return report

    def _require_receipt_commitment(self, receipt: QwenEvaluationReportReceiptV1) -> None:
        body = receipt.model_dump(mode="json", exclude={"receipt_commitment"})
        _verify_mapping_commitment(
            root=self._root,
            expected=receipt.receipt_commitment,
            purpose="qwen.evaluation-report-receipt.v1",
            body=body,
        )

    def _require_report_commitment(self, report: QwenEvaluationReportV1) -> None:
        body = report.model_dump(mode="json", exclude={"report_commitment"})
        _verify_mapping_commitment(
            root=self._root,
            expected=report.report_commitment,
            purpose="qwen.evaluation-report.v1",
            body=body,
        )


class SqlQwenOwnerPasskeyActivationReceiptStore:
    def __init__(
        self,
        transaction: UnitOfWorkProtocol,
        commitment_root: bytes,
        *,
        action_parameter_root: bytes | None = None,
    ) -> None:
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("qwen owner passkey commitment root must be 32 bytes")
        if action_parameter_root is not None and (
            type(action_parameter_root) is not bytes or len(action_parameter_root) != 32
        ):
            raise ValueError("qwen action parameter commitment root must be 32 bytes")
        self._transaction = transaction
        self._root = commitment_root
        self._action_parameter_root = action_parameter_root or commitment_root

    def put_current_exact(
        self,
        receipt: QwenOwnerPasskeyActivationReceiptV1,
        now: datetime,
    ) -> None:
        if type(receipt) is not QwenOwnerPasskeyActivationReceiptV1:
            raise TypeError("receipt must be an exact QwenOwnerPasskeyActivationReceiptV1")
        current = _now_utc(now)
        self._require_current_receipt(receipt, current)
        self._require_receipt_commitment(receipt)
        result = self._transaction.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?) "
            "ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json,"
            "version=runtime_settings.version+1,updated_at=excluded.updated_at",
            (
                f"provider.qwen.owner-passkey-activation.{receipt.receipt_id}",
                canonical_bytes(receipt).decode("utf-8"),
                utc_storage(current),
            ),
        )
        if result.rowcount != 1:
            raise PermissionError("qwen_owner_passkey_activation_not_current")

    def require_current_exact(
        self,
        authority: QwenEndpointAuthorityV1,
        now: datetime,
    ) -> QwenOwnerPasskeyActivationReceiptV1:
        row = self._transaction.exec_driver_sql(
            "SELECT value_json FROM runtime_settings WHERE key = ?",
            (f"provider.qwen.owner-passkey-activation.{authority.owner_passkey_receipt_id}",),
        ).fetchone()
        if row is None or type(row[0]) is not str:
            raise PermissionError("qwen_owner_passkey_activation_not_current")
        try:
            receipt = parse_contract_json(
                QwenOwnerPasskeyActivationReceiptV1,
                row[0].encode("utf-8", errors="strict"),
                max_bytes=_MATERIAL_MAX_BYTES,
                require_canonical=True,
            )
        except (ContractParseError, UnicodeError, ValueError):
            raise PermissionError("qwen_owner_passkey_activation_not_current") from None
        current = _now_utc(now)
        self._require_current_receipt(receipt, current)
        self._require_receipt_commitment(receipt)
        self._require_exact_authority_binding(receipt, authority)
        return receipt

    def require_authenticated_action_receipt(
        self,
        receipt: QwenOwnerPasskeyActivationReceiptV1,
        authority: QwenEndpointAuthorityV1,
        now: datetime,
    ) -> None:
        try:
            if type(receipt) is not QwenOwnerPasskeyActivationReceiptV1:
                raise TypeError("receipt must be an exact QwenOwnerPasskeyActivationReceiptV1")
            if type(authority) is not QwenEndpointAuthorityV1:
                raise TypeError("authority must be an exact QwenEndpointAuthorityV1")
            current = _now_utc(now)
            self._require_current_receipt(receipt, current)
            self._require_exact_authority_binding(receipt, authority)
            self._require_action_parameter_commitment(receipt)
            row = self._load_action_receipt_authority(receipt.action_receipt_id)
            if row is None:
                raise PermissionError("qwen_owner_passkey_action_receipt_missing")
            action_receipt = self._authenticated_action_receipt(row)
            self._require_action_receipt_chain(row, receipt, action_receipt)
        except Exception as error:
            raise PermissionError("qwen_owner_passkey_action_receipt_not_current") from error

    @staticmethod
    def _require_current_receipt(
        receipt: QwenOwnerPasskeyActivationReceiptV1,
        now: datetime,
    ) -> None:
        if (
            now < receipt.issued_at.astimezone(UTC)
            or now >= receipt.expires_at.astimezone(UTC)
            or receipt.consumed_at is not None
        ):
            raise PermissionError("qwen_owner_passkey_activation_not_current")

    def _require_receipt_commitment(self, receipt: QwenOwnerPasskeyActivationReceiptV1) -> None:
        body = receipt.model_dump(mode="json", exclude={"receipt_commitment"})
        _verify_mapping_commitment(
            root=self._root,
            expected=receipt.receipt_commitment,
            purpose=_OWNER_PASSKEY_PURPOSE,
            body=body,
        )

    def _require_action_parameter_commitment(
        self,
        receipt: QwenOwnerPasskeyActivationReceiptV1,
    ) -> None:
        expected = _action_parameters_commitment(
            root=self._action_parameter_root,
            receipt=receipt,
        )
        if not _commitment_equal(expected, receipt.action_parameters_commitment):
            raise PermissionError("qwen_owner_passkey_action_receipt_material_mismatch")

    def _load_action_receipt_authority(
        self,
        action_receipt_id: UUID,
    ) -> Mapping[str, object] | None:
        row = (
            self._transaction.exec_driver_sql(
                "SELECT "
                "r.id AS receipt_id,r.proposal_id AS receipt_proposal_id,"
                "r.household_id AS receipt_household_id,r.action_name AS receipt_action_name,"
                "r.resource_scope AS receipt_resource_scope,r.resource_id AS receipt_resource_id,"
                "r.idempotency_key AS receipt_idempotency_key,r.outcome AS receipt_outcome,"
                "r.reason_code AS receipt_reason_code,"
                "r.receipt_hmac_key_id AS receipt_key_id,"
                "r.receipt_hmac AS receipt_hmac,r.occurred_at AS receipt_occurred_at,"
                "p.id AS proposal_id,p.household_id AS proposal_household_id,"
                "p.subject_id AS proposal_subject_id,p.subject_authority_generation AS "
                "proposal_subject_authority_generation,p.session_id AS proposal_session_id,"
                "p.turn_id AS proposal_turn_id,p.action_name AS proposal_action_name,"
                "p.resource_type AS proposal_resource_type,p.resource_id AS proposal_resource_id,"
                "p.resource_scope AS proposal_resource_scope,"
                "p.parameter_commitment_key_id AS proposal_parameter_commitment_key_id,"
                "p.parameter_commitment_hmac AS proposal_parameter_commitment_hmac,"
                "p.idempotency_key AS proposal_idempotency_key,"
                "p.policy_version AS proposal_policy_version,"
                "p.required_assurance AS proposal_required_assurance,"
                "p.status AS proposal_status,"
                "p.execution_receipt_id AS proposal_execution_receipt_id,"
                "p.created_at AS proposal_created_at,p.expires_at AS proposal_expires_at,"
                "c.grant_id AS claim_grant_id,c.provider_name AS claim_provider_name,"
                "c.state AS claim_state,c.receipt_id AS claim_receipt_id,"
                "g.household_id AS grant_household_id,g.subject_id AS grant_subject_id,"
                "g.binding_json AS grant_binding_json,"
                "g.binding_hmac_key_id AS grant_binding_hmac_key_id,"
                "g.binding_hmac AS grant_binding_hmac,g.assurance AS grant_assurance,"
                "g.assurance_source AS grant_assurance_source,"
                "g.subject_authority_generation AS grant_subject_authority_generation,"
                "g.issued_at AS grant_issued_at,g.expires_at AS grant_expires_at,"
                "g.consumed_at AS grant_consumed_at,"
                "s.profile_class AS subject_profile_class,s.active AS subject_active,"
                "s.authority_generation AS subject_authority_generation,"
                "s.revoked_at AS subject_revoked_at "
                "FROM action_receipts r "
                "JOIN action_proposals p ON p.id=r.proposal_id "
                "JOIN action_execution_claims c ON c.proposal_id=p.id "
                "JOIN authentication_grants g ON g.id=c.grant_id "
                "JOIN subjects s ON s.id=p.subject_id "
                "WHERE r.id=?",
                (str(action_receipt_id),),
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else cast(Mapping[str, object], row)

    def _authenticated_action_receipt(self, row: Mapping[str, object]) -> ActionReceipt:
        receipt = ActionReceipt(
            receipt_id=_row_uuid(row, "receipt_id"),
            proposal_id=_row_uuid(row, "receipt_proposal_id"),
            household_id=_row_uuid(row, "receipt_household_id"),
            action_name=_row_text(row, "receipt_action_name", maximum=128),
            resource_scope=_row_text(row, "receipt_resource_scope", maximum=256),
            resource_id=_optional_uuid(row, "receipt_resource_id"),
            idempotency_key=_row_uuid(row, "receipt_idempotency_key"),
            outcome=cast(
                Literal["executed", "denied", "duplicate", "failed"],
                _row_text(row, "receipt_outcome", maximum=16),
            ),
            reason_code=_row_text(row, "receipt_reason_code", maximum=128),
            occurred_at=parse_utc_storage(_row_text(row, "receipt_occurred_at", maximum=27)),
        )
        return ActionReceiptAuthenticator(
            self._root,
            key_id=_row_text(row, "receipt_key_id", maximum=128),
        ).require_valid(
            PersistedActionReceipt(
                receipt=receipt,
                commitment=_commitment_from_row(row, "receipt"),
            )
        )

    def _require_action_receipt_chain(
        self,
        row: Mapping[str, object],
        receipt: QwenOwnerPasskeyActivationReceiptV1,
        action_receipt: ActionReceipt,
    ) -> None:
        proposal_id = _row_uuid(row, "proposal_id")
        household_id = _row_uuid(row, "proposal_household_id")
        subject_id = _row_uuid(row, "proposal_subject_id")
        session_id = _row_uuid(row, "proposal_session_id")
        idempotency_key = _row_uuid(row, "proposal_idempotency_key")
        proposal_created_at = parse_utc_storage(_row_text(row, "proposal_created_at", maximum=27))
        proposal_expires_at = parse_utc_storage(_row_text(row, "proposal_expires_at", maximum=27))
        grant_issued_at = parse_utc_storage(_row_text(row, "grant_issued_at", maximum=27))
        grant_expires_at = parse_utc_storage(_row_text(row, "grant_expires_at", maximum=27))
        grant_consumed_raw = row.get("grant_consumed_at")
        grant_consumed_at = (
            None
            if grant_consumed_raw is None
            else parse_utc_storage(_row_text(row, "grant_consumed_at", maximum=27))
        )
        proposal_commitment = _commitment_from_row(row, "proposal_parameter_commitment")
        if (
            _row_text(row, "grant_assurance", maximum=32) != "passkey_verified"
            or _row_text(row, "grant_assurance_source", maximum=32) != "passkey"
        ):
            raise PermissionError("qwen_owner_passkey_action_receipt_not_owner_scope")
        binding = self._authenticated_grant_binding(row)
        if (
            action_receipt.receipt_id != receipt.action_receipt_id
            or action_receipt.proposal_id != proposal_id
            or action_receipt.household_id != receipt.household_id
            or action_receipt.household_id != household_id
            or action_receipt.action_name != "provider.configure"
            or action_receipt.resource_scope != _PROVIDER_CONFIGURE_SCOPE
            or action_receipt.resource_id is not None
            or action_receipt.idempotency_key != idempotency_key
            or action_receipt.outcome not in {"executed", "duplicate"}
            or not proposal_created_at <= action_receipt.occurred_at <= proposal_expires_at
            or subject_id != receipt.owner_subject_id
            or session_id != receipt.session_id
            or _row_text(row, "proposal_action_name", maximum=128) != "provider.configure"
            or _row_text(row, "proposal_resource_type", maximum=64) != "provider"
            or _optional_uuid(row, "proposal_resource_id") is not None
            or _row_text(row, "proposal_resource_scope", maximum=256) != _PROVIDER_CONFIGURE_SCOPE
            or not _commitment_equal(proposal_commitment, receipt.action_parameters_commitment)
            or _row_text(row, "proposal_required_assurance", maximum=32) != "passkey_verified"
            or _row_text(row, "proposal_status", maximum=16) != "executed"
            or _row_uuid(row, "proposal_execution_receipt_id") != receipt.action_receipt_id
            or _row_uuid(row, "claim_receipt_id") != receipt.action_receipt_id
            or _row_text(row, "claim_provider_name", maximum=128) != "phase1_external_services"
            or _row_text(row, "claim_state", maximum=32) != "succeeded"
            or _row_uuid(row, "grant_household_id") != receipt.household_id
            or _row_uuid(row, "grant_subject_id") != receipt.owner_subject_id
            or _row_text(row, "grant_assurance", maximum=32) != "passkey_verified"
            or _row_text(row, "grant_assurance_source", maximum=32) != "passkey"
            or grant_consumed_at is None
            or not grant_issued_at <= grant_consumed_at < grant_expires_at
            or _row_text(row, "subject_profile_class", maximum=16) != "owner"
            or row.get("subject_active") != 1
            or row.get("subject_revoked_at") is not None
            or row.get("subject_authority_generation")
            != row.get("grant_subject_authority_generation")
            or row.get("proposal_subject_authority_generation")
            != row.get("grant_subject_authority_generation")
            or binding.household_id != receipt.household_id
            or binding.proposal_id != proposal_id
            or binding.idempotency_key != idempotency_key
            or binding.action_name != "provider.configure"
            or binding.resource_type != "provider"
            or binding.resource_id is not None
            or binding.parameter_commitment != receipt.action_parameters_commitment
            or binding.policy_version != _row_text(row, "proposal_policy_version", maximum=128)
            or binding.session_id != receipt.session_id
            or binding.subject_id != receipt.owner_subject_id
        ):
            raise PermissionError("qwen_owner_passkey_action_receipt_not_owner_scope")

    def _authenticated_grant_binding(self, row: Mapping[str, object]) -> ActionBinding:
        binding_json = row.get("grant_binding_json")
        if not isinstance(binding_json, (bytes, bytearray, memoryview)):
            raise ValueError("qwen action grant binding is invalid")
        binding = parse_contract_json(
            ActionBinding,
            bytes(binding_json),
            max_bytes=_ACTION_BINDING_MAX_BYTES,
            require_canonical=True,
        )
        if _row_text(row, "grant_binding_hmac_key_id", maximum=128) != (
            binding.parameter_commitment.key_id
        ):
            raise PermissionError("qwen_owner_passkey_action_receipt_stale_or_replayed")
        expected = _binding_hmac(self._action_parameter_root, binding)
        actual = _blob(row, "grant_binding_hmac", size=32)
        if not hmac.compare_digest(expected, actual):
            raise PermissionError("qwen_owner_passkey_action_receipt_stale_or_replayed")
        return binding

    @staticmethod
    def _require_exact_authority_binding(
        receipt: QwenOwnerPasskeyActivationReceiptV1,
        authority: QwenEndpointAuthorityV1,
    ) -> None:
        pairs = (
            (receipt.owner_activation_commitment, authority.authority_commitment),
            (receipt.endpoint_authority_commitment, authority.authority_commitment),
            (receipt.evaluation_report_commitment, authority.evaluation_report_commitment),
            (receipt.pricing_schedule_commitment, authority.pricing_schedule_commitment),
            (receipt.workspace_probe_commitment, authority.workspace_probe_commitment),
            (receipt.fx_record_commitment, authority.fx_record_commitment),
        )
        if (
            receipt.receipt_id != authority.owner_passkey_receipt_id
            or receipt.action_name != "provider.configure"
            or receipt.provider != "qwen"
            or receipt.purpose != "cloud_reasoning"
            or receipt.terms_review_version != authority.terms_review_version
            or receipt.terms_reviewed_at != authority.terms_reviewed_at
            or receipt.terms_source_sha256 != authority.terms_source_sha256
            or receipt.expires_at < authority.expires_at
            or any(not _commitment_equal(left, right) for left, right in pairs)
        ):
            raise PermissionError("qwen_owner_passkey_activation_not_current")


class QwenActivationMaterialVerifier:
    def __init__(
        self,
        *,
        commitment_root: bytes,
        key_id: str,
        owner_passkey_activations: QwenOwnerPasskeyActivationStore,
        workspace_probes: QwenWorkspaceProbeStore,
        evaluation_reports: QwenEvaluationReportStore,
    ) -> None:
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("qwen activation commitment root must be 32 bytes")
        if type(key_id) is not str or not key_id:
            raise ValueError("qwen activation key id required")
        self._root = commitment_root
        self._key_id = key_id
        self._owner_passkey_activations = owner_passkey_activations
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
            if (
                current < authority.reviewed_at.astimezone(UTC)
                or current < authority.terms_reviewed_at.astimezone(UTC)
                or current < authority.fx_effective_at.astimezone(UTC)
                or current >= authority.expires_at.astimezone(UTC)
            ):
                raise ValueError("authority expired")
            self._require_exact_owner_passkey_receipt(
                self._owner_passkey_activations.require_current_exact(authority, current),
                authority,
                current,
            )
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
            or now < probe.probed_at.astimezone(UTC)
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
        if not _commitment_equal(current.report_commitment, authority.evaluation_report_commitment):
            raise PermissionError("qwen_activation_material_not_current")

    def _require_exact_owner_passkey_receipt(
        self,
        receipt: QwenOwnerPasskeyActivationReceiptV1,
        authority: QwenEndpointAuthorityV1,
        now: datetime,
    ) -> None:
        try:
            if type(receipt) is not QwenOwnerPasskeyActivationReceiptV1:
                raise TypeError("wrong owner passkey receipt type")
            SqlQwenOwnerPasskeyActivationReceiptStore._require_current_receipt(receipt, now)
            body = receipt.model_dump(mode="json", exclude={"receipt_commitment"})
            _verify_mapping_commitment(
                root=self._root,
                expected=receipt.receipt_commitment,
                purpose=_OWNER_PASSKEY_PURPOSE,
                body=body,
            )
            SqlQwenOwnerPasskeyActivationReceiptStore._require_exact_authority_binding(
                receipt,
                authority,
            )
            self._owner_passkey_activations.require_authenticated_action_receipt(
                receipt,
                authority,
                now,
            )
        except Exception as error:
            raise PermissionError("qwen_activation_material_not_current") from error


def _route_binding_from_material(
    material: VerifiedQwenActivationMaterial,
) -> QwenRouteActivationBindingV1:
    return QwenRouteActivationBindingV1(
        schema_version="tuntun.qwen-route-activation.v1",
        owner_activation_commitment=material.authority.authority_commitment,
        evaluation_report_commitment=material.authority.evaluation_report_commitment,
        endpoint_authority_commitment=material.authority.authority_commitment,
        pricing_schedule_commitment=material.authority.pricing_schedule_commitment,
        workspace_probe_receipt_id=material.authority.workspace_probe_receipt_id,
        workspace_probe_generation=material.authority.workspace_probe_generation,
        workspace_probe_commitment=material.authority.workspace_probe_commitment,
        workspace_probe_expires_at=material.authority.workspace_probe_expires_at,
        owner_passkey_receipt_id=material.authority.owner_passkey_receipt_id,
        workspace_id=material.authority.workspace_id,
        region=material.authority.region,
        base_url=material.authority.base_url,
        resolved_model_snapshot=QWEN_MODEL_SNAPSHOT,
        endpoint_review_version=material.authority.endpoint_review_version,
        endpoint_source_sha256=material.authority.endpoint_source_sha256,
        terms_review_version=material.authority.terms_review_version,
        terms_reviewed_at=material.authority.terms_reviewed_at,
        evaluation_prompt_version=material.authority.evaluation_prompt_version,
        evaluation_prompt_sha256=material.authority.evaluation_prompt_sha256,
        pricing_version=material.authority.pricing_version,
        price_source_url=material.authority.price_source_url,
        price_source_sha256=material.authority.price_source_sha256,
        fx_version=material.authority.fx_version,
        fx_micros_sgd_per_usd=material.authority.fx_micros_sgd_per_usd,
        fx_source=material.authority.fx_source,
        fx_source_sha256=material.authority.fx_source_sha256,
        fx_record_commitment=material.authority.fx_record_commitment,
        terms_source_sha256=material.authority.terms_source_sha256,
        expires_at=material.authority.expires_at,
    )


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
        actual = _route_binding_from_material(material)
        if expected is not None and actual != expected:
            raise PermissionError("qwen_activation_material_not_current")
        return actual


class SqlQwenActivationStore:
    def __init__(
        self,
        *,
        commitment_root: bytes,
        key_id: str,
        catalog: PriceCatalog,
        action_parameter_root: bytes | None = None,
    ) -> None:
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("qwen activation commitment root must be 32 bytes")
        if action_parameter_root is not None and (
            type(action_parameter_root) is not bytes or len(action_parameter_root) != 32
        ):
            raise ValueError("qwen action parameter commitment root must be 32 bytes")
        if type(key_id) is not str or not key_id:
            raise ValueError("qwen activation key id required")
        self._root = commitment_root
        self._key_id = key_id
        self._catalog = catalog
        self._action_parameter_root = action_parameter_root

    def put_current_authority_in_transaction(
        self,
        transaction: UnitOfWorkProtocol,
        *,
        authority: QwenEndpointAuthorityV1,
        now: datetime,
    ) -> QwenRouteActivationBindingV1:
        if type(authority) is not QwenEndpointAuthorityV1:
            raise TypeError("authority must be an exact QwenEndpointAuthorityV1")
        verifier = QwenActivationMaterialVerifier(
            commitment_root=self._root,
            key_id=self._key_id,
            owner_passkey_activations=SqlQwenOwnerPasskeyActivationReceiptStore(
                transaction,
                self._root,
                action_parameter_root=self._action_parameter_root,
            ),
            workspace_probes=SqlQwenWorkspaceProbeStore(transaction, self._root),
            evaluation_reports=SqlQwenEvaluationReportStore(transaction, self._root),
        )
        material = verifier.require_current(authority, self._catalog, now)
        result = transaction.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?) "
            "ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json,"
            "version=runtime_settings.version+1,updated_at=excluded.updated_at",
            (
                "provider.qwen.activation.current",
                canonical_bytes(authority).decode("utf-8"),
                utc_storage(_now_utc(now)),
            ),
        )
        if result.rowcount != 1:
            raise PermissionError("qwen_activation_material_not_current")
        return _route_binding_from_material(material)

    def require_current_in_transaction(
        self,
        transaction: UnitOfWorkProtocol,
        *,
        model: str,
        purpose: str,
        expected: QwenRouteActivationBindingV1 | None,
        now: datetime,
    ) -> QwenRouteActivationBindingV1:
        material = self.require_current_material_in_transaction(
            transaction,
            model=model,
            purpose=purpose,
            now=now,
        )
        actual = _route_binding_from_material(material)
        if expected is not None and actual != expected:
            raise PermissionError("qwen_activation_material_not_current")
        return actual

    def require_current_material_in_transaction(
        self,
        transaction: UnitOfWorkProtocol,
        *,
        model: str,
        purpose: str,
        now: datetime,
    ) -> VerifiedQwenActivationMaterial:
        if model != QWEN_MODEL or purpose != "cloud_reasoning":
            raise PermissionError("qwen_activation_material_not_current")
        row = transaction.exec_driver_sql(
            "SELECT value_json FROM runtime_settings WHERE key = ?",
            ("provider.qwen.activation.current",),
        ).fetchone()
        if row is None or type(row[0]) is not str:
            raise PermissionError("qwen_activation_material_not_current")
        try:
            authority = parse_contract_json(
                QwenEndpointAuthorityV1,
                row[0].encode("utf-8", errors="strict"),
                max_bytes=_MATERIAL_MAX_BYTES,
                require_canonical=True,
            )
        except (ContractParseError, UnicodeError, ValueError):
            raise PermissionError("qwen_activation_material_not_current") from None
        verifier = QwenActivationMaterialVerifier(
            commitment_root=self._root,
            key_id=self._key_id,
            owner_passkey_activations=SqlQwenOwnerPasskeyActivationReceiptStore(
                transaction,
                self._root,
                action_parameter_root=self._action_parameter_root,
            ),
            workspace_probes=SqlQwenWorkspaceProbeStore(transaction, self._root),
            evaluation_reports=SqlQwenEvaluationReportStore(transaction, self._root),
        )
        return verifier.require_current(authority, self._catalog, now)

    def require_current_owner_passkey_activation_in_transaction(
        self,
        transaction: UnitOfWorkProtocol,
        *,
        model: str,
        purpose: str,
        now: datetime,
    ) -> QwenOwnerPasskeyActivationReceiptV1:
        if model != QWEN_MODEL or purpose != "cloud_reasoning":
            raise PermissionError("qwen_owner_passkey_activation_not_current")
        row = transaction.exec_driver_sql(
            "SELECT value_json FROM runtime_settings WHERE key = ?",
            ("provider.qwen.activation.current",),
        ).fetchone()
        if row is None or type(row[0]) is not str:
            raise PermissionError("qwen_owner_passkey_activation_not_current")
        try:
            authority = parse_contract_json(
                QwenEndpointAuthorityV1,
                row[0].encode("utf-8", errors="strict"),
                max_bytes=_MATERIAL_MAX_BYTES,
                require_canonical=True,
            )
        except (ContractParseError, UnicodeError, ValueError):
            raise PermissionError("qwen_owner_passkey_activation_not_current") from None
        store = SqlQwenOwnerPasskeyActivationReceiptStore(
            transaction,
            self._root,
            action_parameter_root=self._action_parameter_root,
        )
        receipt = store.require_current_exact(authority, now)
        store.require_authenticated_action_receipt(receipt, authority, now)
        return receipt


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
