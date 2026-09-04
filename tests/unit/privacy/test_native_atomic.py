from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Event
from types import TracebackType

import pytest
from tuntun_privacy_atomic import (
    GENERATION_MAX,
    NativeAuthorityWord,
    PrivacyNativeClosePostCasError,
    decode_word,
)


def _close_and_signal(word: NativeAuthorityWord, gate: Event) -> int:
    closed = word.close_with_monotonic_ns()[0]
    gate.set()
    return closed


def _wait_then_reopen(gate: Event, word: NativeAuthorityWord, observed: int) -> bool:
    gate.wait()
    return word.reopen(observed)


def _reopen_and_signal(word: NativeAuthorityWord, observed: int, gate: Event) -> bool:
    reopened = word.reopen(observed)
    gate.set()
    return reopened


def _wait_then_close(gate: Event, word: NativeAuthorityWord) -> int:
    gate.wait()
    return word.close_with_monotonic_ns()[0]


def _traceback_function_names(traceback: TracebackType | None) -> list[str]:
    names: list[str] = []
    while traceback is not None:
        names.append(traceback.tb_frame.f_code.co_name)
        traceback = traceback.tb_next
    return names


def _trigger_first_return_failure(word: NativeAuthorityWord) -> None:
    word.fail_next_return_for_test()
    word.close_with_monotonic_ns()


def _trigger_second_return_failure(word: NativeAuthorityWord) -> None:
    word.fail_next_return_for_test()
    word.close_with_monotonic_ns()


def test_production_native_word_is_lock_free_and_close_captures_tick_after_close() -> None:
    word = NativeAuthorityWord(initial_generation=7)
    assert word.atomic_is_lock_free() is True
    observed = word.load()
    assert decode_word(observed) == (True, False, 7)

    assert word.reopen(observed) is True
    closed, closed_monotonic_ns = word.close_with_monotonic_ns()

    assert decode_word(closed) == (True, False, 8)
    assert isinstance(closed_monotonic_ns, int)
    assert closed_monotonic_ns > 0


def test_production_native_word_linearizes_reopen_first_and_close_first() -> None:
    for close_first in (False, True):
        word = NativeAuthorityWord(initial_generation=20)
        observed = word.load()
        gate = Event()
        with ThreadPoolExecutor(max_workers=2) as pool:
            if close_first:
                close = pool.submit(_close_and_signal, word, gate)
                reopen = pool.submit(_wait_then_reopen, gate, word, observed)
                assert decode_word(close.result()) == (True, False, 21)
                assert reopen.result() is False
            else:
                reopen = pool.submit(_reopen_and_signal, word, observed, gate)
                close = pool.submit(_wait_then_close, gate, word)
                assert reopen.result() is True
                assert decode_word(close.result()) == (True, False, 21)
        assert decode_word(word.load()) == (True, False, 21)


def test_generation_max_cannot_be_initialized_as_non_exhausted() -> None:
    with pytest.raises(ValueError, match="privacy generation out of range"):
        NativeAuthorityWord(initial_generation=GENERATION_MAX)


@pytest.mark.parametrize(
    "initial_generation",
    (-(1 << 64) + 7, -1, 2**64, 2**64 + 7),
)
def test_generation_conversion_rejects_values_that_cannot_be_exact_uint64(
    initial_generation: int,
) -> None:
    with pytest.raises(ValueError, match="privacy generation out of range"):
        NativeAuthorityWord(initial_generation=initial_generation)


def test_final_generation_is_created_only_as_sticky_closed_exhausted() -> None:
    word = NativeAuthorityWord(initial_generation=GENERATION_MAX - 1)
    observed = word.load()

    terminal, _ = word.close_with_monotonic_ns()

    assert decode_word(terminal) == (True, True, GENERATION_MAX)
    assert word.reopen(observed) is False
    assert word.close_with_monotonic_ns()[0] == terminal


def test_monotonic_capture_failure_occurs_only_after_authority_is_closed() -> None:
    word = NativeAuthorityWord(initial_generation=12)
    word.fail_next_monotonic_capture_for_test()

    with pytest.raises(OSError, match="privacy_close_tick_unavailable"):
        word.close_with_monotonic_ns()

    assert decode_word(word.load()) == (True, False, 13)


def test_post_cas_return_failure_is_normalized_without_reopening_authority() -> None:
    word = NativeAuthorityWord(initial_generation=12)
    word.fail_next_return_for_test()

    with pytest.raises(OSError, match="privacy_close_return_unavailable"):
        word.close_with_monotonic_ns()

    assert decode_word(word.load()) == (True, False, 13)


def test_consecutive_post_cas_return_failures_scrub_reused_exception_state() -> None:
    word = NativeAuthorityWord(initial_generation=30)

    with pytest.raises(PrivacyNativeClosePostCasError) as first_info:
        _trigger_first_return_failure(word)
    first = first_info.value
    assert "_trigger_first_return_failure" in _traceback_function_names(first.__traceback__)

    first.__context__ = RuntimeError("stale context")
    first.__cause__ = RuntimeError("stale cause")
    first.args = ("mutated",)

    with pytest.raises(PrivacyNativeClosePostCasError) as second_info:
        _trigger_second_return_failure(word)
    second = second_info.value

    assert second is first
    assert second.args == ("privacy_close_return_unavailable",)
    assert second.__context__ is None
    assert second.__cause__ is None
    second_traceback_names = _traceback_function_names(second.__traceback__)
    assert "_trigger_second_return_failure" in second_traceback_names
    assert "_trigger_first_return_failure" not in second_traceback_names
    assert decode_word(word.load()) == (True, False, 32)


def test_repeated_init_cannot_reset_live_or_exhausted_state() -> None:
    word = NativeAuthorityWord(initial_generation=7)
    observed = word.load()
    assert word.reopen(observed) is True

    with pytest.raises(RuntimeError, match="privacy word already initialized"):
        NativeAuthorityWord.__init__(word, initial_generation=20)

    assert decode_word(word.load()) == (False, False, 7)

    exhausted = NativeAuthorityWord(initial_generation=GENERATION_MAX - 1)
    terminal, _ = exhausted.close_with_monotonic_ns()
    assert decode_word(terminal) == (True, True, GENERATION_MAX)

    with pytest.raises(RuntimeError, match="privacy word already initialized"):
        NativeAuthorityWord.__init__(exhausted, initial_generation=20)

    assert decode_word(exhausted.load()) == (True, True, GENERATION_MAX)


@pytest.mark.parametrize(
    ("method_name", "arguments"),
    (
        ("atomic_is_lock_free", ()),
        ("load", ()),
        ("close_with_monotonic_ns", ()),
        ("fail_next_monotonic_capture_for_test", ()),
        ("fail_next_return_for_test", ()),
        ("reopen", (1,)),
    ),
)
def test_uninitialized_new_instance_rejects_stateful_methods(
    method_name: str,
    arguments: tuple[object, ...],
) -> None:
    word = NativeAuthorityWord.__new__(NativeAuthorityWord)

    with pytest.raises(RuntimeError, match="privacy word uninitialized"):
        getattr(word, method_name)(*arguments)
