from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, cast

from tuntun_contracts.identity import IdentityEvidence
from tuntun_core.adapters.identity.worker import BoundedIdentityWorker
from tuntun_core.services.identity.face_enrollment import (
    BoundedFrameHandle,
    _clear_owned_frames,
    resolve_face_consensus,
)

FACE_MODEL_ID = "face-yunet-sface"
FACE_PURPOSE = "face_personalization"


class FaceRegistryPort(Protocol):
    def require_activated(self, model_id: str, purpose: str) -> object: ...


class FaceBackendPort(Protocol):
    def observe(
        self,
        frames: Sequence[memoryview],
        model: object,
    ) -> Sequence[IdentityEvidence]: ...


class ClockPort(Protocol):
    def now(self) -> datetime: ...


@dataclass(frozen=True, slots=True)
class ActivatedFaceModel:
    model_id: str
    revision: str

    @property
    def version(self) -> str:
        return f"{self.model_id}:{self.revision}"


class YuNetSFaceAdapter:
    def __init__(
        self,
        registry: FaceRegistryPort | object,
        worker: BoundedIdentityWorker,
        backend: FaceBackendPort,
        clock: ClockPort,
    ) -> None:
        self._registry = registry
        self._worker = worker
        self._backend = backend
        self._clock = _require_clock(clock)
        self._last_cleanup_error: BaseException | None = None

    @property
    def last_cleanup_error(self) -> BaseException | None:
        return self._last_cleanup_error

    async def observe(
        self,
        frames: Sequence[BoundedFrameHandle],
        model: object,
        *,
        now: datetime | None = None,
    ) -> IdentityEvidence:
        handles = tuple(frames)
        primary: BaseException | None = None
        try:
            del now
            _require_exact_frames(handles)
            activated = _require_face_model(self._registry, model)
            views = tuple(frame.view() for frame in handles)
            observations = await self._worker.run(
                self._backend.observe,
                views,
                activated,
                cleanup=_cleanup_observation_result,
            )
            observed_at = _aware_datetime(self._clock.now())
            return resolve_face_consensus(
                tuple(observations),
                observed_at,
                accepted_model_version=activated.version,
            )
        except BaseException as exc:
            primary = exc
            raise
        finally:
            cleanup_error = _clear_owned_frames(handles)
            if cleanup_error is not None:
                self._last_cleanup_error = cleanup_error
                if primary is not None:
                    primary.add_note("face_frame_cleanup_failed")
                else:
                    raise RuntimeError("face_frame_cleanup_failed") from cleanup_error


def _require_exact_frames(frames: tuple[BoundedFrameHandle, ...]) -> None:
    if len(frames) != 5:
        raise ValueError("face_frame_count_bounds")
    if any(type(frame) is not BoundedFrameHandle for frame in frames):
        raise TypeError("face_frame_handle_required")


def _require_face_model(registry: object, model: object) -> ActivatedFaceModel:
    verifier = getattr(registry, "require_activated", None)
    if not callable(verifier):
        raise PermissionError("face_model_registry_verifier_required")
    requested_model_id = _requested_model_id(model)
    activated = verifier(requested_model_id, FACE_PURPOSE)
    model_id = getattr(activated, "model_id", None)
    revision = getattr(activated, "revision", None)
    if (
        type(model_id) is not str
        or type(revision) is not str
        or not model_id
        or not revision
        or model_id != FACE_MODEL_ID
        or ":" in model_id
        or ":" in revision
    ):
        raise PermissionError("face_model_registry_verifier_required")
    return ActivatedFaceModel(model_id=model_id, revision=revision)


def _require_clock(clock: object) -> ClockPort:
    now = getattr(clock, "now", None)
    if not callable(now):
        raise TypeError("face_clock_required")
    return cast(ClockPort, clock)


def _aware_datetime(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("face_clock_invalid")
    return value


def _requested_model_id(model: object) -> str:
    if type(model) is str:
        return model
    model_id = getattr(model, "model_id", None)
    if type(model_id) is not str or not model_id:
        raise PermissionError("face_model_registry_verifier_required")
    return model_id


def _cleanup_observation_result(result: object) -> None:
    clear = getattr(result, "clear", None)
    if callable(clear):
        clear()
        return
    if isinstance(result, Iterable) and not isinstance(result, (bytes, bytearray, str)):
        for item in result:
            item_clear = getattr(item, "clear", None)
            if callable(item_clear):
                item_clear()
