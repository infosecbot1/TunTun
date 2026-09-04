from __future__ import annotations

import re
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol
from uuid import UUID, uuid4, uuid5

from tuntun_contracts.audit import AuditDraft, AuditReceipt
from tuntun_contracts.base import Commitment, canonical_mapping_bytes
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_contracts.ports import ClockPort
from tuntun_core.domain.timer import TimerCancel, TimerCreate, TimerView
from tuntun_core.services.actions.parameter_binding import (
    ActionParameterBindingVerifier,
    timer_create_parameters,
    timer_target_parameters,
)
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol

_CONFIRMED_ASSURANCE = frozenset(
    {
        AssuranceLevel.CONFIRMED,
        AssuranceLevel.PIN_VERIFIED,
        AssuranceLevel.PASSKEY_VERIFIED,
        AssuranceLevel.RECOVERY_VERIFIED,
    }
)
_MAX_RECOVERY_BATCHES = 128
_PLAYBACK_RECEIPT_NAMESPACE = UUID("8a15d455-bc59-4c38-9295-c9f6a2ae0d8a")
_PROMPT_ID = re.compile(r"^[a-z][a-z0-9_-]{0,63}$")


class TimerUnitOfWorkFactory(Protocol):
    def __call__(self) -> AbstractAsyncContextManager[AsyncUnitOfWorkProtocol]: ...


class PrivateCommitmentPort(Protocol):
    def commit_private(self, purpose: str, payload: bytes) -> Commitment: ...


class AsyncAuditPort(Protocol):
    async def append(self, uow: AsyncUnitOfWorkProtocol, draft: AuditDraft) -> AuditReceipt: ...


class PlaybackReceiptPort(Protocol):
    @property
    def turn_id(self) -> UUID: ...

    @property
    def prompt_id(self) -> str: ...

    @property
    def asset_sha256(self) -> str: ...

    @property
    def accepted(self) -> bool: ...

    @property
    def reason_code(self) -> str: ...


class FixedPromptPlayerPort(Protocol):
    def require_prompt(self, prompt_id: str) -> None: ...

    async def play(self, prompt_id: str, turn_id: UUID) -> PlaybackReceiptPort: ...


class TimerAnnouncementServicePort(Protocol):
    async def recover_interrupted(self, now: datetime) -> tuple[TimerView, ...]: ...

    async def claim_due(self, now: datetime) -> tuple[TimerView, ...]: ...

    async def mark_announced(
        self,
        timer_id: UUID,
        claim_id: UUID,
        receipt_id: UUID,
    ) -> TimerView: ...

    async def mark_missed(self, timer_id: UUID, claim_id: UUID) -> TimerView: ...


class TimerRepositoryPort(Protocol):
    def create(
        self,
        db: UnitOfWorkProtocol,
        request: TimerCreate,
        now: datetime,
        label_commitment: Commitment,
    ) -> tuple[TimerView, bool]: ...

    def cancel(
        self,
        db: UnitOfWorkProtocol,
        request: TimerCancel,
        now: datetime,
    ) -> tuple[TimerView, bool]: ...

    def active(
        self,
        db: UnitOfWorkProtocol,
        household_id: UUID,
        subject_id: UUID | None,
    ) -> tuple[TimerView, ...]: ...

    def claim_due(
        self,
        db: UnitOfWorkProtocol,
        now: datetime,
    ) -> tuple[TimerView, ...]: ...

    def recover_interrupted(
        self,
        db: UnitOfWorkProtocol,
        now: datetime,
    ) -> tuple[TimerView, ...]: ...

    def mark_announced(
        self,
        db: UnitOfWorkProtocol,
        timer_id: UUID,
        claim_id: UUID,
        receipt_id: UUID,
        now: datetime,
    ) -> tuple[TimerView, bool]: ...

    def mark_missed(
        self,
        db: UnitOfWorkProtocol,
        timer_id: UUID,
        claim_id: UUID,
        now: datetime,
    ) -> tuple[TimerView, bool]: ...


class TimerService:
    def __init__(
        self,
        uow_factory: TimerUnitOfWorkFactory,
        clock: ClockPort,
        binding_verifier: ActionParameterBindingVerifier,
        label_commitments: PrivateCommitmentPort,
        audit_payload_commitments: PrivateCommitmentPort,
        audit: AsyncAuditPort,
        repository: TimerRepositoryPort,
    ) -> None:
        self._uow_factory = uow_factory
        self._clock = clock
        self._bindings = binding_verifier
        self._label_commitments = label_commitments
        self._audit_payload_commitments = audit_payload_commitments
        self._audit = audit
        self._repository = repository

    async def create(self, request: TimerCreate) -> TimerView:
        del request
        raise PermissionError("timer mutation requires ActionExecutor transaction")

    async def create_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        request: TimerCreate,
        auth: AuthContext,
    ) -> TimerView:
        self._require_create_binding(request, auth)
        label_commitment = self._label_commitments.commit_private(
            "timer.label",
            request.label.encode("utf-8", errors="strict"),
        )
        now = self._clock.now()
        snapshot, inserted = await uow.run_sync(
            lambda db: _create_snapshot(
                self._repository,
                db,
                request,
                now,
                label_commitment,
            )
        )
        timer = TimerView.model_validate(snapshot, strict=True)
        if inserted:
            await self._append_audit(
                uow,
                timer,
                actor="authenticated-subject",
                action="timer.create",
                reason="confirmed_timer_created",
                occurred_at=now,
            )
        return timer

    async def cancel_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        request: TimerCancel,
        auth: AuthContext,
    ) -> TimerView:
        self._require_cancel_binding(request, auth)
        now = self._clock.now()
        snapshot, changed = await uow.run_sync(
            lambda db: _cancel_snapshot(self._repository, db, request, now)
        )
        timer = TimerView.model_validate(snapshot, strict=True)
        if changed:
            await self._append_audit(
                uow,
                timer,
                actor="authenticated-subject",
                action="timer.cancel",
                reason="confirmed_timer_cancelled",
                occurred_at=now,
            )
        return timer

    async def status(
        self,
        household_id: UUID,
        subject_id: UUID | None,
    ) -> tuple[TimerView, ...]:
        if type(household_id) is not UUID or (
            subject_id is not None and type(subject_id) is not UUID
        ):
            raise TypeError("timer status scope must use exact UUIDs")
        async with self._uow_factory() as uow:
            snapshots = await uow.run_sync(
                lambda db: tuple(
                    timer.model_dump(mode="python")
                    for timer in self._repository.active(db, household_id, subject_id)
                )
            )
            await uow.rollback()
            return tuple(TimerView.model_validate(item, strict=True) for item in snapshots)

    async def claim_due(self, now: datetime) -> tuple[TimerView, ...]:
        async with self._uow_factory() as uow:
            snapshots = await uow.run_sync(
                lambda db: tuple(
                    timer.model_dump(mode="python") for timer in self._repository.claim_due(db, now)
                )
            )
            result = tuple(TimerView.model_validate(item, strict=True) for item in snapshots)
            if not result:
                await uow.rollback()
                return ()
            for timer in result:
                await self._append_audit(
                    uow,
                    timer,
                    actor="system",
                    action="timer.claim",
                    reason="timer_due_claimed_before_playback",
                    occurred_at=now,
                )
            await uow.commit()
            return result

    async def recover_interrupted(self, now: datetime) -> tuple[TimerView, ...]:
        recovered: list[TimerView] = []
        for _ in range(_MAX_RECOVERY_BATCHES):
            batch = await self._recover_interrupted_batch(now)
            if not batch:
                return tuple(recovered)
            recovered.extend(batch)
        raise RuntimeError("timer_recovery_batch_limit_exceeded")

    async def _recover_interrupted_batch(self, now: datetime) -> tuple[TimerView, ...]:
        async with self._uow_factory() as uow:
            snapshots = await uow.run_sync(
                lambda db: tuple(
                    timer.model_dump(mode="python")
                    for timer in self._repository.recover_interrupted(db, now)
                )
            )
            result = tuple(TimerView.model_validate(item, strict=True) for item in snapshots)
            if not result:
                await uow.rollback()
                return ()
            for timer in result:
                await self._append_audit(
                    uow,
                    timer,
                    actor="system",
                    action="timer.missed",
                    reason="interrupted_announcement_not_replayed",
                    occurred_at=now,
                )
            await uow.commit()
            return result

    async def mark_announced(
        self,
        timer_id: UUID,
        claim_id: UUID,
        receipt_id: UUID,
    ) -> TimerView:
        if any(type(value) is not UUID for value in (timer_id, claim_id, receipt_id)):
            raise TypeError("timer announcement identifiers must be exact UUIDs")
        now = self._clock.now()
        async with self._uow_factory() as uow:
            snapshot, changed = await uow.run_sync(
                lambda db: _announcement_snapshot(
                    self._repository,
                    db,
                    timer_id,
                    claim_id,
                    receipt_id,
                    now,
                )
            )
            timer = TimerView.model_validate(snapshot, strict=True)
            if not changed:
                await uow.rollback()
                return timer
            await self._append_audit(
                uow,
                timer,
                actor="system",
                action="timer.announced",
                reason="fixed_prompt_playback_receipt_recorded",
                occurred_at=now,
            )
            await uow.commit()
            return timer

    async def mark_missed(self, timer_id: UUID, claim_id: UUID) -> TimerView:
        if any(type(value) is not UUID for value in (timer_id, claim_id)):
            raise TypeError("timer announcement identifiers must be exact UUIDs")
        now = self._clock.now()
        async with self._uow_factory() as uow:
            snapshot, changed = await uow.run_sync(
                lambda db: _missed_snapshot(
                    self._repository,
                    db,
                    timer_id,
                    claim_id,
                    now,
                )
            )
            timer = TimerView.model_validate(snapshot, strict=True)
            if not changed:
                await uow.rollback()
                return timer
            await self._append_audit(
                uow,
                timer,
                actor="system",
                action="timer.missed",
                reason="fixed_prompt_playback_failed_without_retry",
                occurred_at=now,
            )
            await uow.commit()
            return timer

    def _require_create_binding(self, request: TimerCreate, auth: AuthContext) -> None:
        if type(request) is not TimerCreate:
            raise TypeError("timer create request must be exact")
        self._require_auth_scope(request, auth, action_name="timer.create")
        self._bindings.require(
            auth.binding,
            action_name="timer.create",
            resource_type="timer",
            resource_id=request.timer_id,
            actor_id=request.subject_id,
            parameters=timer_create_parameters(request),
        )

    def _require_cancel_binding(self, request: TimerCancel, auth: AuthContext) -> None:
        if type(request) is not TimerCancel:
            raise TypeError("timer cancel request must be exact")
        self._require_auth_scope(request, auth, action_name="timer.cancel")
        self._bindings.require(
            auth.binding,
            action_name="timer.cancel",
            resource_type="timer",
            resource_id=request.timer_id,
            actor_id=request.subject_id,
            parameters=timer_target_parameters(request.timer_id, request.idempotency_key),
        )

    @staticmethod
    def _require_auth_scope(
        request: TimerCreate | TimerCancel,
        auth: AuthContext,
        *,
        action_name: str,
    ) -> None:
        if type(auth) is not AuthContext or auth.assurance not in _CONFIRMED_ASSURANCE:
            raise PermissionError("timer_confirmation_required")
        binding = auth.binding
        if (
            binding.action_name != action_name
            or binding.household_id != request.household_id
            or binding.session_id != request.session_id
            or binding.subject_id != request.subject_id
            or binding.idempotency_key != request.idempotency_key
            or binding.resource_id != request.timer_id
        ):
            raise PermissionError("action_binding_scope_mismatch")

    async def _append_audit(
        self,
        uow: AsyncUnitOfWorkProtocol,
        timer: TimerView,
        *,
        actor: str,
        action: str,
        reason: str,
        occurred_at: datetime,
    ) -> None:
        payload = canonical_mapping_bytes(
            {
                "timer_id": str(timer.timer_id),
                "state": timer.state,
                "version": timer.version,
            }
        )
        draft = AuditDraft(
            event_id=uuid4(),
            occurred_at=occurred_at,
            actor_pseudonym=actor,
            action_code=action,
            outcome="executed",
            reason_code=reason,
            correlation_id=timer.timer_id,
            payload_commitment=self._audit_payload_commitments.commit_private(
                "timer.audit",
                payload,
            ),
        )
        await self._audit.append(uow, draft)


class TimerAnnouncementCoordinator:
    """Claims before playback and never replays an ambiguous announcement."""

    def __init__(
        self,
        timers: TimerAnnouncementServicePort,
        player: FixedPromptPlayerPort,
        *,
        prompt_id: str,
    ) -> None:
        if type(prompt_id) is not str or _PROMPT_ID.fullmatch(prompt_id) is None:
            raise ValueError("timer prompt id must be valid")
        self._timers = timers
        self._player = player
        self._prompt_id = prompt_id
        self._started = False

    async def start(self, now: datetime) -> tuple[TimerView, ...]:
        if self._started:
            return ()
        recovered = await self._timers.recover_interrupted(now)
        self._started = True
        return recovered

    async def run_once(self, now: datetime) -> tuple[TimerView, ...]:
        if not self._started:
            raise RuntimeError("timer coordinator startup recovery required")
        claimed = await self._timers.claim_due(now)
        completed: list[TimerView] = []
        for timer in claimed:
            if timer.state != "announcing" or timer.claim_id is None:
                raise RuntimeError("timer service returned an invalid claim")
            try:
                playback = await self._player.play(self._prompt_id, timer.claim_id)
            except Exception:
                completed.append(await self._timers.mark_missed(timer.timer_id, timer.claim_id))
                continue
            completed.append(
                await self._timers.mark_announced(
                    timer.timer_id,
                    timer.claim_id,
                    _playback_receipt_id(
                        playback,
                        timer.claim_id,
                        self._prompt_id,
                    ),
                )
            )
        return tuple(completed)


def _create_snapshot(
    repository: TimerRepositoryPort,
    db: UnitOfWorkProtocol,
    request: TimerCreate,
    now: datetime,
    label_commitment: Commitment,
) -> tuple[dict[str, object], bool]:
    timer, changed = repository.create(db, request, now, label_commitment)
    return timer.model_dump(mode="python"), changed


def _cancel_snapshot(
    repository: TimerRepositoryPort,
    db: UnitOfWorkProtocol,
    request: TimerCancel,
    now: datetime,
) -> tuple[dict[str, object], bool]:
    timer, changed = repository.cancel(db, request, now)
    return timer.model_dump(mode="python"), changed


def _announcement_snapshot(
    repository: TimerRepositoryPort,
    db: UnitOfWorkProtocol,
    timer_id: UUID,
    claim_id: UUID,
    receipt_id: UUID,
    now: datetime,
) -> tuple[dict[str, object], bool]:
    timer, changed = repository.mark_announced(
        db,
        timer_id,
        claim_id,
        receipt_id,
        now,
    )
    return timer.model_dump(mode="python"), changed


def _missed_snapshot(
    repository: TimerRepositoryPort,
    db: UnitOfWorkProtocol,
    timer_id: UUID,
    claim_id: UUID,
    now: datetime,
) -> tuple[dict[str, object], bool]:
    timer, changed = repository.mark_missed(db, timer_id, claim_id, now)
    return timer.model_dump(mode="python"), changed


def _playback_receipt_id(
    receipt: PlaybackReceiptPort,
    claim_id: UUID,
    prompt_id: str,
) -> UUID:
    if (
        type(receipt.turn_id) is not UUID
        or receipt.turn_id != claim_id
        or type(receipt.prompt_id) is not str
        or receipt.prompt_id != prompt_id
        or type(receipt.asset_sha256) is not str
        or not _is_sha256_hex(receipt.asset_sha256)
        or type(receipt.accepted) is not bool
        or not receipt.accepted
        or type(receipt.reason_code) is not str
        or not receipt.reason_code
        or len(receipt.reason_code) > 64
    ):
        raise RuntimeError("timer playback receipt invalid")
    identity = "|".join(
        (
            str(receipt.turn_id),
            receipt.prompt_id,
            receipt.asset_sha256,
            receipt.reason_code,
        )
    )
    return uuid5(_PLAYBACK_RECEIPT_NAMESPACE, identity)


def _is_sha256_hex(value: str) -> bool:
    return len(value) == 64 and all(character in "0123456789abcdef" for character in value)
