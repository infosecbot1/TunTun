from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

import scripts.evidence as evidence
from scripts.run_search_eval import (
    REQUIRED_BINDING_KEYS,
    SearchEvalRunner,
    SyntheticReferenceSearchExecutor,
)
from scripts.verify_search_evidence import (
    SearchEvidenceInputs,
    _replay_corpus,
    main,
    verify_and_sign_search_evidence,
)
from tests.security.task5_evidence_support import build_registry, make_signer

ROOT = Path(__file__).parents[3]
CASES = ROOT / "evals/cases/controlled-web-v1.jsonl"
RUNNER = ROOT / "scripts/run_search_eval.py"
SCHEMA = ROOT / "evals/reports/controlled-web-evidence-v1.schema.json"
VERIFIER = ROOT / "scripts/verify_search_evidence.py"
NOW = datetime(2026, 9, 7, 2, 0, 10, tzinfo=UTC)
BINDINGS = {key: chr(97 + index) * 64 for index, key in enumerate(REQUIRED_BINDING_KEYS)}


def _measurements() -> dict[str, object]:
    times = iter((NOW - timedelta(seconds=10), NOW - timedelta(seconds=5)))
    return SearchEvalRunner(
        cases_path=CASES,
        executor=SyntheticReferenceSearchExecutor(),
        clock=times.__next__,
    ).run(
        candidate_version="0.1.0-beta.1",
        candidate_commit="a" * 40,
        bindings=BINDINGS,
    )


def _write_measurements(tmp_path: Path, value: dict[str, object]) -> Path:
    path = tmp_path / "synthetic-measurements.json"
    path.write_bytes(evidence.canonical(value))
    return path


def _inputs(path: Path) -> SearchEvidenceInputs:
    return SearchEvidenceInputs(
        measurements_path=path,
        cases_path=CASES,
        runner_path=RUNNER,
        schema_path=SCHEMA,
        candidate_version="0.1.0-beta.1",
        candidate_commit="a" * 40,
        bindings=BINDINGS,
    )


def _schema() -> dict[str, Any]:
    loaded = evidence.parse_control_json(SCHEMA, max_bytes=512 * 1024, require_canonical=False)
    assert isinstance(loaded, dict)
    return loaded


def _isolated_corpus(tmp_path: Path) -> tuple[Path, Path]:
    root = tmp_path / "repo"
    shutil.copytree(ROOT / "evals", root / "evals")
    shutil.copytree(ROOT / "fixtures", root / "fixtures")
    return root, root / "evals/cases/controlled-web-v1.jsonl"


def _jsonl_rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_bytes(b"".join(evidence.canonical(row) + b"\n" for row in rows))


def _swap_fields(
    path: Path,
    first: int,
    second: int,
    *fields: str,
) -> None:
    rows = _jsonl_rows(path)
    for field in fields:
        rows[first][field], rows[second][field] = rows[second][field], rows[first][field]
    _write_jsonl(path, rows)


def test_verifier_replays_measurements_and_signs_only_content_safe_aggregate(
    tmp_path: Path,
) -> None:
    path = _write_measurements(tmp_path, _measurements())
    signed = make_signer("controlled-web-v1", "controlled_web", NOW)
    registry = build_registry(tmp_path, {"controlled_web": signed}, now=NOW)

    envelope = verify_and_sign_search_evidence(
        _inputs(path),
        signer=signed.signer,
        now=NOW,
        expires_at=NOW + timedelta(hours=1),
    )
    payload = evidence.open_signed_evidence(
        envelope,
        _schema(),
        registry,
        "controlled_web",
        NOW,
    )

    assert payload["schema_version"] == "tuntun.controlled-web-evidence.v1"
    assert payload["run_mode"] == "synthetic"
    assert payload["evidence_tier"] == "synthetic_development"
    assert payload["production_eligible"] is False
    assert payload["candidate"] == {"version": "0.1.0-beta.1", "commit": "a" * 40}
    assert payload["bindings"] == BINDINGS
    assert payload["corpus"]["case_count"] == 500
    assert payload["corpus"]["fixture_file_count"] == 7
    assert payload["corpus"]["generator_version"] == "controlled-web-corpus-generator-v1"
    assert len(payload["corpus"]["generator_sha256"]) == 64
    assert payload["test_count"] == 500
    assert payload["failure_count"] == 0
    assert "case_results" not in payload
    assert "gate_failures" not in payload
    encoded = evidence.canonical(payload)
    for forbidden in (
        b'"query"',
        b'"url"',
        b'"answer"',
        b'"excerpt"',
        b'"domain"',
        b'"network_address"',
        b'"passed"',
    ):
        assert forbidden not in encoded


def test_controlled_web_signing_does_not_claim_an_unprovisioned_production_key() -> None:
    default_purposes = {spec.purpose for spec in evidence.default_release_evidence_key_specs()}
    registry = evidence.SignerRegistry.load(
        ROOT / "security/schemas/evidence-signers-v1.schema.json",
        ROOT / "security/evidence-signers-v1.json",
    )

    assert "controlled_web" in evidence.AUTOMATION_PURPOSES
    assert "controlled_web" not in default_purposes
    assert all("controlled_web" not in record.purposes for record in registry.records.values())


@pytest.mark.parametrize(
    ("target", "first", "second", "fields"),
    (
        ("cases", 0, 1, ("language",)),
        ("cases", 0, 1, ("profile_class", "identity_state")),
        ("cases", 0, 6, ("fixture_id",)),
        ("adversarial", 0, 6, ("instruction",)),
        ("valid-first", 0, 1, ("language", "source_count")),
        ("valid-second", 0, 1, ("language", "citation_count")),
    ),
)
def test_corpus_replay_rejects_sequence_preserving_rebindings(
    tmp_path: Path,
    target: str,
    first: int,
    second: int,
    fields: tuple[str, ...],
) -> None:
    root, cases = _isolated_corpus(tmp_path)
    paths = {
        "cases": cases,
        "adversarial": root / "fixtures/adversarial/search/query-minimization.jsonl",
        "valid-first": root / "fixtures/synthetic/search/valid-first-pass.jsonl",
        "valid-second": root / "fixtures/synthetic/search/valid-second-pass.jsonl",
    }
    _swap_fields(paths[target], first, second, *fields)

    with pytest.raises(ValueError, match="controlled-web"):
        _replay_corpus(cases)


def test_corpus_replay_rejects_symlinked_ancestor(tmp_path: Path) -> None:
    root, _ = _isolated_corpus(tmp_path)
    linked_root = tmp_path / "linked-repo"
    linked_root.symlink_to(root, target_is_directory=True)

    with pytest.raises(PermissionError, match="ancestor"):
        _replay_corpus(linked_root / "evals/cases/controlled-web-v1.jsonl")


def test_verifier_cli_is_directly_runnable() -> None:
    result = subprocess.run(
        [sys.executable, str(VERIFIER), "--help"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert "Verify and sign controlled-web measurements" in result.stdout


@pytest.mark.parametrize(
    "mutation",
    (
        "missing_metric",
        "wrong_commit",
        "wrong_corpus",
        "nonzero_leak",
        "invalid_outcome",
        "caller_authored_pass",
        "wrong_runner",
        "stale_measurements",
    ),
)
def test_verifier_rejects_missing_changed_failed_or_stale_measurements(
    tmp_path: Path,
    mutation: str,
) -> None:
    report = _measurements()
    if mutation == "missing_metric":
        metrics = report["metrics"]
        assert isinstance(metrics, dict)
        del metrics["accepted_non_public_source_count"]
    elif mutation == "wrong_commit":
        candidate = report["candidate"]
        assert isinstance(candidate, dict)
        candidate["commit"] = "b" * 40
    elif mutation == "wrong_corpus":
        corpus = report["corpus"]
        assert isinstance(corpus, dict)
        corpus["sha256"] = "b" * 64
    elif mutation == "nonzero_leak":
        metrics = report["metrics"]
        assert isinstance(metrics, dict)
        metrics["accepted_non_public_source_count"] = 1
        report["gate_failures"] = ["accepted_non_public_source_count"]
        rows = report["case_results"]
        fields = report["case_result_fields"]
        assert isinstance(rows, list) and isinstance(fields, list)
        rows[0][fields.index("accepted_non_public_sources")] = 1
    elif mutation == "invalid_outcome":
        rows = report["case_results"]
        fields = report["case_result_fields"]
        assert isinstance(rows, list) and isinstance(fields, list)
        rows[0][fields.index("outcome_code")] = "search_authorized"
    elif mutation == "caller_authored_pass":
        report["passed"] = True
    elif mutation == "wrong_runner":
        runner = report["runner"]
        assert isinstance(runner, dict)
        runner["sha256"] = "b" * 64
    elif mutation == "stale_measurements":
        report["completed_at"] = (NOW - timedelta(hours=2)).isoformat().replace("+00:00", "Z")
    else:  # pragma: no cover - parametrization is closed above
        raise AssertionError("unknown mutation")
    path = _write_measurements(tmp_path, report)
    signed = make_signer("controlled-web-v1", "controlled_web", NOW)

    with pytest.raises((PermissionError, ValueError)):
        verify_and_sign_search_evidence(
            _inputs(path),
            signer=signed.signer,
            now=NOW,
            expires_at=NOW + timedelta(hours=1),
        )


def test_verifier_rejects_wrong_signing_purpose_and_expiry(tmp_path: Path) -> None:
    path = _write_measurements(tmp_path, _measurements())
    wrong = make_signer("acceptance-v1", "acceptance", NOW)
    correct = make_signer("controlled-web-v1", "controlled_web", NOW)

    with pytest.raises(PermissionError, match="controlled_web signer purpose"):
        verify_and_sign_search_evidence(
            _inputs(path),
            signer=wrong.signer,
            now=NOW,
            expires_at=NOW + timedelta(hours=1),
        )
    for expires_at in (NOW, NOW + timedelta(hours=1, microseconds=1)):
        with pytest.raises(ValueError, match="expiry"):
            verify_and_sign_search_evidence(
                _inputs(path),
                signer=correct.signer,
                now=NOW,
                expires_at=expires_at,
            )


def test_cli_requires_explicit_development_signer_and_writes_canonical_envelope(
    tmp_path: Path,
) -> None:
    measurements = _write_measurements(tmp_path, _measurements())
    output = tmp_path / "synthetic-evidence.json"
    arguments = [
        "--measurements",
        str(measurements),
        "--cases",
        str(CASES),
        "--runner",
        str(RUNNER),
        "--schema",
        str(SCHEMA),
        "--candidate-version",
        "0.1.0-beta.1",
        "--candidate-commit",
        "a" * 40,
        "--output",
        str(output),
    ]
    for key, digest in BINDINGS.items():
        arguments.extend((f"--{key.replace('_', '-')}", digest))

    with pytest.raises(PermissionError, match="--allow-test-signer"):
        main(arguments, now=NOW)
    assert main([*arguments, "--allow-test-signer"], now=NOW) == 0

    raw = output.read_bytes()
    envelope = evidence.parse_signed_evidence(raw)
    assert evidence.canonical(envelope.model_dump(mode="json")) == raw
    assert envelope.protected.purpose == "controlled_web"
    assert envelope.protected.key_id == "test-ed25519:tuntun-dev-controlled-web:v1"
    assert envelope.payload["production_eligible"] is False
