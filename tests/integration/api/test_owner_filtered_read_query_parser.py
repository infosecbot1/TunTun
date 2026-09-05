from __future__ import annotations

from typing import Annotated

import httpx
import pytest
from fastapi import FastAPI, Query, Request
from tuntun_core.api.identity_memory_dtos import MemoryFilter
from tuntun_core.api.lifecycle_dtos import AuditFilter

try:
    from tuntun_core.api.owner_reads import require_exact_owner_filter_query
    from tuntun_core.api.routes.owner_reads import _AuditFilterQuery, _MemoryFilterQuery
except ImportError:
    pytest.skip(
        "authoritative owner filtered-read parser lives on integration head",
        allow_module_level=True,
    )

pytestmark = pytest.mark.asyncio


def _filtered_read_parser_app(
    delegated_audit: list[AuditFilter],
    delegated_memory: list[MemoryFilter],
) -> FastAPI:
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)

    async def audit(
        request: Request,
        query: Annotated[_AuditFilterQuery, Query()],
    ) -> dict[str, object]:
        parsed = await require_exact_owner_filter_query(request, query, AuditFilter)
        delegated_audit.append(parsed)
        return {
            "categories": list(parsed.categories),
            "outcomes": list(parsed.outcomes),
        }

    async def memories(
        request: Request,
        query: Annotated[_MemoryFilterQuery, Query()],
    ) -> dict[str, object]:
        parsed = await require_exact_owner_filter_query(request, query, MemoryFilter)
        delegated_memory.append(parsed)
        return {
            "consent_health": list(parsed.consent_health),
            "kinds": list(parsed.kinds),
            "sensitivity_bands": list(parsed.sensitivity_bands),
            "states": list(parsed.states),
        }

    app.add_api_route("/api/v1/audit", audit, methods=["GET"])
    app.add_api_route("/api/v1/memories", memories, methods=["GET"])
    return app


async def test_fastapi_filtered_read_parser_accepts_repeated_audit_arrays_and_rejects_comma_joined_form() -> None:
    delegated_audit: list[AuditFilter] = []
    delegated_memory: list[MemoryFilter] = []
    transport = httpx.ASGITransport(
        app=_filtered_read_parser_app(delegated_audit, delegated_memory),
        client=("127.0.0.1", 47_000),
    )

    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        accepted = await client.get(
            "/api/v1/audit",
            params=[
                ("categories", "auth"),
                ("categories", "download"),
                ("outcomes", "allowed"),
                ("outcomes", "redacted"),
            ],
        )
        rejected = await client.get("/api/v1/audit?categories=auth,download")

    assert accepted.status_code == 200
    assert accepted.json() == {
        "categories": ["auth", "download"],
        "outcomes": ["allowed", "redacted"],
    }
    assert delegated_audit == [
        AuditFilter(categories=("auth", "download"), outcomes=("allowed", "redacted"))
    ]
    assert rejected.status_code == 422
    assert delegated_audit == [
        AuditFilter(categories=("auth", "download"), outcomes=("allowed", "redacted"))
    ]
    assert delegated_memory == []


async def test_fastapi_filtered_read_parser_accepts_repeated_memory_arrays_and_rejects_comma_joined_form() -> None:
    delegated_audit: list[AuditFilter] = []
    delegated_memory: list[MemoryFilter] = []
    transport = httpx.ASGITransport(
        app=_filtered_read_parser_app(delegated_audit, delegated_memory),
        client=("127.0.0.1", 47_000),
    )

    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        accepted = await client.get(
            "/api/v1/memories",
            params=[
                ("kinds", "episodic"),
                ("kinds", "working"),
                ("states", "active"),
                ("states", "expired"),
                ("sensitivity_bands", "low"),
                ("sensitivity_bands", "personal"),
                ("consent_health", "current"),
                ("consent_health", "stale"),
            ],
        )
        rejected = await client.get("/api/v1/memories?kinds=episodic,working")

    assert accepted.status_code == 200
    assert accepted.json() == {
        "consent_health": ["current", "stale"],
        "kinds": ["episodic", "working"],
        "sensitivity_bands": ["low", "personal"],
        "states": ["active", "expired"],
    }
    assert delegated_memory == [
        MemoryFilter(
            consent_health=("current", "stale"),
            kinds=("episodic", "working"),
            sensitivity_bands=("low", "personal"),
            states=("active", "expired"),
        )
    ]
    assert rejected.status_code == 422
    assert delegated_audit == []
    assert delegated_memory == [
        MemoryFilter(
            consent_health=("current", "stale"),
            kinds=("episodic", "working"),
            sensitivity_bands=("low", "personal"),
            states=("active", "expired"),
        )
    ]
