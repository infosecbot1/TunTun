from __future__ import annotations

import time
from contextlib import suppress
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID, uuid5

if TYPE_CHECKING:
    from .observations import ObservationClock, PrivacyObservationStore

from tuntun_contracts.privacy import PrivacyActivation
from tuntun_privacy_atomic import (
    NativeAuthorityWord,
    PrivacyNativeClosePostCasError,
    decode_word,
)

_POST_CAS_FAILURE_CODES = frozenset(
    {
        "privacy_close_tick_unavailable",
        "privacy_close_return_unavailable",
    }
)
_POST_CAS_UNKNOWN_CODE = "privacy_close_post_cas_unavailable"


@dataclass(frozen=True, slots=True)
class ClosedPrivacyActivation:
    receipt_id: UUID
    job_id: UUID
    generation: int
    request: PrivacyActivation
    invoked: float
    deadline: float


@dataclass(frozen=True, slots=True)
class PrivacyClosureSeed:
    process_epoch: UUID
    generation: int
    exhausted: bool

    @property
    def receipt_id(self) -> UUID:
        return uuid5(self.process_epoch, f"activation-receipt:{self.generation}")

    @property
    def job_id(self) -> UUID:
        return uuid5(self.process_epoch, f"post-response-job:{self.generation}")

    def bind(
        self,
        request: PrivacyActivation,
        invoked: float,
        deadline: float,
    ) -> ClosedPrivacyActivation:
        if not isinstance(request, PrivacyActivation):
            raise ValueError("invalid privacy activation boundary")
        if deadline <= invoked or deadline - invoked > 0.500001:
            raise ValueError("invalid privacy activation boundary")
        return ClosedPrivacyActivation(
            receipt_id=self.receipt_id,
            job_id=self.job_id,
            generation=self.generation,
            request=request,
            invoked=invoked,
            deadline=deadline,
        )


class PrivacyActivationFactory:
    """Deterministically binds a native close seed to a validated request."""

    def bind(
        self,
        seed: PrivacyClosureSeed,
        request: PrivacyActivation,
        invoked: float,
        deadline: float,
    ) -> ClosedPrivacyActivation:
        return seed.bind(request, invoked, deadline)


@dataclass(frozen=True, slots=True)
class PrivacyNativeClose:
    seed: PrivacyClosureSeed
    closed_monotonic_ns: int | None
    tick_failure_code: str | None

    @property
    def closed_monotonic(self) -> float | None:
        if self.closed_monotonic_ns is None:
            return None
        return self.closed_monotonic_ns / 1_000_000_000


@dataclass(frozen=True, slots=True)
class PrivacyAuthorityObservation:
    process_epoch: UUID
    closed: bool
    generation: int
    raw_word: int


def _scrub_post_cas_exception(error: BaseException, code: str) -> None:
    with suppress(Exception):
        error.__traceback__ = None
    with suppress(Exception):
        error.__context__ = None
    with suppress(Exception):
        error.__cause__ = None
    with suppress(Exception):
        error.args = (code,)


def _post_cas_failure_code(error: PrivacyNativeClosePostCasError) -> str:
    code = _POST_CAS_UNKNOWN_CODE
    try:
        arguments = error.args
        if (
            isinstance(arguments, tuple)
            and len(arguments) == 1
            and isinstance(arguments[0], str)
            and arguments[0] in _POST_CAS_FAILURE_CODES
        ):
            code = arguments[0]
    except Exception:
        pass
    finally:
        _scrub_post_cas_exception(error, code)
    return code


class PrivacyAuthorityStore:
    """Process-local authority backed by one lock-free native atomic word."""

    def __init__(
        self,
        process_epoch: UUID,
        initial_generation: int = 1,
        *,
        observation_clock: ObservationClock | None = None,
    ) -> None:
        if not isinstance(process_epoch, UUID):
            raise ValueError("privacy process epoch required")
        self._process_epoch = process_epoch
        self._word = NativeAuthorityWord(initial_generation=initial_generation)
        if not self._word.atomic_is_lock_free():
            raise RuntimeError("privacy_atomic_word_not_lock_free")
        self._native_close_count = 0
        self.database_calls = 0
        self.filesystem_calls = 0
        self._observations: PrivacyObservationStore | None = None
        if observation_clock is not None:
            try:
                from .observations import PrivacyObservationStore

                self._observations = PrivacyObservationStore(self, observation_clock)
                self._observations.record_authority("initial_closed", self.state_snapshot())
            except BaseException:
                self._observations = None

    @property
    def observations(self) -> PrivacyObservationStore | None:
        return self._observations

    @property
    def is_closed(self) -> bool:
        return decode_word(self._word.load())[0]

    @property
    def current_generation(self) -> int:
        return decode_word(self._word.load())[2]

    @property
    def native_close_count(self) -> int:
        return self._native_close_count

    def monotonic(self) -> float:
        """Read the same CLOCK_MONOTONIC domain used by the native close CAS."""

        return time.clock_gettime_ns(time.CLOCK_MONOTONIC) / 1_000_000_000

    def state_snapshot(self) -> PrivacyAuthorityObservation:
        raw = self._word.load()
        closed, _, generation = decode_word(raw)
        return PrivacyAuthorityObservation(
            process_epoch=self._process_epoch,
            closed=closed,
            generation=generation,
            raw_word=raw,
        )

    def require_open(self) -> None:
        closed, _, _ = decode_word(self._word.load())
        if closed:
            raise PermissionError("privacy_authority_closed")

    def observe_closed_for_verified_owner(self) -> PrivacyAuthorityObservation:
        raw = self._word.load()
        closed, exhausted, generation = decode_word(raw)
        if not closed:
            raise PermissionError("privacy_authority_already_open")
        if exhausted:
            raise PermissionError("privacy_authority_exhausted")
        return PrivacyAuthorityObservation(
            process_epoch=self._process_epoch,
            closed=True,
            generation=generation,
            raw_word=raw,
        )

    def reopen_after_verified_owner(self, observed: PrivacyAuthorityObservation) -> None:
        if not isinstance(observed, PrivacyAuthorityObservation) or not observed.closed:
            raise PermissionError("privacy_generation_stale")
        if observed.process_epoch != self._process_epoch:
            raise PermissionError("privacy_authority_epoch_stale")
        if not self._word.reopen(observed.raw_word):
            raise PermissionError("privacy_generation_stale")
        with suppress(BaseException):
            if self._observations is not None:
                self._observations.record_authority("verified_owner_reopen", self.state_snapshot())

    def receipt_id_for(self, generation: int) -> UUID:
        return PrivacyClosureSeed(self._process_epoch, generation, exhausted=False).receipt_id

    def job_id_for(self, generation: int) -> UUID:
        return PrivacyClosureSeed(self._process_epoch, generation, exhausted=False).job_id

    def close_and_capture(self) -> PrivacyNativeClose:
        try:
            raw, closed_monotonic_ns = self._word.close_with_monotonic_ns()
            tick_failure_code = None
        except PrivacyNativeClosePostCasError as error:
            tick_failure_code = _post_cas_failure_code(error)
            closed_monotonic_ns = None
            raw = self._word.load()
        self._native_close_count += 1
        closed, exhausted, generation = decode_word(raw)
        if not closed:
            raise AssertionError("native privacy close invariant")
        with suppress(BaseException):
            if self._observations is not None:
                self._observations.record_authority(
                    "activation_close",
                    PrivacyAuthorityObservation(self._process_epoch, closed, generation, raw),
                    closed_monotonic_ns=closed_monotonic_ns,
                    tick_failure_code=tick_failure_code,
                )
        return PrivacyNativeClose(
            seed=PrivacyClosureSeed(self._process_epoch, generation, exhausted),
            closed_monotonic_ns=closed_monotonic_ns,
            tick_failure_code=tick_failure_code,
        )
