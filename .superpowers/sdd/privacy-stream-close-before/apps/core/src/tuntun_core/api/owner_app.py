from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.types import Receive, Scope, Send
from tuntun_core.api.downloads import OwnerDownloadPorts, register_owner_download_route
from tuntun_core.api.middleware import OwnerApiBoundaryConfig, OwnerApiSecurityMiddleware
from tuntun_core.api.owner_auth import OwnerAuthPorts
from tuntun_core.api.owner_reads import OwnerReadPorts
from tuntun_core.api.profile_mutations import OwnerProfileMutationPorts
from tuntun_core.api.routes.owner_auth import register_owner_auth_routes
from tuntun_core.api.routes.owner_reads import register_owner_read_routes
from tuntun_core.api.routes.profiles import register_owner_profile_routes
from tuntun_core.api.routes.search import register_owner_search_routes
from tuntun_core.api.routes.status import OwnerStatusPorts, register_owner_status_route
from tuntun_core.api.static import AdminStaticBundle, register_owner_static_routes


@dataclass(frozen=True, slots=True, kw_only=True)
class OwnerAppDependencies:
    """Closed dependency set for the Phase 1 loopback owner listener."""

    boundary: OwnerApiBoundaryConfig
    auth: OwnerAuthPorts
    reads: OwnerReadPorts
    downloads: OwnerDownloadPorts = field(default_factory=OwnerDownloadPorts)
    profile_mutations: OwnerProfileMutationPorts = field(default_factory=OwnerProfileMutationPorts)
    status: OwnerStatusPorts = field(default_factory=OwnerStatusPorts)
    static: AdminStaticBundle | None = None

    def __post_init__(self) -> None:
        if type(self.boundary) is not OwnerApiBoundaryConfig:
            raise TypeError("owner boundary configuration must be exact")
        if self.boundary.access_mode != "loopback":
            raise ValueError("only loopback owner application composition is available")
        if type(self.auth) is not OwnerAuthPorts:
            raise TypeError("owner authentication ports must be exact")
        if type(self.reads) is not OwnerReadPorts:
            raise TypeError("owner read ports must be exact")
        if self.reads.bound_boundary is not None and self.reads.bound_boundary is not self.boundary:
            raise ValueError("owner read boundary metadata must match the application boundary")
        if type(self.downloads) is not OwnerDownloadPorts:
            raise TypeError("owner download ports must be exact")
        if type(self.profile_mutations) is not OwnerProfileMutationPorts:
            raise TypeError("owner profile mutation ports must be exact")
        if type(self.status) is not OwnerStatusPorts:
            raise TypeError("owner status ports must be exact")
        if self.static is not None and type(self.static) is not AdminStaticBundle:
            raise TypeError("owner static bundle must be exact")


class OwnerApiApplication:
    """ASGI facade that cannot bypass the direct-listener security boundary."""

    def __init__(self, dependencies: OwnerAppDependencies) -> None:
        if type(dependencies) is not OwnerAppDependencies:
            raise TypeError("owner application dependencies must be exact")
        inner = FastAPI(
            title="Tuntun Owner API",
            version="1.0.0",
            docs_url=None,
            redoc_url=None,
            openapi_url=None,
        )
        inner.router.redirect_slashes = False
        inner.state.owner_access_mode = dependencies.boundary.access_mode
        inner.state.owner_auth_ports = dependencies.auth
        inner.state.owner_read_ports = dependencies.reads
        inner.state.owner_download_ports = dependencies.downloads
        inner.state.owner_profile_mutation_ports = dependencies.profile_mutations
        inner.state.owner_status_ports = dependencies.status
        inner.add_exception_handler(RequestValidationError, _validation_error_handler)
        register_owner_auth_routes(inner)
        register_owner_read_routes(inner)
        register_owner_profile_routes(inner)
        register_owner_search_routes(inner)
        register_owner_status_route(inner)
        register_owner_download_route(inner)
        if dependencies.static is not None:
            register_owner_static_routes(inner, dependencies.static)

        self._inner = inner
        self._boundary = OwnerApiSecurityMiddleware(inner, dependencies.boundary)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        await self._boundary(scope, receive, send)

    def openapi(self) -> dict[str, Any]:
        """Expose schema generation without publishing an HTTP schema route."""

        return self._inner.openapi()


async def _validation_error_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    del request, exc
    return JSONResponse(
        {"status": "invalid"},
        status_code=422,
        headers={"Cache-Control": "no-store"},
    )


def create_owner_app(dependencies: OwnerAppDependencies) -> OwnerApiApplication:
    return OwnerApiApplication(dependencies)


__all__ = (
    "OwnerApiApplication",
    "OwnerAppDependencies",
    "create_owner_app",
)
