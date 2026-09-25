"""Bounded, metadata-only owner Overview snapshots."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import cast
from uuid import UUID

from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.actions.claims import ActionExecutionClaim, ActionExecutionClaimState
from tuntun_core.services.storage_time import parse_utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_SUBJECT_QUERY = """
SELECT id,household_id,profile_class,active,revoked_at,created_at,updated_at
FROM subjects WHERE household_id=? ORDER BY id LIMIT 17
"""
_OPERATION_QUERY = """
SELECT
 pm.id AS pm_id, pm.admin_session_id AS pm_admin_session_id,
 pm.proposal_id AS pm_proposal_id, pm.idempotency_key AS pm_idempotency_key,
 pm.state AS pm_state, pm.grant_id AS pm_grant_id, pm.claim_id AS pm_claim_id,
 pm.provider_name AS pm_provider_name, pm.receipt_id AS pm_receipt_id,
 pm.created_at AS pm_created_at, pm.expires_at AS pm_expires_at,
 pm.executed_at AS pm_executed_at,
 p.id AS p_id, p.household_id AS p_household_id, p.subject_id AS p_subject_id,
 p.session_id AS p_session_id, p.admin_session_id AS p_admin_session_id,
 p.origin AS p_origin, p.idempotency_key AS p_idempotency_key, p.status AS p_status,
 p.created_at AS p_created_at, p.expires_at AS p_expires_at,
 p.execution_receipt_id AS p_execution_receipt_id,
 s.id AS s_id, s.household_id AS s_household_id, s.subject_id AS s_subject_id,
 c.id AS c_id, c.proposal_id AS c_proposal_id, c.grant_id AS c_grant_id,
 c.provider_name AS c_provider_name, c.state AS c_state, c.receipt_id AS c_receipt_id,
 c.created_at AS c_created_at, c.sent_at AS c_sent_at, c.finished_at AS c_finished_at,
 EXISTS (SELECT 1 FROM action_execution_claims AS candidate_claim
         WHERE candidate_claim.proposal_id=pm.proposal_id) AS has_any_claim,
 EXISTS (SELECT 1 FROM action_receipts AS candidate_receipt
         WHERE candidate_receipt.proposal_id=pm.proposal_id) AS has_any_receipt,
 EXISTS (SELECT 1 FROM action_receipts AS exact_receipt
          WHERE exact_receipt.id=p.execution_receipt_id
            AND exact_receipt.proposal_id=p.id) AS has_exact_execution_receipt
FROM prepared_mutations AS pm
LEFT JOIN action_proposals AS p ON p.id=pm.proposal_id
LEFT JOIN admin_sessions AS s ON s.id=pm.admin_session_id
LEFT JOIN action_execution_claims AS c ON c.id=pm.claim_id
WHERE (pm.state IS NULL OR pm.state NOT IN ('executed','expired'))
 AND (p.household_id=? OR s.household_id=? OR p.id IS NULL OR s.id IS NULL)
ORDER BY pm.id LIMIT 4097
"""


@dataclass(frozen=True, slots=True)
class OverviewSubject:
    subject_id: UUID
    profile_class: ProfileClass
    active: bool


@dataclass(frozen=True, slots=True)
class OverviewSnapshot:
    subjects: tuple[OverviewSubject, ...]
    pending_operation_count: int
    next_operation_change_at: datetime | None


type OverviewSubjectData = tuple[UUID, str, bool]
type OverviewSnapshotData = tuple[tuple[OverviewSubjectData, ...], int, datetime | None]


def _uuid(value: object) -> UUID:
    if type(value) is not str:
        raise ValueError("owner_overview_uuid_invalid")
    try:
        result = UUID(value)
    except (ValueError, AttributeError) as exc:
        raise ValueError("owner_overview_uuid_invalid") from exc
    if str(result) != value:
        raise ValueError("owner_overview_uuid_invalid")
    return result


def _nullable_uuid(value: object) -> UUID | None:
    return None if value is None else _uuid(value)


def _stored_time(value: object) -> datetime:
    if type(value) is not str:
        raise ValueError("owner_overview_time_invalid")
    try:
        result = parse_utc_storage(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("owner_overview_time_invalid") from exc
    return result


def _nullable_time(value: object) -> datetime | None:
    return None if value is None else _stored_time(value)


def _integer(value: object, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError("owner_overview_integer_invalid")
    return value


def _text(value: object) -> str:
    if type(value) is not str or not value:
        raise ValueError("owner_overview_text_invalid")
    return value


def _earliest(values: tuple[datetime | None, ...]) -> datetime | None:
    present = tuple(value for value in values if value is not None)
    return min(present) if present else None


def _subject(
    row: Mapping[str, object], household_id: UUID, observed_at: datetime
) -> OverviewSubjectData:
    subject_id = _uuid(row["id"])
    if _uuid(row["household_id"]) != household_id:
        raise ValueError("owner_overview_subject_scope_invalid")
    try:
        profile_class = ProfileClass(_text(row["profile_class"]))
    except ValueError as exc:
        raise ValueError("owner_overview_profile_class_invalid") from exc
    if profile_class is ProfileClass.GUEST:
        raise ValueError("owner_overview_profile_class_invalid")
    active = bool(_integer(row["active"], 0, 1))
    created_at = _stored_time(row["created_at"])
    updated_at = _stored_time(row["updated_at"])
    revoked_at = _nullable_time(row["revoked_at"])
    if created_at > updated_at or updated_at > observed_at:
        raise ValueError("owner_overview_subject_time_invalid")
    if active and revoked_at is not None:
        raise ValueError("owner_overview_subject_lifecycle_invalid")
    if revoked_at is not None and not created_at <= revoked_at <= observed_at:
        raise ValueError("owner_overview_subject_lifecycle_invalid")
    return subject_id, profile_class.value, active


def _claim(row: Mapping[str, object], observed_at: datetime) -> ActionExecutionClaim:
    claim = ActionExecutionClaim(
        claim_id=_uuid(row["c_id"]),
        proposal_id=_uuid(row["c_proposal_id"]),
        grant_id=_uuid(row["c_grant_id"]),
        provider_name=_text(row["c_provider_name"]),
        state=cast(ActionExecutionClaimState, _text(row["c_state"])),
        receipt_id=_nullable_uuid(row["c_receipt_id"]),
        created_at=_stored_time(row["c_created_at"]),
        sent_at=_nullable_time(row["c_sent_at"]),
        finished_at=_nullable_time(row["c_finished_at"]),
    )
    if any(
        value is not None and value > observed_at
        for value in (claim.created_at, claim.sent_at, claim.finished_at)
    ):
        raise ValueError("owner_overview_claim_time_invalid")
    return claim


def _operation_expiry(
    row: Mapping[str, object], household_id: UUID, observed_at: datetime
) -> tuple[bool, datetime | None]:
    _uuid(row["pm_id"])
    prepared_session = _uuid(row["pm_admin_session_id"])
    prepared_proposal = _uuid(row["pm_proposal_id"])
    prepared_idempotency = _uuid(row["pm_idempotency_key"])
    if row["p_id"] is None or row["s_id"] is None:
        raise ValueError("owner_overview_operation_binding_invalid")
    proposal_id = _uuid(row["p_id"])
    proposal_household = _uuid(row["p_household_id"])
    proposal_subject = _uuid(row["p_subject_id"])
    proposal_session = _uuid(row["p_session_id"])
    proposal_admin_session = _uuid(row["p_admin_session_id"])
    proposal_idempotency = _uuid(row["p_idempotency_key"])
    retained_session = _uuid(row["s_id"])
    retained_household = _uuid(row["s_household_id"])
    retained_subject = _uuid(row["s_subject_id"])
    if (
        proposal_household != household_id
        or retained_household != household_id
        or prepared_proposal != proposal_id
        or prepared_session != retained_session
        or proposal_session != prepared_session
        or proposal_admin_session != prepared_session
        or prepared_idempotency != proposal_idempotency
        or proposal_subject != retained_subject
        or row["p_origin"] != "admin"
    ):
        raise ValueError("owner_overview_operation_binding_invalid")
    prepared_created = _stored_time(row["pm_created_at"])
    prepared_expires = _stored_time(row["pm_expires_at"])
    proposal_created = _stored_time(row["p_created_at"])
    proposal_expires = _stored_time(row["p_expires_at"])
    if (
        prepared_created > observed_at
        or proposal_created > observed_at
        or prepared_created >= prepared_expires
        or proposal_created >= proposal_expires
        or prepared_expires > proposal_expires
    ):
        raise ValueError("owner_overview_operation_time_invalid")
    state = _text(row["pm_state"])
    proposal_status = _text(row["p_status"])
    proposal_receipt = _nullable_uuid(row["p_execution_receipt_id"])
    has_any_claim = bool(_integer(row["has_any_claim"], 0, 1))
    has_any_receipt = bool(_integer(row["has_any_receipt"], 0, 1))
    has_exact_execution_receipt = bool(_integer(row["has_exact_execution_receipt"], 0, 1))
    if state == "open":
        optional = (
            "pm_grant_id",
            "pm_claim_id",
            "pm_provider_name",
            "pm_receipt_id",
            "pm_executed_at",
        )
        if (
            proposal_status != "pending"
            or proposal_receipt is not None
            or has_any_claim
            or has_any_receipt
            or any(row[name] is not None for name in optional)
        ):
            raise ValueError("owner_overview_open_state_invalid")
        return prepared_expires > observed_at, prepared_expires
    if state != "external_pending":
        raise ValueError("owner_overview_prepared_state_invalid")
    if row["pm_receipt_id"] is not None or row["pm_executed_at"] is not None:
        raise ValueError("owner_overview_external_state_invalid")
    grant_id, claim_id = _uuid(row["pm_grant_id"]), _uuid(row["pm_claim_id"])
    provider = _text(row["pm_provider_name"])
    if len(provider) > 64 or row["c_id"] is None:
        raise ValueError("owner_overview_external_state_invalid")
    claim = _claim(row, observed_at)
    if (
        claim.claim_id != claim_id
        or claim.proposal_id != proposal_id
        or claim.grant_id != grant_id
        or claim.provider_name != provider
    ):
        raise ValueError("owner_overview_external_claim_binding_invalid")
    if claim.state == "succeeded":
        if (
            proposal_status != "executed"
            or proposal_receipt != claim.receipt_id
            or not has_any_receipt
            or not has_exact_execution_receipt
        ):
            raise ValueError("owner_overview_external_completion_invalid")
    elif claim.state in {"cancelled_subject_revoked", "settled_subject_revoked"}:
        if (
            proposal_status not in {"pending", "expired"}
            or proposal_receipt is not None
            or has_any_receipt
        ):
            raise ValueError("owner_overview_external_completion_invalid")
    elif proposal_status != "pending" or proposal_receipt is not None or has_any_receipt:
        raise ValueError("owner_overview_external_completion_invalid")
    return True, None


def select_owner_overview(
    tx: UnitOfWorkProtocol, household_id: UUID, observed_at: datetime
) -> OverviewSnapshotData:
    if type(household_id) is not UUID:
        raise TypeError("owner overview household must be an exact UUID")
    if (
        type(observed_at) is not datetime
        or observed_at.tzinfo is None
        or observed_at.utcoffset() != timedelta(0)
    ):
        raise ValueError("owner overview observation time must be UTC")
    subject_rows = tx.exec_driver_sql(_SUBJECT_QUERY, (str(household_id),)).mappings().all()
    if len(subject_rows) >= 17:
        raise ValueError("owner_overview_subject_limit_exceeded")
    subjects = tuple(
        _subject(cast(Mapping[str, object], row), household_id, observed_at) for row in subject_rows
    )
    operation_rows = (
        tx.exec_driver_sql(_OPERATION_QUERY, (str(household_id), str(household_id)))
        .mappings()
        .all()
    )
    if len(operation_rows) >= 4097:
        raise ValueError("owner_overview_inspection_limit_exceeded")
    decisions = tuple(
        _operation_expiry(cast(Mapping[str, object], row), household_id, observed_at)
        for row in operation_rows
    )
    counted = tuple(expiry for include, expiry in decisions if include)
    if len(counted) > 128:
        raise ValueError("owner_overview_pending_limit_exceeded")
    return subjects, len(counted), _earliest(counted)


def overview_snapshot_from_data(data: OverviewSnapshotData) -> OverviewSnapshot:
    if type(data) is not tuple or len(data) != 3:
        raise ValueError("owner_overview_snapshot_data_invalid")
    raw_subjects, pending_count, boundary = data
    if type(raw_subjects) is not tuple or len(raw_subjects) > 16:
        raise ValueError("owner_overview_snapshot_data_invalid")
    subjects: list[OverviewSubject] = []
    for row in raw_subjects:
        if type(row) is not tuple or len(row) != 3:
            raise ValueError("owner_overview_snapshot_data_invalid")
        subject_id, raw_class, active = row
        if type(subject_id) is not UUID or type(raw_class) is not str or type(active) is not bool:
            raise ValueError("owner_overview_snapshot_data_invalid")
        try:
            profile_class = ProfileClass(raw_class)
        except ValueError as exc:
            raise ValueError("owner_overview_snapshot_data_invalid") from exc
        if profile_class is ProfileClass.GUEST:
            raise ValueError("owner_overview_snapshot_data_invalid")
        subjects.append(OverviewSubject(subject_id, profile_class, active))
    if type(pending_count) is not int or not 0 <= pending_count <= 128:
        raise ValueError("owner_overview_snapshot_data_invalid")
    if boundary is not None and (
        type(boundary) is not datetime
        or boundary.tzinfo is None
        or boundary.utcoffset() != timedelta(0)
    ):
        raise ValueError("owner_overview_snapshot_data_invalid")
    return OverviewSnapshot(tuple(subjects), pending_count, boundary)
