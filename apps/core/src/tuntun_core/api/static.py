from __future__ import annotations

import os
import re
import stat
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from types import MappingProxyType
from typing import Final, NoReturn

from fastapi import FastAPI, HTTPException, Request
from starlette.responses import Response
from tuntun_core.config.secure_paths import absolute_lexical_path

_MAX_STATIC_FILES: Final = 2_048
_MAX_STATIC_FILE_BYTES: Final = 16 << 20
_MAX_STATIC_BUNDLE_BYTES: Final = 64 << 20
_MAX_STATIC_PATH_BYTES: Final = 512
_IMMUTABLE_CACHE_CONTROL: Final = "public, max-age=31536000, immutable"
_NO_STORE_CACHE_CONTROL: Final = "no-store"
_HASHED_ASSET_PATH: Final = re.compile(
    r"\Aassets/[A-Za-z0-9_.-]+-[A-Za-z0-9_-]{8,64}"
    r"\.(?:css|ico|js|png|svg|webp|woff2)\Z"
)
_STATIC_PATH_COMPONENT: Final = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9._-]*\Z")
_MEDIA_TYPES_BY_SUFFIX: Final = MappingProxyType(
    {
        ".css": "text/css",
        ".html": "text/html",
        ".ico": "image/x-icon",
        ".js": "text/javascript",
        ".json": "application/json",
        ".png": "image/png",
        ".svg": "image/svg+xml",
        ".webp": "image/webp",
        ".woff2": "font/woff2",
    }
)
_RESERVED_ROOTS: Final = frozenset({"api", "healthz", "readyz"})


@dataclass(frozen=True, slots=True, kw_only=True)
class StaticAsset:
    content: bytes
    media_type: str
    immutable: bool

    def __post_init__(self) -> None:
        if type(self.content) is not bytes or not 1 <= len(self.content) <= _MAX_STATIC_FILE_BYTES:
            raise ValueError("admin static asset size is invalid")
        if type(self.media_type) is not str or self.media_type not in set(
            _MEDIA_TYPES_BY_SUFFIX.values()
        ):
            raise ValueError("admin static asset media type is invalid")
        if type(self.immutable) is not bool:
            raise TypeError("admin static immutable flag must be exact bool")


class AdminStaticBundle:
    """Immutable in-memory snapshot of a verified built admin SPA."""

    __slots__ = ("_assets",)

    def __init__(self, assets: Mapping[str, StaticAsset]) -> None:
        if not isinstance(assets, Mapping):
            raise TypeError("admin static bundle must be a mapping")
        copied: dict[str, StaticAsset] = {}
        total = 0
        if not 1 <= len(assets) <= _MAX_STATIC_FILES:
            raise ValueError("admin static bundle file count is invalid")
        for path, asset in assets.items():
            _validate_static_path(path)
            if type(asset) is not StaticAsset:
                raise TypeError("admin static bundle assets must be exact")
            expected_media_type = _media_type_for_path(path)
            if asset.media_type != expected_media_type:
                raise ValueError("admin static asset media type does not match path")
            if asset.immutable and _HASHED_ASSET_PATH.fullmatch(path) is None:
                raise ValueError("admin static immutable asset path is not hashed")
            total += len(asset.content)
            if total > _MAX_STATIC_BUNDLE_BYTES:
                raise ValueError("admin static bundle exceeds byte bound")
            copied[path] = asset
        index = copied.get("index.html")
        if index is None or index.media_type != "text/html" or index.immutable:
            raise ValueError("admin static index is missing or invalid")
        self._assets = MappingProxyType(copied)

    def resolve(self, path: str) -> StaticAsset:
        _validate_static_path(path)
        try:
            return self._assets[path]
        except KeyError:
            raise KeyError("admin static asset unavailable") from None

    def get(self, path: str) -> StaticAsset | None:
        try:
            return self.resolve(path)
        except (KeyError, TypeError, ValueError):
            return None


def load_admin_static_bundle(root: Path) -> AdminStaticBundle:
    """Snapshot one owner-built dist directory without retaining file authority."""

    try:
        absolute = absolute_lexical_path(root)
        root_before = os.lstat(absolute)
        if (
            not stat.S_ISDIR(root_before.st_mode)
            or stat.S_ISLNK(root_before.st_mode)
            or root_before.st_uid != os.geteuid()
            or stat.S_IMODE(root_before.st_mode) & 0o022
        ):
            raise PermissionError
        entries = _bounded_static_entries(absolute)
        assets: dict[str, StaticAsset] = {}
        directories: dict[Path, tuple[int, int, int, int, int, int, int]] = {
            absolute: _file_identity(root_before)
        }
        for entry in entries:
            relative = entry.relative_to(absolute).as_posix()
            _validate_static_path(relative)
            metadata = os.lstat(entry)
            if stat.S_ISLNK(metadata.st_mode):
                raise PermissionError
            if stat.S_ISDIR(metadata.st_mode):
                if metadata.st_uid != os.geteuid() or stat.S_IMODE(metadata.st_mode) & 0o022:
                    raise PermissionError
                directories[entry] = _file_identity(metadata)
                continue
            if not stat.S_ISREG(metadata.st_mode):
                raise PermissionError
            content = _read_static_file(entry, metadata)
            media_type = _media_type_for_path(relative)
            assets[relative] = StaticAsset(
                content=content,
                media_type=media_type,
                immutable=_HASHED_ASSET_PATH.fullmatch(relative) is not None,
            )
        for directory, identity in reversed(tuple(directories.items())):
            if _file_identity(os.lstat(directory)) != identity:
                raise PermissionError
        return AdminStaticBundle(assets)
    except (OSError, TypeError, ValueError, PermissionError):
        raise PermissionError("unsafe admin static bundle") from None


def _bounded_static_entries(root: Path) -> list[Path]:
    entries: list[Path] = []
    pending = [root]
    while pending:
        directory = pending.pop()
        before = os.lstat(directory)
        if (
            not stat.S_ISDIR(before.st_mode)
            or stat.S_ISLNK(before.st_mode)
            or before.st_uid != os.geteuid()
            or stat.S_IMODE(before.st_mode) & 0o022
        ):
            raise PermissionError
        with os.scandir(directory) as scanned:
            for candidate in scanned:
                path = directory / candidate.name
                _validate_static_path(path.relative_to(root).as_posix())
                entries.append(path)
                if len(entries) > _MAX_STATIC_FILES * 2:
                    raise PermissionError
                if candidate.is_dir(follow_symlinks=False):
                    pending.append(path)
        if _file_identity(os.lstat(directory)) != _file_identity(before):
            raise PermissionError
    entries.sort(key=lambda item: item.as_posix())
    return entries


def register_owner_static_routes(app: FastAPI, bundle: AdminStaticBundle) -> None:
    if type(bundle) is not AdminStaticBundle:
        raise TypeError("owner static bundle must be exact")

    async def root(request: Request) -> Response:
        return _static_response(request, bundle, "")

    async def asset_or_fallback(asset_path: str, request: Request) -> Response:
        return _static_response(request, bundle, asset_path)

    app.add_api_route(
        "/",
        root,
        methods=["GET"],
        response_class=Response,
        include_in_schema=False,
        name="owner_static.index",
    )
    app.add_api_route(
        "/{asset_path:path}",
        asset_or_fallback,
        methods=["GET"],
        response_class=Response,
        include_in_schema=False,
        name="owner_static.asset_or_fallback",
    )


def _static_response(request: Request, bundle: AdminStaticBundle, path: str) -> Response:
    if request.url.query:
        _fail_static_not_found()
    normalized = path or "index.html"
    try:
        _validate_static_path(normalized)
    except (TypeError, ValueError):
        _fail_static_not_found()
    first = normalized.split("/", maxsplit=1)[0]
    if first in _RESERVED_ROOTS:
        _fail_static_not_found()
    asset = bundle.get(normalized)
    if asset is None:
        final_segment = normalized.rsplit("/", maxsplit=1)[-1]
        if "." in final_segment:
            _fail_static_not_found()
        asset = bundle.resolve("index.html")
    cache_control = _IMMUTABLE_CACHE_CONTROL if asset.immutable else _NO_STORE_CACHE_CONTROL
    return Response(
        content=asset.content,
        media_type=asset.media_type,
        headers={"Cache-Control": cache_control},
    )


def _validate_static_path(path: object) -> None:
    if type(path) is not str:
        raise TypeError("admin static path must be exact text")
    try:
        encoded = path.encode("ascii")
    except UnicodeEncodeError:
        raise ValueError("admin static path is not ASCII") from None
    pure = PurePosixPath(path)
    parts = path.split("/")
    if (
        not path
        or not 1 <= len(encoded) <= _MAX_STATIC_PATH_BYTES
        or path.startswith("/")
        or path.endswith("/")
        or "\\" in path
        or "%" in path
        or pure.as_posix() != path
        or any(
            not part
            or part in {".", ".."}
            or part.startswith(".")
            or _STATIC_PATH_COMPONENT.fullmatch(part) is None
            or any(not 0x21 <= ord(character) <= 0x7E for character in part)
            for part in parts
        )
    ):
        raise ValueError("admin static path is invalid")


def _media_type_for_path(path: str) -> str:
    suffix = PurePosixPath(path).suffix
    if suffix != suffix.lower():
        raise ValueError("admin static asset suffix is unsupported")
    try:
        return _MEDIA_TYPES_BY_SUFFIX[suffix]
    except KeyError:
        raise ValueError("admin static asset suffix is unsupported") from None


def _read_static_file(path: Path, named: os.stat_result) -> bytes:
    if (
        named.st_uid != os.geteuid()
        or named.st_nlink != 1
        or stat.S_IMODE(named.st_mode) & 0o022
        or not 1 <= named.st_size <= _MAX_STATIC_FILE_BYTES
    ):
        raise PermissionError
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
    descriptor = os.open(path, flags)
    try:
        opened = os.fstat(descriptor)
        if _file_identity(named) != _file_identity(opened):
            raise PermissionError
        remaining = named.st_size
        parts: list[bytes] = []
        while remaining:
            chunk = os.read(descriptor, min(remaining, 64 * 1024))
            if not chunk:
                raise PermissionError
            parts.append(chunk)
            remaining -= len(chunk)
        if os.read(descriptor, 1):
            raise PermissionError
        after = os.fstat(descriptor)
        if _file_identity(opened) != _file_identity(after):
            raise PermissionError
        return b"".join(parts)
    finally:
        os.close(descriptor)


def _file_identity(value: os.stat_result) -> tuple[int, int, int, int, int, int, int]:
    return (
        value.st_dev,
        value.st_ino,
        value.st_mode,
        value.st_uid,
        value.st_nlink,
        value.st_size,
        value.st_mtime_ns,
    )


def _fail_static_not_found() -> NoReturn:
    raise HTTPException(
        status_code=404,
        detail={"code": "static_not_found"},
        headers={"Cache-Control": "no-store"},
    )


__all__ = (
    "AdminStaticBundle",
    "StaticAsset",
    "load_admin_static_bundle",
    "register_owner_static_routes",
)
