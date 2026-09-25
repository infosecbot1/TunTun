from __future__ import annotations

import hmac
from collections.abc import Mapping
from datetime import datetime
from typing import cast
from uuid import UUID, uuid4

from sqlalchemy import text
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_core.services.audit.ledger import AsyncAuditLedger
from tuntun_core.services.identity.face_liveness import (
    FACE_CHALLENGE_KIND,
    FaceChallenge,
    FaceChallengeBindingMismatch,
    FaceChallengeSnapshot,
)
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.protocols import (
    AsyncUnitOfWorkProtocol,
    UnitOfWorkProtocol,
)

from .face_liveness_crypto import (
    FACE_LIVENESS_OPERATION,
    AuthenticatedFaceLivenessRow,
    FaceLivenessCrypto,
    FaceLivenessRow,
)

_FAILURE_REASONS = frozenset(
    {
        "face_challenge_binding",
        "face_challenge_changed",
        "face_challenge_expired",
        "face_challenge_sequence",
    }
)
_ROW_COLUMNS = (
    "id",
    "operation",
    "scope",
    "idempotency_key",
    "state",
    "result_hmac_key_id",
    "result_hmac_b64",
    "first_seen_at",
    "last_seen_at",
    "expires_at",
)
_SELECT = (
    "SELECT id,operation,scope,idempotency_key,state,result_hmac_key_id,"
    "result_hmac_b64,first_seen_at,last_seen_at,expires_at "
    "FROM idempotency_receipts WHERE id=:id AND operation=:operation"
)
FaceLivenessScalarRow = tuple[str, str, str, str, str, str, str, str, str, str]


class FaceLivenessAuditDrafts:
    def __init__(self, root_key: bytes, *, key_id: str) -> None:
        if type(root_key) is not bytes or len(root_key) != 32:
            raise ValueError("face liveness audit payload root must be exact 32 bytes")
        if type(key_id) is not str:
            raise ValueError("face liveness audit payload key id required")
        # Validate the key ID through the canonical Commitment boundary now,
        # before any storage transaction can start.
        commit_private(root_key, key_id, "identity.face-liveness.audit-payload.v1", b"{}")
        self._root_key = root_key
        self._key_id = key_id

    def started(self, challenge_id: UUID, occurred_at: datetime) -> AuditDraft:
        return self._draft(challenge_id, occurred_at, "started", "face_challenge_started")

    def succeeded(self, challenge_id: UUID, occurred_at: datetime) -> AuditDraft:
        return self._draft(challenge_id, occurred_at, "succeeded", "ok")

    def failed(self, challenge_id: UUID, occurred_at: datetime, reason: str) -> AuditDraft:
        if reason not in _FAILURE_REASONS:
            raise ValueError("face challenge failure reason invalid")
        return self._draft(challenge_id, occurred_at, "failed", reason)

    def _draft(
        self,
        challenge_id: UUID,
        occurred_at: datetime,
        outcome: str,
        reason: str,
    ) -> AuditDraft:
        payload = canonical_mapping_bytes(
            {
                "challenge_correlation": challenge_id,
                "event": outcome,
                "reason": reason,
            }
        )
        return AuditDraft(
            event_id=uuid4(),
            occurred_at=occurred_at,
            actor_pseudonym="actor:face_liveness",
            action_code=FACE_LIVENESS_OPERATION,
            outcome=outcome,
            reason_code=reason,
            correlation_id=challenge_id,
            payload_commitment=commit_private(
                self._root_key,
                self._key_id,
                "identity.face-liveness.audit-payload.v1",
                payload,
            ),
        )


class FaceLivenessRepositoryFacadeFactory:
    def __init__(
        self,
        crypto: FaceLivenessCrypto,
        audit: AsyncAuditLedger,
        audit_drafts: FaceLivenessAuditDrafts,
    ) -> None:
        if type(crypto) is not FaceLivenessCrypto:
            raise TypeError("face liveness crypto must be exact")
        if type(audit) is not AsyncAuditLedger:
            raise TypeError("face liveness audit ledger must be exact")
        if type(audit_drafts) is not FaceLivenessAuditDrafts:
            raise TypeError("face liveness audit drafts must be exact")
        self._crypto = crypto
        self._audit = audit
        self._audit_drafts = audit_drafts

    def bind(self, uow: object) -> SqlFaceChallengeRepository:
        run_sync = getattr(uow, "run_sync", None)
        if not callable(run_sync):
            raise TypeError("face liveness requires async unit of work")
        return SqlFaceChallengeRepository(
            cast(AsyncUnitOfWorkProtocol, uow),
            self._crypto,
            self._audit,
            self._audit_drafts,
        )


def face_liveness_repository_facades(
    crypto: FaceLivenessCrypto,
    audit: AsyncAuditLedger,
    audit_drafts: FaceLivenessAuditDrafts,
) -> Mapping[str, FaceLivenessRepositoryFacadeFactory]:
    return {
        "identity_challenges": FaceLivenessRepositoryFacadeFactory(
            crypto,
            audit,
            audit_drafts,
        )
    }


class SqlFaceChallengeRepository:
    def __init__(
        self,
        uow: AsyncUnitOfWorkProtocol,
        crypto: FaceLivenessCrypto,
        audit: AsyncAuditLedger,
        audit_drafts: FaceLivenessAuditDrafts,
    ) -> None:
        self._uow = uow
        self._crypto = crypto
        self._audit = audit
        self._audit_drafts = audit_drafts

    async def create(
        self,
        *,
        kind: str,
        binding: ActionBinding,
        issued_at: datetime,
        expires_at: datetime,
    ) -> FaceChallenge:
        if kind != FACE_CHALLENGE_KIND:
            raise ValueError("face_challenge_invalid")
        challenge_id = uuid4()
        scope = self._crypto.binding_scope(binding)
        open_row = self._crypto.seal_row(
            challenge_id=challenge_id,
            scope=scope,
            state="open",
            issued_at=issued_at,
            last_seen_at=issued_at,
            expires_at=expires_at,
        )
        await self._uow.run_sync(lambda transaction: _insert_row(transaction, open_row))
        await self._audit.append(
            self._uow,
            self._audit_drafts.started(challenge_id, issued_at),
        )
        authenticated = self._crypto.authenticate_row(open_row)
        return _challenge(authenticated, binding)

    async def get_open_snapshot(
        self,
        challenge_id: UUID,
        binding: ActionBinding,
        now: datetime,
    ) -> FaceChallengeSnapshot:
        authenticated = await self._read_authenticated(challenge_id)
        self._require_binding(authenticated, binding)
        _require_not_before_issue(authenticated, now)
        _require_open(authenticated)
        return FaceChallengeSnapshot.from_challenge(_challenge(authenticated, binding))

    async def lock_open(
        self,
        challenge_id: UUID,
        binding: ActionBinding,
        now: datetime,
    ) -> FaceChallenge:
        authenticated = await self._read_authenticated(challenge_id)
        self._require_binding(authenticated, binding)
        _require_not_before_issue(authenticated, now)
        _require_open(authenticated)
        return _challenge(authenticated, binding)

    async def consume_success(
        self,
        challenge_id: UUID,
        binding: ActionBinding,
        now: datetime,
        *,
        expected_snapshot_commitment: bytes,
    ) -> None:
        authenticated = await self._read_authenticated(challenge_id)
        self._require_binding(authenticated, binding)
        _require_open(authenticated)
        _require_not_before_issue(authenticated, now)
        if now >= authenticated.expires_at:
            raise PermissionError("face_challenge_expired")
        if (
            type(expected_snapshot_commitment) is not bytes
            or len(expected_snapshot_commitment) != 32
            or not _constant_time_bytes(
                authenticated.snapshot_commitment,
                expected_snapshot_commitment,
            )
        ):
            raise PermissionError("face_challenge_changed")
        terminal = self._crypto.seal_row(
            challenge_id=authenticated.challenge_id,
            scope=authenticated.scope,
            state="succeeded",
            issued_at=authenticated.issued_at,
            last_seen_at=now,
            expires_at=authenticated.expires_at,
        )
        await self._cas_transition(authenticated, terminal)
        await self._audit.append(
            self._uow,
            self._audit_drafts.succeeded(challenge_id, now),
        )

    async def consume_failed(self, challenge_id: UUID, reason: str, now: datetime) -> None:
        if reason not in _FAILURE_REASONS:
            raise ValueError("face challenge failure reason invalid")
        authenticated = await self._read_authenticated(challenge_id)
        _require_open(authenticated)
        _require_not_before_issue(authenticated, now)
        terminal = self._crypto.seal_row(
            challenge_id=authenticated.challenge_id,
            scope=authenticated.scope,
            state="failed",
            issued_at=authenticated.issued_at,
            last_seen_at=now,
            expires_at=authenticated.expires_at,
        )
        await self._cas_transition(authenticated, terminal)
        await self._audit.append(
            self._uow,
            self._audit_drafts.failed(challenge_id, now, reason),
        )

    async def _read_authenticated(self, challenge_id: UUID) -> AuthenticatedFaceLivenessRow:
        if type(challenge_id) is not UUID:
            raise PermissionError("face_challenge_invalid")
        row = await self._uow.run_sync(lambda transaction: _select_row(transaction, challenge_id))
        if row is None:
            raise PermissionError("face_challenge_invalid")
        return self._crypto.authenticate_row(FaceLivenessRow(*row))

    async def _cas_transition(
        self,
        old: AuthenticatedFaceLivenessRow,
        terminal: FaceLivenessRow,
    ) -> None:
        changed = await self._uow.run_sync(
            lambda transaction: _transition_row(transaction, old, terminal)
        )
        if changed != 1:
            raise PermissionError("face_challenge_consumed")

    def _require_binding(
        self,
        authenticated: AuthenticatedFaceLivenessRow,
        binding: ActionBinding,
    ) -> None:
        if not self._crypto.scope_matches(authenticated.scope, binding):
            raise FaceChallengeBindingMismatch("face_challenge_binding")


def _insert_row(transaction: UnitOfWorkProtocol, row: FaceLivenessRow) -> None:
    transaction.execute(
        text(
            "INSERT INTO idempotency_receipts"
            "(id,operation,scope,idempotency_key,state,result_hmac_key_id,"
            "result_hmac_b64,first_seen_at,last_seen_at,expires_at) "
            "VALUES(:id,:operation,:scope,:idempotency_key,:state,:result_hmac_key_id,"
            ":result_hmac_b64,:first_seen_at,:last_seen_at,:expires_at)"
        ),
        _row_parameters(row),
    )


def _select_row(
    transaction: UnitOfWorkProtocol,
    challenge_id: UUID,
) -> FaceLivenessScalarRow | None:
    result = transaction.execute(
        text(_SELECT),
        {"id": str(challenge_id), "operation": FACE_LIVENESS_OPERATION},
    )
    mapping = result.mappings().one_or_none()
    if mapping is None:
        return None
    values = dict(mapping)
    if tuple(values) != _ROW_COLUMNS:
        raise PermissionError("face_challenge_invalid")
    if any(type(values[name]) is not str for name in _ROW_COLUMNS):
        raise PermissionError("face_challenge_invalid")
    return cast(
        FaceLivenessScalarRow,
        tuple(cast(str, values[name]) for name in _ROW_COLUMNS),
    )


def _transition_row(
    transaction: UnitOfWorkProtocol,
    old: AuthenticatedFaceLivenessRow,
    terminal: FaceLivenessRow,
) -> int:
    result = transaction.execute(
        text(
            "UPDATE idempotency_receipts SET state=:new_state,last_seen_at=:new_last_seen_at,"
            "result_hmac_key_id=:new_result_hmac_key_id,"
            "result_hmac_b64=:new_result_hmac_b64 "
            "WHERE id=:id AND operation=:operation AND scope=:scope "
            "AND idempotency_key=:idempotency_key AND state=:state "
            "AND result_hmac_key_id=:result_hmac_key_id "
            "AND result_hmac_b64=:result_hmac_b64 "
            "AND first_seen_at=:first_seen_at AND last_seen_at=:last_seen_at "
            "AND expires_at=:expires_at"
        ),
        {
            "new_state": terminal.state,
            "new_last_seen_at": terminal.last_seen_at,
            "new_result_hmac_key_id": terminal.result_hmac_key_id,
            "new_result_hmac_b64": terminal.result_hmac_b64,
            "id": str(old.challenge_id),
            "operation": old.operation,
            "scope": old.scope,
            "idempotency_key": str(old.idempotency_key),
            "state": old.state,
            "result_hmac_key_id": old.key_id,
            "result_hmac_b64": old.row_hmac_b64,
            "first_seen_at": terminal.first_seen_at,
            "last_seen_at": _utc_text(old.last_seen_at),
            "expires_at": terminal.expires_at,
        },
    )
    rowcount = result.rowcount
    if type(rowcount) is not int:
        raise RuntimeError("face challenge transition count unavailable")
    return rowcount


def _row_parameters(row: FaceLivenessRow) -> dict[str, str]:
    return {name: cast(str, getattr(row, name)) for name in _ROW_COLUMNS}


def _challenge(
    authenticated: AuthenticatedFaceLivenessRow,
    binding: ActionBinding,
) -> FaceChallenge:
    consumed_at = None if authenticated.state == "open" else authenticated.last_seen_at
    return FaceChallenge(
        id=authenticated.challenge_id,
        kind=FACE_CHALLENGE_KIND,
        binding=binding,
        steps=authenticated.steps,
        state=authenticated.state,
        issued_at=authenticated.issued_at,
        expires_at=authenticated.expires_at,
        snapshot_commitment=authenticated.snapshot_commitment,
        consumed_at=consumed_at,
    )


def _require_open(authenticated: AuthenticatedFaceLivenessRow) -> None:
    if authenticated.state != "open":
        raise PermissionError("face_challenge_consumed")


def _require_not_before_issue(
    authenticated: AuthenticatedFaceLivenessRow,
    now: datetime,
) -> None:
    if (
        type(now) is not datetime
        or now.tzinfo is None
        or now.utcoffset() is None
        or now < authenticated.issued_at
    ):
        raise PermissionError("face_challenge_invalid")


def _constant_time_bytes(left: bytes, right: bytes) -> bool:
    return hmac.compare_digest(left, right)


def _utc_text(value: datetime) -> str:
    return utc_storage(value)
