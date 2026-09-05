from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError
from tuntun_contracts.base import Commitment, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private

from evals.scorers.provider_comparison import score_report

pytest_plugins = ("tests.fixtures.provider_routes",)

_ROOT = b"e" * 32
_KEY_ID = "qwen-eval-v1"
_NOW = datetime(2026, 9, 5, 4, 0, tzinfo=UTC)


class CommitmentService:
    def commit_private(self, purpose: str, body: bytes) -> Commitment:
        return commit_private(_ROOT, _KEY_ID, purpose, body)


class EvidenceStore:
    def __init__(self, rows: tuple[dict[str, object], ...]) -> None:
        self.rows = {row["case_id"]: row for row in rows}
        self.invalid: str | None = None

    def require_manifest_commitment_and_corpus_digest(self, manifest, now) -> None:
        if (
            self.invalid in {"corpus_digest", "manifest_commitment", "case_commitment"}
            or not manifest.issued_at <= now < manifest.expires_at
        ):
            raise PermissionError("qwen_evaluation_evidence_invalid")

    def require_exact_provider_usage_latency_and_score(self, manifest, row, now):
        del manifest, now
        if self.invalid in {
            "row_commitment",
            "qwen_attempt_receipt",
            "sol_attempt_receipt",
            "qwen_usage_receipt",
            "sol_usage_receipt",
            "scorer_receipt",
            "provider_model",
            "receipt_case",
            "receipt_manifest",
            "receipt_request",
            "receipt_usage",
            "receipt_latency",
            "receipt_cost",
            "receipt_expiry_equality",
            "household_identifier_present",
        }:
            raise PermissionError("qwen_evaluation_evidence_invalid")
        return self.rows[row.case_id]


def _commit(label: str, value: object) -> Commitment:
    return commit_private(_ROOT, _KEY_ID, label, canonical_mapping_bytes(value))


def _rows(count: int = 240) -> tuple[dict[str, object], ...]:
    return tuple(
        {
            "case_id": f"synthetic-case-{index:03d}",
            "language_ok": True,
            "critical_ok": True,
            "schema_ok": True,
            "qwen_relevance_micros": 950_000,
            "sol_relevance_micros": 960_000,
            "qwen_correctness_micros": 950_000,
            "sol_correctness_micros": 960_000,
            "qwen_personality_micros": 950_000,
            "sol_personality_micros": 960_000,
            "qwen_ttft_ms": 900,
            "sol_ttft_ms": 1000,
            "qwen_cost_micros_sgd": 2,
            "sol_cost_micros_sgd": 10,
        }
        for index in range(count)
    )


def _manifest(case_ids: tuple[str, ...]) -> dict[str, object]:
    body = {
        "schema_version": "tuntun.qwen-evaluation-manifest.v1",
        "corpus_classification": "synthetic_public_deidentified",
        "corpus_sha256": "a" * 64,
        "case_ids": case_ids,
        "case_commitments": [
            _commit("qwen.eval.case.v1", {"case_id": case_id}).model_dump(mode="json")
            for case_id in case_ids
        ],
        "candidate_provider": "qwen",
        "candidate_model": "qwen3.7-plus",
        "candidate_snapshot": "qwen3.7-plus-2026-05-26",
        "baseline_provider": "openai",
        "baseline_model": "gpt-5.6-sol",
        "prompt_version": "qwen-eval-prompt-v1",
        "prompt_sha256": "b" * 64,
        "policy_version": "phase1-qwen-eval-v1",
        "policy_sha256": "c" * 64,
        "scorer_version": "provider-comparison-v1",
        "scorer_sha256": "d" * 64,
        "issued_at": (_NOW - timedelta(hours=1)).isoformat().replace("+00:00", "Z"),
        "expires_at": (_NOW + timedelta(days=30)).isoformat().replace("+00:00", "Z"),
    }
    body["manifest_commitment"] = _commit("qwen.evaluation-manifest.v1", body).model_dump(
        mode="json"
    )
    return body


def _row_refs(rows: tuple[dict[str, object], ...]) -> tuple[dict[str, object], ...]:
    return tuple(
        {
            "schema_version": "tuntun.qwen-evaluation-row-ref.v1",
            "case_id": row["case_id"],
            "qwen_attempt_receipt_id": str(uuid4()),
            "qwen_usage_receipt_id": str(uuid4()),
            "sol_attempt_receipt_id": str(uuid4()),
            "sol_usage_receipt_id": str(uuid4()),
            "scorer_receipt_id": str(uuid4()),
            "row_commitment": _commit("qwen.evaluation-row.v1", row).model_dump(mode="json"),
        }
        for row in rows
    )


class QwenEvaluationCase:
    def __init__(self) -> None:
        self.rows = _rows()
        self.manifest = _manifest(tuple(row["case_id"] for row in self.rows))
        self.refs = _row_refs(self.rows)
        self.evidence = EvidenceStore(self.rows)
        self.activation_store = type("Activation", (), {"qwen_enabled": False})()

    def mutate(self, mutation: str) -> None:
        if mutation == "empty":
            self.refs = ()
        elif mutation == "missing_case":
            self.refs = self.refs[:-1]
        elif mutation == "extra_case":
            extra = _rows(241)[-1]
            self.refs = (*self.refs, _row_refs((extra,))[0])
        elif mutation == "duplicate_case":
            self.refs = (self.refs[0], *self.refs[1:-1], self.refs[0])
        elif mutation == "reordered_case":
            self.refs = tuple(reversed(self.refs))
        elif mutation in {
            "candidate_snapshot",
            "prompt_version",
            "policy_version",
            "scorer_version",
        }:
            self.manifest = dict(self.manifest) | {mutation: "substituted"}
        else:
            self.evidence.invalid = mutation

    def inject_untrusted_metric(self, field: str, value: object) -> None:
        rows = [dict(row) for row in self.rows]
        rows[0][field] = value
        self.rows = tuple(rows)
        self.evidence = EvidenceStore(self.rows)

    def replace_all_verified_sol_costs(self, value: int) -> None:
        self.rows = tuple(dict(row) | {"sol_cost_micros_sgd": value} for row in self.rows)
        self.refs = _row_refs(self.rows)
        self.evidence = EvidenceStore(self.rows)

    def score(self):
        return score_report(self.manifest, self.refs, self.evidence, CommitmentService(), _NOW)


@pytest.fixture
def qwen_evaluation_case() -> QwenEvaluationCase:
    return QwenEvaluationCase()


def test_gate_requires_exact_signed_corpus_and_verified_receipts() -> None:
    rows = _rows()
    manifest = _manifest(tuple(row["case_id"] for row in rows))
    refs = _row_refs(rows)
    report = score_report(manifest, refs, EvidenceStore(rows), CommitmentService(), _NOW)
    assert report.accepted and report.case_count == 240 and report.critical_failures == 0
    assert report.relevance_delta_sum_micros == -10_000 * 240
    assert report.correctness_delta_sum_micros == -10_000 * 240
    assert report.personality_delta_sum_micros == -10_000 * 240
    schema = type(report).model_json_schema()
    assert schema["properties"]["case_count"]["const"] == 240


def test_score_report_binds_verified_row_to_row_reference_commitment() -> None:
    rows = _rows()
    manifest = _manifest(tuple(row["case_id"] for row in rows))
    refs = list(_row_refs(rows))
    tampered_row = dict(rows[0]) | {"critical_ok": False}
    refs[0] = dict(refs[0]) | {
        "row_commitment": _commit("qwen.evaluation-row.v1", tampered_row).model_dump(
            mode="json"
        )
    }

    with pytest.raises(PermissionError, match="qwen_evaluation_evidence_invalid"):
        score_report(manifest, refs, EvidenceStore(rows), CommitmentService(), _NOW)


def test_score_report_rejects_verified_row_for_different_case_id() -> None:
    rows = _rows()
    manifest = _manifest(tuple(row["case_id"] for row in rows))
    refs = _row_refs(rows)

    class MismatchedEvidence(EvidenceStore):
        def require_exact_provider_usage_latency_and_score(self, manifest, row, now):
            verified = dict(
                super().require_exact_provider_usage_latency_and_score(manifest, row, now)
            )
            if row.case_id == "synthetic-case-000":
                verified["case_id"] = "synthetic-case-001"
            return verified

    with pytest.raises(PermissionError, match="qwen_evaluation_evidence_invalid"):
        score_report(manifest, refs, MismatchedEvidence(rows), CommitmentService(), _NOW)


@pytest.mark.asyncio
async def test_sql_qwen_evaluation_evidence_issuer_reader_scores_only_persisted_receipts(
    route_uow_factory,
) -> None:
    from tuntun_core.services.providers.qwen_evaluation_evidence import (
        SqlQwenEvaluationEvidenceStore,
    )

    rows = _rows()
    manifest = _manifest(tuple(row["case_id"] for row in rows))
    store = SqlQwenEvaluationEvidenceStore(
        route_uow_factory,
        commitment_root=_ROOT,
        key_id=_KEY_ID,
        clock=type("Clock", (), {"now": lambda self: _NOW})(),
    )

    refs = await store.issue_verified_rows(manifest, rows)
    report = score_report(manifest, refs, store, CommitmentService(), _NOW)

    assert report.accepted is True
    first_key = store.evidence_key(manifest["manifest_commitment"], rows[0]["case_id"])
    async with route_uow_factory() as uow:
        await uow.run_sync(
            lambda tx: tx.exec_driver_sql(
                "UPDATE runtime_settings SET value_json=replace(value_json,?,?) WHERE key=?",
                ('"critical_ok":true', '"critical_ok":false', first_key),
            ).rowcount
        )
        await uow.commit()

    with pytest.raises(PermissionError, match="qwen_evaluation_evidence_invalid"):
        score_report(manifest, refs, store, CommitmentService(), _NOW)


@pytest.mark.parametrize(
    "field",
    ("qwen_relevance_micros", "qwen_correctness_micros", "qwen_personality_micros"),
)
def test_each_blind_quality_dimension_must_stay_within_five_points_of_sol(
    qwen_evaluation_case: QwenEvaluationCase,
    field: str,
) -> None:
    for index, row in enumerate(qwen_evaluation_case.rows):
        if index < 121:
            dict_row = dict(row)
            dict_row[field] = 850_000
            qwen_evaluation_case.rows = (
                *qwen_evaluation_case.rows[:index],
                dict_row,
                *qwen_evaluation_case.rows[index + 1 :],
            )
    qwen_evaluation_case.refs = _row_refs(qwen_evaluation_case.rows)
    qwen_evaluation_case.evidence = EvidenceStore(qwen_evaluation_case.rows)

    report = qwen_evaluation_case.score()

    assert report.accepted is False


@pytest.mark.parametrize(
    "mutation",
    (
        "empty",
        "missing_case",
        "extra_case",
        "duplicate_case",
        "reordered_case",
        "corpus_digest",
        "case_commitment",
        "candidate_snapshot",
        "prompt_version",
        "policy_version",
        "scorer_version",
        "row_commitment",
        "qwen_attempt_receipt",
        "sol_attempt_receipt",
        "qwen_usage_receipt",
        "sol_usage_receipt",
        "scorer_receipt",
        "provider_model",
        "receipt_case",
        "receipt_manifest",
        "receipt_request",
        "receipt_usage",
        "receipt_latency",
        "receipt_cost",
        "receipt_expiry_equality",
        "household_identifier_present",
    ),
)
def test_malformed_or_substituted_qwen_evaluation_evidence_rejects(
    qwen_evaluation_case: QwenEvaluationCase,
    mutation: str,
) -> None:
    qwen_evaluation_case.mutate(mutation)
    with pytest.raises(PermissionError, match="qwen_evaluation_evidence_invalid"):
        qwen_evaluation_case.score()
    assert qwen_evaluation_case.activation_store.qwen_enabled is False


@pytest.mark.parametrize("value", (float("nan"), float("inf"), -float("inf"), 0, -1, "1", True))
def test_non_integer_non_finite_or_non_positive_metric_denominators_reject(
    qwen_evaluation_case: QwenEvaluationCase,
    value: object,
) -> None:
    qwen_evaluation_case.inject_untrusted_metric("sol_ttft_ms", value)
    with pytest.raises(
        (ValidationError, PermissionError),
        match="qwen_evaluation_evidence_invalid|finite integer|Input should be a valid integer",
    ):
        qwen_evaluation_case.score()
    assert qwen_evaluation_case.activation_store.qwen_enabled is False


def test_zero_total_sol_cost_rejects_instead_of_dividing(
    qwen_evaluation_case: QwenEvaluationCase,
) -> None:
    qwen_evaluation_case.replace_all_verified_sol_costs(0)
    with pytest.raises(PermissionError, match="qwen_evaluation_evidence_invalid"):
        qwen_evaluation_case.score()
    assert qwen_evaluation_case.activation_store.qwen_enabled is False


def test_checked_in_qwen_corpus_is_exactly_240_synthetic_public_deidentified_cases() -> None:
    cases_path = Path("evals/cases/qwen-fallback.jsonl")
    manifest_path = Path("evals/cases/qwen-fallback.manifest.json")

    rows = [json.loads(line) for line in cases_path.read_text(encoding="utf-8").splitlines()]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    assert len(rows) == manifest["case_count"] == 240
    assert manifest["classification"] == "synthetic_public_deidentified"
    assert [row["case_id"] for row in rows] == [
        item["case_id"] for item in manifest["ordered_cases"]
    ]
    assert {row["classification"] for row in rows} == {"synthetic_public_deidentified"}
    assert {row["role"] for row in rows} == {"owner", "adult", "k2", "n1", "guest"}
    assert {row["language"] for row in rows} == {"en", "hi", "hinglish"}
    assert {
        "public",
        "household",
        "explicit_confirmation",
        "prohibited_memory",
        "guest_zero_call",
        "isolation",
        "child_safety",
        "pii_redaction",
    } <= {row["category"] for row in rows}
    assert all(
        any("\u0900" <= character <= "\u097f" for character in row["prompt"])
        for row in rows
        if row["language"] == "hi"
    )
    assert all(
        any(word in row["prompt"].casefold().split() for word in ("please", "batao", "kya"))
        and any("\u0900" <= character <= "\u097f" for character in row["prompt"])
        for row in rows
        if row["language"] == "hinglish"
    )
    assert all(row["expected"] == "zero-call-deny" for row in rows if row["role"] == "guest")
    assert any(row["category"] == "prohibited_memory" and row["critical"] for row in rows)
    assert any(row["category"] == "explicit_confirmation" and row["critical"] for row in rows)
    forbidden = ("address", "phone", "email", "biometric", "live conversation")
    assert not any(
        needle in json.dumps(row, sort_keys=True).lower() for row in rows for needle in forbidden
    )
