from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine


@dataclass(frozen=True, slots=True)
class SqlcipherDatabase:
    engine: Engine
    factory: AsyncUnitOfWorkFactory
    path: Path


def private_path(tmp_path: Path, name: str) -> Path:
    root = Path(os.path.realpath(tmp_path)) / "private"
    root.mkdir(mode=0o700, exist_ok=True)
    root.chmod(0o700)
    return root / name


@asynccontextmanager
async def migrated_sqlcipher_database(
    tmp_path: Path,
    name: str,
) -> AsyncIterator[SqlcipherDatabase]:
    path = private_path(tmp_path, name)
    key = bytes(range(32))
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = path
    config.attributes["sqlcipher_key"] = key
    command.upgrade(config, "head")
    engine = create_sqlcipher_engine(path, key)
    factory = AsyncUnitOfWorkFactory(engine)
    try:
        yield SqlcipherDatabase(engine=engine, factory=factory, path=path)
    finally:
        await factory.aclose()
        engine.dispose()
        for candidate in (path, Path(f"{path}-wal"), Path(f"{path}-shm")):
            candidate.unlink(missing_ok=True)
