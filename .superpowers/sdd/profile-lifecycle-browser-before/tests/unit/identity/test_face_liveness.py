# mypy: disable-error-code="no-untyped-def"
from __future__ import annotations

import asyncio
import hashlib
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import Commitment, canonical_bytes, canonical_mapping_bytes
from tuntun_core.services.identity.face_liveness import (
    FACE_LIVENESS_SECONDS,
    FaceChallenge,
    FaceChallengeBindingMismatch,
    FaceChallengeSnapshot,
    FaceLivenessService,
    FaceLivenessUnitOfWorkFactoryPort,
)

NOW = datetime(2026, 8, 27, 8, 45, tzinfo=UTC)
COMMITMENT = b"c" * 32


def binding(*, session_id: UUID | None = None, subject_id: UUID | None = None) -> ActionBinding:
    return ActionBinding(
        household_id=UUID("11111111-1111-4111-8111-111111111111"),
        proposal_id=UUID("22222222-2222-4222-8222-222222222222"),
        turn_id=UUID("33333333-3333-4333-8333-333333333333"),
        idempotency_key=UUID("44444444-4444-4444-8444-444444444444"),
        action_name="identity.face_liveness",
        resource_type="identity",
        resource_id=subject_id,
        parameter_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="test-key-v1",
            value_b64="A" * 43 + "=",
        ),
        policy_version="phase1-v1",
        session_id=session_id or UUID("55555555-5555-4555-8555-555555555555"),
        subject_id=subject_id,
    )


class SequenceSteps:
    def __init__(self, *values: tuple[str, str]) -> None:
        self._values = list(values)

    def two_distinct(self, allowed: Sequence[str]) -> tuple[str, str]:
        del allowed
        if not self._values:
            return ("blink", "left")
        return self._values.pop(0)


class Landmarks:
    def __init__(self) -> None:
        self.calls = 0

    def classify_ordered_steps(self, observations: Sequence[str]) -> tuple[str, ...]:
        self.calls += 1
        return tuple(observations)


class Clock:
    def __init__(self, *values: datetime) -> None:
        self._values = list(values)

    def now(self) -> datetime:
        if self._values:
            return self._values.pop(0)
        return NOW


class ChallengeRepository:
    def __init__(self, steps: SequenceSteps | None = None) -> None:
        self.challenges: dict[UUID, FaceChallenge] = {}
        self.failures: dict[UUID, str] = {}
        self.successes = 0
        self.steps = steps or SequenceSteps()

    async def create(
        self,
        *,
        kind: str,
        binding: ActionBinding,
        issued_at: datetime,
        expires_at: datetime,
    ) -> FaceChallenge:
        challenge_id = uuid4()
        steps = self.steps.two_distinct(("blink", "left", "right"))
        if (
            type(steps) is not tuple
            or len(steps) != 2
            or steps[0] == steps[1]
            or any(step not in {"blink", "left", "right"} for step in steps)
        ):
            raise ValueError("face_challenge_steps_distinct")
        challenge = FaceChallenge(
            id=challenge_id,
            kind=kind,
            binding=binding,
            steps=steps,
            state="open",
            issued_at=issued_at,
            expires_at=expires_at,
            snapshot_commitment=snapshot_commitment(
                challenge_id=challenge_id,
                kind=kind,
                binding=binding,
                steps=steps,
                issued_at=issued_at,
                expires_at=expires_at,
            ),
        )
        self.challenges[challenge.id] = challenge
        return challenge

    async def get_open_snapshot(
        self, challenge_id: UUID, supplied_binding: ActionBinding, now: datetime
    ) -> FaceChallengeSnapshot:
        challenge = await self.lock_open(challenge_id, supplied_binding, now)
        return FaceChallengeSnapshot.from_challenge(challenge)

    async def lock_open(
        self, challenge_id: UUID, supplied_binding: ActionBinding, now: datetime
    ) -> FaceChallenge:
        del now
        challenge = self.challenges[challenge_id]
        if challenge.state != "open":
            raise PermissionError("face_challenge_consumed")
        if challenge.binding != supplied_binding:
            raise FaceChallengeBindingMismatch("face_challenge_binding")
        return challenge

    async def consume_success(
        self,
        challenge_id: UUID,
        supplied_binding: ActionBinding,
        now: datetime,
        *,
        expected_snapshot_commitment: bytes,
    ) -> None:
        challenge = self.challenges[challenge_id]
        if challenge.state != "open":
            raise PermissionError("face_challenge_consumed")
        if (
            challenge.binding != supplied_binding
            or challenge.snapshot_commitment != expected_snapshot_commitment
        ):
            raise PermissionError("face_challenge_changed")
        self.successes += 1
        self.challenges[challenge_id] = challenge.with_state("succeeded", now)

    async def consume_failed(self, challenge_id: UUID, reason: str, now: datetime) -> None:
        challenge = self.challenges[challenge_id]
        if challenge.state != "open":
            raise PermissionError("face_challenge_consumed")
        self.failures[challenge_id] = reason
        self.challenges[challenge_id] = challenge.with_state("failed", now)


class ChallengeUow:
    def __init__(self, repository: ChallengeRepository) -> None:
        self.identity_challenges = repository
        self.commits = 0

    async def __aenter__(self) -> ChallengeUow:
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        return None

    async def commit(self) -> None:
        self.commits += 1


class ChallengeUowFactory:
    def __init__(self, repository: ChallengeRepository) -> None:
        self.repository = repository
        self.uows: list[ChallengeUow] = []

    def __call__(self) -> ChallengeUow:
        uow = ChallengeUow(self.repository)
        self.uows.append(uow)
        return uow


def service(
    repository: ChallengeRepository,
    steps: SequenceSteps | None = None,
    clock: Clock | None = None,
    landmarks: Landmarks | None = None,
) -> FaceLivenessService:
    repository.steps = steps or SequenceSteps()
    return FaceLivenessService(
        cast(FaceLivenessUnitOfWorkFactoryPort, ChallengeUowFactory(repository)),
        landmarks or Landmarks(),
        clock or Clock(NOW),
    )


def test_face_liveness_requires_trusted_clock() -> None:
    factory = cast(FaceLivenessUnitOfWorkFactoryPort, ChallengeUowFactory(ChallengeRepository()))
    with pytest.raises(TypeError):
        FaceLivenessService(factory, Landmarks())  # type: ignore[call-arg]
    with pytest.raises(TypeError, match="face_clock_required"):
        FaceLivenessService(factory, Landmarks(), None)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_face_challenge_is_two_distinct_bound_ordered_and_single_use() -> None:
    repository = ChallengeRepository()
    challenge = await service(repository, SequenceSteps(("blink", "left"))).start(
        binding(subject_id=UUID("66666666-6666-4666-8666-666666666666")),
        now=NOW,
    )

    evidence = await service(repository).verify(
        challenge.id,
        challenge.binding,
        ("blink", "left"),
        NOW + timedelta(seconds=4),
    )

    assert challenge.steps == ("blink", "left")
    assert challenge.expires_at == NOW + timedelta(seconds=FACE_LIVENESS_SECONDS)
    assert evidence.accepted is True
    assert evidence.expires_at <= NOW + timedelta(seconds=14)
    with pytest.raises(PermissionError, match="face_challenge_consumed"):
        await service(repository).verify(
            challenge.id,
            challenge.binding,
            ("blink", "left"),
            NOW + timedelta(seconds=5),
        )


@pytest.mark.asyncio
async def test_stale_reordered_replay_and_binding_mismatch_fail_closed() -> None:
    repository = ChallengeRepository()
    live = service(
        repository,
        SequenceSteps(("left", "right"), ("blink", "right"), ("blink", "left")),
        clock=Clock(
            NOW,
            NOW + timedelta(seconds=2),
            NOW + timedelta(seconds=2),
            NOW,
            NOW + timedelta(seconds=10),
            NOW + timedelta(seconds=10),
            NOW,
            NOW + timedelta(seconds=2),
            NOW + timedelta(seconds=2),
        ),
    )

    reordered = await live.start(binding(), now=NOW)
    with pytest.raises(PermissionError, match="face_challenge_sequence"):
        await live.verify(
            reordered.id, reordered.binding, ("right", "left"), NOW + timedelta(seconds=2)
        )
    assert repository.failures[reordered.id] == "face_challenge_sequence"

    expired = await live.start(binding(), now=NOW)
    with pytest.raises(PermissionError, match="face_challenge_expired"):
        await live.verify(expired.id, expired.binding, ("blink", "right"), expired.expires_at)
    assert repository.failures[expired.id] == "face_challenge_expired"

    mismatched = await live.start(
        binding(subject_id=UUID("66666666-6666-4666-8666-666666666666")), now=NOW
    )
    other_binding = mismatched.binding.model_copy(update={"session_id": uuid4()})
    with pytest.raises(PermissionError, match="face_challenge_binding"):
        await live.verify(
            mismatched.id, other_binding, ("blink", "left"), NOW + timedelta(seconds=2)
        )
    assert repository.failures[mismatched.id] == "face_challenge_binding"


@pytest.mark.asyncio
@pytest.mark.parametrize("reason", ["face_challenge_binding", "face_challenge_expired"])
async def test_early_denial_closes_read_transaction_before_consuming_failure(reason: str) -> None:
    repository = ChallengeRepository()
    landmarks = Landmarks()
    active = False
    transactions: list[ChallengeUow] = []

    @asynccontextmanager
    async def exclusive_uow() -> AsyncIterator[ChallengeUow]:
        nonlocal active
        # Model the shared production transaction lease without waiting on a
        # nested acquisition: a sequencing regression must fail, not hang.
        assert not active, "face liveness attempted a nested transaction"
        active = True
        try:
            async with ChallengeUow(repository) as uow:
                transactions.append(uow)
                yield uow
        finally:
            active = False

    read_at = NOW + timedelta(seconds=10 if reason == "face_challenge_expired" else 2)
    consumed_at = NOW + timedelta(seconds=11)
    live = FaceLivenessService(
        exclusive_uow,
        landmarks,
        Clock(NOW, read_at, consumed_at),
    )
    challenge = await live.start(binding(), now=NOW)
    supplied_binding = (
        binding(session_id=UUID("77777777-7777-4777-8777-777777777777"))
        if reason == "face_challenge_binding"
        else challenge.binding
    )

    with pytest.raises(PermissionError, match=f"^{reason}$"):
        await live.verify(challenge.id, supplied_binding, ("blink", "left"), NOW)

    assert not active
    assert [uow.commits for uow in transactions] == [1, 0, 1]
    assert repository.failures == {challenge.id: reason}
    assert repository.challenges[challenge.id].state == "failed"
    assert repository.challenges[challenge.id].consumed_at == consumed_at
    assert repository.successes == 0
    assert landmarks.calls == 0


@pytest.mark.asyncio
async def test_invalid_generator_cannot_create_replayable_challenge() -> None:
    with pytest.raises(ValueError, match="face_challenge_steps_distinct"):
        await service(ChallengeRepository(), SequenceSteps(("blink", "blink"))).start(
            binding(), now=NOW
        )


@pytest.mark.asyncio
async def test_concurrent_verify_consumes_challenge_exactly_once() -> None:
    repository = InterleavingChallengeRepository()
    live = service(repository, SequenceSteps(("blink", "left")))
    challenge = await live.start(binding(), now=NOW)

    results = await asyncio.gather(
        live.verify(challenge.id, challenge.binding, ("blink", "left"), NOW + timedelta(seconds=2)),
        live.verify(challenge.id, challenge.binding, ("blink", "left"), NOW + timedelta(seconds=2)),
        return_exceptions=True,
    )

    accepted = [item for item in results if not isinstance(item, BaseException)]
    rejected = [item for item in results if isinstance(item, PermissionError)]
    assert len(accepted) == 1
    assert len(rejected) == 1
    assert str(rejected[0]) == "face_challenge_consumed"
    assert repository.successes == 1


@pytest.mark.asyncio
async def test_snapshot_commitment_change_between_inference_and_consume_fails_closed() -> None:
    repository = MutatingSnapshotRepository()
    live = service(repository, SequenceSteps(("blink", "left")))
    challenge = await live.start(binding(), now=NOW)

    with pytest.raises(PermissionError, match="face_challenge_changed"):
        await live.verify(
            challenge.id, challenge.binding, ("blink", "left"), NOW + timedelta(seconds=2)
        )

    assert repository.successes == 0


@pytest.mark.asyncio
async def test_final_expiry_is_reread_inside_consume_transaction() -> None:
    repository = ExpiringOnRelockRepository()
    live = service(
        repository,
        SequenceSteps(("blink", "left")),
        clock=Clock(NOW, NOW + timedelta(seconds=2), NOW + timedelta(seconds=2)),
    )
    challenge = await live.start(binding(), now=NOW)

    with pytest.raises(PermissionError, match="face_challenge_expired"):
        await live.verify(
            challenge.id, challenge.binding, ("blink", "left"), NOW + timedelta(seconds=2)
        )

    assert repository.failures[challenge.id] == "face_challenge_expired"


@pytest.mark.asyncio
async def test_verify_uses_fresh_clock_at_final_relock_not_caller_time() -> None:
    repository = ChallengeRepository()
    live = service(
        repository,
        SequenceSteps(("blink", "left")),
        clock=Clock(NOW, NOW + timedelta(seconds=2), NOW + timedelta(seconds=11)),
    )
    challenge = await live.start(binding(), now=NOW - timedelta(days=365))

    with pytest.raises(PermissionError, match="face_challenge_expired"):
        await live.verify(
            challenge.id,
            challenge.binding,
            ("blink", "left"),
            NOW - timedelta(days=365),
        )

    assert repository.failures[challenge.id] == "face_challenge_expired"


@pytest.mark.asyncio
async def test_verify_ignores_forged_caller_now_when_trusted_clock_is_current() -> None:
    repository = ChallengeRepository()
    live = service(
        repository,
        SequenceSteps(("blink", "left")),
        clock=Clock(NOW, NOW + timedelta(seconds=2), NOW + timedelta(seconds=2)),
    )
    challenge = await live.start(binding(), now=NOW + timedelta(days=365))

    evidence = await live.verify(
        challenge.id,
        challenge.binding,
        ("blink", "left"),
        NOW + timedelta(days=365),
    )

    assert evidence.accepted is True
    assert evidence.observed_at == NOW + timedelta(seconds=2)


@pytest.mark.asyncio
async def test_liveness_rejects_unbounded_observations_before_classifier() -> None:
    repository = ChallengeRepository()
    landmarks = Landmarks()
    live = service(repository, SequenceSteps(("blink", "left")), landmarks=landmarks)
    challenge = await live.start(binding(), now=NOW)

    with pytest.raises(ValueError, match="face_liveness_observation_bounds"):
        await live.verify(
            challenge.id,
            challenge.binding,
            tuple("blink" for _ in range(33)),
            NOW + timedelta(seconds=2),
        )

    assert landmarks.calls == 0


@pytest.mark.asyncio
async def test_missing_challenge_repository_seam_fails_closed() -> None:
    class MissingChallengeUow:
        async def __aenter__(self) -> MissingChallengeUow:
            return self

        async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
            return None

        async def commit(self) -> None:
            raise AssertionError("commit must not run without challenge repository")

    with pytest.raises(RuntimeError, match="face_challenge_repository_missing"):
        await FaceLivenessService(
            cast(FaceLivenessUnitOfWorkFactoryPort, MissingChallengeUow),
            Landmarks(),
            Clock(NOW),
        ).start(binding(), now=NOW)


def test_face_challenge_runtime_invariants_reject_corrupt_rows() -> None:
    valid = {
        "id": uuid4(),
        "kind": "face_liveness_v1",
        "binding": binding(),
        "steps": ("blink", "left"),
        "state": "open",
        "issued_at": NOW,
        "expires_at": NOW + timedelta(seconds=10),
        "snapshot_commitment": COMMITMENT,
        "consumed_at": None,
    }
    corruptions: tuple[dict[str, object], ...] = (
        {"kind": "other"},
        {"binding": object()},
        {"steps": ["blink", "left"]},
        {"steps": ("blink", "blink")},
        {"steps": ("blink", "jump")},
        {"steps": ("blink", 1)},
        {"state": b"open"},
        {"issued_at": datetime(2026, 8, 27, 8, 45)},
        {"expires_at": NOW + timedelta(seconds=11)},
        {"snapshot_commitment": b"short"},
        {"state": "open", "consumed_at": NOW},
        {"state": "succeeded", "consumed_at": None},
        {"state": "succeeded", "consumed_at": NOW + timedelta(seconds=10)},
    )

    for corruption in corruptions:
        with pytest.raises(ValueError, match="face_challenge_invalid"):
            FaceChallenge(**(valid | corruption))  # type: ignore[arg-type]

    failed_at_expiry = FaceChallenge(
        **(
            valid
            | {  # type: ignore[arg-type]
                "state": "failed",
                "consumed_at": NOW + timedelta(seconds=10),
            }
        )
    )
    assert failed_at_expiry.state == "failed"


class InterleavingChallengeRepository(ChallengeRepository):
    def __init__(self) -> None:
        super().__init__()
        self._lock_calls = 0
        self._both_locked = asyncio.Event()
        self._consume_lock = asyncio.Lock()

    async def get_open_snapshot(
        self, challenge_id: UUID, supplied_binding: ActionBinding, now: datetime
    ) -> FaceChallengeSnapshot:
        challenge = await ChallengeRepository.lock_open(self, challenge_id, supplied_binding, now)
        return FaceChallengeSnapshot.from_challenge(challenge)

    async def lock_open(
        self, challenge_id: UUID, supplied_binding: ActionBinding, now: datetime
    ) -> FaceChallenge:
        self._lock_calls += 1
        if self._lock_calls in {1, 2}:
            if self._lock_calls == 1:
                await self._both_locked.wait()
            else:
                self._both_locked.set()
        return await super().lock_open(challenge_id, supplied_binding, now)

    async def consume_success(
        self,
        challenge_id: UUID,
        supplied_binding: ActionBinding,
        now: datetime,
        *,
        expected_snapshot_commitment: bytes,
    ) -> None:
        async with self._consume_lock:
            await super().consume_success(
                challenge_id,
                supplied_binding,
                now,
                expected_snapshot_commitment=expected_snapshot_commitment,
            )


class MutatingSnapshotRepository(ChallengeRepository):
    def __init__(self) -> None:
        super().__init__()
        self._snapshotted: set[UUID] = set()

    async def get_open_snapshot(
        self, challenge_id: UUID, supplied_binding: ActionBinding, now: datetime
    ) -> FaceChallengeSnapshot:
        snapshot = await super().get_open_snapshot(challenge_id, supplied_binding, now)
        self._snapshotted.add(challenge_id)
        return snapshot

    async def lock_open(
        self, challenge_id: UUID, supplied_binding: ActionBinding, now: datetime
    ) -> FaceChallenge:
        challenge = await super().lock_open(challenge_id, supplied_binding, now)
        if challenge_id in self._snapshotted:
            changed = FaceChallenge(
                id=challenge.id,
                kind=challenge.kind,
                binding=challenge.binding,
                steps=("left", "right"),
                state=challenge.state,
                issued_at=challenge.issued_at,
                expires_at=challenge.expires_at,
                snapshot_commitment=b"x" * 32,
                consumed_at=challenge.consumed_at,
            )
            self.challenges[challenge_id] = changed
            return changed
        return challenge


class ExpiringOnRelockRepository(ChallengeRepository):
    def __init__(self) -> None:
        super().__init__()
        self._snapshotted: set[UUID] = set()

    async def get_open_snapshot(
        self, challenge_id: UUID, supplied_binding: ActionBinding, now: datetime
    ) -> FaceChallengeSnapshot:
        snapshot = await super().get_open_snapshot(challenge_id, supplied_binding, now)
        self._snapshotted.add(challenge_id)
        return snapshot

    async def lock_open(
        self, challenge_id: UUID, supplied_binding: ActionBinding, now: datetime
    ) -> FaceChallenge:
        challenge = await super().lock_open(challenge_id, supplied_binding, now)
        if challenge_id in self._snapshotted:
            expired = FaceChallenge(
                id=challenge.id,
                kind=challenge.kind,
                binding=challenge.binding,
                steps=challenge.steps,
                state=challenge.state,
                issued_at=challenge.issued_at,
                expires_at=now,
                snapshot_commitment=challenge.snapshot_commitment,
                consumed_at=challenge.consumed_at,
            )
            self.challenges[challenge_id] = expired
            return expired
        return challenge


def snapshot_commitment(
    *,
    challenge_id: UUID,
    kind: str,
    binding: ActionBinding,
    steps: tuple[str, str],
    issued_at: datetime,
    expires_at: datetime,
) -> bytes:
    return hashlib.sha256(
        canonical_mapping_bytes(
            {
                "binding": canonical_bytes(binding),
                "challenge_id": challenge_id,
                "expires_at": expires_at,
                "issued_at": issued_at,
                "kind": kind,
                "steps": steps,
            }
        )
    ).digest()
