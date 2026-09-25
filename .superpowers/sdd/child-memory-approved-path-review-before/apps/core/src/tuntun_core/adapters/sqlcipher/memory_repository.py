from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import datetime
from typing import Protocol, cast
from uuid import UUID

from pydantic import TypeAdapter
from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.memory import (
    ApprovedMemory,
    MemoryAudience,
    MemoryContent,
    MemoryKind,
    MemoryQuery,
    MemoryRecord,
)
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_contracts.ports import ClockPort
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_CONTENT_ADAPTER: TypeAdapter[MemoryContent] = TypeAdapter(MemoryContent)
_SENSITIVITY_ORDER = {
    Sensitivity.PUBLIC: 0,
    Sensitivity.HOUSEHOLD: 1,
    Sensitivity.PERSONAL: 2,
    Sensitivity.SENSITIVE: 3,
    Sensitivity.RESTRICTED: 4,
}
_ELEVATED_ASSURANCE = frozenset(
    {
        AssuranceLevel.CONFIRMED,
        AssuranceLevel.PIN_VERIFIED,
        AssuranceLevel.PASSKEY_VERIFIED,
        AssuranceLevel.RECOVERY_VERIFIED,
    }
)
_MAX_MEMORY_CONTENT_JSON_BYTES = 65_536
_RECORD_COLUMNS = (
    "memory_id,household_id,subject_id,version,kind,audience,sensitivity,content_json,valid_until"
)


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


def _optional_uuid_field(value: object, reason: str) -> UUID | None:
    return None if value is None else _uuid_field(value, reason)


def _json_text(value: object, reason: str, *, max_bytes: int) -> str:
    if type(value) is not str:
        raise ValueError(reason)
    if not 1 <= len(value.encode("utf-8")) <= max_bytes:
        raise ValueError(reason)
    return value


def _memory_content_json(content: MemoryContent) -> str:
    return content.model_dump_json()


def _memory_content_from_json(value: object) -> MemoryContent:
    raw = _json_text(value, "memory content corrupt", max_bytes=_MAX_MEMORY_CONTENT_JSON_BYTES)
    return _CONTENT_ADAPTER.validate_json(raw, strict=True)


def _receipt_ids_json(values: tuple[UUID, ...]) -> str:
    return json.dumps([str(value) for value in values], separators=(",", ":"))


def _receipt_ids_from_json(value: object) -> tuple[UUID, ...]:
    raw = _json_text(value, "memory source receipt ids corrupt", max_bytes=512)
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        raise ValueError("memory source receipt ids corrupt") from None
    if (
        not isinstance(parsed, list)
        or not 1 <= len(parsed) <= 8
        or not all(type(item) is str and len(item) == 36 for item in parsed)
    ):
        raise ValueError("memory source receipt ids corrupt")
    try:
        result = tuple(UUID(item) for item in parsed)
    except ValueError:
        raise ValueError("memory source receipt ids corrupt") from None
    if len(set(result)) != len(result):
        raise ValueError("memory source receipt ids corrupt")
    return result


def _optional_time(value: object) -> datetime | None:
    return None if value is None else parse_utc_storage(str(value))


def _stored_optional_time(value: datetime | None) -> str | None:
    if value is None:
        return None
    return utc_storage(value)


def _memory_kind(content: MemoryContent) -> MemoryKind:
    return MemoryKind(str(content.kind))


def _sensitivity_values_up_to(maximum: Sensitivity) -> tuple[str, ...]:
    maximum_rank = _SENSITIVITY_ORDER[maximum]
    return tuple(
        sensitivity.value
        for sensitivity, rank in _SENSITIVITY_ORDER.items()
        if rank <= maximum_rank
    )


def _ensure_active_subject(tx: UnitOfWorkProtocol, household_id: UUID, subject_id: UUID) -> None:
    row = tx.exec_driver_sql(
        "SELECT subjects.id FROM subjects "
        "JOIN households ON households.id=subjects.household_id "
        "WHERE subjects.household_id=? AND subjects.id=? "
        "AND subjects.active=1 AND subjects.revoked_at IS NULL",
        (str(household_id), str(subject_id)),
    ).fetchone()
    if row is None:
        raise PermissionError("memory subject authorization denied")


def _require_non_child_subject(
    tx: UnitOfWorkProtocol,
    household_id: UUID,
    subject_id: UUID,
) -> None:
    row = tx.exec_driver_sql(
        "SELECT profile_class FROM subjects WHERE household_id=? AND id=? "
        "AND active=1 AND revoked_at IS NULL",
        (str(household_id), str(subject_id)),
    ).fetchone()
    if row is None or str(row[0]) in {"k2", "n1"}:
        raise PermissionError("child memory mutation requires action-backed approval")


def _require_non_child_memory_target(tx: UnitOfWorkProtocol, memory_id: UUID) -> None:
    row = tx.exec_driver_sql(
        "SELECT records.household_id,records.subject_id,subjects.profile_class "
        "FROM memory_records AS records JOIN subjects ON subjects.id=records.subject_id "
        "AND subjects.household_id=records.household_id "
        "WHERE records.memory_id=? AND records.deleted_at IS NULL",
        (str(memory_id),),
    ).fetchone()
    if row is None:
        return
    if str(row[2]) in {"k2", "n1"}:
        raise PermissionError("child memory mutation requires action-backed approval")


def _memory_row_to_record(row: Mapping[str, object]) -> MemoryRecord:
    content = _memory_content_from_json(row["content_json"])
    if MemoryKind(str(row["kind"])) != _memory_kind(content):
        raise ValueError("memory kind corrupt")
    return MemoryRecord(
        memory_id=_uuid_field(row["memory_id"], "memory id corrupt"),
        household_id=_uuid_field(row["household_id"], "memory household id corrupt"),
        subject_id=_uuid_field(row["subject_id"], "memory subject id corrupt"),
        version=int(str(row["version"])),
        content=content,
        audience=MemoryAudience(str(row["audience"])),
        sensitivity=Sensitivity(str(row["sensitivity"])),
        valid_until=_optional_time(row["valid_until"]),
    )


def _require_elevated_memory_auth(
    *,
    auth: AuthContext,
    household_id: UUID,
    subject_id: UUID,
    action_name: str,
    proposal_id: UUID,
    resource_id: UUID,
    parameter_commitment: Commitment | None = None,
    session_id: UUID | None = None,
    turn_id: UUID | None = None,
) -> None:
    if type(auth) is not AuthContext:
        raise TypeError("auth must be an AuthContext")
    binding = auth.binding
    if (
        auth.assurance not in _ELEVATED_ASSURANCE
        or auth.subject_id != subject_id
        or binding.subject_id != subject_id
        or binding.household_id != household_id
        or binding.action_name != action_name
        or binding.resource_type != "memory"
        or binding.resource_id != resource_id
        or binding.proposal_id != proposal_id
    ):
        raise PermissionError("memory decision authorization denied")
    if session_id is not None and binding.session_id != session_id:
        raise PermissionError("memory decision authorization denied")
    if turn_id is not None and binding.turn_id != turn_id:
        raise PermissionError("memory decision authorization denied")
    if parameter_commitment is not None and binding.parameter_commitment != parameter_commitment:
        raise PermissionError("memory decision authorization denied")


def _insert_memory_record(
    tx: UnitOfWorkProtocol,
    memory: ApprovedMemory,
    *,
    now_text: str,
) -> MemoryRecord:
    kind = _memory_kind(memory.content)
    tx.exec_driver_sql(
        "INSERT INTO memory_records "
        "(memory_id,household_id,subject_id,version,kind,audience,sensitivity,"
        "content_json,approved_proposal_id,source_receipt_ids_json,valid_until,"
        "created_at,updated_at,deleted_at,deleted_by_subject_id,deleted_proposal_id) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            str(memory.memory_id),
            str(memory.household_id),
            str(memory.subject_id),
            1,
            kind.value,
            memory.audience.value,
            memory.sensitivity.value,
            _memory_content_json(memory.content),
            str(memory.approved_proposal_id),
            _receipt_ids_json(memory.source_receipt_ids),
            _stored_optional_time(memory.valid_until),
            now_text,
            now_text,
            None,
            None,
            None,
        ),
    )
    return MemoryRecord(
        memory_id=memory.memory_id,
        household_id=memory.household_id,
        subject_id=memory.subject_id,
        version=1,
        content=memory.content,
        audience=memory.audience,
        sensitivity=memory.sensitivity,
        valid_until=memory.valid_until,
    )


def _replace_memory_record(
    tx: UnitOfWorkProtocol,
    memory_id: UUID,
    expected_version: int,
    memory: ApprovedMemory,
    *,
    now_text: str,
    preserve_valid_until: bool = False,
) -> MemoryRecord:
    row = _row_to_dict(
        tx.exec_driver_sql(
            "SELECT memory_id,household_id,subject_id,version,valid_until FROM memory_records "
            "WHERE memory_id=? AND deleted_at IS NULL",
            (str(memory_id),),
        ).fetchone()
    )
    if row is None:
        raise PermissionError("memory record authorization denied")
    if (
        _uuid_field(row["household_id"], "memory household id corrupt") != memory.household_id
        or _uuid_field(row["subject_id"], "memory subject id corrupt") != memory.subject_id
        or int(str(row["version"])) != expected_version
    ):
        raise PermissionError("memory record authorization denied")
    valid_until = _optional_time(row["valid_until"]) if preserve_valid_until else memory.valid_until
    kind = _memory_kind(memory.content)
    next_version = expected_version + 1
    updated = tx.exec_driver_sql(
        "UPDATE memory_records SET version=?,kind=?,audience=?,sensitivity=?,content_json=?,"
        "approved_proposal_id=?,source_receipt_ids_json=?,valid_until=?,updated_at=? "
        "WHERE memory_id=? AND version=? AND deleted_at IS NULL",
        (
            next_version,
            kind.value,
            memory.audience.value,
            memory.sensitivity.value,
            _memory_content_json(memory.content),
            str(memory.approved_proposal_id),
            _receipt_ids_json(memory.source_receipt_ids),
            _stored_optional_time(valid_until),
            now_text,
            str(memory_id),
            expected_version,
        ),
    )
    if updated.rowcount != 1:
        raise PermissionError("memory record authorization denied")
    return MemoryRecord(
        memory_id=memory_id,
        household_id=memory.household_id,
        subject_id=memory.subject_id,
        version=next_version,
        content=memory.content,
        audience=memory.audience,
        sensitivity=memory.sensitivity,
        valid_until=valid_until,
    )


def _soft_delete_memory_record(
    tx: UnitOfWorkProtocol,
    memory_id: UUID,
    expected_version: int,
    *,
    auth: AuthContext,
    approved_proposal_id: UUID,
    now_text: str,
) -> None:
    row = _row_to_dict(
        tx.exec_driver_sql(
            "SELECT household_id,subject_id,version FROM memory_records "
            "WHERE memory_id=? AND deleted_at IS NULL",
            (str(memory_id),),
        ).fetchone()
    )
    if row is None:
        raise PermissionError("memory record authorization denied")
    household_id = _uuid_field(row["household_id"], "memory household id corrupt")
    subject_id = _uuid_field(row["subject_id"], "memory subject id corrupt")
    _require_non_child_subject(tx, household_id, subject_id)
    _require_elevated_memory_auth(
        auth=auth,
        household_id=household_id,
        subject_id=subject_id,
        action_name="memory.delete",
        proposal_id=approved_proposal_id,
        resource_id=memory_id,
    )
    if int(str(row["version"])) != expected_version:
        raise PermissionError("memory record authorization denied")
    updated = tx.exec_driver_sql(
        "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,deleted_proposal_id=?,"
        "updated_at=? WHERE memory_id=? AND version=? AND deleted_at IS NULL",
        (
            now_text,
            str(subject_id),
            str(approved_proposal_id),
            now_text,
            str(memory_id),
            expected_version,
        ),
    )
    if updated.rowcount != 1:
        raise PermissionError("memory record authorization denied")


class SqlMemoryRepository:
    def __init__(self, uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort) -> None:
        self._uow_factory = uow_factory
        self._clock = clock

    async def create(
        self,
        memory: ApprovedMemory,
        expected_absent: bool = True,
    ) -> MemoryRecord:
        if type(memory) is not ApprovedMemory or type(expected_absent) is not bool:
            raise TypeError("memory create requires exact contract values")

        def create_in_tx(tx: UnitOfWorkProtocol) -> MemoryRecord:
            _ensure_active_subject(tx, memory.household_id, memory.subject_id)
            _require_non_child_subject(tx, memory.household_id, memory.subject_id)
            if expected_absent:
                existing = tx.exec_driver_sql(
                    "SELECT 1 FROM memory_records WHERE memory_id=?",
                    (str(memory.memory_id),),
                ).fetchone()
                if existing is not None:
                    raise ValueError("memory already exists")
            return _insert_memory_record(tx, memory, now_text=utc_storage(self._clock.now()))

        async with self._uow_factory() as uow:
            record = await uow.run_sync(create_in_tx)
            await uow.commit()
        return record

    async def replace(
        self,
        memory_id: UUID,
        expected_version: int,
        memory: ApprovedMemory,
    ) -> MemoryRecord:
        if (
            type(memory_id) is not UUID
            or type(expected_version) is not int
            or expected_version < 1
            or type(memory) is not ApprovedMemory
            or memory.memory_id != memory_id
        ):
            raise TypeError("memory replace requires exact contract values")

        def replace_in_tx(tx: UnitOfWorkProtocol) -> MemoryRecord:
            _require_non_child_memory_target(tx, memory_id)
            _ensure_active_subject(tx, memory.household_id, memory.subject_id)
            _require_non_child_subject(tx, memory.household_id, memory.subject_id)
            return _replace_memory_record(
                tx,
                memory_id,
                expected_version,
                memory,
                now_text=utc_storage(self._clock.now()),
            )

        async with self._uow_factory() as uow:
            record = await uow.run_sync(replace_in_tx)
            await uow.commit()
        return record

    async def delete(
        self,
        memory_id: UUID,
        expected_version: int,
        auth: AuthContext,
        approved_proposal_id: UUID,
    ) -> None:
        if (
            type(memory_id) is not UUID
            or type(expected_version) is not int
            or expected_version < 1
            or type(approved_proposal_id) is not UUID
        ):
            raise TypeError("memory delete requires exact contract values")

        def delete_in_tx(tx: UnitOfWorkProtocol) -> None:
            _soft_delete_memory_record(
                tx,
                memory_id,
                expected_version,
                auth=auth,
                approved_proposal_id=approved_proposal_id,
                now_text=utc_storage(self._clock.now()),
            )

        async with self._uow_factory() as uow:
            await uow.run_sync(delete_in_tx)
            await uow.commit()
        return None

    async def query(self, query: MemoryQuery) -> tuple[MemoryRecord, ...]:
        if type(query) is not MemoryQuery:
            raise TypeError("memory query requires exact contract values")

        def query_in_tx(tx: UnitOfWorkProtocol) -> tuple[MemoryRecord, ...]:
            _ensure_active_subject(tx, query.household_id, query.subject_id)
            kind_placeholders = ",".join("?" for _ in query.kinds)
            sensitivity_values = _sensitivity_values_up_to(query.maximum_sensitivity)
            sensitivity_placeholders = ",".join("?" for _ in sensitivity_values)
            rows = tx.exec_driver_sql(
                f"SELECT {_RECORD_COLUMNS} FROM memory_records "
                "WHERE household_id=? AND subject_id=? AND deleted_at IS NULL "
                f"AND kind IN ({kind_placeholders}) "
                f"AND sensitivity IN ({sensitivity_placeholders}) "
                "AND (valid_until IS NULL OR valid_until > ?) "
                "ORDER BY updated_at DESC, memory_id DESC LIMIT ?",
                (
                    str(query.household_id),
                    str(query.subject_id),
                    *(kind.value for kind in query.kinds),
                    *sensitivity_values,
                    utc_storage(self._clock.now()),
                    query.limit,
                ),
            ).fetchall()
            return tuple(
                _memory_row_to_record(cast(_RowMappingSource, row)._mapping) for row in rows
            )

        async with self._uow_factory() as uow:
            records = await uow.run_sync(query_in_tx)
            await uow.commit()
        return records

    async def get_exact_scoped(
        self,
        *,
        household_id: UUID,
        subject_id: UUID,
        memory_id: UUID,
        expected_version: int,
    ) -> MemoryRecord:
        if (
            type(household_id) is not UUID
            or type(subject_id) is not UUID
            or type(memory_id) is not UUID
            or type(expected_version) is not int
            or expected_version < 1
        ):
            raise TypeError("memory export requires exact scoped identity values")

        def get_in_tx(tx: UnitOfWorkProtocol) -> MemoryRecord:
            _ensure_active_subject(tx, household_id, subject_id)
            row = _row_to_dict(
                tx.exec_driver_sql(
                    f"SELECT {_RECORD_COLUMNS} FROM memory_records "
                    "WHERE household_id=? AND subject_id=? AND memory_id=? "
                    "AND version=? AND deleted_at IS NULL",
                    (
                        str(household_id),
                        str(subject_id),
                        str(memory_id),
                        expected_version,
                    ),
                ).fetchone()
            )
            if row is None:
                raise PermissionError("memory_export_scope_mismatch")
            return _memory_row_to_record(row)

        async with self._uow_factory() as uow:
            record = await uow.run_sync(get_in_tx)
            await uow.commit()
        return record
