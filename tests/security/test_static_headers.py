from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from tuntun_core.api.middleware import OwnerApiBoundaryConfig, OwnerApiSecurityMiddleware
from tuntun_core.api.static import (
    AdminStaticBundle,
    StaticAsset,
    load_admin_static_bundle,
    register_owner_static_routes,
)

_INDEX = b"<!doctype html><html><body>Tuntun shell</body></html>"
_SCRIPT = b"console.log('public shell')"


def _bundle() -> AdminStaticBundle:
    return AdminStaticBundle(
        {
            "index.html": StaticAsset(
                content=_INDEX,
                media_type="text/html",
                immutable=False,
            ),
            "assets/app-a1b2c3d4.js": StaticAsset(
                content=_SCRIPT,
                media_type="text/javascript",
                immutable=True,
            ),
            "favicon.ico": StaticAsset(
                content=b"icon",
                media_type="image/x-icon",
                immutable=False,
            ),
        }
    )


def _app(bundle: AdminStaticBundle) -> OwnerApiSecurityMiddleware:
    inner = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    inner.router.redirect_slashes = False
    register_owner_static_routes(inner, bundle)
    return OwnerApiSecurityMiddleware(
        inner,
        OwnerApiBoundaryConfig(
            access_mode="loopback",
            allowed_host="127.0.0.1:8787",
            allowed_origin="http://127.0.0.1:8787",
        ),
    )


async def _get(app: OwnerApiSecurityMiddleware, path: str) -> httpx.Response:
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47_000))
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://127.0.0.1:8787",
    ) as client:
        return await client.get(path)


@pytest.mark.asyncio
async def test_static_shell_and_fallback_are_no_store_with_security_headers() -> None:
    app = _app(_bundle())

    root = await _get(app, "/")
    fallback = await _get(app, "/profiles/owner")

    for response in (root, fallback):
        assert response.status_code == 200
        assert response.content == _INDEX
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["content-type"] == "text/html; charset=utf-8"
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["referrer-policy"] == "no-referrer"
        csp = response.headers["content-security-policy"]
        assert "frame-ancestors 'none'" in csp
        assert "object-src 'none'" in csp
        assert "'unsafe-inline'" not in csp
        assert "'unsafe-eval'" not in csp
        assert response.headers["permissions-policy"].startswith("camera=()")


@pytest.mark.asyncio
async def test_only_explicit_hashed_assets_receive_immutable_cache_policy() -> None:
    app = _app(_bundle())

    hashed = await _get(app, "/assets/app-a1b2c3d4.js")
    unhashed = await _get(app, "/favicon.ico")

    assert hashed.status_code == 200
    assert hashed.content == _SCRIPT
    assert hashed.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert hashed.headers["content-type"] == "text/javascript; charset=utf-8"
    assert unhashed.status_code == 200
    assert unhashed.headers["cache-control"] == "no-store"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "path",
    (
        "/api",
        "/api/v1/not-a-route",
        "/healthz",
        "/healthz/details",
        "/readyz",
        "/readyz/details",
        "/assets/missing-deadbeef.js",
        "/robots.txt",
    ),
)
async def test_spa_fallback_never_shadows_reserved_or_file_paths(path: str) -> None:
    response = await _get(_app(_bundle()), path)

    assert response.status_code == 404
    assert _INDEX not in response.content
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "path",
    (
        "/%2e%2e/secret",
        "/assets%2Fapp-a1b2c3d4.js",
        "/assets/app-a1b2c3d4.js?cache=override",
    ),
)
async def test_static_delivery_rejects_noncanonical_paths_and_queries(path: str) -> None:
    response = await _get(_app(_bundle()), path)

    assert response.status_code in {400, 404}
    assert _SCRIPT not in response.content


def test_static_bundle_rejects_mutable_or_mislabeled_assets() -> None:
    with pytest.raises(ValueError, match="immutable"):
        AdminStaticBundle(
            {
                "index.html": StaticAsset(
                    content=_INDEX,
                    media_type="text/html",
                    immutable=False,
                ),
                "assets/app.js": StaticAsset(
                    content=_SCRIPT,
                    media_type="text/javascript",
                    immutable=True,
                ),
            }
        )
    with pytest.raises(ValueError, match="media type|index"):
        AdminStaticBundle(
            {
                "index.html": StaticAsset(
                    content=_INDEX,
                    media_type="text/javascript",
                    immutable=False,
                )
            }
        )


@pytest.mark.parametrize(
    "path",
    (
        "assets/app-a1b2c3d4.JS",
        "assets/app:a1b2c3d4.js",
        "assets/app#a1b2c3d4.js",
        "assets/app?a1b2c3d4.js",
        ".hidden/index.html",
    ),
)
def test_static_bundle_rejects_ambiguous_or_url_active_paths(path: str) -> None:
    with pytest.raises(ValueError, match="path|suffix|media"):
        AdminStaticBundle(
            {
                "index.html": StaticAsset(
                    content=_INDEX,
                    media_type="text/html",
                    immutable=False,
                ),
                path: StaticAsset(
                    content=_SCRIPT,
                    media_type="text/javascript",
                    immutable=False,
                ),
            }
        )


def test_static_asset_rejects_empty_content() -> None:
    with pytest.raises(ValueError, match="size"):
        StaticAsset(content=b"", media_type="text/html", immutable=False)


def test_loader_snapshots_regular_files_and_rejects_symlinks(tmp_path: Path) -> None:
    root = tmp_path / "dist"
    assets = root / "assets"
    assets.mkdir(parents=True, mode=0o700)
    (root / "index.html").write_bytes(_INDEX)
    (assets / "app-a1b2c3d4.js").write_bytes(_SCRIPT)

    bundle = load_admin_static_bundle(root)

    assert bundle.resolve("index.html").content == _INDEX
    assert bundle.resolve("assets/app-a1b2c3d4.js").immutable is True
    (root / "index.html").write_bytes(b"changed after trusted snapshot")
    assert bundle.resolve("index.html").content == _INDEX

    (root / "leak.txt").symlink_to(tmp_path / "outside.txt")
    with pytest.raises(PermissionError, match="static"):
        load_admin_static_bundle(root)


def test_loader_rejects_group_or_world_writable_files(tmp_path: Path) -> None:
    root = tmp_path / "dist"
    root.mkdir(mode=0o700)
    index = root / "index.html"
    index.write_bytes(_INDEX)
    index.chmod(0o620)

    with pytest.raises(PermissionError, match="static"):
        load_admin_static_bundle(root)


def test_loader_stops_enumerating_immediately_at_the_entry_bound(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = tmp_path / "dist"
    root.mkdir(mode=0o700)
    entry_limit = 2_048 * 2
    consumed = 0

    class _Entry:
        def __init__(self, index: int) -> None:
            self.name = f"asset-{index}.js"
            self.path = str(root / self.name)

        def is_dir(self, *, follow_symlinks: bool = True) -> bool:
            del follow_symlinks
            return False

    class _Scandir:
        def __enter__(self) -> _Scandir:
            return self

        def __exit__(self, *args: Any) -> None:
            del args

        def __iter__(self) -> _Scandir:
            return self

        def __next__(self) -> _Entry:
            nonlocal consumed
            if consumed >= entry_limit + 17:
                raise StopIteration
            consumed += 1
            return _Entry(consumed)

    monkeypatch.setattr("tuntun_core.api.static.os.scandir", lambda _path: _Scandir())

    with pytest.raises(PermissionError, match="static"):
        load_admin_static_bundle(root)

    assert consumed == entry_limit + 1
