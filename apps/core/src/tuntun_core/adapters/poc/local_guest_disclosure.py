"""Bound local disclosure ceremony for the supervised Reachy POC."""

from __future__ import annotations

import asyncio
import fcntl
import inspect
import math
import os
import stat
from contextlib import suppress
from dataclasses import dataclass
from typing import Protocol, cast
from unicodedata import normalize
from uuid import UUID

from tuntun_core.bootstrap.installed_live_cloud import GuestCloudDisclosureCeremony
from tuntun_core.domain.profile import GuestConsentPurpose, GuestDisclosureChallenge

_UNAVAILABLE = "local_guest_disclosure_unavailable"
_DISCLOSURE_VERSION = "phase1-disclosure-v1"
DEFAULT_LOCAL_GUEST_DISCLOSURE_TIMEOUT_SECONDS = 20.0
MAX_LOCAL_GUEST_DISCLOSURE_PROMPT_BYTES = 4096
MAX_LOCAL_GUEST_DISCLOSURE_RESPONSE_BYTES = 64
_PURPOSES: tuple[GuestConsentPurpose, ...] = (
    "cloud_stt",
    "cloud_reasoning",
    "cloud_tts",
)
_DISCLOSURES: dict[GuestConsentPurpose, str] = {
    "cloud_stt": (
        "OpenAI will receive this turn's microphone audio to convert speech to text. "
        "OpenAI को इस बातचीत की आवाज़ लिखित शब्दों में बदलने के लिए भेजी जाएगी।"
    ),
    "cloud_reasoning": (
        "OpenAI will receive the approved transcript and limited conversation context "
        "to prepare an answer. OpenAI को उत्तर बनाने के लिए स्वीकृत लिखित सवाल और "
        "सीमित बातचीत का संदर्भ भेजा जाएगा।"
    ),
    "cloud_tts": (
        "OpenAI will receive the approved answer text to create an AI-generated voice. "
        "OpenAI को AI द्वारा बनाई गई आवाज़ तैयार करने के लिए स्वीकृत उत्तर भेजा जाएगा।"
    ),
}
_DECISIONS: dict[GuestConsentPurpose, str] = {
    "cloud_stt": (
        "Allow OpenAI cloud speech-to-text for this guest session? "
        "क्या इस अतिथि सत्र के लिए OpenAI को आवाज़ भेजने की अनुमति है? Answer yes or no."
    ),
    "cloud_reasoning": (
        "Allow OpenAI cloud reasoning for this guest session? "
        "क्या इस अतिथि सत्र के लिए OpenAI से उत्तर बनवाने की अनुमति है? Answer yes or no."
    ),
    "cloud_tts": (
        "Allow OpenAI to create an AI-generated voice for this guest session? "
        "क्या इस अतिथि सत्र के लिए OpenAI से AI आवाज़ बनवाने की अनुमति है? Answer yes or no."
    ),
}
_YES_RESPONSES = frozenset(("y", "yes", "ha", "haa", "haan", "han", "हाँ", "हां"))
_NO_RESPONSES = frozenset(("n", "no", "na", "nahi", "nahin", "नही", "नहीं", "ना"))
_LOCAL_FD_TYPES = frozenset((stat.S_IFCHR, stat.S_IFIFO))


class LocalGuestDisclosurePrompt(Protocol):
    async def present(self, *, purpose: GuestConsentPurpose, text: str) -> object: ...

    async def decide(self, *, purpose: GuestConsentPurpose, text: str) -> str: ...


@dataclass(frozen=True, slots=True)
class _LocalFdIdentity:
    device: int
    inode: int
    file_type: int
    rdev: int
    access_mode: int


@dataclass(frozen=True, slots=True)
class _BoundLocalFd:
    value: int
    writable: bool
    identity: _LocalFdIdentity

    def require_current(self) -> None:
        if _local_fd_identity(self.value, writable=self.writable) != self.identity:
            raise PermissionError(_UNAVAILABLE)

    def matches_current(self) -> bool:
        try:
            self.require_current()
        except PermissionError:
            return False
        return True


class _TemporaryNonBlocking:
    def __init__(self, descriptor: _BoundLocalFd) -> None:
        self._descriptor = descriptor
        self._restore_blocking = False

    def __enter__(self) -> None:
        self._descriptor.require_current()
        try:
            self._restore_blocking = os.get_blocking(self._descriptor.value)
            if self._restore_blocking:
                os.set_blocking(self._descriptor.value, False)
        except OSError:
            raise PermissionError(_UNAVAILABLE) from None

    def __exit__(self, *_exc: object) -> None:
        if not self._restore_blocking:
            return
        if self._descriptor.matches_current():
            with suppress(OSError):
                os.set_blocking(self._descriptor.value, True)


class PosixLocalGuestDisclosurePrompt:
    """FD-backed POSIX implementation of LocalGuestDisclosurePrompt.

    The adapter writes the supplied prompt text bytes exactly as provided and appends
    one ASCII newline delimiter after each prompt frame. Decisions are one
    newline-bounded UTF-8 token with optional surrounding whitespace. Accepted
    affirmative tokens are: y, yes, ha, haa, haan, han, हाँ, हां. Accepted negative
    tokens are: n, no, na, nahi, nahin, नही, नहीं, ना. Successful decisions return
    only "yes" or "no"; every invalid, remote, stale, timed-out, or oversized
    input fails closed with local_guest_disclosure_unavailable.
    """

    def __init__(
        self,
        *,
        input_fd: int,
        output_fd: int,
        timeout_seconds: float = DEFAULT_LOCAL_GUEST_DISCLOSURE_TIMEOUT_SECONDS,
        max_prompt_bytes: int = MAX_LOCAL_GUEST_DISCLOSURE_PROMPT_BYTES,
        max_response_bytes: int = MAX_LOCAL_GUEST_DISCLOSURE_RESPONSE_BYTES,
    ) -> None:
        if (
            type(timeout_seconds) not in {float, int}
            or not math.isfinite(timeout_seconds)
            or timeout_seconds <= 0
            or timeout_seconds > 30
        ):
            raise ValueError("local guest disclosure timeout invalid")
        if type(max_prompt_bytes) is not int or not 1 <= max_prompt_bytes <= 8192:
            raise ValueError("local guest disclosure prompt bound invalid")
        if type(max_response_bytes) is not int or not 1 <= max_response_bytes <= 256:
            raise ValueError("local guest disclosure response bound invalid")
        self._input = _require_local_fd(input_fd, writable=False)
        self._output = _require_local_fd(output_fd, writable=True)
        self._timeout_seconds = float(timeout_seconds)
        self._max_prompt_bytes = max_prompt_bytes
        self._max_response_bytes = max_response_bytes
        self._lock = asyncio.Lock()

    async def present(self, *, purpose: GuestConsentPurpose, text: str) -> object:
        payload = _prompt_text_bytes(
            purpose=purpose,
            text=text,
            max_prompt_bytes=self._max_prompt_bytes,
        )
        async with self._lock:
            await self._write(payload + b"\n")
        return None

    async def decide(self, *, purpose: GuestConsentPurpose, text: str) -> str:
        payload = _prompt_text_bytes(
            purpose=purpose,
            text=text,
            max_prompt_bytes=self._max_prompt_bytes,
        )
        async with self._lock:
            self._input.require_current()
            self._output.require_current()
            await self._write(payload + b"\n")
            raw_response = await self._read_response()
        return _normalize_response(raw_response)

    async def _write(self, payload: bytes) -> None:
        try:
            async with asyncio.timeout(self._timeout_seconds):
                await _write_all(self._output, payload)
        except TimeoutError:
            raise PermissionError(_UNAVAILABLE) from None

    async def _read_response(self) -> bytes:
        try:
            async with asyncio.timeout(self._timeout_seconds):
                return await _read_newline_bounded_response(
                    self._input,
                    max_response_bytes=self._max_response_bytes,
                )
        except TimeoutError:
            raise PermissionError(_UNAVAILABLE) from None

    def __repr__(self) -> str:
        return "PosixLocalGuestDisclosurePrompt()"


class LocalGuestDisclosurePresentationWriter(Protocol):
    async def record_presentation(
        self,
        *,
        household_id: UUID,
        device_id: UUID,
        context_session_id: UUID,
        purpose: GuestConsentPurpose,
        disclosure_version: str,
    ) -> UUID: ...


class _CeremonyState:
    def __init__(
        self,
        *,
        household_id: UUID,
        device_id: UUID,
        context_session_id: UUID,
        disclosure_version: str,
        prompt: LocalGuestDisclosurePrompt,
        presentations: LocalGuestDisclosurePresentationWriter,
    ) -> None:
        self.household_id = household_id
        self.device_id = device_id
        self.context_session_id = context_session_id
        self.disclosure_version = disclosure_version
        self.prompt = prompt
        self.presentations = presentations
        self.next_purpose_index = 0
        self.pending_presentation_id: UUID | None = None
        self.seen_presentation_ids: set[UUID] = set()
        self.terminal = False
        self.lock = asyncio.Lock()


class _LocalPresenter:
    def __init__(self, state: _CeremonyState) -> None:
        self._state = state

    async def present_disclosure(
        self,
        *,
        household_id: UUID,
        session_id: UUID,
        purpose: GuestConsentPurpose,
        disclosure_version: str,
    ) -> UUID:
        try:
            async with self._state.lock:
                try:
                    if (
                        self._state.terminal
                        or self._state.pending_presentation_id is not None
                        or household_id != self._state.household_id
                        or session_id != self._state.context_session_id
                        or disclosure_version != self._state.disclosure_version
                        or self._state.next_purpose_index >= len(_PURPOSES)
                        or purpose != _PURPOSES[self._state.next_purpose_index]
                    ):
                        raise PermissionError(_UNAVAILABLE)
                    presented = await self._state.prompt.present(
                        purpose=purpose,
                        text=_DISCLOSURES[purpose],
                    )
                    if presented is not None:
                        raise PermissionError(_UNAVAILABLE)
                    presentation_id = _require_uuid(
                        await self._state.presentations.record_presentation(
                            household_id=self._state.household_id,
                            device_id=self._state.device_id,
                            context_session_id=self._state.context_session_id,
                            purpose=purpose,
                            disclosure_version=self._state.disclosure_version,
                        )
                    )
                    if presentation_id in self._state.seen_presentation_ids:
                        raise PermissionError(_UNAVAILABLE)
                    self._state.seen_presentation_ids.add(presentation_id)
                    self._state.pending_presentation_id = presentation_id
                    return presentation_id
                except BaseException:
                    self._state.terminal = True
                    raise
        except asyncio.CancelledError:
            raise
        except Exception:
            raise PermissionError(_UNAVAILABLE) from None


class _LocalResponder:
    def __init__(self, state: _CeremonyState) -> None:
        self._state = state

    async def respond_to_challenge(self, challenge: GuestDisclosureChallenge) -> str:
        try:
            async with self._state.lock:
                try:
                    pending_id = self._state.pending_presentation_id
                    if (
                        self._state.terminal
                        or pending_id is None
                        or self._state.next_purpose_index >= len(_PURPOSES)
                        or type(challenge) is not GuestDisclosureChallenge
                        or challenge.household_id != self._state.household_id
                        or challenge.session_id != self._state.context_session_id
                        or challenge.purpose != _PURPOSES[self._state.next_purpose_index]
                        or challenge.disclosure_version != self._state.disclosure_version
                        or challenge.presentation_receipt_id != pending_id
                        or challenge.state != "open"
                        or challenge.consumed_at is not None
                        or type(challenge.id) is not UUID
                        or challenge.id.int == 0
                    ):
                        raise PermissionError(_UNAVAILABLE)
                    response = await self._state.prompt.decide(
                        purpose=challenge.purpose,
                        text=_DECISIONS[challenge.purpose],
                    )
                    if type(response) is not str or response not in {"yes", "no"}:
                        raise PermissionError(_UNAVAILABLE)
                    self._state.pending_presentation_id = None
                    self._state.next_purpose_index += 1
                    if response == "no" or self._state.next_purpose_index == len(_PURPOSES):
                        self._state.terminal = True
                    return response
                except BaseException:
                    self._state.terminal = True
                    raise
        except asyncio.CancelledError:
            raise
        except Exception:
            raise PermissionError(_UNAVAILABLE) from None


class LocalGuestDisclosureCollector:
    """Create one locally prompted, scope-bound guest cloud ceremony."""

    def __init__(
        self,
        prompt: object,
        presentations: object,
    ) -> None:
        if not _has_async_method(prompt, "present") or not _has_async_method(prompt, "decide"):
            raise TypeError("local guest disclosure prompt required")
        if not _has_async_method(presentations, "record_presentation"):
            raise TypeError("local guest disclosure presentation writer required")
        self._prompt = cast(LocalGuestDisclosurePrompt, prompt)
        self._presentations = cast(
            LocalGuestDisclosurePresentationWriter,
            presentations,
        )
        self._used = False
        self._lock = asyncio.Lock()

    async def collect(
        self,
        *,
        household_id: UUID,
        device_id: UUID,
        context_session_id: UUID,
        disclosure_version: str,
    ) -> GuestCloudDisclosureCeremony:
        try:
            async with self._lock:
                if self._used:
                    raise PermissionError(_UNAVAILABLE)
                checked_household_id = _require_uuid(household_id)
                checked_device_id = _require_uuid(device_id)
                checked_session_id = _require_uuid(context_session_id)
                if type(disclosure_version) is not str or disclosure_version != _DISCLOSURE_VERSION:
                    raise PermissionError(_UNAVAILABLE)
                self._used = True
                state = _CeremonyState(
                    household_id=checked_household_id,
                    device_id=checked_device_id,
                    context_session_id=checked_session_id,
                    disclosure_version=disclosure_version,
                    prompt=self._prompt,
                    presentations=self._presentations,
                )
                return GuestCloudDisclosureCeremony(
                    presenter=_LocalPresenter(state),
                    responder=_LocalResponder(state),
                )
        except asyncio.CancelledError:
            raise
        except Exception:
            raise PermissionError(_UNAVAILABLE) from None

    def __repr__(self) -> str:
        return "LocalGuestDisclosureCollector()"


def _has_async_method(candidate: object, name: str) -> bool:
    method = getattr(candidate, name, None)
    return callable(method) and inspect.iscoroutinefunction(method)


def _require_uuid(candidate: object) -> UUID:
    if type(candidate) is not UUID or candidate.int == 0:
        raise PermissionError(_UNAVAILABLE)
    return candidate


def _require_local_fd(candidate: object, *, writable: bool) -> _BoundLocalFd:
    if type(candidate) is not int or candidate < 0:
        raise PermissionError(_UNAVAILABLE)
    return _BoundLocalFd(
        value=candidate,
        writable=writable,
        identity=_local_fd_identity(candidate, writable=writable),
    )


def _local_fd_identity(fd: int, *, writable: bool) -> _LocalFdIdentity:
    try:
        status = os.fstat(fd)
        flags = fcntl.fcntl(fd, fcntl.F_GETFL)
    except OSError:
        raise PermissionError(_UNAVAILABLE) from None
    file_type = stat.S_IFMT(status.st_mode)
    access_mode = flags & os.O_ACCMODE
    if file_type not in _LOCAL_FD_TYPES:
        raise PermissionError(_UNAVAILABLE)
    if writable and access_mode == os.O_RDONLY:
        raise PermissionError(_UNAVAILABLE)
    if not writable and access_mode == os.O_WRONLY:
        raise PermissionError(_UNAVAILABLE)
    return _LocalFdIdentity(
        device=status.st_dev,
        inode=status.st_ino,
        file_type=file_type,
        rdev=status.st_rdev,
        access_mode=access_mode,
    )


def _prompt_text_bytes(
    *,
    purpose: object,
    text: object,
    max_prompt_bytes: int,
) -> bytes:
    if purpose not in _PURPOSES or type(text) is not str:
        raise PermissionError(_UNAVAILABLE)
    try:
        payload = text.encode("utf-8")
    except UnicodeError:
        raise PermissionError(_UNAVAILABLE) from None
    if len(payload) > max_prompt_bytes:
        raise PermissionError(_UNAVAILABLE)
    return payload


async def _write_all(descriptor: _BoundLocalFd, payload: bytes) -> None:
    with _TemporaryNonBlocking(descriptor):
        view = memoryview(payload)
        written = 0
        while written < len(view):
            descriptor.require_current()
            try:
                count = os.write(descriptor.value, view[written:])
            except BlockingIOError:
                await _wait_for_fd(descriptor.value, writable=True)
                continue
            except InterruptedError:
                continue
            except OSError:
                raise PermissionError(_UNAVAILABLE) from None
            if count <= 0:
                raise PermissionError(_UNAVAILABLE)
            written += count


async def _read_newline_bounded_response(
    descriptor: _BoundLocalFd,
    *,
    max_response_bytes: int,
) -> bytes:
    response = bytearray()
    with _TemporaryNonBlocking(descriptor):
        while True:
            descriptor.require_current()
            read_size = max_response_bytes + 1 - len(response)
            try:
                chunk = os.read(descriptor.value, read_size)
            except BlockingIOError:
                await _wait_for_fd(descriptor.value, writable=False)
                continue
            except InterruptedError:
                continue
            except OSError:
                raise PermissionError(_UNAVAILABLE) from None
            if chunk == b"":
                raise PermissionError(_UNAVAILABLE)
            newline = chunk.find(b"\n")
            if newline >= 0:
                if newline != len(chunk) - 1:
                    raise PermissionError(_UNAVAILABLE)
                response.extend(chunk[:newline])
                if len(response) > max_response_bytes:
                    raise PermissionError(_UNAVAILABLE)
                return bytes(response)
            response.extend(chunk)
            if len(response) > max_response_bytes:
                raise PermissionError(_UNAVAILABLE)


async def _wait_for_fd(fd: int, *, writable: bool) -> None:
    loop = asyncio.get_running_loop()
    waiter = loop.create_future()

    def wake() -> None:
        if not waiter.done():
            waiter.set_result(None)

    try:
        if writable:
            loop.add_writer(fd, wake)
        else:
            loop.add_reader(fd, wake)
    except (NotImplementedError, OSError, RuntimeError):
        raise PermissionError(_UNAVAILABLE) from None
    try:
        await waiter
    finally:
        if writable:
            with suppress(OSError, RuntimeError, ValueError):
                loop.remove_writer(fd)
        else:
            with suppress(OSError, RuntimeError, ValueError):
                loop.remove_reader(fd)
        if not waiter.done():
            waiter.cancel()


def _normalize_response(raw_response: bytes) -> str:
    try:
        candidate = normalize("NFKC", raw_response.decode("utf-8")).casefold().strip()
    except UnicodeError:
        raise PermissionError(_UNAVAILABLE) from None
    if candidate in _YES_RESPONSES:
        return "yes"
    if candidate in _NO_RESPONSES:
        return "no"
    raise PermissionError(_UNAVAILABLE)


__all__ = [
    "DEFAULT_LOCAL_GUEST_DISCLOSURE_TIMEOUT_SECONDS",
    "LocalGuestDisclosureCollector",
    "LocalGuestDisclosurePresentationWriter",
    "LocalGuestDisclosurePrompt",
    "MAX_LOCAL_GUEST_DISCLOSURE_PROMPT_BYTES",
    "MAX_LOCAL_GUEST_DISCLOSURE_RESPONSE_BYTES",
    "PosixLocalGuestDisclosurePrompt",
]
