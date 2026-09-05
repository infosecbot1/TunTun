from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any, cast

import jsonschema  # type: ignore[import-untyped]
import pytest

from scripts.run_acceptance import ACCEPTANCE_SUITE_MINIMUMS, parse_acceptance_report_bytes
from tests.acceptance.test_report_gate import _canonical_report_bytes, _valid_report


def test_acceptance_report_schema_accepts_generated_content_free_report() -> None:
    schema = _schema()
    report = _jsonable(_valid_report())

    errors = tuple(jsonschema.Draft202012Validator(schema).iter_errors(report))

    assert errors == ()


def test_content_and_unknown_fields_rejected() -> None:
    schema = _schema()
    report = _jsonable(_valid_report())

    top_level = deepcopy(report)
    top_level["transcript"] = "forbidden"
    assert tuple(jsonschema.Draft202012Validator(schema).iter_errors(top_level))

    nested = deepcopy(report)
    nested["suite_results"]["bilingual_persona_240"]["raw_provider_body"] = "forbidden"
    assert tuple(jsonschema.Draft202012Validator(schema).iter_errors(nested))

    raw_hash = deepcopy(report)
    raw_hash["evidence_hashes"]["retained_transcript_sha256"] = "0" * 64
    assert tuple(jsonschema.Draft202012Validator(schema).iter_errors(raw_hash))


def test_schema_requires_all_release6_suites_and_versioned_candidate_bindings() -> None:
    schema = _schema()

    assert set(schema["properties"]["run_mode"]["enum"]) == {"synthetic", "production"}
    assert set(schema["properties"]["evidence_tier"]["enum"]) == {
        "synthetic_development",
        "production_p1r0",
    }
    production_evidence = schema["properties"]["production_evidence"]
    assert set(production_evidence["properties"]["state"]["enum"]) == {
        "not_applicable_synthetic",
        "required_for_production",
    }
    synthetic_rule = next(
        rule
        for rule in schema["allOf"]
        if rule["if"]["properties"]["run_mode"]["const"] == "synthetic"
    )
    assert (
        synthetic_rule["then"]["properties"]["production_evidence"]["properties"]["hashes"][
            "maxProperties"
        ]
        == 0
    )
    assert set(schema["properties"]["suite_results"]["required"]) == set(ACCEPTANCE_SUITE_MINIMUMS)
    candidate_bindings = schema["properties"]["candidate"]["properties"]["binding_hashes"]
    assert set(candidate_bindings["required"]) == {
        "candidate_manifest_sha256",
        "prompt_bundle_sha256",
        "policy_sha256",
        "identity_contract_sha256",
        "memory_contract_sha256",
        "privacy_contract_sha256",
        "provider_contract_sha256",
        "reachy_contract_sha256",
        "webauthn_contract_sha256",
        "biometric_manifest_sha256",
        "qwen_policy_sha256",
        "controlled_web_policy_sha256",
        "ptt_policy_sha256",
        "deployment_manifest_sha256",
    }


def test_schema_and_parser_reject_nonfinite_json_numbers() -> None:
    with pytest.raises(ValueError, match="non-finite|parse"):
        parse_acceptance_report_bytes(b'{"metrics":{"language_follow_rate_micros":Infinity}}')


def test_parser_round_trips_canonical_generated_report() -> None:
    report = _valid_report()

    parsed = parse_acceptance_report_bytes(_canonical_report_bytes(report))

    assert parsed["schema_version"] == "tuntun.acceptance-report.v1"
    assert parsed["candidate"]["commit"] == "a" * 40


def _schema() -> dict[str, Any]:
    return cast(
        dict[str, Any],
        json.loads(Path("evals/reports/acceptance-report-v1.schema.json").read_text()),
    )


def _jsonable(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))
