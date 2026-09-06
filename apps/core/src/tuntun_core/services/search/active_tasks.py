from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Protocol, cast
from uuid import UUID

from tuntun_contracts.search import (
    SanitizedSearchRequest,
    SearchFirstPassResult,
    SearchRouteAuthorization,
)

_WEB_SEARCH_PURPOSE = "web_search"


class SearchFirstPassAdapterPort(Protocol):
    provider: str
    model: str

    async def search(self, request: SanitizedSearchRequest) -> SearchFirstPassResult: ...


class SearchRouteLookupPort(Protocol):
    async def require_route_for_request(
        self,
        request: SanitizedSearchRequest,
    ) -> SearchRouteAuthorization: ...


@dataclass(frozen=True, slots=True)
class _TrackedFirstPassTask:
    owner: SearchFirstPassTaskCanceller
    key: tuple[UUID, str]
    task: asyncio.Task[object]

    def close(self) -> None:
        self.owner.discard(self.key, self.task)


class SearchFirstPassTaskCanceller:
    """Track live local first-pass tasks by route subject/purpose for revocation."""

    def __init__(self) -> None:
        self._tasks: dict[tuple[UUID, str], set[asyncio.Task[object]]] = {}

    def track(
        self,
        *,
        subject_id: UUID,
        purpose: str,
        task: asyncio.Task[object],
    ) -> _TrackedFirstPassTask:
        key = (_require_subject_id(subject_id), _require_purpose(purpose))
        if type(task) is not asyncio.Task:
            raise TypeError("search active task must be an exact asyncio Task")
        self._tasks.setdefault(key, set()).add(task)
        return _TrackedFirstPassTask(self, key, task)

    def discard(self, key: tuple[UUID, str], task: asyncio.Task[object]) -> None:
        tasks = self._tasks.get(key)
        if tasks is None:
            return
        tasks.discard(task)
        if not tasks:
            self._tasks.pop(key, None)

    def cancel_subject(self, subject_id: UUID, purpose: str) -> int:
        key = (_require_subject_id(subject_id), _require_purpose(purpose))
        cancelled = 0
        for task in tuple(self._tasks.get(key, ())):
            if not task.done() and task.cancel():
                cancelled += 1
        return cancelled


class ActiveTaskTrackedSearchAdapter:
    """Register each controlled first-pass provider task while it is locally in flight."""

    def __init__(
        self,
        *,
        adapter: SearchFirstPassAdapterPort,
        routes: SearchRouteLookupPort,
        active_tasks: SearchFirstPassTaskCanceller,
    ) -> None:
        if not callable(getattr(adapter, "search", None)):
            raise TypeError("search first-pass adapter required")
        if not callable(getattr(routes, "require_route_for_request", None)):
            raise TypeError("search route lookup required")
        if type(active_tasks) is not SearchFirstPassTaskCanceller:
            raise TypeError("exact search first-pass task canceller required")
        self._adapter = adapter
        self._routes = routes
        self._active_tasks = active_tasks
        self.provider = adapter.provider
        self.model = adapter.model

    async def search(self, request: SanitizedSearchRequest) -> SearchFirstPassResult:
        if type(request) is not SanitizedSearchRequest:
            raise TypeError("exact sanitized search request required")
        route = await self._routes.require_route_for_request(request)
        _require_route_matches_request(route, request, self.provider, self.model)
        current_task = asyncio.current_task()
        if current_task is None:
            return await self._adapter.search(request)
        tracked = self._active_tasks.track(
            subject_id=route.subject_id,
            purpose=route.purpose,
            task=cast(asyncio.Task[object], current_task),
        )
        try:
            return await self._adapter.search(request)
        finally:
            tracked.close()


def _require_subject_id(value: UUID) -> UUID:
    if type(value) is not UUID or value.int == 0:
        raise TypeError("search active task subject id invalid")
    return value


def _require_purpose(value: str) -> str:
    if value != _WEB_SEARCH_PURPOSE:
        raise ValueError("search active task cancellation requires web_search purpose")
    return value


def _require_route_matches_request(
    route: SearchRouteAuthorization,
    request: SanitizedSearchRequest,
    provider: str,
    model: str,
) -> None:
    if type(route) is not SearchRouteAuthorization:
        raise TypeError("exact search route authorization required")
    if (
        route.route_authorization_id != request.route_authorization_id
        or route.turn_id != request.turn_id
        or route.pass_number != request.pass_number
        or route.experimental_parent_capability_id != request.experimental_parent_capability_id
        or route.purpose != _WEB_SEARCH_PURPOSE
        or route.provider != provider
        or route.model != model
    ):
        raise PermissionError("search_active_task_route_mismatch")


__all__ = (
    "ActiveTaskTrackedSearchAdapter",
    "SearchFirstPassAdapterPort",
    "SearchFirstPassTaskCanceller",
    "SearchRouteLookupPort",
)
