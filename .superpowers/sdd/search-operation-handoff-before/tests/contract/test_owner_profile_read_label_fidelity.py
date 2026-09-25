from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError
from tuntun_core.api.profile_consent_dtos import (
    ProfileClass,
    ProfileDeleteRequest,
    ProfileExportRequest,
    ProfileListView,
    ProfileSummaryView,
    ProfileView,
)

_DECOMPOSED_LABEL = "Cafe\u0301"
_EXACT_LABELS = (
    _DECOMPOSED_LABEL,
    "  family \U0001f468\u200d\U0001f469\u200d\U0001f467  ",
)
_UPDATED_AT = datetime(2026, 9, 20, 2, 3, 4, tzinfo=UTC)
_CREATED_AT = datetime(2026, 9, 19, 1, 2, 3, tzinfo=UTC)


def _summary_mapping(label: object) -> dict[str, object]:
    return {
        "profile_id": UUID(int=1),
        "profile_class": ProfileClass.ADULT,
        "display_label": label,
        "active": True,
        "consent_health": "unavailable",
        "updated_at": _UPDATED_AT,
    }


def _summary_json(label: str) -> str:
    return (
        '{"profile_id":"00000000-0000-0000-0000-000000000001",'
        '"profile_class":"adult","display_label":"'
        + label
        + '","active":true,"consent_health":"unavailable",'
        '"updated_at":"2026-09-20T02:03:04Z"}'
    )


def _detail_mapping(label: object) -> dict[str, object]:
    return {
        **_summary_mapping(label),
        "created_at": _CREATED_AT,
        "revoked_at": None,
    }


def _detail_json(label: str) -> str:
    return _summary_json(label)[:-1] + ',"created_at":"2026-09-19T01:02:03Z"}'


@pytest.mark.parametrize("label", _EXACT_LABELS)
@pytest.mark.parametrize("model_type", (ProfileSummaryView, ProfileView))
def test_profile_read_constructors_preserve_exact_labels(
    label: str,
    model_type: type[ProfileSummaryView],
) -> None:
    payload = _detail_mapping(label) if model_type is ProfileView else _summary_mapping(label)

    result = model_type(**payload)

    assert result.display_label == label


@pytest.mark.parametrize("label", _EXACT_LABELS)
@pytest.mark.parametrize(
    ("model_type", "python_payload", "json_payload"),
    (
        (ProfileSummaryView, _summary_mapping, _summary_json),
        (ProfileView, _detail_mapping, _detail_json),
    ),
)
def test_profile_read_validation_and_roundtrip_preserve_exact_labels(
    label: str,
    model_type: type[ProfileSummaryView],
    python_payload: object,
    json_payload: object,
) -> None:
    assert callable(python_payload)
    assert callable(json_payload)
    from_python = model_type.model_validate(python_payload(label), strict=True)
    from_json = model_type.model_validate_json(json_payload(label), strict=True)

    assert from_python.display_label == label
    assert from_json.display_label == label
    assert model_type.model_validate(from_python.model_dump(), strict=True).display_label == label
    json_roundtrip = model_type.model_validate_json(from_json.model_dump_json(), strict=True)
    assert json_roundtrip.display_label == label


@pytest.mark.parametrize("label", _EXACT_LABELS)
def test_profile_list_preserves_raw_nested_mappings_and_prebuilt_models(label: str) -> None:
    raw_python = ProfileListView.model_validate(
        {"profiles": (_summary_mapping(label),), "next_cursor": None},
        strict=True,
    )
    raw_json = ProfileListView.model_validate_json(
        '{"profiles":[' + _summary_json(label) + '],"next_cursor":null}',
        strict=True,
    )
    prebuilt_summary = ProfileSummaryView.model_validate(_summary_mapping(label), strict=True)
    prebuilt = ProfileListView(profiles=(prebuilt_summary,), next_cursor=None)

    for result in (raw_python, raw_json, prebuilt):
        assert result.profiles[0].display_label == label
        assert (
            ProfileListView.model_validate(result.model_dump(), strict=True)
            .profiles[0]
            .display_label
            == label
        )
        assert (
            ProfileListView.model_validate_json(result.model_dump_json(), strict=True)
            .profiles[0]
            .display_label
            == label
        )


def test_exact_profile_read_label_can_be_reused_for_export_and_delete() -> None:
    profile = ProfileView.model_validate(_detail_mapping(_DECOMPOSED_LABEL), strict=True)
    export_request = ProfileExportRequest(
        idempotency_key=UUID(int=2),
        step_up_grant_id=None,
        exact_label=profile.display_label,
        desired_export={"format": "ttbk", "scope": "whole_profile"},
    )
    delete_request = ProfileDeleteRequest(
        idempotency_key=UUID(int=3),
        step_up_grant_id=UUID(int=4),
        exact_label=profile.display_label,
    )

    assert export_request.exact_label == _DECOMPOSED_LABEL
    assert delete_request.exact_label == _DECOMPOSED_LABEL


@pytest.mark.parametrize(
    "invalid_label",
    (42, "", "line\nbreak", "delete\x7f", "x" * 129, "\ud800"),
)
def test_profile_read_label_still_rejects_invalid_values(invalid_label: object) -> None:
    with pytest.raises(ValidationError):
        ProfileSummaryView.model_validate(_summary_mapping(invalid_label), strict=True)


def test_profile_read_json_still_rejects_invalid_utf8() -> None:
    invalid_utf8 = _summary_json("valid").encode("utf-8").replace(b"valid", b"\xff")

    with pytest.raises(ValidationError):
        ProfileSummaryView.model_validate_json(invalid_utf8, strict=True)


@pytest.mark.parametrize(
    "profiles",
    (
        ({**_summary_mapping("valid"), "unexpected": True},),
        ({**_summary_mapping("valid"), "active": "true"},),
        ({**_summary_mapping("valid"), "display_label": "bad\x00label"},),
        ("not-a-profile",),
    ),
)
def test_profile_list_still_rejects_malformed_nested_values(
    profiles: tuple[object, ...],
) -> None:
    with pytest.raises(ValidationError):
        ProfileListView.model_validate(
            {"profiles": profiles, "next_cursor": None},
            strict=True,
        )


@pytest.mark.parametrize(
    "nested_json",
    (
        _summary_json("valid")[:-1] + ',"unexpected":true}',
        _summary_json("valid").replace('"active":true', '"active":"true"'),
        _summary_json(r"bad\u0000label"),
        '"not-a-profile"',
    ),
)
def test_profile_list_json_still_rejects_malformed_nested_values(nested_json: str) -> None:
    with pytest.raises(ValidationError):
        ProfileListView.model_validate_json(
            '{"profiles":[' + nested_json + '],"next_cursor":null}',
            strict=True,
        )


def test_profile_read_models_still_forbid_extra_fields() -> None:
    with pytest.raises(ValidationError):
        ProfileSummaryView.model_validate(
            {**_summary_mapping("valid"), "unexpected": True},
            strict=True,
        )
    with pytest.raises(ValidationError):
        ProfileListView.model_validate(
            {"profiles": (), "next_cursor": None, "unexpected": True},
            strict=True,
        )


def test_profile_read_label_json_schema_is_unchanged() -> None:
    summary_schema = ProfileSummaryView.model_json_schema()
    detail_schema = ProfileView.model_json_schema()
    list_schema = ProfileListView.model_json_schema()
    expected_label_schema = {
        "maxLength": 128,
        "minLength": 1,
        "pattern": r"^[^\x00-\x1f\x7f]+$",
        "type": "string",
    }

    assert summary_schema["$defs"]["DisplayLabel"] == expected_label_schema
    assert detail_schema["$defs"]["DisplayLabel"] == expected_label_schema
    assert list_schema["$defs"]["DisplayLabel"] == expected_label_schema
    assert list_schema["properties"]["profiles"]["maxItems"] == 100
    assert summary_schema["additionalProperties"] is False
    assert detail_schema["additionalProperties"] is False
    assert list_schema["additionalProperties"] is False
