from __future__ import annotations

import hashlib
import hmac
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Annotated, Literal, Protocol, cast
from uuid import UUID, uuid4

import rfc8785
from pydantic import AwareDatetime, Field, model_validator
from rfc8785._impl import _Value as Rfc8785Value
from sqlalchemy import Engine
from tuntun_contracts.base import (
    Commitment,
    ContractModel,
    ContractParseError,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_contract_json,
)
from tuntun_contracts.commitments import commit_private
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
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
    return hashlib.sha256(
        canonical_mapping_bytes(commitment.model_dump(mode="json"))
    ).hexdigest()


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


class SqlQwenEvaluationEvidenceStore:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        *,
        commitment_root: bytes,
        key_id: str,
        clock: QwenEvaluationClock,
    ) -> None:
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("qwen evaluation evidence commitment root must be 32 bytes")
        if type(key_id) is not str or not key_id:
            raise ValueError("qwen evaluation evidence key id required")
        self._uow_factory = uow_factory
        self._root = commitment_root
        self._key_id = key_id
        self._clock = clock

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
                VerifiedQwenEvaluationRowV1,
                row,
                max_bytes=8_192,
            )
            for row in rows_value
        )
        if len(rows) != 240 or tuple(row.case_id for row in rows) != manifest.case_ids:
            raise PermissionError("qwen_evaluation_evidence_invalid")

        receipts: list[QwenEvaluationRowEvidenceReceiptV1] = []
        refs: list[QwenEvaluationRowRefV1] = []
        for row in rows:
            row_commitment = self._commit(
                _ROW_PURPOSE,
                canonical_mapping_bytes(row.model_dump(mode="json")),
            )
            qwen_attempt_receipt_id = uuid4()
            qwen_usage_receipt_id = uuid4()
            sol_attempt_receipt_id = uuid4()
            sol_usage_receipt_id = uuid4()
            scorer_receipt_id = uuid4()
            ref = QwenEvaluationRowRefV1(
                schema_version="tuntun.qwen-evaluation-row-ref.v1",
                case_id=row.case_id,
                qwen_attempt_receipt_id=qwen_attempt_receipt_id,
                qwen_usage_receipt_id=qwen_usage_receipt_id,
                sol_attempt_receipt_id=sol_attempt_receipt_id,
                sol_usage_receipt_id=sol_usage_receipt_id,
                scorer_receipt_id=scorer_receipt_id,
                row_commitment=row_commitment,
            )
            body = _receipt_commitment_body(
                manifest_commitment=manifest.manifest_commitment,
                case_id=row.case_id,
                qwen_attempt_receipt_id=qwen_attempt_receipt_id,
                qwen_usage_receipt_id=qwen_usage_receipt_id,
                sol_attempt_receipt_id=sol_attempt_receipt_id,
                sol_usage_receipt_id=sol_usage_receipt_id,
                scorer_receipt_id=scorer_receipt_id,
                row=row,
                issued_at=current,
                expires_at=manifest.expires_at,
            )
            receipt = QwenEvaluationRowEvidenceReceiptV1(
                schema_version="tuntun.qwen-evaluation-row-evidence.v1",
                manifest_commitment=manifest.manifest_commitment,
                case_id=row.case_id,
                qwen_attempt_receipt_id=qwen_attempt_receipt_id,
                qwen_usage_receipt_id=qwen_usage_receipt_id,
                sol_attempt_receipt_id=sol_attempt_receipt_id,
                sol_usage_receipt_id=sol_usage_receipt_id,
                scorer_receipt_id=scorer_receipt_id,
                qwen_provider="qwen",
                qwen_model=manifest.candidate_model,
                sol_provider="openai",
                sol_model=manifest.baseline_model,
                row=row,
                issued_at=current,
                expires_at=manifest.expires_at,
                receipt_commitment=self._commit(_RECEIPT_PURPOSE, canonical_mapping_bytes(body)),
            )
            refs.append(ref)
            receipts.append(receipt)

        async with self._uow_factory() as uow:
            await uow.run_sync(
                lambda tx: self._put_manifest(tx, manifest, current)
            )
            for receipt in receipts:
                def put_receipt(
                    transaction: UnitOfWorkProtocol,
                    item: QwenEvaluationRowEvidenceReceiptV1 = receipt,
                ) -> None:
                    self._put_receipt(transaction, item, current)

                await uow.run_sync(put_receipt)
            await uow.commit()
        return tuple(refs)

    def require_manifest_commitment_and_corpus_digest(
        self,
        manifest: QwenEvaluationManifestV1,
        now: datetime,
    ) -> None:
        current = _aware_utc(now)
        if not manifest.issued_at.astimezone(UTC) <= current < manifest.expires_at.astimezone(UTC):
            raise PermissionError("qwen_evaluation_evidence_invalid")
        row = self._sync_select(self.manifest_key(manifest.manifest_commitment))
        if row is None or row != canonical_bytes(manifest).decode("utf-8"):
            raise PermissionError("qwen_evaluation_evidence_invalid")

    def require_exact_provider_usage_latency_and_score(
        self,
        manifest: QwenEvaluationManifestV1,
        row: QwenEvaluationRowRefV1,
        now: datetime,
    ) -> VerifiedQwenEvaluationRowV1:
        current = _aware_utc(now)
        raw = self._sync_select(self.evidence_key(manifest.manifest_commitment, row.case_id))
        if raw is None:
            raise PermissionError("qwen_evaluation_evidence_invalid")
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

    def evidence_key(self, manifest_commitment: object, case_id: object) -> str:
        commitment = _parse_contract_value(Commitment, manifest_commitment)
        if type(case_id) is not str:
            raise TypeError("case_id must be an exact string")
        return f"provider.qwen.evaluation-evidence.{_commitment_digest(commitment)}.{case_id}"

    def manifest_key(self, manifest_commitment: object) -> str:
        commitment = _parse_contract_value(Commitment, manifest_commitment)
        return f"provider.qwen.evaluation-manifest.{_commitment_digest(commitment)}"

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

    def _sync_select(self, key: str) -> str | None:
        engine = getattr(self._uow_factory, "_engine", None)
        if not isinstance(engine, Engine):
            raise PermissionError("qwen_evaluation_evidence_requires_engine_backed_reader")
        with UnitOfWork(engine) as uow:
            value = self._select_text(uow, key)
            uow.rollback()
            return value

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
