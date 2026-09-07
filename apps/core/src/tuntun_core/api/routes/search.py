from __future__ import annotations

from fastapi import Depends, FastAPI, Request
from tuntun_core.api.owner_auth import OwnerRequestContext, owner_context
from tuntun_core.api.owner_reads import (
    owner_read_ports_from_request,
    reject_owner_read_request_authority,
    require_exact_owner_read_model,
)
from tuntun_core.api.search_dtos import SearchStatusV1

_OWNER_CONTEXT_DEPENDENCY = Depends(owner_context)


def register_owner_search_routes(app: FastAPI) -> None:
    async def search_status(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> SearchStatusV1:
        await reject_owner_read_request_authority(request)
        ports = owner_read_ports_from_request(request)
        return await require_exact_owner_read_model(
            request,
            ports.search_status,
            context,
            SearchStatusV1,
        )

    app.add_api_route(
        "/api/v1/search/status",
        search_status,
        methods=["GET"],
        response_model=SearchStatusV1,
        name="owner_search.status",
    )


__all__ = ("register_owner_search_routes",)
