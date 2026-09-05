from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Any, Protocol, TypeVar
from uuid import UUID, uuid4

from tuntun_contracts.base import ContractParseError, canonical_bytes, parse_contract_json
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.domain.profile import ConsentPurpose, ProfileClass
from tuntun_core.services.identity.consent import ConsentDenied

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


class SqlResultPort(Protocol):
    rowcount: int

    def fetchone(self) -> tuple[Any, ...] | None: ...

    def fetchall(self) -> Sequence[tuple[Any, ...]]: ...


class DriverSqlPort(Protocol):
    def exec_driver_sql(
        self,
        sql: str,
        params: Sequence[object] = (),
    ) -> SqlResultPort: ...


class SearchRouteUnitOfWorkPort(Protocol):
    async def run_sync(self, fn: Callable[[DriverSqlPort], _T]) -> _T: ...


def _profile(value: ProfileClass | str) -> ProfileClass:
    return value if isinstance(value, ProfileClass) else ProfileClass(value)


class SearchConsentAuthorizer:
    _RESTRICTIVE_IDENTITY_STATES = frozenset(
        {"guest", "anonymous_restricted", "uncertain", "conflicting", "stale_profile"}
    )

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
            or identity_state in self._RESTRICTIVE_IDENTITY_STATES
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

        def persist(db: DriverSqlPort) -> None:
            budget = db.exec_driver_sql(
                "SELECT attempt_id FROM budget_reservations WHERE id=? AND state='reserved'",
                (str(route.budget_reservation_id),),
            ).fetchone()
            if budget != (str(route.attempt_id),):
                raise PermissionError("search_route_budget_attempt_mismatch")
            inserted = db.exec_driver_sql(
                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
                (
                    self._key(route.route_authorization_id),
                    canonical_bytes(route).decode("utf-8"),
                    route.issued_at.isoformat(),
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
        def require(db: DriverSqlPort) -> SearchRouteAuthorization:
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
        def consume(db: DriverSqlPort) -> SearchRouteAuthorization:
            key = self._key(route_authorization_id)
            row = db.exec_driver_sql(
                "SELECT value_json FROM runtime_settings WHERE key=?",
                (key,),
            ).fetchone()
            if row is None:
                raise PermissionError("unknown_search_route_authorization")
            route = _parse_persisted_search_route(row[0])
            budget = db.exec_driver_sql(
                "SELECT attempt_id FROM budget_reservations WHERE id=? AND state='reserved'",
                (str(route.budget_reservation_id),),
            ).fetchone()
            if budget != (str(route.attempt_id),):
                raise PermissionError("search_route_budget_attempt_mismatch")
            deleted = db.exec_driver_sql("DELETE FROM runtime_settings WHERE key=?", (key,))
            if deleted.rowcount != 1:
                raise PermissionError("search_route_consume_race")
            db.exec_driver_sql(
                "INSERT INTO idempotency_receipts"
                "(id,operation,scope,idempotency_key,state,first_seen_at,last_seen_at,expires_at) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (
                    str(uuid4()),
                    "search.route.consume",
                    str(route.route_authorization_id),
                    str(route.attempt_id),
                    "consumed",
                    now.isoformat(),
                    now.isoformat(),
                    route.expires_at.isoformat(),
                ),
            )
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

        def invalidate(db: DriverSqlPort) -> tuple[UUID, ...]:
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
    def __init__(self, routes: SqlSearchRouteAuthorizations) -> None:
        self._routes = routes

    async def apply_in_uow(
        self,
        uow: SearchRouteUnitOfWorkPort,
        receipt: ConsentReceiptPort,
        auth: object,
        now: datetime,
    ) -> None:
        del auth
        await self._routes.invalidate_subject_purpose_in_uow(
            uow,
            receipt.subject_id,
            receipt.purpose.value,
            now,
        )


class ConsentPurposeValuePort(Protocol):
    value: str


class ConsentReceiptPort(Protocol):
    subject_id: UUID
    purpose: ConsentPurposeValuePort
