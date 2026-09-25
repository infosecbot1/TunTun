"""Exact production-owned privacy read sources."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from tuntun_contracts.ports import ClockPort
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.api.middleware import OwnerApiBoundaryConfig
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.component_reconciliation import PrivacyComponentReconciler
from tuntun_core.services.privacy.observations import (
    PrivacyObservationStore,
    PrivacyRuntimeObservation,
)
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.privacy.reconciliation_boundary import PrivacyReconciliationBoundary
from tuntun_core.services.privacy.supervisor import PrivacySupervisor
from tuntun_core.services.providers.route_authorization import RouteAuthorizationService
from tuntun_core.workers.privacy_post_response_worker import PrivacyPostResponseWorker
from tuntun_privacy_atomic import NativeAuthorityWord

if TYPE_CHECKING:
    from .container import CoreContainer, PrivacyPostResponseProductionRuntime, ProductionContainer

_ISSUER = object()


@dataclass(frozen=True, slots=True, init=False, eq=False, repr=False)
class OwnerPrivacyReadSources:
    """Internal composition seal, not a credential or replacement authority."""

    _issuer: object
    _identity: OwnerPrivacyReadSources
    _production: ProductionContainer
    _core: CoreContainer
    _factory: AsyncUnitOfWorkFactory
    _clock: ClockPort
    _boundary: OwnerApiBoundaryConfig
    _runtime: PrivacyPostResponseProductionRuntime | None
    _authority: PrivacyAuthorityStore | None
    _word: NativeAuthorityWord | None
    _store: PrivacyObservationStore | None
    _worker: PrivacyPostResponseWorker | None
    _supervisor: PrivacySupervisor | None
    _reconciler: PrivacyComponentReconciler | None
    _reconciliation: PrivacyReconciliationBoundary | None
    _operations: PrivacyOperationTracker
    _route_authorizer: RouteAuthorizationService

    def __init__(self) -> None:
        raise TypeError("owner_privacy_sources_opaque")

    def __repr__(self) -> str:
        return "OwnerPrivacyReadSources()"

    @classmethod
    def from_production(
        cls, production: ProductionContainer, boundary: OwnerApiBoundaryConfig
    ) -> OwnerPrivacyReadSources:
        from .container import (
            CoreContainer,
            PrivacyPostResponseProductionRuntime,
            ProductionContainer,
        )

        if (
            cls is not OwnerPrivacyReadSources
            or type(production) is not ProductionContainer
            or type(production.core) is not CoreContainer
            or type(boundary) is not OwnerApiBoundaryConfig
            or boundary.access_mode != "loopback"
        ):
            raise TypeError("owner_privacy_sources_composition_invalid")
        boundary.__post_init__()
        core = production.core
        runtime = production.privacy_post_response
        authority = None
        worker = None
        supervisor = None
        reconciler = None
        reconciliation = None
        if runtime is not None:
            if (
                type(runtime) is not PrivacyPostResponseProductionRuntime
                or type(runtime.authority) is not PrivacyAuthorityStore
                or type(runtime.worker) is not PrivacyPostResponseWorker
                or type(runtime.supervisor) is not PrivacySupervisor
                or type(runtime.component_reconciler) is not PrivacyComponentReconciler
                or type(runtime.worker._reconciliation_boundary)
                is not PrivacyReconciliationBoundary
            ):
                raise TypeError("owner_privacy_sources_composition_invalid")
            authority = runtime.authority
            worker = runtime.worker
            supervisor = runtime.supervisor
            reconciler = runtime.component_reconciler
            reconciliation = worker._reconciliation_boundary
        result = object.__new__(cls)
        values = {
            "_issuer": _ISSUER,
            "_identity": result,
            "_production": production,
            "_core": core,
            "_factory": core.sqlcipher_uow_factory,
            "_clock": core.clock,
            "_boundary": boundary,
            "_runtime": runtime,
            "_authority": authority,
            "_word": None if authority is None else authority._word,
            "_store": None if authority is None else authority.observations,
            "_worker": worker,
            "_supervisor": supervisor,
            "_reconciler": reconciler,
            "_reconciliation": reconciliation,
            "_operations": core.operations,
            "_route_authorizer": core.route_authorizer,
        }
        for name, value in values.items():
            object.__setattr__(result, name, value)
        result._require_graph()
        return result

    def _sealed(self) -> None:
        if (
            type(self) is not OwnerPrivacyReadSources
            or getattr(self, "_issuer", None) is not _ISSUER
            or getattr(self, "_identity", None) is not self
        ):
            raise RuntimeError("owner_privacy_sources_invalid")

    @property
    def boundary(self) -> OwnerApiBoundaryConfig:
        self._sealed()
        return self._boundary

    @property
    def privacy_authority(self) -> PrivacyAuthorityStore | None:
        self._sealed()
        return self._authority

    def _require_graph(self) -> None:
        self._sealed()
        core, runtime, authority = self._core, self._runtime, self._authority
        self._boundary.__post_init__()
        if (
            self._production.core is not core
            or self._production.privacy_post_response is not runtime
            or type(self._factory) is not AsyncUnitOfWorkFactory
            or core.sqlcipher_uow_factory is not self._factory
            or core.clock is not self._clock
            or core.operations is not self._operations
            or type(self._operations) is not PrivacyOperationTracker
            or self._operations.authority is not authority
            or core.route_authorizer is not self._route_authorizer
            or type(self._route_authorizer) is not RouteAuthorizationService
            or self._route_authorizer._privacy_authority is not authority
            or self._boundary.access_mode != "loopback"
        ):
            raise RuntimeError("owner_privacy_sources_graph_invalid")
        if runtime is None:
            return
        worker, supervisor = self._worker, self._supervisor
        reconciler, reconciliation = self._reconciler, self._reconciliation
        if (
            authority is None
            or runtime.authority is not authority
            or authority._word is not self._word
            or type(self._word) is not NativeAuthorityWord
            or authority.observations is not self._store
            or worker is None
            or runtime.worker is not worker
            or supervisor is None
            or runtime.supervisor is not supervisor
            or reconciler is None
            or runtime.component_reconciler is not reconciler
            or reconciliation is None
            or worker._reconciliation_boundary is not reconciliation
            or reconciliation._core is not core
            or worker._authority is not authority
            or supervisor._authority is not authority
            or worker._components is not reconciler
            or supervisor._components is not reconciler
            or supervisor._post_response is not worker
            or worker._observation_store is not self._store
            or supervisor._observation_store is not self._store
            or reconciler._observations is not self._store
        ):
            raise RuntimeError("owner_privacy_sources_graph_invalid")
        reconciliation._require_graph()
        if self._store is not None:
            if (
                type(self._store) is not PrivacyObservationStore
                or self._store._clock is not self._clock
            ):
                raise RuntimeError("owner_privacy_sources_graph_invalid")
            self._store.require_authority(authority)

    def require_binding(
        self, *, factory: AsyncUnitOfWorkFactory, clock: ClockPort, boundary: OwnerApiBoundaryConfig
    ) -> None:
        self._require_graph()
        if (
            factory is not self._factory
            or clock is not self._clock
            or boundary is not self._boundary
        ):
            raise RuntimeError("owner_privacy_sources_binding_invalid")

    def snapshot(self) -> PrivacyRuntimeObservation:
        self._require_graph()
        if self._store is None:
            raise RuntimeError("owner_privacy_observation_unavailable")
        snapshot = self._store.snapshot()
        self.revalidate(snapshot)
        return snapshot

    def revalidate(self, snapshot: PrivacyRuntimeObservation) -> None:
        self._require_graph()
        if self._store is None or self._authority is None:
            raise RuntimeError("owner_privacy_observation_unavailable")
        if type(snapshot) is not PrivacyRuntimeObservation or snapshot.clock_healthy is not True:
            raise RuntimeError("owner_privacy_observation_unavailable")
        self._store.revalidate(snapshot)
        if self._authority.state_snapshot() != snapshot.authority:
            raise RuntimeError("owner_privacy_observation_unavailable")
