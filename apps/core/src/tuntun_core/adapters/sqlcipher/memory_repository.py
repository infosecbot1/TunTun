from __future__ import annotations

import base64
import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol, cast
from uuid import UUID

from pydantic import TypeAdapter
from tuntun_contracts.actions import MemoryActionDraft, ValidatedActionProposal
from tuntun_contracts.base import Commitment, Sensitivity, canonical_bytes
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
from tuntun_core.services.actions.parameter_binding import (
    ActionParameterBindingVerifier,
    child_memory_decision_parameters,
)
from tuntun_core.services.data_lifecycle.retention import default_memory_lifecycle
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_CONTENT_ADAPTER: TypeAdapter[MemoryContent] = TypeAdapter(MemoryContent)


@dataclass(frozen=True, slots=True)
class _ChildMemoryWriteProof:
    """Internal checked decision bound to the exact live transaction and content."""

    transaction: UnitOfWorkProtocol
    memory: ApprovedMemory
    action: ValidatedActionProposal
    auth: AuthContext
    parameters: ActionParameterBindingVerifier


def _require_child_write_proof(
    tx: UnitOfWorkProtocol,
    memory: ApprovedMemory,
    proof: _ChildMemoryWriteProof | None,
    now_text: str,
    *,
    operation: Literal["create", "replace"],
    target_memory_id: UUID | None,
    expected_version: int | None,
) -> None:
    child = tx.exec_driver_sql(
        "SELECT profile_class FROM subjects WHERE household_id=? AND id=?",
        (str(memory.household_id), str(memory.subject_id)),
    ).fetchone()
    historical = tx.exec_driver_sql(
        "SELECT 1 FROM memory_record_child_authorities WHERE memory_id=? "
        "UNION ALL SELECT 1 FROM memory_proposal_child_authorities WHERE proposal_id=? LIMIT 1",
        (str(memory.memory_id), str(memory.approved_proposal_id)),
    ).fetchone()
    if child is not None and str(child[0]) not in {"k2", "n1"} and historical is None:
        return
    if (
        type(proof) is not _ChildMemoryWriteProof
        or child is None
        or str(child[0]) not in {"k2", "n1"}
        or proof.transaction is not tx
        or proof.memory != memory
        or proof.auth.binding != proof.action.binding
        or proof.auth.assurance is not AssuranceLevel.PASSKEY_VERIFIED
        or proof.auth.grant_id is None
        or type(proof.parameters) is not ActionParameterBindingVerifier
    ):
        raise PermissionError("child memory mutation requires action-backed approval")
    row = tx.exec_driver_sql(
        "SELECT grants.consumed_at,grants.binding_json,actions.parameter_commitment_key_id,"
        "actions.parameter_commitment_hmac FROM authentication_grants AS grants "
        "JOIN action_proposals AS actions ON actions.id=? "
        "JOIN memory_proposals AS proposals ON proposals.proposal_id=? "
        "WHERE grants.id=? AND grants.subject_id=? AND grants.household_id=? "
        "AND grants.assurance='passkey_verified' AND grants.assurance_source='passkey' "
        "AND grants.revoked_at IS NULL "
        "AND actions.status='pending' AND actions.subject_id=grants.subject_id "
        "AND actions.authority_retired_at IS NULL "
        "AND actions.resource_id=proposals.proposal_id "
        "AND actions.household_id=grants.household_id "
        "AND actions.required_assurance='passkey_verified' "
        "AND proposals.status='pending' AND proposals.subject_id=?",
        (
            str(proof.action.binding.proposal_id),
            str(memory.approved_proposal_id),
            str(proof.auth.grant_id),
            str(proof.auth.subject_id),
            str(memory.household_id),
            str(memory.subject_id),
        ),
    ).fetchone()
    if row is None or row[0] != utc_storage(proof.auth.consumed_at):
        raise PermissionError("child memory mutation requires action-backed approval")
    binding = proof.action.binding
    if (
        row[1] != canonical_bytes(binding)
        or row[2] != binding.parameter_commitment.key_id
        or row[3] != base64.b64decode(binding.parameter_commitment.value_b64, validate=True)
    ):
        raise PermissionError("child memory write proof binding mismatch")
    action = ValidatedActionProposal.model_validate(
        proof.action.model_dump(mode="python"), strict=True
    )
    draft = action.draft
    if type(draft) is not MemoryActionDraft or draft.child_decision_evidence is None:
        raise PermissionError("child memory write proof decision required")
    from .local_memory import _proposal_draft_from_row, _proposal_row

    proposal_row = _proposal_row(tx, memory.approved_proposal_id)
    if proposal_row is None:
        raise PermissionError("child memory write proof proposal required")
    proposal = _proposal_draft_from_row(proposal_row)
    if (
        proposal.operation != operation
        or proposal.target_memory_id != target_memory_id
        or proposal.expected_version != expected_version
    ):
        raise PermissionError("child memory write proof operation or target mismatch")
    evidence = draft.child_decision_evidence
    valid_until = None
    if proposal.operation == "replace":
        target = tx.exec_driver_sql(
            "SELECT version,valid_until FROM memory_records "
            "WHERE memory_id=? AND deleted_at IS NULL",
            (str(memory.memory_id),),
        ).fetchone()
        if target is None or target[0] != proposal.expected_version:
            raise PermissionError("child memory write proof target mismatch")
        valid_until = None if target[1] is None else parse_utc_storage(str(target[1]))
        if (
            evidence.target_valid_until != valid_until
            or proposal.target_memory_id != memory.memory_id
        ):
            raise PermissionError("child memory write proof target mismatch")
    elif proposal.operation == "create" and memory.content.kind == "episodic":
        valid_until = default_memory_lifecycle(
            "episodic", created_at=parse_utc_storage(now_text)
        ).expires_at
    if (
        draft.decision != "approve"
        or draft.subject_id != memory.subject_id
        or draft.proposal_id_ref != memory.approved_proposal_id
        or evidence.result_memory_id != memory.memory_id
        or memory.household_id != proposal.household_id
        or memory.subject_id != proposal.subject_id
        or memory.content != (draft.edited_content or proposal.content)
        or memory.audience != proposal.audience
        or memory.sensitivity != proposal.sensitivity
        or memory.source_receipt_ids != proposal.source_receipt_ids
        or memory.valid_until != valid_until
    ):
        raise PermissionError("child memory write proof content mismatch")
    proof.parameters.require(
        binding,
        action_name=draft.action_name,
        resource_type="memory",
        resource_id=proposal.proposal_id,
        actor_id=proof.auth.subject_id,
        parameters=child_memory_decision_parameters(
            draft=draft, memory_proposal=proposal, final_content=memory.content
        ),
    )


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
    if (
        tx.exec_driver_sql(
            "SELECT 1 FROM memory_record_child_authorities WHERE memory_id=? LIMIT 1",
            (str(memory_id),),
        ).fetchone()
        is not None
    ):
        raise PermissionError("child memory mutation requires action-backed approval")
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
    child_write_proof: _ChildMemoryWriteProof | None = None,
) -> MemoryRecord:
    _require_child_write_proof(
        tx,
        memory,
        child_write_proof,
        now_text,
        operation="create",
        target_memory_id=None,
        expected_version=None,
    )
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
    child_write_proof: _ChildMemoryWriteProof | None = None,
) -> MemoryRecord:
    if (
        type(memory_id) is not UUID
        or memory_id != memory.memory_id
        or type(expected_version) is not int
        or expected_version < 1
    ):
        raise PermissionError("memory replacement target or version mismatch")
    _require_child_write_proof(
        tx,
        memory,
        child_write_proof,
        now_text,
        operation="replace",
        target_memory_id=memory_id,
        expected_version=expected_version,
    )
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
    _require_non_child_memory_target(tx, memory_id)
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
