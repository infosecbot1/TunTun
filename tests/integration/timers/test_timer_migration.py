from __future__ import annotations

import os
from pathlib import Path

from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.adapters.sqlcipher.migrations import upgrade_encrypted

KEY = bytes(range(32))


def test_timer_schema_is_encrypted_and_constrains_transition_shapes(tmp_path: Path) -> None:
    private = Path(os.path.realpath(tmp_path)) / "private"
    private.mkdir(mode=0o700)
    private.chmod(0o700)
    path = private / "tuntun.db"

    upgrade_encrypted(path, KEY, None)
    database = open_sqlcipher(path, KEY)
    try:
        assert database.execute("SELECT version_num FROM alembic_version").fetchall() == [
            ("0026_owner_lockout_transaction",)
        ]
        columns = {
            str(row[1]): (str(row[2]), int(row[3]))
            for row in database.execute("PRAGMA table_info(timers)")
        }
        assert columns["timer_id"] == ("VARCHAR(36)", 1)
        assert columns["label_hmac_b64"] == ("VARCHAR(44)", 1)
        assert columns["state"] == ("VARCHAR(16)", 1)
        indexes = {
            str(row[1]): bool(row[2]) for row in database.execute("PRAGMA index_list('timers')")
        }
        assert indexes["ux_timers_household_create_idempotency"] is True
        assert "ix_timers_due_state" in indexes
    finally:
        database.close()
