from __future__ import annotations

import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine

# This validates extracted wheel migration assets using the existing environment.
# It is deliberately NOT an installed-wheel or dependency-isolation check.
assets = Path(sys.argv[1]).resolve()
private = Path(sys.argv[2]).resolve()
private.mkdir(mode=0o700)
database = private / "packaged-consent.db"
config = Config(str(assets / "alembic.ini"))
config.attributes["sqlcipher_path"] = database
config.attributes["sqlcipher_key"] = bytes(range(32))
head = "0016_private_beta_child_trial_consent"
assert ScriptDirectory.from_config(config).get_heads() == [head]
assert (assets / "migrations/versions/0015_owner_action_sessions.py").is_file()
assert (assets / f"migrations/versions/{head}.py").is_file()
command.upgrade(config, "head")
engine = create_sqlcipher_engine(database, bytes(range(32)))


def snapshot(expected: str) -> tuple[str, int]:
    with engine.connect() as connection:
        assert connection.exec_driver_sql(
            "SELECT version_num FROM alembic_version"
        ).all() == [(expected,)]
        ddl = connection.exec_driver_sql(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='consent_receipts'"
        ).scalar_one()
        version = connection.exec_driver_sql("PRAGMA schema_version").scalar_one()
        assert connection.exec_driver_sql("PRAGMA integrity_check").all() == [("ok",)]
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
        assert connection.exec_driver_sql("PRAGMA writable_schema").scalar_one() == 0
        return str(ddl), int(version)


try:
    upgraded, version = snapshot(head)
    assert upgraded.count("private_beta_child_trial") == 2
    assert "guardian_generation IS NOT NULL" in upgraded
    command.downgrade(config, "0015_owner_action_sessions")
    legacy, legacy_version = snapshot("0015_owner_action_sessions")
    assert "private_beta_child_trial" not in legacy
    assert legacy_version == version + 1
    command.upgrade(config, "head")
    restored, restored_version = snapshot(head)
    assert restored == upgraded
    assert restored_version == legacy_version + 1
finally:
    engine.dispose()
print("PASS: extracted wheel 0016 SQLCipher upgrade/downgrade/re-upgrade; integrity/FKs intact")
print("LIMIT: existing dependencies/source runtime; no installed-wheel isolation claim")
