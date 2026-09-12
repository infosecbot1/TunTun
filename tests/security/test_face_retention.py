# mypy: disable-error-code="no-untyped-def"
from __future__ import annotations

import asyncio
import threading
import time
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from tuntun_contracts.identity import IdentityEvidence
from tuntun_core.adapters.identity.face_yunet_sface import YuNetSFaceAdapter
from tuntun_core.adapters.identity.worker import BoundedIdentityWorker
from tuntun_core.services.identity.face_enrollment import MAX_FRAME_BYTES, BoundedFrameHandle

NOW = datetime(2026, 8, 27, 9, 0, tzinfo=UTC)
SUBJECT_A = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")


def observation() -> IdentityEvidence:
    return IdentityEvidence(
        modality="face",
        subject_id=SUBJECT_A,
        confidence_micros=900_000,
        quality_micros=900_000,
        liveness_accepted=True,
        model_version="face-yunet-sface:synthetic-v1",
        observed_at=NOW,
        expires_at=NOW + timedelta(seconds=10),
    )


class Model:
    model_id = "face-yunet-sface"
    revision = "synthetic-v1"
    all_files_verified = True


class Registry:
    def require_activated(self, model_id: str, purpose: str) -> object:
        assert model_id == "face-yunet-sface"
        assert purpose == "face_personalization"
        return Model()


class CallerAuthoredRegistry:
    pass


class Clock:
    def __init__(self, *values: datetime) -> None:
        self._values = list(values)

    def now(self) -> datetime:
        if self._values:
            return self._values.pop(0)
        return NOW


class NaiveClock:
    def now(self) -> datetime:
        return datetime(2026, 8, 27, 9, 0)


class Backend:
    def __init__(self, *, model_version: str = "face-yunet-sface:synthetic-v1") -> None:
        self.model_version = model_version
        self.seen: list[bytes] = []

    def observe(self, frames: Sequence[memoryview], model: object) -> tuple[IdentityEvidence, ...]:
        del model
        self.seen = [bytes(frame) for frame in frames]
        return (
            observation().model_copy(update={"model_version": self.model_version}),
            observation().model_copy(update={"model_version": self.model_version}),
            observation().model_copy(update={"model_version": self.model_version}),
            observation().model_copy(update={"model_version": self.model_version}),
            observation().model_copy(update={"model_version": self.model_version}),
        )


def frame_set(sentinel: bytes = b"FACE_SENTINEL_DO_NOT_RETAIN") -> tuple[BoundedFrameHandle, ...]:
    return tuple(BoundedFrameHandle(bytearray(sentinel + bytes([index]))) for index in range(5))


@pytest.mark.asyncio
async def test_frame_sentinel_is_wiped_after_successful_match() -> None:
    backend = Backend()
    worker = BoundedIdentityWorker(max_pending=1)
    frames = frame_set()
    try:
        evidence = await YuNetSFaceAdapter(Registry(), worker, backend, Clock(NOW)).observe(
            frames, Model(), now=NOW
        )
    finally:
        worker.shutdown()

    assert evidence.subject_id == SUBJECT_A
    assert backend.seen and all(b"FACE_SENTINEL_DO_NOT_RETAIN" in item for item in backend.seen)
    assert all(frame.cleared for frame in frames)
    assert all(b"FACE_SENTINEL_DO_NOT_RETAIN" not in bytes(frame.view()) for frame in frames)


def test_adapter_requires_trusted_clock() -> None:
    worker = BoundedIdentityWorker(max_pending=1)
    try:
        with pytest.raises(TypeError):
            YuNetSFaceAdapter(Registry(), worker, Backend())  # type: ignore[call-arg]
        with pytest.raises(TypeError, match="face_clock_required"):
            YuNetSFaceAdapter(Registry(), worker, Backend(), None)  # type: ignore[arg-type]
    finally:
        worker.shutdown()


@pytest.mark.asyncio
async def test_adapter_uses_trusted_clock_and_allows_omitted_caller_now() -> None:
    worker = BoundedIdentityWorker(max_pending=1)
    frames = frame_set()
    try:
        evidence = await YuNetSFaceAdapter(Registry(), worker, Backend(), Clock(NOW)).observe(
            frames,
            Model(),
        )
    finally:
        worker.shutdown()

    assert evidence.subject_id == SUBJECT_A
    assert evidence.observed_at == NOW
    assert all(frame.cleared for frame in frames)


@pytest.mark.asyncio
async def test_adapter_rejects_forged_caller_now_and_invalid_clock() -> None:
    worker = BoundedIdentityWorker(max_pending=1)
    forged_frames = frame_set()
    invalid_clock_frames = frame_set()
    try:
        forged = await YuNetSFaceAdapter(Registry(), worker, Backend(), Clock(NOW)).observe(
            forged_frames,
            Model(),
            now=NOW + timedelta(days=365),
        )
        with pytest.raises(ValueError, match="face_clock_invalid"):
            await YuNetSFaceAdapter(Registry(), worker, Backend(), NaiveClock()).observe(
                invalid_clock_frames,
                Model(),
                now=NOW,
            )
    finally:
        worker.shutdown()

    assert forged.subject_id == SUBJECT_A
    assert forged.observed_at == NOW
    assert all(frame.cleared for frame in forged_frames)
    assert all(frame.cleared for frame in invalid_clock_frames)


@pytest.mark.asyncio
async def test_adapter_requires_concrete_registry_verifier() -> None:
    worker = BoundedIdentityWorker(max_pending=1)
    frames = frame_set()
    try:
        with pytest.raises(PermissionError, match="face_model_registry_verifier_required"):
            await YuNetSFaceAdapter(
                CallerAuthoredRegistry(), worker, Backend(), Clock(NOW)
            ).observe(
                frames,
                Model(),
                now=NOW,
            )
    finally:
        worker.shutdown()
    assert all(frame.cleared for frame in frames)


@pytest.mark.asyncio
async def test_adapter_rejects_wrong_registry_verified_model_revision_and_wipes_frames() -> None:
    worker = BoundedIdentityWorker(max_pending=1)
    frames = frame_set()
    try:
        evidence = await YuNetSFaceAdapter(
            Registry(),
            worker,
            Backend(model_version="face-yunet-sface:caller-authored"),
            Clock(NOW),
        ).observe(
            frames,
            Model(),
            now=NOW,
        )
    finally:
        worker.shutdown()

    assert evidence.subject_id is None
    assert evidence.model_version == "unaccepted:model_not_accepted"
    assert all(frame.cleared for frame in frames)


@pytest.mark.asyncio
async def test_adapter_invalid_frame_counts_are_wiped_before_rejection() -> None:
    worker = BoundedIdentityWorker(max_pending=1)
    too_few = frame_set()[:4]
    too_many = frame_set() + tuple(
        BoundedFrameHandle(bytearray(b"extra" + bytes([index]))) for index in range(6)
    )
    try:
        with pytest.raises(ValueError, match="face_frame_count_bounds"):
            await YuNetSFaceAdapter(Registry(), worker, Backend(), Clock(NOW)).observe(
                too_few, Model(), now=NOW
            )
        with pytest.raises(ValueError, match="face_frame_count_bounds"):
            await YuNetSFaceAdapter(Registry(), worker, Backend(), Clock(NOW)).observe(
                too_many, Model(), now=NOW
            )
    finally:
        worker.shutdown()

    assert all(frame.cleared for frame in too_few)
    assert all(frame.cleared for frame in too_many)


def test_frame_handle_global_cap_cannot_be_overridden_upward() -> None:
    with pytest.raises(ValueError, match="face_frame_bounds"):
        BoundedFrameHandle(bytearray(b"x" * (MAX_FRAME_BYTES + 1)), max_bytes=MAX_FRAME_BYTES + 1)


@pytest.mark.asyncio
async def test_frames_are_wiped_when_match_is_cancelled() -> None:
    started = threading.Event()
    release = threading.Event()

    class BlockingBackend:
        def observe(
            self,
            frames: Sequence[memoryview],
            model: object,
        ) -> tuple[IdentityEvidence, ...]:
            del frames, model
            started.set()
            release.wait(timeout=5)
            return (observation(),) * 5

    worker = BoundedIdentityWorker(max_pending=1)
    frames = frame_set()
    task = asyncio.create_task(
        YuNetSFaceAdapter(Registry(), worker, BlockingBackend(), Clock(NOW)).observe(
            frames, Model(), now=NOW
        )
    )
    await asyncio.wait_for(asyncio.to_thread(started.wait, 5), timeout=6)
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task
    assert all(frame.cleared for frame in frames)
    release.set()
    worker.shutdown()


class ScalarStop(BaseException):
    pass


@pytest.mark.asyncio
async def test_scalar_base_exception_preserves_primary_and_wipes_frames() -> None:
    class ExplodingBackend:
        def observe(
            self, frames: Sequence[memoryview], model: object
        ) -> tuple[IdentityEvidence, ...]:
            del frames, model
            raise ScalarStop("scripted scalar stop")

    worker = BoundedIdentityWorker(max_pending=1)
    frames = frame_set()
    try:
        with pytest.raises(ScalarStop, match="scripted scalar stop"):
            await YuNetSFaceAdapter(Registry(), worker, ExplodingBackend(), Clock(NOW)).observe(
                frames,
                Model(),
                now=NOW,
            )
    finally:
        worker.shutdown()
    assert all(frame.cleared for frame in frames)


@pytest.mark.asyncio
async def test_cleanup_failure_preserves_primary_and_is_observable() -> None:
    class ExplodingBackend:
        def observe(
            self, frames: Sequence[memoryview], model: object
        ) -> tuple[IdentityEvidence, ...]:
            del frames, model
            raise ScalarStop("scripted scalar stop")

    worker = BoundedIdentityWorker(max_pending=1)
    adapter = YuNetSFaceAdapter(Registry(), worker, ExplodingBackend(), Clock(NOW))
    frames = frame_set()

    def raising_clear() -> None:
        raise RuntimeError("scripted_cleanup_failure")

    frames[0].clear = raising_clear  # type: ignore[method-assign]
    try:
        with pytest.raises(ScalarStop, match="scripted scalar stop"):
            await adapter.observe(frames, Model(), now=NOW)
    finally:
        worker.shutdown()

    assert adapter.last_cleanup_error is not None


@pytest.mark.asyncio
async def test_worker_cleans_late_result_after_cancellation() -> None:
    started = threading.Event()
    release = threading.Event()

    class LateResult:
        def __init__(self) -> None:
            self.cleared = False

        def clear(self) -> None:
            self.cleared = True

    result = LateResult()
    worker = BoundedIdentityWorker(max_pending=1)

    def slow_result() -> LateResult:
        started.set()
        release.wait(timeout=5)
        return result

    task = asyncio.create_task(worker.run(slow_result, cleanup=lambda item: item.clear()))
    await asyncio.wait_for(asyncio.to_thread(started.wait, 5), timeout=6)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    release.set()
    worker.shutdown()

    assert result.cleared is True


@pytest.mark.asyncio
async def test_worker_late_cleanup_failure_is_sticky_and_observable() -> None:
    started = threading.Event()
    release = threading.Event()
    worker = BoundedIdentityWorker(max_pending=1)

    def slow_result() -> object:
        started.set()
        release.wait(timeout=5)
        return object()

    def cleanup(_item: object) -> None:
        raise RuntimeError("scripted_late_cleanup_failure")

    task = asyncio.create_task(worker.run(slow_result, cleanup=cleanup))
    await asyncio.wait_for(asyncio.to_thread(started.wait, 5), timeout=6)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    release.set()
    for _ in range(100):
        if worker.late_cleanup_error is not None:
            break
        await asyncio.sleep(0.01)
    assert worker.late_cleanup_error is not None

    with pytest.raises(RuntimeError, match="identity_worker_late_cleanup_failed"):
        await worker.run(lambda: object())
    with pytest.raises(RuntimeError, match="identity_worker_late_cleanup_failed"):
        worker.shutdown()


@pytest.mark.asyncio
async def test_worker_holds_slot_until_late_cleanup_records_sticky_failure() -> None:
    started = threading.Event()
    release = threading.Event()
    second_started = threading.Event()
    worker = BoundedIdentityWorker(max_pending=1)

    def slow_result() -> object:
        started.set()
        release.wait(timeout=5)
        return object()

    def second_result() -> object:
        second_started.set()
        return object()

    def cleanup(_item: object) -> None:
        raise RuntimeError("scripted_late_cleanup_failure")

    first = asyncio.create_task(worker.run(slow_result, cleanup=cleanup))
    await asyncio.wait_for(asyncio.to_thread(started.wait, 5), timeout=6)
    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await first

    second = asyncio.create_task(worker.run(second_result))
    await asyncio.sleep(0.05)
    assert second_started.is_set() is False

    with pytest.raises(RuntimeError, match="identity_worker_overflow"):
        await second
    assert second_started.is_set() is False

    release.set()
    for _ in range(100):
        if worker.late_cleanup_error is not None:
            break
        await asyncio.sleep(0.01)
    assert worker.late_cleanup_error is not None

    with pytest.raises(RuntimeError, match="identity_worker_late_cleanup_failed"):
        await worker.run(second_result)
    with pytest.raises(RuntimeError, match="identity_worker_late_cleanup_failed"):
        worker.shutdown()


@pytest.mark.asyncio
async def test_worker_overflow_fails_immediately_without_starting_or_queueing_work() -> None:
    started = threading.Event()
    release = threading.Event()
    overflow_started = threading.Event()
    worker = BoundedIdentityWorker(max_pending=1)

    def slow_result() -> object:
        started.set()
        release.wait(timeout=5)
        return object()

    def overflow_result() -> object:
        overflow_started.set()
        return object()

    first = asyncio.create_task(worker.run(slow_result))
    await asyncio.wait_for(asyncio.to_thread(started.wait, 5), timeout=6)

    with pytest.raises(RuntimeError, match="identity_worker_overflow"):
        await asyncio.wait_for(worker.run(overflow_result), timeout=0.05)
    assert overflow_started.is_set() is False

    release.set()
    await first
    worker.shutdown()
    assert overflow_started.is_set() is False


def test_worker_releases_cancelled_slot_after_origin_loop_closes() -> None:
    started = threading.Event()
    release = threading.Event()
    worker = BoundedIdentityWorker(max_pending=1)

    class LateResult:
        def __init__(self) -> None:
            self.cleared = False

        def clear(self) -> None:
            self.cleared = True

    result = LateResult()

    def slow_result() -> LateResult:
        started.set()
        release.wait(timeout=5)
        return result

    async def cancel_from_short_lived_loop() -> None:
        task = asyncio.create_task(worker.run(slow_result, cleanup=lambda item: item.clear()))
        await asyncio.wait_for(asyncio.to_thread(started.wait, 5), timeout=6)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(cancel_from_short_lived_loop())
    release.set()
    for _ in range(100):
        if result.cleared:
            break
        time.sleep(0.01)
    assert result.cleared is True

    async def run_after_loop_close() -> str:
        return await asyncio.wait_for(worker.run(lambda: "ok"), timeout=1)

    try:
        assert asyncio.run(run_after_loop_close()) == "ok"
    finally:
        worker.shutdown()
