from __future__ import annotations

import hmac
from collections.abc import Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal, Protocol, cast
from uuid import UUID

from tuntun_contracts.actions import ActionBinding

FACE_LIVENESS_STEPS = ("blink", "left", "right")
FACE_LIVENESS_SECONDS = 10
FACE_CHALLENGE_KIND = "face_liveness_v1"
MAX_LIVENESS_OBSERVATIONS = 32
MAX_LIVENESS_OBSERVATION_CHARS = 32
FaceChallengeState = Literal["open", "succeeded", "failed"]


@dataclass(frozen=True, slots=True)
class LivenessAcceptance:
    model_manifest_accepted: bool
    calibration_passed: bool
    printed_face_passed: bool
    screen_face_passed: bool
    injected_frame_passed: bool
    two_step_liveness_passed: bool

    @property
    def accepted(self) -> bool:
        return all(
            (
                self.model_manifest_accepted,
                self.calibration_passed,
                self.printed_face_passed,
                self.screen_face_passed,
                self.injected_frame_passed,
                self.two_step_liveness_passed,
            )
        )


@dataclass(frozen=True, slots=True)
class LivenessEvidence:
    accepted: bool
    challenge_id: UUID
    binding: ActionBinding
    observations: tuple[str, ...]
    observed_at: datetime
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class FaceChallenge:
    id: UUID
    kind: str
    binding: ActionBinding
    steps: tuple[str, str]
    state: FaceChallengeState
    issued_at: datetime
    expires_at: datetime
    snapshot_commitment: bytes
    consumed_at: datetime | None = None

    def __post_init__(self) -> None:
        _validate_challenge_fields(
            challenge_id=self.id,
            kind=self.kind,
            binding=self.binding,
            steps=self.steps,
            issued_at=self.issued_at,
            expires_at=self.expires_at,
            snapshot_commitment=self.snapshot_commitment,
            state=self.state,
            consumed_at=self.consumed_at,
        )

    def with_state(self, state: FaceChallengeState, consumed_at: datetime) -> FaceChallenge:
        return FaceChallenge(
            id=self.id,
            kind=self.kind,
            binding=self.binding,
            steps=self.steps,
            state=state,
            issued_at=self.issued_at,
            expires_at=self.expires_at,
            snapshot_commitment=self.snapshot_commitment,
            consumed_at=consumed_at,
        )


@dataclass(frozen=True, slots=True)
class FaceChallengeSnapshot:
    id: UUID
    kind: str
    binding: ActionBinding
    steps: tuple[str, str]
    issued_at: datetime
    expires_at: datetime
    snapshot_commitment: bytes

    def __post_init__(self) -> None:
        _validate_challenge_fields(
            challenge_id=self.id,
            kind=self.kind,
            binding=self.binding,
            steps=self.steps,
            issued_at=self.issued_at,
            expires_at=self.expires_at,
            snapshot_commitment=self.snapshot_commitment,
            state="open",
            consumed_at=None,
        )

    @classmethod
    def from_challenge(cls, challenge: FaceChallenge) -> FaceChallengeSnapshot:
        if challenge.state != "open":
            raise ValueError("face_challenge_invalid")
        return cls(
            id=challenge.id,
            kind=challenge.kind,
            binding=challenge.binding,
            steps=challenge.steps,
            issued_at=challenge.issued_at,
            expires_at=challenge.expires_at,
            snapshot_commitment=challenge.snapshot_commitment,
        )


class FaceChallengeBindingMismatch(PermissionError):
    """Authenticated challenge metadata does not match the supplied binding."""


class FaceChallengeRepositoryPort(Protocol):
    async def create(
        self,
        *,
        kind: str,
        binding: ActionBinding,
        issued_at: datetime,
        expires_at: datetime,
    ) -> FaceChallenge: ...

    async def get_open_snapshot(
        self, challenge_id: UUID, binding: ActionBinding, now: datetime
    ) -> FaceChallengeSnapshot: ...

    async def lock_open(
        self, challenge_id: UUID, binding: ActionBinding, now: datetime
    ) -> FaceChallenge: ...

    async def consume_success(
        self,
        challenge_id: UUID,
        binding: ActionBinding,
        now: datetime,
        *,
        expected_snapshot_commitment: bytes,
    ) -> None: ...

    async def consume_failed(self, challenge_id: UUID, reason: str, now: datetime) -> None: ...


class LandmarkClassifierPort(Protocol):
    def classify_ordered_steps(self, observations: Sequence[str]) -> tuple[str, ...]: ...


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class FaceLivenessUnitOfWorkPort(Protocol):
    identity_challenges: FaceChallengeRepositoryPort

    async def commit(self) -> None: ...


class FaceLivenessUnitOfWorkFactoryPort(Protocol):
    def __call__(self) -> AbstractAsyncContextManager[FaceLivenessUnitOfWorkPort]: ...


class FaceLivenessService:
    def __init__(
        self,
        uow_factory: FaceLivenessUnitOfWorkFactoryPort,
        landmark_model: LandmarkClassifierPort,
        clock: ClockPort,
    ) -> None:
        self._uow_factory = uow_factory
        self._landmarks = landmark_model
        self._clock = _require_clock(clock)

    async def start(self, binding: ActionBinding, *, now: datetime) -> FaceChallenge:
        del now
        async with self._uow_factory() as uow:
            issued_at = self._trusted_now()
            challenges = _require_challenge_repository(uow)
            challenge = await challenges.create(
                kind=FACE_CHALLENGE_KIND,
                binding=binding,
                issued_at=issued_at,
                expires_at=issued_at + timedelta(seconds=FACE_LIVENESS_SECONDS),
            )
            await uow.commit()
            return challenge

    async def verify(
        self,
        challenge_id: UUID,
        binding: ActionBinding,
        observations: Sequence[str],
        now: datetime,
    ) -> LivenessEvidence:
        del now
        try:
            async with self._uow_factory() as read_uow:
                read_now = self._trusted_now()
                read_challenges = _require_challenge_repository(read_uow)
                snapshot = await read_challenges.get_open_snapshot(
                    challenge_id,
                    binding,
                    read_now,
                )
        except FaceChallengeBindingMismatch:
            await self._consume_failed(challenge_id, "face_challenge_binding")
            raise PermissionError("face_challenge_binding") from None
        if read_now >= snapshot.expires_at:
            await self._consume_failed(challenge_id, "face_challenge_expired")
            raise PermissionError("face_challenge_expired")

        bounded_observations = _canonical_liveness_observations(observations)
        observed = self._landmarks.classify_ordered_steps(bounded_observations)

        async with self._uow_factory() as uow:
            final_now = self._trusted_now()
            challenges = _require_challenge_repository(uow)
            try:
                challenge = await challenges.lock_open(challenge_id, binding, final_now)
            except FaceChallengeBindingMismatch:
                await challenges.consume_failed(
                    challenge_id,
                    "face_challenge_changed",
                    final_now,
                )
                await uow.commit()
                raise PermissionError("face_challenge_changed") from None
            if challenge.binding != binding or not hmac.compare_digest(
                challenge.snapshot_commitment,
                snapshot.snapshot_commitment,
            ):
                await challenges.consume_failed(challenge.id, "face_challenge_changed", final_now)
                await uow.commit()
                raise PermissionError("face_challenge_changed")
            if final_now >= challenge.expires_at:
                await challenges.consume_failed(challenge.id, "face_challenge_expired", final_now)
                await uow.commit()
                raise PermissionError("face_challenge_expired")
            if observed != challenge.steps:
                await challenges.consume_failed(challenge.id, "face_challenge_sequence", final_now)
                await uow.commit()
                raise PermissionError("face_challenge_sequence")

            await challenges.consume_success(
                challenge.id,
                binding,
                final_now,
                expected_snapshot_commitment=snapshot.snapshot_commitment,
            )
            await uow.commit()
            return LivenessEvidence(
                accepted=True,
                challenge_id=challenge.id,
                binding=binding,
                observations=observed,
                observed_at=final_now,
                expires_at=min(
                    challenge.expires_at,
                    final_now + timedelta(seconds=FACE_LIVENESS_SECONDS),
                ),
            )

    async def _consume_failed(self, challenge_id: UUID, reason: str) -> None:
        async with self._uow_factory() as uow:
            failure_now = self._trusted_now()
            challenges = _require_challenge_repository(uow)
            await challenges.consume_failed(challenge_id, reason, failure_now)
            await uow.commit()

    def _trusted_now(self) -> datetime:
        value = self._clock.now()
        return _aware_datetime(value)


def _require_challenge_repository(uow: object) -> FaceChallengeRepositoryPort:
    repository = getattr(uow, "identity_challenges", None)
    required = (
        getattr(repository, "create", None),
        getattr(repository, "get_open_snapshot", None),
        getattr(repository, "lock_open", None),
        getattr(repository, "consume_success", None),
        getattr(repository, "consume_failed", None),
    )
    if repository is None or any(not callable(item) for item in required):
        raise RuntimeError("face_challenge_repository_missing")
    return cast(FaceChallengeRepositoryPort, repository)


def _require_clock(clock: object) -> ClockPort:
    now = getattr(clock, "now", None)
    if not callable(now):
        raise TypeError("face_clock_required")
    return cast(ClockPort, clock)


def _require_two_distinct_steps(steps: tuple[str, str]) -> None:
    allowed = set(FACE_LIVENESS_STEPS)
    if (
        type(steps) is not tuple
        or len(steps) != 2
        or steps[0] == steps[1]
        or any(type(step) is not str or step not in allowed for step in steps)
    ):
        raise ValueError("face_challenge_steps_distinct")


def _canonical_liveness_observations(observations: Sequence[str]) -> tuple[str, ...]:
    items: list[str] = []
    for item in observations:
        if len(items) >= MAX_LIVENESS_OBSERVATIONS:
            raise ValueError("face_liveness_observation_bounds")
        if (
            type(item) is not str
            or not 1 <= len(item) <= MAX_LIVENESS_OBSERVATION_CHARS
            or item not in FACE_LIVENESS_STEPS
        ):
            raise ValueError("face_liveness_observation_bounds")
        items.append(item)
    if not items:
        raise ValueError("face_liveness_observation_bounds")
    return tuple(items)


def _validate_challenge_fields(
    *,
    challenge_id: UUID,
    kind: str,
    binding: ActionBinding,
    steps: tuple[str, str],
    issued_at: datetime,
    expires_at: datetime,
    snapshot_commitment: bytes,
    state: str,
    consumed_at: datetime | None,
) -> None:
    if (
        type(challenge_id) is not UUID
        or type(kind) is not str
        or kind != FACE_CHALLENGE_KIND
        or type(binding) is not ActionBinding
        or type(state) is not str
        or state not in {"open", "succeeded", "failed"}
        or type(snapshot_commitment) is not bytes
        or len(snapshot_commitment) != 32
        or not _is_aware(issued_at)
        or not _is_aware(expires_at)
        or not issued_at < expires_at <= issued_at + timedelta(seconds=FACE_LIVENESS_SECONDS)
    ):
        raise ValueError("face_challenge_invalid")
    try:
        _require_two_distinct_steps(steps)
    except ValueError as exc:
        raise ValueError("face_challenge_invalid") from exc
    if state == "open":
        if consumed_at is not None:
            raise ValueError("face_challenge_invalid")
        return
    if consumed_at is None or not _is_aware(consumed_at):
        raise ValueError("face_challenge_invalid")
    if consumed_at < issued_at:
        raise ValueError("face_challenge_invalid")
    if state == "succeeded" and consumed_at >= expires_at:
        raise ValueError("face_challenge_invalid")


def _aware_datetime(value: datetime) -> datetime:
    if not _is_aware(value):
        raise ValueError("face_challenge_invalid")
    return value


def _is_aware(value: datetime | None) -> bool:
    return type(value) is datetime and value.tzinfo is not None and value.utcoffset() is not None
