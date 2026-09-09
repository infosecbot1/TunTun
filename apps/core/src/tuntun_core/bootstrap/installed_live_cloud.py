"""Database-owned context discovery for the installed live-cloud runner."""

from __future__ import annotations

import asyncio
import inspect
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol, cast
from uuid import UUID, uuid4

from tuntun_core.bootstrap.managed_live_cloud import LiveCloudAdmission
from tuntun_core.domain.profile import GuestConsentPurpose
from tuntun_core.services.identity.guest_cloud_consent import (
    GuestCloudChallengeResponderPort,
    GuestCloudConsentBootstrapResult,
    GuestCloudDisclosurePresenterPort,
)

_UNAVAILABLE = "installed_live_cloud_context_unavailable"
_ADMISSION_UNAVAILABLE = "installed_guest_cloud_admission_unavailable"
_MAX_GENERATION = 9_000_000_000_000_000
_DISCLOSURE_VERSION = "phase1-disclosure-v1"
_DISCLOSURE_PURPOSES: tuple[GuestConsentPurpose, ...] = (
    "cloud_stt",
    "cloud_reasoning",
    "cloud_tts",
)
_ADMISSION_TIMEOUT_SECONDS = 120.0


class _InstalledContextResolver(Protocol):
    async def resolve(self) -> InstalledGuestLiveContext: ...


class _InstalledGuestSessions(Protocol):
    async def open(
        self,
        household_id: UUID,
        turn_id: UUID,
        *,
        context_session_id: UUID,
    ) -> object: ...

    async def finish(self, turn_id: UUID) -> object: ...

    async def cancel(self, turn_id: UUID, reason: str) -> object: ...

    async def close_context(self) -> bool: ...


class _GuestDisclosureCollector(Protocol):
    async def collect(
        self,
        *,
        household_id: UUID,
        device_id: UUID,
        context_session_id: UUID,
        disclosure_version: str,
    ) -> object: ...


class _ReachyGuestDisclosurePresentationCollector(Protocol):
    async def collect_presentation(
        self,
        *,
        household_id: UUID,
        device_id: UUID,
        context_session_id: UUID,
        purpose: GuestConsentPurpose,
        disclosure_version: str,
    ) -> object: ...


class _ReachyGuestConsentResponseCollector(Protocol):
    async def collect_response(
        self,
        *,
        household_id: UUID,
        device_id: UUID,
        context_session_id: UUID,
        challenge: object,
        disclosure_version: str,
    ) -> object: ...


class _GuestCloudConsents(Protocol):
    async def accept_session_cloud(
        self,
        household_id: UUID,
        session_id: UUID,
        *,
        disclosure_version: str,
        presenter: GuestCloudDisclosurePresenterPort,
        responder: GuestCloudChallengeResponderPort,
        now: datetime,
    ) -> object: ...


class _AdmissionClock(Protocol):
    def now(self) -> datetime: ...


@dataclass(frozen=True, repr=False, slots=True)
class InstalledGuestLiveContext:
    """Opaque database-derived scope for one installed guest voice session."""

    household_id: UUID
    device_id: UUID
    context_session_id: UUID
    owner_generation: int

    def __post_init__(self) -> None:
        for value in (self.household_id, self.device_id, self.context_session_id):
            if type(value) is not UUID or value.int == 0:
                raise ValueError(_UNAVAILABLE)
        if (
            type(self.owner_generation) is not int
            or not 1 <= self.owner_generation <= _MAX_GENERATION
        ):
            raise ValueError(_UNAVAILABLE)

    def __repr__(self) -> str:
        return "InstalledGuestLiveContext()"


class InstalledGuestLiveContextResolver:
    """Resolve the sole current household and Reachy without caller-authored scope."""

    def __init__(
        self,
        uow_factory: object,
        *,
        context_id_factory: object = uuid4,
    ) -> None:
        if not callable(uow_factory) or _is_async_callable(uow_factory):
            raise TypeError("installed live cloud UOW factory required")
        if not callable(context_id_factory) or _is_async_callable(context_id_factory):
            raise TypeError("installed live cloud context ID factory required")
        self._uow_factory = cast(
            Callable[[], AbstractAsyncContextManager[Any]],
            uow_factory,
        )
        self._context_id_factory = cast(Callable[[], object], context_id_factory)

    async def resolve(self) -> InstalledGuestLiveContext:
        try:
            async with self._uow_factory() as uow:
                context: InstalledGuestLiveContext | None = None
                primary: BaseException | None = None
                try:
                    household_id, device_id, owner_generation = await uow.run_sync(
                        _load_installed_scope
                    )
                    context_id = self._context_id_factory()
                    if type(context_id) is not UUID or context_id.int == 0:
                        raise ValueError(_UNAVAILABLE)
                    context = InstalledGuestLiveContext(
                        household_id=household_id,
                        device_id=device_id,
                        context_session_id=context_id,
                        owner_generation=owner_generation,
                    )
                except BaseException as error:
                    primary = error
                try:
                    await uow.rollback()
                except BaseException as cleanup_error:
                    if primary is None or isinstance(cleanup_error, asyncio.CancelledError):
                        primary = cleanup_error
                    else:
                        primary.add_note("additional installed context rollback failure")
                if primary is not None:
                    raise primary
                if context is None:
                    raise RuntimeError(_UNAVAILABLE)
                return context
        except asyncio.CancelledError:
            raise
        except Exception:
            raise PermissionError(_UNAVAILABLE) from None


@dataclass(frozen=True, repr=False, slots=True)
class GuestCloudDisclosureCeremony:
    """One bound presenter/responder pair for a purpose-ordered ceremony."""

    presenter: GuestCloudDisclosurePresenterPort
    responder: GuestCloudChallengeResponderPort

    def __post_init__(self) -> None:
        if not _has_async_method(self.presenter, "present_disclosure") or not _has_async_method(
            self.responder, "respond_to_challenge"
        ):
            raise TypeError(_ADMISSION_UNAVAILABLE)

    def __repr__(self) -> str:
        return "GuestCloudDisclosureCeremony()"


class _ReachyGuestCeremonyState:
    def __init__(
        self,
        *,
        household_id: UUID,
        device_id: UUID,
        context_session_id: UUID,
        disclosure_version: str,
    ) -> None:
        self.household_id = household_id
        self.device_id = device_id
        self.context_session_id = context_session_id
        self.disclosure_version = disclosure_version
        self.next_purpose_index = 0
        self.pending_presentation_id: UUID | None = None
        self.seen_presentation_ids: set[UUID] = set()
        self.terminal = False
        self.lock = asyncio.Lock()


class _BoundReachyGuestDisclosurePresenter:
    def __init__(
        self,
        *,
        presentation_collector: _ReachyGuestDisclosurePresentationCollector,
        state: _ReachyGuestCeremonyState,
    ) -> None:
        self._presentation_collector = presentation_collector
        self._state = state

    async def present_disclosure(
        self,
        *,
        household_id: UUID,
        session_id: UUID,
        purpose: GuestConsentPurpose,
        disclosure_version: str,
    ) -> UUID:
        try:
            async with self._state.lock:
                try:
                    if (
                        self._state.terminal
                        or self._state.pending_presentation_id is not None
                        or household_id != self._state.household_id
                        or session_id != self._state.context_session_id
                        or disclosure_version != self._state.disclosure_version
                        or self._state.next_purpose_index >= len(_DISCLOSURE_PURPOSES)
                        or purpose != _DISCLOSURE_PURPOSES[self._state.next_purpose_index]
                    ):
                        raise PermissionError(_ADMISSION_UNAVAILABLE)
                    collected = await self._presentation_collector.collect_presentation(
                        household_id=self._state.household_id,
                        device_id=self._state.device_id,
                        context_session_id=self._state.context_session_id,
                        purpose=purpose,
                        disclosure_version=self._state.disclosure_version,
                    )
                    if (
                        type(collected) is not tuple
                        or len(collected) != 2
                        or collected[0] != purpose
                        or type(collected[1]) is not UUID
                        or collected[1].int == 0
                        or collected[1] in self._state.seen_presentation_ids
                    ):
                        raise PermissionError(_ADMISSION_UNAVAILABLE)
                    self._state.seen_presentation_ids.add(collected[1])
                    self._state.pending_presentation_id = collected[1]
                    return collected[1]
                except BaseException:
                    self._state.terminal = True
                    raise
        except asyncio.CancelledError:
            raise
        except Exception:
            raise PermissionError(_ADMISSION_UNAVAILABLE) from None


class _BoundReachyGuestChallengeResponder:
    def __init__(
        self,
        *,
        response_collector: _ReachyGuestConsentResponseCollector,
        state: _ReachyGuestCeremonyState,
    ) -> None:
        self._response_collector = response_collector
        self._state = state

    async def respond_to_challenge(self, challenge: object) -> str:
        try:
            async with self._state.lock:
                try:
                    pending_id = self._state.pending_presentation_id
                    challenge_id = getattr(challenge, "id", None)
                    if (
                        self._state.terminal
                        or pending_id is None
                        or self._state.next_purpose_index >= len(_DISCLOSURE_PURPOSES)
                        or getattr(challenge, "household_id", None) != self._state.household_id
                        or getattr(challenge, "session_id", None) != self._state.context_session_id
                        or getattr(challenge, "purpose", None)
                        != _DISCLOSURE_PURPOSES[self._state.next_purpose_index]
                        or getattr(challenge, "disclosure_version", None)
                        != self._state.disclosure_version
                        or getattr(challenge, "presentation_receipt_id", None) != pending_id
                        or getattr(challenge, "state", None) != "open"
                        or getattr(challenge, "consumed_at", object()) is not None
                        or type(challenge_id) is not UUID
                        or challenge_id.int == 0
                    ):
                        raise PermissionError(_ADMISSION_UNAVAILABLE)
                    response = await self._response_collector.collect_response(
                        household_id=self._state.household_id,
                        device_id=self._state.device_id,
                        context_session_id=self._state.context_session_id,
                        challenge=challenge,
                        disclosure_version=self._state.disclosure_version,
                    )
                    if type(response) is not str or response not in {"yes", "no"}:
                        raise PermissionError(_ADMISSION_UNAVAILABLE)
                    self._state.pending_presentation_id = None
                    self._state.next_purpose_index += 1
                    if response == "no" or self._state.next_purpose_index == len(
                        _DISCLOSURE_PURPOSES
                    ):
                        self._state.terminal = True
                    return response
                except BaseException:
                    self._state.terminal = True
                    raise
        except asyncio.CancelledError:
            raise
        except Exception:
            raise PermissionError(_ADMISSION_UNAVAILABLE) from None


class ReachyGuestDisclosureCeremonyAdapter:
    """Join authenticated Reachy presentation proof to one challenge responder."""

    def __init__(
        self,
        *,
        presentation_collector: object,
        response_collector: object,
    ) -> None:
        if not _has_async_method(
            presentation_collector, "collect_presentation"
        ) or not _has_async_method(response_collector, "collect_response"):
            raise TypeError("installed Reachy disclosure ceremony dependency required")
        self._presentation_collector = cast(
            _ReachyGuestDisclosurePresentationCollector,
            presentation_collector,
        )
        self._response_collector = cast(
            _ReachyGuestConsentResponseCollector,
            response_collector,
        )

    async def collect(
        self,
        *,
        household_id: UUID,
        device_id: UUID,
        context_session_id: UUID,
        disclosure_version: str,
    ) -> GuestCloudDisclosureCeremony:
        try:
            checked_household_id = _require_generated_uuid(household_id)
            checked_device_id = _require_generated_uuid(device_id)
            checked_context_session_id = _require_generated_uuid(context_session_id)
            if type(disclosure_version) is not str or disclosure_version != _DISCLOSURE_VERSION:
                raise ValueError(_ADMISSION_UNAVAILABLE)
            state = _ReachyGuestCeremonyState(
                household_id=checked_household_id,
                device_id=checked_device_id,
                context_session_id=checked_context_session_id,
                disclosure_version=disclosure_version,
            )
            return GuestCloudDisclosureCeremony(
                presenter=_BoundReachyGuestDisclosurePresenter(
                    presentation_collector=self._presentation_collector,
                    state=state,
                ),
                responder=_BoundReachyGuestChallengeResponder(
                    response_collector=self._response_collector,
                    state=state,
                ),
            )
        except asyncio.CancelledError:
            raise
        except Exception:
            raise PermissionError(_ADMISSION_UNAVAILABLE) from None

    def __repr__(self) -> str:
        return "ReachyGuestDisclosureCeremonyAdapter()"


@dataclass(frozen=True, repr=False, slots=True)
class InstalledGuestLiveAdmissionEvidence:
    """Opaque proof that the installed guest context passed provider-free gates."""

    household_id: UUID
    device_id: UUID
    context_session_id: UUID
    owner_generation: int
    disclosure_version: str
    consent_receipt_ids: tuple[UUID, UUID, UUID]

    def __post_init__(self) -> None:
        for value in (self.household_id, self.device_id, self.context_session_id):
            if type(value) is not UUID or value.int == 0:
                raise ValueError(_ADMISSION_UNAVAILABLE)
        if (
            type(self.owner_generation) is not int
            or not 1 <= self.owner_generation <= _MAX_GENERATION
            or self.disclosure_version != _DISCLOSURE_VERSION
            or type(self.consent_receipt_ids) is not tuple
            or len(self.consent_receipt_ids) != len(_DISCLOSURE_PURPOSES)
        ):
            raise ValueError(_ADMISSION_UNAVAILABLE)
        seen: set[UUID] = set()
        for receipt_id in self.consent_receipt_ids:
            if type(receipt_id) is not UUID or receipt_id.int == 0 or receipt_id in seen:
                raise ValueError(_ADMISSION_UNAVAILABLE)
            seen.add(receipt_id)

    def __repr__(self) -> str:
        return "InstalledGuestLiveAdmissionEvidence()"


class InstalledGuestLiveAdmissionService:
    """Open the installed guest context and prove disclosure consent before AI use."""

    def __init__(
        self,
        *,
        context_resolver: object,
        session_factory: object,
        disclosure_collector: object,
        guest_cloud_consents: object,
        clock: object,
        ceremony_turn_id_factory: object = uuid4,
    ) -> None:
        if (
            not _has_async_method(context_resolver, "resolve")
            or not callable(session_factory)
            or _is_async_callable(session_factory)
            or not _has_async_method(disclosure_collector, "collect")
            or not _has_async_method(guest_cloud_consents, "accept_session_cloud")
            or not _has_sync_method(clock, "now")
            or not callable(ceremony_turn_id_factory)
            or _is_async_callable(ceremony_turn_id_factory)
        ):
            raise TypeError("installed guest cloud admission dependency required")
        self._context_resolver = cast(_InstalledContextResolver, context_resolver)
        self._session_factory = cast(
            Callable[[InstalledGuestLiveContext], object],
            session_factory,
        )
        self._disclosure_collector = cast(
            _GuestDisclosureCollector,
            disclosure_collector,
        )
        self._guest_cloud_consents = cast(_GuestCloudConsents, guest_cloud_consents)
        self._clock = cast(_AdmissionClock, clock)
        self._ceremony_turn_id_factory = cast(Callable[[], object], ceremony_turn_id_factory)

    async def admit(self) -> LiveCloudAdmission:
        sessions: _InstalledGuestSessions | None = None
        ceremony_turn_id: UUID | None = None
        opened = False
        finished = False
        admission: LiveCloudAdmission | None = None
        primary: BaseException | None = None
        try:
            async with asyncio.timeout(_ADMISSION_TIMEOUT_SECONDS):
                context = await self._context_resolver.resolve()
                if type(context) is not InstalledGuestLiveContext:
                    raise TypeError(_ADMISSION_UNAVAILABLE)
                sessions = _require_guest_sessions(self._session_factory(context))
                ceremony_turn_id = _require_generated_uuid(self._ceremony_turn_id_factory())
                session_admission = await sessions.open(
                    context.household_id,
                    ceremony_turn_id,
                    context_session_id=context.context_session_id,
                )
                opened = True
                _require_session_admission(
                    session_admission,
                    context=context,
                    turn_id=ceremony_turn_id,
                )
                ceremony = await self._disclosure_collector.collect(
                    household_id=context.household_id,
                    device_id=context.device_id,
                    context_session_id=context.context_session_id,
                    disclosure_version=_DISCLOSURE_VERSION,
                )
                if type(ceremony) is not GuestCloudDisclosureCeremony:
                    raise TypeError(_ADMISSION_UNAVAILABLE)
                result = await self._guest_cloud_consents.accept_session_cloud(
                    context.household_id,
                    context.context_session_id,
                    disclosure_version=_DISCLOSURE_VERSION,
                    presenter=ceremony.presenter,
                    responder=ceremony.responder,
                    now=_trusted_datetime(self._clock.now()),
                )
                consent_receipt_ids = _require_consent_result(
                    result,
                    context=context,
                    now=_trusted_datetime(self._clock.now()),
                )
                if await sessions.finish(ceremony_turn_id) is not True:
                    raise RuntimeError(_ADMISSION_UNAVAILABLE)
                finished = True
                evidence = InstalledGuestLiveAdmissionEvidence(
                    household_id=context.household_id,
                    device_id=context.device_id,
                    context_session_id=context.context_session_id,
                    owner_generation=context.owner_generation,
                    disclosure_version=_DISCLOSURE_VERSION,
                    consent_receipt_ids=consent_receipt_ids,
                )
                admission = LiveCloudAdmission(evidence=evidence, sessions=sessions)
        except BaseException as error:
            primary = error

        cleanup_error: BaseException | None = None
        cleanup_cancellation: asyncio.CancelledError | None = None
        if primary is not None and opened and sessions is not None and ceremony_turn_id is not None:
            cleanup_error, cleanup_cancellation = await _cleanup_failed_admission(
                sessions,
                ceremony_turn_id,
                finished=finished,
            )

        if primary is not None:
            if cleanup_error is not None:
                primary.add_note("installed guest cloud admission cleanup failed")
            if isinstance(primary, asyncio.CancelledError):
                if cleanup_cancellation is not None:
                    primary.add_note("additional admission cleanup cancellation")
                raise primary
            if not isinstance(primary, Exception):
                raise primary
            if cleanup_cancellation is not None:
                if cleanup_error is not None:
                    cleanup_cancellation.add_note("installed guest cloud admission cleanup failed")
                raise cleanup_cancellation
            raise PermissionError(_ADMISSION_UNAVAILABLE) from None
        if admission is None:
            raise PermissionError(_ADMISSION_UNAVAILABLE)
        return admission


def _has_async_method(candidate: object, name: str) -> bool:
    method = getattr(candidate, name, None)
    return callable(method) and inspect.iscoroutinefunction(method)


def _is_async_callable(candidate: object) -> bool:
    call_method = inspect.getattr_static(type(candidate), "__call__", None)
    return inspect.iscoroutinefunction(candidate) or inspect.iscoroutinefunction(call_method)


def _has_sync_method(candidate: object, name: str) -> bool:
    method = getattr(candidate, name, None)
    return callable(method) and not inspect.iscoroutinefunction(method)


def _require_guest_sessions(candidate: object) -> _InstalledGuestSessions:
    if not all(
        _has_async_method(candidate, method)
        for method in ("open", "finish", "cancel", "close_context")
    ):
        raise TypeError(_ADMISSION_UNAVAILABLE)
    return cast(_InstalledGuestSessions, candidate)


def _require_session_admission(
    candidate: object,
    *,
    context: InstalledGuestLiveContext,
    turn_id: UUID,
) -> None:
    if (
        getattr(candidate, "household_id", None) != context.household_id
        or getattr(candidate, "turn_id", None) != turn_id
        or getattr(candidate, "context_session_id", None) != context.context_session_id
        or getattr(candidate, "one_turn_context", None) is not False
    ):
        raise PermissionError(_ADMISSION_UNAVAILABLE)


def _require_consent_result(
    candidate: object,
    *,
    context: InstalledGuestLiveContext,
    now: datetime,
) -> tuple[UUID, UUID, UUID]:
    if type(candidate) is not GuestCloudConsentBootstrapResult:
        raise TypeError(_ADMISSION_UNAVAILABLE)
    receipt_ids: list[UUID] = []
    seen_presentations: set[UUID] = set()
    for purpose, challenge, receipt in zip(
        _DISCLOSURE_PURPOSES,
        candidate.challenges,
        candidate.receipts,
        strict=True,
    ):
        presentation_id = challenge.presentation_receipt_id
        if (
            challenge.household_id != context.household_id
            or challenge.session_id != context.context_session_id
            or challenge.purpose != purpose
            or challenge.disclosure_version != _DISCLOSURE_VERSION
            or type(presentation_id) is not UUID
            or presentation_id.int == 0
            or presentation_id in seen_presentations
            or challenge.id.int == 0
            or challenge.issued_at > now
            or challenge.expires_at <= now
            or receipt.household_id != context.household_id
            or receipt.session_id != context.context_session_id
            or receipt.challenge_id != challenge.id
            or receipt.presentation_receipt_id != presentation_id
            or receipt.purpose != purpose
            or receipt.disclosure_version != _DISCLOSURE_VERSION
            or receipt.granted is not True
            or receipt.revoked_at is not None
            or receipt.id.int == 0
            or receipt.issued_at > now
            or receipt.expires_at <= now
        ):
            raise PermissionError(_ADMISSION_UNAVAILABLE)
        seen_presentations.add(presentation_id)
        receipt_ids.append(receipt.id)
    if len(set(receipt_ids)) != len(_DISCLOSURE_PURPOSES):
        raise PermissionError(_ADMISSION_UNAVAILABLE)
    return cast(tuple[UUID, UUID, UUID], tuple(receipt_ids))


def _require_generated_uuid(candidate: object) -> UUID:
    if type(candidate) is not UUID or candidate.int == 0:
        raise ValueError(_ADMISSION_UNAVAILABLE)
    return candidate


def _trusted_datetime(candidate: object) -> datetime:
    if type(candidate) is not datetime or candidate.tzinfo is None or candidate.utcoffset() is None:
        raise ValueError(_ADMISSION_UNAVAILABLE)
    return candidate


async def _cleanup_failed_admission(
    sessions: _InstalledGuestSessions,
    ceremony_turn_id: UUID,
    *,
    finished: bool,
) -> tuple[BaseException | None, asyncio.CancelledError | None]:
    cleanup = asyncio.create_task(
        _run_failed_admission_cleanup(
            sessions,
            ceremony_turn_id,
            finished=finished,
        ),
        name="installed-guest-cloud-admission-cleanup",
    )
    cancellation: asyncio.CancelledError | None = None
    while not cleanup.done():
        try:
            await asyncio.shield(cleanup)
        except asyncio.CancelledError as error:
            if cancellation is None:
                cancellation = error
        except BaseException:
            pass
    try:
        return cleanup.result(), cancellation
    except BaseException as error:
        return error, cancellation


async def _run_failed_admission_cleanup(
    sessions: _InstalledGuestSessions,
    ceremony_turn_id: UUID,
    *,
    finished: bool,
) -> BaseException | None:
    try:
        if finished:
            if await sessions.close_context() is not True:
                raise RuntimeError(_ADMISSION_UNAVAILABLE)
        elif (
            await sessions.cancel(
                ceremony_turn_id,
                "installed_guest_cloud_admission_failed",
            )
            is not None
        ):
            raise RuntimeError(_ADMISSION_UNAVAILABLE)
    except BaseException as error:
        return error
    return None


def _load_installed_scope(transaction: Any) -> tuple[UUID, UUID, int]:
    owner_rows = transaction.exec_driver_sql(
        "SELECT owner.household_id,owner.subject_id,owner.owner_generation "
        "FROM current_owner_authority AS owner "
        "JOIN households AS household ON household.id=owner.household_id "
        "JOIN subjects AS subject ON subject.household_id=owner.household_id "
        "AND subject.id=owner.subject_id AND subject.profile_class='owner' "
        "AND subject.active=1 AND subject.revoked_at IS NULL "
        "ORDER BY owner.household_id,owner.subject_id LIMIT 2"
    ).fetchall()
    if len(owner_rows) != 1:
        raise PermissionError(_UNAVAILABLE)
    owner_row = tuple(owner_rows[0])
    if len(owner_row) != 3:
        raise PermissionError(_UNAVAILABLE)
    household_id = _canonical_uuid(owner_row[0])
    _canonical_uuid(owner_row[1])
    owner_generation = owner_row[2]
    if type(owner_generation) is not int or not 1 <= owner_generation <= _MAX_GENERATION:
        raise PermissionError(_UNAVAILABLE)

    device_rows = transaction.exec_driver_sql(
        "SELECT device.id FROM devices AS device "
        "JOIN households AS household ON household.id=device.household_id "
        "WHERE device.household_id=? AND device.kind='reachy' "
        "AND device.revoked_at IS NULL ORDER BY device.id LIMIT 2",
        (str(household_id),),
    ).fetchall()
    if len(device_rows) != 1:
        raise PermissionError(_UNAVAILABLE)
    device_row = tuple(device_rows[0])
    if len(device_row) != 1:
        raise PermissionError(_UNAVAILABLE)
    return household_id, _canonical_uuid(device_row[0]), owner_generation


def _canonical_uuid(value: object) -> UUID:
    if type(value) is not str:
        raise PermissionError(_UNAVAILABLE)
    try:
        parsed = UUID(value)
    except (AttributeError, TypeError, ValueError):
        raise PermissionError(_UNAVAILABLE) from None
    if parsed.int == 0 or str(parsed) != value:
        raise PermissionError(_UNAVAILABLE)
    return parsed


__all__ = [
    "GuestCloudDisclosureCeremony",
    "InstalledGuestLiveAdmissionEvidence",
    "InstalledGuestLiveAdmissionService",
    "InstalledGuestLiveContext",
    "InstalledGuestLiveContextResolver",
    "ReachyGuestDisclosureCeremonyAdapter",
]
