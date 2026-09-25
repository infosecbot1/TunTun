from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from pydantic import ValidationError
from tuntun_core.api import lifecycle_dtos as dtos

_NOW = datetime(2026, 9, 20, 8, 0, tzinfo=UTC)


def _complete_summary(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "backup_handle": "backh_v1_0123456789abcdef",
        "confirmation_label": "backup-Cafe_2026.09.20",
        "state": "available",
        "created_at": _NOW.isoformat().replace("+00:00", "Z"),
        "completed_at": (_NOW + timedelta(minutes=1)).isoformat().replace("+00:00", "Z"),
        "expires_at": None,
        "size_band": "small",
        "chunk_count_band": "few",
        "integrity_state": "not_verified",
        "manifest_hash_hex": None,
    }
    payload.update(overrides)
    return payload


def _incomplete_creating() -> dict[str, object]:
    return _complete_summary(
        confirmation_label=None,
        state="creating",
        completed_at=None,
        size_band=None,
        chunk_count_band=None,
        integrity_state="unavailable",
    )


def _incomplete_failed() -> dict[str, object]:
    return _complete_summary(
        confirmation_label=None,
        state="failed",
        size_band=None,
        chunk_count_band=None,
        integrity_state="failed",
    )


def test_backup_filter_is_cursor_only_strict_and_defaultable() -> None:
    backup_filter = dtos.BackupFilter

    assert backup_filter() == backup_filter(cursor=None)
    assert backup_filter(cursor="curh_v1_abcdefghijkl") == backup_filter.model_validate_json(
        '{"cursor":"curh_v1_abcdefghijkl"}'
    )
    with pytest.raises(ValidationError):
        backup_filter.model_validate({"limit": 100})


@pytest.mark.parametrize("payload", (_incomplete_creating(), _incomplete_failed()))
def test_backup_summary_accepts_explicit_all_null_incomplete_metadata(
    payload: dict[str, object],
) -> None:
    summary = dtos.BackupSummaryView.model_validate_json(json.dumps(payload))

    assert summary.confirmation_label is None
    assert summary.size_band is None
    assert summary.chunk_count_band is None
    assert summary.manifest_hash_hex is None


@pytest.mark.parametrize("field", ("confirmation_label", "size_band", "chunk_count_band"))
def test_backup_summary_requires_nullable_metadata_keys(field: str) -> None:
    payload = _incomplete_failed()
    payload.pop(field)

    with pytest.raises(ValidationError):
        dtos.BackupSummaryView.model_validate_json(json.dumps(payload))


@pytest.mark.parametrize("field", ("confirmation_label", "size_band", "chunk_count_band"))
def test_backup_summary_rejects_mixed_null_metadata(field: str) -> None:
    payload = _complete_summary(**{field: None})

    with pytest.raises(ValidationError):
        dtos.BackupSummaryView.model_validate_json(json.dumps(payload))


@pytest.mark.parametrize(
    "overrides",
    (
        {"state": "available", "integrity_state": "unavailable"},
        {"state": "creating", "integrity_state": "not_verified"},
        {"state": "failed", "integrity_state": "unavailable"},
        {"state": "failed", "integrity_state": "failed", "manifest_hash_hex": "a" * 64},
    ),
)
def test_backup_summary_rejects_null_metadata_outside_exact_incomplete_states(
    overrides: dict[str, object],
) -> None:
    payload = {**_incomplete_failed(), **overrides}
    if payload["state"] == "creating":
        payload["completed_at"] = None

    with pytest.raises(ValidationError):
        dtos.BackupSummaryView.model_validate_json(json.dumps(payload))


def test_backup_summary_keeps_complete_creating_compatibility() -> None:
    payload = _complete_summary(state="creating", completed_at=None)

    summary = dtos.BackupSummaryView.model_validate_json(json.dumps(payload))
    detail = dtos.BackupView.model_validate_json(
        json.dumps({**payload, "verified_at": None, "restore_available": False})
    )

    assert summary.confirmation_label == "backup-Cafe_2026.09.20"
    assert detail.confirmation_label == summary.confirmation_label


def test_backup_summary_allows_real_restore_running_without_verified_integrity() -> None:
    summary = dtos.BackupSummaryView.model_validate_json(
        json.dumps(_complete_summary(state="restore_running"))
    )

    assert summary.state == "restore_running"
    assert summary.integrity_state == "not_verified"


def test_backup_detail_keeps_nonnull_fields_and_original_restore_predicate() -> None:
    incomplete_failed = _incomplete_failed()
    with pytest.raises(ValidationError):
        dtos.BackupView.model_validate_json(
            json.dumps({**incomplete_failed, "verified_at": None, "restore_available": False})
        )

    with pytest.raises(ValidationError):
        dtos.BackupView.model_validate_json(
            json.dumps(
                {
                    **_complete_summary(state="restore_running"),
                    "verified_at": None,
                    "restore_available": True,
                }
            )
        )

    verified_running = _complete_summary(
        state="restore_running",
        integrity_state="verified",
        manifest_hash_hex="a" * 64,
    )
    detail = dtos.BackupView.model_validate_json(
        json.dumps(
            {
                **verified_running,
                "verified_at": (_NOW + timedelta(minutes=2)).isoformat().replace("+00:00", "Z"),
                "restore_available": True,
            }
        )
    )
    assert detail.restore_available is True


def test_backup_labels_accept_exact_post_deletion_grammar_without_normalization() -> None:
    post_deletion = "post-deletion-0123456789ab-cdef01234567"
    summary = dtos.BackupSummaryView.model_validate_json(
        json.dumps(_complete_summary(confirmation_label=post_deletion))
    )
    restore = dtos.BackupRestoreRequest.model_validate(
        {
            "idempotency_key": UUID(int=1),
            "step_up_grant_id": None,
            "exact_label": post_deletion,
        }
    )

    assert summary.confirmation_label == post_deletion
    assert restore.exact_label == post_deletion
    assert (
        dtos.BackupSummaryView.model_validate_json(
            json.dumps(_complete_summary(confirmation_label="backup-Cafe_2026.09.20"))
        ).confirmation_label
        == "backup-Cafe_2026.09.20"
    )
    for invalid in (
        "post-deletion-0123456789AB-cdef01234567",
        "post-deletion-0123456789ab-cdef0123456",
        "post-deletion-0123456789ab-cdef012345678",
    ):
        with pytest.raises(ValidationError):
            dtos.BackupSummaryView.model_validate_json(
                json.dumps(_complete_summary(confirmation_label=invalid))
            )
