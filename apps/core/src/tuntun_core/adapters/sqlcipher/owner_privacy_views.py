"""Current-process owner Privacy reads."""

from datetime import datetime, timedelta
from threading import Lock
from uuid import UUID

from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_contracts.ports import ClockPort
from tuntun_core.api.operational_dtos import PrivacyView
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.owner_privacy_projection import project_owner_privacy
from tuntun_core.api.owner_privacy_read import OwnerPrivacyReadResult
from tuntun_core.bootstrap.owner_privacy_sources import OwnerPrivacyReadSources
from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService

from .async_unit_of_work import AsyncUnitOfWorkFactory

_UNAVAILABLE = "owner_privacy_read_unavailable"


def _utc(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise PermissionError(_UNAVAILABLE)
    return value


class OwnerPrivacyReader:
    def __init__(
        self,
        *,
        household_id: UUID,
        async_uow_factory: AsyncUnitOfWorkFactory,
        clock: ClockPort,
        authority: ProductionOwnerPasskeyAuthService,
        sources: OwnerPrivacyReadSources,
    ) -> None:
        if (
            type(household_id) is not UUID
            or household_id.int == 0
            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
            or not callable(getattr(clock, "now", None))
            or type(authority) is not ProductionOwnerPasskeyAuthService
            or type(sources) is not OwnerPrivacyReadSources
        ):
            raise TypeError("owner privacy read composition is incomplete")
        self._household_id = household_id
        self._factory = async_uow_factory
        self._clock = clock
        self._authority = authority
        self._sources = sources
        self._boundary = sources.boundary
        self._require_sources()

    def _require_sources(self) -> None:
        if (
            type(self._authority) is not ProductionOwnerPasskeyAuthService
            or type(self._sources) is not OwnerPrivacyReadSources
        ):
            raise TypeError("owner privacy read composition is incomplete")
        self._authority.require_uow_factory(self._factory)
        self._sources.require_binding(
            factory=self._factory, clock=self._clock, boundary=self._boundary
        )

    def _context(self, context: OwnerRequestContext) -> None:
        if (
            type(context) is not OwnerRequestContext
            or type(context.principal) is not AdminSessionPrincipal
        ):
            raise TypeError("owner privacy read requires exact context")
        principal = context.principal
        if set(principal.__dict__) != set(AdminSessionPrincipal.model_fields):
            raise TypeError("owner privacy read requires exact principal fields")
        AdminSessionPrincipal.model_validate(dict(principal.__dict__), strict=True)
        context.__post_init__()
        if any(
            type(value) is not UUID or value.int == 0
            for value in (
                principal.household_id,
                principal.subject_id,
                principal.admin_session_id,
            )
        ) or any(
            type(value) is not int or value < 1
            for value in (
                principal.owner_generation,
                principal.profile_version,
                principal.session_version,
            )
        ):
            raise TypeError("owner privacy read requires exact principal values")
        for stamp in (
            principal.authenticated_at,
            principal.idle_expires_at,
            principal.absolute_expires_at,
        ):
            _utc(stamp)
        if principal.household_id != self._household_id or principal.access_mode != "loopback":
            raise PermissionError(_UNAVAILABLE)

    def _tick(self, context: OwnerRequestContext, previous: datetime | None) -> datetime:
        now = _utc(self._clock.now())
        principal = context.principal
        if (previous is not None and now < previous) or not (
            principal.authenticated_at
            <= now
            < min(principal.idle_expires_at, principal.absolute_expires_at)
        ):
            raise PermissionError(_UNAVAILABLE)
        return now

    async def _authorize(self, context: OwnerRequestContext, previous: datetime) -> datetime:
        self._context(context)
        self._require_sources()
        async with self._factory() as uow:
            now = self._tick(context, previous)
            current = await self._authority.require_sole_current_owner_in_uow(uow, context, now)
            if type(current) is not OwnerRequestContext or current != context:
                raise PermissionError(_UNAVAILABLE)
            await uow.rollback()
        self._context(context)
        now = self._tick(context, now)
        self._require_sources()
        return now

    async def privacy(self, context: OwnerRequestContext) -> OwnerPrivacyReadResult:
        self._context(context)
        previous = await self._authorize(context, self._tick(context, None))
        snapshot = self._sources.snapshot()

        def validate_observation() -> datetime:
            self._context(context)
            self._require_sources()
            now = self._tick(context, previous)
            self._sources.revalidate(snapshot)
            if snapshot.observed_at is None or _utc(snapshot.observed_at) > now:
                raise PermissionError(_UNAVAILABLE)
            return self._tick(context, now)

        previous = validate_observation()
        state = "prepared"
        claim = Lock()

        async def revalidate() -> None:
            nonlocal state, previous
            with claim:
                if state != "prepared":
                    state = "poisoned"
                    raise PermissionError(_UNAVAILABLE)
                state = "validating"
            try:
                previous = await self._authorize(context, previous)
                previous = validate_observation()
                with claim:
                    if state != "validating":
                        raise PermissionError(_UNAVAILABLE)
                    state = "authorized"
            except BaseException:
                with claim:
                    state = "poisoned"
                raise

        def finalize() -> PrivacyView:
            nonlocal state, previous
            with claim:
                authorized = state == "authorized"
                state = "consumed"
            if not authorized:
                raise PermissionError(_UNAVAILABLE)
            from tuntun_core.api.owner_reads import _reconstruct_exact_privacy

            previous = validate_observation()
            result = _reconstruct_exact_privacy(project_owner_privacy(snapshot))
            previous = validate_observation()
            return result

        return OwnerPrivacyReadResult(revalidate=revalidate, finalize=finalize)
