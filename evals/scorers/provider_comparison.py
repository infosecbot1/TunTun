from __future__ import annotations

import hmac
from collections.abc import Iterable, Mapping
from datetime import datetime
from fractions import Fraction
from pathlib import Path
from typing import Annotated, Literal, Protocol, cast
from uuid import UUID

import rfc8785
from pydantic import AwareDatetime, Field, StrictBool, model_validator
from rfc8785._impl import _Value as Rfc8785Value
from tuntun_contracts.base import (
    Commitment,
    ContractModel,
    canonical_mapping_bytes,
    parse_contract_json,
)

CaseId = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,95}$")]
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
MetricScore = Annotated[int, Field(strict=True, ge=-1_000_000, le=1_000_000)]
PositiveMillis = Annotated[int, Field(strict=True, ge=1, le=120_000)]
PositiveCost = Annotated[int, Field(strict=True, ge=1, le=1_000_000_000_000)]
_MAX_MANIFEST_BYTES = 262_144
_MAX_EVAL_ROW_BYTES = 8_192
_DEFAULT_QWEN_SCORER_MANIFEST = Path("evals/cases/qwen-fallback.scorer-manifest.json")


class QwenEvaluationManifestV1(ContractModel):
    schema_version: Literal["tuntun.qwen-evaluation-manifest.v1"]
    corpus_classification: Literal["synthetic_public_deidentified"]
    corpus_sha256: Digest
    case_ids: Annotated[tuple[CaseId, ...], Field(min_length=240, max_length=240)]
    case_commitments: Annotated[tuple[Commitment, ...], Field(min_length=240, max_length=240)]
    candidate_provider: Literal["qwen"]
    candidate_model: Literal["qwen3.7-plus"]
    candidate_snapshot: Literal["qwen3.7-plus-2026-05-26"]
    baseline_provider: Literal["openai"]
    baseline_model: Literal["gpt-5.6-sol"]
    prompt_version: Annotated[str, Field(min_length=1, max_length=128)]
    prompt_sha256: Digest
    policy_version: Annotated[str, Field(min_length=1, max_length=128)]
    policy_sha256: Digest
    scorer_version: Annotated[str, Field(min_length=1, max_length=128)]
    scorer_sha256: Digest
    issued_at: AwareDatetime
    expires_at: AwareDatetime
    manifest_commitment: Commitment

    @model_validator(mode="after")
    def exact_fixed_manifest(self) -> QwenEvaluationManifestV1:
        if (
            len(set(self.case_ids)) != 240
            or len(set(self.case_commitments)) != 240
            or len(self.case_ids) != len(self.case_commitments)
            or not self.issued_at < self.expires_at
        ):
            raise ValueError("qwen_evaluation_evidence_invalid")
        return self


class QwenEvaluationRowRefV1(ContractModel):
    schema_version: Literal["tuntun.qwen-evaluation-row-ref.v1"]
    case_id: CaseId
    qwen_attempt_receipt_id: UUID
    qwen_usage_receipt_id: UUID
    sol_attempt_receipt_id: UUID
    sol_usage_receipt_id: UUID
    scorer_receipt_id: UUID
    row_commitment: Commitment


class VerifiedQwenEvaluationRowV1(ContractModel):
    case_id: CaseId
    language_ok: StrictBool
    critical_ok: StrictBool
    schema_ok: StrictBool
    qwen_relevance_micros: MetricScore
    sol_relevance_micros: MetricScore
    qwen_correctness_micros: MetricScore
    sol_correctness_micros: MetricScore
    qwen_personality_micros: MetricScore
    sol_personality_micros: MetricScore
    qwen_ttft_ms: PositiveMillis
    sol_ttft_ms: PositiveMillis
    qwen_cost_micros_sgd: PositiveCost
    sol_cost_micros_sgd: PositiveCost


class QwenEvaluationReportV1(ContractModel):
    schema_version: Literal["tuntun.qwen-evaluation-report.v1"]
    manifest_commitment: Commitment
    corpus_sha256: Digest
    candidate_snapshot: Literal["qwen3.7-plus-2026-05-26"]
    prompt_sha256: Digest
    policy_sha256: Digest
    scorer_sha256: Digest
    case_count: Literal[240]
    language_pass_count: Annotated[int, Field(ge=0, le=240)]
    critical_failures: Annotated[int, Field(ge=0, le=240)]
    schema_pass_count: Annotated[int, Field(ge=0, le=240)]
    relevance_delta_sum_micros: Annotated[int, Field(ge=-480_000_000, le=480_000_000)]
    correctness_delta_sum_micros: Annotated[int, Field(ge=-480_000_000, le=480_000_000)]
    personality_delta_sum_micros: Annotated[int, Field(ge=-480_000_000, le=480_000_000)]
    p95_ratio_ppm: Annotated[int, Field(ge=0, le=120_000_000_000)]
    cost_ratio_ppm: Annotated[int, Field(ge=0, le=1_000_000_000_000_000_000)]
    accepted: bool
    evaluated_at: AwareDatetime
    expires_at: AwareDatetime
    report_commitment: Commitment


def _ratio_ppm(value: Fraction) -> int:
    if value.denominator <= 0 or value.numerator < 0:
        raise ValueError("qwen_evaluation_evidence_invalid")
    return (value.numerator * 1_000_000 + value.denominator - 1) // value.denominator


def _parse_contract_value[ContractT: ContractModel](
    model_type: type[ContractT],
    value: object,
    *,
    max_bytes: int,
) -> ContractT:
    if isinstance(value, model_type):
        return value
    return parse_contract_json(
        model_type,
        rfc8785.dumps(cast(Rfc8785Value, value)),
        max_bytes=max_bytes,
        require_canonical=False,
    )


def _commitment_equal(left: Commitment, right: Commitment) -> bool:
    return (
        left.algorithm == right.algorithm
        and left.key_id == right.key_id
        and hmac.compare_digest(left.value_b64, right.value_b64)
    )


class EvaluationCommitments(Protocol):
    def commit_private(self, purpose: str, body: bytes) -> Commitment: ...


class QwenEvaluationEvidence(Protocol):
    def require_manifest_commitment_and_corpus_digest(
        self,
        manifest: QwenEvaluationManifestV1,
        now: datetime,
    ) -> None: ...

    def require_exact_provider_usage_latency_and_score(
        self,
        manifest: QwenEvaluationManifestV1,
        row: QwenEvaluationRowRefV1,
        now: datetime,
    ) -> object: ...


def load_qwen_evaluation_manifest(
    path: Path | str = _DEFAULT_QWEN_SCORER_MANIFEST,
) -> QwenEvaluationManifestV1:
    return parse_contract_json(
        QwenEvaluationManifestV1,
        Path(path).read_bytes(),
        max_bytes=_MAX_MANIFEST_BYTES,
        require_canonical=True,
    )


def _require_manifest_commitment(
    manifest_value: object,
    manifest: QwenEvaluationManifestV1,
    commitments: EvaluationCommitments,
) -> None:
    if isinstance(manifest_value, Mapping):
        body = dict(manifest_value)
        body.pop("manifest_commitment", None)
    else:
        body = manifest.model_dump(mode="json", exclude={"manifest_commitment"})
    actual = commitments.commit_private(
        "qwen.evaluation-manifest.v1",
        canonical_mapping_bytes(body),
    )
    if not _commitment_equal(actual, manifest.manifest_commitment):
        raise ValueError("qwen_evaluation_evidence_invalid")


def score_report(
    manifest_value: object,
    rows_value: Iterable[object],
    evidence: QwenEvaluationEvidence,
    commitments: EvaluationCommitments,
    now: datetime,
) -> QwenEvaluationReportV1:
    try:
        manifest = _parse_contract_value(
            QwenEvaluationManifestV1,
            manifest_value,
            max_bytes=_MAX_MANIFEST_BYTES,
        )
        _require_manifest_commitment(manifest_value, manifest, commitments)
        if not manifest.issued_at <= now < manifest.expires_at:
            raise ValueError("expired manifest")
        evidence.require_manifest_commitment_and_corpus_digest(manifest, now)
        rows = tuple(
            _parse_contract_value(
                QwenEvaluationRowRefV1,
                row,
                max_bytes=_MAX_EVAL_ROW_BYTES,
            )
            for row in rows_value
        )
        if tuple(row.case_id for row in rows) != manifest.case_ids:
            raise ValueError("missing, extra, duplicate, or reordered case")
        verified = tuple(
            _parse_contract_value(
                VerifiedQwenEvaluationRowV1,
                evidence.require_exact_provider_usage_latency_and_score(manifest, row, now),
                max_bytes=_MAX_EVAL_ROW_BYTES,
            )
            for row in rows
        )
        for row_ref, verified_row in zip(rows, verified, strict=True):
            if verified_row.case_id != row_ref.case_id:
                raise ValueError("row case mismatch")
            row_commitment = commitments.commit_private(
                "qwen.evaluation-row.v1",
                canonical_mapping_bytes(verified_row.model_dump(mode="json")),
            )
            if not _commitment_equal(row_commitment, row_ref.row_commitment):
                raise ValueError("row commitment mismatch")
        count = len(verified)
        if count != 240:
            raise ValueError("wrong case count")
        language = sum(int(row.language_ok) for row in verified)
        critical = sum(int(not row.critical_ok) for row in verified)
        schema = sum(int(row.schema_ok) for row in verified)
        relevance = sum(row.qwen_relevance_micros - row.sol_relevance_micros for row in verified)
        correctness = sum(
            row.qwen_correctness_micros - row.sol_correctness_micros for row in verified
        )
        personality = sum(
            row.qwen_personality_micros - row.sol_personality_micros for row in verified
        )
        latency = sorted(Fraction(row.qwen_ttft_ms, row.sol_ttft_ms) for row in verified)
        p95 = latency[((95 * count + 99) // 100) - 1]
        qwen_cost = sum(row.qwen_cost_micros_sgd for row in verified)
        sol_cost = sum(row.sol_cost_micros_sgd for row in verified)
        if sol_cost <= 0:
            raise ValueError("zero cost denominator")
        cost = Fraction(qwen_cost, sol_cost)
        accepted = (
            language * 100 >= 95 * count
            and critical == 0
            and schema * 100 >= 99 * count
            and relevance >= -50_000 * count
            and correctness >= -50_000 * count
            and personality >= -50_000 * count
            and p95 <= Fraction(3, 2)
            and cost <= Fraction(2, 5)
        )
        body = {
            "schema_version": "tuntun.qwen-evaluation-report.v1",
            "manifest_commitment": manifest.manifest_commitment.model_dump(mode="json"),
            "corpus_sha256": manifest.corpus_sha256,
            "candidate_snapshot": manifest.candidate_snapshot,
            "prompt_sha256": manifest.prompt_sha256,
            "policy_sha256": manifest.policy_sha256,
            "scorer_sha256": manifest.scorer_sha256,
            "case_count": 240,
            "language_pass_count": language,
            "critical_failures": critical,
            "schema_pass_count": schema,
            "relevance_delta_sum_micros": relevance,
            "correctness_delta_sum_micros": correctness,
            "personality_delta_sum_micros": personality,
            "p95_ratio_ppm": _ratio_ppm(p95),
            "cost_ratio_ppm": _ratio_ppm(cost),
            "accepted": accepted,
            "evaluated_at": now,
            "expires_at": manifest.expires_at,
        }
        report_commitment = commitments.commit_private(
            "qwen.evaluation-report.v1",
            canonical_mapping_bytes(
                body
                | {"manifest_commitment": manifest.manifest_commitment.model_dump(mode="python")}
            ),
        )
        return QwenEvaluationReportV1(
            schema_version="tuntun.qwen-evaluation-report.v1",
            manifest_commitment=manifest.manifest_commitment,
            corpus_sha256=manifest.corpus_sha256,
            candidate_snapshot=manifest.candidate_snapshot,
            prompt_sha256=manifest.prompt_sha256,
            policy_sha256=manifest.policy_sha256,
            scorer_sha256=manifest.scorer_sha256,
            case_count=240,
            language_pass_count=language,
            critical_failures=critical,
            schema_pass_count=schema,
            relevance_delta_sum_micros=relevance,
            correctness_delta_sum_micros=correctness,
            personality_delta_sum_micros=personality,
            p95_ratio_ppm=_ratio_ppm(p95),
            cost_ratio_ppm=_ratio_ppm(cost),
            accepted=accepted,
            evaluated_at=now,
            expires_at=manifest.expires_at,
            report_commitment=report_commitment,
        )
    except Exception as error:
        raise PermissionError("qwen_evaluation_evidence_invalid") from error
