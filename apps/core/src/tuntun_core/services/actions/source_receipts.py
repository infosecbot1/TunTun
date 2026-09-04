from __future__ import annotations

import hmac
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Literal, cast
from uuid import UUID, uuid4

from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import Commitment, canonical_mapping_bytes, parse_contract_json
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.ports import ClockPort
from tuntun_core.services.audit.ledger import (
    MAX_AUDIT_ORDINAL,
    AsyncAuditLedger,
    AuditLedger,
    _format_utc_text,
    _storage_int,
    _storage_text,
    _validate_hmac_b64,
    _validate_hmac_key_id,
    _validate_public_hash_hex,
    compute_chain_values,
)
from tuntun_core.services.transactions.protocols import (
    AsyncUnitOfWorkProtocol,
    UnitOfWorkProtocol,
)

ActionSourceOrigin = Literal["admin", "local"]

_ACTION_SOURCE_PURPOSE = "action.source.v1"
_ACTOR_PURPOSE = "audit.actor.subject"
_ACTION_SOURCE_OUTCOME = "recorded"
_ACTION_SOURCE_REASON = "exact_action_source"
_MAX_CANONICAL_BODY_BYTES = 65_536
_CANONICAL_BODY_PREFIX_BYTES = _MAX_CANONICAL_BODY_BYTES + 1
_MAX_SOURCE_AGE = timedelta(minutes=5)


def _require_exact_context(context: object) -> ProposalContext:
    if type(context) is not ProposalContext or context.subject_id != context.actor_subject_id:
        raise PermissionError("local_action_source_scope_invalid")
    return context


def _require_origin(origin: object) -> ActionSourceOrigin:
    if type(origin) is not str or origin not in {"admin", "local"}:
        raise PermissionError("local_action_source_scope_invalid")
    return cast(ActionSourceOrigin, origin)


def _require_utc_now(value: object) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise RuntimeError("local_action_source_clock_invalid")
    if value.utcoffset() != timedelta(0):
        raise RuntimeError("local_action_source_clock_invalid")
    return value.astimezone(UTC)


def _source_payload(context: ProposalContext, origin: ActionSourceOrigin) -> bytes:
    return canonical_mapping_bytes(
        {
            "actor_subject_id": context.actor_subject_id,
            "household_id": context.household_id,
            "origin": origin,
            "session_id": context.session_id,
            "subject_id": context.subject_id,
            "turn_id": context.turn_id,
        }
    )


def _same_commitment(actual: Commitment, expected: Commitment) -> bool:
    ordinary = (
        type(actual) is Commitment
        and actual.algorithm == expected.algorithm
        and actual.key_id == expected.key_id
    )
    try:
        equal = hmac.compare_digest(
            actual.value_b64.encode("ascii"),
            expected.value_b64.encode("ascii"),
        )
    except (AttributeError, UnicodeEncodeError):
        return False
    return bool(ordinary and equal)


class AuditActionSourceReceiptService:
    """Issue and verify durable evidence for trusted admin/local action mappers."""

    def __init__(
        self,
        *,
        chain_key_id: str,
        chain_root: bytes,
        payload_key_id: str,
        payload_root: bytes,
        clock: ClockPort,
    ) -> None:
        if not callable(getattr(clock, "now", None)):
            raise TypeError("local action source clock is invalid")
        # These constructors validate exact key shapes and bounded key metadata.
        ledger = AuditLedger(chain_key_id, chain_root, clock)
        commit_private(payload_root, payload_key_id, _ACTION_SOURCE_PURPOSE, b"validation")
        self._ledger = AsyncAuditLedger(ledger)
        self._chain_key_id = chain_key_id
        self._chain_root = chain_root
        self._payload_key_id = payload_key_id
        self._payload_root = payload_root
        self._clock = clock

    async def issue_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        context: ProposalContext,
        *,
        origin: ActionSourceOrigin,
        receipt_id: UUID | None = None,
    ) -> UUID:
        exact_context = _require_exact_context(context)
        exact_origin = _require_origin(origin)
        if receipt_id is not None and type(receipt_id) is not UUID:
            raise PermissionError("local_action_source_receipt_invalid")
        now = _require_utc_now(self._clock.now())
        event_id = uuid4() if receipt_id is None else receipt_id
        draft = AuditDraft(
            event_id=event_id,
            occurred_at=now,
            actor_pseudonym=self._actor_pseudonym(exact_context.actor_subject_id),
            action_code=f"action.source.{exact_origin}",
            outcome=_ACTION_SOURCE_OUTCOME,
            reason_code=_ACTION_SOURCE_REASON,
            correlation_id=exact_context.turn_id,
            payload_commitment=self._payload_commitment(exact_context, exact_origin),
        )
        receipt = await self._ledger.append(uow, draft, receipt_id=receipt_id)
        return receipt.receipt_id

    async def ensure_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        context: ProposalContext,
        *,
        origin: ActionSourceOrigin,
        receipt_id: UUID,
    ) -> UUID:
        exact_context = _require_exact_context(context)
        exact_origin = _require_origin(origin)
        if type(receipt_id) is not UUID:
            raise PermissionError("local_action_source_receipt_invalid")
        now = _require_utc_now(self._clock.now())
        valid = await uow.run_sync(
            lambda tx: self._receipt_matches(
                tx,
                receipt_id,
                exact_context,
                exact_origin,
                now,
            )
        )
        if valid:
            return receipt_id
        exists = await uow.run_sync(lambda tx: self._receipt_id_exists(tx, receipt_id))
        if exists:
            raise PermissionError("local_action_source_receipt_invalid")
        return await self.issue_in_uow(
            uow,
            exact_context,
            origin=exact_origin,
            receipt_id=receipt_id,
        )

    async def require_persisted_source_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        receipt_id: UUID,
        *,
        origin: ActionSourceOrigin,
        household_id: UUID,
        subject_id: UUID | None,
        session_id: UUID,
        turn_id: UUID,
    ) -> None:
        identifiers = (receipt_id, household_id, session_id, turn_id)
        if any(type(value) is not UUID for value in identifiers) or (
            subject_id is not None and type(subject_id) is not UUID
        ):
            raise PermissionError("local_action_source_receipt_invalid")
        exact_origin = _require_origin(origin)
        context = ProposalContext(
            household_id=household_id,
            subject_id=subject_id,
            actor_subject_id=subject_id,
            session_id=session_id,
            turn_id=turn_id,
        )
        now = _require_utc_now(self._clock.now())
        valid = await uow.run_sync(
            lambda tx: self._receipt_matches(
                tx,
                receipt_id,
                context,
                exact_origin,
                now,
            )
        )
        if not valid:
            raise PermissionError("local_action_source_receipt_invalid")

    def _receipt_matches(
        self,
        tx: UnitOfWorkProtocol,
        receipt_id: UUID,
        context: ProposalContext,
        origin: ActionSourceOrigin,
        now: datetime,
    ) -> bool:
        row = tx.exec_driver_sql(
            "SELECT current.id,current.ordinal,current.previous_public_hash_hex,"
            "current.public_hash_hex,current.hmac_key_id,current.hmac_b64,"
            "current.occurred_at,typeof(current.canonical_body_json) AS body_type,"
            "length(CAST(current.canonical_body_json AS BLOB)) AS body_size,"
            "substr(CAST(current.canonical_body_json AS BLOB),1,?) AS body_prefix,"
            "previous.public_hash_hex AS linked_previous_public_hash "
            "FROM audit_receipts AS current LEFT JOIN audit_receipts AS previous "
            "ON previous.ordinal=current.ordinal-1 WHERE current.id=?",
            (_CANONICAL_BODY_PREFIX_BYTES, str(receipt_id)),
        ).fetchone()
        if row is None:
            return False
        mapping = getattr(row, "_mapping", None)
        if mapping is None:
            return False
        try:
            return self._mapping_matches(
                cast(Mapping[str, object], mapping),
                receipt_id,
                context,
                origin,
                now,
            )
        except (KeyError, TypeError, UnicodeError, ValueError):
            return False

    def _receipt_id_exists(self, tx: UnitOfWorkProtocol, receipt_id: UUID) -> bool:
        row = tx.exec_driver_sql(
            "SELECT id FROM audit_receipts WHERE id=?",
            (str(receipt_id),),
        ).fetchone()
        return row is not None

    def _mapping_matches(
        self,
        row: Mapping[str, object],
        receipt_id: UUID,
        context: ProposalContext,
        origin: ActionSourceOrigin,
        now: datetime,
    ) -> bool:
        if _storage_text(row["id"]) != str(receipt_id):
            return False
        ordinal = _storage_int(row["ordinal"])
        if not 1 <= ordinal <= MAX_AUDIT_ORDINAL:
            return False
        previous = row["previous_public_hash_hex"]
        previous_hash = (
            None if previous is None else _validate_public_hash_hex(_storage_text(previous))
        )
        linked_previous = row["linked_previous_public_hash"]
        if ordinal == 1:
            if previous_hash is not None or linked_previous is not None:
                return False
        elif (
            previous_hash is None
            or _validate_public_hash_hex(_storage_text(linked_previous)) != previous_hash
        ):
            return False
        if row["body_type"] != "text":
            return False
        body_size = _storage_int(row["body_size"])
        body = row["body_prefix"]
        if (
            type(body) is not bytes
            or not 1 <= body_size <= _MAX_CANONICAL_BODY_BYTES
            or len(body) != body_size
        ):
            return False
        draft = parse_contract_json(
            AuditDraft,
            body,
            max_bytes=_MAX_CANONICAL_BODY_BYTES,
            require_canonical=True,
        )
        if _storage_text(row["occurred_at"]) != _format_utc_text(draft.occurred_at):
            return False
        key_id = _validate_hmac_key_id(_storage_text(row["hmac_key_id"]))
        if key_id != self._chain_key_id:
            return False
        public_hash = _validate_public_hash_hex(_storage_text(row["public_hash_hex"]))
        stored_hmac = _validate_hmac_b64(row["hmac_b64"])
        values = compute_chain_values(previous_hash, draft, key_id, self._chain_root)
        if not hmac.compare_digest(values.public_hash_hex, public_hash) or not hmac.compare_digest(
            values.hmac_b64,
            stored_hmac,
        ):
            return False
        expected_commitment = self._payload_commitment(context, origin)
        ordinary = (
            draft.action_code == f"action.source.{origin}"
            and draft.outcome == _ACTION_SOURCE_OUTCOME
            and draft.reason_code == _ACTION_SOURCE_REASON
            and draft.correlation_id == context.turn_id
            and draft.actor_pseudonym == self._actor_pseudonym(context.actor_subject_id)
            and now - _MAX_SOURCE_AGE <= draft.occurred_at <= now
        )
        return bool(ordinary and _same_commitment(draft.payload_commitment, expected_commitment))

    def _payload_commitment(
        self,
        context: ProposalContext,
        origin: ActionSourceOrigin,
    ) -> Commitment:
        return commit_private(
            self._payload_root,
            self._payload_key_id,
            _ACTION_SOURCE_PURPOSE,
            _source_payload(context, origin),
        )

    def _actor_pseudonym(self, subject_id: UUID | None) -> str:
        if subject_id is None:
            return "actor:guest"
        commitment = commit_private(
            self._payload_root,
            self._payload_key_id,
            _ACTOR_PURPOSE,
            canonical_mapping_bytes({"actor_subject_id": subject_id}),
        )
        return f"actor:pseudonym:v1:{commitment.value_b64}"
