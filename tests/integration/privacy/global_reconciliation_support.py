from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from tuntun_core.bootstrap.container import CoreContainer
from tuntun_core.services.budget.reconciler import ExpiredBudgetReconciler
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.providers.route_authorization import RouteAuthorizationService
from tuntun_core.services.sessions.manager import SessionManager
from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator

if TYPE_CHECKING:
    from tuntun_core.services.privacy.reconciliation_boundary import (
        PrivacyReconciliationBoundary,
    )


@dataclass(frozen=True, slots=True)
class NativeCase:
    core: CoreContainer
    authority: PrivacyAuthorityStore
    tracker: PrivacyOperationTracker
    sessions: SessionManager
    coordinator: TurnCoordinator
    reconciler: ExpiredBudgetReconciler
    boundary: PrivacyReconciliationBoundary

    async def aclose(self) -> None:
        current = asyncio.current_task()
        for _ in range(4):
            owned = {
                *self.sessions._operations.values(),
                *self.coordinator._background,
                *self.coordinator._cancelling.values(),
                *(task for tasks in self.coordinator._tasks.values() for task in tasks),
                *(
                    task
                    for tasks in self.coordinator._reconciliation_tasks.values()
                    for task in tasks
                ),
            }
            live = tuple(
                task for task in owned if task is not current and not asyncio.Future.done(task)
            )
            if not live:
                return
            for task in live:
                task.cancel()
            await asyncio.gather(*live, return_exceptions=True)
        raise RuntimeError("native_case_owned_work_live")


def make_native_case(
    *,
    factory: Any,
    clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
    provider_defaults: Any,
    route_request: Any,
    reachy: Any,
    process_epoch: UUID | None = None,
) -> NativeCase:
    from tuntun_core.services.privacy.reconciliation_boundary import (
        PrivacyReconciliationBoundary,
    )

    from tests.fixtures.provider_routes import PrerequisitesFake

    authority = PrivacyAuthorityStore(uuid4() if process_epoch is None else process_epoch)
    tracker = PrivacyOperationTracker(authority)
    authorizer = RouteAuthorizationService(
        factory,
        PrerequisitesFake(route_request),
        clock,
        privacy_authority=authority,
    )
    core = CoreContainer(
        sqlcipher_uow_factory=factory,
        clock=clock,
        route_authorizer=authorizer,
        price_catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        provider_defaults=provider_defaults,
        operations=tracker,
    )
    reconciler = ExpiredBudgetReconciler(factory, clock, core.budget_guard)
    coordinator = TurnCoordinator(
        core.budget_guard,
        reachy,
        clock,
        privacy_authority=authority,
        operations=tracker,
    )
    sessions = SessionManager(coordinator)
    boundary = PrivacyReconciliationBoundary.from_production_core(
        core=core,
        sessions=sessions,
        coordinator=coordinator,
        reconciler=reconciler,
    )
    return NativeCase(
        core=core,
        authority=authority,
        tracker=tracker,
        sessions=sessions,
        coordinator=coordinator,
        reconciler=reconciler,
        boundary=boundary,
    )
