from __future__ import annotations

import hmac
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol, TypeVar
from uuid import UUID, uuid4

from tuntun_contracts.base import ContractParseError, canonical_bytes, parse_contract_json
from tuntun_contracts.policy import AuthContext
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, ProfileClass
from tuntun_core.services.identity.consent import ConsentDenied
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_ROUTE_PREFIX = "search.route.authorization."
_T = TypeVar("_T")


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


class SearchRouteRevocationAfterCommitPort(Protocol):
    def schedule_after_commit(
        self,
        uow: SearchRouteUnitOfWorkPort,
        *,
        subject_id: UUID,
        purpose: str,
        revoked_route_authorization_ids: tuple[UUID, ...],
        now: datetime,
    ) -> None: ...


class SearchActiveTaskCancellationPort(Protocol):
    def cancel_subject_after_commit(self, subject_id: UUID, purpose: str) -> bool: ...


class SearchConservativeSettlementPort(Protocol):
    def settle_subject_after_commit(self, subject_id: UUID, purpose: str) -> None: ...


class NoopSearchRouteRevocationEffects:
    def schedule_after_commit(
        self,
        uow: SearchRouteUnitOfWorkPort,
        *,
        subject_id: UUID,
        purpose: str,
        revoked_route_authorization_ids: tuple[UUID, ...],
        now: datetime,
    ) -> None:
        del uow, subject_id, purpose, revoked_route_authorization_ids, now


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
        active_tasks: SearchActiveTaskCancellationPort,
        conservative_settlements: SearchConservativeSettlementPort,
        *,
        signal_name: str = "search_route_revocation",
    ) -> None:
        self._active_tasks = active_tasks
        self._settlements = conservative_settlements
        self._signal_name = signal_name

    def schedule_after_commit(
        self,
        uow: SearchRouteUnitOfWorkPort,
        *,
        subject_id: UUID,
        purpose: str,
        revoked_route_authorization_ids: tuple[UUID, ...],
        now: datetime,
    ) -> None:
        del now
        if purpose != ConsentPurpose.WEB_SEARCH.value:
            raise ValueError("search route revocation effects require web_search purpose")
        signal = getattr(uow, "signal_after_commit", None)
        if callable(signal):
            signal(self._signal_name)
        cancelled = self._active_tasks.cancel_subject_after_commit(subject_id, purpose)
        if cancelled and not revoked_route_authorization_ids:
            self._settlements.settle_subject_after_commit(subject_id, purpose)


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


def _trusted_route_boundary_now(now: datetime) -> datetime:
    if type(now) is not datetime or now.tzinfo is None or now.utcoffset() is None:
        raise TypeError("now must be timezone-aware")
    return now.astimezone(UTC)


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
    ) -> None:
        if type(route) is not SearchRouteAuthorization:
            raise TypeError("route must be an exact SearchRouteAuthorization")
        route_key = self._key(route.route_authorization_id)
        route_raw = canonical_bytes(route).decode("utf-8")

        def persist(db: UnitOfWorkProtocol) -> None:
            existing = db.exec_driver_sql(
                "SELECT value_json FROM runtime_settings WHERE key=?",
                (route_key,),
            ).fetchone()
            if existing is not None:
                existing_raw = existing[0]
                if (
                    _parse_persisted_search_route(existing_raw) == route
                    and type(existing_raw) is str
                    and hmac.compare_digest(existing_raw, route_raw)
                ):
                    return
                raise PermissionError("search_route_authorization_conflict")
            budget = db.exec_driver_sql(
                "SELECT attempt_id FROM budget_reservations WHERE id=? AND state='reserved'",
                (str(route.budget_reservation_id),),
            ).fetchone()
            if budget is None or tuple(budget) != (str(route.attempt_id),):
                raise PermissionError("search_route_budget_attempt_mismatch")
            inserted = db.exec_driver_sql(
                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
                (
                    route_key,
                    route_raw,
                    utc_storage(route.issued_at),
                ),
            )
            if inserted.rowcount != 1:
                raise RuntimeError("search route persistence lost ownership")

        await uow.run_sync(persist)

    async def require_issued_in_uow(
        self,
        uow: SearchRouteUnitOfWorkPort,
        route_authorization_id: UUID,
    ) -> SearchRouteAuthorization:
        def require(db: UnitOfWorkProtocol) -> SearchRouteAuthorization:
            row = db.exec_driver_sql(
                "SELECT value_json FROM runtime_settings WHERE key=?",
                (self._key(route_authorization_id),),
            ).fetchone()
            if row is None:
                raise PermissionError("unknown_search_route_authorization")
            return _parse_persisted_search_route(row[0])

        return await uow.run_sync(require)

    async def consume_once_in_uow(
        self,
        uow: SearchRouteUnitOfWorkPort,
        route_authorization_id: UUID,
        now: datetime,
    ) -> SearchRouteAuthorization:
        boundary_now = _trusted_route_boundary_now(now)

        def consume(db: UnitOfWorkProtocol) -> SearchRouteAuthorization:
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
            budget = db.exec_driver_sql(
                "SELECT attempt_id FROM budget_reservations WHERE id=? AND state='reserved'",
                (str(route.budget_reservation_id),),
            ).fetchone()
            if budget is None or tuple(budget) != (str(route.attempt_id),):
                raise PermissionError("search_route_budget_attempt_mismatch")
            consumed = db.exec_driver_sql(
                "SELECT 1 FROM idempotency_receipts WHERE operation='search.route.consume' "
                "AND scope=? AND idempotency_key=?",
                (str(route.route_authorization_id), str(route.attempt_id)),
            ).fetchone()
            if consumed is not None:
                raise PermissionError("search_route_authorization_consumed")
            consumed_insert = db.exec_driver_sql(
                "INSERT INTO idempotency_receipts"
                "(id,operation,scope,idempotency_key,state,first_seen_at,last_seen_at,expires_at) "
                "VALUES(?,?,?,?,?,?,?,?) "
                "ON CONFLICT(operation,scope,idempotency_key) DO NOTHING",
                (
                    str(uuid4()),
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
            return route

        return await uow.run_sync(consume)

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
            rows = db.exec_driver_sql(
                "SELECT key,value_json FROM runtime_settings "
                "WHERE key LIKE 'search.route.authorization.%'"
            ).fetchall()
            revoked: list[UUID] = []
            for key, value_json in rows:
                route = _parse_persisted_search_route(value_json)
                if route.subject_id != subject_id:
                    continue
                consumed = db.exec_driver_sql(
                    "SELECT 1 FROM idempotency_receipts WHERE operation='search.route.consume' "
                    "AND scope=? AND idempotency_key=?",
                    (str(route.route_authorization_id), str(route.attempt_id)),
                ).fetchone()
                if consumed is not None:
                    continue
                deleted = db.exec_driver_sql("DELETE FROM runtime_settings WHERE key=?", (key,))
                if deleted.rowcount != 1:
                    raise RuntimeError("search route revocation lost ownership")
                revoked.append(route.route_authorization_id)
            return tuple(revoked)

        return await uow.run_sync(invalidate)


class SearchRouteConsentRevocationHandler:
    def __init__(
        self,
        routes: SqlSearchRouteAuthorizations,
        effects: SearchRouteRevocationAfterCommitPort | None = None,
    ) -> None:
        self._routes = routes
        self._effects = effects or NoopSearchRouteRevocationEffects()

    async def apply_in_uow(
        self,
        uow: IdentityUnitOfWork,
        receipt: ConsentReceipt,
        auth: AuthContext,
        now: datetime,
    ) -> None:
        del auth
        purpose = receipt.purpose.value
        revoked = await self._routes.invalidate_subject_purpose_in_uow(
            uow,
            receipt.subject_id,
            purpose,
            now,
        )
        self._effects.schedule_after_commit(
            uow,
            subject_id=receipt.subject_id,
            purpose=purpose,
            revoked_route_authorization_ids=revoked,
            now=now,
        )
