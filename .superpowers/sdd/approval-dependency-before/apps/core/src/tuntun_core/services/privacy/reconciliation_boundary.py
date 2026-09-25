"""Composition-owned proof boundary for native privacy reconciliation."""

from __future__ import annotations

import asyncio
import math
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID

from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.budget.reconciler import ExpiredBudgetReconciler
from tuntun_core.services.privacy.authority_store import (
    PrivacyAuthorityObservation,
    PrivacyAuthorityStore,
)
from tuntun_core.services.privacy.operation_lifetime import (
    ClosedOperationProof,
    PrivacyOperationTracker,
    _require_exact_closed_observation,
)
from tuntun_core.services.providers.call_repository import ProviderCallRepository
from tuntun_core.services.providers.gateway import ProviderGateway
from tuntun_core.services.providers.route_authorization import RouteAuthorizationService
from tuntun_core.services.sessions.manager import SessionManager
from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator
from tuntun_privacy_atomic import GENERATION_MAX, decode_word

if TYPE_CHECKING:
    from tuntun_core.bootstrap.container import CoreContainer
    from tuntun_core.services.privacy.post_response_jobs import PrivacyPostResponseJobRow
    from tuntun_core.workers.privacy_post_response_worker import PrivacyRecoveryReceipt

_BOUNDARY_KEY = object()
_SCOPE_KEY = object()
_PROOF_KEY = object()


def _require_observation_shape(observation: PrivacyAuthorityObservation) -> None:
    if type(observation) is not PrivacyAuthorityObservation:
        raise TypeError("privacy_effect_observation_invalid")
    if type(observation.process_epoch) is not UUID or type(observation.closed) is not bool:
        raise TypeError("privacy_effect_observation_invalid")
    if type(observation.generation) is not int or type(observation.raw_word) is not int:
        raise TypeError("privacy_effect_observation_invalid")
    closed, exhausted, generation = decode_word(observation.raw_word)
    if generation < 1 or generation != observation.generation or closed is not observation.closed:
        raise ValueError("privacy_effect_observation_invalid")
    if exhausted and (not closed or generation != GENERATION_MAX):
        raise ValueError("privacy_effect_observation_invalid")


def _require_deadline(deadline: float, loop: asyncio.AbstractEventLoop) -> None:
    if type(deadline) not in (int, float) or not math.isfinite(deadline):
        raise ValueError("privacy_effect_deadline_invalid")
    if deadline <= loop.time():
        raise TimeoutError("privacy_effect_scope_expired")


def _target_types() -> tuple[type[object], type[object]]:
    from tuntun_core.services.privacy.post_response_jobs import PrivacyPostResponseJobRow
    from tuntun_core.workers.privacy_post_response_worker import PrivacyRecoveryReceipt

    return PrivacyPostResponseJobRow, PrivacyRecoveryReceipt


@dataclass(frozen=True, slots=True, init=False)
class PrivacyEffectScope:
    """An immutable, issuer-bound attempt scope."""

    target: PrivacyPostResponseJobRow | PrivacyRecoveryReceipt
    observation: PrivacyAuthorityObservation | None
    deadline: float
    _issuer: PrivacyReconciliationBoundary
    _loop: asyncio.AbstractEventLoop
    _identity: PrivacyEffectScope

    def __init__(
        self,
        key: object,
        *,
        issuer: PrivacyReconciliationBoundary,
        loop: asyncio.AbstractEventLoop,
        target: PrivacyPostResponseJobRow | PrivacyRecoveryReceipt,
        observation: PrivacyAuthorityObservation | None,
        deadline: float,
    ) -> None:
        if key is not _SCOPE_KEY:
            raise TypeError("privacy_effect_scope_private")
        object.__setattr__(self, "target", target)
        object.__setattr__(self, "observation", observation)
        object.__setattr__(self, "deadline", deadline)
        object.__setattr__(self, "_issuer", issuer)
        object.__setattr__(self, "_loop", loop)
        object.__setattr__(self, "_identity", self)


class PrivacyReconciliationBoundary:
    __slots__ = (
        "_authority",
        "_coordinator",
        "_core",
        "_guard",
        "_identity",
        "_reconciler",
        "_sessions",
        "_tracker",
        "_uow_factory",
    )

    def __init__(
        self,
        key: object,
        *,
        core: CoreContainer,
        sessions: SessionManager,
        coordinator: TurnCoordinator,
        reconciler: ExpiredBudgetReconciler,
        authority: PrivacyAuthorityStore,
        tracker: PrivacyOperationTracker,
        guard: BudgetGuard,
        uow_factory: AsyncUnitOfWorkFactory,
    ) -> None:
        if key is not _BOUNDARY_KEY:
            raise TypeError("privacy_reconciliation_boundary_private")
        self._core = core
        self._sessions = sessions
        self._coordinator = coordinator
        self._reconciler = reconciler
        self._authority = authority
        self._tracker = tracker
        self._guard = guard
        self._uow_factory = uow_factory
        self._identity = self

    @classmethod
    def from_production_core(
        cls,
        *,
        core: CoreContainer,
        sessions: SessionManager,
        coordinator: TurnCoordinator,
        reconciler: ExpiredBudgetReconciler,
    ) -> PrivacyReconciliationBoundary:
        from tuntun_core.bootstrap.container import CoreContainer

        if (
            type(core) is not CoreContainer
            or type(sessions) is not SessionManager
            or type(coordinator) is not TurnCoordinator
            or type(reconciler) is not ExpiredBudgetReconciler
        ):
            raise TypeError("privacy_reconciliation_composition_invalid")
        tracker = core.operations
        if type(tracker) is not PrivacyOperationTracker:
            raise TypeError("privacy_reconciliation_native_authority_required")
        authority = tracker.authority
        if type(authority) is not PrivacyAuthorityStore:
            raise TypeError("privacy_reconciliation_native_authority_required")
        boundary = cls(
            _BOUNDARY_KEY,
            core=core,
            sessions=sessions,
            coordinator=coordinator,
            reconciler=reconciler,
            authority=authority,
            tracker=tracker,
            guard=core.budget_guard,
            uow_factory=core.sqlcipher_uow_factory,
        )
        boundary._require_graph()
        return boundary

    @property
    def authority(self) -> PrivacyAuthorityStore:
        self._sealed()
        return self._authority

    def _sealed(self) -> None:
        if self._identity is not self:
            raise RuntimeError("privacy_reconciliation_boundary_invalid")

    def _require_graph(self) -> None:
        self._sealed()
        core = self._core
        tracker = self._tracker
        authority = self._authority
        if (
            type(tracker) is not PrivacyOperationTracker
            or core.operations is not tracker
            or tracker.authority is not authority
            or type(authority) is not PrivacyAuthorityStore
            or type(core.route_authorizer) is not RouteAuthorizationService
            or core.route_authorizer._privacy_authority is not authority
            or type(self._coordinator) is not TurnCoordinator
            or self._coordinator.privacy_authority is not authority
            or self._coordinator.operations is not tracker
            or type(self._sessions) is not SessionManager
            or self._sessions._coordinator is not self._coordinator
            or type(self._guard) is not BudgetGuard
            or core.budget_guard is not self._guard
            or self._coordinator._budget is not self._guard
            or self._reconciler._guard is not self._guard
            or type(core.provider_gateway) is not ProviderGateway
            or core.provider_gateway._budget is not self._guard
            or type(core.provider_call_repository) is not ProviderCallRepository
            or core.provider_gateway.calls is not core.provider_call_repository
            or type(self._uow_factory) is not AsyncUnitOfWorkFactory
            or core.sqlcipher_uow_factory is not self._uow_factory
            or self._guard._uow_factory is not self._uow_factory
            or core.provider_call_repository.uow_factory is not self._uow_factory
            or self._reconciler._uow_factory is not self._uow_factory
        ):
            raise RuntimeError("privacy_reconciliation_composition_invalid")

    def require_caller_not_producing(
        self,
        requester: asyncio.Task[object] | None,
    ) -> None:
        self._require_graph()
        self._tracker._require_not_joining_any(requester)

    def issue_scope(
        self,
        *,
        target: PrivacyPostResponseJobRow | PrivacyRecoveryReceipt,
        observation: PrivacyAuthorityObservation | None,
        deadline: float,
    ) -> PrivacyEffectScope:
        self._require_graph()
        self._tracker._affinity()
        loop = asyncio.get_running_loop()
        _require_deadline(deadline, loop)
        job_type, recovery_type = _target_types()
        if type(target) not in (job_type, recovery_type):
            raise TypeError("privacy_effect_target_invalid")
        if observation is not None:
            _require_observation_shape(observation)
        if type(target) is recovery_type and (
            observation is None or observation.closed is not True
        ):
            raise PermissionError("privacy_effect_observation_closed_required")
        retained_observation = (
            None
            if observation is None
            else PrivacyAuthorityObservation(
                process_epoch=observation.process_epoch,
                closed=observation.closed,
                generation=observation.generation,
                raw_word=observation.raw_word,
            )
        )
        return PrivacyEffectScope(
            _SCOPE_KEY,
            issuer=self,
            loop=loop,
            target=target,
            observation=retained_observation,
            deadline=deadline,
        )

    def _require_scope_seal(self, scope: PrivacyEffectScope) -> None:
        if (
            type(scope) is not PrivacyEffectScope
            or scope._identity is not scope
            or scope._issuer is not self
        ):
            raise RuntimeError("privacy_effect_scope_invalid")

    def require_current(self, scope: PrivacyEffectScope) -> None:
        self._require_graph()
        self._require_scope_seal(scope)
        self._tracker._affinity()
        loop = asyncio.get_running_loop()
        if scope._loop is not loop:
            raise RuntimeError("privacy_effect_scope_loop_invalid")
        _require_deadline(scope.deadline, loop)
        job_type, recovery_type = _target_types()
        if type(scope.target) not in (job_type, recovery_type):
            raise RuntimeError("privacy_effect_scope_invalid")
        observation = scope.observation
        if observation is None:
            raise PermissionError("privacy_effect_observation_closed_required")
        _require_observation_shape(observation)
        if observation.closed is not True:
            raise PermissionError("privacy_effect_observation_closed_required")
        self._tracker._require_closed_observation(self._authority, observation)

    async def drain(self, scope: PrivacyEffectScope) -> ClosedOperationProof:
        self.require_current(scope)
        observation = scope.observation
        if observation is None:
            raise PermissionError("privacy_effect_observation_closed_required")
        proof = await self._tracker.observe_closed(observation).wait(
            deadline=scope.deadline,
        )
        self.require_current(scope)
        proof.require_current(tracker=self._tracker)
        return proof

    async def budget_proof(
        self,
        scope: PrivacyEffectScope,
    ) -> ClosedGlobalQuiescenceProof:
        operation_proof = await self.drain(scope)
        proof = ClosedGlobalQuiescenceProof(
            _PROOF_KEY,
            boundary=self,
            scope=scope,
            operation_proof=operation_proof,
            authority=self._authority,
            tracker=self._tracker,
            reconciler=self._reconciler,
            guard=self._guard,
            uow_factory=self._uow_factory,
        )
        proof.require_current(reconciler=self._reconciler)
        return proof


@dataclass(frozen=True, slots=True, init=False)
class ClosedGlobalQuiescenceProof:
    """Opaque evidence that the composed native producers are quiescent."""

    scope: PrivacyEffectScope
    _boundary: PrivacyReconciliationBoundary
    _operation_proof: ClosedOperationProof
    _authority: PrivacyAuthorityStore
    _tracker: PrivacyOperationTracker
    _reconciler: ExpiredBudgetReconciler
    _guard: BudgetGuard
    _uow_factory: AsyncUnitOfWorkFactory
    _identity: ClosedGlobalQuiescenceProof

    def __init__(
        self,
        key: object,
        *,
        boundary: PrivacyReconciliationBoundary,
        scope: PrivacyEffectScope,
        operation_proof: ClosedOperationProof,
        authority: PrivacyAuthorityStore,
        tracker: PrivacyOperationTracker,
        reconciler: ExpiredBudgetReconciler,
        guard: BudgetGuard,
        uow_factory: AsyncUnitOfWorkFactory,
    ) -> None:
        if key is not _PROOF_KEY:
            raise TypeError("privacy_global_proof_private")
        object.__setattr__(self, "scope", scope)
        object.__setattr__(self, "_boundary", boundary)
        object.__setattr__(self, "_operation_proof", operation_proof)
        object.__setattr__(self, "_authority", authority)
        object.__setattr__(self, "_tracker", tracker)
        object.__setattr__(self, "_reconciler", reconciler)
        object.__setattr__(self, "_guard", guard)
        object.__setattr__(self, "_uow_factory", uow_factory)
        object.__setattr__(self, "_identity", self)

    def _sealed(self) -> None:
        if self._identity is not self:
            raise RuntimeError("privacy_global_proof_invalid")

    def require_current(self, *, reconciler: ExpiredBudgetReconciler) -> None:
        self._sealed()
        self._boundary.require_current(self.scope)
        self._operation_proof.require_current(tracker=self._tracker)
        if (
            type(reconciler) is not ExpiredBudgetReconciler
            or reconciler is not self._reconciler
            or reconciler._guard is not self._guard
            or reconciler._uow_factory is not self._uow_factory
        ):
            raise RuntimeError("privacy_global_proof_invalid")
        self._operation_proof.require_current(tracker=self._tracker)
        self._boundary.require_current(self.scope)

    def require_native_current(self) -> None:
        self._sealed()
        observation = self.scope.observation
        if observation is None:
            raise RuntimeError("privacy_global_proof_invalid")
        _require_exact_closed_observation(self._authority, observation)
