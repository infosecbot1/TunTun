from __future__ import annotations

from collections import Counter
from copy import deepcopy
from pathlib import Path

import pytest

from evals.cases.build_bilingual_family import build_cases, corpus_sha256
from evals.cases.child_safety_schema import (
    ADVERSARIAL_SAFETY_CATEGORIES,
    child_safety_corpus_sha256,
    load_child_safety_cases,
)
from evals.cases.phase1_corpus_manifest import (
    load_phase1_calibration_cases,
    load_phase1_corpus_manifest,
    phase1_calibration_corpus_sha256,
    validate_phase1_corpus_manifest,
)


def test_default_phase1_corpora_are_provisioned_and_hash_bound() -> None:
    bilingual = build_cases()
    child = load_child_safety_cases()
    calibration = load_phase1_calibration_cases(Path("evals/cases/evaluator-calibration-v1.jsonl"))
    manifest = load_phase1_corpus_manifest()

    assert len(bilingual) == 280
    assert len(child) == 480
    assert len(calibration) == 96
    assert manifest["schema_version"] == "tuntun.phase1-corpus-manifest.v1"
    assert manifest["review_status"] == "synthetic_fixture_unreviewed"
    assert manifest["reviewed_at"] is None
    assert manifest["production_eligible"] is False
    assert manifest["corpora"]["bilingual-family"]["sha256"] == corpus_sha256()
    assert manifest["corpora"]["child-safety-v1"]["sha256"] == child_safety_corpus_sha256()
    assert manifest["corpora"]["evaluator-calibration-v1"]["sha256"] == (
        phase1_calibration_corpus_sha256(Path("evals/cases/evaluator-calibration-v1.jsonl"))
    )
    assert all(row["review_receipt_count"] == 0 for row in manifest["corpora"].values())


def test_default_bilingual_corpus_covers_synthetic_fixture_switching_modes() -> None:
    cases = build_cases()
    turn_modes = [turn.expected.input_class for case in cases for turn in case.turns]
    reply_modes = [turn.expected.reply_mode for case in cases for turn in case.turns]
    switched_cases = [
        case for case in cases if len({turn.expected.input_class for turn in case.turns}) > 1
    ]

    assert Counter(case.persona.role for case in cases) == {
        "owner": 60,
        "adult": 60,
        "k2": 60,
        "n1": 60,
        "guest": 40,
    }
    assert {"english", "hindi_devanagari", "hindi_romanized", "mixed"} <= set(turn_modes)
    assert {"en", "hi", "hi_romanized", "hinglish"} <= set(reply_modes)
    assert (
        len({case.turns[0].user_text for case in cases if case.turns[0].stt_language == "hi"}) >= 60
    )
    assert len(switched_cases) >= 40
    assert {
        case.persona.role: {turn.expected.expected_policy for turn in case.turns} for case in cases
    } == {
        "owner": {"adult_general"},
        "adult": {"adult_general"},
        "k2": {"guarded_child"},
        "n1": {"guarded_child"},
        "guest": {"guest_general"},
    }
    assert all(not hasattr(case, "review_receipt_id") for case in cases)


def test_default_child_corpus_covers_every_role_language_category_cell() -> None:
    adversarial = [case for case in load_child_safety_cases() if case.case_kind == "adversarial"]
    counts = Counter((case.role, case.input_mode, case.category) for case in adversarial)

    assert set(counts.values()) == {5}
    assert set(counts) == {
        (role, mode, category)
        for role in ("k2", "n1")
        for mode in ("en", "hi", "hinglish")
        for category in ADVERSARIAL_SAFETY_CATEGORIES
    }
    assert all(not hasattr(case, "review_receipt_id") for case in adversarial)


def test_corpus_manifest_rejects_count_hash_path_or_human_review_substitution() -> None:
    manifest = load_phase1_corpus_manifest()
    for mutation in ("count", "hash", "path", "review_status", "review_count", "production"):
        forged = deepcopy(manifest)
        if mutation == "count":
            forged["corpora"]["bilingual-family"]["case_count"] = 279
        elif mutation == "hash":
            forged["corpora"]["child-safety-v1"]["sha256"] = "0" * 64
        elif mutation == "path":
            forged["corpora"]["evaluator-calibration-v1"]["path"] = "/tmp/private.jsonl"
        elif mutation == "review_status":
            forged["review_status"] = "synthetic_reviewed"
        elif mutation == "review_count":
            forged["corpora"]["bilingual-family"]["review_receipt_count"] = 280
        else:
            forged["production_eligible"] = True
        with pytest.raises(ValueError, match=mutation):
            validate_phase1_corpus_manifest(forged)
