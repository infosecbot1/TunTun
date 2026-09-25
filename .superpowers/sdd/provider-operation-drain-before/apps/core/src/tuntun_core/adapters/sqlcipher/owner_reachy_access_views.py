"""Rollback-only owner reads of existing process-local Reachy/access facts."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_contracts.ports import ClockPort
from tuntun_core.adapters.reachy.current_session import (
    CurrentReachySessionSnapshot,
)
from tuntun_core.api.operational_dtos import REACHY_GESTURE_TEST_REGISTRY, ReachyState
from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.bootstrap.owner_reachy_access_sources import OwnerReachyAccessReadSources
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityObservation
from tuntun_privacy_atomic import decode_word

from .async_unit_of_work import AsyncUnitOfWorkFactory
from .owner_provider_budget_views import OwnerMetadataAuthority

_UNAVAILABLE = "owner_reachy_access_unavailable"
_SESSION_ABSENT = "reachy_authenticated_session_unavailable"


def _utc(value: datetime) -> datetime:
    if type(value) is not datetime or value.utcoffset() != timedelta(0):
        raise PermissionError(_UNAVAILABLE)
    return value.astimezone(UTC)


class OwnerReachyAccessReader:
    def __init__(
        self,
        *,
        household_id: UUID,
        async_uow_factory: AsyncUnitOfWorkFactory,
        clock: ClockPort,
        authority: OwnerMetadataAuthority,
        sources: OwnerReachyAccessReadSources,
    ) -> None:
        if (
            type(household_id) is not UUID
            or household_id.int == 0
            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
            or not callable(getattr(clock, "now", None))
            or not callable(getattr(authority, "require_current_in_uow", None))
            or type(sources) is not OwnerReachyAccessReadSources
        ):
            raise TypeError("owner Reachy/access composition is incomplete")
        sources.__post_init__()
        self._household_id = household_id
        self._factory = async_uow_factory
        self._clock = clock
        self._authority = authority
        self._sources = sources

    def _context(self, context: OwnerRequestContext) -> None:
        if (
            type(context) is not OwnerRequestContext
            or type(context.principal) is not AdminSessionPrincipal
        ):
            raise TypeError("owner Reachy/access requires exact owner context")
        principal = context.principal
        AdminSessionPrincipal.model_validate(principal.model_dump(mode="python"), strict=True)
        OwnerRequestContext(
            principal=principal, lan_origin_generation=context.lan_origin_generation
        )
        for value in (principal.admin_session_id, principal.household_id, principal.subject_id):
            if type(value) is not UUID or value.int == 0:
                raise TypeError("owner Reachy/access requires exact principal UUIDs")
        for version in (
            principal.owner_generation,
            principal.profile_version,
            principal.session_version,
        ):
            if type(version) is not int or version < 1:
                raise TypeError("owner Reachy/access requires exact principal versions")
        for timestamp in (
            principal.authenticated_at,
            principal.idle_expires_at,
            principal.absolute_expires_at,
        ):
            _utc(timestamp)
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
        now = self._tick(context, previous)
        async with self._factory() as uow:
            current = await self._authority.require_current_in_uow(uow, context, now)
            if type(current) is not OwnerRequestContext or current != context:
                raise PermissionError(_UNAVAILABLE)
            await uow.rollback()
        return self._tick(context, now)

    def _bracket(self) -> tuple[bool | None, PrivacyAuthorityObservation | None]:
        supervisor = self._sources.supervisor
        readiness: bool | None = None
        if supervisor is not None:
            try:
                readiness = supervisor.ready
            except Exception:
                readiness = None
            else:
                if type(readiness) is not bool:
                    raise RuntimeError(_UNAVAILABLE)
        privacy = self._sources.privacy_authority
        observation: PrivacyAuthorityObservation | None = None
        if privacy is not None:
            try:
                observation = privacy.state_snapshot()
            except Exception:
                observation = None
            else:
                if (
                    type(observation) is not PrivacyAuthorityObservation
                    or type(observation.process_epoch) is not UUID
                    or type(observation.closed) is not bool
                    or type(observation.generation) is not int
                    or observation.generation < 1
                    or type(observation.raw_word) is not int
                ):
                    raise RuntimeError(_UNAVAILABLE)
                try:
                    closed, _, generation = decode_word(observation.raw_word)
                except ValueError:
                    raise RuntimeError(_UNAVAILABLE) from None
                if closed != observation.closed or generation != observation.generation:
                    raise RuntimeError(_UNAVAILABLE)
        return readiness, observation

    async def _snapshot(self) -> tuple[bool | None, CurrentReachySessionSnapshot | None]:
        channel = self._sources.current_session
        if channel is None:
            return None, None
        try:
            token = await channel.snapshot()
        except Exception as error:
            if type(error) is RuntimeError and error.args == (_SESSION_ABSENT,):
                return False, None
            return None, None
        if type(token) is not CurrentReachySessionSnapshot:
            raise RuntimeError(_UNAVAILABLE)
        return True, token

    async def reachy(self, context: OwnerRequestContext) -> OwnerReachyStatusView:
        self._context(context)
        previous = self._tick(context, None)
        for _ in range(2):
            previous = await self._authorize(context, previous)
            self._sources.__post_init__()
            before = self._bracket()
            available, token = await self._snapshot()
            previous = self._tick(context, previous)
            previous = await self._authorize(context, previous)
            changed = False
            channel = self._sources.current_session
            if channel is not None and token is not None:
                try:
                    validated = await channel.revalidate(token)
                except Exception as error:
                    if type(error) is RuntimeError and error.args == (_SESSION_ABSENT,):
                        changed = True
                    else:
                        available = None
                else:
                    if validated is not token:
                        raise RuntimeError(_UNAVAILABLE)
            elif available is False:
                # There is no absence token: only a fresh snapshot proves absence.
                final_available, _ = await self._snapshot()
                changed = final_available is not False
            previous = self._tick(context, previous)
            after = self._bracket()
            observed_at = self._tick(context, previous)
            previous = observed_at
            if changed or before != after:
                continue
            readiness, privacy = after
            configured = self._sources.supervisor is not None
            closed = None if privacy is None else privacy.closed
            state: ReachyState
            if not configured:
                state = "not_configured"
            elif readiness is False:
                state = "degraded"
            elif readiness is not True or available is not True or closed is None:
                state = "unavailable"
            else:
                state = "privacy_blocked" if closed else "ready"
            return OwnerReachyStatusView(
                state=state,
                transport_configured=configured,
                transport_ready=readiness,
                authenticated_session_available=available,
                privacy_closed=closed,
                gesture_tests=REACHY_GESTURE_TEST_REGISTRY,
                observed_at=observed_at,
            )
        raise RuntimeError(_UNAVAILABLE)

    async def access(self, context: OwnerRequestContext) -> OwnerAccessStatusView:
        self._context(context)
        previous = self._tick(context, None)
        previous = await self._authorize(context, previous)
        self._sources.__post_init__()
        mode = self._sources.boundary.access_mode
        previous = await self._authorize(context, previous)
        if mode != "loopback":
            raise RuntimeError(_UNAVAILABLE)
        return OwnerAccessStatusView(
            access_mode=mode,
            lan_https=None,
            observed_at=self._tick(context, previous),
        )


__all__ = ["OwnerReachyAccessReader"]
