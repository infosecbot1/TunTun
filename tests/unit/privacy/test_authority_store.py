from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import UUID

import pytest
from pydantic import ValidationError
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_core.services.privacy import authority_store as authority_module
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore, PrivacyClosureSeed
from tuntun_privacy_atomic import (
    GENERATION_MAX,
    PrivacyNativeClosePostCasError,
    decode_word,
)

PROCESS_EPOCH = UUID("10203040-5060-7080-90a0-b0c0d0e0f001")


def _reopen_store_then_signal(
    store: PrivacyAuthorityStore,
    observed: authority_module.PrivacyAuthorityObservation,
    gate: Event,
) -> None:
    store.reopen_after_verified_owner(observed)
    gate.set()


def _wait_then_close_store(store: PrivacyAuthorityStore, gate: Event) -> PrivacyClosureSeed:
    gate.wait()
    return store.close_and_capture().seed


def _close_store_then_signal(store: PrivacyAuthorityStore, gate: Event) -> PrivacyClosureSeed:
    seed = store.close_and_capture().seed
    gate.set()
    return seed


def _wait_then_reopen_store(
    store: PrivacyAuthorityStore,
    observed: authority_module.PrivacyAuthorityObservation,
    gate: Event,
) -> None:
    gate.wait()
    store.reopen_after_verified_owner(observed)


class _ArgsFailingPostCasError(PrivacyNativeClosePostCasError):
    def __init__(self) -> None:
        super().__init__("privacy_close_return_unavailable")
        self.restored_args: tuple[object, ...] | None = None

    def __getattribute__(self, name: str) -> object:
        if name == "args":
            raise RuntimeError("args unavailable")
        return super().__getattribute__(name)

    def __setattr__(self, name: str, value: object) -> None:
        if name == "args":
            restored = value if isinstance(value, tuple) else (value,)
            object.__setattr__(self, "restored_args", restored)
            return
        super().__setattr__(name, value)


class _ReusablePostCasFailureWord:
    def __init__(self, error: PrivacyNativeClosePostCasError, initial_generation: int) -> None:
        self._error = error
        self._generation = initial_generation
        self._raw = (initial_generation << 2) | 1

    def atomic_is_lock_free(self) -> bool:
        return True

    def close_with_monotonic_ns(self) -> tuple[int, int]:
        self._generation += 1
        self._raw = (self._generation << 2) | 1
        raise self._error

    def load(self) -> int:
        return self._raw


def test_privacy_activation_freezes_public_sources_and_reserves_startup_recovery() -> None:
    activation = PrivacyActivation(source="owner_console", turn_id=None)

    assert activation.source == "owner_console"
    with pytest.raises(ValidationError):
        PrivacyActivation.model_validate({"source": "startup_recovery", "turn_id": None})
    with pytest.raises(ValidationError):
        PrivacyActivation.model_validate({"source": "owner_console", "turn_id": str(UUID(int=1))})
    with pytest.raises(ValidationError):
        PrivacyActivation.model_validate(
            {"source": "owner_console", "turn_id": None, "extra": True}
        )


def test_production_store_boots_closed_and_returns_generation_seed_without_io() -> None:
    store = PrivacyAuthorityStore(process_epoch=PROCESS_EPOCH, initial_generation=7)
    assert store.is_closed is True
    assert store.state_snapshot().generation == 7

    observed = store.observe_closed_for_verified_owner()
    store.reopen_after_verified_owner(observed)
    before_close_monotonic = store.monotonic()
    native_close = store.close_and_capture()
    seed = native_close.seed

    assert store.is_closed is True
    assert seed.process_epoch == PROCESS_EPOCH
    assert seed.generation == 8
    assert seed.receipt_id == store.receipt_id_for(8)
    assert seed.job_id == store.job_id_for(8)
    assert native_close.closed_monotonic_ns is not None
    assert native_close.closed_monotonic is not None
    observed_monotonic = store.monotonic()
    assert before_close_monotonic <= native_close.closed_monotonic
    assert observed_monotonic >= native_close.closed_monotonic
    assert native_close.tick_failure_code is None
    assert store.database_calls == 0
    assert store.filesystem_calls == 0


def test_store_rejects_generation_max_instead_of_booting_non_exhausted() -> None:
    with pytest.raises(ValueError, match="privacy generation out of range"):
        PrivacyAuthorityStore(
            process_epoch=PROCESS_EPOCH,
            initial_generation=GENERATION_MAX,
        )


def test_verified_owner_reopen_wins_first_then_later_native_close_stays_closed() -> None:
    store = PrivacyAuthorityStore(process_epoch=PROCESS_EPOCH, initial_generation=20)
    observed = store.observe_closed_for_verified_owner()
    reopened = Event()

    with ThreadPoolExecutor(max_workers=2) as pool:
        reopen = pool.submit(_reopen_store_then_signal, store, observed, reopened)
        close = pool.submit(_wait_then_close_store, store, reopened)
        reopen.result()
        seed = close.result()

    assert store.is_closed is True
    assert seed.generation == 21


def test_native_close_wins_first_and_stale_verified_owner_reopen_cas_fails() -> None:
    store = PrivacyAuthorityStore(process_epoch=PROCESS_EPOCH, initial_generation=30)
    observed = store.observe_closed_for_verified_owner()
    closed = Event()

    with ThreadPoolExecutor(max_workers=2) as pool:
        close = pool.submit(_close_store_then_signal, store, closed)
        reopen = pool.submit(_wait_then_reopen_store, store, observed, closed)
        assert close.result().generation == 31
        with pytest.raises(PermissionError, match="privacy_generation_stale"):
            reopen.result()

    assert store.is_closed is True


def test_startup_rejects_non_lock_free_native_word_and_leaves_it_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class NonLockFreeWord:
        def __init__(self, initial_generation: int) -> None:
            self.raw = (initial_generation << 2) | 1

        def atomic_is_lock_free(self) -> bool:
            return False

        def load(self) -> int:
            return self.raw

    word = NonLockFreeWord(9)
    monkeypatch.setattr(authority_module, "NativeAuthorityWord", lambda **_: word)

    with pytest.raises(RuntimeError, match="privacy_atomic_word_not_lock_free"):
        PrivacyAuthorityStore(process_epoch=PROCESS_EPOCH, initial_generation=9)

    assert decode_word(word.load()) == (True, False, 9)


def test_verified_owner_observation_is_process_bound() -> None:
    first = PrivacyAuthorityStore(process_epoch=PROCESS_EPOCH, initial_generation=7)
    second = PrivacyAuthorityStore(
        process_epoch=UUID("20203040-5060-7080-90a0-b0c0d0e0f002"),
        initial_generation=7,
    )
    observation = first.observe_closed_for_verified_owner()

    with pytest.raises(PermissionError, match="privacy_authority_epoch_stale"):
        second.reopen_after_verified_owner(observation)


def test_tick_return_failure_preserves_the_incremented_closed_generation() -> None:
    store = PrivacyAuthorityStore(process_epoch=PROCESS_EPOCH, initial_generation=12)
    store._word.fail_next_monotonic_capture_for_test()

    native_close = store.close_and_capture()

    assert store.is_closed is True
    assert native_close.seed.generation == 13
    assert native_close.closed_monotonic_ns is None
    assert native_close.closed_monotonic is None
    assert native_close.tick_failure_code == "privacy_close_tick_unavailable"


def test_post_cas_return_failure_preserves_closed_generation_for_degraded_seed() -> None:
    store = PrivacyAuthorityStore(process_epoch=PROCESS_EPOCH, initial_generation=21)
    store._word.fail_next_return_for_test()

    native_close = store.close_and_capture()

    assert store.is_closed is True
    assert native_close.seed.generation == 22
    assert native_close.closed_monotonic_ns is None
    assert native_close.closed_monotonic is None
    assert native_close.tick_failure_code == "privacy_close_return_unavailable"


def test_store_scrubs_reusable_post_cas_exception_even_when_code_extraction_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    error = _ArgsFailingPostCasError()
    word = _ReusablePostCasFailureWord(error=error, initial_generation=40)

    def native_word_factory(*, initial_generation: int) -> _ReusablePostCasFailureWord:
        assert initial_generation == 40
        return word

    monkeypatch.setattr(authority_module, "NativeAuthorityWord", native_word_factory)
    store = PrivacyAuthorityStore(process_epoch=PROCESS_EPOCH, initial_generation=40)

    first = store.close_and_capture()

    assert first.seed.generation == 41
    assert first.closed_monotonic_ns is None
    assert first.tick_failure_code == "privacy_close_post_cas_unavailable"
    assert error.__traceback__ is None
    assert error.__context__ is None
    assert error.__cause__ is None
    assert error.restored_args == ("privacy_close_post_cas_unavailable",)

    error.__context__ = RuntimeError("stale context")
    error.__cause__ = RuntimeError("stale cause")
    error.args = ("mutated",)

    second = store.close_and_capture()

    assert second.seed.generation == 42
    assert second.closed_monotonic_ns is None
    assert second.tick_failure_code == "privacy_close_post_cas_unavailable"
    assert error.__traceback__ is None
    assert error.__context__ is None
    assert error.__cause__ is None
    assert error.restored_args == ("privacy_close_post_cas_unavailable",)
