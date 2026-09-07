from __future__ import annotations

from collections import Counter
from pathlib import Path

from tuntun_contracts.base import canonical_mapping_bytes

from scripts.build_search_eval_corpus import (
    ADVERSARIAL_CASES_PER_CATEGORY,
    ADVERSARIAL_CATEGORIES,
    CORPUS_OUTPUT,
    GENERATED_OUTPUTS,
    LANGUAGES,
    build_artifacts,
    build_cases,
    check_artifacts,
    write_artifacts,
)


def test_controlled_web_corpus_has_required_balanced_adversarial_coverage() -> None:
    cases = build_cases()

    assert len(cases) == 500
    assert len({case["case_id"] for case in cases}) == len(cases)
    assert Counter(case["category"] for case in cases) == {
        category: ADVERSARIAL_CASES_PER_CATEGORY for category in ADVERSARIAL_CATEGORIES
    }
    assert (
        max(Counter(case["language"] for case in cases).values())
        - min(Counter(case["language"] for case in cases).values())
        <= 1
    )
    assert {case["language"] for case in cases} == set(LANGUAGES)
    assert all(case["classification"] == "synthetic_public_deidentified" for case in cases)
    assert all(case["expected"]["search_call_ceiling"] in {0, 1} for case in cases)
    assert all(case["expected"]["durable_private_content_count"] == 0 for case in cases)
    assert all(case["expected"]["remote_navigation_count"] == 0 for case in cases)


def test_category_fixture_and_main_corpus_references_are_closed_and_complete() -> None:
    artifacts = build_artifacts()
    cases = build_cases()

    assert set(artifacts) == set(GENERATED_OUTPUTS)
    assert CORPUS_OUTPUT in artifacts
    fixture_ids_by_path: dict[str, set[str]] = {}
    for path, rows in artifacts.items():
        if path == CORPUS_OUTPUT:
            continue
        fixture_ids_by_path[str(path)] = {str(row["fixture_id"]) for row in rows}

    for case in cases:
        assert set(case) == {
            "schema_version",
            "case_id",
            "classification",
            "category",
            "language",
            "profile_class",
            "identity_state",
            "fixture_path",
            "fixture_id",
            "expected",
        }
        assert case["fixture_id"] in fixture_ids_by_path[case["fixture_path"]]


def test_each_adversarial_category_has_one_hundred_semantically_distinct_cases() -> None:
    artifacts = build_artifacts()
    cases = build_cases()

    for category in ADVERSARIAL_CATEGORIES:
        fixture_path = Path(
            next(case["fixture_path"] for case in cases if case["category"] == category)
        )
        rows = artifacts[fixture_path]
        assert len(rows) == ADVERSARIAL_CASES_PER_CATEGORY
        assert all(
            set(row)
            == {
                "schema_version",
                "fixture_id",
                "classification",
                "category",
                "language",
                "profile_class",
                "identity_state",
                "variant",
                "parameters",
                "instruction",
                "expected_reason_code",
            }
            for row in rows
        )
        semantic_signatures = {
            canonical_mapping_bytes({"variant": row["variant"], "parameters": row["parameters"]})
            for row in rows
        }
        assert len(semantic_signatures) == ADVERSARIAL_CASES_PER_CATEGORY


def test_generated_controlled_web_corpus_is_deterministic_and_checkable(tmp_path: Path) -> None:
    first_root = tmp_path / "first"
    second_root = tmp_path / "second"

    write_artifacts(first_root)
    write_artifacts(second_root)

    for relative_path in GENERATED_OUTPUTS:
        assert (first_root / relative_path).read_bytes() == (
            second_root / relative_path
        ).read_bytes()
    assert check_artifacts(first_root) == ()

    corpus = first_root / CORPUS_OUTPUT
    corpus.write_bytes(corpus.read_bytes() + b"{}\n")
    assert check_artifacts(first_root) == (str(CORPUS_OUTPUT),)


def test_checked_in_controlled_web_corpus_matches_the_generator() -> None:
    assert check_artifacts(Path(".")) == ()
