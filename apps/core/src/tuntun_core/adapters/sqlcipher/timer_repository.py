from __future__ import annotations

import base64
import binascii
import hmac
from datetime import datetime
from typing import Literal, overload
from uuid import UUID, uuid4

from tuntun_contracts.base import Commitment
from tuntun_core.domain.timer import TimerCancel, TimerCreate, TimerView, new_timer
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_SELECT = (
    "timer_id,household_id,session_id,subject_id,created_at,due_at,duration_seconds,"
    "state,version,claim_id,claimed_at,announcement_receipt_id,terminal_at,"
    "create_idempotency_key,label_hmac_key_id,label_hmac_b64,cancel_idempotency_key"
)
_CLAIM_LIMIT = 64
_RECOVERY_LIMIT = 64


@overload
def _uuid(value: object, *, nullable: Literal[False] = False) -> UUID: ...


@overload
def _uuid(value: object, *, nullable: Literal[True]) -> UUID | None: ...


def _uuid(value: object, *, nullable: bool = False) -> UUID | None:
    if value is None and nullable:
        return None
    if type(value) is not str:
        raise ValueError("timer storage row invalid")
    try:
        parsed = UUID(value)
    except ValueError:
        raise ValueError("timer storage row invalid") from None
    if str(parsed) != value:
        raise ValueError("timer storage row invalid")
    return parsed


def _text(value: object) -> str:
    if type(value) is not str:
        raise ValueError("timer storage row invalid")
    return value


def _integer(value: object) -> int:
    if type(value) is not int:
        raise ValueError("timer storage row invalid")
    return value


def _commitment_text(value: object) -> str:
    text = _text(value)
    try:
        decoded = base64.b64decode(text, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError("timer storage row invalid") from None
    if len(decoded) != 32 or base64.b64encode(decoded).decode("ascii") != text:
        raise ValueError("timer storage row invalid")
    return text


def _view(row: object) -> TimerView:
    if row is None or not isinstance(row, tuple) or len(row) != 17:
        raise ValueError("timer storage row invalid")
    (
        timer_id,
        household_id,
        session_id,
        subject_id,
        created_at,
        due_at,
        duration_seconds,
        state,
        version,
        claim_id,
        claimed_at,
        announcement_receipt_id,
        terminal_at,
        _create_idempotency_key,
        _label_hmac_key_id,
        _label_hmac_b64,
        _cancel_idempotency_key,
    ) = row
    return TimerView(
        timer_id=_uuid(timer_id),
        household_id=_uuid(household_id),
        session_id=_uuid(session_id),
        subject_id=_uuid(subject_id, nullable=True),
        created_at=parse_utc_storage(_text(created_at)),
        due_at=parse_utc_storage(_text(due_at)),
        duration_seconds=_integer(duration_seconds),
        state=_text(state),  # type: ignore[arg-type]
        version=_integer(version),
        claim_id=_uuid(claim_id, nullable=True),
        claimed_at=None if claimed_at is None else parse_utc_storage(_text(claimed_at)),
        announcement_receipt_id=_uuid(announcement_receipt_id, nullable=True),
        terminal_at=None if terminal_at is None else parse_utc_storage(_text(terminal_at)),
    )


def _row(db: UnitOfWorkProtocol, timer_id: UUID) -> tuple[object, ...] | None:
    result = db.exec_driver_sql(
        f"SELECT {_SELECT} FROM timers WHERE timer_id=?",
        (str(timer_id),),
    ).fetchone()
    return None if result is None else tuple(result)


def _require_create_scope(
    db: UnitOfWorkProtocol,
    request: TimerCreate,
) -> None:
    _require_session_scope(db, request.household_id, request.session_id, request.subject_id)
    if request.subject_id is None:
        return
    subject = db.exec_driver_sql(
        "SELECT 1 FROM subjects WHERE id=? AND household_id=? AND active=1 AND revoked_at IS NULL",
        (str(request.subject_id), str(request.household_id)),
    ).fetchone()
    if subject is None:
        raise PermissionError("timer_scope_not_available")


def _require_cancel_scope(
    db: UnitOfWorkProtocol,
    request: TimerCancel,
) -> None:
    _require_session_scope(db, request.household_id, request.session_id, request.subject_id)
    if request.subject_id is None:
        return
    subject = db.exec_driver_sql(
        "SELECT 1 FROM subjects WHERE id=? AND household_id=? AND active=1 AND revoked_at IS NULL",
        (str(request.subject_id), str(request.household_id)),
    ).fetchone()
    if subject is None:
        raise PermissionError("timer_scope_not_available")


def _require_session_scope(
    db: UnitOfWorkProtocol,
    household_id: UUID,
    session_id: UUID,
    subject_id: UUID | None,
) -> None:
    if subject_id is None:
        session = db.exec_driver_sql(
            "SELECT 1 FROM sessions WHERE id=? AND household_id=? AND state='active' "
            "AND closed_at IS NULL AND speaker_subject_id IS NULL",
            (str(session_id), str(household_id)),
        ).fetchone()
    else:
        session = db.exec_driver_sql(
            "SELECT 1 FROM sessions WHERE id=? AND household_id=? AND state='active' "
            "AND closed_at IS NULL AND speaker_subject_id=?",
            (str(session_id), str(household_id), str(subject_id)),
        ).fetchone()
    if session is None:
        raise PermissionError("timer_scope_not_available")


class SqlTimerRepository:
    def create(
        self,
        db: UnitOfWorkProtocol,
        request: TimerCreate,
        now: datetime,
        label_commitment: Commitment,
    ) -> tuple[TimerView, bool]:
        timer = new_timer(request, now)
        _require_create_scope(db, request)
        inserted = db.exec_driver_sql(
            "INSERT OR IGNORE INTO timers("
            "timer_id,household_id,session_id,subject_id,create_idempotency_key,"
            "duration_seconds,label_hmac_key_id,label_hmac_b64,created_at,due_at,state,version,"
            "claim_id,claimed_at,announcement_receipt_id,terminal_at,cancel_idempotency_key) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,'scheduled',1,NULL,NULL,NULL,NULL,NULL)",
            (
                str(request.timer_id),
                str(request.household_id),
                str(request.session_id),
                None if request.subject_id is None else str(request.subject_id),
                str(request.idempotency_key),
                request.duration_seconds,
                label_commitment.key_id,
                label_commitment.value_b64,
                utc_storage(timer.created_at),
                utc_storage(timer.due_at),
            ),
        )
        if inserted.rowcount == 1:
            return timer, True
        prior = db.exec_driver_sql(
            f"SELECT {_SELECT} FROM timers WHERE household_id=? AND create_idempotency_key=?",
            (str(request.household_id), str(request.idempotency_key)),
        ).fetchone()
        if prior is None:
            raise PermissionError("timer_idempotency_conflict")
        values = tuple(prior)
        stored = _view(values)
        static_matches = (
            stored.timer_id == request.timer_id
            and stored.household_id == request.household_id
            and stored.session_id == request.session_id
            and stored.subject_id == request.subject_id
            and stored.duration_seconds == request.duration_seconds
            and _text(values[14]) == label_commitment.key_id
            and hmac.compare_digest(
                _commitment_text(values[15]).encode("ascii"),
                label_commitment.value_b64.encode("ascii"),
            )
        )
        if not static_matches:
            raise PermissionError("timer_idempotency_conflict")
        return stored, False

    def cancel(
        self,
        db: UnitOfWorkProtocol,
        request: TimerCancel,
        now: datetime,
    ) -> tuple[TimerView, bool]:
        _require_cancel_scope(db, request)
        raw = _row(db, request.timer_id)
        if raw is None:
            raise PermissionError("timer_not_available")
        current = _view(raw)
        if current.household_id != request.household_id or current.subject_id != request.subject_id:
            raise PermissionError("timer_not_available")
        stored_cancel_key = _uuid(raw[16], nullable=True)
        if current.state == "cancelled":
            if stored_cancel_key == request.idempotency_key:
                return current, False
            raise PermissionError("timer_cancel_conflict")
        if current.state != "scheduled" or stored_cancel_key is not None:
            raise PermissionError("timer_not_cancellable")
        subject_predicate = "subject_id IS NULL" if request.subject_id is None else "subject_id=?"
        parameters: tuple[object, ...] = (
            (
                utc_storage(now),
                str(request.idempotency_key),
                str(request.timer_id),
                str(request.household_id),
            )
            if request.subject_id is None
            else (
                utc_storage(now),
                str(request.idempotency_key),
                str(request.timer_id),
                str(request.household_id),
                str(request.subject_id),
            )
        )
        changed = db.exec_driver_sql(
            "UPDATE timers SET state='cancelled',version=version+1,terminal_at=?,"
            "cancel_idempotency_key=? WHERE timer_id=? AND household_id=? "
            f"AND {subject_predicate} AND state='scheduled' AND cancel_idempotency_key IS NULL",
            parameters,
        )
        if changed.rowcount != 1:
            raise PermissionError("timer_cancel_race")
        updated = _row(db, request.timer_id)
        if updated is None:
            raise PermissionError("timer_cancel_race")
        return _view(updated), True

    def active(
        self,
        db: UnitOfWorkProtocol,
        household_id: UUID,
        subject_id: UUID | None,
    ) -> tuple[TimerView, ...]:
        subject_predicate = "subject_id IS NULL" if subject_id is None else "subject_id=?"
        parameters: tuple[object, ...] = (
            (str(household_id),) if subject_id is None else (str(household_id), str(subject_id))
        )
        rows = db.exec_driver_sql(
            f"SELECT {_SELECT} FROM timers WHERE household_id=? AND {subject_predicate} "
            "AND state IN ('scheduled','announcing') ORDER BY due_at,timer_id LIMIT 256",
            parameters,
        ).fetchall()
        return tuple(_view(tuple(row)) for row in rows)

    def claim_due(
        self,
        db: UnitOfWorkProtocol,
        now: datetime,
    ) -> tuple[TimerView, ...]:
        timestamp = utc_storage(now)
        rows = db.exec_driver_sql(
            "SELECT timer_id FROM timers WHERE state='scheduled' AND due_at<=? "
            "ORDER BY due_at,timer_id LIMIT ?",
            (timestamp, _CLAIM_LIMIT),
        ).fetchall()
        claimed: list[TimerView] = []
        for row in rows:
            timer_id = _uuid(row[0])
            assert timer_id is not None
            claim_id = uuid4()
            changed = db.exec_driver_sql(
                "UPDATE timers SET state='announcing',version=version+1,claim_id=?,claimed_at=? "
                "WHERE timer_id=? AND state='scheduled' AND due_at<=?",
                (str(claim_id), timestamp, str(timer_id), timestamp),
            )
            if changed.rowcount == 1:
                updated = _row(db, timer_id)
                if updated is None:
                    raise PermissionError("timer_claim_race")
                claimed.append(_view(updated))
        return tuple(claimed)

    def recover_interrupted(
        self,
        db: UnitOfWorkProtocol,
        now: datetime,
    ) -> tuple[TimerView, ...]:
        rows = db.exec_driver_sql(
            "SELECT timer_id FROM timers WHERE state='announcing' ORDER BY claimed_at,timer_id "
            "LIMIT ?",
            (_RECOVERY_LIMIT,),
        ).fetchall()
        recovered: list[TimerView] = []
        terminal_at = utc_storage(now)
        for row in rows:
            timer_id = _uuid(row[0])
            assert timer_id is not None
            changed = db.exec_driver_sql(
                "UPDATE timers SET state='missed',version=version+1,terminal_at=? "
                "WHERE timer_id=? AND state='announcing'",
                (terminal_at, str(timer_id)),
            )
            if changed.rowcount == 1:
                updated = _row(db, timer_id)
                if updated is None:
                    raise PermissionError("timer_recovery_race")
                recovered.append(_view(updated))
        return tuple(recovered)

    def mark_announced(
        self,
        db: UnitOfWorkProtocol,
        timer_id: UUID,
        claim_id: UUID,
        receipt_id: UUID,
        now: datetime,
    ) -> tuple[TimerView, bool]:
        raw = _row(db, timer_id)
        if raw is None:
            raise PermissionError("timer_claim_not_available")
        current = _view(raw)
        if current.state == "announced":
            if current.claim_id == claim_id and current.announcement_receipt_id == receipt_id:
                return current, False
            raise PermissionError("timer_announcement_conflict")
        if current.state != "announcing" or current.claim_id != claim_id:
            raise PermissionError("timer_claim_not_available")
        changed = db.exec_driver_sql(
            "UPDATE timers SET state='announced',version=version+1,"
            "announcement_receipt_id=?,terminal_at=? "
            "WHERE timer_id=? AND state='announcing' AND claim_id=?",
            (str(receipt_id), utc_storage(now), str(timer_id), str(claim_id)),
        )
        if changed.rowcount != 1:
            raise PermissionError("timer_announcement_race")
        updated = _row(db, timer_id)
        if updated is None:
            raise PermissionError("timer_announcement_race")
        return _view(updated), True

    def mark_missed(
        self,
        db: UnitOfWorkProtocol,
        timer_id: UUID,
        claim_id: UUID,
        now: datetime,
    ) -> tuple[TimerView, bool]:
        raw = _row(db, timer_id)
        if raw is None:
            raise PermissionError("timer_claim_not_available")
        current = _view(raw)
        if current.state == "missed":
            if current.claim_id == claim_id:
                return current, False
            raise PermissionError("timer_missed_conflict")
        if current.state != "announcing" or current.claim_id != claim_id:
            raise PermissionError("timer_claim_not_available")
        changed = db.exec_driver_sql(
            "UPDATE timers SET state='missed',version=version+1,terminal_at=? "
            "WHERE timer_id=? AND state='announcing' AND claim_id=?",
            (utc_storage(now), str(timer_id), str(claim_id)),
        )
        if changed.rowcount != 1:
            raise PermissionError("timer_missed_race")
        updated = _row(db, timer_id)
        if updated is None:
            raise PermissionError("timer_missed_race")
        return _view(updated), True
