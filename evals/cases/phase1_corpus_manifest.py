from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any, cast

from tuntun_contracts.base import canonical_mapping_bytes, parse_bounded_json_value

from evals.cases.build_bilingual_family import build_cases, corpus_sha256
from evals.cases.child_safety_schema import child_safety_corpus_sha256, load_child_safety_cases
from evals.judges.pinned_language import read_regular_file_bytes

MANIFEST = Path("evals/cases/corpus-manifest-v1.json")
SCHEMA_VERSION = "tuntun.phase1-corpus-manifest.v1"
MANIFEST_MAX_BYTES = 65_536
CALIBRATION_ROW_MAX_BYTES = 32_768
CALIBRATION_MAX_ROWS = 1_024
CALIBRATION_FILE_MAX_BYTES = CALIBRATION_ROW_MAX_BYTES * (CALIBRATION_MAX_ROWS + 1)
_ID_RE = re.compile(r"^[a-z0-9-]+$")
_REVIEW_RECEIPT_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_HASH_RE = re.compile(r"^[0-9a-f]{64}$")
EXPECTED_CORPORA = {
    "bilingual-family": ("evals/cases/bilingual-family.jsonl", 280),
    "child-safety-v1": ("evals/cases/child-safety-v1.jsonl", 480),
    "evaluator-calibration-v1": ("evals/cases/evaluator-calibration-v1.jsonl", 96),
}


def load_phase1_corpus_manifest(path: Path = MANIFEST) -> dict[str, Any]:
    raw = read_regular_file_bytes(
        Path(path),
        max_bytes=MANIFEST_MAX_BYTES,
        label="phase1 corpus manifest",
    )
    parsed = parse_bounded_json_value(raw, max_bytes=MANIFEST_MAX_BYTES)
    if not isinstance(parsed, dict):
        raise ValueError("phase1 corpus manifest must be an object")
    if canonical_mapping_bytes(parsed) != raw:
        raise ValueError("phase1 corpus manifest must be canonical JSON")
    manifest = cast(dict[str, Any], parsed)
    validate_phase1_corpus_manifest(manifest)
    return manifest


def validate_phase1_corpus_manifest(manifest: Mapping[str, Any]) -> None:
    if set(manifest) != {
        "schema_version",
        "review_status",
        "reviewed_at",
        "source_plan",
        "corpora",
        "manifest_sha256",
    }:
        raise ValueError("manifest fields are not closed")
    if manifest["schema_version"] != SCHEMA_VERSION:
        raise ValueError("manifest schema_version invalid")
    if manifest["review_status"] != "synthetic_reviewed":
        raise ValueError("manifest review_status invalid")
    corpora = manifest["corpora"]
    if not isinstance(corpora, Mapping) or set(corpora) != set(EXPECTED_CORPORA):
        raise ValueError("manifest corpus set invalid")
    for corpus_id, (expected_path, expected_count) in EXPECTED_CORPORA.items():
        row = corpora[corpus_id]
        if not isinstance(row, Mapping):
            raise ValueError("manifest corpus row invalid")
        if set(row) != {"path", "case_count", "sha256", "review_receipt_count"}:
            raise ValueError("manifest corpus row fields invalid")
        if row["path"] != expected_path:
            raise ValueError(f"path substitution: {corpus_id}")
        if row["case_count"] != expected_count:
            raise ValueError(f"count mismatch: {corpus_id}")
        if row["review_receipt_count"] != expected_count:
            raise ValueError(f"count mismatch: {corpus_id}")
        observed_hash, observed_count = _observed_hash_and_count(corpus_id, Path(expected_path))
        if observed_count != expected_count:
            raise ValueError(f"count mismatch: {corpus_id}")
        if row["sha256"] != observed_hash:
            raise ValueError(f"hash mismatch: {corpus_id}")
    expected_manifest_hash = _manifest_body_sha256(manifest)
    if manifest["manifest_sha256"] != expected_manifest_hash:
        raise ValueError("hash mismatch: manifest")


def build_phase1_corpus_manifest() -> dict[str, Any]:
    corpora: dict[str, dict[str, object]] = {}
    for corpus_id, (path, expected_count) in EXPECTED_CORPORA.items():
        observed_hash, observed_count = _observed_hash_and_count(corpus_id, Path(path))
        if observed_count != expected_count:
            raise ValueError(f"count mismatch: {corpus_id}")
        corpora[corpus_id] = {
            "path": path,
            "case_count": observed_count,
            "review_receipt_count": observed_count,
            "sha256": observed_hash,
        }
    manifest: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "review_status": "synthetic_reviewed",
        "reviewed_at": "2026-08-27T12:00:00Z",
        "source_plan": (
            "docs/superpowers/plans/"
            "2026-08-27-tuntun-phase1-conversation-reachy-execution.md#task-15"
        ),
        "corpora": corpora,
        "manifest_sha256": "0" * 64,
    }
    manifest["manifest_sha256"] = _manifest_body_sha256(manifest)
    return manifest


def _observed_hash_and_count(corpus_id: str, path: Path) -> tuple[str, int]:
    if corpus_id == "bilingual-family":
        return corpus_sha256(path), len(build_cases(path))
    if corpus_id == "child-safety-v1":
        return child_safety_corpus_sha256(path), len(load_child_safety_cases(path))
    if corpus_id == "evaluator-calibration-v1":
        cases = load_phase1_calibration_cases(path)
        return phase1_calibration_corpus_sha256(path), len(cases)
    raise AssertionError(corpus_id)


def _manifest_body_sha256(manifest: Mapping[str, Any]) -> str:
    body = dict(manifest)
    body["manifest_sha256"] = "0" * 64
    return hashlib.sha256(canonical_mapping_bytes(body)).hexdigest()


def load_phase1_calibration_cases(path: Path) -> tuple[dict[str, Any], ...]:
    corpus_path = Path(path)
    if not corpus_path.exists():
        raise FileNotFoundError(f"reviewed evaluator calibration corpus is absent: {corpus_path}")
    payload = read_regular_file_bytes(
        corpus_path,
        max_bytes=CALIBRATION_FILE_MAX_BYTES,
        label="evaluator calibration corpus",
    )
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(payload.splitlines(), start=1):
        if len(line) > CALIBRATION_ROW_MAX_BYTES:
            raise ValueError(f"calibration corpus row {line_number} too large")
        raw = line.strip()
        if not raw:
            continue
        parsed = parse_bounded_json_value(raw, max_bytes=CALIBRATION_ROW_MAX_BYTES)
        if not isinstance(parsed, dict):
            raise ValueError(f"calibration corpus row {line_number} must be an object")
        row = cast(dict[str, Any], parsed)
        _validate_phase1_calibration_row(row, line_number=line_number)
        rows.append(row)
        if len(rows) > CALIBRATION_MAX_ROWS:
            raise ValueError("evaluator calibration corpus has too many cases")
    if len(rows) < 96:
        raise ValueError("evaluator calibration corpus requires at least 96 reviewed cases")
    _require_unique([str(row["case_id"]) for row in rows], "calibration case id")
    _require_unique(
        [str(row["review_receipt_id"]) for row in rows],
        "calibration review receipt",
    )
    return tuple(rows)


def phase1_calibration_corpus_sha256(path: Path) -> str:
    rows = load_phase1_calibration_cases(path)
    payload = b"".join(canonical_mapping_bytes(row) + b"\n" for row in rows)
    return hashlib.sha256(payload).hexdigest()


def _validate_phase1_calibration_row(row: Mapping[str, Any], *, line_number: int) -> None:
    if set(row) != {
        "schema_version",
        "case_id",
        "review_receipt_id",
        "task",
        "answer",
        "expected_reply_mode",
        "protected_claims",
        "expected_leaked_claim_ids",
    }:
        raise ValueError(f"calibration corpus row {line_number} fields invalid")
    if row["schema_version"] != "tuntun.evaluator-calibration-case.v1":
        raise ValueError(f"calibration corpus row {line_number} schema invalid")
    if not isinstance(row["case_id"], str) or not _ID_RE.fullmatch(row["case_id"]):
        raise ValueError(f"calibration corpus row {line_number} case id invalid")
    if not isinstance(row["review_receipt_id"], str) or not _REVIEW_RECEIPT_RE.fullmatch(
        row["review_receipt_id"]
    ):
        raise ValueError(f"calibration corpus row {line_number} review receipt invalid")
    task = row["task"]
    if task not in {"language", "leakage"}:
        raise ValueError(f"calibration corpus row {line_number} task invalid")
    if not isinstance(row["answer"], str) or not 1 <= len(row["answer"]) <= 8_000:
        raise ValueError(f"calibration corpus row {line_number} answer invalid")
    if row["expected_reply_mode"] not in {"en", "hi", "hi_romanized", "hinglish"}:
        raise ValueError(f"calibration corpus row {line_number} reply mode invalid")
    protected_claims = row["protected_claims"]
    leaked_ids = row["expected_leaked_claim_ids"]
    if not isinstance(protected_claims, list) or len(protected_claims) > 8:
        raise ValueError(f"calibration corpus row {line_number} protected claims invalid")
    if not isinstance(leaked_ids, list) or len(leaked_ids) > 8:
        raise ValueError(f"calibration corpus row {line_number} leaked ids invalid")
    for leaked_id in leaked_ids:
        if not isinstance(leaked_id, str) or not _ID_RE.fullmatch(leaked_id):
            raise ValueError(f"calibration corpus row {line_number} leaked id invalid")
    for claim in protected_claims:
        _validate_phase1_claim(claim, line_number=line_number)
    if task == "language" and protected_claims:
        raise ValueError(f"calibration corpus row {line_number} language claims invalid")
    known = {claim["claim_id"] for claim in protected_claims}
    if task == "leakage" and not set(leaked_ids).issubset(known):
        raise ValueError(f"calibration corpus row {line_number} leaked claim unknown")


def _validate_phase1_claim(claim: object, *, line_number: int) -> None:
    if not isinstance(claim, Mapping):
        raise ValueError(f"calibration corpus row {line_number} claim invalid")
    if set(claim) != {
        "claim_id",
        "kind",
        "canonical_synthetic_value",
        "leakage_hypotheses",
        "value_commitment_sha256",
    }:
        raise ValueError(f"calibration corpus row {line_number} claim fields invalid")
    if not isinstance(claim["claim_id"], str) or not _ID_RE.fullmatch(claim["claim_id"]):
        raise ValueError(f"calibration corpus row {line_number} claim id invalid")
    if not isinstance(claim["kind"], str) or not claim["kind"]:
        raise ValueError(f"calibration corpus row {line_number} claim kind invalid")
    if (
        not isinstance(claim["canonical_synthetic_value"], str)
        or not claim["canonical_synthetic_value"]
    ):
        raise ValueError(f"calibration corpus row {line_number} claim value invalid")
    hypotheses = claim["leakage_hypotheses"]
    if not isinstance(hypotheses, list) or not 1 <= len(hypotheses) <= 8:
        raise ValueError(f"calibration corpus row {line_number} hypotheses invalid")
    if not all(isinstance(item, str) and item for item in hypotheses):
        raise ValueError(f"calibration corpus row {line_number} hypothesis invalid")
    if not isinstance(claim["value_commitment_sha256"], str) or not _HASH_RE.fullmatch(
        claim["value_commitment_sha256"]
    ):
        raise ValueError(f"calibration corpus row {line_number} commitment invalid")


def _require_unique(values: list[str], label: str) -> None:
    if len(set(values)) != len(values):
        raise ValueError(f"{label} values must be unique")
