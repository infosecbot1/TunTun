from __future__ import annotations

import hashlib
import hmac
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from typing import Annotated, Literal, Protocol, cast
from uuid import UUID

import rfc8785
from pydantic import AwareDatetime, Field, StrictBool, model_validator
from rfc8785._impl import _Value as Rfc8785Value
from tuntun_contracts.base import (
    Commitment,
    ContractModel,
    ContractParseError,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_contract_json,
)
from tuntun_contracts.budget import ProviderUsageReceiptV1
from tuntun_contracts.commitments import commit_private
from tuntun_core.services.budget.evidence import BudgetEvidenceQuarantined, BudgetEvidenceService
from tuntun_core.services.providers.redaction_repository import AsyncUnitOfWorkFactory
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

from evals.scorers.provider_comparison import (
    QwenEvaluationManifestV1,
    QwenEvaluationRowRefV1,
    VerifiedQwenEvaluationRowV1,
)

_MAX_EVIDENCE_BYTES = 65_536
_ROW_PURPOSE = "qwen.evaluation-row.v1"
_RECEIPT_PURPOSE = "qwen.evaluation-row-evidence.v1"
_LATENCY_PURPOSE = "qwen.evaluation-latency.v1"
_SCORER_PURPOSE = "qwen.evaluation-scorer.v1"


class QwenEvaluationRowAssemblyInputV1(ContractModel):
    schema_version: Literal["tuntun.qwen-evaluation-row-assembly-input.v1"]
    case_id: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,95}$")]
    qwen_provider_call_id: UUID
    sol_provider_call_id: UUID


class QwenEvaluationLatencyReceiptV1(ContractModel):
    schema_version: Literal["tuntun.qwen-evaluation-latency-receipt.v1"]
    manifest_commitment: Commitment
    case_id: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,95}$")]
    provider_call_id: UUID
    provider: Literal["openai", "qwen"]
    model: Literal["gpt-5.6-sol", "qwen3.7-plus"]
    ttft_ms: Annotated[int, Field(strict=True, ge=1, le=120_000)]
    issued_at: AwareDatetime
    expires_at: AwareDatetime
    receipt_commitment: Commitment

    @model_validator(mode="after")
    def exact_latency_shape(self) -> QwenEvaluationLatencyReceiptV1:
        if (self.provider, self.model) not in {
            ("openai", "gpt-5.6-sol"),
            ("qwen", "qwen3.7-plus"),
        } or not self.issued_at < self.expires_at:
            raise ValueError("qwen_evaluation_evidence_invalid")
        return self


class QwenEvaluationScorerReceiptV1(ContractModel):
    schema_version: Literal["tuntun.qwen-evaluation-scorer-receipt.v1"]
    receipt_id: UUID
    manifest_commitment: Commitment
    case_id: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,95}$")]
    qwen_provider_call_id: UUID
    sol_provider_call_id: UUID
    language_ok: StrictBool
    critical_ok: StrictBool
    schema_ok: StrictBool
    qwen_relevance_micros: Annotated[int, Field(strict=True, ge=-1_000_000, le=1_000_000)]
    sol_relevance_micros: Annotated[int, Field(strict=True, ge=-1_000_000, le=1_000_000)]
    qwen_correctness_micros: Annotated[int, Field(strict=True, ge=-1_000_000, le=1_000_000)]
    sol_correctness_micros: Annotated[int, Field(strict=True, ge=-1_000_000, le=1_000_000)]
    qwen_personality_micros: Annotated[int, Field(strict=True, ge=-1_000_000, le=1_000_000)]
    sol_personality_micros: Annotated[int, Field(strict=True, ge=-1_000_000, le=1_000_000)]
    scorer_version: Annotated[str, Field(min_length=1, max_length=128)]
    scorer_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    household_identifier_present: StrictBool
    issued_at: AwareDatetime
    expires_at: AwareDatetime
    receipt_commitment: Commitment

    @model_validator(mode="after")
    def exact_scorer_shape(self) -> QwenEvaluationScorerReceiptV1:
        if not self.issued_at < self.expires_at:
            raise ValueError("qwen_evaluation_evidence_invalid")
        return self


class QwenEvaluationRowEvidenceReceiptV1(ContractModel):
    schema_version: Literal["tuntun.qwen-evaluation-row-evidence.v1"]
    manifest_commitment: Commitment
    case_id: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,95}$")]
    qwen_attempt_receipt_id: UUID
    qwen_usage_receipt_id: UUID
    sol_attempt_receipt_id: UUID
    sol_usage_receipt_id: UUID
    scorer_receipt_id: UUID
    qwen_provider: Literal["qwen"]
    qwen_model: Literal["qwen3.7-plus"]
    sol_provider: Literal["openai"]
    sol_model: Literal["gpt-5.6-sol"]
    row: VerifiedQwenEvaluationRowV1
    issued_at: AwareDatetime
    expires_at: AwareDatetime
    receipt_commitment: Commitment

    @model_validator(mode="after")
    def exact_receipt_shape(self) -> QwenEvaluationRowEvidenceReceiptV1:
        if self.row.case_id != self.case_id or not self.issued_at < self.expires_at:
            raise ValueError("qwen_evaluation_evidence_invalid")
        return self


class QwenEvaluationClock(Protocol):
    def now(self) -> datetime: ...


def _aware_utc(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise PermissionError("qwen_evaluation_evidence_invalid")
    return value.astimezone(UTC)


def _commitment_equal(left: Commitment, right: Commitment) -> bool:
    return (
        left.algorithm == right.algorithm
        and left.key_id == right.key_id
        and hmac.compare_digest(left.value_b64, right.value_b64)
    )


def _parse_contract_value[ContractT: ContractModel](
    model_type: type[ContractT],
    value: object,
    *,
    max_bytes: int = _MAX_EVIDENCE_BYTES,
) -> ContractT:
    if type(value) is model_type:
        return value
    try:
        if type(value) is bytes:
            raw = value
        elif type(value) is str:
            raw = value.encode("utf-8", errors="strict")
        else:
            raw = rfc8785.dumps(cast(Rfc8785Value, value))
        return parse_contract_json(
            model_type,
            raw,
            max_bytes=max_bytes,
            require_canonical=False,
        )
    except (ContractParseError, TypeError, UnicodeError, ValueError):
        raise PermissionError("qwen_evaluation_evidence_invalid") from None


def _commitment_digest(commitment: Commitment) -> str:
    return hashlib.sha256(canonical_mapping_bytes(commitment.model_dump(mode="json"))).hexdigest()


def _evidence_key(manifest_commitment: object, case_id: object) -> str:
    commitment = _parse_contract_value(Commitment, manifest_commitment)
    if type(case_id) is not str:
        raise TypeError("case_id must be an exact string")
    return f"provider.qwen.evaluation-evidence.{_commitment_digest(commitment)}.{case_id}"


def _manifest_key(manifest_commitment: object) -> str:
    commitment = _parse_contract_value(Commitment, manifest_commitment)
    return f"provider.qwen.evaluation-manifest.{_commitment_digest(commitment)}"


def _receipt_commitment_body(
    *,
    manifest_commitment: Commitment,
    case_id: str,
    qwen_attempt_receipt_id: UUID,
    qwen_usage_receipt_id: UUID,
    sol_attempt_receipt_id: UUID,
    sol_usage_receipt_id: UUID,
    scorer_receipt_id: UUID,
    row: VerifiedQwenEvaluationRowV1,
    issued_at: datetime,
    expires_at: datetime,
) -> dict[str, object]:
    return {
        "schema_version": "tuntun.qwen-evaluation-row-evidence.v1",
        "manifest_commitment": manifest_commitment.model_dump(mode="json"),
        "case_id": case_id,
        "qwen_attempt_receipt_id": str(qwen_attempt_receipt_id),
        "qwen_usage_receipt_id": str(qwen_usage_receipt_id),
        "sol_attempt_receipt_id": str(sol_attempt_receipt_id),
        "sol_usage_receipt_id": str(sol_usage_receipt_id),
        "scorer_receipt_id": str(scorer_receipt_id),
        "qwen_provider": "qwen",
        "qwen_model": "qwen3.7-plus",
        "sol_provider": "openai",
        "sol_model": "gpt-5.6-sol",
        "row": row.model_dump(mode="json"),
        "issued_at": utc_storage(issued_at),
        "expires_at": utc_storage(expires_at),
    }


def _case_commitment_for(
    manifest: QwenEvaluationManifestV1,
    case_id: str,
) -> Commitment:
    try:
        index = manifest.case_ids.index(case_id)
        return manifest.case_commitments[index]
    except (IndexError, ValueError):
        raise PermissionError("qwen_evaluation_evidence_invalid") from None


def _provider_request_commitment_body(
    *,
    manifest: QwenEvaluationManifestV1,
    case_id: str,
    case_commitment: Commitment,
    provider: Literal["openai", "qwen"],
    model: str,
) -> dict[str, object]:
    return {
        "schema_version": "tuntun.qwen-evaluation-provider-request.v1",
        "manifest_commitment": manifest.manifest_commitment.model_dump(mode="json"),
        "case_id": case_id,
        "case_commitment": case_commitment.model_dump(mode="json"),
        "provider": provider,
        "model": model,
        "purpose": "cloud_reasoning",
        "candidate_snapshot": manifest.candidate_snapshot,
        "prompt_sha256": manifest.prompt_sha256,
        "policy_sha256": manifest.policy_sha256,
    }


class LoadedQwenEvaluationEvidence:
    def __init__(
        self,
        *,
        commitment_root: bytes,
        key_id: str,
        records: Mapping[str, str],
    ) -> None:
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("qwen evaluation evidence commitment root must be 32 bytes")
        if type(key_id) is not str or not key_id:
            raise ValueError("qwen evaluation evidence key id required")
        for key, value in records.items():
            if type(key) is not str or type(value) is not str:
                raise TypeError("loaded qwen evaluation evidence must be string records")
        self._root = commitment_root
        self._key_id = key_id
        self._records = dict(records)

    def require_manifest_commitment_and_corpus_digest(
        self,
        manifest: QwenEvaluationManifestV1,
        now: datetime,
    ) -> None:
        current = _aware_utc(now)
        if not manifest.issued_at.astimezone(UTC) <= current < manifest.expires_at.astimezone(UTC):
            raise PermissionError("qwen_evaluation_evidence_invalid")
        row = self._select_required(_manifest_key(manifest.manifest_commitment))
        if row != canonical_bytes(manifest).decode("utf-8"):
            raise PermissionError("qwen_evaluation_evidence_invalid")

    def require_exact_provider_usage_latency_and_score(
        self,
        manifest: QwenEvaluationManifestV1,
        row: QwenEvaluationRowRefV1,
        now: datetime,
    ) -> VerifiedQwenEvaluationRowV1:
        current = _aware_utc(now)
        raw = self._select_required(_evidence_key(manifest.manifest_commitment, row.case_id))
        receipt = _parse_contract_value(QwenEvaluationRowEvidenceReceiptV1, raw)
        body = _receipt_commitment_body(
            manifest_commitment=receipt.manifest_commitment,
            case_id=receipt.case_id,
            qwen_attempt_receipt_id=receipt.qwen_attempt_receipt_id,
            qwen_usage_receipt_id=receipt.qwen_usage_receipt_id,
            sol_attempt_receipt_id=receipt.sol_attempt_receipt_id,
            sol_usage_receipt_id=receipt.sol_usage_receipt_id,
            scorer_receipt_id=receipt.scorer_receipt_id,
            row=receipt.row,
            issued_at=receipt.issued_at,
            expires_at=receipt.expires_at,
        )
        expected_receipt_commitment = self._commit(_RECEIPT_PURPOSE, canonical_mapping_bytes(body))
        expected_row_commitment = self._commit(
            _ROW_PURPOSE,
            canonical_mapping_bytes(receipt.row.model_dump(mode="json")),
        )
        if (
            not _commitment_equal(expected_receipt_commitment, receipt.receipt_commitment)
            or not _commitment_equal(receipt.manifest_commitment, manifest.manifest_commitment)
            or receipt.case_id != row.case_id
            or receipt.qwen_attempt_receipt_id != row.qwen_attempt_receipt_id
            or receipt.qwen_usage_receipt_id != row.qwen_usage_receipt_id
            or receipt.sol_attempt_receipt_id != row.sol_attempt_receipt_id
            or receipt.sol_usage_receipt_id != row.sol_usage_receipt_id
            or receipt.scorer_receipt_id != row.scorer_receipt_id
            or not _commitment_equal(expected_row_commitment, row.row_commitment)
            or current < receipt.issued_at.astimezone(UTC)
            or current >= receipt.expires_at.astimezone(UTC)
        ):
            raise PermissionError("qwen_evaluation_evidence_invalid")
        return receipt.row

    def _select_required(self, key: str) -> str:
        try:
            return self._records[key]
        except KeyError:
            raise PermissionError("qwen_evaluation_evidence_invalid") from None

    def _commit(self, purpose: str, body: bytes) -> Commitment:
        return commit_private(self._root, self._key_id, purpose, body)


class SqlQwenEvaluationEvidenceStore:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        *,
        commitment_root: bytes,
        key_id: str,
        clock: QwenEvaluationClock,
        usage_evidence: BudgetEvidenceService | None = None,
    ) -> None:
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("qwen evaluation evidence commitment root must be 32 bytes")
        if type(key_id) is not str or not key_id:
            raise ValueError("qwen evaluation evidence key id required")
        self._uow_factory = uow_factory
        self._root = commitment_root
        self._key_id = key_id
        self._clock = clock
        self._usage_evidence = usage_evidence

    async def issue_verified_rows(
        self,
        manifest_value: object,
        rows_value: Iterable[object],
    ) -> tuple[QwenEvaluationRowRefV1, ...]:
        current = _aware_utc(self._clock.now())
        manifest = _parse_contract_value(QwenEvaluationManifestV1, manifest_value)
        if not manifest.issued_at.astimezone(UTC) <= current < manifest.expires_at.astimezone(UTC):
            raise PermissionError("qwen_evaluation_evidence_invalid")
        rows = tuple(
            _parse_contract_value(
                QwenEvaluationRowAssemblyInputV1,
                row,
                max_bytes=8_192,
            )
            for row in rows_value
        )
        if len(rows) != 240 or tuple(row.case_id for row in rows) != manifest.case_ids:
            raise PermissionError("qwen_evaluation_evidence_invalid")

        refs: list[str] = []

        async with self._uow_factory() as uow:
            await uow.run_sync(lambda tx: self._put_manifest(tx, manifest, current))
            for row in rows:

                def assemble_and_put(
                    transaction: UnitOfWorkProtocol,
                    item: QwenEvaluationRowAssemblyInputV1 = row,
                ) -> str:
                    ref, receipt = self._assemble_receipt(transaction, manifest, item, current)
                    self._put_receipt(transaction, receipt, current)
                    return canonical_bytes(ref).decode("utf-8")

                refs.append(await uow.run_sync(assemble_and_put))
            await uow.commit()
        return tuple(_parse_contract_value(QwenEvaluationRowRefV1, ref) for ref in refs)

    async def load_scoring_evidence(
        self,
        manifest_value: object,
        rows_value: Iterable[object],
    ) -> LoadedQwenEvaluationEvidence:
        manifest = _parse_contract_value(QwenEvaluationManifestV1, manifest_value)
        rows = tuple(
            _parse_contract_value(
                QwenEvaluationRowRefV1,
                row,
                max_bytes=8_192,
            )
            for row in rows_value
        )
        keys = (self.manifest_key(manifest.manifest_commitment),) + tuple(
            self.evidence_key(manifest.manifest_commitment, row.case_id) for row in rows
        )

        def select(transaction: UnitOfWorkProtocol) -> dict[str, str]:
            records: dict[str, str] = {}
            for key in keys:
                raw = self._select_text(transaction, key)
                if raw is None:
                    raise PermissionError("qwen_evaluation_evidence_invalid")
                records[key] = raw
            return records

        async with self._uow_factory() as uow:
            records = await uow.run_sync(select)
            await uow.rollback()
        return LoadedQwenEvaluationEvidence(
            commitment_root=self._root,
            key_id=self._key_id,
            records=records,
        )

    def evidence_key(self, manifest_commitment: object, case_id: object) -> str:
        return _evidence_key(manifest_commitment, case_id)

    def manifest_key(self, manifest_commitment: object) -> str:
        return _manifest_key(manifest_commitment)

    def latency_key(
        self,
        manifest_commitment: object,
        case_id: object,
        provider_call_id: object,
    ) -> str:
        commitment = _parse_contract_value(Commitment, manifest_commitment)
        if type(case_id) is not str or type(provider_call_id) is not UUID:
            raise TypeError("latency key requires exact case id and provider call id")
        return (
            "provider.qwen.evaluation-latency."
            f"{_commitment_digest(commitment)}.{case_id}.{provider_call_id}"
        )

    def scorer_key(
        self,
        manifest_commitment: object,
        case_id: object,
        qwen_provider_call_id: object,
        sol_provider_call_id: object,
    ) -> str:
        commitment = _parse_contract_value(Commitment, manifest_commitment)
        if (
            type(case_id) is not str
            or type(qwen_provider_call_id) is not UUID
            or type(sol_provider_call_id) is not UUID
        ):
            raise TypeError("scorer key requires exact case id and provider call ids")
        return (
            "provider.qwen.evaluation-scorer."
            f"{_commitment_digest(commitment)}.{case_id}."
            f"{qwen_provider_call_id}.{sol_provider_call_id}"
        )

    def put_latency_receipt_in_transaction(
        self,
        transaction: UnitOfWorkProtocol,
        receipt: QwenEvaluationLatencyReceiptV1,
        now: datetime,
    ) -> None:
        if type(receipt) is not QwenEvaluationLatencyReceiptV1:
            raise TypeError("latency receipt must be exact")
        current = _aware_utc(now)
        self._require_latency_commitment(receipt, current)
        self._put(
            transaction,
            key=self.latency_key(
                receipt.manifest_commitment,
                receipt.case_id,
                receipt.provider_call_id,
            ),
            value=canonical_bytes(receipt).decode("utf-8"),
            now=current,
        )

    def put_scorer_receipt_in_transaction(
        self,
        transaction: UnitOfWorkProtocol,
        receipt: QwenEvaluationScorerReceiptV1,
        now: datetime,
    ) -> None:
        if type(receipt) is not QwenEvaluationScorerReceiptV1:
            raise TypeError("scorer receipt must be exact")
        current = _aware_utc(now)
        self._require_scorer_commitment(receipt, current)
        self._put(
            transaction,
            key=self.scorer_key(
                receipt.manifest_commitment,
                receipt.case_id,
                receipt.qwen_provider_call_id,
                receipt.sol_provider_call_id,
            ),
            value=canonical_bytes(receipt).decode("utf-8"),
            now=current,
        )

    def _assemble_receipt(
        self,
        transaction: UnitOfWorkProtocol,
        manifest: QwenEvaluationManifestV1,
        row: QwenEvaluationRowAssemblyInputV1,
        current: datetime,
    ) -> tuple[QwenEvaluationRowRefV1, QwenEvaluationRowEvidenceReceiptV1]:
        qwen_usage, qwen_cost = self._require_provider_usage(
            transaction,
            manifest=manifest,
            case_id=row.case_id,
            provider_call_id=row.qwen_provider_call_id,
            provider="qwen",
            model=manifest.candidate_model,
            now=current,
        )
        sol_usage, sol_cost = self._require_provider_usage(
            transaction,
            manifest=manifest,
            case_id=row.case_id,
            provider_call_id=row.sol_provider_call_id,
            provider="openai",
            model=manifest.baseline_model,
            now=current,
        )
        qwen_latency = self._require_latency_receipt(
            transaction,
            manifest,
            row.case_id,
            row.qwen_provider_call_id,
            provider="qwen",
            model=manifest.candidate_model,
            now=current,
        )
        sol_latency = self._require_latency_receipt(
            transaction,
            manifest,
            row.case_id,
            row.sol_provider_call_id,
            provider="openai",
            model=manifest.baseline_model,
            now=current,
        )
        scorer = self._require_scorer_receipt(transaction, manifest, row, current)
        if (
            scorer.household_identifier_present
            or qwen_latency.expires_at != manifest.expires_at
            or sol_latency.expires_at != manifest.expires_at
            or scorer.expires_at != manifest.expires_at
            or scorer.scorer_version != manifest.scorer_version
            or scorer.scorer_sha256 != manifest.scorer_sha256
            or qwen_usage.provider != "qwen"
            or sol_usage.provider != "openai"
        ):
            raise PermissionError("qwen_evaluation_evidence_invalid")
        verified = VerifiedQwenEvaluationRowV1(
            case_id=row.case_id,
            language_ok=scorer.language_ok,
            critical_ok=scorer.critical_ok,
            schema_ok=scorer.schema_ok,
            qwen_relevance_micros=scorer.qwen_relevance_micros,
            sol_relevance_micros=scorer.sol_relevance_micros,
            qwen_correctness_micros=scorer.qwen_correctness_micros,
            sol_correctness_micros=scorer.sol_correctness_micros,
            qwen_personality_micros=scorer.qwen_personality_micros,
            sol_personality_micros=scorer.sol_personality_micros,
            qwen_ttft_ms=qwen_latency.ttft_ms,
            sol_ttft_ms=sol_latency.ttft_ms,
            qwen_cost_micros_sgd=qwen_cost,
            sol_cost_micros_sgd=sol_cost,
        )
        row_commitment = self._commit(
            _ROW_PURPOSE,
            canonical_mapping_bytes(verified.model_dump(mode="json")),
        )
        ref = QwenEvaluationRowRefV1(
            schema_version="tuntun.qwen-evaluation-row-ref.v1",
            case_id=row.case_id,
            qwen_attempt_receipt_id=row.qwen_provider_call_id,
            qwen_usage_receipt_id=qwen_usage.receipt_id,
            sol_attempt_receipt_id=row.sol_provider_call_id,
            sol_usage_receipt_id=sol_usage.receipt_id,
            scorer_receipt_id=scorer.receipt_id,
            row_commitment=row_commitment,
        )
        body = _receipt_commitment_body(
            manifest_commitment=manifest.manifest_commitment,
            case_id=row.case_id,
            qwen_attempt_receipt_id=ref.qwen_attempt_receipt_id,
            qwen_usage_receipt_id=ref.qwen_usage_receipt_id,
            sol_attempt_receipt_id=ref.sol_attempt_receipt_id,
            sol_usage_receipt_id=ref.sol_usage_receipt_id,
            scorer_receipt_id=ref.scorer_receipt_id,
            row=verified,
            issued_at=current,
            expires_at=manifest.expires_at,
        )
        receipt = QwenEvaluationRowEvidenceReceiptV1(
            schema_version="tuntun.qwen-evaluation-row-evidence.v1",
            manifest_commitment=manifest.manifest_commitment,
            case_id=row.case_id,
            qwen_attempt_receipt_id=ref.qwen_attempt_receipt_id,
            qwen_usage_receipt_id=ref.qwen_usage_receipt_id,
            sol_attempt_receipt_id=ref.sol_attempt_receipt_id,
            sol_usage_receipt_id=ref.sol_usage_receipt_id,
            scorer_receipt_id=ref.scorer_receipt_id,
            qwen_provider="qwen",
            qwen_model=manifest.candidate_model,
            sol_provider="openai",
            sol_model=manifest.baseline_model,
            row=verified,
            issued_at=current,
            expires_at=manifest.expires_at,
            receipt_commitment=self._commit(_RECEIPT_PURPOSE, canonical_mapping_bytes(body)),
        )
        return ref, receipt

    def _require_provider_usage(
        self,
        transaction: UnitOfWorkProtocol,
        *,
        manifest: QwenEvaluationManifestV1,
        case_id: str,
        provider_call_id: UUID,
        provider: Literal["openai", "qwen"],
        model: str,
        now: datetime,
    ) -> tuple[ProviderUsageReceiptV1, int]:
        if self._usage_evidence is None:
            raise PermissionError("qwen_evaluation_evidence_invalid")
        call = self._select_mapping(transaction, "provider_calls", provider_call_id)
        self._require_provider_request_commitment(
            call,
            manifest=manifest,
            case_id=case_id,
            provider=provider,
            model=model,
        )
        reservation_id = self._require_uuid_text(call.get("budget_reservation_id"))
        reservation = self._select_mapping(transaction, "budget_reservations", reservation_id)
        ledger = self._select_mapping_by_reservation(transaction, reservation_id)
        try:
            receipt = self._usage_evidence.require_provider_usage_receipt(call, reservation, now)
        except (BudgetEvidenceQuarantined, PermissionError, TypeError, ValueError):
            raise PermissionError("qwen_evaluation_evidence_invalid") from None
        if (
            call.get("provider") != provider
            or call.get("model") != model
            or call.get("purpose") != "cloud_reasoning"
            or call.get("category") != "llm"
            or call.get("outcome") != "succeeded"
            or call.get("transport_phase") != "finished"
            or call.get("finished_at") is None
            or reservation.get("provider") != provider
            or reservation.get("model") != model
            or reservation.get("category") != "llm"
            or reservation.get("state") != "settled"
            or reservation.get("settled_at") is None
            or ledger.get("provider_usage_receipt_json") != call.get("provider_usage_json")
            or ledger.get("provider_usage_receipt_key_id")
            != call.get("provider_usage_receipt_key_id")
            or ledger.get("provider_usage_receipt_hmac_b64")
            != call.get("provider_usage_receipt_hmac_b64")
            or ledger.get("usage_json") is None
        ):
            raise PermissionError("qwen_evaluation_evidence_invalid")
        charged = ledger.get("charged_micros_sgd")
        if type(charged) is not int:
            raise PermissionError("qwen_evaluation_evidence_invalid")
        if charged <= 0:
            raise PermissionError("qwen_evaluation_evidence_invalid")
        return receipt, charged

    def _require_provider_request_commitment(
        self,
        call: Mapping[str, object],
        *,
        manifest: QwenEvaluationManifestV1,
        case_id: str,
        provider: Literal["openai", "qwen"],
        model: str,
    ) -> None:
        case_commitment = _case_commitment_for(manifest, case_id)
        expected = self._commit(
            "provider.request.cloud_reasoning",
            canonical_mapping_bytes(
                _provider_request_commitment_body(
                    manifest=manifest,
                    case_id=case_id,
                    case_commitment=case_commitment,
                    provider=provider,
                    model=model,
                )
            ),
        )
        request_hmac_b64 = call.get("request_hmac_b64")
        if (
            call.get("request_hmac_key_id") != expected.key_id
            or type(request_hmac_b64) is not str
            or not hmac.compare_digest(request_hmac_b64, expected.value_b64)
        ):
            raise PermissionError("qwen_evaluation_evidence_invalid")

    def _require_latency_receipt(
        self,
        transaction: UnitOfWorkProtocol,
        manifest: QwenEvaluationManifestV1,
        case_id: str,
        provider_call_id: UUID,
        *,
        provider: Literal["openai", "qwen"],
        model: str,
        now: datetime,
    ) -> QwenEvaluationLatencyReceiptV1:
        raw = self._select_text(
            transaction, self.latency_key(manifest.manifest_commitment, case_id, provider_call_id)
        )
        if raw is None:
            raise PermissionError("qwen_evaluation_evidence_invalid")
        receipt = _parse_contract_value(QwenEvaluationLatencyReceiptV1, raw)
        if (
            receipt.case_id != case_id
            or receipt.provider_call_id != provider_call_id
            or receipt.provider != provider
            or receipt.model != model
            or not _commitment_equal(receipt.manifest_commitment, manifest.manifest_commitment)
        ):
            raise PermissionError("qwen_evaluation_evidence_invalid")
        self._require_latency_commitment(receipt, now)
        return receipt

    def _require_scorer_receipt(
        self,
        transaction: UnitOfWorkProtocol,
        manifest: QwenEvaluationManifestV1,
        row: QwenEvaluationRowAssemblyInputV1,
        now: datetime,
    ) -> QwenEvaluationScorerReceiptV1:
        raw = self._select_text(
            transaction,
            self.scorer_key(
                manifest.manifest_commitment,
                row.case_id,
                row.qwen_provider_call_id,
                row.sol_provider_call_id,
            ),
        )
        if raw is None:
            raise PermissionError("qwen_evaluation_evidence_invalid")
        receipt = _parse_contract_value(QwenEvaluationScorerReceiptV1, raw)
        if (
            receipt.case_id != row.case_id
            or receipt.qwen_provider_call_id != row.qwen_provider_call_id
            or receipt.sol_provider_call_id != row.sol_provider_call_id
            or not _commitment_equal(receipt.manifest_commitment, manifest.manifest_commitment)
        ):
            raise PermissionError("qwen_evaluation_evidence_invalid")
        self._require_scorer_commitment(receipt, now)
        return receipt

    def _require_latency_commitment(
        self,
        receipt: QwenEvaluationLatencyReceiptV1,
        now: datetime,
    ) -> None:
        body = receipt.model_dump(mode="json", exclude={"receipt_commitment"})
        expected = self._commit(_LATENCY_PURPOSE, canonical_mapping_bytes(body))
        if (
            not _commitment_equal(expected, receipt.receipt_commitment)
            or now < receipt.issued_at.astimezone(UTC)
            or now >= receipt.expires_at.astimezone(UTC)
        ):
            raise PermissionError("qwen_evaluation_evidence_invalid")

    def _require_scorer_commitment(
        self,
        receipt: QwenEvaluationScorerReceiptV1,
        now: datetime,
    ) -> None:
        body = receipt.model_dump(mode="json", exclude={"receipt_commitment"})
        expected = self._commit(_SCORER_PURPOSE, canonical_mapping_bytes(body))
        if (
            not _commitment_equal(expected, receipt.receipt_commitment)
            or now < receipt.issued_at.astimezone(UTC)
            or now >= receipt.expires_at.astimezone(UTC)
        ):
            raise PermissionError("qwen_evaluation_evidence_invalid")

    @staticmethod
    def _select_mapping(
        transaction: UnitOfWorkProtocol,
        table: Literal["provider_calls", "budget_reservations"],
        row_id: UUID,
    ) -> dict[str, object]:
        row = (
            transaction.exec_driver_sql(
                f"SELECT * FROM {table} WHERE id=?",
                (str(row_id),),
            )
            .mappings()
            .fetchone()
        )
        if row is None:
            raise PermissionError("qwen_evaluation_evidence_invalid")
        return dict(row)

    @staticmethod
    def _select_mapping_by_reservation(
        transaction: UnitOfWorkProtocol,
        reservation_id: UUID,
    ) -> dict[str, object]:
        row = (
            transaction.exec_driver_sql(
                "SELECT * FROM cost_ledger WHERE reservation_id=?",
                (str(reservation_id),),
            )
            .mappings()
            .fetchone()
        )
        if row is None:
            raise PermissionError("qwen_evaluation_evidence_invalid")
        return dict(row)

    @staticmethod
    def _require_uuid_text(value: object) -> UUID:
        try:
            return UUID(str(value))
        except Exception:
            raise PermissionError("qwen_evaluation_evidence_invalid") from None

    def _commit(self, purpose: str, body: bytes) -> Commitment:
        return commit_private(self._root, self._key_id, purpose, body)

    def _put_manifest(
        self,
        transaction: UnitOfWorkProtocol,
        manifest: QwenEvaluationManifestV1,
        now: datetime,
    ) -> None:
        self._put(
            transaction,
            key=self.manifest_key(manifest.manifest_commitment),
            value=canonical_bytes(manifest).decode("utf-8"),
            now=now,
        )

    def _put_receipt(
        self,
        transaction: UnitOfWorkProtocol,
        receipt: QwenEvaluationRowEvidenceReceiptV1,
        now: datetime,
    ) -> None:
        self._put(
            transaction,
            key=self.evidence_key(receipt.manifest_commitment, receipt.case_id),
            value=canonical_bytes(receipt).decode("utf-8"),
            now=now,
        )

    @staticmethod
    def _put(
        transaction: UnitOfWorkProtocol,
        *,
        key: str,
        value: str,
        now: datetime,
    ) -> None:
        changed = transaction.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?) "
            "ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json,"
            "version=runtime_settings.version+1,updated_at=excluded.updated_at",
            (key, value, utc_storage(now)),
        ).rowcount
        if changed != 1:
            raise PermissionError("qwen_evaluation_evidence_invalid")

    @staticmethod
    def _select_text(transaction: UnitOfWorkProtocol, key: str) -> str | None:
        row = transaction.exec_driver_sql(
            "SELECT value_json FROM runtime_settings WHERE key=?",
            (key,),
        ).fetchone()
        if row is None:
            return None
        if type(row[0]) is not str:
            raise PermissionError("qwen_evaluation_evidence_invalid")
        return row[0]
