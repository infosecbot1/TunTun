"""Private, bounded backup-list snapshots."""

from __future__ import annotations

import hmac
import re
from collections.abc import Mapping
from datetime import datetime
from typing import cast
from uuid import UUID

from tuntun_contracts.base import parse_bounded_json_value
from tuntun_core.services.data_lifecycle.backup_format import (
    CHUNK_BYTES,
    MAX_CHUNKS,
    MAX_HEADER_BYTES,
    MAX_PLAINTEXT_BYTES,
)
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

from .owner_backup_tokens import BackupPageBoundary

_PAGE_SIZE = 100
_FETCH_SIZE = _PAGE_SIZE + 1
_HEX_ARCHIVE_ID = re.compile(r"^[0-9a-f]{32}$", re.ASCII)
_HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$", re.ASCII)
_CONFIRMATION_LABEL = re.compile(
    r"^(?:backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}"
    r"|post-deletion-[0-9a-f]{12}-[0-9a-f]{12})$",
    re.ASCII,
)
_STATES = {"creating", "available", "verified", "restore_running", "restored", "failed"}
_INTEGRITY_STATES = {"not_verified", "verified", "failed", "unavailable"}
_COMPLETE_STATE_INTEGRITY = {
    "available": {"not_verified"},
    "verified": {"verified"},
    "restore_running": {"not_verified", "verified"},
    "restored": {"verified"},
    "failed": {"failed"},
}
_MANIFEST_FIELDS = {
    "archive_id",
    "manifest_sha256",
    "plaintext_sha256",
    "total_plaintext_bytes",
    "chunk_count",
}
_COLUMNS = (
    "backup_id,confirmation_label,state,integrity_state,created_at,completed_at,"
    "manifest_json,manifest_sha256,archive_id"
)
_FIRST_PAGE_QUERY = (
    f"SELECT {_COLUMNS} FROM managed_backups WHERE household_id=? "
    "ORDER BY created_at DESC,backup_id DESC LIMIT 101"
)
_NEXT_PAGE_QUERY = (
    f"SELECT {_COLUMNS} FROM managed_backups WHERE household_id=? "
    "AND (created_at,backup_id) < (?,?) "
    "ORDER BY created_at DESC,backup_id DESC LIMIT 101"
)

type BackupSnapshot = tuple[
    UUID,
    str | None,
    str,
    str,
    datetime,
    datetime | None,
    int | None,
    int | None,
    str | None,
]


def _uuid(value: object) -> UUID:
    if type(value) is not str:
        raise ValueError("noncanonical backup UUID")
    result = UUID(value)
    if str(result) != value:
        raise ValueError("noncanonical backup UUID")
    return result


def _time(value: object) -> datetime:
    if type(value) is not str:
        raise ValueError("noncanonical backup timestamp")
    return parse_utc_storage(value)


def _nullable_time(value: object) -> datetime | None:
    return None if value is None else _time(value)


def _enum(value: object, allowed: set[str], label: str) -> str:
    if type(value) is not str or value not in allowed:
        raise ValueError(f"invalid backup {label}")
    return value


def _label(value: object) -> str:
    if type(value) is not str or _CONFIRMATION_LABEL.fullmatch(value) is None:
        raise ValueError("invalid backup confirmation label")
    return value


def _hex(value: object, pattern: re.Pattern[str], label: str) -> str:
    if type(value) is not str or pattern.fullmatch(value) is None:
        raise ValueError(f"invalid backup {label}")
    return value


def _manifest(
    raw: object,
    manifest_sha256_column: object,
    archive_id_column: object,
) -> tuple[int, int, str]:
    if type(raw) is not str:
        raise ValueError("invalid backup manifest JSON")
    try:
        encoded = raw.encode("utf-8", errors="strict")
    except UnicodeError as error:
        raise ValueError("invalid backup manifest JSON") from error
    parsed = parse_bounded_json_value(
        encoded,
        max_bytes=MAX_HEADER_BYTES,
        max_depth=1,
        max_containers=1,
        # The parser counts its initial root token plus five colons and four
        # commas, so an exact five-field scalar object has ten structure tokens.
        max_structure_tokens=10,
    )
    if not isinstance(parsed, dict) or set(parsed) != _MANIFEST_FIELDS:
        raise ValueError("invalid backup manifest fields")
    archive_id = _hex(parsed["archive_id"], _HEX_ARCHIVE_ID, "archive id")
    manifest_sha256 = _hex(parsed["manifest_sha256"], _HEX_SHA256, "manifest hash")
    _hex(parsed["plaintext_sha256"], _HEX_SHA256, "plaintext hash")
    column_archive_id = _hex(archive_id_column, _HEX_ARCHIVE_ID, "archive id column")
    column_manifest_sha256 = _hex(manifest_sha256_column, _HEX_SHA256, "manifest hash column")
    if archive_id != column_archive_id or not hmac.compare_digest(
        manifest_sha256, column_manifest_sha256
    ):
        raise ValueError("backup manifest duplicate fields mismatch")
    total_plaintext_bytes = parsed["total_plaintext_bytes"]
    chunk_count = parsed["chunk_count"]
    if (
        type(total_plaintext_bytes) is not int
        or not 1 <= total_plaintext_bytes <= MAX_PLAINTEXT_BYTES
        or type(chunk_count) is not int
        or not 1 <= chunk_count <= MAX_CHUNKS
        or chunk_count != (total_plaintext_bytes + CHUNK_BYTES - 1) // CHUNK_BYTES
    ):
        raise ValueError("invalid backup manifest size or chunk count")
    return total_plaintext_bytes, chunk_count, manifest_sha256


def _snapshot(row: Mapping[str, object]) -> BackupSnapshot:
    backup_id = _uuid(row["backup_id"])
    state = _enum(row["state"], _STATES, "state")
    integrity = _enum(row["integrity_state"], _INTEGRITY_STATES, "integrity state")
    created_at = _time(row["created_at"])
    completed_at = _nullable_time(row["completed_at"])
    label_value = row["confirmation_label"]
    manifest_json = row["manifest_json"]
    manifest_sha256 = row["manifest_sha256"]
    archive_id = row["archive_id"]
    incomplete = manifest_json is None or manifest_sha256 is None or archive_id is None

    if state == "creating":
        if (
            integrity != "unavailable"
            or completed_at is not None
            or label_value is not None
            or any(value is not None for value in (manifest_json, manifest_sha256, archive_id))
        ):
            raise ValueError("invalid creating backup metadata")
        return (
            backup_id,
            None,
            state,
            integrity,
            created_at,
            None,
            None,
            None,
            None,
        )

    if state == "failed" and incomplete:
        if (
            integrity != "failed"
            or completed_at is None
            or completed_at < created_at
            or label_value is not None
            or any(value is not None for value in (manifest_json, manifest_sha256, archive_id))
        ):
            raise ValueError("invalid incomplete failed backup metadata")
        return (
            backup_id,
            None,
            state,
            integrity,
            created_at,
            completed_at,
            None,
            None,
            None,
        )

    if (
        incomplete
        or state not in _COMPLETE_STATE_INTEGRITY
        or integrity not in _COMPLETE_STATE_INTEGRITY[state]
        or completed_at is None
        or completed_at < created_at
    ):
        raise ValueError("invalid complete backup lifecycle metadata")
    label = _label(label_value)
    size, chunks, persisted_hash = _manifest(manifest_json, manifest_sha256, archive_id)
    return (
        backup_id,
        label,
        state,
        integrity,
        created_at,
        completed_at,
        size,
        chunks,
        persisted_hash if integrity == "verified" else None,
    )


def list_backup_snapshots(
    uow: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    boundary: BackupPageBoundary | None,
) -> tuple[BackupSnapshot, ...]:
    if type(household_id) is not UUID:
        raise TypeError("backup snapshot household must be exact UUID")
    if boundary is not None and type(boundary) is not BackupPageBoundary:
        raise TypeError("backup snapshot boundary must be exact")
    if boundary is None:
        query = _FIRST_PAGE_QUERY
        parameters: tuple[object, ...] = (str(household_id),)
        previous: tuple[datetime, str] | None = None
    else:
        boundary_text = utc_storage(boundary.created_at)
        if type(boundary.backup_id) is not UUID:
            raise TypeError("backup snapshot boundary id must be exact UUID")
        query = _NEXT_PAGE_QUERY
        parameters = (
            str(household_id),
            boundary_text,
            str(boundary.backup_id),
        )
        previous = (boundary.created_at, str(boundary.backup_id))
    rows = uow.exec_driver_sql(query, parameters).mappings().all()
    snapshots = tuple(_snapshot(cast(Mapping[str, object], row)) for row in rows)
    if len(snapshots) > _FETCH_SIZE:
        raise ValueError("backup page overflow")
    for snapshot in snapshots:
        position = (snapshot[4], str(snapshot[0]))
        if previous is not None and position >= previous:
            raise ValueError("backup page order mismatch")
        previous = position
    return snapshots


def list_owner_search_backups(
    tx: UnitOfWorkProtocol, household_id: UUID
) -> tuple[BackupSnapshot, ...]:
    """Validate the entire bounded household backup corpus in one snapshot."""
    if type(household_id) is not UUID:
        raise TypeError("search household must be exact UUID")
    cursor = tx.exec_driver_sql(
        f"SELECT household_id,{_COLUMNS} FROM managed_backups WHERE household_id=? "
        "ORDER BY created_at DESC,backup_id DESC LIMIT 257",
        (str(household_id),),
    )
    snapshots: list[BackupSnapshot] = []
    previous: tuple[datetime, str] | None = None
    try:
        for row in cursor.mappings().all():
            if _uuid(row["household_id"]) != household_id:
                raise ValueError("search backup household mismatch")
            snapshot = _snapshot(cast(Mapping[str, object], row))
            position = (snapshot[4], str(snapshot[0]))
            if previous is not None and position >= previous:
                raise ValueError("search backup order mismatch")
            previous = position
            snapshots.append(snapshot)
    finally:
        cursor.close()
    if len(snapshots) > 256:
        raise ValueError("search backup corpus overflow")
    return tuple(snapshots)
