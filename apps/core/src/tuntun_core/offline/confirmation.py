from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthenticationChallenge,
    AuthenticationRequest,
    AuthenticationResponse,
    AuthGrant,
)


class _AuthenticationServicePort(Protocol):
    async def start(self, request: AuthenticationRequest) -> AuthenticationChallenge: ...

    async def verify(self, response: AuthenticationResponse) -> AuthGrant: ...


class _PromptPlayerPort(Protocol):
    async def play_exact(self, display_text: str) -> None: ...


class _ResponseListenerPort(Protocol):
    async def explicit_confirmation_for(self, challenge_id: UUID, expires_at: datetime) -> str: ...


class _ClockPort(Protocol):
    def now(self) -> datetime: ...


class OfflineConfirmationAdapter:
    def __init__(
        self,
        authentication: _AuthenticationServicePort,
        prompt_player: _PromptPlayerPort,
        response_listener: _ResponseListenerPort,
        clock: _ClockPort,
    ) -> None:
        self._authentication = authentication
        self._prompts = prompt_player
        self._responses = response_listener
        self._clock = clock

    async def confirm_exact(self, binding: ActionBinding, display_text: str) -> AuthGrant:
        if type(binding) is not ActionBinding:
            raise TypeError("offline_confirmation_binding_invalid")
        if binding.subject_id is None:
            raise PermissionError("offline_confirmation_subject_required")
        if type(display_text) is not str or not 1 <= len(display_text) <= 512:
            raise ValueError("offline_confirmation_display_invalid")
        challenge = await self._authentication.start(
            AuthenticationRequest(
                subject_id=binding.subject_id,
                binding=binding,
                requested_assurance=AssuranceLevel.CONFIRMED,
            )
        )
        _require_confirmation_challenge(challenge, binding)
        await self._prompts.play_exact(display_text)
        response = await self._responses.explicit_confirmation_for(
            challenge.challenge_id,
            challenge.expires_at,
        )
        if type(response) is not str:
            raise TypeError("offline_confirmation_response_invalid")
        grant = await self._authentication.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=response,
                occurred_at=self._clock.now(),
            )
        )
        if type(grant) is not AuthGrant or grant.binding != binding:
            raise TypeError("offline_confirmation_grant_invalid")
        return grant


def _require_confirmation_challenge(
    challenge: AuthenticationChallenge,
    binding: ActionBinding,
) -> None:
    if type(challenge) is not AuthenticationChallenge:
        raise TypeError("offline_confirmation_challenge_invalid")
    if (
        challenge.binding != binding
        or challenge.factor != "confirmation"
        or challenge.subject_id != binding.subject_id
    ):
        raise PermissionError("offline_confirmation_challenge_mismatch")


__all__ = ("OfflineConfirmationAdapter",)
