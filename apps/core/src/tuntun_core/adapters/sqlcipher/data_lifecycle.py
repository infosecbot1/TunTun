from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import hmac
import json
import os
import secrets
import shutil
import stat
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from enum import Enum
from functools import partial
from json import JSONDecodeError
from pathlib import Path
from typing import Literal, Protocol, cast
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from pydantic import ValidationError
from sqlalchemy import Engine
from sqlalchemy.exc import IntegrityError as SqlAlchemyIntegrityError
from sqlalchemy.exc import OperationalError as SqlAlchemyOperationalError
from tuntun_contracts.actions import ActionReceipt
from tuntun_contracts.budget import BudgetSettlementRequest
from tuntun_contracts.memory import MemoryReadContext, MemoryRecord
from tuntun_contracts.policy import AuthContext
from tuntun_contracts.ports import ClockPort
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.connection import _registry_snapshot, open_sqlcipher
from tuntun_core.adapters.sqlcipher.identity_repositories import (
    finalize_revoked_subject_provider_calls_in_transaction,
)
from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
from tuntun_core.adapters.sqlcipher.memory_projection import current_memory_owner_generation
from tuntun_core.adapters.sqlcipher.native_terminal import (
    owned_connection,
    publisher_cleanup_pending,
)
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.adapters.sqlcipher.restore_ownership import (
    PublicationCompletion,
    PublisherLease,
    run_fenced_restore,
)
from tuntun_core.config.secure_paths import ensure_private_directory
from tuntun_core.domain.profile import Profile
from tuntun_core.services.actions.approval_closure_port import ApprovalClosureHistoryPort
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.data_lifecycle.backup import (
    BackupCreateCommand,
    BackupIntegrityState,
    BackupLifecycleState,
    BackupRestoreReceipt,
    FailedBackupCreation,
    ManagedBackup,
)
from tuntun_core.services.data_lifecycle.backup_format import (
    BackupManifest,
    BackupRecipient,
    VerifiedBackup,
    stage_verified_backup_snapshot,
)
from tuntun_core.services.data_lifecycle.deletion import (
    BackupReconciliationResult,
    DeletionJobState,
    ManagedBackupReconciliationPending,
    PostDeletionBackup,
    ProfileDeletionCommand,
    ProfileDeletionJob,
    post_deletion_backup_id,
)
from tuntun_core.services.data_lifecycle.export import (
    ACTION_RESULT_MAX_PAYLOAD_BYTES,
    ActionResult,
    ActionResultMetadata,
    MemoryExportCommand,
    _receipt_matches_result,
    _sanitize_result_filename,
)
from tuntun_core.services.identity.subject_revocation import SubjectAuthorityRevocationCascade
from tuntun_core.services.identity.subject_revocation_handlers import (
    ProviderRevocationEvidenceQuarantined,
)
from tuntun_core.services.search.route_authorization import (
    destroy_profile_search_evidence_in_transaction,
    require_profile_search_cleanup_complete_in_transaction,
    require_profile_search_graph_integrity_in_transaction,
)
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol

_PROFILE_DELETION_OPERATION = "profile.delete"
_PROFILE_DELETION_JOB_NAMESPACE = uuid5(
    NAMESPACE_URL,
    "https://tuntun.local/profile-deletion/job/v1",
)
_PROFILE_DELETION_TOMBSTONE_NAMESPACE = uuid5(
    NAMESPACE_URL,
    "https://tuntun.local/profile-deletion/tombstone/v1",
)
_PROFILE_DELETION_TIMER_CANCEL_NAMESPACE = uuid5(
    NAMESPACE_URL,
    "https://tuntun.local/profile-deletion/timer-cancel/v1",
)
_DELETION_JOB_TTL = timedelta(days=30)
_ACTION_RESULT_BINARY_ENVELOPE_KEY = "__tuntun_action_result_binary_v1"
_MAX_ACTION_RESULT_PAYLOAD_BYTES = ACTION_RESULT_MAX_PAYLOAD_BYTES
_DeletionJobSnapshot = tuple[str, str, DeletionJobState]
_SQLCIPHER_SIDECAR_SUFFIXES = ("-wal", "-shm")


_CANCELLED_ACTION_RESULT_OUTCOME = ("action_result_cancelled",)
_ActionResultRowOutcome = Mapping[str, object] | tuple[str]


class _FacadeFactory:
    def __init__(self, factory: Callable[[AsyncUnitOfWorkProtocol], object]) -> None:
        self._factory = factory

    def bind(self, uow: object) -> object:
        return self._factory(cast(AsyncUnitOfWorkProtocol, uow))


class PrivacyAuthorityPort(Protocol):
    def require_open(self) -> None: ...


def action_result_repository_facades(
    action_results: SqlOneTimeActionResultStore,
) -> Mapping[str, _FacadeFactory]:
    if type(action_results) is not SqlOneTimeActionResultStore:
        raise TypeError("action result store must be exact")
    return {
        "action_results": _FacadeFactory(lambda uow: SqlActionResultRepository(uow, action_results))
    }


def _now_datetime() -> datetime:
    return datetime.now(UTC)


class _RowMappingSource(Protocol):
    @property
    def _mapping(self) -> Mapping[str, object]: ...


def _row_to_dict(row: object | None) -> dict[str, object] | None:
    if row is None:
        return None
    return dict(cast(_RowMappingSource, row)._mapping)


def _uuid_field(value: object, reason: str) -> UUID:
    if type(value) is not str or len(value) != 36:
        raise ValueError(reason)
    try:
        return UUID(value)
    except ValueError:
        raise ValueError(reason) from None


def _int_field(value: object, reason: str) -> int:
    if type(value) is not int:
        raise ValueError(reason)
    return value


def _optional_uuid_text(value: object) -> str | None:
    if value is None:
        return None
    return str(_uuid_field(value, "profile row corrupt"))


def _deletion_job_scope(profile_id: UUID) -> str:
    return f"profile:{profile_id}"


def _profile_from_deletion_scope(scope: object) -> UUID:
    if type(scope) is not str or not scope.startswith("profile:"):
        raise ValueError("profile deletion job scope corrupt")
    return _uuid_field(scope.removeprefix("profile:"), "profile deletion job scope corrupt")


def _profile_deletion_job_id(profile_id: UUID, idempotency_key: UUID) -> UUID:
    return uuid5(_PROFILE_DELETION_JOB_NAMESPACE, f"{profile_id}:{idempotency_key}")


def _profile_deletion_tombstone_id(profile_id: UUID, idempotency_key: UUID) -> UUID:
    return uuid5(_PROFILE_DELETION_TOMBSTONE_NAMESPACE, f"{profile_id}:{idempotency_key}")


def _post_deletion_backup_id(job_id: UUID, profile_id: UUID) -> UUID:
    return post_deletion_backup_id(job_id, profile_id)


def _timer_cancel_idempotency_key(profile_id: UUID, idempotency_key: UUID) -> UUID:
    return uuid5(_PROFILE_DELETION_TIMER_CANCEL_NAMESPACE, f"{profile_id}:{idempotency_key}")


def _profile_export_memory_record(record: MemoryRecord) -> Mapping[str, object]:
    if type(record) is not MemoryRecord:
        raise TypeError("profile export memory record requires exact record")
    content = record.content.model_dump(mode="json")
    kind = content.get("kind")
    if type(kind) is not str:
        raise ValueError("profile export memory content kind corrupt")
    return {
        "audience": record.audience.value,
        "body": content,
        "body_redaction_reason": None,
        "body_visible": True,
        "kind": kind,
        "memory_id": str(record.memory_id),
        "sensitivity": record.sensitivity.value,
        "valid_until": None if record.valid_until is None else utc_storage(record.valid_until),
        "version": record.version,
    }


def _profile_export_memory_snapshot_key(
    row: Mapping[str, object],
) -> tuple[str, int, str, str, str, str | None]:
    reason = "profile export memory row corrupt"
    valid_until = row["valid_until"]
    valid_until_text = None
    if valid_until is not None:
        valid_until_text = utc_storage(
            parse_utc_storage(_text_field(valid_until, reason, maximum=27))
        )
    return (
        str(_uuid_field(row["memory_id"], reason)),
        _int_field(row["version"], reason),
        _text_field(row["kind"], reason, maximum=32),
        _text_field(row["audience"], reason, maximum=32),
        _text_field(row["sensitivity"], reason, maximum=32),
        valid_until_text,
    )


def _profile_export_memory_record_key(
    record: MemoryRecord,
) -> tuple[str, int, str, str, str, str | None]:
    kind = getattr(record.content, "kind", None)
    if type(kind) is not str:
        raise ValueError("profile export memory record corrupt")
    return (
        str(record.memory_id),
        record.version,
        kind,
        record.audience.value,
        record.sensitivity.value,
        None if record.valid_until is None else utc_storage(record.valid_until),
    )


def _profile_export_consent_receipt(row: Mapping[str, object]) -> Mapping[str, object]:
    granted = _int_field(row["granted"], "profile export consent row corrupt")
    if granted not in {0, 1}:
        raise ValueError("profile export consent row corrupt")
    guardian_generation = row["guardian_generation"]
    return {
        "actor_id": str(_uuid_field(row["actor_id"], "profile export consent row corrupt")),
        "created_at": row["created_at"],
        "disclosure_version": _text_field(
            row["disclosure_version"], "profile export consent row corrupt", maximum=128
        ),
        "expires_at": row["expires_at"],
        "granted": bool(granted),
        "guardian_generation": None
        if guardian_generation is None
        else _int_field(guardian_generation, "profile export consent row corrupt"),
        "guardian_id": _optional_uuid_text(row["guardian_id"]),
        "policy_version": _text_field(
            row["policy_version"], "profile export consent row corrupt", maximum=128
        ),
        "purpose": _text_field(row["purpose"], "profile export consent row corrupt", maximum=64),
        "receipt_id": str(_uuid_field(row["id"], "profile export consent row corrupt")),
    }


def _profile_export_summary(*, available: bool, count: int) -> Mapping[str, object]:
    return {"available": available, "count": count}


def _require_profile_export_current_owner_authority(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    actor_id: UUID,
) -> int:
    if not _table_exists(tx, "current_owner_authority"):
        raise PermissionError("profile_export_not_authorized")
    owner_generation = current_memory_owner_generation(tx, household_id, actor_id)
    if owner_generation is None:
        raise PermissionError("profile_export_not_authorized")
    return owner_generation


def _profile_export_unique_rows(
    rows: tuple[Mapping[str, object], ...],
    *,
    identity_field: str,
    duplicate_reason: str,
) -> tuple[Mapping[str, object], ...]:
    seen: set[str] = set()
    for row in rows:
        value = row[identity_field]
        if type(value) is not str:
            raise ValueError("profile export account row corrupt")
        if value in seen:
            raise PermissionError(duplicate_reason)
        seen.add(value)
    return tuple(sorted(rows, key=lambda row: cast(str, row[identity_field])))


def _profile_export_enrollment_session(row: Mapping[str, object]) -> Mapping[str, object]:
    return {
        "closed_at": row["closed_at"],
        "created_at": row["created_at"],
        "enrollment_id": str(_uuid_field(row["id"], "profile export enrollment row corrupt")),
        "expires_at": row["expires_at"],
        "modality": _text_field(
            row["modality"], "profile export enrollment row corrupt", maximum=16
        ),
        "reenrollment_days": _int_field(
            row["reenrollment_days"], "profile export enrollment row corrupt"
        ),
        "state": _text_field(row["state"], "profile export enrollment row corrupt", maximum=16),
    }


def _profile_export_biometric_template(
    row: Mapping[str, object],
    *,
    exported_at_text: str,
) -> Mapping[str, object]:
    revoked_at = row["revoked_at"]
    expires_at = row["expires_at"]
    status = (
        "revoked"
        if revoked_at is not None
        else "expired"
        if expires_at is not None and cast(str, expires_at) <= exported_at_text
        else "active"
    )
    return {
        "created_at": row["created_at"],
        "expires_at": expires_at,
        "modality": _text_field(
            row["modality"], "profile export biometric row corrupt", maximum=16
        ),
        "model_version": _text_field(
            row["model_version"], "profile export biometric row corrupt", maximum=128
        ),
        "revoked_at": revoked_at,
        "status": status,
        "template_id": str(_uuid_field(row["id"], "profile export biometric row corrupt")),
    }


def _profile_export_credential(row: Mapping[str, object]) -> Mapping[str, object]:
    active = _int_field(row["active"], "profile export credential row corrupt")
    if active not in {0, 1}:
        raise ValueError("profile export credential row corrupt")
    return {
        "active": bool(active),
        "authority_generation": _int_field(
            row["authority_generation"], "profile export credential row corrupt"
        ),
        "capability": _text_field(
            row["capability"], "profile export credential row corrupt", maximum=32
        ),
        "created_at": row["created_at"],
        "credential_id": str(_uuid_field(row["id"], "profile export credential row corrupt")),
        "factor": _text_field(row["factor"], "profile export credential row corrupt", maximum=16),
        "failed_attempts": _int_field(
            row["failed_attempts"], "profile export credential row corrupt"
        ),
        "last_failed_at": row["last_failed_at"],
        "revoked_at": row["revoked_at"],
        "throttle_until": row["throttle_until"],
        "version": _int_field(row["version"], "profile export credential row corrupt"),
    }


def _profile_export_auth_challenge(row: Mapping[str, object]) -> Mapping[str, object]:
    return {
        "challenge_id": str(_uuid_field(row["id"], "profile export challenge row corrupt")),
        "credential_id": _optional_uuid_text(row["credential_id"]),
        "expires_at": row["expires_at"],
        "factor": _text_field(row["factor"], "profile export challenge row corrupt", maximum=16),
        "issued_at": row["issued_at"],
        "requested_assurance": _text_field(
            row["requested_assurance"], "profile export challenge row corrupt", maximum=32
        ),
        "state": _text_field(row["state"], "profile export challenge row corrupt", maximum=16),
        "verified_at": row["verified_at"],
    }


def _profile_export_admin_session(row: Mapping[str, object]) -> Mapping[str, object]:
    return {
        "absolute_expires_at": row["absolute_expires_at"],
        "access_mode": _text_field(
            row["access_mode"], "profile export admin session row corrupt", maximum=16
        ),
        "admin_session_id": str(_uuid_field(row["id"], "profile export admin session row corrupt")),
        "authenticated_at": row["authenticated_at"],
        "idle_expires_at": row["idle_expires_at"],
        "owner_generation": _int_field(
            row["owner_generation"], "profile export admin session row corrupt"
        ),
        "profile_version": _int_field(
            row["profile_version"], "profile export admin session row corrupt"
        ),
        "revoked_at": row["revoked_at"],
        "session_version": _int_field(
            row["session_version"], "profile export admin session row corrupt"
        ),
    }


def _profile_export_timer(row: Mapping[str, object]) -> Mapping[str, object]:
    return {
        "created_at": row["created_at"],
        "due_at": row["due_at"],
        "duration_seconds": _int_field(row["duration_seconds"], "profile export timer row corrupt"),
        "state": _text_field(row["state"], "profile export timer row corrupt", maximum=16),
        "terminal_at": row["terminal_at"],
        "timer_id": str(_uuid_field(row["timer_id"], "profile export timer row corrupt")),
        "version": _int_field(row["version"], "profile export timer row corrupt"),
    }


def _profile_export_memory_proposal(row: Mapping[str, object]) -> Mapping[str, object]:
    return {
        "created_at": row["created_at"],
        "expires_at": row["expires_at"],
        "operation": _text_field(
            row["operation"], "profile export proposal row corrupt", maximum=16
        ),
        "proposal_id": str(_uuid_field(row["proposal_id"], "profile export proposal row corrupt")),
        "status": _text_field(row["status"], "profile export proposal row corrupt", maximum=16),
        "target_memory_id": _optional_uuid_text(row["target_memory_id"]),
    }


def _state_field(value: object) -> DeletionJobState:
    if value in {"open", "backup_reconciliation_pending", "complete"}:
        return cast(DeletionJobState, value)
    raise ValueError("profile deletion job state corrupt")


def _table_exists(tx: UnitOfWorkProtocol, table_name: str) -> bool:
    row = tx.exec_driver_sql(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    ).fetchone()
    return row is not None


def _opaque_sql_result_token() -> str:
    return secrets.token_urlsafe(32)


def _token_sha256(token: str) -> str:
    if type(token) is not str or not 32 <= len(token) <= 128:
        raise PermissionError("action_result_token_invalid")
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _json_ready(value: object) -> object:
    if type(value) in {str, int, float, bool} or value is None:
        return value
    if type(value) is UUID:
        return str(value)
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Mapping):
        ready: dict[str, object] = {}
        for key, item in value.items():
            if type(key) is not str:
                raise TypeError("action result JSON object keys must be text")
            ready[key] = _json_ready(item)
        return ready
    if type(value) is tuple:
        return [_json_ready(item) for item in cast(tuple[object, ...], value)]
    if type(value) is list:
        return [_json_ready(item) for item in cast(list[object], value)]
    model_dump = getattr(value, "model_dump", None)
    if callable(model_dump):
        return _json_ready(model_dump(mode="json"))
    raise TypeError("action result document must be JSON compatible")


def _json_dumps(value: object) -> str:
    return json.dumps(
        _json_ready(value),
        allow_nan=False,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _stored_action_result_document(result: ActionResult) -> Mapping[str, object]:
    if result.payload is None:
        return result.document
    if not 1 <= len(result.payload) <= _MAX_ACTION_RESULT_PAYLOAD_BYTES:
        raise ValueError("action result payload size is invalid")
    return {
        _ACTION_RESULT_BINARY_ENVELOPE_KEY: {
            "document": _json_ready(result.document),
            "payload_b64": base64.b64encode(result.payload).decode("ascii"),
            "payload_bytes": len(result.payload),
            "payload_sha256": hashlib.sha256(result.payload).hexdigest(),
        }
    }


def _decode_action_result_document(value: object) -> tuple[Mapping[str, object], bytes | None]:
    stored = _json_object(value, "action result document row corrupt")
    envelope = stored.get(_ACTION_RESULT_BINARY_ENVELOPE_KEY)
    if envelope is None:
        return stored, None
    if set(stored) != {_ACTION_RESULT_BINARY_ENVELOPE_KEY} or not isinstance(envelope, Mapping):
        raise ValueError("action result document row corrupt")
    envelope = cast(Mapping[str, object], envelope)
    if set(envelope) != {"document", "payload_b64", "payload_bytes", "payload_sha256"}:
        raise ValueError("action result document row corrupt")
    document = envelope.get("document")
    if not isinstance(document, Mapping):
        raise ValueError("action result document row corrupt")
    payload_size = _int_field(envelope.get("payload_bytes"), "action result document row corrupt")
    if not 1 <= payload_size <= _MAX_ACTION_RESULT_PAYLOAD_BYTES:
        raise ValueError("action result document row corrupt")
    payload_text = _text_field(
        envelope.get("payload_b64"),
        "action result document row corrupt",
        maximum=((_MAX_ACTION_RESULT_PAYLOAD_BYTES + 2) // 3) * 4,
    )
    try:
        payload = base64.b64decode(payload_text.encode("ascii"), validate=True)
    except (binascii.Error, UnicodeEncodeError, ValueError) as exc:
        raise ValueError("action result document row corrupt") from exc
    if len(payload) != payload_size:
        raise ValueError("action result document row corrupt")
    payload_sha256 = _text_field(
        envelope.get("payload_sha256"),
        "action result document row corrupt",
        maximum=64,
    )
    if not hmac.compare_digest(hashlib.sha256(payload).hexdigest(), payload_sha256):
        raise ValueError("action result document row corrupt")
    return dict(cast(Mapping[str, object], document)), payload


def _backup_manifest_json(manifest: BackupManifest) -> str:
    if type(manifest) is not BackupManifest:
        raise TypeError("backup manifest must be exact")
    return json.dumps(
        {
            "archive_id": manifest.archive_id,
            "manifest_sha256": manifest.manifest_sha256,
            "plaintext_sha256": manifest.plaintext_sha256,
            "total_plaintext_bytes": manifest.total_plaintext_bytes,
            "chunk_count": manifest.chunk_count,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _backup_manifest_from_json(value: object) -> BackupManifest:
    document = _json_object(value, "managed backup manifest row corrupt")
    return BackupManifest(
        archive_id=_text_field(
            document["archive_id"], "managed backup manifest row corrupt", maximum=32
        ),
        manifest_sha256=_text_field(
            document["manifest_sha256"],
            "managed backup manifest row corrupt",
            maximum=64,
        ),
        plaintext_sha256=_text_field(
            document["plaintext_sha256"],
            "managed backup manifest row corrupt",
            maximum=64,
        ),
        total_plaintext_bytes=_int_field(
            document["total_plaintext_bytes"],
            "managed backup manifest row corrupt",
        ),
        chunk_count=_int_field(document["chunk_count"], "managed backup manifest row corrupt"),
    )


def _indexed_profile_ids(content_profile_ids: Sequence[UUID] | None) -> tuple[UUID, ...] | None:
    if content_profile_ids is None:
        return None
    profile_ids = tuple(content_profile_ids)
    if any(type(profile_id) is not UUID for profile_id in profile_ids):
        raise TypeError("managed backup content profile ids must be exact UUIDs")
    unique = tuple(sorted(set(profile_ids), key=lambda profile_id: profile_id.hex))
    if len(unique) != len(profile_ids):
        raise ValueError("managed backup content profile ids must be unique")
    return unique


def _managed_backup_profile_index_evidence(
    *,
    backup_id: UUID,
    manifest_sha256: str,
    profile_id: UUID,
) -> str:
    _text_field(manifest_sha256, "managed backup manifest row corrupt", maximum=64)
    return hashlib.sha256(
        f"managed-backup-profile-index-v1:{backup_id}:{manifest_sha256}:{profile_id}".encode(
            "ascii"
        )
    ).hexdigest()


def _replace_managed_backup_profile_index(
    tx: UnitOfWorkProtocol,
    *,
    backup_id: UUID,
    manifest_sha256: str,
    profile_ids: Sequence[UUID],
    indexed_at: str,
) -> None:
    tx.exec_driver_sql(
        "DELETE FROM managed_backup_profile_index WHERE backup_id=?",
        (str(backup_id),),
    )
    for profile_id in profile_ids:
        tx.exec_driver_sql(
            "INSERT INTO managed_backup_profile_index "
            "(backup_id,profile_id,evidence_sha256,indexed_at) VALUES (?,?,?,?)",
            (
                str(backup_id),
                str(profile_id),
                _managed_backup_profile_index_evidence(
                    backup_id=backup_id,
                    manifest_sha256=manifest_sha256,
                    profile_id=profile_id,
                ),
                indexed_at,
            ),
        )


def _backup_lifecycle_state(value: object) -> BackupLifecycleState:
    if value in {"creating", "available", "verified", "restore_running", "restored", "failed"}:
        return cast(BackupLifecycleState, value)
    raise ValueError("managed backup state row corrupt")


def _backup_integrity_state(value: object) -> BackupIntegrityState:
    if value in {"not_verified", "verified", "failed", "unavailable"}:
        return cast(BackupIntegrityState, value)
    raise ValueError("managed backup integrity row corrupt")


def _optional_datetime(value: object, reason: str) -> datetime | None:
    if value is None:
        return None
    return parse_utc_storage(_text_field(value, reason, maximum=27))


def _managed_backup_from_row(row: Mapping[str, object]) -> ManagedBackup:
    manifest_json = row["manifest_json"]
    manifest_sha256 = row["manifest_sha256"]
    confirmation_label = row["confirmation_label"]
    if manifest_json is None or manifest_sha256 is None or confirmation_label is None:
        raise ValueError("managed backup row corrupt")
    return ManagedBackup(
        backup_id=_uuid_field(row["backup_id"], "managed backup row corrupt"),
        path=Path(_text_field(row["path"], "managed backup row corrupt", maximum=4096)),
        confirmation_label=_text_field(
            confirmation_label,
            "managed backup row corrupt",
            maximum=128,
        ),
        manifest=_backup_manifest_from_json(manifest_json),
        manifest_sha256=_text_field(manifest_sha256, "managed backup row corrupt", maximum=64),
        state=_backup_lifecycle_state(row["state"]),
        integrity_state=_backup_integrity_state(row["integrity_state"]),
        created_at=parse_utc_storage(
            _text_field(row["created_at"], "managed backup row corrupt", maximum=27)
        ),
        completed_at=_optional_datetime(row["completed_at"], "managed backup row corrupt"),
        verified_at=_optional_datetime(row["verified_at"], "managed backup row corrupt"),
        restore_run_id=_optional_uuid_value(
            row.get("restore_run_id"), "managed backup row corrupt"
        ),
        restored_at=_optional_datetime(row["restored_at"], "managed backup row corrupt"),
    )


def _listed_backup_from_row(row: Mapping[str, object]) -> ManagedBackup | FailedBackupCreation:
    if row["manifest_json"] is not None:
        return _managed_backup_from_row(row)
    if (
        row["state"] != "failed"
        or row["integrity_state"] != "failed"
        or row["completed_at"] is None
        or any(
            row[name] is not None
            for name in (
                "manifest_sha256",
                "archive_id",
                "confirmation_label",
                "verified_at",
                "restore_run_id",
                "restore_started_at",
                "restored_at",
                "content_indexed_at",
            )
        )
    ):
        raise ValueError("managed backup row corrupt")
    return FailedBackupCreation(
        backup_id=_uuid_field(row["backup_id"], "managed backup row corrupt"),
        path=Path(_text_field(row["path"], "managed backup row corrupt", maximum=4096)),
        created_at=parse_utc_storage(
            _text_field(row["created_at"], "managed backup row corrupt", maximum=27)
        ),
        completed_at=parse_utc_storage(
            _text_field(row["completed_at"], "managed backup row corrupt", maximum=27)
        ),
    )


def _backup_public_key_b64(public_key: bytes) -> str:
    if type(public_key) is not bytes or len(public_key) != 32:
        raise ValueError("backup recovery recipient public key must be raw X25519 bytes")
    return base64.b64encode(public_key).decode("ascii")


def _backup_public_key_from_b64(value: object) -> bytes:
    text = _text_field(value, "backup recovery recipient row corrupt", maximum=44)
    try:
        decoded = base64.b64decode(text.encode("ascii"), validate=True)
    except (ValueError, UnicodeEncodeError) as exc:
        raise ValueError("backup recovery recipient row corrupt") from exc
    if len(decoded) != 32:
        raise ValueError("backup recovery recipient row corrupt")
    return decoded


def _json_object(value: object, reason: str) -> Mapping[str, object]:
    if type(value) is not str:
        raise ValueError(reason)
    try:
        decoded = json.loads(value)
    except JSONDecodeError as exc:
        raise ValueError(reason) from exc
    if not isinstance(decoded, Mapping):
        raise ValueError(reason)
    return dict(cast(Mapping[str, object], decoded))


def _optional_uuid_value(value: object, reason: str) -> UUID | None:
    return None if value is None else _uuid_field(value, reason)


def _optional_int_value(value: object, reason: str) -> int | None:
    if value is None:
        return None
    return _int_field(value, reason)


def _receipt_from_action_result_row(row: Mapping[str, object]) -> ActionReceipt:
    try:
        return ActionReceipt.model_validate_json(
            _text_field(row["receipt_json"], "action result receipt row corrupt", maximum=8192),
            strict=True,
        )
    except (TypeError, ValidationError, ValueError) as exc:
        raise ValueError("action result receipt row corrupt") from exc


def _action_result_from_row(row: Mapping[str, object]) -> ActionResult:
    document, payload = _decode_action_result_document(row["document_json"])
    result = ActionResult(
        proposal_id=_uuid_field(row["proposal_id"], "action result row corrupt"),
        idempotency_key=_uuid_field(row["idempotency_key"], "action result row corrupt"),
        subject_id=_uuid_field(row["subject_id"], "action result row corrupt"),
        grant_id=_optional_uuid_value(row["grant_id"], "action result row corrupt"),
        receipt_id=_uuid_field(row["receipt_id"], "action result row corrupt"),
        receipt=_receipt_from_action_result_row(row),
        result_id=_uuid_field(row["result_id"], "action result row corrupt"),
        media_type=_text_field(row["media_type"], "action result row corrupt", maximum=128),
        cache_control="no-store",
        document=document,
        payload=payload,
        expires_at=parse_utc_storage(
            _text_field(row["expires_at"], "action result row corrupt", maximum=27)
        ),
        memory_id=_optional_uuid_value(row["memory_id"], "action result row corrupt"),
        memory_version=_optional_int_value(row["memory_version"], "action result row corrupt"),
        profile_id=_optional_uuid_value(row["profile_id"], "action result row corrupt"),
        filename=_text_field(row["filename"], "action result row corrupt", maximum=128),
        token=_text_field(row["token"], "action result row corrupt", maximum=128),
        content_disposition=_text_field(
            row["content_disposition"],
            "action result row corrupt",
            maximum=180,
        ),
    )
    return result


def _text_field(value: object, reason: str, *, maximum: int) -> str:
    if type(value) is not str or not 1 <= len(value) <= maximum:
        raise ValueError(reason)
    return value


def _terminal_field(state: str) -> str:
    if state == "consumed":
        return "consumed_at"
    if state == "cancelled":
        return "cancelled_at"
    if state == "expired":
        return "expired_at"
    raise ValueError("action result terminal state invalid")


def _expire_action_result_row_if_due(
    tx: UnitOfWorkProtocol,
    row: Mapping[str, object],
    *,
    now_text: str,
) -> Mapping[str, object]:
    if (
        row["state"] == "available"
        and _text_field(
            row["expires_at"],
            "action result row corrupt",
            maximum=27,
        )
        <= now_text
    ):
        _terminalize_action_result_row(
            tx,
            proposal_id=_uuid_field(row["proposal_id"], "action result row corrupt"),
            state="expired",
            now_text=now_text,
        )
        expired = _row_to_dict(
            tx.exec_driver_sql(
                "SELECT * FROM lifecycle_action_results WHERE proposal_id=?",
                (row["proposal_id"],),
            ).fetchone()
        )
        if expired is None:
            raise PermissionError("action_result_expired")
        return expired
    return row


def _terminalize_action_result_row(
    tx: UnitOfWorkProtocol,
    *,
    proposal_id: UUID,
    state: str,
    now_text: str,
) -> str | None:
    field = _terminal_field(state)
    token_row = tx.exec_driver_sql(
        "SELECT token FROM lifecycle_action_results WHERE proposal_id=? AND state='available'",
        (str(proposal_id),),
    ).fetchone()
    if token_row is None:
        return None
    token = token_row[0]
    if token is not None and type(token) is not str:
        raise ValueError("action result row corrupt")
    updated = tx.exec_driver_sql(
        f"UPDATE lifecycle_action_results SET state=?,document_json=NULL,token=NULL,"
        f"token_sha256=NULL,last_seen_at=?,{field}=? "
        "WHERE proposal_id=? AND state='available'",
        (state, now_text, now_text, str(proposal_id)),
    )
    if updated.rowcount != 1:
        return None
    return token


def _terminalize_action_results_bound_to_profile(
    tx: UnitOfWorkProtocol,
    *,
    profile_id: UUID,
    now_text: str,
    household_id: UUID | None = None,
) -> tuple[str, ...]:
    if not _table_exists(tx, "lifecycle_action_results"):
        return ()
    profile_text = str(profile_id)
    where = [
        "state='available'",
        "((profile_id=?) OR (action_name='profile.export' AND resource_id=?)",
    ]
    params: list[object] = [profile_text, profile_text]
    if _table_exists(tx, "memory_records"):
        memory_scope = "subject_id=?"
        memory_params: list[object] = [profile_text]
        if household_id is not None:
            memory_scope = "household_id=? AND subject_id=?"
            memory_params = [str(household_id), profile_text]
        memory_subquery = f"SELECT memory_id FROM memory_records WHERE {memory_scope}"
        where[-1] += (
            " OR (action_name='memory.export' "
            f"AND (memory_id IN ({memory_subquery}) OR resource_id IN ({memory_subquery})))"
        )
        params.extend(memory_params)
        params.extend(memory_params)
    where[-1] += ")"
    if household_id is not None:
        where.insert(1, "household_id=?")
        params.insert(0, str(household_id))
    rows = tx.exec_driver_sql(
        "SELECT proposal_id,token FROM lifecycle_action_results "
        f"WHERE {' AND '.join(where)} ORDER BY created_at,proposal_id",
        tuple(params),
    ).fetchall()
    tokens: list[str] = []
    for row in rows:
        proposal_id = _uuid_field(row[0], "action result row corrupt")
        token = _terminalize_action_result_row(
            tx,
            proposal_id=proposal_id,
            state="cancelled",
            now_text=now_text,
        )
        if token is not None:
            tokens.append(token)
    return tuple(tokens)


def _target_bound_action_name(action_name: str) -> bool:
    return action_name in {"memory.export", "profile.export"}


def _action_result_memory_id(row: Mapping[str, object]) -> UUID | None:
    memory_id = _optional_uuid_value(row["memory_id"], "action result row corrupt")
    resource_id = _optional_uuid_value(row["resource_id"], "action result row corrupt")
    action_name = _text_field(row["action_name"], "action result row corrupt", maximum=128)
    if action_name != "memory.export":
        return None
    if memory_id is None:
        return resource_id
    if resource_id is not None and resource_id != memory_id:
        return None
    return memory_id


def _memory_record_subject_profile_id(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    memory_id: UUID,
) -> UUID | None:
    if not _table_exists(tx, "memory_records"):
        return None
    row = tx.exec_driver_sql(
        "SELECT subject_id FROM memory_records WHERE household_id=? AND memory_id=? "
        "ORDER BY version DESC LIMIT 1",
        (str(household_id), str(memory_id)),
    ).fetchone()
    if row is None:
        return None
    return _uuid_field(row[0], "memory record row corrupt")


def _action_result_target_profile_id(
    tx: UnitOfWorkProtocol,
    row: Mapping[str, object],
) -> UUID | None:
    profile_id = _optional_uuid_value(row["profile_id"], "action result row corrupt")
    action_name = _text_field(row["action_name"], "action result row corrupt", maximum=128)
    if action_name == "memory.export":
        memory_id = _action_result_memory_id(row)
        memory_profile_id = None
        if memory_id is not None:
            memory_profile_id = _memory_record_subject_profile_id(
                tx,
                household_id=_uuid_field(row["household_id"], "action result row corrupt"),
                memory_id=memory_id,
            )
        if profile_id is not None:
            if memory_profile_id is not None and memory_profile_id != profile_id:
                return None
            return profile_id
        return memory_profile_id
    if profile_id is not None:
        return profile_id
    if action_name == "profile.export":
        return _optional_uuid_value(row["resource_id"], "action result row corrupt")
    return None


def _profile_subject_is_deleted(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    profile_id: UUID,
) -> bool:
    if not _table_exists(tx, "subjects"):
        return True
    row = _row_to_dict(
        tx.exec_driver_sql(
            "SELECT household_id,active,revoked_at FROM subjects WHERE id=?",
            (str(profile_id),),
        ).fetchone()
    )
    if row is None:
        return True
    if _uuid_field(row["household_id"], "profile row corrupt") != household_id:
        return True
    return _int_field(row["active"], "profile row corrupt") == 0 or row["revoked_at"] is not None


def _cancel_if_action_result_target_deleted(
    tx: UnitOfWorkProtocol,
    row: Mapping[str, object],
    *,
    now_text: str,
    terminal_retention_limit: int,
) -> bool:
    action_name = _text_field(row["action_name"], "action result row corrupt", maximum=128)
    profile_id = _action_result_target_profile_id(tx, row)
    household_id = _uuid_field(row["household_id"], "action result row corrupt")
    if profile_id is None:
        if not _target_bound_action_name(action_name):
            return False
    elif not _profile_subject_is_deleted(tx, household_id=household_id, profile_id=profile_id):
        return False
    _terminalize_action_result_row(
        tx,
        proposal_id=_uuid_field(row["proposal_id"], "action result row corrupt"),
        state="cancelled",
        now_text=now_text,
    )
    _prune_terminal_action_result_rows(
        tx,
        terminal_retention_limit=terminal_retention_limit,
    )
    return True


def _action_result_target_profile_id_from_result(
    tx: UnitOfWorkProtocol,
    result: ActionResult,
) -> UUID | None:
    receipt = result.receipt
    if type(receipt) is ActionReceipt and receipt.action_name == "memory.export":
        memory_profile_id = None
        memory_id = result.memory_id
        if memory_id is None and type(receipt.resource_id) is UUID:
            memory_id = receipt.resource_id
        if memory_id is not None:
            memory_profile_id = _memory_record_subject_profile_id(
                tx,
                household_id=receipt.household_id,
                memory_id=memory_id,
            )
        if result.profile_id is not None:
            if memory_profile_id is not None and memory_profile_id != result.profile_id:
                return None
            return result.profile_id
        return memory_profile_id
    if result.profile_id is not None:
        return result.profile_id
    if (
        type(receipt) is ActionReceipt
        and receipt.action_name == "profile.export"
        and type(receipt.resource_id) is UUID
    ):
        return receipt.resource_id
    return None


def _action_result_has_target_bound_receipt(result: ActionResult) -> bool:
    receipt = result.receipt
    if type(receipt) is ActionReceipt and _target_bound_action_name(receipt.action_name):
        return True
    return result.profile_id is not None or result.memory_id is not None


def _require_action_result_row(outcome: _ActionResultRowOutcome) -> Mapping[str, object]:
    if outcome == _CANCELLED_ACTION_RESULT_OUTCOME:
        raise PermissionError("action_result_cancelled")
    if not isinstance(outcome, Mapping):
        raise ValueError("action result transaction outcome corrupt")
    return outcome


def _prune_terminal_action_result_rows(
    tx: UnitOfWorkProtocol,
    *,
    terminal_retention_limit: int,
) -> None:
    count = int(
        tx.exec_driver_sql(
            "SELECT COUNT(*) FROM lifecycle_action_results WHERE state<>'available'"
        ).scalar_one()
    )
    excess = count - terminal_retention_limit
    if excess <= 0:
        return
    tx.exec_driver_sql(
        "DELETE FROM lifecycle_action_results WHERE proposal_id IN ("
        "SELECT proposal_id FROM lifecycle_action_results WHERE state<>'available' "
        "ORDER BY COALESCE(consumed_at,cancelled_at,expired_at),proposal_id LIMIT ?"
        ")",
        (excess,),
    )


class SqlOneTimeActionResultStore:
    """SQLCipher-backed C08 one-time result/download boundary."""

    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        *,
        clock: ClockPort,
        token_factory: Callable[[], str] = _opaque_sql_result_token,
        terminal_retention_limit: int = 1024,
        privacy_authority: PrivacyAuthorityPort | None = None,
    ) -> None:
        if type(uow_factory) is not AsyncUnitOfWorkFactory:
            raise TypeError("SQL action result store requires exact unit-of-work factory")
        if not callable(getattr(clock, "now", None)):
            raise TypeError("SQL action result store clock is invalid")
        if not callable(token_factory):
            raise TypeError("SQL action result token factory is invalid")
        if type(terminal_retention_limit) is not int or terminal_retention_limit < 1:
            raise ValueError("SQL action result tombstone limit must be positive")
        self._uow_factory = uow_factory
        self._clock = clock
        self._token_factory: Callable[[], str] = token_factory
        self._terminal_retention_limit = terminal_retention_limit
        if privacy_authority is not None and not callable(
            getattr(privacy_authority, "require_open", None)
        ):
            raise TypeError("privacy authority must expose require_open")
        self._privacy_authority = privacy_authority

    async def publish_once(self, result: ActionResult) -> ActionResult:
        self._require_privacy_open()
        published = self._prepare_result_for_storage(result)
        for _attempt in range(8):
            token = self._new_token()
            now_text = utc_storage(self._clock.now())
            try:
                async with self._uow_factory() as uow:
                    row = await uow.run_sync(
                        partial(
                            self._publish_once_in_tx,
                            result=published,
                            token=token,
                            now_text=now_text,
                            require_exact_replay=False,
                        )
                    )
                    await uow.commit()
                return _action_result_from_row(_require_action_result_row(row))
            except SqlAlchemyIntegrityError as exc:
                if not self._is_token_collision(exc):
                    raise
        raise RuntimeError("action_result_token_collision")

    async def publish_once_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        result: ActionResult,
    ) -> ActionResult | tuple[str]:
        if not isinstance(uow, AsyncUnitOfWorkProtocol):
            raise TypeError("action result unit of work is invalid")
        self._require_privacy_open()
        published = self._prepare_result_for_storage(result)
        for _attempt in range(8):
            token = self._new_token()
            now_text = utc_storage(self._clock.now())
            try:
                row = await uow.run_sync(
                    partial(
                        self._publish_once_in_tx,
                        result=published,
                        token=token,
                        now_text=now_text,
                        require_exact_replay=True,
                    )
                )
                if row == _CANCELLED_ACTION_RESULT_OUTCOME:
                    return row
                return _action_result_from_row(_require_action_result_row(row))
            except SqlAlchemyIntegrityError as exc:
                if not self._is_token_collision(exc):
                    raise
        raise RuntimeError("action_result_token_collision")

    async def recover_token_for_receipt(
        self,
        receipt: ActionReceipt,
        auth: AuthContext,
    ) -> ActionResult:
        self._require_privacy_open()
        if type(receipt) is not ActionReceipt:
            raise PermissionError("action_result_receipt_mismatch")
        if type(auth) is not AuthContext:
            raise PermissionError("action_result_token_invalid")
        now_text = utc_storage(self._clock.now())
        async with self._uow_factory() as uow:
            row = await uow.run_sync(
                lambda tx: self._recover_for_receipt_in_tx(
                    tx,
                    receipt,
                    auth,
                    now_text=now_text,
                )
            )
            await uow.commit()
        return _action_result_from_row(_require_action_result_row(row))

    async def consume_authenticated_once(
        self,
        token: str,
        auth: AuthContext,
        *,
        receipt: ActionReceipt | None = None,
    ) -> ActionResult:
        self._require_privacy_open()
        if type(auth) is not AuthContext:
            raise PermissionError("action_result_token_invalid")
        token_hash = _token_sha256(token)
        now_text = utc_storage(self._clock.now())
        async with self._uow_factory() as uow:
            row = await uow.run_sync(
                lambda tx: self._consume_in_tx(
                    tx,
                    token_hash=token_hash,
                    auth=auth,
                    receipt=receipt,
                    now_text=now_text,
                )
            )
            await uow.commit()
        return _action_result_from_row(_require_action_result_row(row))

    async def metadata_for_token_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        token: str,
    ) -> ActionResultMetadata:
        """Read routing fields only; callers must establish session authority first."""
        self._require_privacy_open()
        token_hash = _token_sha256(token)
        row = await uow.run_sync(
            lambda tx: self._metadata_in_tx(tx, "token_sha256=?", (token_hash,))
        )
        return self._metadata_from_row(row)

    async def metadata_for_receipt_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        receipt: ActionReceipt,
    ) -> ActionResultMetadata:
        self._require_privacy_open()
        if type(receipt) is not ActionReceipt:
            raise PermissionError("action_result_receipt_mismatch")
        row = await uow.run_sync(
            lambda tx: self._metadata_in_tx(
                tx,
                "proposal_id=? AND receipt_id=?",
                (str(receipt.proposal_id), str(receipt.receipt_id)),
            )
        )
        return self._metadata_from_row(row)

    @staticmethod
    def _metadata_in_tx(
        tx: UnitOfWorkProtocol,
        where: str,
        parameters: tuple[str, ...],
    ) -> Mapping[str, object]:
        row = _row_to_dict(
            tx.exec_driver_sql(
                "SELECT proposal_id,household_id,idempotency_key,subject_id,grant_id,receipt_id,"
                "action_name,resource_scope,resource_id,profile_id,"
                "created_at,last_seen_at,expires_at "
                f"FROM lifecycle_action_results WHERE state='available' AND {where}",
                parameters,
            ).fetchone()
        )
        if row is None:
            raise PermissionError("action_result_token_unknown")
        return row

    @staticmethod
    def _metadata_from_row(row: Mapping[str, object]) -> ActionResultMetadata:
        reason = "action result metadata corrupt"
        return ActionResultMetadata(
            proposal_id=_uuid_field(row["proposal_id"], reason),
            household_id=_uuid_field(row["household_id"], reason),
            idempotency_key=_uuid_field(row["idempotency_key"], reason),
            subject_id=_uuid_field(row["subject_id"], reason),
            grant_id=_uuid_field(row["grant_id"], reason),
            receipt_id=_uuid_field(row["receipt_id"], reason),
            action_name=_text_field(row["action_name"], reason, maximum=128),
            resource_scope=_text_field(row["resource_scope"], reason, maximum=256),
            resource_id=_uuid_field(row["resource_id"], reason),
            profile_id=_uuid_field(row["profile_id"], reason),
            created_at=parse_utc_storage(_text_field(row["created_at"], reason, maximum=27)),
            last_seen_at=parse_utc_storage(_text_field(row["last_seen_at"], reason, maximum=27)),
            expires_at=parse_utc_storage(_text_field(row["expires_at"], reason, maximum=27)),
        )

    async def recover_token_for_receipt_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        receipt: ActionReceipt,
        auth: AuthContext,
    ) -> ActionResult | None:
        """Return None for a terminalized deleted target; the caller must commit."""
        self._require_privacy_open()
        if type(receipt) is not ActionReceipt or type(auth) is not AuthContext:
            raise PermissionError("action_result_receipt_mismatch")
        now_text = utc_storage(self._clock.now())
        row = await uow.run_sync(
            lambda tx: self._recover_for_receipt_in_tx(tx, receipt, auth, now_text=now_text)
        )
        if row == _CANCELLED_ACTION_RESULT_OUTCOME:
            return None
        return _action_result_from_row(_require_action_result_row(row))

    async def consume_authenticated_once_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        token: str,
        auth: AuthContext,
        *,
        receipt: ActionReceipt,
    ) -> ActionResult | None:
        """Reuse the atomic consume/clear transition without opening another UoW."""
        self._require_privacy_open()
        if type(receipt) is not ActionReceipt or type(auth) is not AuthContext:
            raise PermissionError("action_result_receipt_mismatch")
        token_hash = _token_sha256(token)
        now_text = utc_storage(self._clock.now())
        row = await uow.run_sync(
            lambda tx: self._consume_in_tx(
                tx,
                token_hash=token_hash,
                auth=auth,
                receipt=receipt,
                now_text=now_text,
            )
        )
        if row == _CANCELLED_ACTION_RESULT_OUTCOME:
            return None
        return _action_result_from_row(_require_action_result_row(row))

    async def record_recovery_observation_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        metadata: ActionResultMetadata,
        *,
        observed_at: datetime,
    ) -> None:
        """Persist the completed authority observation without renewing the token."""
        self._require_privacy_open()
        if type(metadata) is not ActionResultMetadata or (
            type(observed_at) is not datetime or observed_at.utcoffset() != timedelta(0)
        ):
            raise TypeError("action result recovery observation invalid")
        if not metadata.last_seen_at <= observed_at < metadata.expires_at:
            raise PermissionError("action_result_recovery_observation_invalid")
        observed_text = utc_storage(observed_at)
        changed = await uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE lifecycle_action_results SET last_seen_at=? "
                    "WHERE proposal_id=? AND receipt_id=? AND state='available' "
                    "AND created_at=? AND expires_at=? AND last_seen_at<=?",
                    (
                        observed_text,
                        str(metadata.proposal_id),
                        str(metadata.receipt_id),
                        utc_storage(metadata.created_at),
                        utc_storage(metadata.expires_at),
                        observed_text,
                    ),
                ).rowcount
            )
        )
        if changed != 1:
            raise PermissionError("action_result_recovery_observation_invalid")

    async def cancel_for_logout(self, subject_id: UUID) -> tuple[str, ...]:
        return await self._cancel_subject(subject_id)

    async def cancel_for_privacy_activation(self, subject_id: UUID) -> tuple[str, ...]:
        return await self._cancel_subject(subject_id)

    async def cancel_for_disconnect(self, subject_id: UUID) -> tuple[str, ...]:
        return await self._cancel_subject(subject_id)

    async def cancel_available_for_deleted_profile(self, profile_id: UUID) -> tuple[str, ...]:
        if type(profile_id) is not UUID:
            raise TypeError("action result profile cancellation requires exact UUID")
        now_text = utc_storage(self._clock.now())
        async with self._uow_factory() as uow:
            tokens = await uow.run_sync(
                lambda tx: self._cancel_deleted_profile_in_tx(
                    tx,
                    profile_id=profile_id,
                    now_text=now_text,
                )
            )
            await uow.commit()
        return tokens

    async def require_target_live_for_result(self, result: ActionResult) -> None:
        if type(result) is not ActionResult:
            raise TypeError("action result target liveness requires exact result")
        receipt = result.receipt
        if type(receipt) is not ActionReceipt:
            raise PermissionError("action_result_receipt_required")
        async with self._uow_factory() as uow:
            deleted = await uow.run_sync(
                lambda tx: self._result_target_is_deleted_in_tx(tx, result)
            )
        if deleted:
            raise PermissionError("action_result_cancelled")

    async def cleanup_orphaned_results(self, *, limit: int) -> tuple[str, ...]:
        if type(limit) is not int or limit < 1:
            raise ValueError("action result cleanup limit must be positive")
        now_text = utc_storage(self._clock.now())
        async with self._uow_factory() as uow:
            tokens = await uow.run_sync(
                lambda tx: self._cleanup_expired_in_tx(tx, now_text=now_text, limit=limit)
            )
            await uow.commit()
        return tokens

    @staticmethod
    def _result_target_is_deleted_in_tx(
        tx: UnitOfWorkProtocol,
        result: ActionResult,
    ) -> bool:
        receipt = result.receipt
        if type(receipt) is not ActionReceipt:
            raise PermissionError("action_result_receipt_required")
        target_profile_id = _action_result_target_profile_id_from_result(tx, result)
        if target_profile_id is None:
            return _action_result_has_target_bound_receipt(result)
        return _profile_subject_is_deleted(
            tx,
            household_id=receipt.household_id,
            profile_id=target_profile_id,
        )

    def _prepare_result_for_storage(self, result: ActionResult) -> ActionResult:
        if type(result) is not ActionResult:
            raise TypeError("action result store requires exact action result")
        if result.receipt is None or result.receipt_id is None:
            raise PermissionError("action_result_receipt_required")
        if not _receipt_matches_result(result.receipt, result):
            raise PermissionError("action_result_receipt_mismatch")
        filename = _sanitize_result_filename(result.filename)
        return replace(
            result,
            filename=filename,
            content_disposition=f'attachment; filename="{filename}"',
        )

    def _new_token(self) -> str:
        token = self._token_factory()
        if type(token) is not str:
            raise RuntimeError("action_result_token_factory_invalid")
        try:
            _token_sha256(token)
        except PermissionError as exc:
            raise RuntimeError("action_result_token_factory_invalid") from exc
        return token

    def _require_privacy_open(self) -> None:
        if self._privacy_authority is not None:
            self._privacy_authority.require_open()

    def _publish_once_in_tx(
        self,
        tx: UnitOfWorkProtocol,
        result: ActionResult,
        *,
        token: str,
        now_text: str,
        require_exact_replay: bool,
    ) -> _ActionResultRowOutcome:
        receipt = result.receipt
        receipt_id = result.receipt_id
        if receipt is None or receipt_id is None:
            raise PermissionError("action_result_receipt_required")
        existing = _row_to_dict(
            tx.exec_driver_sql(
                "SELECT * FROM lifecycle_action_results WHERE proposal_id=?",
                (str(result.proposal_id),),
            ).fetchone()
        )
        if existing is not None:
            row = _expire_action_result_row_if_due(tx, existing, now_text=now_text)
            if row["state"] != "available":
                raise PermissionError(f"action_result_{row['state']}")
            if _cancel_if_action_result_target_deleted(
                tx,
                row,
                now_text=now_text,
                terminal_retention_limit=self._terminal_retention_limit,
            ):
                return _CANCELLED_ACTION_RESULT_OUTCOME
            existing_target_profile_id = _action_result_target_profile_id(tx, row)
            if existing_target_profile_id is not None and result.profile_id is None:
                result = replace(result, profile_id=existing_target_profile_id)
            self._require_same_result_key(row, result)
            if require_exact_replay:
                self._require_same_exact_result(row, result)
            tx.exec_driver_sql(
                "UPDATE lifecycle_action_results SET last_seen_at=? WHERE proposal_id=?",
                (now_text, str(result.proposal_id)),
            )
            refreshed = _row_to_dict(
                tx.exec_driver_sql(
                    "SELECT * FROM lifecycle_action_results WHERE proposal_id=?",
                    (str(result.proposal_id),),
                ).fetchone()
            )
            if refreshed is None:
                raise PermissionError("action_result_token_unknown")
            return refreshed
        target_profile_id = _action_result_target_profile_id_from_result(tx, result)
        if target_profile_id is None:
            if _action_result_has_target_bound_receipt(result):
                return _CANCELLED_ACTION_RESULT_OUTCOME
        elif result.profile_id is None:
            result = replace(result, profile_id=target_profile_id)
        if target_profile_id is not None and _profile_subject_is_deleted(
            tx,
            household_id=receipt.household_id,
            profile_id=target_profile_id,
        ):
            return _CANCELLED_ACTION_RESULT_OUTCOME
        tx.exec_driver_sql(
            "INSERT INTO lifecycle_action_results "
            "(proposal_id,household_id,action_name,resource_scope,resource_id,"
            "idempotency_key,subject_id,grant_id,receipt_id,result_id,memory_id,"
            "memory_version,profile_id,media_type,cache_control,filename,"
            "content_disposition,document_json,receipt_json,token,token_sha256,state,"
            "created_at,last_seen_at,expires_at,consumed_at,cancelled_at,expired_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'available',?,?,?,NULL,NULL,NULL)",
            (
                str(result.proposal_id),
                str(receipt.household_id),
                receipt.action_name,
                receipt.resource_scope,
                None if receipt.resource_id is None else str(receipt.resource_id),
                str(result.idempotency_key),
                str(result.subject_id),
                None if result.grant_id is None else str(result.grant_id),
                str(receipt_id),
                str(result.result_id),
                None if result.memory_id is None else str(result.memory_id),
                result.memory_version,
                None if target_profile_id is None else str(target_profile_id),
                result.media_type,
                result.cache_control,
                result.filename,
                result.content_disposition,
                _json_dumps(_stored_action_result_document(result)),
                _json_dumps(receipt.model_dump(mode="json")),
                token,
                _token_sha256(token),
                now_text,
                now_text,
                utc_storage(result.expires_at),
            ),
        )
        inserted = _row_to_dict(
            tx.exec_driver_sql(
                "SELECT * FROM lifecycle_action_results WHERE proposal_id=?",
                (str(result.proposal_id),),
            ).fetchone()
        )
        if inserted is None:
            raise PermissionError("action_result_token_unknown")
        return inserted

    def _recover_for_receipt_in_tx(
        self,
        tx: UnitOfWorkProtocol,
        receipt: ActionReceipt,
        auth: AuthContext,
        *,
        now_text: str,
    ) -> _ActionResultRowOutcome:
        row = _row_to_dict(
            tx.exec_driver_sql(
                "SELECT * FROM lifecycle_action_results WHERE proposal_id=? AND receipt_id=?",
                (str(receipt.proposal_id), str(receipt.receipt_id)),
            ).fetchone()
        )
        if row is None:
            raise PermissionError("action_result_token_unknown")
        active_row = _expire_action_result_row_if_due(tx, row, now_text=now_text)
        if active_row["state"] != "available":
            raise PermissionError(f"action_result_{active_row['state']}")
        if _cancel_if_action_result_target_deleted(
            tx,
            active_row,
            now_text=now_text,
            terminal_retention_limit=self._terminal_retention_limit,
        ):
            return _CANCELLED_ACTION_RESULT_OUTCOME
        self._require_receipt_and_auth(active_row, receipt, auth)
        tx.exec_driver_sql(
            "UPDATE lifecycle_action_results SET last_seen_at=? WHERE proposal_id=?",
            (now_text, str(receipt.proposal_id)),
        )
        refreshed = _row_to_dict(
            tx.exec_driver_sql(
                "SELECT * FROM lifecycle_action_results WHERE proposal_id=?",
                (str(receipt.proposal_id),),
            ).fetchone()
        )
        if refreshed is None:
            raise PermissionError("action_result_token_unknown")
        return refreshed

    def _consume_in_tx(
        self,
        tx: UnitOfWorkProtocol,
        *,
        token_hash: str,
        auth: AuthContext,
        receipt: ActionReceipt | None,
        now_text: str,
    ) -> _ActionResultRowOutcome:
        row = _row_to_dict(
            tx.exec_driver_sql(
                "SELECT * FROM lifecycle_action_results WHERE token_sha256=?",
                (token_hash,),
            ).fetchone()
        )
        if row is None:
            if type(receipt) is ActionReceipt:
                terminal = _row_to_dict(
                    tx.exec_driver_sql(
                        "SELECT * FROM lifecycle_action_results "
                        "WHERE proposal_id=? AND receipt_id=?",
                        (str(receipt.proposal_id), str(receipt.receipt_id)),
                    ).fetchone()
                )
                if terminal is not None and terminal["state"] != "available":
                    raise PermissionError(f"action_result_{terminal['state']}")
            raise PermissionError("action_result_token_unknown")
        active_row = _expire_action_result_row_if_due(tx, row, now_text=now_text)
        if active_row["state"] != "available":
            raise PermissionError(f"action_result_{active_row['state']}")
        if _cancel_if_action_result_target_deleted(
            tx,
            active_row,
            now_text=now_text,
            terminal_retention_limit=self._terminal_retention_limit,
        ):
            return _CANCELLED_ACTION_RESULT_OUTCOME
        if type(receipt) is not ActionReceipt:
            raise PermissionError("action_result_receipt_mismatch")
        self._require_receipt_and_auth(active_row, receipt, auth)
        result = _action_result_from_row(active_row)
        token = _terminalize_action_result_row(
            tx,
            proposal_id=result.proposal_id,
            state="consumed",
            now_text=now_text,
        )
        if token is None:
            raise PermissionError("action_result_consumed")
        _prune_terminal_action_result_rows(
            tx,
            terminal_retention_limit=self._terminal_retention_limit,
        )
        return active_row

    async def _cancel_subject(self, subject_id: UUID) -> tuple[str, ...]:
        if type(subject_id) is not UUID:
            raise TypeError("action result cancellation subject must be exact UUID")
        now_text = utc_storage(self._clock.now())
        async with self._uow_factory() as uow:
            tokens = await uow.run_sync(
                lambda tx: self._cancel_subject_in_tx(
                    tx,
                    subject_id=subject_id,
                    now_text=now_text,
                )
            )
            await uow.commit()
        return tokens

    def _cancel_subject_in_tx(
        self,
        tx: UnitOfWorkProtocol,
        *,
        subject_id: UUID,
        now_text: str,
    ) -> tuple[str, ...]:
        rows = tx.exec_driver_sql(
            "SELECT proposal_id,token FROM lifecycle_action_results "
            "WHERE state='available' AND subject_id=? ORDER BY created_at,proposal_id",
            (str(subject_id),),
        ).fetchall()
        tokens: list[str] = []
        for row in rows:
            proposal_id = _uuid_field(row[0], "action result row corrupt")
            token = _terminalize_action_result_row(
                tx,
                proposal_id=proposal_id,
                state="cancelled",
                now_text=now_text,
            )
            if token is not None:
                tokens.append(token)
        _prune_terminal_action_result_rows(
            tx,
            terminal_retention_limit=self._terminal_retention_limit,
        )
        return tuple(tokens)

    def _cancel_deleted_profile_in_tx(
        self,
        tx: UnitOfWorkProtocol,
        *,
        profile_id: UUID,
        now_text: str,
    ) -> tuple[str, ...]:
        tokens = _terminalize_action_results_bound_to_profile(
            tx,
            profile_id=profile_id,
            now_text=now_text,
        )
        _prune_terminal_action_result_rows(
            tx,
            terminal_retention_limit=self._terminal_retention_limit,
        )
        return tokens

    def _cleanup_expired_in_tx(
        self,
        tx: UnitOfWorkProtocol,
        *,
        now_text: str,
        limit: int,
    ) -> tuple[str, ...]:
        rows = tx.exec_driver_sql(
            "SELECT proposal_id,token FROM lifecycle_action_results "
            "WHERE state='available' AND expires_at<=? ORDER BY expires_at,proposal_id LIMIT ?",
            (now_text, limit),
        ).fetchall()
        tokens: list[str] = []
        for row in rows:
            proposal_id = _uuid_field(row[0], "action result row corrupt")
            token = _terminalize_action_result_row(
                tx,
                proposal_id=proposal_id,
                state="expired",
                now_text=now_text,
            )
            if token is not None:
                tokens.append(token)
        _prune_terminal_action_result_rows(
            tx,
            terminal_retention_limit=self._terminal_retention_limit,
        )
        return tuple(tokens)

    @staticmethod
    def _require_same_result_key(row: Mapping[str, object], result: ActionResult) -> None:
        if (
            _uuid_field(row["proposal_id"], "action result row corrupt") != result.proposal_id
            or _uuid_field(row["idempotency_key"], "action result row corrupt")
            != result.idempotency_key
            or _uuid_field(row["subject_id"], "action result row corrupt") != result.subject_id
        ):
            raise PermissionError("action_result_binding_mismatch")
        stored_grant = _optional_uuid_value(row["grant_id"], "action result row corrupt")
        if stored_grant != result.grant_id:
            raise PermissionError("action_result_grant_mismatch")

    @staticmethod
    def _require_same_exact_result(row: Mapping[str, object], result: ActionResult) -> None:
        SqlOneTimeActionResultStore._require_same_result_key(row, result)
        stored_receipt = _receipt_from_action_result_row(row)
        if result.receipt is None or stored_receipt != result.receipt:
            raise PermissionError("action_result_receipt_mismatch")
        if (
            _uuid_field(row["receipt_id"], "action result row corrupt") != result.receipt_id
            or _uuid_field(row["result_id"], "action result row corrupt") != result.result_id
            or _optional_uuid_value(row["memory_id"], "action result row corrupt")
            != result.memory_id
            or _optional_int_value(row["memory_version"], "action result row corrupt")
            != result.memory_version
            or _optional_uuid_value(row["profile_id"], "action result row corrupt")
            != result.profile_id
        ):
            raise PermissionError("action_result_binding_mismatch")
        if (
            _text_field(row["media_type"], "action result row corrupt", maximum=128)
            != result.media_type
            or _text_field(row["cache_control"], "action result row corrupt", maximum=32)
            != result.cache_control
            or _text_field(row["filename"], "action result row corrupt", maximum=128)
            != result.filename
            or _text_field(row["content_disposition"], "action result row corrupt", maximum=180)
            != result.content_disposition
            or _text_field(row["expires_at"], "action result row corrupt", maximum=27)
            != utc_storage(result.expires_at)
            or _json_dumps(_json_object(row["document_json"], "action result row corrupt"))
            != _json_dumps(_stored_action_result_document(result))
        ):
            raise PermissionError("action_result_binding_mismatch")

    @staticmethod
    def _require_receipt_and_auth(
        row: Mapping[str, object],
        receipt: ActionReceipt,
        auth: AuthContext,
    ) -> None:
        stored_receipt = _receipt_from_action_result_row(row)
        if stored_receipt != receipt:
            raise PermissionError("action_result_receipt_mismatch")
        subject_id = _uuid_field(row["subject_id"], "action result row corrupt")
        if auth.subject_id != subject_id:
            raise PermissionError("action_result_auth_mismatch")
        grant_id = _optional_uuid_value(row["grant_id"], "action result row corrupt")
        if grant_id is not None and auth.grant_id != grant_id:
            raise PermissionError("action_result_grant_mismatch")
        binding = auth.binding
        if (
            binding.proposal_id != stored_receipt.proposal_id
            or binding.idempotency_key != stored_receipt.idempotency_key
            or binding.household_id != stored_receipt.household_id
            or binding.action_name != stored_receipt.action_name
            or binding.resource_id != stored_receipt.resource_id
        ):
            raise PermissionError("action_result_auth_mismatch")

    @staticmethod
    def _is_token_collision(error: SqlAlchemyIntegrityError) -> bool:
        original = getattr(error, "orig", error)
        return "lifecycle_action_results.token_sha256" in str(original)


class SqlActionResultRepository:
    def __init__(
        self,
        uow: AsyncUnitOfWorkProtocol,
        action_results: SqlOneTimeActionResultStore,
    ) -> None:
        if not isinstance(uow, AsyncUnitOfWorkProtocol):
            raise TypeError("action result unit of work is invalid")
        if type(action_results) is not SqlOneTimeActionResultStore:
            raise TypeError("action result store must be exact")
        self._uow = uow
        self._action_results = action_results

    async def publish_once_in_uow(self, result: ActionResult) -> ActionResult | tuple[str]:
        return await self._action_results.publish_once_in_uow(self._uow, result)


def _mark_deletion_job_tombstone_pending(
    tx: UnitOfWorkProtocol,
    *,
    profile_id: UUID,
    idempotency_key: UUID,
    now_text: str,
) -> None:
    updated = tx.exec_driver_sql(
        "UPDATE idempotency_receipts SET state=?,last_seen_at=? "
        "WHERE operation=? AND scope=? AND idempotency_key=? "
        "AND state IN ('open','backup_reconciliation_pending')",
        (
            "backup_reconciliation_pending",
            now_text,
            _PROFILE_DELETION_OPERATION,
            _deletion_job_scope(profile_id),
            str(idempotency_key),
        ),
    )
    if updated.rowcount != 1:
        raise PermissionError("profile_deletion_job_state_invalid")


def _close_profile_deletion_inventories(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    profile_id: UUID,
    actor_id: UUID,
    proposal_id: UUID,
    idempotency_key: UUID,
    now_text: str,
    closures: ApprovalClosureHistoryPort,
) -> None:
    closed_at = parse_utc_storage(now_text)
    action_rows = (
        tx.exec_driver_sql(
            "SELECT id,1 FROM action_proposals "
            "WHERE household_id=? AND subject_id=? AND status='pending' AND id<>?",
            (str(household_id), str(profile_id), str(proposal_id)),
        ).fetchall()
        if _table_exists(tx, "action_proposals")
        else ()
    )
    memory_rows = (
        tx.exec_driver_sql(
            "SELECT proposal_id,proposal_version FROM memory_proposals "
            "WHERE household_id=? AND subject_id=? AND status='pending'",
            (str(household_id), str(profile_id)),
        ).fetchall()
        if _table_exists(tx, "memory_proposals")
        else ()
    )

    def preserve_closures(
        namespace: Literal["action", "memory"],
        rows: Sequence[Sequence[object]],
    ) -> None:
        for raw_id, raw_version in rows:
            if type(raw_id) is not str or type(raw_version) is not int or raw_version != 1:
                raise ValueError("invalid closure source identity")
            request_id = UUID(raw_id)
            if str(request_id) != raw_id:
                raise ValueError("invalid closure source identity")
            closures.preserve_first_closure_in_tx(
                tx,
                namespace=namespace,
                request_id=request_id,
                request_version=raw_version,
                household_id=household_id,
                cause="profile_deleted",
                actor_subject_id=actor_id,
                closed_at=closed_at,
            )

    tx.exec_driver_sql(
        "UPDATE sessions SET speaker_subject_id=NULL,last_activity_at=? "
        "WHERE speaker_subject_id=? AND closed_at IS NULL",
        (now_text, str(profile_id)),
    )
    if _table_exists(tx, "current_owner_authority"):
        tx.exec_driver_sql(
            "DELETE FROM current_owner_authority WHERE household_id=? AND subject_id=?",
            (str(household_id), str(profile_id)),
        )
    if _table_exists(tx, "consent_receipts"):
        tx.exec_driver_sql(
            "UPDATE consent_receipts SET expires_at=CASE "
            "WHEN expires_at IS NULL OR expires_at>? THEN ? ELSE expires_at END "
            "WHERE household_id=? AND subject_id=?",
            (now_text, now_text, str(household_id), str(profile_id)),
        )
    if _table_exists(tx, "enrollment_sessions"):
        tx.exec_driver_sql(
            "UPDATE enrollment_sessions SET state='cancelled',closed_at=? "
            "WHERE subject_id=? AND closed_at IS NULL "
            "AND state IN ('requested','capturing','calibrating')",
            (now_text, str(profile_id)),
        )
    if _table_exists(tx, "biometric_templates"):
        tx.exec_driver_sql(
            "UPDATE biometric_templates SET revoked_at=?,"
            "expires_at=CASE WHEN expires_at IS NULL OR expires_at>? THEN ? ELSE expires_at END "
            "WHERE subject_id=? AND revoked_at IS NULL",
            (now_text, now_text, now_text, str(profile_id)),
        )
    if _table_exists(tx, "runtime_settings"):
        tx.exec_driver_sql(
            "DELETE FROM runtime_settings WHERE key GLOB 'route.authorization.*' "
            "AND json_type(value_json,'$.route.subject_id')='text' "
            "AND json_extract(value_json,'$.route.subject_id')=?",
            (str(profile_id),),
        )
    if _table_exists(tx, "auth_credentials"):
        tx.exec_driver_sql(
            "UPDATE auth_credentials SET active=0,revoked_at=? "
            "WHERE household_id=? AND subject_id=? AND revoked_at IS NULL",
            (now_text, str(household_id), str(profile_id)),
        )
    if _table_exists(tx, "authentication_challenges"):
        tx.exec_driver_sql(
            "UPDATE authentication_challenges SET state='expired',verified_at=? "
            "WHERE household_id=? AND subject_id=? AND state='open'",
            (now_text, str(household_id), str(profile_id)),
        )
    if _table_exists(tx, "authentication_grants"):
        tx.exec_driver_sql(
            "UPDATE authentication_grants SET consumed_at=? "
            "WHERE household_id=? AND subject_id=? AND consumed_at IS NULL",
            (now_text, str(household_id), str(profile_id)),
        )
    if _table_exists(tx, "admin_sessions"):
        tx.exec_driver_sql(
            "UPDATE admin_sessions SET revoked_at=? "
            "WHERE household_id=? AND subject_id=? AND revoked_at IS NULL",
            (now_text, str(household_id), str(profile_id)),
        )
    if _table_exists(tx, "action_proposals"):
        tx.exec_driver_sql(
            "UPDATE action_proposals SET status='expired' "
            "WHERE household_id=? AND subject_id=? AND status='pending' AND id<>?",
            (str(household_id), str(profile_id), str(proposal_id)),
        )
        preserve_closures("action", action_rows)
    _terminalize_action_results_bound_to_profile(
        tx,
        household_id=household_id,
        profile_id=profile_id,
        now_text=now_text,
    )
    if _table_exists(tx, "memory_records"):
        tx.exec_driver_sql(
            "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
            "deleted_proposal_id=?,updated_at=? "
            "WHERE household_id=? AND subject_id=? AND deleted_at IS NULL",
            (
                now_text,
                str(actor_id),
                str(proposal_id),
                now_text,
                str(household_id),
                str(profile_id),
            ),
        )
    if _table_exists(tx, "memory_proposals"):
        tx.exec_driver_sql(
            "UPDATE memory_proposals SET status='expired',decided_at=?,"
            "decided_by_subject_id=?,decision_grant_id=NULL "
            "WHERE household_id=? AND subject_id=? AND status='pending'",
            (now_text, str(actor_id), str(household_id), str(profile_id)),
        )
        preserve_closures("memory", memory_rows)
    if _table_exists(tx, "timers"):
        tx.exec_driver_sql(
            "UPDATE timers SET state='cancelled',version=version+1,claim_id=NULL,"
            "claimed_at=NULL,announcement_receipt_id=NULL,terminal_at=?,"
            "cancel_idempotency_key=? "
            "WHERE household_id=? AND subject_id=? AND state IN ('scheduled','announcing')",
            (
                now_text,
                str(_timer_cancel_idempotency_key(profile_id, idempotency_key)),
                str(household_id),
                str(profile_id),
            ),
        )


def _open_action_claim_ids_for_profile(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    profile_id: UUID,
    preserved_proposal_id: UUID,
    preserved_grant_id: UUID | None,
) -> tuple[UUID, ...]:
    if not _table_exists(tx, "action_execution_claims") or not _table_exists(
        tx,
        "action_proposals",
    ):
        return ()
    rows = tx.exec_driver_sql(
        "SELECT claims.id FROM action_execution_claims AS claims "
        "JOIN action_proposals AS proposals ON proposals.id=claims.proposal_id "
        "WHERE proposals.household_id=? AND proposals.subject_id=? "
        "AND claims.state IN ('pending','sent','ambiguous') "
        "AND NOT (claims.proposal_id=? AND claims.grant_id=?) "
        "ORDER BY claims.created_at,claims.id",
        (
            str(household_id),
            str(profile_id),
            str(preserved_proposal_id),
            "" if preserved_grant_id is None else str(preserved_grant_id),
        ),
    ).fetchall()
    return tuple(
        _uuid_field(
            cast(_RowMappingSource, row)._mapping["id"],
            "action execution claim id corrupt",
        )
        for row in rows
    )


def _job_from_parts(
    *,
    profile_id: UUID,
    idempotency_key: UUID,
    state: DeletionJobState,
    household_id: UUID | None = None,
) -> ProfileDeletionJob:
    job_id = _profile_deletion_job_id(profile_id, idempotency_key)
    tombstone_receipt_id = (
        _profile_deletion_tombstone_id(profile_id, idempotency_key)
        if state in {"backup_reconciliation_pending", "complete"}
        else None
    )
    post_deletion_backup_id = (
        _post_deletion_backup_id(job_id, profile_id) if state == "complete" else None
    )
    return ProfileDeletionJob(
        job_id=job_id,
        profile_id=profile_id,
        idempotency_key=idempotency_key,
        state=state,
        tombstone_receipt_id=tombstone_receipt_id,
        post_deletion_backup_id=post_deletion_backup_id,
        household_id=household_id,
    )


def _job_snapshot_from_parts(
    *,
    profile_id: UUID,
    idempotency_key: UUID,
    state: DeletionJobState,
) -> _DeletionJobSnapshot:
    return (_deletion_job_scope(profile_id), str(idempotency_key), state)


def _job_snapshot_from_row(row: Mapping[str, object]) -> _DeletionJobSnapshot:
    scope = row["scope"]
    idempotency_key = row["idempotency_key"]
    if type(scope) is not str or type(idempotency_key) is not str:
        raise ValueError("profile deletion job row corrupt")
    return (scope, idempotency_key, _state_field(row["state"]))


def _job_from_snapshot(snapshot: _DeletionJobSnapshot) -> ProfileDeletionJob:
    scope, idempotency_key, state = snapshot
    return _job_from_parts(
        profile_id=_profile_from_deletion_scope(scope),
        idempotency_key=_uuid_field(idempotency_key, "profile deletion idempotency corrupt"),
        state=state,
    )


def _job_from_row(row: Mapping[str, object]) -> ProfileDeletionJob:
    return _job_from_snapshot(_job_snapshot_from_row(row))


def _find_deletion_job_snapshot_by_id(
    tx: UnitOfWorkProtocol,
    job_id: UUID,
) -> _DeletionJobSnapshot:
    rows = tx.exec_driver_sql(
        "SELECT scope,idempotency_key,state FROM idempotency_receipts "
        "WHERE operation=? ORDER BY first_seen_at,id",
        (_PROFILE_DELETION_OPERATION,),
    ).fetchall()
    for row in rows:
        snapshot = _job_snapshot_from_row(cast(_RowMappingSource, row)._mapping)
        if _job_from_snapshot(snapshot).job_id == job_id:
            return snapshot
    raise PermissionError("profile_deletion_job_not_found")


class SqlProfileExportSource:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        profile_crypto: ProfileCrypto,
        *,
        memory_queries: LocalMemoryQueryService | None,
        clock: ClockPort | None,
    ) -> None:
        if type(profile_crypto) is not ProfileCrypto:
            raise TypeError("profile export source requires exact profile crypto")
        if type(memory_queries) is not LocalMemoryQueryService:
            raise TypeError("profile export source requires canonical memory query service")
        if not callable(getattr(clock, "now", None)):
            raise TypeError("profile export source requires clock")
        self._uow_factory = uow_factory
        self._profile_crypto = profile_crypto
        self._memory_queries = memory_queries
        self._clock = cast(ClockPort, clock)

    async def export_profile(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> Mapping[str, object]:
        if type(profile_id) is not UUID or type(expected_version) is not int:
            raise TypeError("profile export requires exact identity values")
        if (
            expected_version < 1
            or type(auth) is not AuthContext
            or type(auth.subject_id) is not UUID
        ):
            raise PermissionError("profile_export_not_authorized")
        actor_id = auth.subject_id

        exported_at = self._clock.now()
        exported_at_text = utc_storage(exported_at)

        def count_rows(
            tx: UnitOfWorkProtocol,
            table: str,
            sql: str,
            params: tuple[object, ...] | None = None,
        ) -> int:
            if not _table_exists(tx, table):
                return 0
            return int(
                tx.exec_driver_sql(
                    sql,
                    (str(profile_id),) if params is None else params,
                ).scalar_one()
            )

        def export_in_tx(tx: UnitOfWorkProtocol) -> Mapping[str, object]:
            row = _row_to_dict(
                tx.exec_driver_sql(
                    "SELECT id,household_id,guardian_id,guardian_generation,profile_class,"
                    "active,authority_generation,version,next_reenrollment_reminder_at,"
                    "created_at,updated_at,revoked_at FROM subjects WHERE id=?",
                    (str(profile_id),),
                ).fetchone()
            )
            if row is None:
                raise PermissionError("profile_export_not_authorized")
            household_id = _uuid_field(row["household_id"], "profile row corrupt")
            if (
                household_id != auth.binding.household_id
                or _int_field(row["version"], "profile row corrupt") != expected_version
                or _int_field(row["active"], "profile row corrupt") != 1
                or row["revoked_at"] is not None
            ):
                raise PermissionError("profile_export_not_authorized")
            owner_generation = _require_profile_export_current_owner_authority(
                tx,
                household_id=household_id,
                actor_id=actor_id,
            )
            encrypted_row = _row_to_dict(
                tx.exec_driver_sql(
                    "SELECT encrypted_display_label,encrypted_persona_traits "
                    "FROM subjects WHERE id=? AND household_id=?",
                    (str(profile_id), str(household_id)),
                ).fetchone()
            )
            if encrypted_row is None:
                raise PermissionError("profile_export_not_authorized")
            active_consent_count = int(
                tx.exec_driver_sql(
                    "SELECT COUNT(*) FROM consent_receipts AS current "
                    "WHERE current.household_id=? AND current.subject_id=? "
                    "AND current.granted=1 AND current.created_at<=? "
                    "AND (current.expires_at IS NULL OR current.expires_at>?) "
                    "AND NOT EXISTS (SELECT 1 FROM consent_receipts AS newer "
                    "WHERE newer.household_id=current.household_id "
                    "AND newer.subject_id=current.subject_id "
                    "AND newer.purpose=current.purpose "
                    "AND newer.created_at>current.created_at)",
                    (
                        str(household_id),
                        str(profile_id),
                        exported_at_text,
                        exported_at_text,
                    ),
                ).scalar_one()
            )
            consent_receipts: tuple[Mapping[str, object], ...] = ()
            if _table_exists(tx, "consent_receipts"):
                rows = tx.exec_driver_sql(
                    "SELECT id,actor_id,guardian_id,guardian_generation,purpose,granted,"
                    "policy_version,disclosure_version,created_at,expires_at "
                    "FROM consent_receipts "
                    "WHERE household_id=? AND subject_id=? "
                    "ORDER BY created_at DESC,id DESC LIMIT 33",
                    (str(household_id), str(profile_id)),
                ).fetchall()
                if len(rows) > 32:
                    raise PermissionError("profile_export_source_overflow")
                consent_receipts = tuple(
                    _profile_export_consent_receipt(cast(_RowMappingSource, item)._mapping)
                    for item in rows
                )
            active_session_count = count_rows(
                tx,
                "sessions",
                "SELECT COUNT(*) FROM sessions "
                "WHERE speaker_subject_id=? AND state='active' AND closed_at IS NULL",
            )
            credential_count = count_rows(
                tx,
                "auth_credentials",
                "SELECT COUNT(*) FROM auth_credentials "
                "WHERE household_id=? AND subject_id=? AND active=1",
                (str(household_id), str(profile_id)),
            )
            credential_count += count_rows(
                tx,
                "webauthn_credentials",
                "SELECT COUNT(*) FROM webauthn_credentials "
                "WHERE household_id=? AND subject_id=? AND revoked_at IS NULL",
                (str(household_id), str(profile_id)),
            )
            challenge_count = count_rows(
                tx,
                "authentication_challenges",
                "SELECT COUNT(*) FROM authentication_challenges "
                "WHERE household_id=? AND subject_id=? AND state='open' AND expires_at>?",
                (str(household_id), str(profile_id), exported_at_text),
            )
            challenge_count += count_rows(
                tx,
                "webauthn_challenges",
                "SELECT COUNT(*) FROM webauthn_challenges "
                "WHERE household_id=? AND subject_id=? AND consumed_at IS NULL AND expires_at>?",
                (str(household_id), str(profile_id), exported_at_text),
            )
            enrollment_session_count = count_rows(
                tx,
                "enrollment_sessions",
                "SELECT COUNT(*) FROM enrollment_sessions "
                "WHERE subject_id=? "
                "AND state IN ('requested','capturing','calibrating','approved')",
            )
            biometric_template_count = count_rows(
                tx,
                "biometric_templates",
                "SELECT COUNT(*) FROM biometric_templates "
                "WHERE subject_id=? AND revoked_at IS NULL "
                "AND (expires_at IS NULL OR expires_at>?)",
                (str(profile_id), exported_at_text),
            )
            timer_count = count_rows(
                tx,
                "timers",
                "SELECT COUNT(*) FROM timers WHERE subject_id=? "
                "AND state IN ('scheduled','announcing')",
            )
            provider_summary_available = _table_exists(tx, "runtime_settings")
            provider_route_count = count_rows(
                tx,
                "runtime_settings",
                "SELECT COUNT(*) FROM runtime_settings WHERE "
                "(key GLOB 'route.authorization.*' AND "
                "CASE WHEN json_valid(value_json) "
                "THEN json_extract(value_json,'$.route.subject_id') END=?) OR "
                "(key GLOB 'search.route.authorization.*' AND "
                "CASE WHEN json_valid(value_json) "
                "THEN json_extract(value_json,'$.subject_id') END=?)",
                (str(profile_id), str(profile_id)),
            )
            backup_summary_available = _table_exists(tx, "managed_backup_profile_index")
            backup_count = count_rows(
                tx,
                "managed_backup_profile_index",
                "SELECT COUNT(*) FROM managed_backup_profile_index WHERE profile_id=?",
            )
            lifecycle_summary_available = _table_exists(tx, "lifecycle_action_results")
            lifecycle_count = count_rows(
                tx,
                "lifecycle_action_results",
                "SELECT COUNT(*) FROM lifecycle_action_results "
                "WHERE household_id=? AND "
                "(profile_id=? OR (profile_id IS NULL AND subject_id=?))",
                (str(household_id), str(profile_id), str(profile_id)),
            )
            enrollment_sessions: tuple[Mapping[str, object], ...] = ()
            if _table_exists(tx, "enrollment_sessions"):
                rows = tx.exec_driver_sql(
                    "SELECT id,modality,state,reenrollment_days,created_at,expires_at,closed_at "
                    "FROM enrollment_sessions WHERE subject_id=? "
                    "ORDER BY created_at DESC,id DESC LIMIT 17",
                    (str(profile_id),),
                ).fetchall()
                if len(rows) > 16:
                    raise PermissionError("profile_export_source_overflow")
                enrollment_sessions = _profile_export_unique_rows(
                    tuple(
                        _profile_export_enrollment_session(cast(_RowMappingSource, item)._mapping)
                        for item in rows
                    ),
                    identity_field="enrollment_id",
                    duplicate_reason="profile_export_duplicate_enrollment_session",
                )
            biometric_templates: tuple[Mapping[str, object], ...] = ()
            if _table_exists(tx, "biometric_templates"):
                rows = tx.exec_driver_sql(
                    "SELECT id,modality,model_version,created_at,expires_at,revoked_at "
                    "FROM biometric_templates WHERE subject_id=? "
                    "ORDER BY created_at DESC,id DESC LIMIT 17",
                    (str(profile_id),),
                ).fetchall()
                if len(rows) > 16:
                    raise PermissionError("profile_export_source_overflow")
                biometric_templates = _profile_export_unique_rows(
                    tuple(
                        _profile_export_biometric_template(
                            cast(_RowMappingSource, item)._mapping,
                            exported_at_text=exported_at_text,
                        )
                        for item in rows
                    ),
                    identity_field="template_id",
                    duplicate_reason="profile_export_duplicate_biometric_template",
                )
            credentials: tuple[Mapping[str, object], ...] = ()
            if _table_exists(tx, "auth_credentials"):
                rows = tx.exec_driver_sql(
                    "SELECT id,factor,capability,active,authority_generation,version,"
                    "created_at,revoked_at,failed_attempts,throttle_until,last_failed_at "
                    "FROM auth_credentials WHERE household_id=? AND subject_id=? "
                    "ORDER BY created_at DESC,id DESC LIMIT 33",
                    (str(household_id), str(profile_id)),
                ).fetchall()
                if len(rows) > 32:
                    raise PermissionError("profile_export_source_overflow")
                credentials = _profile_export_unique_rows(
                    tuple(
                        _profile_export_credential(cast(_RowMappingSource, item)._mapping)
                        for item in rows
                    ),
                    identity_field="credential_id",
                    duplicate_reason="profile_export_duplicate_credential",
                )
            authentication_challenges: tuple[Mapping[str, object], ...] = ()
            if _table_exists(tx, "authentication_challenges"):
                rows = tx.exec_driver_sql(
                    "SELECT id,credential_id,requested_assurance,factor,state,issued_at,"
                    "expires_at,verified_at FROM authentication_challenges "
                    "WHERE household_id=? AND subject_id=? "
                    "ORDER BY issued_at DESC,id DESC LIMIT 33",
                    (str(household_id), str(profile_id)),
                ).fetchall()
                if len(rows) > 32:
                    raise PermissionError("profile_export_source_overflow")
                authentication_challenges = _profile_export_unique_rows(
                    tuple(
                        _profile_export_auth_challenge(cast(_RowMappingSource, item)._mapping)
                        for item in rows
                    ),
                    identity_field="challenge_id",
                    duplicate_reason="profile_export_duplicate_authentication_challenge",
                )
            admin_sessions: tuple[Mapping[str, object], ...] = ()
            if _table_exists(tx, "admin_sessions"):
                rows = tx.exec_driver_sql(
                    "SELECT id,owner_generation,profile_version,session_version,access_mode,"
                    "authenticated_at,idle_expires_at,absolute_expires_at,revoked_at "
                    "FROM admin_sessions WHERE household_id=? AND subject_id=? "
                    "ORDER BY authenticated_at DESC,id DESC LIMIT 33",
                    (str(household_id), str(profile_id)),
                ).fetchall()
                if len(rows) > 32:
                    raise PermissionError("profile_export_source_overflow")
                admin_sessions = _profile_export_unique_rows(
                    tuple(
                        _profile_export_admin_session(cast(_RowMappingSource, item)._mapping)
                        for item in rows
                    ),
                    identity_field="admin_session_id",
                    duplicate_reason="profile_export_duplicate_admin_session",
                )
            timers: tuple[Mapping[str, object], ...] = ()
            if _table_exists(tx, "timers"):
                rows = tx.exec_driver_sql(
                    "SELECT timer_id,duration_seconds,created_at,due_at,state,version,"
                    "terminal_at FROM timers WHERE household_id=? AND subject_id=? "
                    "ORDER BY created_at DESC,timer_id DESC LIMIT 33",
                    (str(household_id), str(profile_id)),
                ).fetchall()
                if len(rows) > 32:
                    raise PermissionError("profile_export_source_overflow")
                timers = _profile_export_unique_rows(
                    tuple(
                        _profile_export_timer(cast(_RowMappingSource, item)._mapping)
                        for item in rows
                    ),
                    identity_field="timer_id",
                    duplicate_reason="profile_export_duplicate_timer",
                )
            memory_proposals: tuple[Mapping[str, object], ...] = ()
            if _table_exists(tx, "memory_proposals"):
                rows = tx.exec_driver_sql(
                    "SELECT proposal_id,status,operation,target_memory_id,created_at,expires_at "
                    "FROM memory_proposals WHERE household_id=? AND subject_id=? "
                    "ORDER BY created_at DESC,proposal_id DESC LIMIT 65",
                    (str(household_id), str(profile_id)),
                ).fetchall()
                if len(rows) > 64:
                    raise PermissionError("profile_export_source_overflow")
                memory_proposals = _profile_export_unique_rows(
                    tuple(
                        _profile_export_memory_proposal(cast(_RowMappingSource, item)._mapping)
                        for item in rows
                    ),
                    identity_field="proposal_id",
                    duplicate_reason="profile_export_duplicate_memory_proposal",
                )
            memory_metadata: tuple[Mapping[str, object], ...] = ()
            if _table_exists(tx, "memory_records"):
                rows = tx.exec_driver_sql(
                    "SELECT memory_id,version,kind,audience,sensitivity,valid_until "
                    "FROM memory_records "
                    "WHERE household_id=? AND subject_id=? AND deleted_at IS NULL "
                    "AND (valid_until IS NULL OR valid_until>?) "
                    "ORDER BY updated_at DESC,memory_id DESC LIMIT 65",
                    (str(household_id), str(profile_id), exported_at_text),
                ).fetchall()
                if len(rows) > 64:
                    raise PermissionError("profile_export_source_overflow")
                memory_metadata = tuple(
                    dict(cast(_RowMappingSource, item)._mapping) for item in rows
                )
            return {
                "active_consent_count": active_consent_count,
                "active_session_count": active_session_count,
                "admin_sessions": admin_sessions,
                "authentication_challenges": authentication_challenges,
                "authority_generation": _int_field(
                    row["authority_generation"], "profile row corrupt"
                ),
                "biometric_templates": biometric_templates,
                "biometric_template_count": biometric_template_count,
                "challenge_count": challenge_count,
                "consent_receipts": consent_receipts,
                "credentials": credentials,
                "credential_count": credential_count,
                "created_at": row["created_at"],
                "encrypted_display_label": encrypted_row["encrypted_display_label"],
                "encrypted_persona_traits": encrypted_row["encrypted_persona_traits"],
                "enrollment_sessions": enrollment_sessions,
                "enrollment_session_count": enrollment_session_count,
                "guardian_generation": _int_field(
                    row["guardian_generation"], "profile row corrupt"
                ),
                "guardian_id": _optional_uuid_text(row["guardian_id"]),
                "household_id": household_id,
                "backup_count": backup_count,
                "backup_summary_available": backup_summary_available,
                "lifecycle_count": lifecycle_count,
                "lifecycle_summary_available": lifecycle_summary_available,
                "memory_metadata": memory_metadata,
                "memory_proposals": memory_proposals,
                "next_reenrollment_reminder_at": row["next_reenrollment_reminder_at"],
                "owner_generation": owner_generation,
                "profile_class": str(row["profile_class"]),
                "provider_route_count": provider_route_count,
                "provider_summary_available": provider_summary_available,
                "timers": timers,
                "timer_count": timer_count,
                "updated_at": row["updated_at"],
            }

        def revalidate_in_tx(tx: UnitOfWorkProtocol) -> None:
            row = _row_to_dict(
                tx.exec_driver_sql(
                    "SELECT household_id,active,authority_generation,version,revoked_at "
                    "FROM subjects WHERE id=?",
                    (str(profile_id),),
                ).fetchone()
            )
            if row is None:
                raise PermissionError("profile_export_not_authorized")
            if (
                _uuid_field(row["household_id"], "profile row corrupt") != auth.binding.household_id
                or _int_field(row["version"], "profile row corrupt") != expected_version
                or _int_field(row["active"], "profile row corrupt") != 1
                or _int_field(row["authority_generation"], "profile row corrupt")
                != snapshot["authority_generation"]
                or row["revoked_at"] is not None
            ):
                raise PermissionError("profile_export_not_authorized")
            current_owner_generation = _require_profile_export_current_owner_authority(
                tx,
                household_id=auth.binding.household_id,
                actor_id=actor_id,
            )
            if current_owner_generation != snapshot["owner_generation"]:
                raise PermissionError("profile_export_not_authorized")

        async with self._uow_factory() as uow:
            snapshot = await uow.run_sync(export_in_tx)
            await uow.rollback()

        household_id = cast(UUID, snapshot["household_id"])

        async def revalidate_current_profile_export_authority() -> None:
            async with self._uow_factory() as uow:
                await uow.run_sync(revalidate_in_tx)
                await uow.rollback()

        await revalidate_current_profile_export_authority()

        display_label = self._profile_crypto.open_display_label(
            household_id,
            profile_id,
            expected_version,
            cast(bytes, snapshot["encrypted_display_label"]),
        )
        persona_traits = None
        encrypted_persona_traits = snapshot["encrypted_persona_traits"]
        if encrypted_persona_traits is not None:
            persona_traits = self._profile_crypto.open_traits(
                household_id,
                profile_id,
                expected_version,
                cast(bytes, encrypted_persona_traits),
            ).model_dump(mode="json")
        memory_records: tuple[Mapping[str, object], ...] = ()
        redacted_record_count = 0
        projected = await self._memory_queries.profile_export_projection(
            household_id=household_id,
            subject_id=profile_id,
            actor_subject_id=actor_id,
            limit=64,
        )
        authorized_by_snapshot = {}
        for record, metadata in projected:
            key = _profile_export_memory_record_key(record)
            if key in authorized_by_snapshot:
                raise PermissionError("profile_export_memory_projection_corrupt")
            authorized_by_snapshot[key] = (record, metadata)
        selected = []
        for row in cast(tuple[Mapping[str, object], ...], snapshot["memory_metadata"]):
            candidate = authorized_by_snapshot.get(_profile_export_memory_snapshot_key(row))
            if candidate is None:
                redacted_record_count += 1
            else:
                selected.append(candidate)
        # One fresh final batch checks the original profile authority and every
        # exact metadata fingerprint; no body is an authorization input.
        async with self._uow_factory() as uow:
            final_keys = await self._memory_queries.revalidate_profile_export_records_in_uow(
                cast(IdentityUnitOfWork, uow),
                tuple(metadata for _, metadata in selected),
                MemoryReadContext(household_id=household_id, actor_subject_id=actor_id),
                revalidate_profile=revalidate_in_tx,
                now=self._clock.now(),
            )
            final_visible_records = tuple(
                record for record, _ in selected if (record.memory_id, record.version) in final_keys
            )
            redacted_record_count += len(selected) - len(final_visible_records)
            memory_records = tuple(
                _profile_export_memory_record(record) for record in final_visible_records
            )
            await uow.rollback()

        return {
            "schema_version": "tuntun.profile-export.v1",
            "exported_at": exported_at_text,
            "profile": {
                "account_state": {
                    "active": True,
                    "active_session_count": snapshot["active_session_count"],
                    "admin_sessions": snapshot["admin_sessions"],
                    "audit_summary": _profile_export_summary(available=False, count=0),
                    "authentication_challenges": snapshot["authentication_challenges"],
                    "authority_generation": snapshot["authority_generation"],
                    "backup_summary": _profile_export_summary(
                        available=cast(bool, snapshot["backup_summary_available"]),
                        count=cast(int, snapshot["backup_count"]),
                    ),
                    "biometric_templates": snapshot["biometric_templates"],
                    "biometric_template_count": snapshot["biometric_template_count"],
                    "challenge_count": snapshot["challenge_count"],
                    "credentials": snapshot["credentials"],
                    "credential_count": snapshot["credential_count"],
                    "enrollment_sessions": snapshot["enrollment_sessions"],
                    "enrollment_session_count": snapshot["enrollment_session_count"],
                    "export_warnings": (
                        {
                            "code": "owner_export_copy_not_revocable",
                            "text": "Owner-exported profile copies cannot be remotely revoked.",
                        },
                    ),
                    "guardian_generation": snapshot["guardian_generation"],
                    "lifecycle_summary": _profile_export_summary(
                        available=cast(bool, snapshot["lifecycle_summary_available"]),
                        count=cast(int, snapshot["lifecycle_count"]),
                    ),
                    "next_reenrollment_reminder_at": snapshot["next_reenrollment_reminder_at"],
                    "provider_summary": _profile_export_summary(
                        available=cast(bool, snapshot["provider_summary_available"]),
                        count=cast(int, snapshot["provider_route_count"]),
                    ),
                    "timers": snapshot["timers"],
                    "timer_count": snapshot["timer_count"],
                },
                "created_at": snapshot["created_at"],
                "display_label": display_label,
                "guardian_id": snapshot["guardian_id"],
                "household_id": str(household_id),
                "profile_class": snapshot["profile_class"],
                "profile_id": str(profile_id),
                "profile_version": expected_version,
                "updated_at": snapshot["updated_at"],
            },
            "persona": {"traits": persona_traits},
            "consents": {
                "active_receipt_count": snapshot["active_consent_count"],
                "receipts": snapshot["consent_receipts"],
            },
            "memories": {
                "embedding_summary": _profile_export_summary(available=False, count=0),
                "records": memory_records,
                "proposals": snapshot["memory_proposals"],
                "redacted_record_count": redacted_record_count,
                "revision_summary": _profile_export_summary(available=False, count=0),
            },
        }


class SqlMemoryExportProjector:
    def __init__(self, memory_queries: LocalMemoryQueryService) -> None:
        if type(memory_queries) is not LocalMemoryQueryService:
            raise TypeError("memory export requires canonical query service")
        self._memory_queries = memory_queries

    async def project_exact(
        self,
        command: MemoryExportCommand,
        auth: AuthContext,
    ) -> MemoryRecord:
        if type(command) is not MemoryExportCommand or type(auth) is not AuthContext:
            raise TypeError("memory export requires exact command and auth")
        binding = auth.binding
        if (
            command.binding != binding
            or auth.subject_id is None
            or binding.subject_id != auth.subject_id
            or binding.action_name != "memory.export"
            or binding.household_id != command.household_id
            or binding.resource_id != command.memory_id
            or binding.resource_type != "memory"
            or binding.proposal_id != command.proposal_id
            or binding.idempotency_key != command.idempotency_key
        ):
            raise PermissionError("memory_export_scope_mismatch")
        return await self._memory_queries.project_exact(
            household_id=command.household_id,
            subject_id=command.subject_id,
            memory_id=command.memory_id,
            expected_version=command.expected_version,
            context=MemoryReadContext(
                household_id=command.household_id,
                actor_subject_id=auth.subject_id,
            ),
        )


class SqlProfileSessionRevocations:
    def __init__(self, uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort) -> None:
        self._uow_factory = uow_factory
        self._clock = clock

    async def revoke_subject(self, profile_id: UUID) -> None:
        if type(profile_id) is not UUID:
            raise TypeError("profile session revocation requires exact profile id")

        def revoke_in_tx(tx: UnitOfWorkProtocol) -> None:
            tx.exec_driver_sql(
                "UPDATE sessions SET speaker_subject_id=NULL,last_activity_at=? "
                "WHERE speaker_subject_id=? AND closed_at IS NULL",
                (utc_storage(self._clock.now()), str(profile_id)),
            )

        async with self._uow_factory() as uow:
            await uow.run_sync(revoke_in_tx)
            await uow.commit()


class SqlProfileDeletionSourceIntegrity:
    def __init__(self, uow_factory: AsyncUnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def require_profile_search_cleanup_complete(self, profile_id: UUID) -> None:
        async with self._uow_factory() as uow:
            try:
                await uow.run_sync(
                    lambda tx: require_profile_search_cleanup_complete_in_transaction(
                        tx, profile_id=profile_id
                    )
                )
            finally:
                await uow.rollback()


class SqlProfileDataDestroyer:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        clock: ClockPort,
        *,
        closures: ApprovalClosureHistoryPort,
        budget_guard: BudgetGuard,
        subject_revocations: SubjectAuthorityRevocationCascade | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._clock = clock
        self._closures = closures
        if (
            type(budget_guard) is not BudgetGuard
            or budget_guard._uow_factory is not uow_factory
            or budget_guard._clock is not clock
        ):
            raise TypeError("profile deletion budget guard factory/clock mismatch")
        self._budget_guard = budget_guard
        self._subject_revocations = subject_revocations

    async def destroy_profile_data(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> UUID:
        if type(profile_id) is not UUID or type(expected_version) is not int:
            raise TypeError("profile data destruction requires exact profile identity")
        if expected_version < 1 or type(auth) is not AuthContext or auth.subject_id is None:
            raise PermissionError("profile_deletion_not_authorized")
        try:
            if self._subject_revocations is not None:
                return await self._destroy_with_subject_revocation_cascade(
                    profile_id, expected_version, auth
                )
            return await self._destroy_without_subject_revocation_cascade(
                profile_id, expected_version, auth
            )
        except ProviderRevocationEvidenceQuarantined as error:
            if type(error.request) is not BudgetSettlementRequest:
                raise TypeError("profile deletion quarantine request invalid") from error
            await self._budget_guard.freeze_evidence_quarantine(
                error.request, self._clock.now(), error.reason_code
            )
            raise PermissionError(error.reason_code) from error

    def _destroy_profile_search_dependencies(
        self,
        tx: UnitOfWorkProtocol,
        *,
        profile_id: UUID,
        now: datetime,
    ) -> tuple[UUID, ...]:
        try:
            finalize_revoked_subject_provider_calls_in_transaction(
                tx, profile_id, now, self._budget_guard
            )
        except RuntimeError as error:
            if type(error) is not RuntimeError or error.args != (
                "provider_route_authority_metadata_corrupt",
            ):
                raise
            # Preserve the authentic finalizer's ordering and accounting errors.
            # Only demonstrated search corruption changes this generic diagnosis.
            require_profile_search_graph_integrity_in_transaction(tx)
            raise
        deleted = destroy_profile_search_evidence_in_transaction(tx, subject_id=profile_id, now=now)
        require_profile_search_cleanup_complete_in_transaction(tx, profile_id=profile_id)
        return deleted

    async def _destroy_with_subject_revocation_cascade(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> UUID:
        subject_revocations = self._subject_revocations
        if subject_revocations is None:
            raise RuntimeError("profile deletion subject revocation cascade required")
        now = self._clock.now()
        now_text = utc_storage(now)
        actor_id = cast(UUID, auth.subject_id)
        tombstone_receipt_id = _profile_deletion_tombstone_id(
            profile_id,
            auth.binding.idempotency_key,
        )
        async with self._uow_factory() as uow:
            identity_uow = cast(IdentityUnitOfWork, uow)
            try:
                current = await identity_uow.profiles.get(profile_id)
            except KeyError as exc:
                raise PermissionError("profile_deletion_not_authorized") from exc
            if current.household_id != auth.binding.household_id:
                raise PermissionError("profile_deletion_not_authorized")
            if (
                current.version == expected_version + 1
                and not current.active
                and current.revoked_at is not None
            ):
                await self._dispose_open_action_claims_for_profile(
                    identity_uow,
                    current,
                    now,
                    auth,
                )

                def fence_and_close(tx: UnitOfWorkProtocol) -> None:
                    self._destroy_profile_search_dependencies(tx, profile_id=profile_id, now=now)
                    _mark_deletion_job_tombstone_pending(
                        tx,
                        profile_id=profile_id,
                        idempotency_key=auth.binding.idempotency_key,
                        now_text=now_text,
                    )
                    _close_profile_deletion_inventories(
                        tx,
                        household_id=current.household_id,
                        profile_id=profile_id,
                        actor_id=actor_id,
                        proposal_id=auth.binding.proposal_id,
                        idempotency_key=auth.binding.idempotency_key,
                        now_text=now_text,
                        closures=self._closures,
                    )

                await uow.run_sync(fence_and_close)
                await uow.commit()
                return tombstone_receipt_id
            if current.version != expected_version or not current.active or current.revoked_at:
                raise PermissionError("profile_deletion_not_authorized")
            await uow.run_sync(
                lambda tx: _mark_deletion_job_tombstone_pending(
                    tx,
                    profile_id=profile_id,
                    idempotency_key=auth.binding.idempotency_key,
                    now_text=now_text,
                )
            )
            revoke_profile = (
                identity_uow.profiles.revoke_and_advance_authority_generation_expected_version
            )
            revoked = await revoke_profile(
                profile_id,
                expected_version,
                current.authority_generation,
                now,
            )
            await uow.run_sync(
                lambda tx: self._destroy_profile_search_dependencies(
                    tx, profile_id=profile_id, now=now
                )
            )
            await subject_revocations.apply_in_uow(identity_uow, current, revoked, auth, now)
            await self._dispose_open_action_claims_for_profile(
                identity_uow,
                current,
                now,
                auth,
            )
            await uow.run_sync(
                lambda tx: _close_profile_deletion_inventories(
                    tx,
                    household_id=current.household_id,
                    profile_id=profile_id,
                    actor_id=actor_id,
                    proposal_id=auth.binding.proposal_id,
                    idempotency_key=auth.binding.idempotency_key,
                    now_text=now_text,
                    closures=self._closures,
                )
            )
            await uow.commit()
        return tombstone_receipt_id

    async def _dispose_open_action_claims_for_profile(
        self,
        uow: IdentityUnitOfWork,
        current: Profile,
        now: object,
        auth: AuthContext,
    ) -> None:
        claim_ids = await uow.run_sync(
            lambda tx: _open_action_claim_ids_for_profile(
                tx,
                household_id=current.household_id,
                profile_id=current.id,
                preserved_proposal_id=auth.binding.proposal_id,
                preserved_grant_id=auth.grant_id,
            )
        )
        if not claim_ids:
            return
        claims = getattr(uow, "action_execution_claims", None)
        dispose_subject_revoked = getattr(claims, "dispose_subject_revoked", None)
        if not callable(dispose_subject_revoked):
            raise ManagedBackupReconciliationPending(
                "profile_deletion_action_claim_reconciliation_pending"
            )
        for claim_id in claim_ids:
            await dispose_subject_revoked(claim_id, now)

    async def _destroy_without_subject_revocation_cascade(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> UUID:
        def destroy_in_tx(tx: UnitOfWorkProtocol) -> UUID:
            row = _row_to_dict(
                tx.exec_driver_sql(
                    "SELECT household_id,version,active,revoked_at FROM subjects WHERE id=?",
                    (str(profile_id),),
                ).fetchone()
            )
            if row is None:
                raise PermissionError("profile_deletion_not_authorized")
            household_id = _uuid_field(row["household_id"], "profile row corrupt")
            version = _int_field(row["version"], "profile row corrupt")
            active = _int_field(row["active"], "profile row corrupt")
            tombstone_receipt_id = _profile_deletion_tombstone_id(
                profile_id,
                auth.binding.idempotency_key,
            )
            if household_id != auth.binding.household_id:
                raise PermissionError("profile_deletion_not_authorized")
            now = self._clock.now()
            now_text = utc_storage(now)
            if version == expected_version + 1 and active == 0 and row["revoked_at"] is not None:
                self._destroy_profile_search_dependencies(tx, profile_id=profile_id, now=now)
                _mark_deletion_job_tombstone_pending(
                    tx,
                    profile_id=profile_id,
                    idempotency_key=auth.binding.idempotency_key,
                    now_text=now_text,
                )
                _close_profile_deletion_inventories(
                    tx,
                    household_id=household_id,
                    profile_id=profile_id,
                    actor_id=cast(UUID, auth.subject_id),
                    proposal_id=auth.binding.proposal_id,
                    idempotency_key=auth.binding.idempotency_key,
                    now_text=now_text,
                    closures=self._closures,
                )
                return tombstone_receipt_id
            if version != expected_version or active != 1 or row["revoked_at"] is not None:
                raise PermissionError("profile_deletion_not_authorized")
            _mark_deletion_job_tombstone_pending(
                tx,
                profile_id=profile_id,
                idempotency_key=auth.binding.idempotency_key,
                now_text=now_text,
            )
            actor_id = cast(UUID, auth.subject_id)
            self._destroy_profile_search_dependencies(tx, profile_id=profile_id, now=now)
            _close_profile_deletion_inventories(
                tx,
                household_id=household_id,
                profile_id=profile_id,
                actor_id=actor_id,
                proposal_id=auth.binding.proposal_id,
                idempotency_key=auth.binding.idempotency_key,
                now_text=now_text,
                closures=self._closures,
            )
            updated = tx.exec_driver_sql(
                "UPDATE subjects SET active=0,authority_generation=authority_generation+1,"
                "version=version+1,updated_at=?,revoked_at=? "
                "WHERE id=? AND version=? AND active=1 AND revoked_at IS NULL",
                (now_text, now_text, str(profile_id), expected_version),
            )
            if updated.rowcount != 1:
                raise PermissionError("profile_deletion_not_authorized")
            return tombstone_receipt_id

        async with self._uow_factory() as uow:
            tombstone_receipt_id = await uow.run_sync(destroy_in_tx)
            await uow.commit()
        return tombstone_receipt_id


class SqlProfileDeletionJobRepository:
    def __init__(self, uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort) -> None:
        self._uow_factory = uow_factory
        self._clock = clock

    async def begin_or_resume(
        self,
        command: ProfileDeletionCommand,
        auth: AuthContext,
    ) -> ProfileDeletionJob:
        if type(command) is not ProfileDeletionCommand or type(auth) is not AuthContext:
            raise TypeError("profile deletion job requires exact command and auth")
        now = self._clock.now()
        now_text = utc_storage(now)
        expires_at = utc_storage(now + _DELETION_JOB_TTL)
        scope = _deletion_job_scope(command.profile_id)

        def begin_in_tx(tx: UnitOfWorkProtocol) -> _DeletionJobSnapshot:
            tx.exec_driver_sql(
                "INSERT INTO idempotency_receipts "
                "(id,operation,scope,idempotency_key,state,result_hmac_key_id,"
                "result_hmac_b64,first_seen_at,last_seen_at,expires_at) "
                "VALUES (?,?,?,?,?,NULL,NULL,?,?,?) "
                "ON CONFLICT(operation,scope,idempotency_key) "
                "DO UPDATE SET last_seen_at=excluded.last_seen_at",
                (
                    str(uuid4()),
                    _PROFILE_DELETION_OPERATION,
                    scope,
                    str(command.idempotency_key),
                    "open",
                    now_text,
                    now_text,
                    expires_at,
                ),
            )
            row = _row_to_dict(
                tx.exec_driver_sql(
                    "SELECT scope,idempotency_key,state FROM idempotency_receipts "
                    "WHERE operation=? AND scope=? AND idempotency_key=?",
                    (
                        _PROFILE_DELETION_OPERATION,
                        scope,
                        str(command.idempotency_key),
                    ),
                ).fetchone()
            )
            if row is None:
                raise PermissionError("profile_deletion_job_not_found")
            return _job_snapshot_from_row(row)

        async with self._uow_factory() as uow:
            snapshot = await uow.run_sync(begin_in_tx)
            await uow.commit()
        return _job_from_snapshot(snapshot)

    async def require_completed_in_uow(
        self,
        uow: object,
        command: ProfileDeletionCommand,
    ) -> ProfileDeletionJob:
        if type(command) is not ProfileDeletionCommand:
            raise TypeError("profile deletion job requires exact command")
        runner = getattr(uow, "run_sync", None)
        if not callable(runner):
            raise PermissionError("profile_deletion_completion_proof_required")
        scope = _deletion_job_scope(command.profile_id)

        def load_completed(tx: UnitOfWorkProtocol) -> _DeletionJobSnapshot:
            row = _row_to_dict(
                tx.exec_driver_sql(
                    "SELECT scope,idempotency_key,state FROM idempotency_receipts "
                    "WHERE operation=? AND scope=? AND idempotency_key=?",
                    (
                        _PROFILE_DELETION_OPERATION,
                        scope,
                        str(command.idempotency_key),
                    ),
                ).fetchone()
            )
            if row is None:
                raise PermissionError("profile_deletion_completion_proof_required")
            snapshot = _job_snapshot_from_row(row)
            if snapshot[2] != "complete":
                raise PermissionError("profile_deletion_completion_proof_required")
            return snapshot

        snapshot = await runner(load_completed)
        return _job_from_snapshot(snapshot)

    async def mark_backup_reconciliation_pending(
        self,
        job_id: UUID,
        tombstone_receipt_id: UUID,
    ) -> ProfileDeletionJob:
        if type(job_id) is not UUID or type(tombstone_receipt_id) is not UUID:
            raise TypeError("profile deletion job ids must be exact UUIDs")

        def pending_in_tx(tx: UnitOfWorkProtocol) -> _DeletionJobSnapshot:
            current = _job_from_snapshot(_find_deletion_job_snapshot_by_id(tx, job_id))
            expected = _profile_deletion_tombstone_id(
                current.profile_id,
                current.idempotency_key,
            )
            if tombstone_receipt_id != expected:
                raise PermissionError("profile_deletion_tombstone_mismatch")
            if current.state == "open":
                tx.exec_driver_sql(
                    "UPDATE idempotency_receipts SET state=?,last_seen_at=? "
                    "WHERE operation=? AND scope=? AND idempotency_key=?",
                    (
                        "backup_reconciliation_pending",
                        utc_storage(self._clock.now()),
                        _PROFILE_DELETION_OPERATION,
                        _deletion_job_scope(current.profile_id),
                        str(current.idempotency_key),
                    ),
                )
                return _job_snapshot_from_parts(
                    profile_id=current.profile_id,
                    idempotency_key=current.idempotency_key,
                    state="backup_reconciliation_pending",
                )
            return _job_snapshot_from_parts(
                profile_id=current.profile_id,
                idempotency_key=current.idempotency_key,
                state=current.state,
            )

        async with self._uow_factory() as uow:
            snapshot = await uow.run_sync(pending_in_tx)
            await uow.commit()
        return _job_from_snapshot(snapshot)

    async def complete_once(
        self,
        job_id: UUID,
        post_deletion_backup_id: UUID,
    ) -> ProfileDeletionJob:
        if type(job_id) is not UUID or type(post_deletion_backup_id) is not UUID:
            raise TypeError("profile deletion job ids must be exact UUIDs")

        def complete_in_tx(tx: UnitOfWorkProtocol) -> _DeletionJobSnapshot:
            current = _job_from_snapshot(_find_deletion_job_snapshot_by_id(tx, job_id))
            expected = _post_deletion_backup_id(current.job_id, current.profile_id)
            if post_deletion_backup_id != expected:
                raise PermissionError("profile_deletion_post_backup_mismatch")
            if current.state == "complete":
                return _job_snapshot_from_parts(
                    profile_id=current.profile_id,
                    idempotency_key=current.idempotency_key,
                    state=current.state,
                )
            if current.state != "backup_reconciliation_pending":
                raise PermissionError("profile_deletion_job_state_invalid")
            tx.exec_driver_sql(
                "UPDATE idempotency_receipts SET state=?,last_seen_at=? "
                "WHERE operation=? AND scope=? AND idempotency_key=?",
                (
                    "complete",
                    utc_storage(self._clock.now()),
                    _PROFILE_DELETION_OPERATION,
                    _deletion_job_scope(current.profile_id),
                    str(current.idempotency_key),
                ),
            )
            return _job_snapshot_from_parts(
                profile_id=current.profile_id,
                idempotency_key=current.idempotency_key,
                state="complete",
            )

        async with self._uow_factory() as uow:
            snapshot = await uow.run_sync(complete_in_tx)
            await uow.commit()
        return _job_from_snapshot(snapshot)

    async def pending_backup_reconciliation_jobs(self) -> tuple[ProfileDeletionJob, ...]:
        def pending_in_tx(tx: UnitOfWorkProtocol) -> tuple[tuple[str, str, str, str], ...]:
            rows = tx.exec_driver_sql(
                "SELECT scope,idempotency_key,state FROM idempotency_receipts "
                "WHERE operation=? AND state='backup_reconciliation_pending' "
                "ORDER BY first_seen_at,id",
                (_PROFILE_DELETION_OPERATION,),
            ).fetchall()
            jobs: list[tuple[str, str, str, str]] = []
            for row in rows:
                snapshot = _job_snapshot_from_row(cast(_RowMappingSource, row)._mapping)
                job = _job_from_snapshot(snapshot)
                household_id = tx.exec_driver_sql(
                    "SELECT household_id FROM subjects WHERE id=?",
                    (str(job.profile_id),),
                ).scalar_one_or_none()
                if household_id is None:
                    raise ManagedBackupReconciliationPending("profile_deletion_household_missing")
                jobs.append((*snapshot, str(household_id)))
            return tuple(jobs)

        async with self._uow_factory() as uow:
            snapshots = await uow.run_sync(pending_in_tx)
            await uow.commit()
        return tuple(
            replace(
                _job_from_snapshot(
                    (
                        scope,
                        idempotency_key,
                        _state_field(state),
                    )
                ),
                household_id=_uuid_field(
                    household_id,
                    "profile deletion household row corrupt",
                ),
            )
            for scope, idempotency_key, state, household_id in snapshots
        )


class SqlBackupRecipientRepository:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if type(uow_factory) is not AsyncUnitOfWorkFactory:
            raise TypeError("SQL backup recipient repository requires exact unit-of-work factory")
        if clock is not None and not callable(clock):
            raise TypeError("SQL backup recipient repository clock must be callable")
        self._uow_factory = uow_factory
        self._clock = clock or _now_datetime

    async def store_public_recovery_recipient(
        self,
        *,
        recipient_key_id: str,
        public_key: bytes,
    ) -> str:
        key_b64 = _backup_public_key_b64(public_key)
        now_text = utc_storage(self._clock())

        def store_in_tx(tx: UnitOfWorkProtocol) -> None:
            existing = _row_to_dict(
                tx.exec_driver_sql(
                    "SELECT public_key_b64,state FROM backup_recovery_recipients "
                    "WHERE recipient_key_id=?",
                    (recipient_key_id,),
                ).fetchone()
            )
            if existing is not None:
                if existing["public_key_b64"] != key_b64 or existing["state"] != "active":
                    raise PermissionError("backup_recovery_recipient_conflict")
                return
            tx.exec_driver_sql(
                "INSERT INTO backup_recovery_recipients "
                "(recipient_key_id,recipient_id,public_key_b64,state,created_at) "
                "VALUES (?,?,?,?,?)",
                (recipient_key_id, recipient_key_id, key_b64, "active", now_text),
            )

        async with self._uow_factory() as uow:
            await uow.run_sync(store_in_tx)
            await uow.commit()
        return recipient_key_id

    async def active_recipients(self) -> tuple[BackupRecipient, ...]:
        async with self._uow_factory() as uow:
            rows = await uow.run_sync(
                lambda tx: tuple(
                    _row_to_dict(row)
                    for row in tx.exec_driver_sql(
                        "SELECT recipient_id,recipient_key_id,public_key_b64 "
                        "FROM backup_recovery_recipients WHERE state='active' "
                        "ORDER BY recipient_key_id"
                    ).fetchall()
                )
            )
            await uow.commit()
        return tuple(
            BackupRecipient.x25519(
                _text_field(
                    row["recipient_id"], "backup recovery recipient row corrupt", maximum=128
                ),
                _text_field(
                    row["recipient_key_id"],
                    "backup recovery recipient row corrupt",
                    maximum=128,
                ),
                _backup_public_key_from_b64(row["public_key_b64"]),
            )
            for row in rows
            if row is not None
        )


def _managed_backup_creating_row_is_current_post_deletion(
    tx: UnitOfWorkProtocol,
    row: Mapping[str, object],
    *,
    household_id: UUID,
    profile_id: UUID,
) -> bool:
    try:
        row_household_id = _uuid_field(row["household_id"], "managed backup row corrupt")
        backup_id = _uuid_field(row["backup_id"], "managed backup row corrupt")
        proposal_id = _uuid_field(row["proposal_id"], "managed backup row corrupt")
        create_idempotency_key = _uuid_field(
            row["create_idempotency_key"],
            "managed backup row corrupt",
        )
        archive_path = Path(_text_field(row["path"], "managed backup row corrupt", maximum=4096))
    except ValueError:
        return False
    if (
        row_household_id != household_id
        or create_idempotency_key != backup_id
        or not archive_path.is_absolute()
        or archive_path.suffix != ".ttbk"
    ):
        return False
    pending_rows = (
        tx.exec_driver_sql(
            "SELECT scope,idempotency_key,state FROM idempotency_receipts "
            "WHERE operation=? AND scope=? AND state='backup_reconciliation_pending' "
            "ORDER BY first_seen_at,id",
            (_PROFILE_DELETION_OPERATION, _deletion_job_scope(profile_id)),
        )
        .mappings()
        .all()
    )
    for pending_row in pending_rows:
        job = _job_from_snapshot(_job_snapshot_from_row(cast(Mapping[str, object], pending_row)))
        if (
            job.profile_id == profile_id
            and job.job_id == proposal_id
            and _post_deletion_backup_id(job.job_id, profile_id) == backup_id
        ):
            return True
    return False


class SqlManagedBackupCatalog:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory | None = None,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if uow_factory is not None and type(uow_factory) is not AsyncUnitOfWorkFactory:
            raise TypeError("SQL managed backup catalog requires exact unit-of-work factory")
        if clock is not None and not callable(clock):
            raise TypeError("SQL managed backup catalog clock must be callable")
        self._uow_factory = uow_factory
        self._clock = clock or _now_datetime

    async def begin_create(self, command: BackupCreateCommand) -> ManagedBackup | None:
        if type(command) is not BackupCreateCommand:
            raise TypeError("managed backup create command must be exact")
        factory = self._require_backup_uow_factory()
        now_text = utc_storage(self._clock())

        def begin_in_tx(tx: UnitOfWorkProtocol) -> Mapping[str, object] | None:
            existing = _row_to_dict(
                tx.exec_driver_sql(
                    "SELECT * FROM managed_backups WHERE backup_id=?",
                    (str(command.backup_id),),
                ).fetchone()
            )
            if existing is not None:
                if existing["create_idempotency_key"] != str(command.idempotency_key):
                    raise PermissionError("managed_backup_idempotency_conflict")
                state = _backup_lifecycle_state(existing["state"])
                if state == "creating":
                    return None
                if state == "failed":
                    raise PermissionError("managed_backup_create_failed")
                return existing
            tx.exec_driver_sql(
                "INSERT INTO managed_backups "
                "(backup_id,household_id,proposal_id,create_idempotency_key,recipient_key_id,"
                "path,state,integrity_state,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    str(command.backup_id),
                    str(command.household_id),
                    str(command.proposal_id),
                    str(command.idempotency_key),
                    command.recipient_key_id,
                    str(command.destination),
                    "creating",
                    "unavailable",
                    now_text,
                ),
            )
            return None

        async with factory() as uow:
            row = await uow.run_sync(begin_in_tx)
            await uow.commit()
        return None if row is None else _managed_backup_from_row(row)

    async def complete_create(
        self,
        command: BackupCreateCommand,
        *,
        manifest: BackupManifest,
        path: Path,
        confirmation_label: str,
        content_profile_ids: Sequence[UUID] | None = None,
    ) -> ManagedBackup:
        if type(command) is not BackupCreateCommand:
            raise TypeError("managed backup create command must be exact")
        if not isinstance(path, Path):
            raise TypeError("managed backup path must be a pathlib path")
        if type(confirmation_label) is not str or not 1 <= len(confirmation_label) <= 128:
            raise ValueError("managed backup confirmation label invalid")
        indexed_profile_ids = _indexed_profile_ids(content_profile_ids)
        factory = self._require_backup_uow_factory()
        now_text = utc_storage(self._clock())
        manifest_json = _backup_manifest_json(manifest)

        def complete_in_tx(tx: UnitOfWorkProtocol) -> Mapping[str, object]:
            existing = _row_to_dict(
                tx.exec_driver_sql(
                    "SELECT * FROM managed_backups WHERE backup_id=?",
                    (str(command.backup_id),),
                ).fetchone()
            )
            if existing is None:
                raise PermissionError("managed_backup_not_found")
            if existing["create_idempotency_key"] != str(command.idempotency_key):
                raise PermissionError("managed_backup_idempotency_conflict")
            state = _backup_lifecycle_state(existing["state"])
            if state in {"available", "verified", "restore_running", "restored"}:
                if indexed_profile_ids is not None:
                    tx.exec_driver_sql(
                        "UPDATE managed_backups SET content_indexed_at=? WHERE backup_id=?",
                        (now_text, str(command.backup_id)),
                    )
                    _replace_managed_backup_profile_index(
                        tx,
                        backup_id=command.backup_id,
                        manifest_sha256=_text_field(
                            existing["manifest_sha256"],
                            "managed backup row corrupt",
                            maximum=64,
                        ),
                        profile_ids=indexed_profile_ids,
                        indexed_at=now_text,
                    )
                return existing
            if state == "failed":
                raise PermissionError("managed_backup_create_failed")
            tx.exec_driver_sql(
                "UPDATE managed_backups SET path=?,confirmation_label=?,manifest_json=?,"
                "manifest_sha256=?,archive_id=?,state='available',integrity_state='not_verified',"
                "completed_at=?,last_error=NULL WHERE backup_id=?",
                (
                    str(path),
                    confirmation_label,
                    manifest_json,
                    manifest.manifest_sha256,
                    manifest.archive_id,
                    now_text,
                    str(command.backup_id),
                ),
            )
            row = _row_to_dict(
                tx.exec_driver_sql(
                    "SELECT * FROM managed_backups WHERE backup_id=?",
                    (str(command.backup_id),),
                ).fetchone()
            )
            if row is None:
                raise PermissionError("managed_backup_not_found")
            if indexed_profile_ids is not None:
                tx.exec_driver_sql(
                    "UPDATE managed_backups SET content_indexed_at=? WHERE backup_id=?",
                    (now_text, str(command.backup_id)),
                )
                _replace_managed_backup_profile_index(
                    tx,
                    backup_id=command.backup_id,
                    manifest_sha256=manifest.manifest_sha256,
                    profile_ids=indexed_profile_ids,
                    indexed_at=now_text,
                )
            return row

        async with factory() as uow:
            row = await uow.run_sync(complete_in_tx)
            await uow.commit()
        return _managed_backup_from_row(row)

    async def mark_failed(
        self,
        backup_id: UUID,
        reason: str,
        *,
        restore_id: UUID | None = None,
    ) -> None:
        if type(backup_id) is not UUID:
            raise TypeError("managed backup id must be exact UUID")
        if restore_id is not None and type(restore_id) is not UUID:
            raise TypeError("managed backup restore id must be exact UUID")
        if type(reason) is not str or not reason:
            raise ValueError("managed backup failure reason invalid")
        factory = self._require_backup_uow_factory()
        now_text = utc_storage(self._clock())

        def fail_in_tx(tx: UnitOfWorkProtocol) -> None:
            if restore_id is None:
                tx.exec_driver_sql(
                    "UPDATE managed_backups SET state='failed',integrity_state='failed',"
                    "last_error=?,completed_at=COALESCE(completed_at,?) WHERE backup_id=?",
                    (reason[:128], now_text, str(backup_id)),
                )
            else:
                tx.exec_driver_sql(
                    "UPDATE managed_backups SET state='failed',integrity_state='failed',"
                    "last_error=?,completed_at=COALESCE(completed_at,?) "
                    "WHERE backup_id=? AND state='restore_running' AND restore_run_id=?",
                    (reason[:128], now_text, str(backup_id), str(restore_id)),
                )
            return None

        async with factory() as uow:
            await uow.run_sync(fail_in_tx)
            await uow.commit()

    async def list_backups(self) -> tuple[ManagedBackup | FailedBackupCreation, ...]:
        factory = self._require_backup_uow_factory()
        async with factory() as uow:
            rows = await uow.run_sync(
                lambda tx: tuple(
                    _row_to_dict(row)
                    for row in tx.exec_driver_sql(
                        "SELECT * FROM managed_backups WHERE state<>'creating' "
                        "ORDER BY created_at DESC, backup_id DESC"
                    ).fetchall()
                )
            )
            await uow.commit()
        return tuple(_listed_backup_from_row(row) for row in rows if row is not None)

    async def require_backup(self, backup_id: UUID) -> ManagedBackup:
        if type(backup_id) is not UUID:
            raise TypeError("managed backup id must be exact UUID")
        factory = self._require_backup_uow_factory()
        async with factory() as uow:
            row = await uow.run_sync(
                lambda tx: _row_to_dict(
                    tx.exec_driver_sql(
                        "SELECT * FROM managed_backups WHERE backup_id=? AND state<>'creating'",
                        (str(backup_id),),
                    ).fetchone()
                )
            )
            await uow.commit()
        if row is None or (row["state"] == "failed" and row["manifest_json"] is None):
            raise PermissionError("managed_backup_not_found")
        return _managed_backup_from_row(row)

    async def mark_verified(
        self,
        backup_id: UUID,
        *,
        manifest_sha256: str,
    ) -> ManagedBackup:
        return await self._mark_state(
            backup_id,
            manifest_sha256=manifest_sha256,
            state="verified",
            integrity_state="verified",
            timestamp_column="verified_at",
        )

    async def mark_restore_running(self, backup_id: UUID, *, restore_id: UUID) -> ManagedBackup:
        if type(backup_id) is not UUID:
            raise TypeError("managed backup id must be exact UUID")
        if type(restore_id) is not UUID:
            raise TypeError("managed backup restore id must be exact UUID")
        factory = self._require_backup_uow_factory()
        now_text = utc_storage(self._clock())
        async with factory() as uow:
            row = await uow.run_sync(
                lambda tx: self._mark_restore_running_in_tx(
                    tx,
                    backup_id=backup_id,
                    restore_id=restore_id,
                    now_text=now_text,
                )
            )
            await uow.commit()
        return _managed_backup_from_row(row)

    async def mark_restored(self, backup_id: UUID, *, restore_id: UUID) -> ManagedBackup:
        if type(backup_id) is not UUID:
            raise TypeError("managed backup id must be exact UUID")
        if type(restore_id) is not UUID:
            raise TypeError("managed backup restore id must be exact UUID")
        factory = self._require_backup_uow_factory()
        now_text = utc_storage(self._clock())

        def mark_restored_in_tx(tx: UnitOfWorkProtocol) -> Mapping[str, object]:
            changed = tx.exec_driver_sql(
                "UPDATE managed_backups SET state='restored',integrity_state='verified',"
                "restored_at=?,last_error=NULL "
                "WHERE backup_id=? AND state='restore_running' AND restore_run_id=?",
                (now_text, str(backup_id), str(restore_id)),
            ).rowcount
            if changed != 1:
                existing = _row_to_dict(
                    tx.exec_driver_sql(
                        "SELECT state,restore_run_id FROM managed_backups WHERE backup_id=?",
                        (str(backup_id),),
                    ).fetchone()
                )
                if existing is None:
                    raise PermissionError("managed_backup_not_found")
                raise PermissionError("managed_backup_restore_run_mismatch")
            row = _row_to_dict(
                tx.exec_driver_sql(
                    "SELECT * FROM managed_backups WHERE backup_id=?",
                    (str(backup_id),),
                ).fetchone()
            )
            if row is None:
                raise PermissionError("managed_backup_not_found")
            return row

        async with factory() as uow:
            row = await uow.run_sync(mark_restored_in_tx)
            await uow.commit()
        return _managed_backup_from_row(row)

    def _require_backup_uow_factory(self) -> AsyncUnitOfWorkFactory:
        if self._uow_factory is None:
            raise ManagedBackupReconciliationPending("managed_backup_catalog_unavailable")
        return self._uow_factory

    def _mark_restore_running_in_tx(
        self,
        tx: UnitOfWorkProtocol,
        *,
        backup_id: UUID,
        restore_id: UUID,
        now_text: str,
    ) -> Mapping[str, object]:
        existing = _row_to_dict(
            tx.exec_driver_sql(
                "SELECT * FROM managed_backups WHERE backup_id=? AND state<>'creating'",
                (str(backup_id),),
            ).fetchone()
        )
        if existing is None:
            raise PermissionError("managed_backup_not_found")
        state = _backup_lifecycle_state(existing["state"])
        if state == "restore_running":
            current_restore_id = existing.get("restore_run_id")
            if current_restore_id == str(restore_id):
                return existing
            raise PermissionError("managed_backup_restore_running")
        if state == "failed":
            raise PermissionError("managed_backup_not_found")
        changed = tx.exec_driver_sql(
            "UPDATE managed_backups SET state='restore_running',restore_run_id=?,"
            "restore_started_at=?,last_error=NULL "
            "WHERE backup_id=? AND state IN ('available','verified','restored')",
            (str(restore_id), now_text, str(backup_id)),
        ).rowcount
        if changed != 1:
            raise PermissionError("managed_backup_restore_running")
        row = _row_to_dict(
            tx.exec_driver_sql(
                "SELECT * FROM managed_backups WHERE backup_id=?",
                (str(backup_id),),
            ).fetchone()
        )
        if row is None:
            raise PermissionError("managed_backup_not_found")
        return row

    async def _mark_state(
        self,
        backup_id: UUID,
        *,
        manifest_sha256: str,
        state: BackupLifecycleState,
        integrity_state: BackupIntegrityState,
        timestamp_column: str,
    ) -> ManagedBackup:
        if type(backup_id) is not UUID:
            raise TypeError("managed backup id must be exact UUID")
        if type(manifest_sha256) is not str or len(manifest_sha256) != 64:
            raise ValueError("managed backup manifest sha256 invalid")
        if timestamp_column not in {"verified_at", "restored_at"}:
            raise ValueError("managed backup timestamp column invalid")
        factory = self._require_backup_uow_factory()
        now_text = utc_storage(self._clock())

        def mark_in_tx(tx: UnitOfWorkProtocol) -> Mapping[str, object]:
            existing = _row_to_dict(
                tx.exec_driver_sql(
                    "SELECT * FROM managed_backups WHERE backup_id=? AND state<>'creating'",
                    (str(backup_id),),
                ).fetchone()
            )
            if existing is None:
                raise PermissionError("managed_backup_not_found")
            if existing["manifest_sha256"] != manifest_sha256:
                raise PermissionError("backup_manifest_mismatch")
            tx.exec_driver_sql(
                f"UPDATE managed_backups SET state=?,integrity_state=?,{timestamp_column}=? "
                "WHERE backup_id=?",
                (state, integrity_state, now_text, str(backup_id)),
            )
            row = _row_to_dict(
                tx.exec_driver_sql(
                    "SELECT * FROM managed_backups WHERE backup_id=?",
                    (str(backup_id),),
                ).fetchone()
            )
            if row is None:
                raise PermissionError("managed_backup_not_found")
            return row

        async with factory() as uow:
            row = await uow.run_sync(mark_in_tx)
            await uow.commit()
        return _managed_backup_from_row(row)

    async def delete_all_containing(self, profile_id: UUID) -> BackupReconciliationResult:
        if type(profile_id) is not UUID:
            raise TypeError("managed backup profile id must be exact UUID")
        factory = self._require_backup_uow_factory()

        def delete_in_tx(tx: UnitOfWorkProtocol) -> BackupReconciliationResult:
            household_id = tx.exec_driver_sql(
                "SELECT household_id FROM subjects WHERE id=?",
                (str(profile_id),),
            ).scalar_one_or_none()
            if household_id is None:
                raise ManagedBackupReconciliationPending("managed_backup_profile_not_found")
            unknown_content_rows = (
                tx.exec_driver_sql(
                    "SELECT backup_id,household_id,proposal_id,create_idempotency_key,path,state "
                    "FROM managed_backups WHERE (state='creating' "
                    "OR (state='failed' AND manifest_json IS NULL)) "
                    "AND path NOT LIKE 'post-deletion://%'"
                )
                .mappings()
                .all()
            )
            for row in unknown_content_rows:
                if row["state"] != "creating":
                    raise ManagedBackupReconciliationPending("managed_backup_creation_in_progress")
                if not _managed_backup_creating_row_is_current_post_deletion(
                    tx,
                    cast(Mapping[str, object], row),
                    household_id=_uuid_field(
                        household_id,
                        "managed backup profile row corrupt",
                    ),
                    profile_id=profile_id,
                ):
                    raise ManagedBackupReconciliationPending("managed_backup_creation_in_progress")
            unindexed_count = tx.exec_driver_sql(
                "SELECT count(*) FROM managed_backups AS backup "
                "WHERE backup.household_id=? "
                "AND backup.path NOT LIKE 'post-deletion://%' "
                "AND backup.state IN ('available','verified','restore_running','restored') "
                "AND backup.content_indexed_at IS NULL",
                (_text_field(household_id, "managed backup profile row corrupt", maximum=36),),
            ).scalar_one()
            if type(unindexed_count) is not int:
                raise ManagedBackupReconciliationPending("managed_backup_catalog_corrupt")
            if unindexed_count:
                raise ManagedBackupReconciliationPending("managed_backup_content_index_required")
            restoring_count = tx.exec_driver_sql(
                "SELECT count(*) FROM managed_backups AS backup "
                "JOIN managed_backup_profile_index AS profile_index "
                "ON profile_index.backup_id=backup.backup_id "
                "WHERE profile_index.profile_id=? "
                "AND backup.path NOT LIKE 'post-deletion://%' "
                "AND backup.state='restore_running'",
                (str(profile_id),),
            ).scalar_one()
            if type(restoring_count) is not int:
                raise ManagedBackupReconciliationPending("managed_backup_catalog_corrupt")
            if restoring_count:
                raise ManagedBackupReconciliationPending("managed_backup_restore_in_progress")
            rows = tx.exec_driver_sql(
                "SELECT backup.backup_id,backup.path FROM managed_backups AS backup "
                "JOIN managed_backup_profile_index AS profile_index "
                "ON profile_index.backup_id=backup.backup_id "
                "WHERE profile_index.profile_id=? "
                "AND backup.path NOT LIKE 'post-deletion://%' "
                "ORDER BY backup.backup_id",
                (str(profile_id),),
            ).fetchall()
            delete_targets = tuple(
                (
                    _uuid_field(row[0], "managed backup row corrupt"),
                    _managed_backup_archive_path(row[1]),
                )
                for row in rows
                if row is not None
            )
            deleted = tuple(backup_id for backup_id, _path in delete_targets)
            if not deleted:
                return BackupReconciliationResult(deleted_backup_ids=())
            for _backup_id, path in delete_targets:
                _unlink_managed_backup_archive(path)
            placeholders = ",".join("?" for _ in deleted)
            delete_ids = tuple(str(backup_id) for backup_id in deleted)
            tx.exec_driver_sql(
                f"DELETE FROM managed_backup_profile_index WHERE backup_id IN ({placeholders})",
                delete_ids,
            )
            changed = tx.exec_driver_sql(
                f"DELETE FROM managed_backups WHERE backup_id IN ({placeholders})",
                delete_ids,
            ).rowcount
            if changed != len(deleted):
                raise ManagedBackupReconciliationPending("managed_backup_delete_conflict")
            return BackupReconciliationResult(deleted_backup_ids=deleted)

        async with factory() as uow:
            result = await uow.run_sync(delete_in_tx)
            await uow.commit()
        return result

    async def create_verified_post_deletion_once(
        self,
        job_id: UUID,
        profile_id: UUID,
    ) -> PostDeletionBackup:
        if type(job_id) is not UUID or type(profile_id) is not UUID:
            raise TypeError("managed backup ids must be exact UUIDs")
        factory = self._require_backup_uow_factory()
        backup_id = _post_deletion_backup_id(job_id, profile_id)

        def create_in_tx(tx: UnitOfWorkProtocol) -> PostDeletionBackup:
            existing = _row_to_dict(
                tx.exec_driver_sql(
                    "SELECT backup_id,path,state,integrity_state,manifest_json,"
                    "manifest_sha256,archive_id,content_indexed_at "
                    "FROM managed_backups WHERE backup_id=?",
                    (str(backup_id),),
                ).fetchone()
            )
            if existing is None:
                raise ManagedBackupReconciliationPending("post_deletion_backup_missing")
            archive_path = Path(
                _text_field(existing["path"], "managed backup row corrupt", maximum=4096)
            )
            if str(archive_path).startswith("post-deletion://"):
                raise ManagedBackupReconciliationPending("post_deletion_backup_marker_conflict")
            if (
                existing["state"] != "verified"
                or existing["integrity_state"] != "verified"
                or existing["manifest_json"] is None
                or existing["manifest_sha256"] is None
                or existing["archive_id"] is None
                or existing["content_indexed_at"] is None
            ):
                raise ManagedBackupReconciliationPending("post_deletion_backup_not_verified")
            if (
                not archive_path.is_absolute()
                or archive_path.suffix != ".ttbk"
                or not archive_path.exists()
            ):
                raise ManagedBackupReconciliationPending("post_deletion_backup_archive_missing")
            contains_profile = tx.exec_driver_sql(
                "SELECT count(*) FROM managed_backup_profile_index "
                "WHERE backup_id=? AND profile_id=?",
                (str(backup_id), str(profile_id)),
            ).scalar_one()
            if type(contains_profile) is not int:
                raise ManagedBackupReconciliationPending("managed_backup_catalog_corrupt")
            if contains_profile:
                raise ManagedBackupReconciliationPending("post_deletion_profile_still_present")
            return PostDeletionBackup(
                job_id=job_id,
                profile_id=profile_id,
                backup_id=backup_id,
            )

        async with factory() as uow:
            result = await uow.run_sync(create_in_tx)
            await uow.commit()
        return result


class SqlDatabaseMaintenance:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        *,
        snapshot_root: Path | None = None,
    ) -> None:
        self._engine: Engine = uow_factory._engine
        self._snapshot_root = snapshot_root

    async def checkpoint_truncate_wal(self) -> None:
        await asyncio.to_thread(self._checkpoint_truncate_wal_sync)

    async def verified_online_backup_after_checkpoint(self) -> Path:
        return await asyncio.to_thread(self._verified_online_backup_after_checkpoint_sync)

    def _checkpoint_truncate_wal_sync(self) -> None:
        with self._engine.connect() as connection:
            connection = connection.execution_options(isolation_level="AUTOCOMMIT")
            rows = connection.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        if len(rows) != 1 or len(rows[0]) != 3:
            raise ManagedBackupReconciliationPending("wal_checkpoint_incomplete")
        busy, log_frames, checkpointed_frames = rows[0]
        if (
            type(busy) is not int
            or type(log_frames) is not int
            or type(checkpointed_frames) is not int
            or busy != 0
            or log_frames != checkpointed_frames
        ):
            raise ManagedBackupReconciliationPending("wal_checkpoint_incomplete")

    def _verified_online_backup_after_checkpoint_sync(self) -> Path:
        self._checkpoint_truncate_wal_sync()
        source = self._database_path_sync()
        root = source.parent / ".tuntun-online-backups"
        if self._snapshot_root is not None:
            root = self._snapshot_root
        ensure_private_directory(root)
        destination = root / f"sqlcipher-online-{uuid4().hex}.db"
        shutil.copyfile(source, destination)
        os.chmod(destination, 0o600)
        _fsync_file_and_parent(destination)
        return destination

    def _database_path_sync(self) -> Path:
        with self._engine.connect() as connection:
            row = connection.exec_driver_sql("PRAGMA database_list").fetchone()
        if row is None or len(row) < 3 or type(row[2]) is not str or not row[2]:
            raise ManagedBackupReconciliationPending("database_path_unavailable")
        path = Path(row[2])
        if not path.is_absolute() or not path.exists():
            raise ManagedBackupReconciliationPending("database_path_unavailable")
        return path


class SqlCipherBackupContentIndexer:
    async def active_profile_ids(self, snapshot: Path, sqlcipher_key: bytes) -> tuple[UUID, ...]:
        if not isinstance(snapshot, Path):
            raise TypeError("backup content snapshot must be a pathlib path")
        if type(sqlcipher_key) is not bytes or len(sqlcipher_key) != 32:
            raise TypeError("backup content SQLCipher key must be exact bytes")
        return await asyncio.to_thread(self._active_profile_ids_sync, snapshot, sqlcipher_key)

    def _active_profile_ids_sync(self, snapshot: Path, sqlcipher_key: bytes) -> tuple[UUID, ...]:
        database = open_sqlcipher(snapshot, sqlcipher_key)
        try:
            rows = database.execute(
                "SELECT id FROM subjects WHERE active=1 AND revoked_at IS NULL ORDER BY id"
            ).fetchall()
        finally:
            database.close()
        return tuple(_uuid_field(row[0], "backup content index row corrupt") for row in rows)


class SqlBackupRestoreSwitcher:
    def __init__(self, uow_factory: AsyncUnitOfWorkFactory, *, database_path: Path) -> None:
        if type(uow_factory) is not AsyncUnitOfWorkFactory:
            raise TypeError("SQL backup restore switcher requires exact unit-of-work factory")
        if not isinstance(database_path, Path) or not database_path.is_absolute():
            raise TypeError("restore database path must be absolute")
        self._uow_factory = uow_factory
        self._engine: Engine = uow_factory._engine
        self._database_path = database_path

    async def atomic_restore(
        self, backup_id: UUID, verified: VerifiedBackup
    ) -> BackupRestoreReceipt:
        if type(backup_id) is not UUID or type(verified) is not VerifiedBackup:
            raise TypeError("restore arguments must be exact")

        async def publish(
            completion: PublicationCompletion,
            publisher_lease: PublisherLease,
        ) -> BackupRestoreReceipt:
            def replace(engine: Engine) -> None:
                self._replace_database_sync(engine, verified)
                completion.mark_completed()

            await self._uow_factory.run_exclusive_sync(
                replace,
                _publisher_lease=publisher_lease,
            )
            return BackupRestoreReceipt(
                backup_id=backup_id,
                manifest_sha256=verified.manifest.manifest_sha256,
                verified=verified,
                provider_credentials_restored=False,
                tls_credentials_restored=False,
            )

        return await run_fenced_restore(
            database=self._database_path,
            factory=self._uow_factory,
            operation_id=backup_id,
            publish=publish,
        )

    def _replace_database_sync(self, engine: Engine, verified: VerifiedBackup) -> None:
        target = self._database_path
        ensure_private_directory(target.parent)
        backup = target.with_name(f".{target.name}.{uuid4().hex}.rollback")
        staging = target.with_name(f".{target.name}.{uuid4().hex}.restore")
        backup_identity: _RestoreDatabaseIdentity | None = None
        published_identity: _RestoreDatabaseIdentity | None = None
        cleanup_target_sidecars = True
        discard_rollback_backup = True
        self._prepare_target_for_restore(engine, target)
        staged = stage_verified_backup_snapshot(
            verified,
            staging,
            invalid_code="restore_verified_snapshot_invalid",
        )
        try:
            _fsync_parent_directory(staging.parent)
            if target.exists():
                os.replace(target, backup)
                backup_identity = _restore_database_identity(
                    backup,
                    invalid_code="restore_rollback_invalid",
                )
            try:
                staged.require_named(staging)
                os.replace(staging, target)
                staged.require_published_at(target)
                published_identity = _restore_database_identity(
                    target,
                    invalid_code="restore_target_invalid",
                )
                _fsync_file_and_parent(target)
                self._verify_restored_target(engine, target)
                staged.require_published_at(target)
                with suppress(OSError):
                    backup.unlink()
                backup_identity = None
            except BaseException as error:
                if publisher_cleanup_pending():
                    cleanup_target_sidecars = False
                    discard_rollback_backup = False
                    raise
                staged.unlink_if_named()
                if backup_identity is not None and backup.exists():
                    try:
                        if _restore_target_replaced(target, published_identity):
                            cleanup_target_sidecars = False
                            discard_rollback_backup = False
                            error.add_note(
                                "restore rollback skipped because target identity changed"
                            )
                        elif _restore_database_identity_matches(backup, backup_identity):
                            with suppress(FileNotFoundError):
                                target.unlink()
                            os.replace(backup, target)
                            backup_identity = None
                        else:
                            cleanup_target_sidecars = False
                            discard_rollback_backup = False
                            error.add_note(
                                "restore rollback skipped because rollback identity changed"
                            )
                    except BaseException as rollback_error:
                        cleanup_target_sidecars = False
                        discard_rollback_backup = False
                        error.add_note(
                            "restore rollback failed before deleting target: "
                            f"{type(rollback_error).__name__}: {rollback_error}"
                        )
                elif published_identity is not None and not _restore_target_replaced(
                    target,
                    published_identity,
                ):
                    with suppress(FileNotFoundError):
                        target.unlink()
                raise
            finally:
                if cleanup_target_sidecars:
                    _unlink_sqlcipher_sidecars(target)
                if discard_rollback_backup and backup_identity is not None:
                    with suppress(OSError):
                        if _restore_database_identity_matches(backup, backup_identity):
                            backup.unlink()
                _fsync_parent_directory(target.parent)
        finally:
            with suppress(OSError):
                staged.close()

    def _prepare_target_for_restore(self, engine: Engine, target: Path) -> None:
        _reject_active_sqlcipher_connections(target)
        if target.exists():
            _checkpoint_sqlcipher_wal(engine)
            _reject_active_sqlcipher_connections(target)
        engine.dispose()
        _reject_active_sqlcipher_connections(target)
        _unlink_sqlcipher_sidecars(target)

    def _verify_restored_target(self, engine: Engine, target: Path) -> None:
        engine.dispose()
        _reject_active_sqlcipher_connections(target)
        _checkpoint_sqlcipher_wal(engine)
        engine.dispose()


def _checkpoint_sqlcipher_wal(engine: Engine) -> None:
    try:
        with owned_connection(engine) as connection:
            row = connection.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    except SqlAlchemyOperationalError as error:
        if publisher_cleanup_pending():
            raise
        raise PermissionError("restore_active_sqlcipher_connections") from error
    if row is not None and len(row) >= 1 and row[0] != 0:
        raise PermissionError("restore_active_sqlcipher_connections")


def _reject_active_sqlcipher_connections(path: Path) -> None:
    snapshot = _registry_snapshot(path)
    if snapshot is None:
        return
    if snapshot.active or snapshot.initializing or snapshot.failed_closes:
        raise PermissionError("restore_active_sqlcipher_connections")


@dataclass(frozen=True, slots=True)
class _RestoreDatabaseIdentity:
    device: int
    inode: int
    mode: int
    nlink: int
    size: int
    uid: int


def _restore_target_replaced(
    path: Path,
    expected: _RestoreDatabaseIdentity | None,
) -> bool:
    if expected is None:
        return path.exists()
    return not _restore_database_identity_matches(path, expected)


def _restore_database_identity_matches(
    path: Path,
    expected: _RestoreDatabaseIdentity,
) -> bool:
    try:
        current = _restore_database_identity(path, invalid_code="restore_target_invalid")
    except PermissionError:
        return False
    return current == expected


def _restore_database_identity(
    path: Path,
    *,
    invalid_code: str,
) -> _RestoreDatabaseIdentity | None:
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags)
    except FileNotFoundError:
        return None
    except OSError as error:
        raise PermissionError(invalid_code) from error
    try:
        opened = os.fstat(descriptor)
        named = os.stat(path, follow_symlinks=False)
        _require_restore_database_stat(opened, invalid_code=invalid_code)
        _require_restore_database_stat(named, invalid_code=invalid_code)
        identity_fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_uid")
        if any(getattr(opened, field) != getattr(named, field) for field in identity_fields):
            raise PermissionError(invalid_code)
        return _restore_database_identity_from_stat(opened)
    finally:
        os.close(descriptor)


def _require_restore_database_stat(
    value: os.stat_result,
    *,
    invalid_code: str,
) -> None:
    if (
        not stat.S_ISREG(value.st_mode)
        or value.st_uid != os.geteuid()
        or value.st_nlink != 1
        or stat.S_IMODE(value.st_mode) != 0o600
    ):
        raise PermissionError(invalid_code)


def _restore_database_identity_from_stat(value: os.stat_result) -> _RestoreDatabaseIdentity:
    return _RestoreDatabaseIdentity(
        device=value.st_dev,
        inode=value.st_ino,
        mode=stat.S_IMODE(value.st_mode),
        nlink=value.st_nlink,
        size=value.st_size,
        uid=value.st_uid,
    )


def _unlink_sqlcipher_sidecars(path: Path) -> None:
    for suffix in _SQLCIPHER_SIDECAR_SUFFIXES:
        sidecar = Path(f"{path}{suffix}")
        try:
            value = sidecar.stat(follow_symlinks=False)
        except FileNotFoundError:
            continue
        if (
            not stat.S_ISREG(value.st_mode)
            or value.st_uid != os.geteuid()
            or value.st_nlink != 1
            or stat.S_IMODE(value.st_mode) != 0o600
        ):
            raise PermissionError("restore_sidecar_invalid")
        sidecar.unlink()


def _managed_backup_archive_path(value: object) -> Path:
    path = Path(_text_field(value, "managed backup row corrupt", maximum=4096))
    if not path.is_absolute() or path.suffix != ".ttbk":
        raise ManagedBackupReconciliationPending("managed_backup_archive_path_invalid")
    return path


def _unlink_managed_backup_archive(path: Path) -> None:
    try:
        archive = path.stat(follow_symlinks=False)
    except FileNotFoundError:
        return
    except OSError as error:
        raise ManagedBackupReconciliationPending("managed_backup_archive_delete_failed") from error
    if (
        not stat.S_ISREG(archive.st_mode)
        or archive.st_uid != os.geteuid()
        or archive.st_nlink != 1
        or stat.S_IMODE(archive.st_mode) != 0o600
    ):
        raise ManagedBackupReconciliationPending("managed_backup_archive_invalid")
    try:
        path.unlink()
    except FileNotFoundError:
        return
    except OSError as error:
        raise ManagedBackupReconciliationPending("managed_backup_archive_delete_failed") from error
    _fsync_parent_directory(path.parent)


def _fsync_file_and_parent(path: Path) -> None:
    with path.open("rb") as handle:
        os.fsync(handle.fileno())
    _fsync_parent_directory(path.parent)


def _fsync_parent_directory(path: Path) -> None:
    parent_fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)


__all__ = [
    "SqlBackupRecipientRepository",
    "SqlBackupRestoreSwitcher",
    "SqlCipherBackupContentIndexer",
    "SqlDatabaseMaintenance",
    "SqlManagedBackupCatalog",
    "SqlActionResultRepository",
    "SqlMemoryExportProjector",
    "SqlOneTimeActionResultStore",
    "SqlProfileDataDestroyer",
    "SqlProfileDeletionJobRepository",
    "SqlProfileExportSource",
    "SqlProfileSessionRevocations",
    "action_result_repository_facades",
]
