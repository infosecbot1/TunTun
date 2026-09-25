from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import partial
from typing import cast
from uuid import UUID

from tuntun_contracts.actions import ActionBinding, MemoryActionDraft, ValidatedActionProposal
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.memory_projection import MemoryReadMetadata
from tuntun_core.adapters.sqlcipher.owner_memory_tokens import MemoryPageBoundary
from tuntun_core.api.identity_memory_dtos import MemoryFilter
from tuntun_core.services.actions.proposals import (
    ActionProposalService,
    ActionProposalUnitOfWork,
    StagedActionProposal,
)
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_MAX_PENDING = 64
_DIRECT_ACTION_BATCH_SIZE = 128
_MAX_SAFE_INTEGER = 2**53 - 1
_SENSITIVITY_BY_BAND = {
    "low": ("public", "household"),
    "personal": ("personal",),
    "high": ("sensitive", "restricted"),
}


@dataclass(frozen=True, slots=True)
class MemoryPendingFacts:
    pending_erasure: bool
    pending_lifecycle_actions: int
    next_change_at: datetime | None

    def __post_init__(self) -> None:
        if type(self.pending_erasure) is not bool:
            raise TypeError("memory pending erasure must be an exact bool")
        if (
            type(self.pending_lifecycle_actions) is not int
            or not 0 <= self.pending_lifecycle_actions <= _MAX_PENDING
        ):
            raise ValueError("memory pending lifecycle count must be an exact integer from 0 to 64")
        if self.pending_erasure and self.pending_lifecycle_actions == 0:
            raise ValueError("memory pending erasure requires pending lifecycle work")
        if self.next_change_at is not None:
            _require_utc(self.next_change_at, "memory pending next change")


def select_memory_candidate_rows(
    tx: UnitOfWorkProtocol,
    household_id: UUID,
    filters: MemoryFilter,
    boundary: MemoryPageBoundary | None,
    *,
    batch_size: int = 128,
) -> tuple[tuple[str, str], ...]:
    """Return body-free owner-browser scan candidates in canonical keyset order."""

    if not isinstance(tx, UnitOfWorkProtocol):
        raise TypeError("memory candidate transaction is invalid")
    if type(household_id) is not UUID:
        raise TypeError("memory candidate household id must be an exact UUID")
    validated_filters = _validated_filters(filters)
    if boundary is not None:
        if type(boundary) is not MemoryPageBoundary:
            raise TypeError("memory candidate boundary must be exact")
        boundary.__post_init__()
    if type(batch_size) is not int or not 1 <= batch_size <= _DIRECT_ACTION_BATCH_SIZE:
        raise ValueError("memory candidate batch size must be an exact integer from 1 to 128")

    # No persisted authoritative review timestamp exists, and the current
    # schema has no suspended state. These filters are valid empty projections.
    if validated_filters.review_before is not None or (
        validated_filters.states and set(validated_filters.states).issubset({"suspended"})
    ):
        return ()

    predicates = [
        "m.household_id=?",
        "m.deleted_at IS NULL",
        "s.active=1",
        "s.revoked_at IS NULL",
    ]
    parameters: list[object] = [str(household_id)]
    if validated_filters.profile_id is not None:
        predicates.append("m.subject_id=?")
        parameters.append(str(validated_filters.profile_id))
    if validated_filters.kinds:
        predicates.append(f"m.kind IN ({_placeholders(len(validated_filters.kinds))})")
        parameters.extend(validated_filters.kinds)
    if validated_filters.created_after is not None:
        predicates.append("m.created_at>?")
        parameters.append(utc_storage(validated_filters.created_after))
    if validated_filters.created_before is not None:
        predicates.append("m.created_at<?")
        parameters.append(utc_storage(validated_filters.created_before))
    if validated_filters.expires_before is not None:
        predicates.extend(("m.valid_until IS NOT NULL", "m.valid_until<?"))
        parameters.append(utc_storage(validated_filters.expires_before))
    if validated_filters.sensitivity_bands:
        sensitivities = tuple(
            value
            for band in validated_filters.sensitivity_bands
            for value in _SENSITIVITY_BY_BAND[band]
        )
        predicates.append(f"m.sensitivity IN ({_placeholders(len(sensitivities))})")
        parameters.extend(sensitivities)
    if boundary is not None:
        created_at = utc_storage(boundary.created_at)
        predicates.append("(m.created_at>? OR (m.created_at=? AND m.memory_id>?))")
        parameters.extend((created_at, created_at, str(boundary.memory_id)))
    parameters.append(batch_size)
    rows = tx.exec_driver_sql(
        "SELECT m.memory_id,m.created_at "
        "FROM memory_records AS m JOIN subjects AS s "
        "ON s.id=m.subject_id AND s.household_id=m.household_id "
        f"WHERE {' AND '.join(predicates)} "
        "ORDER BY m.created_at ASC,m.memory_id ASC LIMIT ?",
        tuple(parameters),
    ).fetchall()
    result: list[tuple[str, str]] = []
    for row in rows:
        memory_id, created_at = row
        if type(memory_id) is not str or type(created_at) is not str:
            raise PermissionError("owner_memory_candidate_metadata_invalid")
        result.append((memory_id, created_at))
    return tuple(result)


async def load_memory_pending_facts_in_uow(
    uow: AsyncUnitOfWork,
    metadata: MemoryReadMetadata,
    *,
    now: datetime,
    action_proposals: ActionProposalService,
) -> MemoryPendingFacts:
    """Load exact lifecycle work facts without reading memory or proposal bodies."""

    if type(uow) is not AsyncUnitOfWork:
        raise TypeError("memory pending facts require an exact async unit of work")
    if type(metadata) is not MemoryReadMetadata:
        raise TypeError("memory pending facts require exact metadata")
    metadata.__post_init__()
    _require_utc(now, "memory pending assessment time")
    if type(action_proposals) is not ActionProposalService:
        raise TypeError("memory pending facts require the exact action proposal service")

    qualified: set[tuple[str, UUID]] = set()
    pending_erasure = False
    next_change_at: datetime | None = None
    proposal_last_id: str | None = None
    while True:
        proposal_rows = await uow.run_sync(
            partial(
                _select_memory_proposal_rows,
                metadata=metadata,
                now=now,
                after=proposal_last_id,
            )
        )
        if not proposal_rows:
            break
        for row in proposal_rows:
            proposal_id, operation, created_at, expires_at = _validated_memory_proposal_row(
                row,
                metadata,
            )
            proposal_last_id = str(proposal_id)
            if created_at > now:
                next_change_at = _earlier(next_change_at, created_at)
                continue
            _add_qualified(qualified, ("memory_proposal", proposal_id))
            if operation == "delete":
                pending_erasure = True
            next_change_at = _earlier(next_change_at, expires_at)
        if len(proposal_rows) < _DIRECT_ACTION_BATCH_SIZE:
            break

    last_id: str | None = None
    while True:
        action_ids = await uow.run_sync(
            partial(
                _select_direct_action_ids,
                metadata=metadata,
                now=now,
                after=last_id,
            )
        )
        if not action_ids:
            break
        for action_id_text in action_ids:
            action_id = _canonical_uuid(action_id_text, "direct action proposal id")
            staged = await action_proposals.reload_validated_in_uow(
                cast(ActionProposalUnitOfWork, uow),
                action_id,
            )
            draft, created_at, expires_at = _validated_direct_delete(
                staged,
                action_id,
                metadata,
                now,
            )
            if (
                draft.subject_id != metadata.subject_id
                or draft.memory_id != metadata.memory_id
                or draft.expected_version != metadata.version
            ):
                continue
            if created_at > now:
                next_change_at = _earlier(next_change_at, created_at)
                continue
            _add_qualified(qualified, ("action_proposal", action_id))
            pending_erasure = True
            next_change_at = _earlier(next_change_at, expires_at)
        last_id = action_ids[-1]
        if len(action_ids) < _DIRECT_ACTION_BATCH_SIZE:
            break

    return MemoryPendingFacts(
        pending_erasure=pending_erasure,
        pending_lifecycle_actions=len(qualified),
        next_change_at=next_change_at,
    )


def _select_memory_proposal_rows(
    tx: UnitOfWorkProtocol,
    metadata: MemoryReadMetadata,
    now: datetime,
    *,
    after: str | None,
) -> tuple[tuple[object, ...], ...]:
    boundary = "" if after is None else " AND proposal_id>?"
    parameters: list[object] = [
        str(metadata.household_id),
        str(metadata.subject_id),
        str(metadata.memory_id),
        metadata.version,
        utc_storage(now),
    ]
    if after is not None:
        parameters.append(after)
    parameters.append(_DIRECT_ACTION_BATCH_SIZE)
    rows = tx.exec_driver_sql(
        "SELECT proposal_id,household_id,subject_id,target_memory_id,"
        "expected_memory_version,status,operation,created_at,expires_at "
        "FROM memory_proposals WHERE household_id=? AND subject_id=? "
        "AND target_memory_id=? AND expected_memory_version=? AND status='pending' "
        "AND operation IN ('replace','delete') AND expires_at>? "
        f"{boundary} ORDER BY proposal_id ASC LIMIT ?",
        tuple(parameters),
    ).fetchall()
    return tuple(tuple(row) for row in rows)


def _validated_memory_proposal_row(
    row: tuple[object, ...],
    metadata: MemoryReadMetadata,
) -> tuple[UUID, str, datetime, datetime]:
    if type(row) is not tuple or len(row) != 9:
        raise PermissionError("owner_memory_pending_proposal_invalid")
    (
        proposal_id_raw,
        household_id_raw,
        subject_id_raw,
        memory_id_raw,
        version,
        status,
        operation,
        created_raw,
        expires_raw,
    ) = row
    try:
        proposal_id = _canonical_uuid(proposal_id_raw, "memory proposal id")
        household_id = _canonical_uuid(household_id_raw, "memory proposal household")
        subject_id = _canonical_uuid(subject_id_raw, "memory proposal subject")
        memory_id = _canonical_uuid(memory_id_raw, "memory proposal target")
        created_at = _canonical_time(created_raw, "memory proposal creation")
        expires_at = _canonical_time(expires_raw, "memory proposal expiry")
    except (TypeError, ValueError) as error:
        raise PermissionError("owner_memory_pending_proposal_invalid") from error
    if (
        household_id != metadata.household_id
        or subject_id != metadata.subject_id
        or memory_id != metadata.memory_id
        or type(version) is not int
        or not 1 <= version <= _MAX_SAFE_INTEGER
        or version != metadata.version
        or type(status) is not str
        or status != "pending"
        or type(operation) is not str
        or operation not in {"replace", "delete"}
        or expires_at <= created_at
    ):
        raise PermissionError("owner_memory_pending_proposal_invalid")
    return proposal_id, operation, created_at, expires_at


def _select_direct_action_ids(
    tx: UnitOfWorkProtocol,
    metadata: MemoryReadMetadata,
    now: datetime,
    *,
    after: str | None,
) -> tuple[str, ...]:
    boundary = "" if after is None else " AND id>?"
    parameters: list[object] = [
        str(metadata.household_id),
        str(metadata.memory_id),
        utc_storage(now),
    ]
    if after is not None:
        parameters.append(after)
    parameters.append(_DIRECT_ACTION_BATCH_SIZE)
    rows = tx.exec_driver_sql(
        "SELECT id FROM action_proposals WHERE household_id=? "
        "AND action_name='memory.delete' AND resource_type='memory' "
        "AND resource_id=? AND status='pending' AND expires_at>?"
        f"{boundary} ORDER BY id ASC LIMIT ?",
        tuple(parameters),
    ).fetchall()
    result: list[str] = []
    for row in rows:
        if len(row) != 1 or type(row[0]) is not str:
            raise PermissionError("owner_memory_pending_action_index_invalid")
        result.append(row[0])
    return tuple(result)


def _validated_direct_delete(
    staged: StagedActionProposal,
    action_id: UUID,
    metadata: MemoryReadMetadata,
    now: datetime,
) -> tuple[MemoryActionDraft, datetime, datetime]:
    if type(staged) is not StagedActionProposal:
        raise PermissionError("owner_memory_pending_action_invalid")
    validated = staged.validated
    if type(validated) is not ValidatedActionProposal:
        raise PermissionError("owner_memory_pending_action_invalid")
    try:
        exact_validated = ValidatedActionProposal.model_validate(
            validated.model_dump(mode="python", warnings=False),
            strict=True,
        )
    except (TypeError, ValueError) as error:
        raise PermissionError("owner_memory_pending_action_invalid") from error
    if exact_validated != validated:
        raise PermissionError("owner_memory_pending_action_invalid")
    draft = validated.draft
    binding = validated.binding
    if type(draft) is not MemoryActionDraft or type(binding) is not ActionBinding:
        raise PermissionError("owner_memory_pending_action_invalid")
    try:
        created_at = _exact_utc(staged.created_at, "direct action creation")
        expires_at = _exact_utc(staged.expires_at, "direct action expiry")
    except (TypeError, ValueError) as error:
        raise PermissionError("owner_memory_pending_action_invalid") from error
    if (
        staged.proposal_id != action_id
        or type(staged.origin) is not str
        or staged.origin not in {"provider", "admin", "local"}
        or type(staged.provenance_receipt_id) is not UUID
        or (
            staged.subject_authority_generation is not None
            and (
                type(staged.subject_authority_generation) is not int
                or not 1 <= staged.subject_authority_generation <= _MAX_SAFE_INTEGER
            )
        )
        or staged.status != "pending"
        or staged.execution_receipt_id is not None
        or expires_at <= created_at
        or expires_at <= now
        or binding.household_id != metadata.household_id
        or binding.proposal_id != action_id
        or binding.action_name != "memory.delete"
        or binding.resource_type != "memory"
        or binding.resource_id != metadata.memory_id
        or draft.action_name != "memory.delete"
        or draft.resource_type != "memory"
        or draft.resource_id != metadata.memory_id
    ):
        raise PermissionError("owner_memory_pending_action_invalid")
    return draft, created_at, expires_at


def _validated_filters(filters: MemoryFilter) -> MemoryFilter:
    if type(filters) is not MemoryFilter:
        raise TypeError("memory candidate filters must be exact")
    validated = MemoryFilter.model_validate(dict(filters.__dict__), strict=True)
    for value in (
        validated.created_after,
        validated.created_before,
        validated.review_before,
        validated.expires_before,
    ):
        if value is not None:
            _require_utc(value, "memory filter timestamp")
            parse_utc_storage(utc_storage(value))
    return validated


def _canonical_uuid(value: object, field: str) -> UUID:
    if type(value) is not str:
        raise TypeError(f"{field} must be canonical UUID text")
    parsed = UUID(value)
    if str(parsed) != value:
        raise ValueError(f"{field} must be canonical UUID text")
    return parsed


def _canonical_time(value: object, field: str) -> datetime:
    if type(value) is not str:
        raise TypeError(f"{field} must be canonical UTC text")
    parsed = parse_utc_storage(value)
    if utc_storage(parsed) != value:
        raise ValueError(f"{field} must be canonical UTC text")
    return parsed


def _exact_utc(value: object, field: str) -> datetime:
    if type(value) is not datetime:
        raise TypeError(f"{field} must be an exact datetime")
    _require_utc(value, field)
    parse_utc_storage(utc_storage(value))
    return value


def _require_utc(value: datetime, field: str) -> None:
    if type(value) is not datetime or value.utcoffset() != timedelta(0):
        raise ValueError(f"{field} must be an exact UTC datetime")


def _placeholders(count: int) -> str:
    return ",".join("?" for _ in range(count))


def _earlier(current: datetime | None, candidate: datetime) -> datetime:
    return candidate if current is None or candidate < current else current


def _add_qualified(
    qualified: set[tuple[str, UUID]],
    key: tuple[str, UUID],
) -> None:
    qualified.add(key)
    if len(qualified) > _MAX_PENDING:
        raise ValueError("memory pending lifecycle actions exceed exact maximum 64")
