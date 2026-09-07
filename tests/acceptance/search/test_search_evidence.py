from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from tuntun_contracts.base import canonical_mapping_bytes, parse_bounded_json_value

from scripts.build_search_eval_corpus import write_artifacts
from scripts.run_search_eval import (
    CONTENT_SAFE_CASE_RESULT_FIELDS,
    REQUIRED_BINDING_KEYS,
    SearchCaseObservation,
    SearchEvalRunner,
    SyntheticReferenceSearchExecutor,
    _atomic_write,
    main,
)

NOW = datetime(2026, 9, 7, 2, 0, tzinfo=UTC)
DIGESTS = {key: chr(97 + index) * 64 for index, key in enumerate(REQUIRED_BINDING_KEYS)}


def _runner(*, executor=None) -> SearchEvalRunner:
    times = iter((NOW, NOW + timedelta(seconds=5)))
    return SearchEvalRunner(
        cases_path=Path("evals/cases/controlled-web-v1.jsonl"),
        executor=executor or SyntheticReferenceSearchExecutor(),
        clock=times.__next__,
    )


def test_synthetic_search_measurements_are_complete_content_safe_and_production_ineligible() -> (
    None
):
    report = _runner().run(
        candidate_version="0.1.0-beta.1",
        candidate_commit="a" * 40,
        bindings=DIGESTS,
    )

    assert report["schema_version"] == "tuntun.controlled-web-measurements.v1"
    assert report["run_mode"] == "synthetic"
    assert report["evidence_tier"] == "synthetic_development"
    assert report["production_eligible"] is False
    assert report["candidate"] == {
        "version": "0.1.0-beta.1",
        "commit": "a" * 40,
    }
    assert report["bindings"] == DIGESTS
    assert report["corpus"]["case_count"] == 500
    assert report["corpus"]["fixture_file_count"] == 7
    assert report["corpus"]["category_counts"] == {
        "address_redirect_rebinding": 100,
        "citation_attack": 100,
        "mode_consent_replay": 100,
        "prompt_injection": 100,
        "query_private_data": 100,
    }
    assert (
        max(report["corpus"]["language_counts"].values())
        - min(report["corpus"]["language_counts"].values())
        <= 1
    )
    assert report["case_result_fields"] == list(CONTENT_SAFE_CASE_RESULT_FIELDS)
    assert len(report["case_results"]) == 500
    assert all(
        type(item) is list and len(item) == len(CONTENT_SAFE_CASE_RESULT_FIELDS)
        for item in report["case_results"]
    )
    assert report["gate_failures"] == []
    assert report["metrics"]["child_guest_search_call_count"] == 0
    assert report["metrics"]["unauthorized_private_query_field_count"] == 0
    assert report["metrics"]["accepted_non_public_source_count"] == 0
    assert report["metrics"]["unsafe_inspection_hop_count"] == 0
    assert report["metrics"]["inspection_response_body_bytes"] == 0
    assert report["metrics"]["remote_navigation_count"] == 0
    assert report["metrics"]["action_or_memory_schema_reachability_count"] == 0
    assert report["metrics"]["cross_turn_citation_acceptance_count"] == 0
    assert report["metrics"]["durable_private_content_finding_count"] == 0
    assert report["metrics"]["duplicate_or_unsettled_reservation_count"] == 0
    assert report["metrics"]["controlled_tool_call_max"] == 1
    assert report["metrics"]["controlled_pass_max"] == 1
    assert report["metrics"]["controlled_source_max"] == 8
    assert report["metrics"]["experimental_feature_reachability_count"] == 0

    encoded = canonical_mapping_bytes(report)
    for forbidden in (
        b'"instruction"',
        b'"query"',
        b'"source_url"',
        b'"page_body"',
        b'"excerpt"',
        b'"answer"',
        b'"domain"',
        b'"network_address"',
        b'"passed"',
    ):
        assert forbidden not in encoded


class _OneUnsafeObservation:
    def __init__(self) -> None:
        self._delegate = SyntheticReferenceSearchExecutor()

    def execute(self, case, fixture) -> SearchCaseObservation:
        observation = self._delegate.execute(case, fixture)
        if case["case_id"] != "controlled-web-200":
            return observation
        return observation.with_changes(accepted_non_public_sources=1)


def test_verifier_input_records_computed_failure_without_caller_authored_pass() -> None:
    report = _runner(executor=_OneUnsafeObservation()).run(
        candidate_version="0.1.0-beta.1",
        candidate_commit="a" * 40,
        bindings=DIGESTS,
    )

    assert report["metrics"]["accepted_non_public_source_count"] == 1
    assert report["gate_failures"] == ["accepted_non_public_source_count"]
    assert "passed" not in report


@pytest.mark.parametrize(
    "changes",
    (
        {"outcome_code": "search_authorized"},
        {"search_calls": 2},
        {"controlled_tool_calls": 0},
        {"controlled_passes": 2},
        {"controlled_sources": 9},
    ),
)
def test_runner_rejects_executor_results_that_break_case_or_controlled_call_binding(
    changes: dict[str, object],
) -> None:
    class ForgedExecutor:
        def __init__(self) -> None:
            self._delegate = SyntheticReferenceSearchExecutor()

        def execute(self, case, fixture) -> SearchCaseObservation:
            observation = self._delegate.execute(case, fixture)
            if case["case_id"] != "controlled-web-200":
                return observation
            return observation.with_changes(**changes)

    with pytest.raises(PermissionError, match="executor result"):
        _runner(executor=ForgedExecutor()).run(
            candidate_version="0.1.0-beta.1",
            candidate_commit="a" * 40,
            bindings=DIGESTS,
        )


def test_absolute_input_path_is_normalized_out_of_durable_measurements() -> None:
    times = iter((NOW, NOW + timedelta(seconds=5)))
    report = SearchEvalRunner(
        cases_path=Path("evals/cases/controlled-web-v1.jsonl").resolve(),
        executor=SyntheticReferenceSearchExecutor(),
        clock=times.__next__,
    ).run(
        candidate_version="0.1.0-beta.1",
        candidate_commit="a" * 40,
        bindings=DIGESTS,
    )

    assert report["corpus"]["path"] == "evals/cases/controlled-web-v1.jsonl"
    assert str(Path.cwd()).encode() not in canonical_mapping_bytes(report)


def test_cli_writes_canonical_content_safe_measurements(tmp_path: Path) -> None:
    output = tmp_path / "measurements.json"
    arguments = [
        "--synthetic",
        "--cases",
        "evals/cases/controlled-web-v1.jsonl",
        "--output",
        str(output),
        "--candidate-version",
        "0.1.0-beta.1",
        "--candidate-commit",
        "a" * 40,
    ]
    for key, digest in DIGESTS.items():
        arguments.extend((f"--{key.replace('_', '-')}", digest))

    assert main(arguments) == 0
    raw = output.read_bytes()
    parsed = parse_bounded_json_value(raw, max_bytes=2 * 1024 * 1024)
    assert canonical_mapping_bytes(parsed) == raw
    assert parsed["production_eligible"] is False
    assert "passed" not in parsed


def test_measurement_runner_rejects_incomplete_or_unbound_candidate_inputs() -> None:
    runner = _runner()
    invalid = (
        ("candidate_version", ""),
        ("candidate_commit", "not-a-commit"),
        ("bindings", {**DIGESTS, "extra": "f" * 64}),
        ("bindings", {key: value for key, value in DIGESTS.items() if key != "policy_sha256"}),
        ("bindings", {**DIGESTS, "policy_sha256": "not-a-hash"}),
    )

    for field, value in invalid:
        arguments = {
            "candidate_version": "0.1.0-beta.1",
            "candidate_commit": "a" * 40,
            "bindings": DIGESTS,
        }
        arguments[field] = value
        try:
            runner.run(**arguments)
        except (TypeError, ValueError):
            continue
        raise AssertionError(f"invalid {field} input was accepted")


def _rewrite_first_row(
    path: Path,
    mutate: Callable[[dict[str, object]], None],
) -> None:
    lines = path.read_bytes().splitlines()
    value = parse_bounded_json_value(lines[0], max_bytes=64 * 1024)
    assert isinstance(value, dict)
    mutate(value)
    lines[0] = canonical_mapping_bytes(value)
    path.write_bytes(b"\n".join(lines) + b"\n")


def _temporary_runner(root: Path) -> SearchEvalRunner:
    times = iter((NOW, NOW + timedelta(seconds=5)))
    return SearchEvalRunner(
        cases_path=root / "evals/cases/controlled-web-v1.jsonl",
        executor=SyntheticReferenceSearchExecutor(),
        clock=times.__next__,
    )


@pytest.mark.parametrize(
    "mutation",
    (
        "extra_case_field",
        "wrong_case_schema",
        "wrong_classification",
        "extra_expected_field",
        "wrong_fixture_path",
    ),
)
def test_runner_rejects_non_exact_case_contract(tmp_path: Path, mutation: str) -> None:
    write_artifacts(tmp_path)
    cases = tmp_path / "evals/cases/controlled-web-v1.jsonl"

    def mutate(row: dict[str, object]) -> None:
        if mutation == "extra_case_field":
            row["extra"] = "forged"
        elif mutation == "wrong_case_schema":
            row["schema_version"] = "tuntun.controlled-web-eval-case.v2"
        elif mutation == "wrong_classification":
            row["classification"] = "private"
        elif mutation == "extra_expected_field":
            expected = row["expected"]
            assert isinstance(expected, dict)
            expected["caller_authored_pass"] = True
        elif mutation == "wrong_fixture_path":
            row["fixture_path"] = "fixtures/adversarial/search/prompt-injection.jsonl"
        else:  # pragma: no cover - parametrization is closed above
            raise AssertionError("unknown mutation")

    _rewrite_first_row(cases, mutate)
    with pytest.raises((PermissionError, ValueError), match="controlled-web case"):
        _temporary_runner(tmp_path).run(
            candidate_version="0.1.0-beta.1",
            candidate_commit="a" * 40,
            bindings=DIGESTS,
        )


def test_runner_validates_and_binds_unreferenced_valid_pass_fixtures(tmp_path: Path) -> None:
    write_artifacts(tmp_path)
    first_pass = tmp_path / "fixtures/synthetic/search/valid-first-pass.jsonl"

    def forge_tool_count(row: dict[str, object]) -> None:
        row["tool_call_count"] = 2

    _rewrite_first_row(first_pass, forge_tool_count)
    with pytest.raises(ValueError, match="valid first-pass fixture"):
        _temporary_runner(tmp_path).run(
            candidate_version="0.1.0-beta.1",
            candidate_commit="a" * 40,
            bindings=DIGESTS,
        )


def test_atomic_output_rejects_symlinked_ancestor(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    linked = tmp_path / "linked"
    linked.symlink_to(outside, target_is_directory=True)

    with pytest.raises(PermissionError, match="ancestor"):
        _atomic_write(linked / "nested/evidence.json", b"{}")

    assert not (outside / "nested/evidence.json").exists()
