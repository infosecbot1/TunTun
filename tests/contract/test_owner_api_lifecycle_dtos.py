from __future__ import annotations

import importlib
import json
from datetime import UTC, datetime, timedelta
from types import ModuleType
from uuid import UUID

import pytest
from pydantic import ValidationError
from tuntun_contracts.base import ContractModel
from tuntun_core.api.owner_admin_dtos import ApprovalSummaryView

from tests.contract.test_owner_api_contract import FORBIDDEN_CLIENT_AUTHORITY_FIELDS

LIFECYCLE_ROUTE_ROWS: tuple[tuple[str, str, str, str], ...] = (
    ("GET", "/api/v1/audit", "AuditFilter", "AuditListView"),
    ("POST", "/api/v1/audit/verify", "AuditVerifyRequest", "AuditVerificationView"),
    ("POST", "/api/v1/audit/exports", "AuditExportRequest", "OneTimeDownloadView"),
    ("GET", "/api/v1/backups", "BackupFilter", "BackupListView"),
    ("POST", "/api/v1/backups", "BackupCreateRequest", "BackupView"),
    (
        "POST",
        "/api/v1/backups/{backup_id}/verify",
        "BackupVerifyRequest",
        "BackupVerificationView",
    ),
    (
        "POST",
        "/api/v1/backups/{backup_id}/restore",
        "BackupRestoreRequest",
        "AcceptedOperationView",
    ),
    (
        "GET",
        "/api/v1/downloads/{one_time_token}",
        "Empty",
        "bounded no-store attachment stream",
    ),
)

EXPECTED_PUBLIC_MODEL_NAMES: tuple[str, ...] = (
    "AuditFilter",
    "AuditEventSummaryView",
    "AuditListView",
    "AuditVerifyRequest",
    "AuditVerificationView",
    "AuditExportRequest",
    "BackupFilter",
    "BackupSummaryView",
    "BackupListView",
    "BackupCreateRequest",
    "BackupView",
    "BackupVerifyRequest",
    "BackupVerificationView",
    "BackupRestoreRequest",
)

EXPECTED_DOMAIN_MUTATION_MODEL_NAMES: tuple[str, ...] = (
    "AuditVerifyRequest",
    "AuditExportRequest",
    "BackupCreateRequest",
    "BackupVerifyRequest",
    "BackupRestoreRequest",
)

EXPECTED_ROUTE_REQUEST_MODEL_NAMES: tuple[str, ...] = (
    "AuditFilter",
    "AuditVerifyRequest",
    "AuditExportRequest",
    "BackupFilter",
    "BackupCreateRequest",
    "BackupVerifyRequest",
    "BackupRestoreRequest",
)

EXPECTED_ROUTE_RESPONSE_MODEL_NAMES: tuple[str, ...] = (
    "AuditListView",
    "AuditVerificationView",
    "OneTimeDownloadView",
    "BackupListView",
    "BackupView",
    "BackupVerificationView",
    "AcceptedOperationView",
)

PRIVATE_LIFECYCLE_FIELDS = FORBIDDEN_CLIENT_AUTHORITY_FIELDS | frozenset(
    {
        "absolute_path",
        "archive_id",
        "audit_id",
        "audit_payload",
        "backup_id",
        "body",
        "ciphertext",
        "content",
        "content_disposition",
        "device",
        "documents",
        "file_path",
        "file_url",
        "filename",
        "hmac_b64",
        "hmac_key_id",
        "inode",
        "key",
        "key_id",
        "manifest_sha256",
        "payload",
        "plaintext_sha256",
        "private_content",
        "raw_audit_payload",
        "receipt_id",
        "recipient_id",
        "recipient_key",
        "secret",
        "url",
    }
)


def _module(module_name: str) -> ModuleType:
    return importlib.import_module(module_name)


def _lifecycle_dtos() -> ModuleType:
    try:
        return _module("tuntun_core.api.lifecycle_dtos")
    except ModuleNotFoundError as error:
        raise AssertionError(
            "missing public owner API contract module tuntun_core.api.lifecycle_dtos"
        ) from error


def _route_rows() -> tuple[tuple[str, str, str, str], ...]:
    route_contract = _module("tuntun_core.api.route_contract")
    routes = route_contract.OWNER_API_V1_ROUTES
    assert type(routes) is tuple
    return tuple((route.method, route.path, route.request, route.response) for route in routes)


def _model(module: ModuleType, name: str) -> type[ContractModel]:
    value = getattr(module, name)
    assert isinstance(value, type)
    assert issubclass(value, ContractModel)
    return value


def _aware(offset_seconds: int = 0) -> datetime:
    return datetime(2026, 8, 27, 9, 30, tzinfo=UTC) + timedelta(seconds=offset_seconds)


def _mutation_base() -> dict[str, object]:
    return {
        "idempotency_key": UUID(int=1),
        "step_up_grant_id": None,
    }


def _audit_summary_payload() -> dict[str, object]:
    return {
        "audit_handle": "audh_v1_0123456789abcdef",
        "occurred_at": _aware(),
        "category": "backup",
        "outcome": "allowed",
        "reason_code": "owner_backup_created",
        "integrity_state": "verified",
        "public_hash_hex": "a" * 64,
    }


def _backup_summary_payload() -> dict[str, object]:
    return {
        "backup_handle": "backh_v1_0123456789abcdef",
        "confirmation_label": "backup-2026-08-27",
        "state": "available",
        "created_at": _aware(),
        "completed_at": _aware(60),
        "expires_at": _aware(86_400),
        "size_band": "small",
        "chunk_count_band": "few",
        "integrity_state": "verified",
        "manifest_hash_hex": "b" * 64,
    }


def _valid_payloads() -> dict[str, dict[str, object]]:
    audit_summary = _audit_summary_payload()
    backup_summary = _backup_summary_payload()
    return {
        "AuditFilter": {
            "categories": ("backup",),
            "outcomes": ("allowed",),
            "occurred_after": _aware(-3_600),
            "occurred_before": _aware(3_600),
            "limit": 50,
            "cursor": None,
        },
        "AuditEventSummaryView": audit_summary,
        "AuditListView": {
            "items": (audit_summary,),
            "next_cursor": None,
        },
        "AuditVerifyRequest": {
            **_mutation_base(),
            "start_audit_handle": "audh_v1_0123456789abcdea",
            "end_audit_handle": "audh_v1_0123456789abcdef",
        },
        "AuditVerificationView": {
            "state": "verified",
            "checked_at": _aware(120),
            "checked_count_band": "few",
            "first_audit_handle": "audh_v1_0123456789abcdea",
            "last_audit_handle": "audh_v1_0123456789abcdef",
            "root_hash_hex": "c" * 64,
        },
        "AuditExportRequest": {
            **_mutation_base(),
            "format": "json",
            "start_audit_handle": "audh_v1_0123456789abcdea",
            "end_audit_handle": "audh_v1_0123456789abcdef",
        },
        "BackupFilter": {
            "cursor": None,
        },
        "BackupSummaryView": backup_summary,
        "BackupListView": {
            "items": (backup_summary,),
            "next_cursor": "curh_v1_0123456789abcdef",
        },
        "BackupCreateRequest": {
            **_mutation_base(),
            "scope": "owner_private_data",
        },
        "BackupView": {
            **backup_summary,
            "verified_at": _aware(120),
            "restore_available": True,
        },
        "BackupVerifyRequest": {
            **_mutation_base(),
        },
        "BackupVerificationView": {
            "backup_handle": "backh_v1_0123456789abcdef",
            "state": "verified",
            "verified_at": _aware(180),
            "checked_size_band": "small",
            "checked_chunk_count_band": "few",
            "manifest_hash_hex": "d" * 64,
        },
        "BackupRestoreRequest": {
            **_mutation_base(),
            "exact_label": "backup-2026-08-27",
        },
    }


def _assert_rejects_payload(model: type[ContractModel], payload: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        model.model_validate(payload)


@pytest.mark.parametrize("state", ["approved", "rejected", "closed"])
def test_approval_history_without_recorded_review(state: str) -> None:
    value = ApprovalSummaryView.model_validate_json(
        json.dumps(
            {
                "approval_id": "appr_r1_" + "A" * 106,
                "kind": "provider",
                "state": state,
                "risk": "unavailable",
                "sensitivity": "unavailable",
                "summary": "approval.provider.review",
                "created_at": "2026-09-21T09:00:00+08:00",
                "reviewed_at": None,
                "expires_at": "2026-09-21T02:00:00Z",
                "storage_impact": "unavailable",
                "count_impact": "unavailable",
                "consent_health": "unavailable",
                "requires_step_up": False,
            }
        ),
        strict=True,
    )
    assert value.state == state
    assert value.reviewed_at is None


@pytest.mark.parametrize("state", ["pending", "expired"])
def test_approval_undecided_states_require_deadline_and_no_review(state: str) -> None:
    base = {
        "approval_id": "appr_r1_" + "B" * 106,
        "kind": "memory",
        "state": state,
        "risk": "low",
        "sensitivity": "moderate",
        "summary": "approval.memory.create",
        "created_at": _aware(),
        "reviewed_at": None,
        "expires_at": _aware(60),
        "storage_impact": "none",
        "count_impact": "single",
        "consent_health": "ok",
        "requires_step_up": False,
    }
    for updates in ({"expires_at": None}, {"reviewed_at": _aware(30)}):
        with pytest.raises(ValidationError, match="undecided approvals"):
            ApprovalSummaryView.model_validate(base | updates)


def test_approval_closed_rejects_review_and_common_time_corruption() -> None:
    base = {
        "approval_id": "appr_r1_" + "C" * 106,
        "kind": "identity_enrollment",
        "state": "closed",
        "risk": "unavailable",
        "sensitivity": "unavailable",
        "summary": "approval.closed.invalidated",
        "created_at": _aware(),
        "reviewed_at": None,
        "expires_at": None,
        "storage_impact": "unavailable",
        "count_impact": "unavailable",
        "consent_health": "unavailable",
        "requires_step_up": False,
    }
    with pytest.raises(ValidationError, match="closed approvals"):
        ApprovalSummaryView.model_validate(base | {"reviewed_at": _aware(30)})
    with pytest.raises(ValidationError, match="approval expiry"):
        ApprovalSummaryView.model_validate(base | {"expires_at": _aware()})


def test_approval_lifecycle_uses_python_microsecond_timestamp_precision() -> None:
    base = {
        "approval_id": "appr_r1_" + "D" * 106,
        "kind": "provider",
        "state": "pending",
        "risk": "low",
        "sensitivity": "moderate",
        "summary": "approval.provider.review",
        "created_at": "2026-09-21T01:00:00.0000001Z",
        "reviewed_at": None,
        "expires_at": "2026-09-21T01:00:00.0000009Z",
        "storage_impact": "none",
        "count_impact": "single",
        "consent_health": "ok",
        "requires_step_up": False,
    }
    with pytest.raises(ValidationError, match="approval expiry"):
        ApprovalSummaryView.model_validate_json(json.dumps(base), strict=True)
    with pytest.raises(ValidationError, match="approval expiry"):
        ApprovalSummaryView.model_validate_json(
            json.dumps(
                base
                | {
                    "created_at": "2026-09-21T01:00:00.0000019Z",
                    "expires_at": "2026-09-21T01:00:00.0000011Z",
                }
            ),
            strict=True,
        )

    pending = ApprovalSummaryView.model_validate_json(
        json.dumps(
            base
            | {
                "created_at": "2026-09-21T01:00:00.0000009Z",
                "expires_at": "2026-09-21T01:00:00.0000011Z",
            }
        ),
        strict=True,
    )
    assert pending.expires_at is not None
    assert pending.expires_at > pending.created_at

    same_instant_review = ApprovalSummaryView.model_validate_json(
        json.dumps(
            base
            | {
                "created_at": "2026-09-21T01:00:00.0000009Z",
                "expires_at": "2026-09-21T01:00:01Z",
                "reviewed_at": "2026-09-21T09:00:00.0000001+08:00",
                "state": "approved",
            }
        ),
        strict=True,
    )
    assert same_instant_review.reviewed_at == same_instant_review.created_at

    with pytest.raises(ValidationError, match="reviewed_at must precede"):
        ApprovalSummaryView.model_validate_json(
            json.dumps(
                base
                | {
                    "created_at": "2026-09-21T01:00:00Z",
                    "expires_at": "2026-09-21T01:00:01.0000009Z",
                    "reviewed_at": "2026-09-21T01:00:01.0000001Z",
                    "state": "rejected",
                }
            ),
            strict=True,
        )

    reviewed = ApprovalSummaryView.model_validate_json(
        json.dumps(
            base
            | {
                "created_at": "2026-09-21T01:00:00Z",
                "expires_at": "2026-09-21T01:00:01.0000011Z",
                "reviewed_at": "2026-09-21T01:00:01.0000009Z",
                "state": "rejected",
            }
        ),
        strict=True,
    )
    assert reviewed.reviewed_at is not None
    assert reviewed.expires_at is not None
    assert reviewed.reviewed_at < reviewed.expires_at


def test_lifecycle_route_slice_is_exact_download_route_remains_stream_only() -> None:
    rows = _route_rows()
    assert len(rows) == 62
    start = rows.index(LIFECYCLE_ROUTE_ROWS[0])
    stop = start + len(LIFECYCLE_ROUTE_ROWS)
    assert rows[start:stop] == LIFECYCLE_ROUTE_ROWS
    assert rows[start - 1] == (
        "PATCH",
        "/api/v1/access",
        "AccessConfigPatchRequest",
        "AccessConfigView",
    )


def test_lifecycle_public_dto_registries_are_exhaustive_and_nonduplicated() -> None:
    dtos = _lifecycle_dtos()
    assert tuple(model.__name__ for model in dtos.LIFECYCLE_PUBLIC_DTO_MODELS) == (
        EXPECTED_PUBLIC_MODEL_NAMES
    )
    assert tuple(model.__name__ for model in dtos.LIFECYCLE_DOMAIN_MUTATION_REQUEST_MODELS) == (
        EXPECTED_DOMAIN_MUTATION_MODEL_NAMES
    )
    assert tuple(model.__name__ for model in dtos.LIFECYCLE_ROUTE_REQUEST_MODELS) == (
        EXPECTED_ROUTE_REQUEST_MODEL_NAMES
    )
    assert tuple(model.__name__ for model in dtos.LIFECYCLE_ROUTE_RESPONSE_MODELS) == (
        EXPECTED_ROUTE_RESPONSE_MODEL_NAMES
    )

    route_request_names = {row[2] for row in LIFECYCLE_ROUTE_ROWS} - {"Empty"}
    route_response_names = {
        row[3] for row in LIFECYCLE_ROUTE_ROWS if row[3] != "bounded no-store attachment stream"
    }
    assert route_request_names == {model.__name__ for model in dtos.LIFECYCLE_ROUTE_REQUEST_MODELS}
    assert route_response_names == {
        model.__name__ for model in dtos.LIFECYCLE_ROUTE_RESPONSE_MODELS
    }
    assert dtos.OneTimeDownloadView.__module__ == "tuntun_core.api.dtos"
    assert dtos.AcceptedOperationView.__module__ == "tuntun_core.api.dtos"
    assert dtos.LIFECYCLE_ROUTE_RESPONSE_MODELS.count(dtos.OneTimeDownloadView) == 1
    assert dtos.LIFECYCLE_ROUTE_RESPONSE_MODELS.count(dtos.AcceptedOperationView) == 1
    assert dtos.OneTimeDownloadView not in dtos.LIFECYCLE_PUBLIC_DTO_MODELS
    assert dtos.AcceptedOperationView not in dtos.LIFECYCLE_PUBLIC_DTO_MODELS

    for model_name in EXPECTED_PUBLIC_MODEL_NAMES:
        model = _model(dtos, model_name)
        assert issubclass(model, dtos.LifecycleOwnerApiModel)
        assert model.__module__ == "tuntun_core.api.lifecycle_dtos"
        assert model.model_config.get("strict") is True
        assert model.model_config.get("extra") == "forbid"
        assert model.model_config.get("frozen") is True
        assert FORBIDDEN_CLIENT_AUTHORITY_FIELDS.isdisjoint(model.model_fields)
        for field in model.model_fields.values():
            annotation_repr = repr(field.annotation)
            assert "tuntun_core.domain" not in annotation_repr
            assert "data_lifecycle" not in annotation_repr
            assert "tuntun_contracts.audit" not in annotation_repr


def test_lifecycle_mutations_require_idempotency_and_nullable_step_up_grant() -> None:
    dtos = _lifecycle_dtos()
    payloads = _valid_payloads()
    grant_id = UUID(int=2)

    for model in dtos.LIFECYCLE_DOMAIN_MUTATION_REQUEST_MODELS:
        assert issubclass(model, dtos.BoundMutationRequest)
        assert tuple(model.model_fields)[:2] == ("idempotency_key", "step_up_grant_id")
        assert model.model_fields["idempotency_key"].is_required()
        assert model.model_fields["step_up_grant_id"].is_required()

        payload = payloads[model.__name__]
        assert model.model_validate(payload).step_up_grant_id is None
        with_grant = {**payload, "step_up_grant_id": grant_id}
        assert model.model_validate(with_grant).step_up_grant_id == grant_id

        without_idempotency = dict(payload)
        without_idempotency.pop("idempotency_key")
        _assert_rejects_payload(model, without_idempotency)
        without_grant = dict(payload)
        without_grant.pop("step_up_grant_id")
        _assert_rejects_payload(model, without_grant)


def test_lifecycle_dtos_reject_authority_and_private_fields_recursively() -> None:
    dtos = _lifecycle_dtos()
    payloads = _valid_payloads()

    for model_name in EXPECTED_PUBLIC_MODEL_NAMES:
        model = _model(dtos, model_name)
        assert model.model_validate(payloads[model_name])
        assert PRIVATE_LIFECYCLE_FIELDS.isdisjoint(model.model_fields)
        for forbidden_field in PRIVATE_LIFECYCLE_FIELDS:
            payload = {**payloads[model_name], forbidden_field: "server-private"}
            _assert_rejects_payload(model, payload)

    nested_audit_authority: dict[str, object] = {
        "items": ({**_audit_summary_payload(), "payload": "raw-audit"},),
        "next_cursor": None,
    }
    _assert_rejects_payload(dtos.AuditListView, nested_audit_authority)

    nested_backup_authority: dict[str, object] = {
        "items": ({**_backup_summary_payload(), "filename": "backup.sqlite"},),
        "next_cursor": None,
    }
    _assert_rejects_payload(dtos.BackupListView, nested_backup_authority)


def test_lifecycle_dtos_use_versioned_opaque_handles_not_raw_uuids() -> None:
    dtos = _lifecycle_dtos()
    raw_uuid = "00000000-0000-0000-0000-000000000001"
    invalid_audit_handles = (
        raw_uuid,
        "0123456789abcdef",
        "audh_0123456789abcdef",
        "audh_v2_0123456789abcdef",
        "backh_v1_0123456789abcdef",
        "audh_v1_01234567-89abcdef",
        "audh_v1_0123456789abcdef\n",
    )
    for audit_handle in invalid_audit_handles:
        _assert_rejects_payload(
            dtos.AuditEventSummaryView,
            {**_audit_summary_payload(), "audit_handle": audit_handle},
        )
        _assert_rejects_payload(
            dtos.AuditVerifyRequest,
            {**_valid_payloads()["AuditVerifyRequest"], "start_audit_handle": audit_handle},
        )

    invalid_backup_handles = (
        raw_uuid,
        "0123456789abcdef",
        "backh_0123456789abcdef",
        "backh_v2_0123456789abcdef",
        "audh_v1_0123456789abcdef",
        "backh_v1_01234567-89abcdef",
        "backh_v1_0123456789abcdef\n",
    )
    for backup_handle in invalid_backup_handles:
        _assert_rejects_payload(
            dtos.BackupSummaryView,
            {**_backup_summary_payload(), "backup_handle": backup_handle},
        )

    for cursor in (raw_uuid, "cursor_0123456789abcdef", "curh_v2_0123456789abcdef"):
        _assert_rejects_payload(
            dtos.AuditFilter, {**_valid_payloads()["AuditFilter"], "cursor": cursor}
        )
        _assert_rejects_payload(
            dtos.BackupListView,
            {**_valid_payloads()["BackupListView"], "next_cursor": cursor},
        )


def test_lifecycle_dtos_bound_strings_collections_enums_and_aware_times() -> None:
    dtos = _lifecycle_dtos()
    payloads = _valid_payloads()

    for category in (
        "auth",
        "profile",
        "consent",
        "memory",
        "provider",
        "budget",
        "privacy",
        "access",
        "backup",
        "download",
        "system",
    ):
        assert dtos.AuditFilter.model_validate(
            {**payloads["AuditFilter"], "categories": (category,)}
        )
    _assert_rejects_payload(dtos.AuditFilter, {**payloads["AuditFilter"], "categories": ("stt",)})
    _assert_rejects_payload(
        dtos.AuditFilter,
        {**payloads["AuditFilter"], "categories": ("backup", "backup")},
    )
    _assert_rejects_payload(
        dtos.AuditFilter,
        {**payloads["AuditFilter"], "outcomes": ("allowed", "allowed")},
    )
    _assert_rejects_payload(dtos.AuditFilter, {**payloads["AuditFilter"], "limit": 101})
    _assert_rejects_payload(dtos.AuditFilter, {**payloads["AuditFilter"], "limit": True})
    _assert_rejects_payload(
        dtos.AuditFilter,
        {**payloads["AuditFilter"], "occurred_after": datetime(2026, 8, 27, 9, 30)},
    )
    _assert_rejects_payload(
        dtos.AuditFilter,
        {**payloads["AuditFilter"], "occurred_after": _aware(10), "occurred_before": _aware()},
    )

    _assert_rejects_payload(
        dtos.AuditEventSummaryView,
        {**payloads["AuditEventSummaryView"], "reason_code": ""},
    )
    _assert_rejects_payload(
        dtos.AuditEventSummaryView,
        {**payloads["AuditEventSummaryView"], "reason_code": "bad\nreason"},
    )
    assert (
        dtos.AuditEventSummaryView.model_validate(
            {**payloads["AuditEventSummaryView"], "reason_code": "e\u0301"}
        ).reason_code
        == "é"
    )
    _assert_rejects_payload(
        dtos.AuditEventSummaryView,
        {**payloads["AuditEventSummaryView"], "public_hash_hex": "A" * 64},
    )
    _assert_rejects_payload(
        dtos.AuditListView,
        {**payloads["AuditListView"], "items": tuple(_audit_summary_payload() for _ in range(101))},
    )

    for state in ("creating", "verifying"):
        assert dtos.BackupSummaryView.model_validate(
            {
                **_backup_summary_payload(),
                "state": state,
                "completed_at": None,
                "integrity_state": "not_verified",
                "manifest_hash_hex": None,
            }
        )
    for state in (
        "available",
        "verified",
        "restore_pending",
        "restore_running",
        "restored",
        "failed",
        "expired",
    ):
        assert dtos.BackupSummaryView.model_validate({**_backup_summary_payload(), "state": state})
    _assert_rejects_payload(
        dtos.BackupSummaryView, {**_backup_summary_payload(), "state": "deleted"}
    )
    _assert_rejects_payload(
        dtos.BackupSummaryView,
        {**_backup_summary_payload(), "created_at": datetime(2026, 8, 27, 9, 30)},
    )
    _assert_rejects_payload(dtos.BackupView, {**payloads["BackupView"], "restore_available": 1})
    _assert_rejects_payload(
        dtos.BackupListView,
        {
            **payloads["BackupListView"],
            "items": tuple(_backup_summary_payload() for _ in range(101)),
        },
    )
    _assert_rejects_payload(
        dtos.BackupVerificationView,
        {**payloads["BackupVerificationView"], "manifest_hash_hex": "g" * 64},
    )


def test_lifecycle_views_reject_inconsistent_integrity_and_lifecycle_state() -> None:
    dtos = _lifecycle_dtos()
    payloads = _valid_payloads()

    assert dtos.AuditVerificationView.model_validate(payloads["AuditVerificationView"])
    assert dtos.AuditVerificationView.model_validate(
        {
            **payloads["AuditVerificationView"],
            "state": "unavailable",
            "checked_count_band": "none",
            "first_audit_handle": None,
            "last_audit_handle": None,
            "root_hash_hex": None,
        }
    )
    _assert_rejects_payload(
        dtos.AuditVerificationView,
        {**payloads["AuditVerificationView"], "state": "verified", "root_hash_hex": None},
    )
    _assert_rejects_payload(
        dtos.AuditVerificationView,
        {**payloads["AuditVerificationView"], "checked_count_band": "none"},
    )
    _assert_rejects_payload(
        dtos.AuditVerificationView,
        {
            **payloads["AuditVerificationView"],
            "state": "unavailable",
            "first_audit_handle": "audh_v1_0123456789abcdef",
        },
    )
    _assert_rejects_payload(
        dtos.AuditVerificationView,
        {
            **payloads["AuditVerificationView"],
            "checked_count_band": "single",
            "last_audit_handle": "audh_v1_0123456789abcdeb",
        },
    )
    _assert_rejects_payload(
        dtos.AuditVerificationView,
        {
            **payloads["AuditVerificationView"],
            "checked_count_band": "few",
            "last_audit_handle": "audh_v1_0123456789abcdea",
        },
    )

    assert dtos.BackupSummaryView.model_validate(_backup_summary_payload())
    assert dtos.BackupSummaryView.model_validate(
        {
            **_backup_summary_payload(),
            "state": "creating",
            "completed_at": None,
            "integrity_state": "not_verified",
            "manifest_hash_hex": None,
        }
    )
    _assert_rejects_payload(
        dtos.BackupSummaryView,
        {**_backup_summary_payload(), "completed_at": _aware(-60)},
    )
    _assert_rejects_payload(
        dtos.BackupSummaryView,
        {**_backup_summary_payload(), "expires_at": _aware(-60)},
    )
    _assert_rejects_payload(
        dtos.BackupSummaryView,
        {**_backup_summary_payload(), "state": "available", "completed_at": None},
    )
    _assert_rejects_payload(
        dtos.BackupSummaryView,
        {
            **_backup_summary_payload(),
            "state": "creating",
            "completed_at": _aware(60),
            "integrity_state": "not_verified",
        },
    )
    _assert_rejects_payload(
        dtos.BackupSummaryView,
        {
            **_backup_summary_payload(),
            "integrity_state": "verified",
            "manifest_hash_hex": None,
        },
    )
    for state in ("verified", "restore_pending", "restore_running", "restored"):
        _assert_rejects_payload(
            dtos.BackupSummaryView,
            {
                **_backup_summary_payload(),
                "state": state,
                "integrity_state": "failed",
            },
        )
    _assert_rejects_payload(
        dtos.BackupVerificationView,
        {**payloads["BackupVerificationView"], "state": "verified", "manifest_hash_hex": None},
    )
    _assert_rejects_payload(
        dtos.BackupView,
        {
            **payloads["BackupView"],
            "verified_at": _aware(-60),
        },
    )
    _assert_rejects_payload(
        dtos.BackupView,
        {
            **payloads["BackupView"],
            "completed_at": _aware(180),
            "verified_at": _aware(120),
        },
    )
    _assert_rejects_payload(
        dtos.BackupView,
        {
            **payloads["BackupView"],
            "integrity_state": "not_verified",
            "verified_at": _aware(120),
        },
    )
    for state in ("creating", "verifying", "failed", "expired"):
        completed_at = None if state in {"creating", "verifying"} else _aware(60)
        _assert_rejects_payload(
            dtos.BackupView,
            {
                **payloads["BackupView"],
                "state": state,
                "completed_at": completed_at,
                "integrity_state": "not_verified",
                "manifest_hash_hex": None,
                "verified_at": None,
                "restore_available": True,
            },
        )


def test_audit_verification_none_count_band_is_state_exact() -> None:
    dtos = _lifecycle_dtos()
    empty_verification: dict[str, object] = {
        "state": "verified",
        "checked_at": _aware(120),
        "checked_count_band": "none",
        "first_audit_handle": None,
        "last_audit_handle": None,
        "root_hash_hex": None,
    }

    assert dtos.AuditVerificationView.model_validate(empty_verification)
    assert dtos.AuditVerificationView.model_validate({**empty_verification, "state": "unavailable"})
    _assert_rejects_payload(
        dtos.AuditVerificationView,
        {**empty_verification, "root_hash_hex": "c" * 64},
    )
    for state in ("gap", "tampered"):
        _assert_rejects_payload(
            dtos.AuditVerificationView,
            {**empty_verification, "state": state},
        )
        assert dtos.AuditVerificationView.model_validate(
            {
                **empty_verification,
                "state": state,
                "checked_count_band": "few",
                "first_audit_handle": "audh_v1_0123456789abcdea",
                "last_audit_handle": "audh_v1_0123456789abcdef",
            }
        )


def test_backup_manifest_and_expiry_evidence_is_state_exact() -> None:
    dtos = _lifecycle_dtos()
    available_unverified = {
        **_backup_summary_payload(),
        "integrity_state": "not_verified",
        "manifest_hash_hex": None,
    }
    assert dtos.BackupSummaryView.model_validate(available_unverified)
    assert dtos.BackupSummaryView.model_validate(
        {
            **available_unverified,
            "state": "creating",
            "completed_at": None,
            "expires_at": _aware(86_400),
        }
    )
    assert dtos.BackupSummaryView.model_validate(
        {
            **available_unverified,
            "state": "failed",
            "integrity_state": "failed",
        }
    )

    for integrity_state in ("not_verified", "failed", "unavailable"):
        _assert_rejects_payload(
            dtos.BackupSummaryView,
            {
                **_backup_summary_payload(),
                "integrity_state": integrity_state,
                "manifest_hash_hex": "b" * 64,
            },
        )

    _assert_rejects_payload(
        dtos.BackupSummaryView,
        {**_backup_summary_payload(), "state": "expired", "expires_at": None},
    )
    for expires_at in (_aware(30), _aware(60)):
        _assert_rejects_payload(
            dtos.BackupSummaryView,
            {**_backup_summary_payload(), "expires_at": expires_at},
        )

    backup_view = _valid_payloads()["BackupView"]
    for expires_at in (_aware(90), _aware(120)):
        _assert_rejects_payload(
            dtos.BackupView,
            {**backup_view, "expires_at": expires_at},
        )

    verification_payload = _valid_payloads()["BackupVerificationView"]
    assert dtos.BackupVerificationView.model_validate(verification_payload)
    for verification_state in ("not_verified", "failed", "unavailable"):
        without_manifest = {
            **verification_payload,
            "state": verification_state,
            "manifest_hash_hex": None,
        }
        assert dtos.BackupVerificationView.model_validate(without_manifest)
        _assert_rejects_payload(
            dtos.BackupVerificationView,
            {**without_manifest, "manifest_hash_hex": "d" * 64},
        )


def test_backup_path_is_the_only_request_target_and_restore_requires_exact_label() -> None:
    dtos = _lifecycle_dtos()
    payloads = _valid_payloads()

    assert tuple(dtos.BackupVerifyRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
    )
    assert tuple(dtos.BackupRestoreRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
        "exact_label",
    )

    assert dtos.BackupVerifyRequest.model_validate(payloads["BackupVerifyRequest"])
    assert dtos.BackupRestoreRequest.model_validate(payloads["BackupRestoreRequest"])
    for model_name in ("BackupVerifyRequest", "BackupRestoreRequest"):
        _assert_rejects_payload(
            getattr(dtos, model_name),
            {
                **payloads[model_name],
                "backup_handle": "backh_v1_differenttarget",
            },
        )

    for exact_label in (
        "",
        " backup-2026-08-27",
        "backup-2026-08-27 ",
        "backup-2026-08-27\n",
        "archive-2026-08-27",
        "backup-é",
        "backup-" + "a" * 122,
    ):
        _assert_rejects_payload(
            dtos.BackupRestoreRequest,
            {**payloads["BackupRestoreRequest"], "exact_label": exact_label},
        )

    _assert_rejects_payload(
        dtos.BackupRestoreRequest,
        {
            **_mutation_base(),
            "restore_acknowledged": True,
        },
    )
