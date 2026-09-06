from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID, uuid4

import httpx
import pytest
from tuntun_contracts.search import CitationInspection
from tuntun_core.api.app import create_app
from tuntun_core.api.dependencies import SimulatedGuestAppDependencies

TURN_ID = UUID("aaaaaaaa-0000-4000-8000-000000000101")
CITATION_ID = "citation_opaque_0000000000000001"
NOW = datetime(2026, 9, 6, 12, 0, tzinfo=UTC)


class _SessionManager:
    async def open(self, *_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("citation inspection must not open a session")

    async def end_context_session(self, _context_session_id: UUID) -> bool:
        raise AssertionError("citation inspection must not end a session")


class _Workflow:
    async def run(self, _turn: Any) -> Any:
        raise AssertionError("citation inspection must not run a conversation turn")


class _Readiness:
    def require_ready(self) -> None:
        raise AssertionError("citation inspection has its own ephemeral authority")


class _InspectionPort:
    def __init__(self, result: CitationInspection | object) -> None:
        self.result = result
        self.calls: list[tuple[str, UUID, UUID]] = []
        self.error: Exception | None = None

    async def inspect(
        self,
        citation_id: str,
        turn_id: UUID,
        session_id: UUID,
    ) -> CitationInspection:
        self.calls.append((citation_id, turn_id, session_id))
        if self.error is not None:
            raise self.error
        return self.result  # type: ignore[return-value]


def _inspection(
    *,
    status: Literal["validated_copy_only", "rejected_copy_only"] = "validated_copy_only",
) -> CitationInspection:
    return CitationInspection(
        schema_version="1.0",
        citation_id=CITATION_ID,
        status=status,
        display_url="https://public.example.test/source",
        inspected_at=NOW,
        expires_at=NOW + timedelta(minutes=5),
    )


def _dependencies(
    inspection: _InspectionPort | None,
) -> SimulatedGuestAppDependencies:
    return SimulatedGuestAppDependencies(
        session_manager=_SessionManager(),
        workflow=_Workflow(),
        household_id=uuid4(),
        device_id=uuid4(),
        loopback_host="127.0.0.1",
        readiness_dependencies=(_Readiness(),),
        citation_inspection=inspection,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ("validated_copy_only", "rejected_copy_only"))
async def test_citation_inspection_is_local_copy_only_and_session_bound(
    status: Literal["validated_copy_only", "rejected_copy_only"],
) -> None:
    inspection = _InspectionPort(_inspection(status=status))
    dependencies = _dependencies(inspection)
    transport = httpx.ASGITransport(
        app=create_app(dependencies),
        client=("127.0.0.1", 42_000),
    )

    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get(
            f"/citations/{CITATION_ID}/inspect",
            params={"turn_id": str(TURN_ID)},
        )

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers.get("location") is None
    assert response.headers.get("set-cookie") is None
    body = response.json()
    assert body["schema_version"] == "1.0"
    assert body["citation_id"] == CITATION_ID
    assert body["status"] == status
    assert body["display_url"] == "https://public.example.test/source"
    assert "remote_href" not in body
    assert "href" not in body
    assert "open" not in body
    assert inspection.calls == [(CITATION_ID, TURN_ID, dependencies.context_session_id)]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "path",
    (
        f"/citations/{CITATION_ID}/inspect?turn_id={TURN_ID}&session_id={uuid4()}",
        f"/citations/short/inspect?turn_id={TURN_ID}",
        f"/citations/{CITATION_ID}/inspect?turn_id={str(TURN_ID).upper()}",
    ),
)
async def test_citation_inspection_rejects_unregistered_or_noncanonical_authority(
    path: str,
) -> None:
    inspection = _InspectionPort(_inspection())
    transport = httpx.ASGITransport(
        app=create_app(_dependencies(inspection)),
        client=("127.0.0.1", 42_000),
    )

    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get(path)

    assert response.status_code == 422
    assert response.json() == {"status": "invalid"}
    assert response.headers["Cache-Control"] == "no-store"
    assert inspection.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ("wrong_result", "private_error"))
async def test_citation_inspection_fails_closed_without_leaking_internal_detail(
    failure: str,
) -> None:
    inspection = _InspectionPort(object())
    if failure == "private_error":
        inspection.error = RuntimeError("private-citation-registry-sentinel")
    dependencies = _dependencies(inspection)
    transport = httpx.ASGITransport(
        app=create_app(dependencies),
        client=("127.0.0.1", 42_000),
    )

    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get(
            f"/citations/{CITATION_ID}/inspect",
            params={"turn_id": str(TURN_ID)},
        )

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}
    assert response.headers["Cache-Control"] == "no-store"
    assert "private-citation-registry-sentinel" not in response.text


@pytest.mark.asyncio
async def test_citation_route_is_absent_when_inspection_capability_is_not_composed() -> None:
    transport = httpx.ASGITransport(
        app=create_app(_dependencies(None)),
        client=("127.0.0.1", 42_000),
    )

    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get(
            f"/citations/{CITATION_ID}/inspect",
            params={"turn_id": str(TURN_ID)},
        )

    assert response.status_code == 404
    assert response.headers["Cache-Control"] == "no-store"
