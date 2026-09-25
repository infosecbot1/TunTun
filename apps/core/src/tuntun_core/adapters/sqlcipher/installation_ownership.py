from __future__ import annotations

import re
from typing import Any
from uuid import UUID

from tuntun_core.services.identity.installation_ownership import OwnershipIntent

_CLOSED = frozenset({"closed_enrolled", "closed_restore", "closed_failed"})
_STATES = _CLOSED | {"unavailable", "eligible"}


def _uuid(value: object) -> str:
    if (
        type(value) is not str
        or len(value) != 36
        or str(UUID(value)) != value
        or UUID(value).int == 0
    ):
        raise PermissionError("ownership_projection_invalid")
    return value


def _present(tx: Any) -> bool:
    return (
        tx.exec_driver_sql(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='installation_ownership'"
        ).fetchone()
        is not None
    )


def ownership_row_in_tx(tx: Any) -> dict[str, Any]:
    if not _present(tx):
        raise PermissionError("ownership_projection_missing")
    rows = (
        tx.exec_driver_sql(
            "SELECT singleton,revision,substr(state,1,32) AS state,length(state) AS state_length,"
            "CASE WHEN length(CAST(scope_json AS BLOB))<=8192 THEN scope_json END AS scope_json,"
            "length(CAST(scope_json AS BLOB)) AS scope_length,"
            "substr(scope_sha256,1,65) AS scope_sha256,"
            "substr(closure_id,1,37) AS closure_id,substr(household_id,1,37) AS household_id,"
            "substr(subject_id,1,37) AS subject_id FROM installation_ownership LIMIT 2"
        )
        .mappings()
        .all()
    )
    if len(rows) != 1 or rows[0]["singleton"] != 1:
        raise PermissionError("ownership_projection_invalid")
    row = dict(rows[0])
    if (
        type(row["singleton"]) is not int
        or type(row["revision"]) is not int
        or row["revision"] < 0
        or type(row["state"]) is not str
        or row["state"] not in _STATES
        or row["state_length"] != len(row["state"])
    ):
        raise PermissionError("ownership_projection_invalid")
    if row["scope_length"] is None:
        if row["scope_json"] is not None or row["scope_sha256"] is not None:
            raise PermissionError("ownership_projection_invalid")
    else:
        if (
            type(row["scope_json"]) is not str
            or type(row["scope_length"]) is not int
            or not 2 <= row["scope_length"] <= 8192
            or type(row["scope_sha256"]) is not str
            or re.fullmatch(r"[0-9a-f]{64}", row["scope_sha256"]) is None
        ):
            raise PermissionError("ownership_projection_invalid")
        scope = OwnershipIntent.model_validate_json(row["scope_json"])
        if (
            scope.canonical().decode("utf-8") != row["scope_json"]
            or scope.digest() != row["scope_sha256"]
        ):
            raise PermissionError("ownership_projection_invalid")
    for name in ("closure_id", "household_id", "subject_id"):
        if row[name] is not None:
            _uuid(row[name])
    if row["state"] == "unavailable":
        valid = (
            row["revision"] == 0
            and row["scope_json"] is None
            and all(row[name] is None for name in ("closure_id", "household_id", "subject_id"))
        )
    elif row["state"] == "eligible":
        valid = (
            row["revision"] == 1
            and row["scope_json"] is not None
            and all(row[name] is None for name in ("closure_id", "household_id", "subject_id"))
        )
    elif row["state"] == "closed_enrolled":
        valid = row["revision"] >= 1 and all(
            row[name] is not None for name in ("closure_id", "household_id", "subject_id")
        )
    else:
        valid = (
            row["revision"] >= 1
            and row["closure_id"] is not None
            and row["household_id"] is None
            and row["subject_id"] is None
        )
    if not valid:
        raise PermissionError("ownership_projection_invalid")
    return row


def _require_no_owner_history(tx: Any) -> None:
    queries = (
        "SELECT 1 FROM subjects WHERE profile_class='owner' LIMIT 1",
        "SELECT 1 FROM current_owner_authority LIMIT 1",
        "SELECT 1 FROM webauthn_credentials WHERE capability='owner_admin' LIMIT 1",
        "SELECT 1 FROM auth_credentials WHERE capability='owner_admin' LIMIT 1",
        "SELECT 1 FROM enrollment_sessions LIMIT 1",
    )
    if any(tx.exec_driver_sql(query).fetchone() is not None for query in queries):
        raise PermissionError("ownership_history_present")


def seed_genesis_in_tx(tx: Any, intent: OwnershipIntent) -> None:
    if type(intent) is not OwnershipIntent:
        raise TypeError("ownership_intent_exact_required")
    row = ownership_row_in_tx(tx)
    if row["state"] != "unavailable" or row["scope_json"] is not None:
        raise PermissionError("ownership_genesis_unavailable")
    _require_no_owner_history(tx)
    changed = tx.exec_driver_sql(
        "UPDATE installation_ownership SET revision=revision+1,state='eligible',"
        "scope_json=?,scope_sha256=? WHERE singleton=1 AND revision=? AND state='unavailable'",
        (intent.canonical().decode("utf-8"), intent.digest(), row["revision"]),
    ).rowcount
    if changed != 1:
        raise PermissionError("ownership_genesis_changed")


def require_exact_genesis_in_tx(tx: Any, intent: OwnershipIntent) -> None:
    row = ownership_row_in_tx(tx)
    if (
        row["state"] != "eligible"
        or row["closure_id"] is not None
        or row["scope_json"] != intent.canonical().decode("utf-8")
        or row["scope_sha256"] != intent.digest()
    ):
        raise PermissionError("ownership_genesis_unavailable")
    _require_no_owner_history(tx)


def close_ownership_in_tx(
    tx: Any,
    *,
    state: str,
    closure_id: str,
    household_id: str | None = None,
    subject_id: str | None = None,
) -> bool:
    for value in (closure_id, household_id, subject_id):
        if value is not None and (
            type(value) is not str or str(UUID(value)) != value or UUID(value).int == 0
        ):
            raise ValueError("ownership_closure_identity_invalid")
    if state not in {"closed_enrolled", "closed_restore", "closed_failed"}:
        raise ValueError("ownership_closure_invalid")
    row = ownership_row_in_tx(tx)
    if row["state"] in _CLOSED:
        return True
    changed = tx.exec_driver_sql(
        "UPDATE installation_ownership SET revision=revision+1,state=?,closure_id=?,"
        "household_id=?,subject_id=? WHERE singleton=1 AND revision=?",
        (state, closure_id, household_id, subject_id, row["revision"]),
    ).rowcount
    if changed != 1:
        raise PermissionError("ownership_projection_changed")
    return True
