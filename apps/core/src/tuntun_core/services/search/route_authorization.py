from __future__ import annotations

import asyncio
import hmac
import json
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Literal, Protocol, Self, TypeVar, cast
from uuid import UUID, uuid4, uuid5

from pydantic import AwareDatetime, Field
from sqlalchemy.exc import IntegrityError
from tuntun_contracts.base import (
    ContractModel,
    ContractParseError,
    canonical_bytes,
    parse_contract_json,
)
from tuntun_contracts.budget import WebSearchUsageUnits
from tuntun_contracts.policy import AuthContext
from tuntun_contracts.search import (
    FreshnessNeed,
    SanitizedSearchRequest,
    SearchRouteAuthorization,
    SearchRouteConsumptionClaim,
)
from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, ProfileClass
from tuntun_core.services.budget.evidence import parse_usage_units_json
from tuntun_core.services.identity.consent import ConsentDenied
from tuntun_core.services.search.status_lifecycle import SearchOperationKey
from tuntun_core.services.search.status_writes import (
    SearchStatusMutationPermit,
    _SourceIds,
    _WorkerFacet,
)
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.identity_uow import (
    IdentityUnitOfWork,
    IdentityUnitOfWorkFactory,
)
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_ROUTE_PREFIX = "search.route.authorization."
_REVOCATION_PREFIX = "search.route.revocation."
_REVOCATION_PROCESSED_OPERATION = "search.route.revocation.processed"
_MAX_SAFE_REVOCATION_BACKLOG = 10_000
_PERIODIC_REVOCATION_DRAIN_SECONDS = 30
_T = TypeVar("_T")
SearchAdapterMode = Literal["controlled", "experimental_multi_pass"]


if TYPE_CHECKING:
    from tuntun_core.services.search.operation_handoff import _Cleanup, _OperationHandoff, _Record
    from tuntun_core.workflows.conversation import SearchCloseReason


class SearchDenied(PermissionError):
    pass


class SearchConsentRepositoryPort(Protocol):
    async def require_current(
        self,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> tuple[UUID, int]: ...


class SearchRouteUnitOfWorkPort(Protocol):
    async def run_sync(self, fn: Callable[[UnitOfWorkProtocol], _T]) -> _T: ...

    def signal_after_commit(self, name: str) -> None: ...


class SearchRouteRevocationClockPort(Protocol):
    def now(self) -> datetime: ...


class SearchRouteRevocationStopEventPort(Protocol):
    def is_set(self) -> bool: ...


class SearchRouteRevocationAfterCommitPort(Protocol):
    async def schedule_after_commit(
        self,
        uow: SearchRouteUnitOfWorkPort,
        *,
        event_id: UUID,
        subject_id: UUID,
        purpose: str,
        revoked_route_authorization_ids: tuple[UUID, ...],
        now: datetime,
    ) -> None: ...


class SearchProviderCallsRevocationPort(Protocol):
    async def reconcile_revoked_subject_once(
        self,
        *,
        event_id: UUID,
        family: str,
        subject_id: UUID,
        through_generation: int,
        idempotency_key: UUID,
    ) -> Any: ...


class SearchRouteAuthoritativePrerequisitesPort(Protocol):
    async def require_current_in_uow(
        self,
        uow: SearchRouteUnitOfWorkPort,
        route_authorization: SearchRouteAuthorization,
        now: datetime,
    ) -> None: ...

    async def require_current_for_dispatch_in_uow(
        self,
        uow: SearchRouteUnitOfWorkPort,
        route_authorization: SearchRouteAuthorization,
        now: datetime,
    ) -> None: ...


class SearchCurrentProviderReviewsPort(Protocol):
    def require_current(
        self,
        uow: UnitOfWorkProtocol,
        provider: str,
        model: str,
        purpose: str,
        now: datetime,
    ) -> object: ...


class SearchCitationCompliancePort(Protocol):
    def require_current(self, provider: str, purpose: str, now: datetime) -> object: ...


class SearchPrivacyAuthorityPort(Protocol):
    @property
    def current_generation(self) -> int: ...

    def require_open(self) -> None: ...


class SearchPolicyVersionPort(Protocol):
    def current_policy_version(self) -> str: ...


class SearchActiveTaskCancellationPort(Protocol):
    def cancel_subject(self, subject_id: UUID, purpose: str) -> int: ...


class SearchRouteRevocationEventV1(ContractModel):
    schema_version: Literal["tuntun.search-route-revocation.v1"]
    event_id: UUID
    subject_id: UUID
    purpose: Literal["web_search"]
    revoked_route_authorization_ids: tuple[UUID, ...] = Field(default_factory=tuple)
    occurred_at: AwareDatetime


def _parse_persisted_search_revocation(raw: object) -> SearchRouteRevocationEventV1:
    if type(raw) is not str:
        raise PermissionError("search_route_revocation_outbox_corrupt")
    try:
        return parse_contract_json(
            SearchRouteRevocationEventV1,
            raw.encode("utf-8"),
            max_bytes=65_536,
            require_canonical=True,
        )
    except (ContractParseError, UnicodeError, ValueError):
        raise PermissionError("search_route_revocation_outbox_corrupt") from None


class SearchRouteRevocationOutbox:
    """Durable same-transaction outbox for controlled-search consent revocation effects."""

    def __init__(
        self,
        uow_factory: IdentityUnitOfWorkFactory | None = None,
    ) -> None:
        self._uow_factory = uow_factory

    @staticmethod
    def _key(event_id: UUID) -> str:
        if type(event_id) is not UUID:
            raise TypeError("search revocation event_id must be an exact UUID")
        return f"{_REVOCATION_PREFIX}{event_id}"

    async def enqueue_in_uow(
        self,
        uow: SearchRouteUnitOfWorkPort,
        *,
        event_id: UUID,
        subject_id: UUID,
        purpose: str,
        revoked_route_authorization_ids: tuple[UUID, ...],
        now: datetime,
    ) -> SearchRouteRevocationEventV1:
        if purpose != ConsentPurpose.WEB_SEARCH.value:
            raise ValueError("search route revocation outbox requires web_search purpose")
        event = SearchRouteRevocationEventV1(
            schema_version="tuntun.search-route-revocation.v1",
            event_id=event_id,
            subject_id=subject_id,
            purpose="web_search",
            revoked_route_authorization_ids=revoked_route_authorization_ids,
            occurred_at=_trusted_route_boundary_now(now),
        )
        raw = canonical_bytes(event).decode("utf-8")
        key = self._key(event_id)

        def enqueue(db: UnitOfWorkProtocol) -> None:
            existing = db.exec_driver_sql(
                "SELECT value_json FROM runtime_settings WHERE key=?",
                (key,),
            ).fetchone()
            if existing is not None:
                existing_raw = existing[0]
                if (
                    _parse_persisted_search_revocation(existing_raw) == event
                    and type(existing_raw) is str
                    and hmac.compare_digest(existing_raw, raw)
                ):
                    return
                raise PermissionError("search_route_revocation_event_conflict")
            inserted = db.exec_driver_sql(
                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
                (key, raw, utc_storage(event.occurred_at)),
            )
            if inserted.rowcount != 1:
                raise RuntimeError("search route revocation outbox lost ownership")

        await uow.run_sync(enqueue)
        return event

    async def pending_in_uow(
        self,
        uow: SearchRouteUnitOfWorkPort,
    ) -> tuple[SearchRouteRevocationEventV1, ...]:
        def pending(db: UnitOfWorkProtocol) -> tuple[str, ...]:
            rows = db.exec_driver_sql(
                "SELECT value_json FROM runtime_settings "
                "WHERE key LIKE 'search.route.revocation.%' "
                "ORDER BY updated_at,key"
            ).fetchall()
            return tuple(str(row[0]) for row in rows)

        return tuple(_parse_persisted_search_revocation(raw) for raw in await uow.run_sync(pending))

    async def pending_count_in_uow(self, uow: SearchRouteUnitOfWorkPort) -> int:
        def pending_count(db: UnitOfWorkProtocol) -> int:
            row = db.exec_driver_sql(
                "SELECT count(*) FROM runtime_settings WHERE key LIKE 'search.route.revocation.%'"
            ).fetchone()
            return 0 if row is None else int(row[0])

        return await uow.run_sync(pending_count)

    async def pending(self) -> tuple[SearchRouteRevocationEventV1, ...]:
        if self._uow_factory is None:
            raise RuntimeError("search_route_revocation_outbox_uow_factory_required")
        async with self._uow_factory() as uow:
            events = await self.pending_in_uow(uow)
            await uow.rollback()
        return events

    async def pending_count(self) -> int:
        if self._uow_factory is None:
            raise RuntimeError("search_route_revocation_outbox_uow_factory_required")
        async with self._uow_factory() as uow:
            count = await self.pending_count_in_uow(uow)
            await uow.rollback()
        return count

    async def complete(self, event: SearchRouteRevocationEventV1, now: datetime) -> None:
        if self._uow_factory is None:
            raise RuntimeError("search_route_revocation_outbox_uow_factory_required")
        boundary_now = _trusted_route_boundary_now(now)
        key = self._key(event.event_id)

        def mark_done(db: UnitOfWorkProtocol) -> None:
            db.exec_driver_sql(
                "INSERT INTO idempotency_receipts"
                "(id,operation,scope,idempotency_key,state,first_seen_at,last_seen_at,expires_at) "
                "VALUES(?,?,?,?,?,?,?,?) "
                "ON CONFLICT(operation,scope,idempotency_key) DO NOTHING",
                (
                    str(uuid5(event.event_id, "search-route-revocation-processed")),
                    _REVOCATION_PROCESSED_OPERATION,
                    str(event.event_id),
                    str(event.event_id),
                    "completed",
                    utc_storage(event.occurred_at),
                    utc_storage(boundary_now),
                    utc_storage(boundary_now + timedelta(days=30)),
                ),
            )
            db.exec_driver_sql("DELETE FROM runtime_settings WHERE key=?", (key,))

        async with self._uow_factory() as uow:
            await uow.run_sync(mark_done)
            await uow.commit()


class SearchActiveTaskRegistry:
    """In-process registry for CW02 live search adapters to register cancellers.

    It intentionally only cancels local work. It does not claim provider-side
    recall or remote revocation once network I/O may have happened.
    """

    def __init__(self) -> None:
        self._cancellers: dict[str, SearchActiveTaskCancellationPort] = {}

    def register(self, name: str, canceller: SearchActiveTaskCancellationPort) -> None:
        if type(name) is not str or not name:
            raise ValueError("search active task canceller name required")
        if name in self._cancellers:
            raise RuntimeError("search active task canceller already registered")
        self._cancellers[name] = canceller

    def unregister(self, name: str) -> None:
        self._cancellers.pop(name, None)

    def cancel_subject_after_commit(self, subject_id: UUID, purpose: str) -> int:
        if purpose != ConsentPurpose.WEB_SEARCH.value:
            raise ValueError("search active task cancellation requires web_search purpose")
        cancelled = 0
        for canceller in tuple(self._cancellers.values()):
            count = canceller.cancel_subject(subject_id, purpose)
            if type(count) is not int or count < 0:
                raise RuntimeError("search active task canceller returned invalid count")
            cancelled += count
        return cancelled


@dataclass(frozen=True, slots=True)
class SearchRouteRevocationDrainReceipt:
    event_id: UUID
    active_tasks_cancelled: int
    provider_reconciliation_disposition: str


class SearchRouteRevocationWorker:
    def __init__(
        self,
        outbox: SearchRouteRevocationOutbox,
        active_tasks: SearchActiveTaskRegistry,
        provider_calls: SearchProviderCallsRevocationPort,
        clock: SearchRouteRevocationClockPort,
    ) -> None:
        self._outbox = outbox
        self._active_tasks = active_tasks
        self._provider_calls = provider_calls
        self._clock = clock
        self._kick = asyncio.Event()
        self._running = asyncio.Event()
        self._drain_lock = asyncio.Lock()
        self.completed_event_ids: tuple[UUID, ...] = ()

    @property
    def available(self) -> bool:
        return True

    def offer_nowait(self) -> None:
        self._kick.set()

    def _now(self) -> datetime:
        return self._clock.now()

    async def _process_event(
        self,
        event: SearchRouteRevocationEventV1,
    ) -> SearchRouteRevocationDrainReceipt:
        cancelled = self._active_tasks.cancel_subject_after_commit(
            event.subject_id,
            event.purpose,
        )
        summary = await self._provider_calls.reconcile_revoked_subject_once(
            event_id=event.event_id,
            family="provider_routes",
            subject_id=event.subject_id,
            through_generation=0,
            idempotency_key=event.event_id,
        )
        disposition = summary.downstream_effect_receipt.disposition
        await self._outbox.complete(event, self._now())
        return SearchRouteRevocationDrainReceipt(
            event.event_id,
            cancelled,
            disposition,
        )

    async def run_one_periodic_drain(self) -> int:
        async with self._drain_lock:
            processed = 0
            for event in await self._outbox.pending():
                await self._process_event(event)
                processed += 1
                self.completed_event_ids = (*self.completed_event_ids, event.event_id)[-1024:]
            return processed

    async def recover_and_drain_before_ready(self) -> None:
        if await self._outbox.pending_count() > _MAX_SAFE_REVOCATION_BACKLOG:
            raise RuntimeError("search route revocation backlog unsafe")
        await self.run_one_periodic_drain()

    async def run_periodically(
        self,
        stop: SearchRouteRevocationStopEventPort,
        on_fatal: Callable[[BaseException], object],
    ) -> None:
        self._running.set()
        try:
            while not stop.is_set():
                with suppress(TimeoutError):
                    await asyncio.wait_for(
                        self._kick.wait(),
                        timeout=_PERIODIC_REVOCATION_DRAIN_SECONDS,
                    )
                self._kick.clear()
                await self.run_one_periodic_drain()
        except BaseException as error:
            on_fatal(error)
            raise

    async def wait_running(self) -> None:
        await self._running.wait()

    async def wait_until_idle(self) -> None:
        while self._kick.is_set() or await self._outbox.pending_count():
            await asyncio.sleep(0)


class SearchRouteRevocationEffects:
    """CW01 after-commit seam for active controlled-search cancellation.

    The actual network provider call is deliberately out of CW01. This class
    only exposes the post-commit boundary future adapter workers must plug into:
    cancel matching local active tasks and, for consume-first races where there
    was no unconsumed route left to revoke, request conservative settlement
    without asserting provider-side recall.
    """

    def __init__(
        self,
        outbox: SearchRouteRevocationOutbox,
        *,
        signal_name: str = "search_route_revocation",
    ) -> None:
        self._outbox = outbox
        self._signal_name = signal_name

    async def schedule_after_commit(
        self,
        uow: SearchRouteUnitOfWorkPort,
        *,
        event_id: UUID,
        subject_id: UUID,
        purpose: str,
        revoked_route_authorization_ids: tuple[UUID, ...],
        now: datetime,
    ) -> None:
        if purpose != ConsentPurpose.WEB_SEARCH.value:
            raise ValueError("search route revocation effects require web_search purpose")
        await self._outbox.enqueue_in_uow(
            uow,
            event_id=event_id,
            subject_id=subject_id,
            purpose=purpose,
            revoked_route_authorization_ids=revoked_route_authorization_ids,
            now=now,
        )
        signal = getattr(uow, "signal_after_commit", None)
        if callable(signal):
            signal(self._signal_name)


class _SearchRouteAsyncUnitOfWork(SearchRouteUnitOfWorkPort, Protocol):
    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: object | None,
    ) -> bool: ...

    async def commit(self) -> None: ...

    async def rollback(self) -> None: ...


class _SearchRouteAsyncUnitOfWorkFactory(Protocol):
    def __call__(self) -> _SearchRouteAsyncUnitOfWork: ...


_SEARCH_ROUTE_CLOSE_REASONS = frozenset(
    {"cancel", "privacy_shield", "restart", "session_end", "stop", "error"}
)


def _search_routes_for_turn_in_transaction(
    db: UnitOfWorkProtocol,
    *,
    turn_id: UUID,
) -> tuple[SearchRouteAuthorization, ...]:
    rows = db.exec_driver_sql(
        "SELECT key,value_json FROM runtime_settings "
        "WHERE key LIKE 'search.route.authorization.%' ORDER BY key"
    ).fetchall()
    routes: list[SearchRouteAuthorization] = []
    for _key, raw in rows:
        route = _parse_persisted_search_route(raw)
        if route.turn_id == turn_id and route.purpose == ConsentPurpose.WEB_SEARCH.value:
            routes.append(route)
    return tuple(routes)


def _group_route_ids_by_subject(
    routes: tuple[SearchRouteAuthorization, ...],
    route_ids: tuple[UUID, ...],
) -> dict[UUID, tuple[UUID, ...]]:
    subjects = {route.subject_id for route in routes}
    grouped: dict[UUID, list[UUID]] = {subject_id: [] for subject_id in subjects}
    route_subjects = {route.route_authorization_id: route.subject_id for route in routes}
    for route_id in route_ids:
        subject_id = route_subjects.get(route_id)
        if subject_id is not None:
            grouped[subject_id].append(route_id)
    return {subject_id: tuple(values) for subject_id, values in grouped.items()}


def _route_cleanup_error(primary: BaseException | None, secondary: BaseException) -> BaseException:
    if primary is None:
        return secondary
    with suppress(BaseException):
        BaseException.add_note(
            primary, f"additional search route cleanup failure: {type(secondary).__name__}"
        )
    return primary


class SearchRouteTurnLifecycle:
    """Turn-scoped cleanup owner for issued controlled-search route authority."""

    def __init__(
        self,
        *,
        uow_factory: _SearchRouteAsyncUnitOfWorkFactory,
        revocation_effects: SearchRouteRevocationAfterCommitPort,
        clock: Callable[[], datetime],
        event_id_factory: Callable[[], UUID] = uuid4,
    ) -> None:
        if not callable(uow_factory):
            raise TypeError("search route lifecycle uow factory required")
        if not callable(getattr(revocation_effects, "schedule_after_commit", None)):
            raise TypeError("search route lifecycle revocation effects required")
        if not callable(clock):
            raise TypeError("search route lifecycle clock required")
        if not callable(event_id_factory):
            raise TypeError("search route lifecycle event id factory required")
        self._uow_factory = uow_factory
        self._revocation_effects = revocation_effects
        self._clock = clock
        self._event_id_factory = event_id_factory

    async def close_turn(self, *, turn_id: UUID, reason: str) -> None:
        if type(turn_id) is not UUID:
            raise TypeError("search route lifecycle turn_id must be an exact UUID")
        if reason not in _SEARCH_ROUTE_CLOSE_REASONS:
            raise ValueError("search route lifecycle close reason invalid")
        now = _trusted_route_boundary_now(self._clock())
        async with self._uow_factory() as uow:
            routes = await uow.run_sync(
                lambda db: _search_routes_for_turn_in_transaction(db, turn_id=turn_id)
            )
            if not routes:
                await uow.rollback()
                return
            released_route_ids = await uow.run_sync(
                lambda db: release_and_delete_proven_unsent_search_routes_in_transaction(
                    db,
                    now=now,
                    purpose=ConsentPurpose.WEB_SEARCH.value,
                    turn_id=turn_id,
                )
            )
            grouped_released_route_ids = _group_route_ids_by_subject(routes, released_route_ids)
            for subject_id, revoked_route_ids in grouped_released_route_ids.items():
                await self._revocation_effects.schedule_after_commit(
                    uow,
                    event_id=self._event_id_factory(),
                    subject_id=subject_id,
                    purpose=ConsentPurpose.WEB_SEARCH.value,
                    revoked_route_authorization_ids=revoked_route_ids,
                    now=now,
                )
            await uow.commit()

    async def close_owned_turn(
        self,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        if handoff.routes is not self:
            raise PermissionError("search_cleanup_owner")
        if type(reason) is not str or reason not in _SEARCH_ROUTE_CLOSE_REASONS:
            raise ValueError("search route lifecycle close reason invalid")
        token = handoff._status_prepare_route_removal(record, cleanup)
        try:
            original = handoff._uow_factory()
        except BaseException as primary:
            try:
                handoff._status_abandon_route_preparation(record, cleanup, token)
            except BaseException as secondary:
                _route_cleanup_error(primary, secondary)
            raise

        primary_error: BaseException | None = None
        entered = False
        bound = False
        acknowledgment = "unresolved"
        try:
            handoff._status_note_route_original(record, cleanup, token, original)
            await original.__aenter__()
            entered = True
            handoff._status_bind_route_original(record, cleanup, token, original)
            bound = True
            await original.run_sync(
                lambda db: handoff._status_repository.capture_route_removal_in_uow(
                    db, preparation=token
                )
            )
            ownership = handoff._status_seal_route_removal(record, cleanup, token)
            if ownership is None:
                await original.rollback()
            else:
                await original.run_sync(
                    lambda db: handoff._status_repository.remove_route_source_in_uow(
                        db, ownership=ownership
                    )
                )
                disposition, subject_id, revoked_ids = handoff._status_route_effect(
                    record, cleanup, token
                )
                # The accessor validates disposition and all effect data against
                # the retained claim/candidate. The shell supplies no target IDs.
                assert disposition in {"unsent", "sent"}
                await self._revocation_effects.schedule_after_commit(
                    original,
                    event_id=self._event_id_factory(),
                    subject_id=subject_id,
                    purpose=ConsentPurpose.WEB_SEARCH.value,
                    revoked_route_authorization_ids=revoked_ids,
                    now=_trusted_route_boundary_now(self._clock()),
                )
                await original.commit()
        except BaseException as error:
            primary_error = error
            if not bound:
                try:
                    handoff._status_route_entry_failed(record, cleanup, token, original)
                except BaseException as secondary:
                    primary_error = _route_cleanup_error(primary_error, secondary)
        finally:
            try:
                if entered:
                    await original.__aexit__(
                        None if primary_error is None else type(primary_error),
                        primary_error,
                        None if primary_error is None else primary_error.__traceback__,
                    )
                else:
                    await original.aclose()
            except BaseException as secondary:
                primary_error = _route_cleanup_error(primary_error, secondary)
                # Bounded same-task recovery of the same original, never a new
                # factory result or a shield-created replacement task.
                try:
                    await original.aclose()
                except BaseException as recovery_error:
                    primary_error = _route_cleanup_error(primary_error, recovery_error)
            try:
                acknowledgment = handoff._status_ack_route_original(record, cleanup, token)
            except BaseException as secondary:
                primary_error = _route_cleanup_error(primary_error, secondary)
            if acknowledgment == "unresolved":
                try:
                    handoff._status_route_recovery_failed(record, cleanup, token)
                except BaseException as secondary:
                    primary_error = _route_cleanup_error(primary_error, secondary)
        if primary_error is not None:
            raise primary_error
        if acknowledgment not in {"committed", "checked_empty"}:
            raise PermissionError("search_status_pending_recovery")


def _profile(value: ProfileClass | str) -> ProfileClass:
    return value if isinstance(value, ProfileClass) else ProfileClass(value)


class SearchConsentAuthorizer:
    def __init__(
        self,
        consents: SearchConsentRepositoryPort,
        *,
        clock: Callable[[], datetime],
    ) -> None:
        self._consents = consents
        self._clock = clock

    @staticmethod
    def require_grant_actor(
        *,
        profile_class: ProfileClass | str,
        subject_id: UUID,
        actor_id: UUID,
        purpose: ConsentPurpose,
    ) -> None:
        if purpose is not ConsentPurpose.WEB_SEARCH:
            return
        if _profile(profile_class) not in {ProfileClass.OWNER, ProfileClass.ADULT}:
            raise ConsentDenied("web_search_adult_self_consent_required")
        if actor_id != subject_id:
            raise ConsentDenied("web_search_adult_self_consent_required")

    async def require_adult_web_search(
        self,
        *,
        profile_class: ProfileClass | str,
        identity_state: str,
        subject_id: UUID | None,
    ) -> tuple[UUID, int]:
        profile = _profile(profile_class)
        if (
            profile not in {ProfileClass.OWNER, ProfileClass.ADULT}
            or type(identity_state) is not str
            or identity_state != "identified"
            or subject_id is None
        ):
            raise SearchDenied("actor_ineligible")
        try:
            return await self._consents.require_current(
                subject_id,
                ConsentPurpose.WEB_SEARCH,
                self._clock(),
            )
        except ConsentDenied as exc:
            raise SearchDenied("web_search_adult_self_consent_required") from exc
        except PermissionError as exc:
            raise SearchDenied("web_search_adult_self_consent_required") from exc


def _parse_persisted_search_route(raw: object) -> SearchRouteAuthorization:
    if type(raw) is not str:
        raise PermissionError("search_route_authorization_corrupt")
    try:
        return parse_contract_json(
            SearchRouteAuthorization,
            raw.encode("utf-8"),
            max_bytes=65_536,
            require_canonical=True,
        )
    except (ContractParseError, UnicodeError, ValueError):
        raise PermissionError("search_route_authorization_corrupt") from None


def parse_persisted_search_route_authorization(raw: object) -> SearchRouteAuthorization:
    return _parse_persisted_search_route(raw)


def _parse_current_consent_receipt_ids(raw: object) -> tuple[UUID, ...]:
    if isinstance(raw, memoryview):
        data = raw.tobytes()
    elif isinstance(raw, bytearray):
        data = bytes(raw)
    elif isinstance(raw, bytes):
        data = raw
    else:
        raise PermissionError("search_route_consent_stale")
    try:
        parsed = json.loads(data.decode("ascii"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise PermissionError("search_route_consent_stale") from None
    if not isinstance(parsed, list) or len(parsed) > 8:
        raise PermissionError("search_route_consent_stale")
    result: list[UUID] = []
    for item in parsed:
        if type(item) is not str or len(item) != 36:
            raise PermissionError("search_route_consent_stale")
        try:
            result.append(UUID(item))
        except ValueError:
            raise PermissionError("search_route_consent_stale") from None
    return tuple(result)


def _trusted_route_boundary_now(now: datetime) -> datetime:
    if type(now) is not datetime or now.tzinfo is None or now.utcoffset() is None:
        raise TypeError("now must be timezone-aware")
    return now.astimezone(UTC)


def derive_search_route_adapter_mode(route: SearchRouteAuthorization) -> SearchAdapterMode:
    if type(route) is not SearchRouteAuthorization:
        raise TypeError("route must be an exact SearchRouteAuthorization")
    if (
        route.experimental_parent_capability_id is None
        and route.pass_number == 1
        and route.pass_cap == 1
    ):
        return "controlled"
    if (
        route.experimental_parent_capability_id is not None
        and route.pass_cap >= 2
        and 1 <= route.pass_number <= route.pass_cap
    ):
        return "experimental_multi_pass"
    raise PermissionError("search_route_mode_shape_mismatch")


def _budget_row_matches_route(
    row: object,
    route: SearchRouteAuthorization,
    *,
    transport_phases: tuple[str, ...] = ("not_claimed",),
) -> bool:
    values: tuple[Any, ...] = tuple(cast(Any, row))
    if len(values) < 10:
        return False
    return (
        values[0] == str(route.request_id)
        and values[1] == str(route.attempt_id)
        and values[2] == route.provider
        and values[3] == route.model
        and values[4] == route.purpose
        and values[5] == route.pricing_version
        and values[6] in {"allow", "allow_soft_warning"}
        and values[7] == "reserved"
        and values[8] == 1
        and values[9] in transport_phases
    )


_SearchRouteConsumptionClass = Literal["unconsumed", "consumed"]


def _search_route_consumption_integrity() -> PermissionError:
    return PermissionError("search_route_consumption_integrity")


def _search_route_cleanup_integrity() -> PermissionError:
    return PermissionError("search_route_cleanup_integrity")


def _search_route_consume_markers(
    db: UnitOfWorkProtocol,
    route: SearchRouteAuthorization,
) -> tuple[tuple[Any, ...], ...]:
    rows = db.exec_driver_sql(
        "SELECT id,operation,scope,idempotency_key,state,expires_at "
        "FROM idempotency_receipts WHERE operation='search.route.consume' "
        "AND scope=? ORDER BY id",
        (str(route.route_authorization_id),),
    ).fetchall()
    return tuple(tuple(cast(Any, row)) for row in rows)


def _search_route_provider_calls(
    db: UnitOfWorkProtocol,
    route: SearchRouteAuthorization,
) -> tuple[tuple[Any, ...], ...]:
    rows = db.exec_driver_sql(
        "SELECT id,request_id,attempt_id,authorization_id,budget_reservation_id,purpose,"
        "provider,model,redaction_receipt_id,request_hmac_key_id,request_hmac_b64,"
        "category,outcome,gateway_ordering_version,transport_phase,finished_at,"
        "provider_usage_json,provider_usage_receipt_key_id,provider_usage_receipt_hmac_b64 "
        "FROM provider_calls WHERE authorization_id=? OR budget_reservation_id=? "
        "OR attempt_id=? ORDER BY id",
        (
            str(route.route_authorization_id),
            str(route.budget_reservation_id),
            str(route.attempt_id),
        ),
    ).fetchall()
    return tuple(tuple(cast(Any, row)) for row in rows)


def _require_exact_search_route_consume_marker(
    route: SearchRouteAuthorization,
    markers: tuple[tuple[Any, ...], ...],
) -> None:
    if len(markers) != 1 or len(markers[0]) != 6:
        raise _search_route_consumption_integrity()
    marker_id, operation, scope, idempotency_key, state, expires_at = markers[0]
    try:
        canonical_marker_id = str(UUID(str(marker_id)))
        parsed_expiry = parse_utc_storage(expires_at)
    except (TypeError, ValueError):
        raise _search_route_consumption_integrity() from None
    if (
        marker_id != canonical_marker_id
        or operation != "search.route.consume"
        or scope != str(route.route_authorization_id)
        or idempotency_key != str(route.attempt_id)
        or state != "consumed"
        or parsed_expiry != route.expires_at.astimezone(UTC)
    ):
        raise _search_route_consumption_integrity()


def _require_exact_search_route_call(
    route: SearchRouteAuthorization,
    calls: tuple[tuple[Any, ...], ...],
    *,
    outcome: str,
    transport_phase: str,
    usage_mismatch_is_integrity: bool = True,
) -> UUID:
    if len(calls) != 1 or len(calls[0]) != 19:
        raise _search_route_consumption_integrity()
    values = calls[0]
    try:
        call_id = UUID(str(values[0]))
    except (TypeError, ValueError):
        raise _search_route_consumption_integrity() from None
    if str(call_id) != values[0]:
        raise _search_route_consumption_integrity()
    expected = (
        str(route.request_id),
        str(route.attempt_id),
        str(route.route_authorization_id),
        str(route.budget_reservation_id),
        route.purpose,
        route.provider,
        route.model,
        None,
        route.request_commitment.key_id,
        route.request_commitment.value_b64,
        route.purpose,
        outcome,
        1,
        transport_phase,
    )
    if tuple(values[1:15]) != expected:
        raise _search_route_consumption_integrity()
    if any(value is not None for value in values[16:]):
        if usage_mismatch_is_integrity:
            raise _search_route_consumption_integrity()
        raise PermissionError("search_route_budget_not_proven_unsent")
    if transport_phase == "claim_begun":
        if values[15] is not None:
            raise _search_route_consumption_integrity()
    else:
        try:
            parse_utc_storage(values[15])
        except (TypeError, ValueError):
            raise _search_route_consumption_integrity() from None
    return call_id


def _classify_proven_unsent_search_route(
    db: UnitOfWorkProtocol,
    route: SearchRouteAuthorization,
    *,
    budget_phase: str,
    already_released: bool,
) -> tuple[_SearchRouteConsumptionClass, UUID | None]:
    markers = _search_route_consume_markers(db, route)
    calls = _search_route_provider_calls(db, route)
    if already_released:
        if not calls and not markers:
            return "unconsumed", None
        _require_exact_search_route_consume_marker(route, markers)
        return (
            "consumed",
            _require_exact_search_route_call(
                route,
                calls,
                outcome="cancelled",
                transport_phase="finished",
            ),
        )
    if budget_phase == "not_claimed":
        if calls or markers:
            raise _search_route_consumption_integrity()
        return "unconsumed", None
    if budget_phase != "claim_begun":
        raise PermissionError("search_route_budget_not_proven_unsent")
    _require_exact_search_route_consume_marker(route, markers)
    return (
        "consumed",
        _require_exact_search_route_call(
            route,
            calls,
            outcome="started",
            transport_phase="claim_begun",
            usage_mismatch_is_integrity=False,
        ),
    )


def _prove_unsent_search_route_budget_in_transaction(
    db: UnitOfWorkProtocol,
    route: SearchRouteAuthorization,
) -> tuple[_SearchRouteConsumptionClass, UUID | None, str, bool]:
    """Read unsent accounting in this transaction; this is not write authority."""
    row = db.exec_driver_sql(
        "SELECT request_id,attempt_id,provider,model,category,pricing_version,"
        "outcome,state,gateway_ordering_version,transport_phase,"
        "charged_micros_sgd,settled_at,reconciled_at "
        "FROM budget_reservations WHERE id=? AND attempt_id=?",
        (str(route.budget_reservation_id), str(route.attempt_id)),
    ).fetchone()
    if row is None:
        raise PermissionError("search_route_budget_not_proven_unsent")
    values: tuple[Any, ...] = tuple(cast(Any, row))
    bound_to_route = (
        len(values) >= 10
        and values[0] == str(route.request_id)
        and values[1] == str(route.attempt_id)
        and values[2] == route.provider
        and values[3] == route.model
        and values[4] == route.purpose
        and values[5] == route.pricing_version
        and values[6] in {"allow", "allow_soft_warning"}
        and values[8] == 1
    )
    if not bound_to_route:
        raise PermissionError("search_route_budget_not_proven_unsent")
    already_released = (
        len(values) >= 13
        and values[9] == "finished"
        and values[7] == "released"
        and values[10] is None
        and values[11] is None
        and values[12] is not None
    )
    if already_released:
        classification, call_id = _classify_proven_unsent_search_route(
            db,
            route,
            budget_phase="finished",
            already_released=True,
        )
        return classification, call_id, "finished", True
    if not _budget_row_matches_route(
        values[:10],
        route,
        transport_phases=("not_claimed", "claim_begun"),
    ):
        raise PermissionError("search_route_budget_not_proven_unsent")
    phase = str(values[9])
    classification, call_id = _classify_proven_unsent_search_route(
        db,
        route,
        budget_phase=phase,
        already_released=False,
    )
    return classification, call_id, phase, False


def _release_proven_unsent_search_route_budget_in_transaction(
    db: UnitOfWorkProtocol,
    route: SearchRouteAuthorization,
    now: datetime,
) -> _SearchRouteConsumptionClass:
    boundary_now = _trusted_route_boundary_now(now)
    classification, call_id, phase, already_released = (
        _prove_unsent_search_route_budget_in_transaction(db, route)
    )
    if already_released:
        return classification
    if call_id is not None:
        closed = db.exec_driver_sql(
            "UPDATE provider_calls SET outcome='cancelled',"
            "transport_phase='finished',finished_at=? "
            "WHERE id=? AND outcome='started' AND gateway_ordering_version=1 "
            "AND transport_phase='claim_begun'",
            (utc_storage(boundary_now), str(call_id)),
        )
        if closed.rowcount != 1:
            raise _search_route_cleanup_integrity()
    released = db.exec_driver_sql(
        "UPDATE budget_reservations SET state='released',"
        "transport_phase='finished',reconciled_at=? "
        "WHERE id=? AND attempt_id=? AND state='reserved' "
        "AND gateway_ordering_version=1 AND transport_phase=?",
        (
            utc_storage(boundary_now),
            str(route.budget_reservation_id),
            str(route.attempt_id),
            phase,
        ),
    )
    if released.rowcount != 1:
        raise _search_route_cleanup_integrity()
    return classification


def _selected_search_routes_for_unowned_preflight(
    db: UnitOfWorkProtocol,
    *,
    subject_id: UUID | None,
    purpose: str | None,
    turn_id: UUID | None,
) -> tuple[tuple[str, SearchRouteAuthorization], ...]:
    rows = db.exec_driver_sql(
        "SELECT key,value_json FROM runtime_settings "
        "WHERE key LIKE 'search.route.authorization.%' ORDER BY key COLLATE BINARY"
    ).fetchall()
    selected: list[tuple[str, SearchRouteAuthorization]] = []
    for key, raw in rows:
        if type(key) is not str:
            raise PermissionError("search_route_authorization_corrupt")
        route = _parse_persisted_search_route(raw)
        if key != SqlSearchRouteAuthorizations._key(route.route_authorization_id):
            raise PermissionError("search_route_authorization_key_mismatch")
        if subject_id is not None and route.subject_id != subject_id:
            continue
        if purpose is not None and route.purpose != purpose:
            continue
        if turn_id is not None and route.turn_id != turn_id:
            continue
        selected.append((key, route))
    return tuple(selected)


def _require_unowned_route_removal_preflight(
    db: UnitOfWorkProtocol,
    *,
    subject_id: UUID | None,
    purpose: str | None,
    turn_id: UUID | None,
) -> None:
    coverage_rows = db.exec_driver_sql(
        "SELECT singleton,projection_version,writer_protocol_version,state,"
        "admission_baseline,installed_route_count,installed_receipt_count "
        "FROM search_status_coverage LIMIT 2"
    ).fetchall()
    if len(coverage_rows) != 1 or tuple(coverage_rows[0][:5]) != (1, 1, 1, "complete", 0):
        raise _search_route_cleanup_integrity()
    installed_routes, installed_receipts = coverage_rows[0][5], coverage_rows[0][6]
    if (
        type(installed_routes) is not int
        or installed_routes < 0
        or type(installed_receipts) is not int
        or installed_receipts < 0
    ):
        raise _search_route_cleanup_integrity()

    selected = _selected_search_routes_for_unowned_preflight(
        db,
        subject_id=subject_id,
        purpose=purpose,
        turn_id=turn_id,
    )
    removable: list[SearchRouteAuthorization] = []
    for _key, route in selected:
        try:
            _prove_unsent_search_route_budget_in_transaction(db, route)
        except PermissionError as error:
            if str(error) == "search_route_budget_not_proven_unsent":
                continue
            raise
        removable.append(route)

    # Finish the relationship read for every removable target before evaluating
    # any rejection. This is the whole-set barrier used by mixed-set tests.
    relationships: list[tuple[SearchRouteAuthorization, tuple[Any, ...], tuple[Any, ...]]] = []
    for route in removable:
        rows = db.exec_driver_sql(
            "SELECT route_authorization_id,household_id,turn_id,reservation_id,"
            "issued_at,receipt_id,ordering_kind,operation_id,admission_sequence,"
            "revision,phase,validation_entered FROM search_status_route_index "
            "WHERE route_authorization_id=? ORDER BY route_authorization_id",
            (route.route_authorization_id.bytes,),
        ).fetchall()
        current_rows = db.exec_driver_sql(
            "SELECT household_id,operation_id,admission_sequence,turn_id,"
            "context_session_id,revision,phase,validation_entered,cleanup_complete,"
            "admitted_at,transitioned_at,reservation_id,route_authorization_id,"
            "receipt_id,decision_audit_receipt_id FROM search_status_current "
            "WHERE route_authorization_id=? ORDER BY household_id",
            (route.route_authorization_id.bytes,),
        ).fetchall()
        relationships.append((route, tuple(rows), tuple(current_rows)))

    if any(
        len(index_rows) != 1 or len(current_rows) > 1
        for _route, index_rows, current_rows in relationships
    ):
        # Complete coverage plus a missing/duplicate index is corruption, never
        # permission for the former destructive fallback.
        raise _search_route_cleanup_integrity()
    if relationships:
        # Every proved removable route is indexed under complete coverage. A
        # turn/subject selector is not its write authority.
        raise PermissionError("search_route_removal_owner_required")


def release_and_delete_proven_unsent_search_routes_in_transaction(
    db: UnitOfWorkProtocol,
    *,
    now: datetime,
    subject_id: UUID | None = None,
    purpose: str | None = None,
    turn_id: UUID | None = None,
) -> tuple[UUID, ...]:
    _trusted_route_boundary_now(now)
    if subject_id is not None and type(subject_id) is not UUID:
        raise TypeError("search route subject_id must be an exact UUID")
    if turn_id is not None and type(turn_id) is not UUID:
        raise TypeError("search route turn_id must be an exact UUID")
    if purpose is not None and purpose != ConsentPurpose.WEB_SEARCH.value:
        raise ValueError("search route release requires web_search purpose")
    _require_unowned_route_removal_preflight(
        db,
        subject_id=subject_id,
        purpose=purpose,
        turn_id=turn_id,
    )
    return ()


def _profile_search_pending(reason: str) -> RuntimeError:
    from tuntun_core.services.data_lifecycle.deletion import ManagedBackupReconciliationPending

    return ManagedBackupReconciliationPending(reason)


def _profile_search_graph(
    db: UnitOfWorkProtocol,
) -> tuple[dict[UUID, SearchRouteAuthorization], dict[str, tuple[UUID, ...]]]:
    """Read the complete ownership graph, without repairing ambiguous history."""
    # Receipt persistence depends on this module; defer the reciprocal parser import.
    from tuntun_core.services.search.receipts import (
        parse_persisted_search_receipt,
        search_receipt_key_for_turn,
    )

    routes: dict[UUID, SearchRouteAuthorization] = {}
    receipts: dict[str, tuple[UUID, ...]] = {}
    for key, raw in db.exec_driver_sql(
        "SELECT key,value_json FROM runtime_settings WHERE key GLOB 'search.route.authorization.*'"
    ).fetchall():
        try:
            route = parse_persisted_search_route_authorization(raw)
            if key != SqlSearchRouteAuthorizations._key(route.route_authorization_id):
                raise ValueError("route key mismatch")
        except (PermissionError, ValueError):
            raise _profile_search_pending("profile_search_receipt_integrity") from None
        routes[route.route_authorization_id] = route

    referenced: set[UUID] = set()
    for key, raw in db.exec_driver_sql(
        "SELECT key,value_json FROM runtime_settings WHERE key GLOB 'search.receipt.*'"
    ).fetchall():
        try:
            receipt = parse_persisted_search_receipt(raw)
            if key != search_receipt_key_for_turn(receipt.turn_id):
                raise ValueError("receipt key mismatch")
        except (PermissionError, ValueError):
            raise _profile_search_pending("profile_search_receipt_integrity") from None
        route_ids = receipt.route_authorization_ids
        if any(route_id not in routes for route_id in route_ids):
            raise _profile_search_pending("profile_search_receipt_orphan_unassignable")
        receipt_routes = tuple(routes[route_id] for route_id in route_ids)
        if (
            not receipt_routes
            or len(set(route_ids)) != len(route_ids)
            or any(route.turn_id != receipt.turn_id for route in receipt_routes)
            or len({route.subject_id for route in receipt_routes}) != 1
            or len({route.household_id for route in receipt_routes}) != 1
        ):
            raise _profile_search_pending("profile_search_receipt_integrity")
        receipts[key] = tuple(route_ids)
        referenced.update(route_ids)

    consumed: set[UUID] = set()
    for scope, attempt in db.exec_driver_sql(
        "SELECT scope,idempotency_key FROM idempotency_receipts "
        "WHERE operation='search.route.consume'"
    ).fetchall():
        try:
            route_id, attempt_id = UUID(scope), UUID(attempt)
            if scope != str(route_id) or attempt != str(attempt_id):
                raise ValueError("noncanonical marker")
            route = routes[route_id]
            if route.attempt_id != attempt_id:
                raise ValueError("unassignable marker")
        except (ValueError, TypeError, KeyError, AttributeError):
            raise _profile_search_pending(
                "profile_search_consumption_orphan_unassignable"
            ) from None
        try:
            if sum(item.attempt_id == attempt_id for item in routes.values()) != 1:
                raise _search_route_consumption_integrity()
            _require_exact_search_route_consume_marker(
                route, _search_route_consume_markers(db, route)
            )
        except PermissionError:
            raise _profile_search_pending("profile_search_receipt_integrity") from None
        consumed.add(route_id)
    # A surviving call binds a current route even when both discovery artifacts
    # are missing. Never classify that consumed authority as an unused route.
    for route_id, route in routes.items():
        calls = _search_route_provider_calls(db, route)
        if calls or route_id in consumed:
            if route_id not in consumed:
                raise _profile_search_pending("profile_search_receipt_integrity")
            try:
                _require_profile_search_call(route, calls)
            except PermissionError:
                raise _profile_search_pending("profile_search_receipt_integrity") from None
    if not referenced.issubset(consumed):
        raise _profile_search_pending("profile_search_receipt_integrity")
    return routes, receipts


def _require_profile_search_call(
    route: SearchRouteAuthorization,
    calls: tuple[tuple[Any, ...], ...],
) -> tuple[Any, ...]:
    if len(calls) != 1:
        raise _search_route_consumption_integrity()
    values = calls[0]
    if (
        len(values) != 19
        or values[1:12]
        != (
            str(route.request_id),
            str(route.attempt_id),
            str(route.route_authorization_id),
            str(route.budget_reservation_id),
            route.purpose,
            route.provider,
            route.model,
            None,
            route.request_commitment.key_id,
            route.request_commitment.value_b64,
            route.purpose,
        )
        or values[13] != 1
    ):
        raise _search_route_consumption_integrity()
    try:
        if str(UUID(values[0])) != values[0]:
            raise ValueError("noncanonical call")
    except (ValueError, TypeError, AttributeError):
        raise _search_route_consumption_integrity() from None
    return values


def require_profile_search_graph_integrity_in_transaction(db: UnitOfWorkProtocol) -> None:
    """Diagnose source corruption without rejecting healthy retained target routes."""
    _profile_search_graph(db)


def require_profile_search_cleanup_complete_in_transaction(
    db: UnitOfWorkProtocol,
    *,
    profile_id: UUID,
) -> None:
    if type(profile_id) is not UUID:
        raise TypeError("profile id must be an exact UUID")
    routes, _receipts = _profile_search_graph(db)
    if any(route.subject_id == profile_id for route in routes.values()):
        raise _profile_search_pending("profile_search_evidence_retained")


def destroy_profile_search_evidence_in_transaction(
    db: UnitOfWorkProtocol,
    *,
    subject_id: UUID,
    now: datetime,
) -> tuple[UUID, ...]:
    """Delete exact profile evidence only after authentic provider finalization."""
    if type(subject_id) is not UUID:
        raise TypeError("search route subject_id must be an exact UUID")
    now = _trusted_route_boundary_now(now)
    routes, receipts = _profile_search_graph(db)
    target_ids = {key for key, route in routes.items() if route.subject_id == subject_id}
    consumed_ids: set[UUID] = set()
    for route_id in sorted(target_ids, key=str):
        route = routes[route_id]
        calls = _search_route_provider_calls(db, route)
        if not calls:
            classification = _release_proven_unsent_search_route_budget_in_transaction(
                db, route, now
            )
            if classification != "unconsumed":
                raise _search_route_consumption_integrity()
            continue
        values = _require_profile_search_call(route, calls)
        _require_exact_search_route_consume_marker(route, _search_route_consume_markers(db, route))
        if (
            values[12] not in {"succeeded", "failed", "cancelled", "ambiguous"}
            or values[14] != "finished"
        ):
            raise _search_route_cleanup_integrity()
        try:
            parse_utc_storage(values[15])
        except (TypeError, ValueError):
            raise _search_route_cleanup_integrity() from None
        reservation = db.exec_driver_sql(
            "SELECT request_id,attempt_id,provider,model,category,pricing_version,"
            "state,transport_phase,settled_at,reconciled_at FROM budget_reservations WHERE id=?",
            (str(route.budget_reservation_id),),
        ).fetchone()
        if reservation is None or tuple(reservation[:6]) != (
            str(route.request_id),
            str(route.attempt_id),
            route.provider,
            route.model,
            route.purpose,
            route.pricing_version,
        ):
            raise _search_route_cleanup_integrity()
        if reservation[6] not in {"released", "settled"} or reservation[7] != "finished":
            raise _search_route_cleanup_integrity()
        try:
            parse_utc_storage(reservation[9])
            if reservation[6] == "settled":
                parse_utc_storage(reservation[8])
        except (TypeError, ValueError):
            raise _search_route_cleanup_integrity() from None
        consumed_ids.add(route_id)

    for key, route_ids in receipts.items():
        if target_ids.intersection(route_ids):
            if not set(route_ids).issubset(target_ids):
                raise _profile_search_pending("profile_search_receipt_integrity")
            deleted = db.exec_driver_sql("DELETE FROM runtime_settings WHERE key=?", (key,))
            if deleted.rowcount != 1:
                raise _search_route_cleanup_integrity()
    for route_id in sorted(target_ids, key=str):
        route = routes[route_id]
        if route_id in consumed_ids:
            deleted = db.exec_driver_sql(
                "DELETE FROM idempotency_receipts WHERE operation='search.route.consume' "
                "AND scope=? AND idempotency_key=? AND state='consumed'",
                (str(route_id), str(route.attempt_id)),
            )
            if deleted.rowcount != 1:
                raise _search_route_consumption_integrity()
        deleted = db.exec_driver_sql(
            "DELETE FROM runtime_settings WHERE key=?",
            (SqlSearchRouteAuthorizations._key(route_id),),
        )
        if deleted.rowcount != 1:
            raise _search_route_cleanup_integrity()
    return tuple(sorted(target_ids, key=str))


class StaticSearchPolicyVersion:
    def __init__(self, version: str) -> None:
        if type(version) is not str or not 1 <= len(version) <= 128:
            raise ValueError("search policy version required")
        self._version = version

    def current_policy_version(self) -> str:
        return self._version


class SqlSearchRouteAuthoritativePrerequisites:
    """Immediate-before-I/O revalidation for one controlled search route."""

    def __init__(
        self,
        *,
        provider_reviews: SearchCurrentProviderReviewsPort,
        citation_compliance: SearchCitationCompliancePort,
        privacy_authority: SearchPrivacyAuthorityPort,
        policy_versions: SearchPolicyVersionPort,
    ) -> None:
        self._provider_reviews = provider_reviews
        self._citation_compliance = citation_compliance
        self._privacy_authority = privacy_authority
        self._policy_versions = policy_versions

    async def require_current_in_uow(
        self,
        uow: SearchRouteUnitOfWorkPort,
        route_authorization: SearchRouteAuthorization,
        now: datetime,
    ) -> None:
        await self._require_current_in_uow(
            uow,
            route_authorization,
            now,
            budget_transport_phases=("not_claimed",),
        )

    async def require_current_for_dispatch_in_uow(
        self,
        uow: SearchRouteUnitOfWorkPort,
        route_authorization: SearchRouteAuthorization,
        now: datetime,
    ) -> None:
        await self._require_current_in_uow(
            uow,
            route_authorization,
            now,
            budget_transport_phases=("claim_begun",),
        )

    async def _require_current_in_uow(
        self,
        uow: SearchRouteUnitOfWorkPort,
        route_authorization: SearchRouteAuthorization,
        now: datetime,
        *,
        budget_transport_phases: tuple[str, ...],
    ) -> None:
        route = route_authorization
        boundary_now = _trusted_route_boundary_now(now)
        self._privacy_authority.require_open()
        if self._privacy_authority.current_generation != route.privacy_generation:
            raise PermissionError("search_route_privacy_generation_stale")
        policy_version = self._policy_versions.current_policy_version()
        if policy_version != route.policy_version:
            raise PermissionError("search_route_policy_version_stale")

        def require_sql(db: UnitOfWorkProtocol) -> None:
            self._require_subject_authority(db, route)
            self._require_consent_receipt(db, route, boundary_now)
            self._require_provider_review(db, route, boundary_now)
            self._require_budget_reservation(
                db,
                route,
                boundary_now,
                transport_phases=budget_transport_phases,
            )

        await uow.run_sync(require_sql)
        citation = self._citation_compliance.require_current(
            route.provider,
            route.purpose,
            boundary_now,
        )
        if getattr(citation, "review_version", None) != route.citation_review_version:
            raise PermissionError("search_route_citation_review_stale")

    @staticmethod
    def _require_subject_authority(
        db: UnitOfWorkProtocol,
        route: SearchRouteAuthorization,
    ) -> None:
        row = db.exec_driver_sql(
            "SELECT household_id,profile_class,active,authority_generation,"
            "current_consent_receipt_ids,revoked_at FROM subjects WHERE id=?",
            (str(route.subject_id),),
        ).fetchone()
        if row is None:
            raise PermissionError("search_route_subject_authority_stale")
        household_id, profile_class, active, authority_generation, _, revoked_at = tuple(row)
        if (
            household_id != str(route.household_id)
            or profile_class not in {"owner", "adult"}
            or int(active) != 1
            or int(authority_generation) != route.subject_authority_generation
            or revoked_at is not None
        ):
            raise PermissionError("search_route_subject_authority_stale")

    @staticmethod
    def _require_consent_receipt(
        db: UnitOfWorkProtocol,
        route: SearchRouteAuthorization,
        now: datetime,
    ) -> None:
        subject_row = db.exec_driver_sql(
            "SELECT current_consent_receipt_ids FROM subjects WHERE id=? AND household_id=?",
            (str(route.subject_id), str(route.household_id)),
        ).fetchone()
        if subject_row is None:
            raise PermissionError("search_route_consent_stale")
        current_ids = _parse_current_consent_receipt_ids(subject_row[0])
        if route.consent_receipt_id not in current_ids:
            raise PermissionError("search_route_consent_stale")
        receipt = db.exec_driver_sql(
            "SELECT household_id,subject_id,actor_id,guardian_id,guardian_generation,"
            "purpose,granted,created_at,expires_at FROM consent_receipts WHERE id=?",
            (str(route.consent_receipt_id),),
        ).fetchone()
        if receipt is None:
            raise PermissionError("search_route_consent_stale")
        (
            household_id,
            subject_id,
            actor_id,
            guardian_id,
            guardian_generation,
            purpose,
            granted,
            created_at_raw,
            expires_at_raw,
        ) = tuple(receipt)
        try:
            created_at = parse_utc_storage(created_at_raw)
            expires_at = None if expires_at_raw is None else parse_utc_storage(expires_at_raw)
        except (TypeError, ValueError):
            raise PermissionError("search_route_consent_stale") from None
        if (
            household_id != str(route.household_id)
            or subject_id != str(route.subject_id)
            or actor_id != str(route.subject_id)
            or guardian_id is not None
            or guardian_generation is not None
            or purpose != ConsentPurpose.WEB_SEARCH.value
            or int(granted) != 1
            or created_at > now
            or (expires_at is not None and expires_at <= now)
        ):
            raise PermissionError("search_route_consent_stale")
        generation = db.exec_driver_sql(
            "SELECT count(*) FROM consent_receipts WHERE household_id=? AND subject_id=? "
            "AND purpose=? AND created_at<=?",
            (
                str(route.household_id),
                str(route.subject_id),
                ConsentPurpose.WEB_SEARCH.value,
                created_at_raw,
            ),
        ).fetchone()
        if generation is None or int(generation[0]) != route.consent_generation:
            raise PermissionError("search_route_consent_stale")

    def _require_provider_review(
        self,
        db: UnitOfWorkProtocol,
        route: SearchRouteAuthorization,
        now: datetime,
    ) -> None:
        review = self._provider_reviews.require_current(
            db,
            route.provider,
            route.model,
            route.purpose,
            now,
        )
        if str(getattr(review, "review_version", "")) != route.provider_review_version:
            raise PermissionError("search_route_provider_review_stale")

    @staticmethod
    def _require_budget_reservation(
        db: UnitOfWorkProtocol,
        route: SearchRouteAuthorization,
        now: datetime,
        *,
        transport_phases: tuple[str, ...] = ("not_claimed",),
    ) -> None:
        row = db.exec_driver_sql(
            "SELECT request_id,attempt_id,provider,model,category,pricing_version,"
            "outcome,state,gateway_ordering_version,transport_phase,expires_at,"
            "usage_ceiling_json,price_snapshot_json,charged_micros_sgd,settled_at "
            "FROM budget_reservations WHERE id=?",
            (str(route.budget_reservation_id),),
        ).fetchone()
        if row is None or not _budget_row_matches_route(
            row,
            route,
            transport_phases=transport_phases,
        ):
            raise PermissionError("search_route_budget_binding_mismatch")
        values: tuple[Any, ...] = tuple(cast(Any, row))
        try:
            budget_expires_at = parse_utc_storage(values[10])
            usage = parse_usage_units_json(values[11])
        except (TypeError, ValueError, PermissionError):
            raise PermissionError("search_route_budget_binding_mismatch") from None
        if (
            budget_expires_at <= now
            or not isinstance(usage, WebSearchUsageUnits)
            or usage.web_search_calls != 1
            or values[12] is None
            or values[13] is not None
            or values[14] is not None
        ):
            raise PermissionError("search_route_budget_binding_mismatch")


class _RouteStatusWriter(Protocol):
    def bind_route_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        expected_revision: int,
        ownership: SearchStatusMutationPermit,
        route_authorization_id: UUID,
        budget_reservation_id: UUID,
        issued_at: datetime,
    ) -> int: ...

    def verify_bound_route_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        resulting_revision: int,
        route_authorization_id: UUID,
        budget_reservation_id: UUID,
        issued_at: datetime,
    ) -> None: ...


def _require_issued_route_source_in_uow(
    db: UnitOfWorkProtocol,
    route_id: UUID,
) -> SearchRouteAuthorization:
    row = db.exec_driver_sql(
        "SELECT value_json FROM runtime_settings WHERE key=?",
        (SqlSearchRouteAuthorizations._key(route_id),),
    ).fetchone()
    if row is None:
        raise PermissionError("unknown_search_route_authorization")
    route = _parse_persisted_search_route(row[0])
    if route.route_authorization_id != route_id:
        raise PermissionError("search_route_authorization_conflict")
    return route


def _insert_issued_route_source_in_uow(
    db: UnitOfWorkProtocol,
    route: SearchRouteAuthorization,
) -> None:
    if type(route) is not SearchRouteAuthorization:
        raise TypeError("route must be an exact SearchRouteAuthorization")
    route_key = SqlSearchRouteAuthorizations._key(route.route_authorization_id)
    route_raw = canonical_bytes(route).decode("utf-8")
    if _parse_persisted_search_route(route_raw) != route:
        raise PermissionError("search_route_authorization_conflict")
    existing = db.exec_driver_sql(
        "SELECT value_json FROM runtime_settings WHERE key=?",
        (route_key,),
    ).fetchone()
    if existing is not None:
        raise PermissionError("search_route_authorization_conflict")
    budget = db.exec_driver_sql(
        "SELECT request_id,attempt_id,provider,model,category,pricing_version,"
        "outcome,state,gateway_ordering_version,transport_phase "
        "FROM budget_reservations WHERE id=?",
        (str(route.budget_reservation_id),),
    ).fetchone()
    if budget is None or not _budget_row_matches_route(budget, route):
        raise PermissionError("search_route_budget_attempt_mismatch")
    inserted = db.exec_driver_sql(
        "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
        (route_key, route_raw, utc_storage(route.issued_at)),
    )
    if inserted.rowcount != 1:
        raise RuntimeError("search route persistence lost ownership")


def _require_route_input(
    route: SearchRouteAuthorization,
    *,
    key: SearchOperationKey,
    expected_revision: int,
    ownership: SearchStatusMutationPermit,
) -> None:
    if (
        type(route) is not SearchRouteAuthorization
        or type(ownership) is not SearchStatusMutationPermit
        or type(key) is not SearchOperationKey
        or type(expected_revision) is not int
        or expected_revision < 0
        or ownership._key != key
        or ownership._expected_revision != expected_revision
        or ownership._event != "bind_route"
        or ownership._owner_kind != "body"
        or ownership._route_input != canonical_bytes(route)
        or ownership._reservation_input is not None
        or ownership._sources
        != _SourceIds(
            reservation_id=route.budget_reservation_id,
            route_authorization_id=route.route_authorization_id,
        )
        or route.household_id != key.household_id
        or route.turn_id != ownership._turn_id
        or route.session_id != ownership._context_session_id
    ):
        raise PermissionError("search_route_ownership_mismatch")
    _parse_persisted_search_route(ownership._route_input.decode("utf-8"))


class SqlSearchRouteAuthorizations:
    @staticmethod
    def _key(route_authorization_id: UUID) -> str:
        if type(route_authorization_id) is not UUID:
            raise TypeError("route_authorization_id must be an exact UUID")
        return f"{_ROUTE_PREFIX}{route_authorization_id}"

    async def persist_issued_in_uow(
        self,
        uow: SearchRouteUnitOfWorkPort,
        route: SearchRouteAuthorization,
        *,
        key: SearchOperationKey,
        expected_revision: int,
        ownership: SearchStatusMutationPermit,
        status: _WorkerFacet,
        status_repository: _RouteStatusWriter,
    ) -> None:
        if type(route) is not SearchRouteAuthorization:
            raise TypeError("route must be an exact SearchRouteAuthorization")

        def persist(db: UnitOfWorkProtocol) -> None:
            status.claim(ownership, db)
            _require_route_input(
                route,
                key=key,
                expected_revision=expected_revision,
                ownership=ownership,
            )
            _insert_issued_route_source_in_uow(db, route)
            status_repository.bind_route_in_uow(
                db,
                key=key,
                expected_revision=expected_revision,
                ownership=ownership,
                route_authorization_id=route.route_authorization_id,
                budget_reservation_id=route.budget_reservation_id,
                issued_at=route.issued_at.astimezone(UTC),
            )

        await uow.run_sync(persist)

    async def require_issued_in_uow(
        self,
        uow: SearchRouteUnitOfWorkPort,
        route_authorization_id: UUID,
    ) -> SearchRouteAuthorization:
        def require(db: UnitOfWorkProtocol) -> SearchRouteAuthorization:
            return _require_issued_route_source_in_uow(db, route_authorization_id)

        return await uow.run_sync(require)

    async def require_unconsumed_in_uow(
        self,
        uow: SearchRouteUnitOfWorkPort,
        route: SearchRouteAuthorization,
    ) -> None:
        def require(db: UnitOfWorkProtocol) -> None:
            consumed = db.exec_driver_sql(
                "SELECT 1 FROM idempotency_receipts WHERE operation='search.route.consume' "
                "AND scope=? AND idempotency_key=?",
                (str(route.route_authorization_id), str(route.attempt_id)),
            ).fetchone()
            if consumed is not None:
                raise PermissionError("search_route_authorization_consumed")

        await uow.run_sync(require)

    async def consume_once_in_uow(
        self,
        uow: SearchRouteUnitOfWorkPort,
        route_authorization_id: UUID,
        now: datetime,
    ) -> SearchRouteAuthorization:
        route, _ = await self.consume_for_adapter_in_uow(uow, route_authorization_id, now)
        return route

    async def consume_for_adapter_in_uow(
        self,
        uow: SearchRouteUnitOfWorkPort,
        route_authorization_id: UUID,
        now: datetime,
    ) -> tuple[SearchRouteAuthorization, SearchRouteConsumptionClaim]:
        boundary_now = _trusted_route_boundary_now(now)
        consumption_receipt_id = uuid4()
        provider_call_id = uuid4()

        def consume(
            db: UnitOfWorkProtocol,
        ) -> tuple[
            SearchRouteAuthorization,
            SearchRouteConsumptionClaim,
        ]:
            key = self._key(route_authorization_id)
            row = db.exec_driver_sql(
                "SELECT value_json FROM runtime_settings WHERE key=?",
                (key,),
            ).fetchone()
            if row is None:
                raise PermissionError("unknown_search_route_authorization")
            route = _parse_persisted_search_route(row[0])
            route_issued = route.issued_at.astimezone(UTC)
            route_expires = route.expires_at.astimezone(UTC)
            if boundary_now < route_issued:
                raise RuntimeError("search route authorization clock moved backwards")
            if boundary_now >= route_expires:
                raise PermissionError("expired_search_route_authorization")
            mode = derive_search_route_adapter_mode(route)
            consumed = db.exec_driver_sql(
                "SELECT 1 FROM idempotency_receipts WHERE operation='search.route.consume' "
                "AND scope=? AND idempotency_key=?",
                (str(route.route_authorization_id), str(route.attempt_id)),
            ).fetchone()
            if consumed is not None:
                raise PermissionError("search_route_authorization_consumed")
            budget = db.exec_driver_sql(
                "SELECT request_id,attempt_id,provider,model,category,pricing_version,"
                "outcome,state,gateway_ordering_version,transport_phase "
                "FROM budget_reservations WHERE id=?",
                (str(route.budget_reservation_id),),
            ).fetchone()
            if budget is None or not _budget_row_matches_route(budget, route):
                raise PermissionError("search_route_budget_attempt_mismatch")
            consumed_insert = db.exec_driver_sql(
                "INSERT INTO idempotency_receipts"
                "(id,operation,scope,idempotency_key,state,first_seen_at,last_seen_at,expires_at) "
                "VALUES(?,?,?,?,?,?,?,?) "
                "ON CONFLICT(operation,scope,idempotency_key) DO NOTHING",
                (
                    str(consumption_receipt_id),
                    "search.route.consume",
                    str(route.route_authorization_id),
                    str(route.attempt_id),
                    "consumed",
                    utc_storage(boundary_now),
                    utc_storage(boundary_now),
                    utc_storage(route.expires_at),
                ),
            )
            if consumed_insert.rowcount != 1:
                raise PermissionError("search_route_authorization_consumed")
            claimed = db.exec_driver_sql(
                "UPDATE budget_reservations SET transport_phase='claim_begun' "
                "WHERE id=? AND request_id=? AND attempt_id=? AND provider=? AND model=? "
                "AND category=? AND pricing_version=? AND outcome IN "
                "('allow','allow_soft_warning') AND state='reserved' "
                "AND gateway_ordering_version=1 AND transport_phase='not_claimed' "
                "AND expires_at>?",
                (
                    str(route.budget_reservation_id),
                    str(route.request_id),
                    str(route.attempt_id),
                    route.provider,
                    route.model,
                    "web_search",
                    route.pricing_version,
                    utc_storage(boundary_now),
                ),
            )
            if claimed.rowcount != 1:
                raise PermissionError("search_route_budget_claim_conflict")
            call_insert = db.exec_driver_sql(
                "INSERT INTO provider_calls "
                "(id,request_id,attempt_id,authorization_id,budget_reservation_id,purpose,"
                "provider,model,redaction_receipt_id,request_hmac_key_id,request_hmac_b64,"
                "category,outcome,gateway_ordering_version,transport_phase,started_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,1,'claim_begun',?)",
                (
                    str(provider_call_id),
                    str(route.request_id),
                    str(route.attempt_id),
                    str(route.route_authorization_id),
                    str(route.budget_reservation_id),
                    route.purpose,
                    route.provider,
                    route.model,
                    None,
                    route.request_commitment.key_id,
                    route.request_commitment.value_b64,
                    "web_search",
                    "started",
                    utc_storage(boundary_now),
                ),
            )
            if call_insert.rowcount != 1:
                raise PermissionError("search_provider_call_claim_conflict")
            return route, SearchRouteConsumptionClaim(
                schema_version="1.0",
                route_authorization_id=route.route_authorization_id,
                consumption_receipt_id=consumption_receipt_id,
                provider_call_id=provider_call_id,
                request_id=route.request_id,
                attempt_id=route.attempt_id,
                budget_reservation_id=route.budget_reservation_id,
                mode=mode,
                experimental_parent_capability_id=route.experimental_parent_capability_id,
                pass_number=route.pass_number,
                consumed_at=boundary_now,
                expires_at=route.expires_at,
            )

        try:
            return await uow.run_sync(consume)
        except IntegrityError:
            raise PermissionError("search_provider_call_claim_conflict") from None

    async def invalidate_subject_purpose_in_uow(
        self,
        uow: SearchRouteUnitOfWorkPort,
        subject_id: UUID,
        purpose: str,
        now: datetime,
    ) -> tuple[UUID, ...]:
        if purpose != "web_search":
            raise ValueError("search revoker received wrong purpose")
        if type(subject_id) is not UUID:
            raise TypeError("subject_id must be an exact UUID")
        if now.tzinfo is None or now.utcoffset() is None:
            raise TypeError("now must be timezone-aware")

        def invalidate(db: UnitOfWorkProtocol) -> tuple[UUID, ...]:
            return release_and_delete_proven_unsent_search_routes_in_transaction(
                db,
                subject_id=subject_id,
                purpose=purpose,
                now=now,
            )

        return await uow.run_sync(invalidate)


class SearchRouteAdapterAuthorizer:
    def __init__(
        self,
        *,
        uow_factory: Callable[[], Any],
        routes: SqlSearchRouteAuthorizations,
        prerequisites: SearchRouteAuthoritativePrerequisitesPort,
        clock: Callable[[], datetime],
    ) -> None:
        self._uow_factory = uow_factory
        self._routes = routes
        self._prerequisites = prerequisites
        self._clock = clock

    async def authorize(
        self,
        *,
        route_authorization_id: UUID,
        turn_id: UUID,
        query_fragment: str,
        locale: Literal["en", "hi", "hinglish"],
        freshness_need: FreshnessNeed,
        result_cap: int,
        pass_number: int,
    ) -> SanitizedSearchRequest:
        now = _trusted_route_boundary_now(self._clock())
        async with self._uow_factory() as uow:
            route = await self._routes.require_issued_in_uow(uow, route_authorization_id)
            mode = derive_search_route_adapter_mode(route)
            if route.turn_id != turn_id:
                raise PermissionError("search_route_turn_mismatch")
            if pass_number != route.pass_number or result_cap > route.source_cap:
                raise PermissionError("search_route_pass_or_source_cap_mismatch")
            await self._routes.require_unconsumed_in_uow(uow, route)
            await self._prerequisites.require_current_in_uow(uow, route, now)
            _, consumption = await self._routes.consume_for_adapter_in_uow(
                uow,
                route_authorization_id,
                now,
            )
            request = SanitizedSearchRequest(
                schema_version="1.0",
                turn_id=turn_id,
                query_fragment=query_fragment,
                locale=locale,
                freshness_need=freshness_need,
                result_cap=result_cap,
                mode=mode,
                experimental_parent_capability_id=route.experimental_parent_capability_id,
                pass_number=pass_number,
                route_authorization_id=route_authorization_id,
                route_consumption=consumption,
            )
            await uow.commit()
            return request


class SearchRouteConsentRevocationHandler:
    def __init__(
        self,
        routes: SqlSearchRouteAuthorizations,
        effects: SearchRouteRevocationAfterCommitPort,
    ) -> None:
        self._routes = routes
        self._effects = effects

    async def apply_in_uow(
        self,
        uow: IdentityUnitOfWork,
        receipt: ConsentReceipt,
        auth: AuthContext,
        now: datetime,
        *,
        replaced_receipt_id: UUID,
    ) -> None:
        del auth, replaced_receipt_id
        purpose = receipt.purpose.value
        revoked = await self._routes.invalidate_subject_purpose_in_uow(
            uow,
            receipt.subject_id,
            purpose,
            now,
        )
        await self._effects.schedule_after_commit(
            uow,
            event_id=receipt.id,
            subject_id=receipt.subject_id,
            purpose=purpose,
            revoked_route_authorization_ids=revoked,
            now=now,
        )
