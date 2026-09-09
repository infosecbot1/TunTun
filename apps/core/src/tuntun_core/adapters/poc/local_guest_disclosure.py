"""Bound local disclosure ceremony for the supervised Reachy POC."""

from __future__ import annotations

import asyncio
import inspect
from typing import Protocol, cast
from uuid import UUID

from tuntun_core.bootstrap.installed_live_cloud import GuestCloudDisclosureCeremony
from tuntun_core.domain.profile import GuestConsentPurpose, GuestDisclosureChallenge

_UNAVAILABLE = "local_guest_disclosure_unavailable"
_DISCLOSURE_VERSION = "phase1-disclosure-v1"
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


class LocalGuestDisclosurePrompt(Protocol):
    async def present(self, *, purpose: GuestConsentPurpose, text: str) -> object: ...

    async def decide(self, *, purpose: GuestConsentPurpose, text: str) -> str: ...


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
        if not _has_async_method(prompt, "present") or not _has_async_method(
            prompt, "decide"
        ):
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
                if (
                    type(disclosure_version) is not str
                    or disclosure_version != _DISCLOSURE_VERSION
                ):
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


__all__ = [
    "LocalGuestDisclosureCollector",
    "LocalGuestDisclosurePresentationWriter",
    "LocalGuestDisclosurePrompt",
]
