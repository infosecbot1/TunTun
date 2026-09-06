from __future__ import annotations

import re
from typing import Annotated
from uuid import UUID

from fastapi import FastAPI, Path, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, BeforeValidator, ConfigDict
from tuntun_contracts.search import CitationInspection
from tuntun_core.api.dependencies import SimulatedGuestAppDependencies

_CANONICAL_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def _parse_canonical_turn_id(value: object) -> UUID:
    if type(value) is not str or _CANONICAL_UUID.fullmatch(value) is None:
        raise ValueError("citation turn identifier invalid")
    try:
        parsed = UUID(value)
    except ValueError as error:
        raise ValueError("citation turn identifier invalid") from error
    if str(parsed) != value:
        raise ValueError("citation turn identifier invalid")
    return parsed


type _CanonicalTurnId = Annotated[UUID, BeforeValidator(_parse_canonical_turn_id)]
type _CitationIdPath = Annotated[
    str,
    Path(min_length=16, max_length=128, pattern=r"^[A-Za-z0-9_-]+$"),
]


class _CitationInspectionQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=False)

    turn_id: _CanonicalTurnId


type _CitationInspectionQueryParameter = Annotated[_CitationInspectionQuery, Query()]


def _no_store_json(content: dict[str, object], *, status_code: int) -> JSONResponse:
    return JSONResponse(
        content,
        status_code=status_code,
        headers={"Cache-Control": "no-store"},
    )


def register_citation_routes(
    app: FastAPI,
    dependencies: SimulatedGuestAppDependencies,
) -> None:
    inspection = dependencies.citation_inspection
    if inspection is None:
        raise ValueError("citation inspection capability is not composed")

    async def inspect_citation(
        citation_id: _CitationIdPath,
        query: _CitationInspectionQueryParameter,
    ) -> JSONResponse:
        try:
            result = await inspection.inspect(
                citation_id,
                query.turn_id,
                dependencies.context_session_id,
            )
        except Exception:
            return _no_store_json({"status": "unavailable"}, status_code=503)
        if type(result) is not CitationInspection or result.citation_id != citation_id:
            return _no_store_json({"status": "unavailable"}, status_code=503)
        return _no_store_json(result.model_dump(mode="json"), status_code=200)

    app.add_api_route(
        "/citations/{citation_id}/inspect",
        inspect_citation,
        methods=["GET"],
        response_model=CitationInspection,
        name="citations.inspect_copy_only",
    )


__all__ = ("register_citation_routes",)
