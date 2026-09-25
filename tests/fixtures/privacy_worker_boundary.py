"""Strict worker-only reconciliation scope support for isolated tests.

This fixture validates the selected scope but does not claim production database
coverage and is not accepted by concrete reconciliation adapters.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from tuntun_core.services.privacy.authority_store import (
    PrivacyAuthorityObservation,
    PrivacyAuthorityStore,
)


@dataclass(frozen=True, slots=True)
class WorkerOnlyPrivacyScope:
    owner: object
    target: object
    observation: PrivacyAuthorityObservation | None
    deadline: float


class WorkerOnlyPrivacyBoundary:
    def __init__(self, authority: PrivacyAuthorityStore) -> None:
        self.authority = authority

    def require_caller_not_producing(self, requester: asyncio.Task[object] | None) -> None:
        del requester

    def issue_scope(
        self,
        *,
        target: object,
        observation: PrivacyAuthorityObservation | None,
        deadline: float,
    ) -> WorkerOnlyPrivacyScope:
        return WorkerOnlyPrivacyScope(self, target, observation, deadline)

    def require_current(self, scope: WorkerOnlyPrivacyScope) -> None:
        if type(scope) is not WorkerOnlyPrivacyScope or scope.owner is not self:
            raise RuntimeError("privacy_effect_scope_invalid")
        if asyncio.get_running_loop().time() >= scope.deadline:
            raise TimeoutError("privacy_effect_scope_expired")
        observation = scope.observation
        if type(observation) is not PrivacyAuthorityObservation or observation.closed is not True:
            raise PermissionError("privacy_effect_observation_closed_required")
        current = self.authority.state_snapshot()
        if current.process_epoch != observation.process_epoch or current != observation:
            raise PermissionError("privacy_generation_stale")


__all__ = ["WorkerOnlyPrivacyBoundary", "WorkerOnlyPrivacyScope"]
