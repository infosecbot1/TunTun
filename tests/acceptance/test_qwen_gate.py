from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
import rfc8785
from pydantic import ValidationError
from tuntun_contracts.base import Commitment, canonical_mapping_bytes
from tuntun_contracts.budget import LlmUsageUnits
from tuntun_contracts.commitments import commit_private
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.storage_time import utc_storage

from evals.scorers.provider_comparison import score_report

pytest_plugins = ("tests.fixtures.provider_routes",)

_ROOT = b"e" * 32
_KEY_ID = "qwen-eval-v1"
_BUDGET_ROOT = b"u" * 32
_BUDGET_KEY_ID = "budget-usage-v1"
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


def _case_commitment_from_manifest(
    manifest: dict[str, object],
    case_id: str,
) -> Commitment:
    case_ids = tuple(str(item) for item in manifest["case_ids"])
    commitments = tuple(manifest["case_commitments"])
    index = case_ids.index(case_id)
    return Commitment.model_validate(commitments[index], strict=True)


def _expected_eval_provider_request_commitment(
    manifest: dict[str, object],
    *,
    case_id: str,
    provider: str,
    model: str,
) -> Commitment:
    return commit_private(
        _ROOT,
        _KEY_ID,
        "provider.request.cloud_reasoning",
        canonical_mapping_bytes(
            {
                "schema_version": "tuntun.qwen-evaluation-provider-request.v1",
                "manifest_commitment": manifest["manifest_commitment"],
                "case_id": case_id,
                "case_commitment": _case_commitment_from_manifest(
                    manifest,
                    case_id,
                ).model_dump(mode="json"),
                "provider": provider,
                "model": model,
                "purpose": "cloud_reasoning",
                "candidate_snapshot": manifest["candidate_snapshot"],
                "prompt_sha256": manifest["prompt_sha256"],
                "policy_sha256": manifest["policy_sha256"],
            }
        ),
    )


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


def _provider_call_pair(
    budget_evidence: BudgetEvidenceService,
    *,
    manifest: dict[str, object],
    case_id: str,
    provider: str,
    model: str,
    cost_micros_sgd: int,
    usage: LlmUsageUnits,
) -> dict[str, object]:
    request_id = uuid4()
    attempt_id = uuid4()
    authorization_id = uuid4()
    reservation_id = uuid4()
    call_id = uuid4()
    route = SimpleNamespace(
        budget_reservation_id=reservation_id,
        request_id=request_id,
        attempt_id=attempt_id,
        authorization_id=authorization_id,
        provider=provider,
        model=model,
    )
    receipt = budget_evidence.attest_provider_usage(
        call_id=call_id,
        route=route,
        category="llm",
        accounting_basis="provider_reported_exact",
        billable_usage=usage,
        provider_response_identifier=f"{provider}-{case_id}",
    )
    usage_json = budget_evidence.canonical_usage(receipt.billable_usage)
    receipt_json = budget_evidence.canonical_receipt(receipt)
    request_commitment = _expected_eval_provider_request_commitment(
        manifest,
        case_id=case_id,
        provider=provider,
        model=model,
    )
    return {
        "authorization_id": authorization_id,
        "call_id": call_id,
        "cost_micros_sgd": cost_micros_sgd,
        "model": model,
        "provider": provider,
        "receipt": receipt,
        "receipt_json": receipt_json,
        "request_commitment": request_commitment,
        "request_id": request_id,
        "attempt_id": attempt_id,
        "reservation_id": reservation_id,
        "usage": usage,
        "usage_json": usage_json,
    }


def _latency_receipt_body(
    manifest: dict[str, object],
    *,
    case_id: str,
    provider_call_id,
    provider: str,
    model: str,
    ttft_ms: int,
) -> dict[str, object]:
    return {
        "schema_version": "tuntun.qwen-evaluation-latency-receipt.v1",
        "manifest_commitment": manifest["manifest_commitment"],
        "case_id": case_id,
        "provider_call_id": str(provider_call_id),
        "provider": provider,
        "model": model,
        "ttft_ms": ttft_ms,
        "issued_at": (_NOW - timedelta(minutes=5)).isoformat().replace("+00:00", "Z"),
        "expires_at": manifest["expires_at"],
    }


def _scorer_receipt_body(
    manifest: dict[str, object],
    row: dict[str, object],
    *,
    qwen_provider_call_id,
    sol_provider_call_id,
) -> dict[str, object]:
    return {
        "schema_version": "tuntun.qwen-evaluation-scorer-receipt.v1",
        "receipt_id": str(uuid4()),
        "manifest_commitment": manifest["manifest_commitment"],
        "case_id": row["case_id"],
        "qwen_provider_call_id": str(qwen_provider_call_id),
        "sol_provider_call_id": str(sol_provider_call_id),
        "language_ok": row["language_ok"],
        "critical_ok": row["critical_ok"],
        "schema_ok": row["schema_ok"],
        "qwen_relevance_micros": row["qwen_relevance_micros"],
        "sol_relevance_micros": row["sol_relevance_micros"],
        "qwen_correctness_micros": row["qwen_correctness_micros"],
        "sol_correctness_micros": row["sol_correctness_micros"],
        "qwen_personality_micros": row["qwen_personality_micros"],
        "sol_personality_micros": row["sol_personality_micros"],
        "scorer_version": manifest["scorer_version"],
        "scorer_sha256": manifest["scorer_sha256"],
        "household_identifier_present": False,
        "issued_at": (_NOW - timedelta(minutes=5)).isoformat().replace("+00:00", "Z"),
        "expires_at": manifest["expires_at"],
    }


async def _seed_sql_qwen_evaluation_records(
    route_uow_factory,
    store,
    manifest: dict[str, object],
    rows: tuple[dict[str, object], ...],
    budget_evidence: BudgetEvidenceService,
) -> tuple[dict[str, object], ...]:
    from tuntun_core.services.providers.qwen_evaluation_evidence import (
        QwenEvaluationLatencyReceiptV1,
        QwenEvaluationScorerReceiptV1,
    )

    assembly_inputs: list[dict[str, object]] = []
    timestamp = utc_storage(_NOW)

    def seed(transaction) -> None:
        for row in rows:
            case_id = str(row["case_id"])
            qwen = _provider_call_pair(
                budget_evidence,
                manifest=manifest,
                case_id=case_id,
                provider="qwen",
                model="qwen3.7-plus",
                cost_micros_sgd=int(row["qwen_cost_micros_sgd"]),
                usage=LlmUsageUnits(category="llm", input_tokens=7, output_tokens=3),
            )
            sol = _provider_call_pair(
                budget_evidence,
                manifest=manifest,
                case_id=case_id,
                provider="openai",
                model="gpt-5.6-sol",
                cost_micros_sgd=int(row["sol_cost_micros_sgd"]),
                usage=LlmUsageUnits(category="llm", input_tokens=11, output_tokens=4),
            )
            for record in (qwen, sol):
                transaction.exec_driver_sql(
                    "INSERT INTO budget_reservations("
                    "id,request_id,attempt_id,month_key,category,provider,model,outcome,"
                    "reserved_micros_sgd,charged_micros_sgd,usage_ceiling_json,"
                    "price_snapshot_json,primary_accounting_basis,missing_evidence_policy,"
                    "pricing_version,price_source_sha256,fx_version,fx_source_sha256,"
                    "pricing_commitment_key_id,pricing_commitment_hmac_b64,estimate_overrun,"
                    "state,gateway_ordering_version,transport_phase,created_at,expires_at,"
                    "settled_at,reconciled_at) VALUES("
                    "?,?,?,?,?,'" + str(record["provider"]) + "',?,"
                    "'allow',10,?,?,'{\"price\":\"bound\"}',"
                    "'provider_reported_exact','freeze_unknown_overage','eval-pricing-v1',"
                    "'dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd',"
                    "'eval-fx-v1',"
                    "'eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee',"
                    "'pricing-v1','AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=',0,"
                    "'settled',1,'finished',?,?,?,?)",
                    (
                        str(record["reservation_id"]),
                        str(record["request_id"]),
                        str(record["attempt_id"]),
                        "2026-09",
                        "llm",
                        str(record["model"]),
                        int(record["cost_micros_sgd"]),
                        budget_evidence.canonical_usage(record["usage"]),
                        timestamp,
                        utc_storage(_NOW + timedelta(days=1)),
                        timestamp,
                        timestamp,
                    ),
                )
                transaction.exec_driver_sql(
                    "INSERT INTO provider_calls("
                    "id,request_id,attempt_id,authorization_id,budget_reservation_id,purpose,"
                    "provider,model,redaction_receipt_id,request_hmac_key_id,request_hmac_b64,"
                    "category,outcome,gateway_ordering_version,transport_phase,"
                    "provider_usage_json,provider_usage_receipt_key_id,"
                    "provider_usage_receipt_hmac_b64,started_at,finished_at) "
                    "VALUES(?,?,?,?,?,'cloud_reasoning',?,?,NULL,?,?,'llm','succeeded',"
                    "1,'finished',?,?,?,?,?)",
                    (
                        str(record["call_id"]),
                        str(record["request_id"]),
                        str(record["attempt_id"]),
                        str(record["authorization_id"]),
                        str(record["reservation_id"]),
                        str(record["provider"]),
                        str(record["model"]),
                        record["request_commitment"].key_id,
                        record["request_commitment"].value_b64,
                        record["receipt_json"],
                        record["receipt"].receipt_commitment.key_id,
                        record["receipt"].receipt_commitment.value_b64,
                        timestamp,
                        timestamp,
                    ),
                )
                transaction.exec_driver_sql(
                    "INSERT INTO cost_ledger("
                    "id,reservation_id,month_key,reserved_micros_sgd,charged_micros_sgd,"
                    "usage_json,provider_usage_receipt_json,provider_usage_receipt_key_id,"
                    "provider_usage_receipt_hmac_b64,accounting_basis,"
                    "reservation_primary_accounting_basis,reservation_missing_evidence_policy,"
                    "conservative_estimate_used,estimate_overrun,hard_cap_exceeded,"
                    "pricing_version,price_source_sha256,fx_version,fx_source_sha256,"
                    "settled_at) VALUES(?,?,?,10,?,?,?,?,?,'provider_reported_exact',"
                    "'provider_reported_exact','freeze_unknown_overage',0,0,0,"
                    "'eval-pricing-v1',"
                    "'dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd',"
                    "'eval-fx-v1',"
                    "'eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee',?)",
                    (
                        str(uuid4()),
                        str(record["reservation_id"]),
                        "2026-09",
                        int(record["cost_micros_sgd"]),
                        record["usage_json"],
                        record["receipt_json"],
                        record["receipt"].receipt_commitment.key_id,
                        record["receipt"].receipt_commitment.value_b64,
                        timestamp,
                    ),
                )
            for body in (
                _latency_receipt_body(
                    manifest,
                    case_id=case_id,
                    provider_call_id=qwen["call_id"],
                    provider="qwen",
                    model="qwen3.7-plus",
                    ttft_ms=int(row["qwen_ttft_ms"]),
                ),
                _latency_receipt_body(
                    manifest,
                    case_id=case_id,
                    provider_call_id=sol["call_id"],
                    provider="openai",
                    model="gpt-5.6-sol",
                    ttft_ms=int(row["sol_ttft_ms"]),
                ),
            ):
                body["receipt_commitment"] = _commit(
                    "qwen.evaluation-latency.v1",
                    body,
                ).model_dump(mode="json")
                store.put_latency_receipt_in_transaction(
                    transaction,
                    QwenEvaluationLatencyReceiptV1.model_validate_json(
                        rfc8785.dumps(body),
                        strict=True,
                    ),
                    _NOW,
                )
            scorer_body = _scorer_receipt_body(
                manifest,
                row,
                qwen_provider_call_id=qwen["call_id"],
                sol_provider_call_id=sol["call_id"],
            )
            scorer_body["receipt_commitment"] = _commit(
                "qwen.evaluation-scorer.v1",
                scorer_body,
            ).model_dump(mode="json")
            store.put_scorer_receipt_in_transaction(
                transaction,
                QwenEvaluationScorerReceiptV1.model_validate_json(
                    rfc8785.dumps(scorer_body),
                    strict=True,
                ),
                _NOW,
            )
            assembly_inputs.append(
                {
                    "schema_version": "tuntun.qwen-evaluation-row-assembly-input.v1",
                    "case_id": case_id,
                    "qwen_provider_call_id": str(qwen["call_id"]),
                    "sol_provider_call_id": str(sol["call_id"]),
                }
            )

    async with route_uow_factory() as uow:
        await uow.run_sync(seed)
        await uow.commit()
    return tuple(assembly_inputs)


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
        "row_commitment": _commit("qwen.evaluation-row.v1", tampered_row).model_dump(mode="json")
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
async def test_sql_qwen_evaluation_evidence_rejects_caller_supplied_metric_rows(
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

    with pytest.raises(PermissionError, match="qwen_evaluation_evidence_invalid"):
        await store.issue_verified_rows(manifest, rows)


@pytest.mark.asyncio
async def test_sql_qwen_evaluation_evidence_issuer_reader_scores_only_persisted_receipts(
    route_uow_factory,
) -> None:
    from tuntun_core.services.providers.qwen_evaluation_evidence import (
        SqlQwenEvaluationEvidenceStore,
    )

    rows = _rows()
    manifest = _manifest(tuple(row["case_id"] for row in rows))
    clock = type("Clock", (), {"now": lambda self: _NOW})()
    budget_evidence = BudgetEvidenceService(_BUDGET_ROOT, _BUDGET_KEY_ID, clock)
    store = SqlQwenEvaluationEvidenceStore(
        route_uow_factory,
        commitment_root=_ROOT,
        key_id=_KEY_ID,
        clock=clock,
        usage_evidence=budget_evidence,
    )

    assembly_inputs = await _seed_sql_qwen_evaluation_records(
        route_uow_factory,
        store,
        manifest,
        rows,
        budget_evidence,
    )
    refs = await store.issue_verified_rows(manifest, assembly_inputs)
    evidence = await store.load_scoring_evidence(manifest, refs)
    report = score_report(manifest, refs, evidence, CommitmentService(), _NOW)

    assert report.accepted is True
    first_key = store.evidence_key(manifest["manifest_commitment"], rows[0]["case_id"])
    async with route_uow_factory() as uow:
        await uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE runtime_settings SET value_json=replace(value_json,?,?) WHERE key=?",
                    ('"critical_ok":true', '"critical_ok":false', first_key),
                ).rowcount
            )
        )
        await uow.commit()

    tampered_evidence = await store.load_scoring_evidence(manifest, refs)
    with pytest.raises(PermissionError, match="qwen_evaluation_evidence_invalid"):
        score_report(manifest, refs, tampered_evidence, CommitmentService(), _NOW)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mutation",
    ("different_case", "different_provider", "wrong_key_id"),
)
async def test_sql_qwen_eval_rejects_provider_request_hmac_not_bound_to_manifest_case(
    route_uow_factory,
    mutation: str,
) -> None:
    from tuntun_core.services.providers.qwen_evaluation_evidence import (
        SqlQwenEvaluationEvidenceStore,
    )

    rows = _rows()
    manifest = _manifest(tuple(row["case_id"] for row in rows))
    clock = type("Clock", (), {"now": lambda self: _NOW})()
    budget_evidence = BudgetEvidenceService(_BUDGET_ROOT, _BUDGET_KEY_ID, clock)
    store = SqlQwenEvaluationEvidenceStore(
        route_uow_factory,
        commitment_root=_ROOT,
        key_id=_KEY_ID,
        clock=clock,
        usage_evidence=budget_evidence,
    )

    assembly_inputs = await _seed_sql_qwen_evaluation_records(
        route_uow_factory,
        store,
        manifest,
        rows,
        budget_evidence,
    )
    first_case = str(rows[0]["case_id"])
    second_case = str(rows[1]["case_id"])
    if mutation == "different_case":
        replacement = _expected_eval_provider_request_commitment(
            manifest,
            case_id=second_case,
            provider="qwen",
            model="qwen3.7-plus",
        )
    elif mutation == "different_provider":
        replacement = _expected_eval_provider_request_commitment(
            manifest,
            case_id=first_case,
            provider="openai",
            model="gpt-5.6-sol",
        )
    else:
        replacement = Commitment(
            algorithm="HMAC-SHA-256",
            key_id="wrong-evaluation-key",
            value_b64="A" * 43 + "=",
        )
    qwen_call_id = assembly_inputs[0]["qwen_provider_call_id"]
    async with route_uow_factory() as uow:
        await uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE provider_calls SET request_hmac_key_id=?,request_hmac_b64=? WHERE id=?",
                    (
                        replacement.key_id,
                        replacement.value_b64,
                        str(qwen_call_id),
                    ),
                ).rowcount
            )
        )
        await uow.commit()

    with pytest.raises(PermissionError, match="qwen_evaluation_evidence_invalid"):
        await store.issue_verified_rows(manifest, assembly_inputs)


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


def test_checked_in_qwen_scorer_manifest_is_the_scoring_manifest_consumed_by_activation() -> None:
    from evals.scorers.provider_comparison import load_qwen_evaluation_manifest

    cases_path = Path("evals/cases/qwen-fallback.jsonl")
    inventory_path = Path("evals/cases/qwen-fallback.manifest.json")
    scorer_manifest_path = Path("evals/cases/qwen-fallback.scorer-manifest.json")

    rows = [json.loads(line) for line in cases_path.read_text(encoding="utf-8").splitlines()]
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    scorer_manifest = load_qwen_evaluation_manifest(scorer_manifest_path)

    assert scorer_manifest.case_ids == tuple(row["case_id"] for row in rows)
    assert scorer_manifest.case_ids == tuple(item["case_id"] for item in inventory["ordered_cases"])
    assert scorer_manifest.corpus_classification == "synthetic_public_deidentified"
    assert scorer_manifest.corpus_sha256 == inventory["corpus_sha256"]
    assert scorer_manifest.candidate_provider == "qwen"
    assert scorer_manifest.baseline_provider == "openai"
