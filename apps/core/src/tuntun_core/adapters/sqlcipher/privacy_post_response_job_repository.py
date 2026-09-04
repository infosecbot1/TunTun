from __future__ import annotations

import hmac
import json
from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from tuntun_contracts.base import ContractParseError, parse_bounded_json_value
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.services.privacy.component_reconciliation import (
    ACK_NAME_SET,
    ACK_NAMES,
    PrivacyAckName,
    PrivacyComponentAckReceipt,
    PrivacyComponentAckSet,
    privacy_component_idempotency_key,
    require_ack_name,
)
from tuntun_core.services.privacy.post_response_jobs import (
    JOB_STATES,
    RECEIPT_STATES,
    RECOVERY_STATES,
    PrivacyActivationSource,
    PrivacyComponentState,
    PrivacyEffectName,
    PrivacyJobCollision,
    PrivacyJobCorrupt,
    PrivacyJobLeaseLost,
    PrivacyJobState,
    PrivacyPostResponseComponentRow,
    PrivacyPostResponseEffectReceipt,
    PrivacyPostResponseJobClaim,
    PrivacyPostResponseJobDraft,
    PrivacyPostResponseJobRow,
    PrivacyPostResponseOutstandingJob,
    PrivacyReceiptState,
    PrivacyRecoveryState,
    privacy_effect_idempotency_key,
    require_effect_name,
)
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import (
    AsyncUnitOfWorkProtocol,
    UnitOfWorkProtocol,
)

_LEASE_SECONDS = 30
_MISSING_ACK_MAX_BYTES = 4096
_MISSING_ACK_MAX_DEPTH = 2
_MISSING_ACK_MAX_CONTAINERS = 1
_MISSING_ACK_MAX_STRUCTURE_TOKENS = 64
_EFFECT_COLUMNS: dict[PrivacyEffectName, tuple[str, str]] = {
    "transport": ("transport_reconciled", "transport_receipt_id"),
    "budget": ("budget_reconciled", "budget_receipt_id"),
    "audit": ("audit_appended", "audit_receipt_id"),
}


def _row_dict(row: object | None) -> dict[str, object] | None:
    if row is None:
        return None
    mapping = getattr(row, "_mapping", None)
    if mapping is None:
        raise PrivacyJobCorrupt("privacy_job_row_corrupt")
    return dict(cast(Mapping[str, object], mapping))


def _row_dicts(rows: object) -> tuple[dict[str, object], ...]:
    return tuple(_row_dict(row) or {} for row in cast(tuple[object, ...], rows))


def _text(row: Mapping[str, object], key: str, reason: str, *, maximum: int = 256) -> str:
    value = row.get(key)
    if type(value) is not str or not 1 <= len(value) <= maximum:
        raise PrivacyJobCorrupt(reason)
    return value


def _nullable_text(
    row: Mapping[str, object],
    key: str,
    reason: str,
    *,
    maximum: int = 256,
) -> str | None:
    value = row.get(key)
    if value is None:
        return None
    if type(value) is not str or not 1 <= len(value) <= maximum:
        raise PrivacyJobCorrupt(reason)
    return value


def _uuid(row: Mapping[str, object], key: str) -> UUID:
    value = _text(row, key, "privacy_job_uuid_corrupt", maximum=36)
    if len(value) != 36:
        raise PrivacyJobCorrupt("privacy_job_uuid_corrupt")
    try:
        parsed = UUID(value)
    except ValueError as error:
        raise PrivacyJobCorrupt("privacy_job_uuid_corrupt") from error
    if str(parsed) != value:
        raise PrivacyJobCorrupt("privacy_job_uuid_corrupt")
    return parsed


def _try_uuid(value: object) -> UUID | None:
    if type(value) is not str or len(value) != 36:
        return None
    try:
        parsed = UUID(value)
    except ValueError:
        return None
    return parsed if str(parsed) == value else None


def _nullable_uuid(row: Mapping[str, object], key: str) -> UUID | None:
    value = _nullable_text(row, key, "privacy_job_uuid_corrupt", maximum=36)
    if value is None:
        return None
    if len(value) != 36:
        raise PrivacyJobCorrupt("privacy_job_uuid_corrupt")
    try:
        parsed = UUID(value)
    except ValueError as error:
        raise PrivacyJobCorrupt("privacy_job_uuid_corrupt") from error
    if str(parsed) != value:
        raise PrivacyJobCorrupt("privacy_job_uuid_corrupt")
    return parsed


def _integer(row: Mapping[str, object], key: str, reason: str) -> int:
    value = row.get(key)
    if type(value) is not int:
        raise PrivacyJobCorrupt(reason)
    return value


def _bool_int(row: Mapping[str, object], key: str) -> bool:
    value = _integer(row, key, "privacy_job_integer_corrupt")
    if value not in (0, 1):
        raise PrivacyJobCorrupt("privacy_job_integer_corrupt")
    return value == 1


def _timestamp(row: Mapping[str, object], key: str) -> datetime:
    value = _text(row, key, "privacy_job_timestamp_corrupt", maximum=27)
    try:
        return parse_utc_storage(value)
    except ValueError as error:
        raise PrivacyJobCorrupt("privacy_job_timestamp_corrupt") from error


def _nullable_timestamp(row: Mapping[str, object], key: str) -> datetime | None:
    value = _nullable_text(row, key, "privacy_job_timestamp_corrupt", maximum=27)
    if value is None:
        return None
    try:
        return parse_utc_storage(value)
    except ValueError as error:
        raise PrivacyJobCorrupt("privacy_job_timestamp_corrupt") from error


def _canonical_utc(value: datetime) -> datetime:
    return parse_utc_storage(utc_storage(value))


def _missing_ack_codes(row: Mapping[str, object]) -> tuple[PrivacyAckName, ...]:
    raw = _text(
        row,
        "missing_ack_codes",
        "privacy_job_missing_ack_codes_corrupt",
        maximum=_MISSING_ACK_MAX_BYTES,
    )
    try:
        value = parse_bounded_json_value(
            raw.encode("utf-8"),
            max_bytes=_MISSING_ACK_MAX_BYTES,
            max_depth=_MISSING_ACK_MAX_DEPTH,
            max_containers=_MISSING_ACK_MAX_CONTAINERS,
            max_structure_tokens=_MISSING_ACK_MAX_STRUCTURE_TOKENS,
        )
    except (ContractParseError, UnicodeError) as error:
        raise PrivacyJobCorrupt("privacy_job_missing_ack_codes_corrupt") from error
    if type(value) is not list:
        raise PrivacyJobCorrupt("privacy_job_missing_ack_codes_corrupt")
    codes: list[PrivacyAckName] = []
    seen: set[str] = set()
    for item in value:
        if type(item) is not str:
            raise PrivacyJobCorrupt("privacy_job_missing_ack_codes_corrupt")
        if item in seen or item not in ACK_NAME_SET:
            raise PrivacyJobCorrupt("privacy_job_missing_ack_codes_corrupt")
        seen.add(item)
        codes.append(item)
    return PrivacyComponentAckSet.from_missing(tuple(codes)).codes


def _literal(
    row: Mapping[str, object],
    key: str,
    allowed: frozenset[str],
    reason: str,
) -> str:
    value = _text(row, key, reason, maximum=64)
    if value not in allowed:
        raise PrivacyJobCorrupt(reason)
    return value


def _job_from_row(row: Mapping[str, object]) -> PrivacyPostResponseJobRow:
    turn_id = _nullable_uuid(row, "turn_id")
    source_code = _literal(
        row,
        "source_code",
        frozenset(("edge_keyword", "physical_input", "owner_console", "watchdog")),
        "privacy_job_activation_source_corrupt",
    )
    activation = PrivacyActivation(
        source=cast(PrivacyActivationSource, source_code),
        turn_id=turn_id,
    )
    state = cast(
        PrivacyJobState,
        _literal(row, "state", JOB_STATES, "privacy_job_state_corrupt"),
    )
    receipt_state = cast(
        PrivacyReceiptState,
        _literal(row, "receipt_state", RECEIPT_STATES, "privacy_job_receipt_state_corrupt"),
    )
    recovery_state = cast(
        PrivacyRecoveryState,
        _literal(row, "recovery_state", RECOVERY_STATES, "privacy_job_recovery_state_corrupt"),
    )
    return PrivacyPostResponseJobRow(
        job_id=_uuid(row, "id"),
        activation_receipt_id=_uuid(row, "activation_receipt_id"),
        authority_generation=_integer(
            row,
            "authority_generation",
            "privacy_job_generation_corrupt",
        ),
        activation=activation,
        receipt_state=receipt_state,
        local_authority_closed=_bool_int(row, "local_authority_closed"),
        edge_acknowledged=_bool_int(row, "edge_acknowledged"),
        missing_ack_codes=_missing_ack_codes(row),
        state=state,
        lease_owner=_nullable_uuid(row, "lease_owner"),
        lease_fence=_integer(row, "lease_fence", "privacy_job_integer_corrupt"),
        lease_heartbeat_at=_nullable_timestamp(row, "lease_heartbeat_at"),
        leased_until=_nullable_timestamp(row, "leased_until"),
        attempt_count=_integer(row, "attempt_count", "privacy_job_integer_corrupt"),
        transport_reconciled=_bool_int(row, "transport_reconciled"),
        transport_receipt_id=_nullable_uuid(row, "transport_receipt_id"),
        budget_reconciled=_bool_int(row, "budget_reconciled"),
        budget_receipt_id=_nullable_uuid(row, "budget_receipt_id"),
        audit_appended=_bool_int(row, "audit_appended"),
        audit_receipt_id=_nullable_uuid(row, "audit_receipt_id"),
        recovery_state=recovery_state,
        created_at=_timestamp(row, "created_at"),
        completed_at=_nullable_timestamp(row, "completed_at"),
        last_error=_nullable_text(row, "last_error", "privacy_job_last_error_corrupt", maximum=128),
    )


def _component_from_row(row: Mapping[str, object]) -> PrivacyPostResponseComponentRow:
    state = _literal(
        row,
        "state",
        frozenset(("pending", "completed")),
        "privacy_component_state_corrupt",
    )
    job_id = _uuid(row, "privacy_job_id")
    component_code = require_ack_name(
        _text(row, "component_code", "privacy_component_corrupt")
    )
    idempotency_key = _text(row, "idempotency_key", "privacy_component_corrupt", maximum=160)
    expected_key = privacy_component_idempotency_key(job_id, component_code)
    if not hmac.compare_digest(idempotency_key, expected_key):
        raise PrivacyJobCorrupt("privacy_component_idempotency_key_corrupt")
    return PrivacyPostResponseComponentRow(
        job_id=job_id,
        component_code=component_code,
        idempotency_key=idempotency_key,
        state=cast(PrivacyComponentState, state),
        downstream_receipt_id=_nullable_uuid(row, "downstream_receipt_id"),
        completed_at=_nullable_timestamp(row, "completed_at"),
        last_error=_nullable_text(
            row,
            "last_error",
            "privacy_component_corrupt",
            maximum=128,
        ),
    )


def _component_sort_key(component: PrivacyPostResponseComponentRow) -> int:
    return ACK_NAMES.index(component.component_code)


def _components_exactly_completed(
    components: tuple[PrivacyPostResponseComponentRow, ...],
    expected_codes: tuple[PrivacyAckName, ...],
) -> bool:
    return (
        tuple(component.component_code for component in components) == expected_codes
        and all(component.state == "completed" for component in components)
    )


def _components_for_job(
    rows: tuple[dict[str, object], ...],
) -> tuple[PrivacyPostResponseComponentRow, ...]:
    return tuple(
        sorted(
            (_component_from_row(row) for row in rows),
            key=_component_sort_key,
        )
    )


def _missing_ack_json(codes: tuple[PrivacyAckName, ...]) -> str:
    canonical = PrivacyComponentAckSet.from_missing(codes).codes
    return json.dumps(list(canonical), ensure_ascii=True, separators=(",", ":"))


def _draft_matches_row(
    draft: PrivacyPostResponseJobDraft,
    row: PrivacyPostResponseJobRow,
) -> bool:
    return (
        row.job_id == draft.job_id
        and row.activation_receipt_id == draft.activation_receipt_id
        and row.authority_generation == draft.authority_generation
        and row.activation == draft.activation
        and row.receipt_state == draft.receipt_state
        and row.local_authority_closed == draft.local_authority_closed
        and row.edge_acknowledged == draft.edge_acknowledged
        and row.missing_ack_codes == draft.missing_ack_codes
        and row.recovery_state == draft.recovery_state
        and row.created_at == draft.created_at.astimezone(UTC)
    )


def _insert_job(transaction: UnitOfWorkProtocol, draft: PrivacyPostResponseJobDraft) -> int:
    return transaction.exec_driver_sql(
        "INSERT INTO privacy_post_response_jobs "
        "(id,activation_receipt_id,authority_generation,source_code,turn_id,"
        "receipt_state,local_authority_closed,edge_acknowledged,missing_ack_codes,state,"
        "lease_owner,lease_fence,lease_heartbeat_at,leased_until,attempt_count,"
        "transport_reconciled,transport_receipt_id,budget_reconciled,budget_receipt_id,"
        "audit_appended,audit_receipt_id,recovery_state,created_at,completed_at,last_error) "
        "VALUES (?,?,?,?,?,?,?,?,?,'pending',NULL,0,NULL,NULL,0,0,NULL,0,NULL,0,"
        "NULL,?,?,NULL,NULL) "
        "ON CONFLICT(activation_receipt_id) DO NOTHING",
        (
            str(draft.job_id),
            str(draft.activation_receipt_id),
            draft.authority_generation,
            draft.activation.source,
            None if draft.activation.turn_id is None else str(draft.activation.turn_id),
            draft.receipt_state,
            1 if draft.local_authority_closed else 0,
            1 if draft.edge_acknowledged else 0,
            _missing_ack_json(draft.missing_ack_codes),
            draft.recovery_state,
            utc_storage(draft.created_at),
        ),
    ).rowcount


def _insert_component(
    transaction: UnitOfWorkProtocol,
    draft: PrivacyPostResponseJobDraft,
    component_code: PrivacyAckName,
) -> int:
    return transaction.exec_driver_sql(
        "INSERT INTO privacy_post_response_component_jobs "
        "(privacy_job_id,component_code,idempotency_key,state,downstream_receipt_id,"
        "completed_at,last_error) VALUES (?,?,?,'pending',NULL,NULL,NULL) "
        "ON CONFLICT(idempotency_key) DO NOTHING",
        (
            str(draft.job_id),
            component_code,
            privacy_component_idempotency_key(draft.job_id, component_code),
        ),
    ).rowcount


def _select_job_by_id(
    transaction: UnitOfWorkProtocol,
    job_id: UUID,
) -> dict[str, object] | None:
    return _row_dict(
        transaction.exec_driver_sql(
            "SELECT * FROM privacy_post_response_jobs WHERE id=?",
            (str(job_id),),
        ).fetchone()
    )


def _select_job_by_receipt(
    transaction: UnitOfWorkProtocol,
    activation_receipt_id: UUID,
) -> dict[str, object] | None:
    return _row_dict(
        transaction.exec_driver_sql(
            "SELECT * FROM privacy_post_response_jobs WHERE activation_receipt_id=?",
            (str(activation_receipt_id),),
        ).fetchone()
    )


def _select_component_by_key(
    transaction: UnitOfWorkProtocol,
    idempotency_key: str,
) -> dict[str, object] | None:
    return _row_dict(
        transaction.exec_driver_sql(
            "SELECT * FROM privacy_post_response_component_jobs WHERE idempotency_key=?",
            (idempotency_key,),
        ).fetchone()
    )


def _select_component_by_pair(
    transaction: UnitOfWorkProtocol,
    job_id: UUID,
    component_code: PrivacyAckName,
) -> dict[str, object] | None:
    return _row_dict(
        transaction.exec_driver_sql(
            "SELECT * FROM privacy_post_response_component_jobs "
            "WHERE privacy_job_id=? AND component_code=?",
            (str(job_id), component_code),
        ).fetchone()
    )


def _select_components_by_job(
    transaction: UnitOfWorkProtocol,
    job_id: UUID,
) -> tuple[dict[str, object], ...]:
    rows = transaction.exec_driver_sql(
        "SELECT * FROM privacy_post_response_component_jobs WHERE privacy_job_id=?",
        (str(job_id),),
    ).fetchall()
    return _row_dicts(tuple(rows))


def _mark_corrupt(
    transaction: UnitOfWorkProtocol,
    raw_job_id: object,
    reason: str,
) -> int:
    return transaction.exec_driver_sql(
        "UPDATE privacy_post_response_jobs "
        "SET state='failed_corrupt',lease_owner=NULL,lease_heartbeat_at=NULL,"
        "leased_until=NULL,completed_at=NULL,last_error=? "
        "WHERE id=? AND state!='failed_corrupt'",
        (reason[:128], raw_job_id),
    ).rowcount


def _claim_is_live(
    transaction: UnitOfWorkProtocol,
    claim: PrivacyPostResponseJobClaim,
    now: datetime,
) -> bool:
    count = transaction.exec_driver_sql(
        "SELECT count(*) FROM privacy_post_response_jobs "
        "WHERE id=? AND state='processing' AND lease_owner=? AND lease_fence=? "
        "AND leased_until>?",
        (
            str(claim.job.job_id),
            str(claim.owner),
            claim.fence,
            utc_storage(now),
        ),
    ).scalar_one()
    if type(count) is not int:
        raise PrivacyJobCorrupt("privacy_job_count_corrupt")
    return count == 1


def _require_claim(claim: PrivacyPostResponseJobClaim) -> None:
    if type(claim) is not PrivacyPostResponseJobClaim:
        raise TypeError("privacy job claim must be exact")


def _require_uuid_value(value: object, reason: str) -> UUID:
    if type(value) is not UUID:
        raise TypeError(reason)
    return value


def _effect_receipt(
    job: PrivacyPostResponseJobRow,
    effect_name: PrivacyEffectName,
) -> UUID | None:
    if effect_name == "transport":
        return job.transport_receipt_id
    if effect_name == "budget":
        return job.budget_receipt_id
    return job.audit_receipt_id


async def _rollback(uow: AsyncUnitOfWorkProtocol) -> None:
    await uow.rollback()


async def _quarantine_corrupt_job(
    uow: AsyncUnitOfWorkProtocol,
    raw_job_id: object,
    error: PrivacyJobCorrupt,
) -> None:
    reason = str(error)
    storage_job_id = str(raw_job_id) if type(raw_job_id) is UUID else raw_job_id
    await uow.run_sync(
        lambda transaction: _mark_corrupt(transaction, storage_job_id, reason)
    )


class PrivacyPostResponseJobRepository:
    """Async SQLCipher privacy post-response queue repository."""

    def __init__(self, uow_factory: AsyncUnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def insert_once(
        self,
        draft: PrivacyPostResponseJobDraft,
    ) -> PrivacyPostResponseJobRow:
        if type(draft) is not PrivacyPostResponseJobDraft:
            raise TypeError("privacy job draft must be exact")
        committed = False
        async with self._uow_factory() as uow:
            try:
                try:
                    await uow.run_sync(lambda transaction: _insert_job(transaction, draft))
                except IntegrityError as error:
                    raise PrivacyJobCollision("privacy_job_activation_receipt_collision") from error
                row = await uow.run_sync(
                    lambda transaction: _select_job_by_receipt(
                        transaction,
                        draft.activation_receipt_id,
                    )
                )
                if row is None:
                    raise PrivacyJobCollision("privacy_job_activation_receipt_collision")
                try:
                    job = _job_from_row(row)
                except PrivacyJobCorrupt as error:
                    await _quarantine_corrupt_job(uow, row.get("id"), error)
                    await uow.commit()
                    committed = True
                    raise
                if not _draft_matches_row(draft, job):
                    raise PrivacyJobCollision("privacy_job_activation_receipt_collision")
                for component_code in draft.missing_ack_codes:
                    key = privacy_component_idempotency_key(draft.job_id, component_code)

                    def insert_current_component(
                        transaction: UnitOfWorkProtocol,
                        code: PrivacyAckName = component_code,
                    ) -> int:
                        return _insert_component(transaction, draft, code)

                    try:
                        await uow.run_sync(insert_current_component)
                    except IntegrityError as error:
                        raise PrivacyJobCollision("privacy_job_component_key_collision") from error

                    def select_current_component(
                        transaction: UnitOfWorkProtocol,
                        component_key: str = key,
                    ) -> dict[str, object] | None:
                        return _select_component_by_key(transaction, component_key)

                    component_row = await uow.run_sync(
                        select_current_component
                    )
                    if component_row is None:
                        raise PrivacyJobCollision("privacy_job_component_key_collision")
                    if (
                        component_row.get("privacy_job_id") != str(draft.job_id)
                        or component_row.get("component_code") != component_code
                    ):
                        raise PrivacyJobCollision("privacy_job_component_key_collision")
                    component = _component_from_row(component_row)
                    if (
                        component.job_id != draft.job_id
                        or component.component_code != component_code
                        or not hmac.compare_digest(component.idempotency_key, key)
                    ):
                        raise PrivacyJobCollision("privacy_job_component_key_collision")
                try:
                    components = _components_for_job(
                        await uow.run_sync(
                            lambda transaction: _select_components_by_job(
                                transaction,
                                draft.job_id,
                            )
                        )
                    )
                except PrivacyJobCorrupt as error:
                    await _quarantine_corrupt_job(uow, draft.job_id, error)
                    await uow.commit()
                    committed = True
                    raise
                component_codes = tuple(
                    component.component_code for component in components
                )
                if component_codes != draft.missing_ack_codes:
                    raise PrivacyJobCollision("privacy_job_component_set_collision")
                await uow.commit()
                committed = True
                return replace(job, activation=draft.activation)
            except BaseException:
                if not committed:
                    await _rollback(uow)
                raise
        raise AssertionError("unreachable")

    async def load(self, job_id: UUID) -> PrivacyPostResponseJobRow | None:
        _require_uuid_value(job_id, "privacy job id must be exact UUID")
        async with self._uow_factory() as uow:
            row = await uow.run_sync(
                lambda transaction: _select_job_by_id(transaction, job_id)
            )
            if row is None:
                await uow.rollback()
                return None
            try:
                job = _job_from_row(row)
                _components_for_job(
                    await uow.run_sync(
                        lambda transaction: _select_components_by_job(transaction, job.job_id)
                    )
                )
            except PrivacyJobCorrupt as error:
                await _quarantine_corrupt_job(uow, row.get("id"), error)
                await uow.commit()
                raise
            await uow.rollback()
            return job
        raise AssertionError("unreachable")

    async def load_by_receipt(
        self,
        activation_receipt_id: UUID,
    ) -> PrivacyPostResponseJobRow | None:
        _require_uuid_value(
            activation_receipt_id,
            "privacy activation receipt id must be exact UUID",
        )
        async with self._uow_factory() as uow:
            row = await uow.run_sync(
                lambda transaction: _select_job_by_receipt(
                    transaction,
                    activation_receipt_id,
                )
            )
            if row is None:
                await uow.rollback()
                return None
            try:
                job = _job_from_row(row)
                _components_for_job(
                    await uow.run_sync(
                        lambda transaction: _select_components_by_job(transaction, job.job_id)
                    )
                )
            except PrivacyJobCorrupt as error:
                await _quarantine_corrupt_job(uow, row.get("id"), error)
                await uow.commit()
                raise
            await uow.rollback()
            return job
        raise AssertionError("unreachable")

    async def claim_next(self, now: datetime) -> PrivacyPostResponseJobClaim | None:
        now_utc = _canonical_utc(now)
        lease_owner = uuid4()
        leased_until = now_utc + timedelta(seconds=_LEASE_SECONDS)
        committed = False
        async with self._uow_factory() as uow:
            try:
                row = await uow.run_sync(
                    lambda transaction: _row_dict(
                        transaction.exec_driver_sql(
                            "UPDATE privacy_post_response_jobs "
                            "SET state='processing',lease_owner=?,lease_fence=lease_fence+1,"
                            "lease_heartbeat_at=?,leased_until=?,attempt_count=attempt_count+1,"
                            "last_error=NULL "
                            "WHERE id=(SELECT id FROM privacy_post_response_jobs "
                            "WHERE state='pending' ORDER BY created_at,id LIMIT 1) "
                            "RETURNING *",
                            (
                                str(lease_owner),
                                utc_storage(now_utc),
                                utc_storage(leased_until),
                            ),
                        ).fetchone()
                    )
                )
                if row is None:
                    await uow.rollback()
                    committed = True
                    return None
                try:
                    job = _job_from_row(row)
                except PrivacyJobCorrupt as error:
                    reason = str(error)
                    await uow.run_sync(
                        lambda transaction: _mark_corrupt(transaction, row.get("id"), reason)
                    )
                    await uow.commit()
                    committed = True
                    raise
                await uow.commit()
                committed = True
                return PrivacyPostResponseJobClaim(
                    job=job,
                    owner=lease_owner,
                    fence=job.lease_fence,
                    leased_until=leased_until,
                )
            except BaseException:
                if not committed:
                    await _rollback(uow)
                raise
        raise AssertionError("unreachable")

    async def recover_stale(self, now: datetime) -> int:
        now_utc = _canonical_utc(now)
        async with self._uow_factory() as uow:
            try:
                changed = await uow.run_sync(
                    lambda transaction: transaction.exec_driver_sql(
                        "UPDATE privacy_post_response_jobs "
                        "SET state='pending',lease_owner=NULL,lease_heartbeat_at=NULL,"
                        "leased_until=NULL,last_error='stale_lease_recovered' "
                        "WHERE state='processing' AND leased_until<=?",
                        (utc_storage(now_utc),),
                    ).rowcount
                )
                await uow.commit()
                return int(changed)
            except BaseException:
                await _rollback(uow)
                raise
        raise AssertionError("unreachable")

    async def renew(self, claim: PrivacyPostResponseJobClaim, now: datetime) -> bool:
        _require_claim(claim)
        now_utc = _canonical_utc(now)
        leased_until = now_utc + timedelta(seconds=_LEASE_SECONDS)
        async with self._uow_factory() as uow:
            try:
                changed = await uow.run_sync(
                    lambda transaction: transaction.exec_driver_sql(
                        "UPDATE privacy_post_response_jobs "
                        "SET lease_heartbeat_at=?,leased_until=? "
                        "WHERE id=? AND state='processing' AND lease_owner=? AND lease_fence=? "
                        "AND leased_until>?",
                        (
                            utc_storage(now_utc),
                            utc_storage(leased_until),
                            str(claim.job.job_id),
                            str(claim.owner),
                            claim.fence,
                            utc_storage(now_utc),
                        ),
                    ).rowcount
                )
                await uow.commit()
                return changed == 1
            except BaseException:
                await _rollback(uow)
                raise
        raise AssertionError("unreachable")

    async def pending_components(
        self,
        claim: PrivacyPostResponseJobClaim,
        now: datetime,
    ) -> tuple[PrivacyPostResponseComponentRow, ...]:
        _require_claim(claim)
        now_utc = _canonical_utc(now)
        committed = False
        async with self._uow_factory() as uow:
            try:
                live = await uow.run_sync(
                    lambda transaction: _claim_is_live(transaction, claim, now_utc)
                )
                if not live:
                    raise PrivacyJobLeaseLost("privacy_job_claim_lost")
                rows = await uow.run_sync(
                    lambda transaction: tuple(
                        _row_dict(row) or {}
                        for row in transaction.exec_driver_sql(
                            "SELECT * FROM privacy_post_response_component_jobs "
                            "WHERE privacy_job_id=? AND state='pending'",
                            (str(claim.job.job_id),),
                        ).fetchall()
                    )
                )
                try:
                    components = tuple(
                        sorted(
                            (_component_from_row(row) for row in rows),
                            key=_component_sort_key,
                        )
                    )
                except PrivacyJobCorrupt as error:
                    await _quarantine_corrupt_job(uow, claim.job.job_id, error)
                    await uow.commit()
                    committed = True
                    raise
                await uow.rollback()
                committed = True
                return components
            except BaseException:
                if not committed:
                    await _rollback(uow)
                raise
        raise AssertionError("unreachable")

    async def mark_component_once(
        self,
        claim: PrivacyPostResponseJobClaim,
        receipt: PrivacyComponentAckReceipt,
        now: datetime,
    ) -> PrivacyPostResponseComponentRow:
        _require_claim(claim)
        if type(receipt) is not PrivacyComponentAckReceipt:
            raise TypeError("privacy component ack receipt must be exact")
        downstream_receipt_id = _require_uuid_value(
            receipt.downstream_receipt_id,
            "privacy downstream receipt id must be exact UUID",
        )
        if (
            receipt.job_id != claim.job.job_id
            or receipt.authority_generation != claim.job.authority_generation
        ):
            raise PermissionError("privacy_component_receipt_scope_mismatch")
        now_utc = _canonical_utc(now)
        component_code = require_ack_name(receipt.component_code)
        committed = False
        async with self._uow_factory() as uow:
            try:
                component_row = await uow.run_sync(
                    lambda transaction: _select_component_by_pair(
                        transaction,
                        claim.job.job_id,
                        component_code,
                    )
                )
                if component_row is None:
                    raise PermissionError("privacy_component_receipt_scope_mismatch")
                try:
                    component = _component_from_row(component_row)
                except PrivacyJobCorrupt as error:
                    await _quarantine_corrupt_job(uow, claim.job.job_id, error)
                    await uow.commit()
                    committed = True
                    raise
                if not hmac.compare_digest(component.idempotency_key, receipt.idempotency_key):
                    raise PermissionError("privacy_component_receipt_scope_mismatch")
                if component.state == "completed":
                    live = await uow.run_sync(
                        lambda transaction: _claim_is_live(transaction, claim, now_utc)
                    )
                    if not live:
                        raise PrivacyJobLeaseLost("privacy_job_claim_lost")
                    if component.downstream_receipt_id != downstream_receipt_id:
                        raise PrivacyJobCollision("privacy_component_receipt_collision")
                    await uow.rollback()
                    committed = True
                    return component
                changed = await uow.run_sync(
                    lambda transaction: transaction.exec_driver_sql(
                        "UPDATE privacy_post_response_component_jobs "
                        "SET state='completed',downstream_receipt_id=?,completed_at=?,"
                        "last_error=NULL "
                        "WHERE privacy_job_id=? AND component_code=? AND state='pending' "
                        "AND EXISTS (SELECT 1 FROM privacy_post_response_jobs "
                        "WHERE id=? AND state='processing' AND lease_owner=? "
                        "AND lease_fence=? AND leased_until>?)",
                        (
                            str(downstream_receipt_id),
                            utc_storage(now_utc),
                            str(claim.job.job_id),
                            component_code,
                            str(claim.job.job_id),
                            str(claim.owner),
                            claim.fence,
                            utc_storage(now_utc),
                        ),
                    ).rowcount
                )
                if changed != 1:
                    live = await uow.run_sync(
                        lambda transaction: _claim_is_live(transaction, claim, now_utc)
                    )
                    if not live:
                        raise PrivacyJobLeaseLost("privacy_job_claim_lost")
                    raise PrivacyJobCollision("privacy_component_receipt_collision")
                updated = await uow.run_sync(
                    lambda transaction: _select_component_by_pair(
                        transaction,
                        claim.job.job_id,
                        component_code,
                    )
                )
                if updated is None:
                    raise PrivacyJobLeaseLost("privacy_job_claim_lost")
                result = _component_from_row(updated)
                await uow.commit()
                committed = True
                return result
            except BaseException:
                if not committed:
                    await _rollback(uow)
                raise
        raise AssertionError("unreachable")

    async def mark_effect_once(
        self,
        claim: PrivacyPostResponseJobClaim,
        receipt: PrivacyPostResponseEffectReceipt,
        now: datetime,
    ) -> PrivacyPostResponseJobRow:
        _require_claim(claim)
        if type(receipt) is not PrivacyPostResponseEffectReceipt:
            raise TypeError("privacy effect receipt must be exact")
        receipt_id = _require_uuid_value(
            receipt.downstream_receipt_id,
            "privacy effect receipt id must be exact UUID",
        )
        if (
            receipt.job_id != claim.job.job_id
            or receipt.authority_generation != claim.job.authority_generation
        ):
            raise PermissionError("privacy_job_effect_receipt_scope_mismatch")
        now_utc = _canonical_utc(now)
        effect = require_effect_name(receipt.effect_name)
        expected_key = privacy_effect_idempotency_key(claim.job.job_id, effect)
        if type(receipt.idempotency_key) is not str or not hmac.compare_digest(
            receipt.idempotency_key,
            expected_key,
        ):
            raise PermissionError("privacy_job_effect_receipt_scope_mismatch")
        reconciled_column, receipt_column = _EFFECT_COLUMNS[effect]
        committed = False
        async with self._uow_factory() as uow:
            try:
                current_row = await uow.run_sync(
                    lambda transaction: _select_job_by_id(transaction, claim.job.job_id)
                )
                if current_row is None:
                    raise PrivacyJobLeaseLost("privacy_job_claim_lost")
                current = _job_from_row(current_row)
                current_receipt = _effect_receipt(current, effect)
                if current_receipt is not None:
                    live = await uow.run_sync(
                        lambda transaction: _claim_is_live(transaction, claim, now_utc)
                    )
                    if not live:
                        raise PrivacyJobLeaseLost("privacy_job_claim_lost")
                    if current_receipt != receipt_id:
                        raise PrivacyJobCollision("privacy_job_effect_receipt_collision")
                    await uow.rollback()
                    committed = True
                    return current
                changed = await uow.run_sync(
                    lambda transaction: transaction.exec_driver_sql(
                        f"UPDATE privacy_post_response_jobs "
                        f"SET {reconciled_column}=1,{receipt_column}=? "
                        "WHERE id=? AND state='processing' AND lease_owner=? "
                        "AND lease_fence=? AND leased_until>?",
                        (
                            str(receipt_id),
                            str(claim.job.job_id),
                            str(claim.owner),
                            claim.fence,
                            utc_storage(now_utc),
                        ),
                    ).rowcount
                )
                if changed != 1:
                    raise PrivacyJobLeaseLost("privacy_job_claim_lost")
                updated = await uow.run_sync(
                    lambda transaction: _select_job_by_id(transaction, claim.job.job_id)
                )
                if updated is None:
                    raise PrivacyJobLeaseLost("privacy_job_claim_lost")
                result = _job_from_row(updated)
                await uow.commit()
                committed = True
                return result
            except BaseException:
                if not committed:
                    await _rollback(uow)
                raise
        raise AssertionError("unreachable")

    async def complete(
        self,
        claim: PrivacyPostResponseJobClaim,
        now: datetime,
    ) -> PrivacyPostResponseJobRow:
        _require_claim(claim)
        now_utc = _canonical_utc(now)
        committed = False
        async with self._uow_factory() as uow:
            try:
                live = await uow.run_sync(
                    lambda transaction: _claim_is_live(transaction, claim, now_utc)
                )
                if not live:
                    raise PrivacyJobLeaseLost("privacy_job_claim_lost")
                row = await uow.run_sync(
                    lambda transaction: _select_job_by_id(transaction, claim.job.job_id)
                )
                if row is None:
                    raise PrivacyJobLeaseLost("privacy_job_claim_lost")
                try:
                    job = _job_from_row(row)
                    components = _components_for_job(
                        await uow.run_sync(
                            lambda transaction: _select_components_by_job(
                                transaction,
                                claim.job.job_id,
                            )
                        )
                    )
                except PrivacyJobCorrupt as error:
                    await _quarantine_corrupt_job(uow, claim.job.job_id, error)
                    await uow.commit()
                    committed = True
                    raise
                pending_count = await uow.run_sync(
                    lambda transaction: transaction.exec_driver_sql(
                        "SELECT count(*) FROM privacy_post_response_component_jobs "
                        "WHERE privacy_job_id=? AND state!='completed'",
                        (str(claim.job.job_id),),
                    ).scalar_one()
                )
                if type(pending_count) is not int:
                    raise PrivacyJobCorrupt("privacy_job_count_corrupt")
                if (
                    not job.transport_reconciled
                    or not job.budget_reconciled
                    or not job.audit_appended
                    or pending_count != 0
                    or not _components_exactly_completed(components, job.missing_ack_codes)
                ):
                    raise RuntimeError("privacy_job_completion_incomplete")
                changed = await uow.run_sync(
                    lambda transaction: transaction.exec_driver_sql(
                        "UPDATE privacy_post_response_jobs "
                        "SET state='completed',lease_owner=NULL,lease_heartbeat_at=NULL,"
                        "leased_until=NULL,completed_at=?,last_error=NULL "
                        "WHERE id=? AND state='processing' AND lease_owner=? "
                        "AND lease_fence=? AND leased_until>? AND transport_reconciled=1 "
                        "AND budget_reconciled=1 AND audit_appended=1 "
                        "AND NOT EXISTS (SELECT 1 FROM privacy_post_response_component_jobs "
                        "WHERE privacy_job_id=? AND state!='completed') "
                        "AND (SELECT count(*) FROM privacy_post_response_component_jobs "
                        "WHERE privacy_job_id=?)=?",
                        (
                            utc_storage(now_utc),
                            str(claim.job.job_id),
                            str(claim.owner),
                            claim.fence,
                            utc_storage(now_utc),
                            str(claim.job.job_id),
                            str(claim.job.job_id),
                            len(job.missing_ack_codes),
                        ),
                    ).rowcount
                )
                if changed != 1:
                    raise PrivacyJobLeaseLost("privacy_job_claim_lost")
                updated = await uow.run_sync(
                    lambda transaction: _select_job_by_id(transaction, claim.job.job_id)
                )
                if updated is None:
                    raise PrivacyJobLeaseLost("privacy_job_claim_lost")
                result = _job_from_row(updated)
                await uow.commit()
                committed = True
                return result
            except BaseException:
                if not committed:
                    await _rollback(uow)
                raise
        raise AssertionError("unreachable")

    async def retry_pending(
        self,
        claim: PrivacyPostResponseJobClaim,
        reason_code: str,
        now: datetime,
    ) -> None:
        _require_claim(claim)
        if type(reason_code) is not str or not 1 <= len(reason_code) <= 128:
            raise ValueError("privacy retry reason must be 1..128 characters")
        now_utc = _canonical_utc(now)
        async with self._uow_factory() as uow:
            try:
                changed = await uow.run_sync(
                    lambda transaction: transaction.exec_driver_sql(
                        "UPDATE privacy_post_response_jobs "
                        "SET state='pending',lease_owner=NULL,lease_heartbeat_at=NULL,"
                        "leased_until=NULL,last_error=? "
                        "WHERE id=? AND state='processing' AND lease_owner=? "
                        "AND lease_fence=? AND leased_until>?",
                        (
                            reason_code,
                            str(claim.job.job_id),
                            str(claim.owner),
                            claim.fence,
                            utc_storage(now_utc),
                        ),
                    ).rowcount
                )
                if changed != 1:
                    raise PrivacyJobLeaseLost("privacy_job_claim_lost")
                await uow.commit()
            except BaseException:
                await _rollback(uow)
                raise

    async def outstanding(
        self,
        now: datetime,
    ) -> tuple[PrivacyPostResponseOutstandingJob, ...]:
        now_utc = _canonical_utc(now)
        committed = False
        async with self._uow_factory() as uow:
            try:
                rows = await uow.run_sync(
                    lambda transaction: tuple(
                        _row_dict(row) or {}
                        for row in transaction.exec_driver_sql(
                            "SELECT * FROM privacy_post_response_jobs "
                            "WHERE state!='completed' ORDER BY created_at,id"
                        ).fetchall()
                    )
                )
                result: list[PrivacyPostResponseOutstandingJob] = []
                corrupted = False
                for row in rows:
                    raw_job_id = str(row.get("id"))
                    try:
                        job = _job_from_row(row)
                    except PrivacyJobCorrupt as error:
                        existing_error = row.get("last_error")
                        reason = (
                            existing_error
                            if row.get("state") == "failed_corrupt" and type(existing_error) is str
                            else str(error)
                        )
                        raw_row_id = row.get("id")

                        def mark_current_corrupt(
                            transaction: UnitOfWorkProtocol,
                            raw: object = raw_row_id,
                            failure: str = reason,
                        ) -> int:
                            return _mark_corrupt(transaction, raw, failure)

                        await uow.run_sync(mark_current_corrupt)
                        corrupted = True
                        result.append(
                            PrivacyPostResponseOutstandingJob(
                                raw_job_id=raw_job_id,
                                job_id=_try_uuid(row.get("id")),
                                activation_receipt_id=_try_uuid(row.get("activation_receipt_id")),
                                state="failed_corrupt",
                                lease_unexpired=False,
                                last_error=reason,
                            )
                        )
                        continue
                    result.append(
                        PrivacyPostResponseOutstandingJob(
                            raw_job_id=str(job.job_id),
                            job_id=job.job_id,
                            activation_receipt_id=job.activation_receipt_id,
                            state=job.state,
                            lease_unexpired=job.leased_until is not None
                            and job.leased_until > now_utc,
                            last_error=job.last_error,
                        )
                    )
                if corrupted:
                    await uow.commit()
                    committed = True
                else:
                    await uow.rollback()
                    committed = True
                return tuple(result)
            except BaseException:
                if not committed:
                    await _rollback(uow)
                raise
        raise AssertionError("unreachable")

    async def has_outstanding_jobs(self, now: datetime) -> bool:
        return bool(await self.outstanding(now))


__all__ = [
    "PrivacyJobCollision",
    "PrivacyJobCorrupt",
    "PrivacyJobLeaseLost",
    "PrivacyPostResponseJobRepository",
]
