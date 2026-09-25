"""Exact disabled production graph support for owner-read composition tests."""

from __future__ import annotations

from dataclasses import dataclass

from tuntun_contracts.ports import ClockPort
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.api.middleware import OwnerApiBoundaryConfig
from tuntun_core.bootstrap.container import CoreContainer, ProductionContainer
from tuntun_core.bootstrap.owner_offline_sources import OwnerOfflineReadSources
from tuntun_core.bootstrap.owner_privacy_sources import OwnerPrivacyReadSources
from tuntun_core.bootstrap.owner_reachy_access_sources import OwnerReachyAccessReadSources
from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.providers.route_authorization import RouteAuthorizationService


@dataclass(frozen=True, slots=True)
class DisabledOwnerPrivacyReadBundles:
    production: ProductionContainer
    privacy: OwnerPrivacyReadSources
    reachy_access: OwnerReachyAccessReadSources
    offline: OwnerOfflineReadSources


def disabled_owner_privacy_read_bundles(
    *,
    factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    boundary: OwnerApiBoundaryConfig,
) -> DisabledOwnerPrivacyReadBundles:
    """Issue sealed disabled sources from one coherent structural production graph."""

    if (
        type(factory) is not AsyncUnitOfWorkFactory
        or not callable(getattr(clock, "now", None))
        or type(boundary) is not OwnerApiBoundaryConfig
    ):
        raise TypeError("disabled owner privacy test composition is incomplete")
    operations = PrivacyOperationTracker(None)
    route_authorizer = RouteAuthorizationService(
        factory,
        object(),  # type: ignore[arg-type]
        clock,
        privacy_authority=None,
    )
    core = object.__new__(CoreContainer)
    core.sqlcipher_uow_factory = factory
    core.clock = clock
    core.operations = operations
    core.route_authorizer = route_authorizer
    production = object.__new__(ProductionContainer)
    production.core = core
    production.privacy_post_response = None
    privacy = OwnerPrivacyReadSources.from_production(production, boundary)
    reachy_access = OwnerReachyAccessReadSources(
        boundary=boundary,
        supervisor=None,
        current_session=None,
        privacy_authority=None,
    )
    offline = OwnerOfflineReadSources(
        boundary=boundary,
        lifecycle=OfflineAsrStatusLifecycle(clock),
        privacy_authority=None,
    )
    return DisabledOwnerPrivacyReadBundles(
        production=production,
        privacy=privacy,
        reachy_access=reachy_access,
        offline=offline,
    )


__all__ = ("DisabledOwnerPrivacyReadBundles", "disabled_owner_privacy_read_bundles")
