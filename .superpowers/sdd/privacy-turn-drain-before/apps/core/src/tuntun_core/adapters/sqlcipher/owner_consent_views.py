"""Rollback-only current-owner consent status projections."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_contracts.ports import ClockPort
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.profile_consent_dtos import ConsentListState, ConsentListView, ConsentView
from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, Profile, ProfileClass
from tuntun_core.services.identity.consent import (
    ConsentDenied,
    ConsentLatestAssessment,
    ConsentService,
    applicable_consent_purposes,
)
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork

from .async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
from .owner_metadata_views import OwnerMetadataAuthority

_UNAVAILABLE = "owner_consent_read_unavailable"
_MAX_INTEGER = 2**53 - 1

_PURPOSE_LABELS: dict[ConsentPurpose, str] = {
    ConsentPurpose.FACE: "Face recognition",
    ConsentPurpose.VOICE: "Voice recognition",
    ConsentPurpose.PERSONALIZATION: "Personalization",
    ConsentPurpose.CLOUD_STT: "Cloud speech recognition",
    ConsentPurpose.CLOUD_REASONING: "Cloud reasoning",
    ConsentPurpose.CLOUD_TTS: "Cloud speech output",
    ConsentPurpose.WEB_SEARCH: "Web search",
    ConsentPurpose.CHILD_DURABLE_MEMORY: "Child durable memory",
    ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL: "Private-beta child trial",
}
_STATE_SENTENCES: dict[ConsentListState, str] = {
    "granted": "Consent is current",
    "revoked": "Consent was revoked",
    "expired": "Consent has expired",
    "missing": "No consent decision is recorded",
    "not_yet_valid": "Consent is not yet valid",
    "authority_changed": "Guardian authority has changed",
}


def _utc(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError("owner consent read requires exact UTC time")
    return value.astimezone(UTC)


def _earliest(values: tuple[datetime | None, ...]) -> datetime | None:
    present = tuple(value for value in values if value is not None)
    return min(present) if present else None


class SqlOwnerConsentReader:
    def __init__(
        self,
        *,
        household_id: UUID,
        async_uow_factory: AsyncUnitOfWorkFactory,
        clock: ClockPort,
        authority: OwnerMetadataAuthority,
        consents: ConsentService,
    ) -> None:
        if (
            type(household_id) is not UUID
            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
            or not isinstance(clock, ClockPort)
            or not callable(getattr(authority, "require_current_in_uow", None))
            or type(consents) is not ConsentService
        ):
            raise TypeError("owner consent composition is incomplete")
        self._household_id = household_id
        self._factory = async_uow_factory
        self._clock = clock
        self._authority = authority
        self._consents = consents

    def _now(self) -> datetime:
        return _utc(self._clock.now())

    def _context(self, context: OwnerRequestContext) -> None:
        if (
            type(context) is not OwnerRequestContext
            or type(context.principal) is not AdminSessionPrincipal
        ):
            raise TypeError("owner consent read requires exact owner context")
        principal = context.principal
        validated = AdminSessionPrincipal.model_validate(
            principal.model_dump(mode="python", warnings=False),
            strict=True,
        )
        if (
            set(principal.__dict__) != set(AdminSessionPrincipal.model_fields)
            or type(validated) is not AdminSessionPrincipal
            or validated != principal
        ):
            raise ValueError("owner consent principal representation changed")
        OwnerRequestContext(
            principal=principal,
            lan_origin_generation=context.lan_origin_generation,
        )
        for value in (
            principal.admin_session_id,
            principal.household_id,
            principal.subject_id,
        ):
            if type(value) is not UUID:
                raise TypeError("owner consent principal UUID must be exact")
        for generation in (
            principal.owner_generation,
            principal.profile_version,
            principal.session_version,
        ):
            if type(generation) is not int or not 1 <= generation <= _MAX_INTEGER:
                raise ValueError("owner consent principal version must be exact and bounded")
        for timestamp in (
            principal.authenticated_at,
            principal.idle_expires_at,
            principal.absolute_expires_at,
        ):
            _utc(timestamp)
        if principal.household_id != self._household_id:
            raise PermissionError(_UNAVAILABLE)

    def _window(self, context: OwnerRequestContext, now: datetime) -> None:
        self._context(context)
        principal = context.principal
        if not (
            principal.authenticated_at
            <= now
            < min(principal.idle_expires_at, principal.absolute_expires_at)
        ):
            raise PermissionError(_UNAVAILABLE)

    async def _authorize(
        self,
        uow: AsyncUnitOfWork,
        context: OwnerRequestContext,
        now: datetime,
    ) -> None:
        self._window(context, now)
        current = await self._authority.require_current_in_uow(uow, context, now)
        self._context(current)
        if current != context:
            raise PermissionError(_UNAVAILABLE)

    def _profile(self, profile: Profile, profile_id: UUID) -> ProfileClass:
        if type(profile) is not Profile or profile.id != profile_id:
            raise PermissionError(_UNAVAILABLE)
        if profile.household_id != self._household_id:
            raise PermissionError(_UNAVAILABLE)
        if type(profile.profile_class) is not ProfileClass:
            raise TypeError("owner consent profile class must be exact")
        if not profile.active or profile.revoked_at is not None:
            raise PermissionError(_UNAVAILABLE)
        return profile.profile_class

    def _view(
        self,
        purpose: ConsentPurpose,
        assessment: ConsentLatestAssessment,
        observed_at: datetime,
    ) -> ConsentView:
        if type(assessment) is not ConsentLatestAssessment:
            raise TypeError("owner consent assessment must be exact")
        assessment.__post_init__()
        if assessment.observed_at != observed_at:
            raise PermissionError(_UNAVAILABLE)
        state: ConsentListState = assessment.state
        receipt = assessment.latest_receipt
        if receipt is not None and (
            type(receipt) is not ConsentReceipt
            or receipt.household_id != self._household_id
            or receipt.purpose is not purpose
        ):
            raise PermissionError(_UNAVAILABLE)
        granted_at = None
        expires_at = None
        updated_at = None
        if receipt is not None:
            updated_at = receipt.created_at
            if receipt.granted:
                granted_at = receipt.created_at
                expires_at = receipt.expires_at
        return ConsentView(
            purpose=purpose,
            state=state,
            display_text=f"{_PURPOSE_LABELS[purpose]}: {_STATE_SENTENCES[state]}.",
            granted_at=granted_at,
            expires_at=expires_at,
            updated_at=updated_at,
        )

    async def consents(
        self,
        context: OwnerRequestContext,
        profile_id: UUID,
    ) -> ConsentListView:
        self._context(context)
        if type(profile_id) is not UUID:
            raise TypeError("profile ID must be exact UUID")
        try:
            async with self._factory() as uow:
                identity_uow = cast(IdentityUnitOfWork, uow)
                authorization_time = self._now()
                await self._authorize(uow, context, authorization_time)
                profile = await identity_uow.profiles.get_scoped(
                    self._household_id,
                    profile_id,
                )
                profile_class = self._profile(profile, profile_id)
                observed_at = self._now()
                if observed_at < authorization_time:
                    raise PermissionError(_UNAVAILABLE)
                purposes = applicable_consent_purposes(profile_class)
                collected: list[ConsentLatestAssessment] = []
                for purpose in purposes:
                    collected.append(
                        await self._consents.assess_latest_in_uow(
                            identity_uow,
                            profile_id,
                            purpose,
                            observed_at,
                        )
                    )
                assessments = tuple(collected)
                rows = tuple(
                    self._view(purpose, assessment, observed_at)
                    for purpose, assessment in zip(
                        purposes,
                        assessments,
                        strict=True,
                    )
                )
                result = ConsentListView(profile_id=profile_id, consents=rows)
                terminal_authority_time = self._now()
                await self._authorize(uow, context, terminal_authority_time)
                publication_time = self._now()
                self._window(context, publication_time)
                if (
                    terminal_authority_time < observed_at
                    or publication_time < terminal_authority_time
                ):
                    raise PermissionError(_UNAVAILABLE)
                boundary = _earliest(tuple(assessment.next_change_at for assessment in assessments))
                if boundary is not None and boundary <= publication_time:
                    raise PermissionError(_UNAVAILABLE)
                await uow.rollback()
            return result
        except PermissionError:
            raise
        except (
            ConsentDenied,
            KeyError,
            OverflowError,
            SQLAlchemyError,
            TypeError,
            ValueError,
        ) as error:
            raise PermissionError(_UNAVAILABLE) from error


__all__ = ("SqlOwnerConsentReader",)
