"""Owner-authorized projection of retained, noncapturing ASR observations."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from threading import Lock
from uuid import UUID

from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_contracts.ports import ClockPort
from tuntun_core.api.operational_dtos import OFFLINE_PROMPT_TEST_REGISTRY
from tuntun_core.api.operational_read_dtos import OwnerOfflineStatusView
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.owner_offline_read import OwnerOfflineReadResult
from tuntun_core.bootstrap.owner_offline_sources import OwnerOfflineReadSources
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityObservation
from tuntun_privacy_atomic import decode_word

from .async_unit_of_work import AsyncUnitOfWorkFactory
from .owner_provider_budget_views import OwnerMetadataAuthority

_UNAVAILABLE = "owner_offline_read_unavailable"


def _utc(value: datetime) -> datetime:
    if type(value) is not datetime or value.utcoffset() != timedelta(0):
        raise PermissionError(_UNAVAILABLE)
    return value.astimezone(UTC)


class OwnerOfflineReader:
    def __init__(
        self,
        *,
        household_id: UUID,
        async_uow_factory: AsyncUnitOfWorkFactory,
        clock: ClockPort,
        authority: OwnerMetadataAuthority,
        sources: OwnerOfflineReadSources,
    ) -> None:
        if (
            type(household_id) is not UUID
            or household_id.int == 0
            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
            or not callable(getattr(clock, "now", None))
            or not callable(getattr(authority, "require_current_in_uow", None))
            or type(sources) is not OwnerOfflineReadSources
        ):
            raise TypeError("owner offline read composition is incomplete")
        sources.__post_init__()
        self._household_id = household_id
        self._factory = async_uow_factory
        self._clock = clock
        self._authority = authority
        self._sources = sources
        self._boundary = sources.boundary
        self._lifecycle = sources.lifecycle
        self._privacy = sources.privacy_authority

    def _context(self, context: OwnerRequestContext) -> None:
        if (
            type(context) is not OwnerRequestContext
            or type(context.principal) is not AdminSessionPrincipal
        ):
            raise TypeError("owner offline read requires exact context")
        principal = context.principal
        if set(principal.__dict__) != set(AdminSessionPrincipal.model_fields):
            raise TypeError("owner offline read requires exact principal fields")
        AdminSessionPrincipal.model_validate(dict(principal.__dict__), strict=True)
        OwnerRequestContext(
            principal=principal, lan_origin_generation=context.lan_origin_generation
        )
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
            raise TypeError("owner offline read requires exact principal values")
        for value in (
            principal.authenticated_at,
            principal.idle_expires_at,
            principal.absolute_expires_at,
        ):
            _utc(value)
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
        async with self._factory() as uow:
            # Sample after acquiring serialized SQL ownership, not before its await.
            now = self._tick(context, previous)
            current = await self._authority.require_current_in_uow(uow, context, now)
            if type(current) is not OwnerRequestContext or current != context:
                raise PermissionError(_UNAVAILABLE)
            await uow.rollback()
        return self._tick(context, now)

    def _require_sources(self) -> None:
        self._sources.__post_init__()
        if (
            self._sources.boundary is not self._boundary
            or self._sources.lifecycle is not self._lifecycle
            or self._sources.privacy_authority is not self._privacy
        ):
            raise PermissionError(_UNAVAILABLE)

    def _privacy_observation(self) -> PrivacyAuthorityObservation | None:
        if self._privacy is None:
            return None
        try:
            observation = self._privacy.state_snapshot()
        except Exception:
            return None
        if (
            type(observation) is not PrivacyAuthorityObservation
            or type(observation.process_epoch) is not UUID
            or observation.process_epoch.int == 0
            or type(observation.closed) is not bool
            or type(observation.generation) is not int
            or observation.generation < 1
            or type(observation.raw_word) is not int
        ):
            raise PermissionError(_UNAVAILABLE)
        try:
            closed, _, generation = decode_word(observation.raw_word)
        except ValueError:
            raise PermissionError(_UNAVAILABLE) from None
        if closed != observation.closed or generation != observation.generation:
            raise PermissionError(_UNAVAILABLE)
        return observation

    async def offline(self, context: OwnerRequestContext) -> OwnerOfflineReadResult:
        self._context(context)
        previous = await self._authorize(context, self._tick(context, None))
        self._require_sources()
        token = self._lifecycle.snapshot()
        privacy = self._privacy_observation()
        previous = await self._authorize(context, previous)

        def validate_observation() -> datetime:
            self._context(context)
            self._require_sources()
            now = self._tick(context, previous)
            self._lifecycle.revalidate(token)
            if self._privacy_observation() != privacy:
                raise PermissionError(_UNAVAILABLE)
            return self._tick(context, now)

        previous = validate_observation()
        consumed = False
        claim = Lock()

        def finalize() -> OwnerOfflineStatusView:
            nonlocal consumed
            with claim:
                if consumed:
                    raise PermissionError(_UNAVAILABLE)
                consumed = True
            observed_at = validate_observation()
            closed = None if privacy is None else privacy.closed
            available = token.state == "ready" and closed is not None
            return OwnerOfflineStatusView(
                state=("privacy_blocked" if closed else "ready") if available else "unavailable",
                initialization_state=token.state,
                offline_asr_available=available,
                privacy_closed=closed,
                asr_observed_at=token.asr_observed_at,
                observed_at=observed_at,
                prompt_catalog_version="guest-1",
                prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
            )

        return OwnerOfflineReadResult(finalize=finalize)


__all__ = ["OwnerOfflineReader"]
