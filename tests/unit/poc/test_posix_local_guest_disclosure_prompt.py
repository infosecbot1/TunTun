from __future__ import annotations

import asyncio
import os
import socket
from collections.abc import Buffer, Iterator
from contextlib import contextmanager, suppress
from pathlib import Path

import pytest
from tuntun_core.adapters.poc.local_guest_disclosure import (
    MAX_LOCAL_GUEST_DISCLOSURE_PROMPT_BYTES,
    MAX_LOCAL_GUEST_DISCLOSURE_RESPONSE_BYTES,
    PosixLocalGuestDisclosurePrompt,
)


@contextmanager
def _pipe() -> Iterator[tuple[int, int]]:
    read_fd, write_fd = os.pipe()
    try:
        yield read_fd, write_fd
    finally:
        for fd in (read_fd, write_fd):
            with suppress(OSError):
                os.close(fd)


def _read_available(fd: int) -> bytes:
    was_blocking = os.get_blocking(fd)
    os.set_blocking(fd, False)
    try:
        try:
            return os.read(fd, 4096)
        except BlockingIOError:
            return b""
    finally:
        os.set_blocking(fd, was_blocking)


def _read_all_available(fd: int) -> bytes:
    chunks: list[bytes] = []
    was_blocking = os.get_blocking(fd)
    os.set_blocking(fd, False)
    try:
        while True:
            try:
                chunk = os.read(fd, 4096)
            except BlockingIOError:
                break
            if chunk == b"":
                break
            chunks.append(chunk)
    finally:
        os.set_blocking(fd, was_blocking)
    return b"".join(chunks)


def _fill_pipe_until_blocked(write_fd: int) -> int:
    total = 0
    was_blocking = os.get_blocking(write_fd)
    os.set_blocking(write_fd, False)
    try:
        while True:
            try:
                total += os.write(write_fd, b"x" * 4096)
            except BlockingIOError:
                return total
    finally:
        os.set_blocking(write_fd, was_blocking)


async def _decide(raw_response: bytes) -> str:
    with (
        _pipe() as (input_read_fd, input_write_fd),
        _pipe() as (
            _output_read_fd,
            output_write_fd,
        ),
    ):
        os.write(input_write_fd, raw_response)
        return await PosixLocalGuestDisclosurePrompt(
            input_fd=input_read_fd,
            output_fd=output_write_fd,
            timeout_seconds=0.5,
        ).decide(purpose="cloud_stt", text="fixed decision")


async def _rejects(raw_response: bytes, *, max_response_bytes: int | None = None) -> None:
    with (
        _pipe() as (input_read_fd, input_write_fd),
        _pipe() as (
            _output_read_fd,
            output_write_fd,
        ),
    ):
        os.write(input_write_fd, raw_response)
        prompt = PosixLocalGuestDisclosurePrompt(
            input_fd=input_read_fd,
            output_fd=output_write_fd,
            timeout_seconds=0.5,
            max_response_bytes=(
                MAX_LOCAL_GUEST_DISCLOSURE_RESPONSE_BYTES
                if max_response_bytes is None
                else max_response_bytes
            ),
        )
        with pytest.raises(PermissionError) as captured:
            await prompt.decide(purpose="cloud_stt", text="fixed decision")
        assert str(captured.value) == "local_guest_disclosure_unavailable"
        assert captured.value.__cause__ is None


@pytest.mark.asyncio
async def test_posix_prompt_writes_fixed_text_and_normalizes_affirmative_response() -> None:
    with (
        _pipe() as (input_read_fd, input_write_fd),
        _pipe() as (
            output_read_fd,
            output_write_fd,
        ),
    ):
        prompt = PosixLocalGuestDisclosurePrompt(
            input_fd=input_read_fd,
            output_fd=output_write_fd,
            timeout_seconds=0.5,
        )
        assert await prompt.present(purpose="cloud_stt", text="fixed disclosure") is None
        os.write(input_write_fd, "हाँ\n".encode())

        decision = await prompt.decide(purpose="cloud_stt", text="fixed decision")

        assert decision == "yes"
        assert os.read(output_read_fd, 4096) == b"fixed disclosure\nfixed decision\n"


@pytest.mark.asyncio
async def test_posix_prompt_delimits_fixed_text_without_normalizing_supplied_bytes() -> None:
    with (
        _pipe() as (input_read_fd, _input_write_fd),
        _pipe() as (
            output_read_fd,
            output_write_fd,
        ),
    ):
        prompt = PosixLocalGuestDisclosurePrompt(
            input_fd=input_read_fd,
            output_fd=output_write_fd,
            timeout_seconds=0.5,
        )
        fixed_text = "  Exact disclosure: हाँ?  "

        assert await prompt.present(purpose="cloud_stt", text=fixed_text) is None

        assert os.read(output_read_fd, 4096) == fixed_text.encode() + b"\n"


@pytest.mark.asyncio
async def test_posix_prompt_rejects_oversized_prompt_text_before_writing() -> None:
    with (
        _pipe() as (input_read_fd, _input_write_fd),
        _pipe() as (
            output_read_fd,
            output_write_fd,
        ),
    ):
        prompt = PosixLocalGuestDisclosurePrompt(
            input_fd=input_read_fd,
            output_fd=output_write_fd,
            timeout_seconds=0.5,
            max_prompt_bytes=4,
        )

        with pytest.raises(PermissionError, match="^local_guest_disclosure_unavailable$"):
            await prompt.present(purpose="cloud_stt", text="12345")

        assert _read_available(output_read_fd) == b""
    assert MAX_LOCAL_GUEST_DISCLOSURE_PROMPT_BYTES >= 1024


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "raw_response",
    (
        b"yes\n",
        b"YES\n",
        b" y \n",
        b"haan\n",
        b"HAN\n",
        "हां\n".encode(),
    ),
)
async def test_posix_prompt_accepts_tight_english_hindi_yes_vocabulary(
    raw_response: bytes,
) -> None:
    assert await _decide(raw_response) == "yes"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "raw_response",
    (
        b"no\n",
        b"NO\n",
        b" n \n",
        b"nahi\n",
        b"NAHIN\n",
        b"na\n",
        "नहीं\n".encode(),
    ),
)
async def test_posix_prompt_accepts_tight_english_hindi_no_vocabulary(
    raw_response: bytes,
) -> None:
    assert await _decide(raw_response) == "no"


@pytest.mark.asyncio
async def test_posix_prompt_waits_for_newline_bounded_partial_input() -> None:
    with (
        _pipe() as (input_read_fd, input_write_fd),
        _pipe() as (
            _output_read_fd,
            output_write_fd,
        ),
    ):
        os.write(input_write_fd, b"ye")
        task = asyncio.create_task(
            PosixLocalGuestDisclosurePrompt(
                input_fd=input_read_fd,
                output_fd=output_write_fd,
                timeout_seconds=0.5,
            ).decide(purpose="cloud_stt", text="fixed decision")
        )

        done, _pending = await asyncio.wait({task}, timeout=0.05)

        assert done == set()
        os.write(input_write_fd, b"s\n")
        assert await asyncio.wait_for(task, timeout=0.5) == "yes"


@pytest.mark.asyncio
async def test_posix_prompt_timeout_fails_closed_and_content_free() -> None:
    with (
        _pipe() as (input_read_fd, _input_write_fd),
        _pipe() as (
            _output_read_fd,
            output_write_fd,
        ),
    ):
        prompt = PosixLocalGuestDisclosurePrompt(
            input_fd=input_read_fd,
            output_fd=output_write_fd,
            timeout_seconds=0.01,
        )

        with pytest.raises(PermissionError) as captured:
            await prompt.decide(purpose="cloud_stt", text="fixed decision")

        assert str(captured.value) == "local_guest_disclosure_unavailable"
        assert captured.value.__cause__ is None


@pytest.mark.asyncio
async def test_posix_prompt_eof_fails_closed_and_content_free() -> None:
    with (
        _pipe() as (input_read_fd, input_write_fd),
        _pipe() as (
            _output_read_fd,
            output_write_fd,
        ),
    ):
        os.close(input_write_fd)
        prompt = PosixLocalGuestDisclosurePrompt(
            input_fd=input_read_fd,
            output_fd=output_write_fd,
            timeout_seconds=0.5,
        )

        with pytest.raises(PermissionError) as captured:
            await prompt.decide(purpose="cloud_stt", text="fixed decision")

        assert str(captured.value) == "local_guest_disclosure_unavailable"
        assert captured.value.__cause__ is None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "raw_response",
    (
        b"\xff\n",
        b"maybe\n",
        b"\n",
        b"yes no\n",
        b"yes\nno\n",
    ),
)
async def test_posix_prompt_rejects_invalid_malformed_or_extra_input(
    raw_response: bytes,
) -> None:
    await _rejects(raw_response)


@pytest.mark.asyncio
async def test_posix_prompt_rejects_oversized_input_before_newline() -> None:
    await _rejects(b"abcde\n", max_response_bytes=4)


def test_posix_prompt_rejects_invalid_or_nonlocal_fds() -> None:
    with (
        _pipe() as (_input_read_fd, _input_write_fd),
        _pipe() as (
            _output_read_fd,
            output_write_fd,
        ),
        pytest.raises(PermissionError, match="^local_guest_disclosure_unavailable$"),
    ):
        PosixLocalGuestDisclosurePrompt(input_fd=-1, output_fd=output_write_fd)

    left, right = socket.socketpair()
    try:
        with (
            _pipe() as (_output_read_fd, output_write_fd),
            pytest.raises(PermissionError, match="^local_guest_disclosure_unavailable$"),
        ):
            PosixLocalGuestDisclosurePrompt(
                input_fd=left.fileno(),
                output_fd=output_write_fd,
            )
    finally:
        left.close()
        right.close()

    with (
        _pipe() as (input_read_fd, _input_write_fd),
        _pipe() as (output_read_fd, _output_write_fd),
        pytest.raises(PermissionError, match="^local_guest_disclosure_unavailable$"),
    ):
        PosixLocalGuestDisclosurePrompt(input_fd=input_read_fd, output_fd=output_read_fd)


@pytest.mark.asyncio
async def test_posix_prompt_rejects_fd_reuse_before_writing_prompt_text() -> None:
    with (
        _pipe() as (input_read_fd, _input_write_fd),
        _pipe() as (
            output_read_fd,
            output_write_fd,
        ),
    ):
        prompt = PosixLocalGuestDisclosurePrompt(
            input_fd=input_read_fd,
            output_fd=output_write_fd,
            timeout_seconds=0.5,
        )
        replacement_fd = os.open(os.devnull, os.O_RDONLY)
        try:
            os.dup2(replacement_fd, input_read_fd)

            with pytest.raises(PermissionError, match="^local_guest_disclosure_unavailable$"):
                await prompt.decide(purpose="cloud_stt", text="private decision")

            assert _read_available(output_read_fd) == b""
        finally:
            os.close(replacement_fd)


@pytest.mark.asyncio
async def test_posix_prompt_rejects_output_fd_reuse_before_writing_prompt_text() -> None:
    with (
        _pipe() as (input_read_fd, _input_write_fd),
        _pipe() as (
            output_read_fd,
            output_write_fd,
        ),
    ):
        prompt = PosixLocalGuestDisclosurePrompt(
            input_fd=input_read_fd,
            output_fd=output_write_fd,
            timeout_seconds=0.5,
        )
        replacement_fd = os.open(os.devnull, os.O_RDONLY)
        try:
            os.dup2(replacement_fd, output_write_fd)

            with pytest.raises(PermissionError, match="^local_guest_disclosure_unavailable$"):
                await prompt.present(purpose="cloud_stt", text="private disclosure")

            assert _read_available(output_read_fd) == b""
        finally:
            os.close(replacement_fd)


@pytest.mark.asyncio
async def test_posix_prompt_handles_partial_output_writes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with (
        _pipe() as (input_read_fd, _input_write_fd),
        _pipe() as (
            output_read_fd,
            output_write_fd,
        ),
    ):
        real_write = os.write
        write_sizes: list[int] = []

        def partial_write(fd: int, data: Buffer) -> int:
            view = memoryview(data)
            if fd == output_write_fd and len(view) > 2:
                count = real_write(fd, view[:2])
                write_sizes.append(count)
                return count
            return real_write(fd, view)

        monkeypatch.setattr(os, "write", partial_write)
        prompt = PosixLocalGuestDisclosurePrompt(
            input_fd=input_read_fd,
            output_fd=output_write_fd,
            timeout_seconds=0.5,
        )

        assert await prompt.present(purpose="cloud_stt", text="partial-write") is None

        assert write_sizes
        assert os.read(output_read_fd, 4096) == b"partial-write\n"


@pytest.mark.asyncio
async def test_posix_prompt_waits_for_output_backpressure_without_blocking_loop() -> None:
    with (
        _pipe() as (input_read_fd, _input_write_fd),
        _pipe() as (
            output_read_fd,
            output_write_fd,
        ),
    ):
        filled_bytes = _fill_pipe_until_blocked(output_write_fd)
        prompt = PosixLocalGuestDisclosurePrompt(
            input_fd=input_read_fd,
            output_fd=output_write_fd,
            timeout_seconds=0.5,
        )
        task = asyncio.create_task(prompt.present(purpose="cloud_stt", text="backpressured"))
        await asyncio.sleep(0.05)

        assert filled_bytes > 0
        assert task.done() is False
        drained = _read_all_available(output_read_fd)
        assert await asyncio.wait_for(task, timeout=0.5) is None
        observed = drained + _read_all_available(output_read_fd)
        assert observed.endswith(b"backpressured\n")


@pytest.mark.asyncio
async def test_posix_prompt_preserves_cancellation_and_reuses_fds_after_cleanup() -> None:
    with (
        _pipe() as (input_read_fd, input_write_fd),
        _pipe() as (
            _output_read_fd,
            output_write_fd,
        ),
    ):
        prompt = PosixLocalGuestDisclosurePrompt(
            input_fd=input_read_fd,
            output_fd=output_write_fd,
            timeout_seconds=1.0,
        )
        task = asyncio.create_task(prompt.decide(purpose="cloud_stt", text="fixed decision"))
        await asyncio.sleep(0.05)

        task.cancel()

        with pytest.raises(asyncio.CancelledError):
            await task
        assert os.get_blocking(input_read_fd) is True
        os.write(input_write_fd, b"yes\n")
        assert await prompt.decide(purpose="cloud_stt", text="fixed decision") == "yes"


@pytest.mark.asyncio
async def test_posix_prompt_preserves_output_cancellation_and_reuses_fd_after_cleanup() -> None:
    with (
        _pipe() as (input_read_fd, _input_write_fd),
        _pipe() as (
            output_read_fd,
            output_write_fd,
        ),
    ):
        _fill_pipe_until_blocked(output_write_fd)
        prompt = PosixLocalGuestDisclosurePrompt(
            input_fd=input_read_fd,
            output_fd=output_write_fd,
            timeout_seconds=1.0,
        )
        task = asyncio.create_task(prompt.present(purpose="cloud_stt", text="blocked output"))
        await asyncio.sleep(0.05)

        task.cancel()

        with pytest.raises(asyncio.CancelledError):
            await task
        assert os.get_blocking(output_write_fd) is True
        _read_all_available(output_read_fd)
        assert await prompt.present(purpose="cloud_stt", text="after cancel") is None
        assert _read_all_available(output_read_fd).endswith(b"after cancel\n")


@pytest.mark.asyncio
async def test_posix_prompt_never_closes_caller_owned_fds() -> None:
    with (
        _pipe() as (input_read_fd, input_write_fd),
        _pipe() as (
            output_read_fd,
            output_write_fd,
        ),
    ):
        prompt = PosixLocalGuestDisclosurePrompt(
            input_fd=input_read_fd,
            output_fd=output_write_fd,
            timeout_seconds=0.5,
        )
        os.write(input_write_fd, b"no\n")

        assert await prompt.decide(purpose="cloud_stt", text="fixed decision") == "no"

        os.fstat(input_read_fd)
        os.write(output_write_fd, b"still-open")
        assert os.read(output_read_fd, 4096) == b"fixed decision\nstill-open"


def test_posix_prompt_avoids_blocking_console_helpers() -> None:
    source = Path("apps/core/src/tuntun_core/adapters/poc/local_guest_disclosure.py").read_text()

    assert "input(" not in source
    assert "asyncio.to_thread" not in source
