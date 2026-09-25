# child-memory-approved-followon incremental review locator-package-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/migrations/versions/0021_child_memory_locators.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/migrations/versions/0021_child_memory_locators.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/migrations/versions/0021_child_memory_locators.py
index e69de29..cb922ef 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/migrations/versions/0021_child_memory_locators.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/migrations/versions/0021_child_memory_locators.py
@@ -0,0 +1,124 @@
+from __future__ import annotations
+
+import sqlalchemy as sa
+from alembic import op
+
+revision = "0021_child_memory_locators"
+down_revision = "0020_child_memory_record_auth"
+branch_labels = None
+depends_on = None
+
+
+def _canonical_hmac_check(column: str) -> sa.CheckConstraint:
+    return sa.CheckConstraint(
+        " AND ".join(
+            (
+                f"typeof({column})='text'",
+                f"length({column})=44",
+                f"substr({column},1,42) NOT GLOB '*[^A-Za-z0-9+/]*'",
+                f"substr({column},43,1) GLOB '[AEIMQUYcgkosw048]'",
+                f"substr({column},44,1)='='",
+            )
+        )
+    )
+
+
+def _key_id_check() -> sa.CheckConstraint:
+    return sa.CheckConstraint(
+        "typeof(key_id)='text' AND length(key_id) BETWEEN 8 AND 128 "
+        "AND substr(key_id,1,1) GLOB '[A-Za-z0-9]' "
+        "AND key_id NOT GLOB '*[^A-Za-z0-9_.:-]*'"
+    )
+
+
+def _uuid_check(column: str) -> sa.CheckConstraint:
+    return sa.CheckConstraint(
+        " AND ".join(
+            (
+                f"typeof({column})='text'",
+                f"length({column})=36",
+                f"substr({column},1,8) NOT GLOB '*[^0-9a-f]*'",
+                f"substr({column},9,1)='-'",
+                f"substr({column},10,4) NOT GLOB '*[^0-9a-f]*'",
+                f"substr({column},14,1)='-'",
+                f"substr({column},15,4) NOT GLOB '*[^0-9a-f]*'",
+                f"substr({column},19,1)='-'",
+                f"substr({column},20,4) NOT GLOB '*[^0-9a-f]*'",
+                f"substr({column},24,1)='-'",
+                f"substr({column},25,12) NOT GLOB '*[^0-9a-f]*'",
+            )
+        )
+    )
+
+
+def _utc_check(column: str) -> sa.CheckConstraint:
+    seconds = f"substr({column},1,19)"
+    return sa.CheckConstraint(
+        " AND ".join(
+            (
+                f"typeof({column})='text'",
+                f"length({column})=27",
+                f"{seconds} GLOB "
+                "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T"
+                "[0-9][0-9]:[0-9][0-9]:[0-9][0-9]'",
+                f"substr({column},20,1)='.'",
+                f"substr({column},21,6) NOT GLOB '*[^0-9]*'",
+                f"substr({column},27,1)='Z'",
+                f"substr({column},1,4) BETWEEN '0001' AND '9999'",
+                f"COALESCE(strftime('%Y-%m-%dT%H:%M:%S',{seconds},'+0 seconds')={seconds},0)",
+            )
+        )
+    )
+
+
+def upgrade() -> None:
+    op.create_table(
+        "child_memory_approval_locators",
+        sa.Column("digest", sa.String(44), primary_key=True),
+        sa.Column("key_id", sa.String(128), nullable=False),
+        sa.Column("scope_hmac", sa.String(44), nullable=False),
+        sa.Column(
+            "household_id",
+            sa.String(36),
+            sa.ForeignKey("households.id", ondelete="CASCADE"),
+            nullable=False,
+        ),
+        sa.Column(
+            "guardian_id",
+            sa.String(36),
+            sa.ForeignKey("subjects.id", ondelete="CASCADE"),
+            nullable=False,
+        ),
+        sa.Column("proposal_id", sa.String(36), nullable=False),
+        sa.Column("proposal_version", sa.Integer, nullable=False),
+        sa.Column("created_at", sa.String(27), nullable=False),
+        sa.Column("expires_at", sa.String(27), nullable=False),
+        sa.ForeignKeyConstraint(
+            ["proposal_id", "proposal_version"],
+            [
+                "memory_proposal_child_authorities.proposal_id",
+                "memory_proposal_child_authorities.proposal_version",
+            ],
+            ondelete="CASCADE",
+        ),
+        sa.CheckConstraint(
+            "typeof(proposal_version)='integer' AND proposal_version BETWEEN 1 AND 9007199254740991"
+        ),
+        _canonical_hmac_check("digest"),
+        _canonical_hmac_check("scope_hmac"),
+        _key_id_check(),
+        _uuid_check("household_id"),
+        _uuid_check("guardian_id"),
+        _uuid_check("proposal_id"),
+        _utc_check("created_at"),
+        _utc_check("expires_at"),
+        sa.CheckConstraint("expires_at>created_at"),
+    )
+    op.create_index(
+        "ix_child_memory_locator_expiry", "child_memory_approval_locators", ["expires_at"]
+    )
+
+
+def downgrade() -> None:
+    # These mappings are ephemeral locators, never approval or record evidence.
+    op.drop_table("child_memory_approval_locators")

## tests/integration/storage/test_child_memory_approval_locator_migration.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/storage/test_child_memory_approval_locator_migration.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_child_memory_approval_locator_migration.py
index e69de29..4ad1117 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/storage/test_child_memory_approval_locator_migration.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_child_memory_approval_locator_migration.py
@@ -0,0 +1,509 @@
+from __future__ import annotations
+
+import base64
+from dataclasses import dataclass
+from datetime import UTC, datetime, timedelta
+from pathlib import Path
+from uuid import UUID, uuid4
+
+import pytest
+from alembic import command
+from alembic.config import Config
+from sqlalchemy.engine import Connection, Engine
+from sqlalchemy.exc import IntegrityError
+from tuntun_contracts.base import JCS_MAX_SAFE_INTEGER, Commitment
+from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
+from tuntun_core.services.storage_time import utc_storage
+
+_KEY = bytes(range(32))
+_NOW = datetime(2026, 9, 20, 9, 0, tzinfo=UTC)
+_LOCATOR_COLUMNS = (
+    "digest",
+    "key_id",
+    "household_id",
+    "guardian_id",
+    "proposal_id",
+    "proposal_version",
+    "created_at",
+    "expires_at",
+    "scope_hmac",
+)
+
+
+@dataclass(frozen=True)
+class _Ids:
+    household: UUID
+    guardian: UUID
+    child: UUID
+    consent: UUID
+    proposal: UUID
+
+
+def _config(path: Path) -> Config:
+    config = Config("apps/core/alembic.ini")
+    config.attributes["sqlcipher_path"] = path
+    config.attributes["sqlcipher_key"] = _KEY
+    return config
+
+
+def _private_database(tmp_path: Path, revision: str) -> tuple[Path, Engine]:
+    private = tmp_path / "private"
+    private.mkdir(mode=0o700)
+    path = private / "migration.db"
+    command.upgrade(_config(path), revision)
+    return path, create_sqlcipher_engine(path, _KEY)
+
+
+def _commitment(key_id: str) -> str:
+    return Commitment(
+        algorithm="HMAC-SHA-256",
+        key_id=key_id,
+        value_b64=base64.b64encode(bytes(range(32))).decode("ascii"),
+    ).model_dump_json()
+
+
+def _insert_proposal_authority(
+    connection: Connection,
+    ids: _Ids,
+    *,
+    proposal_id: UUID | None = None,
+    proposal_version: int = 1,
+) -> UUID:
+    captured_proposal = ids.proposal if proposal_id is None else proposal_id
+    connection.exec_driver_sql(
+        "INSERT INTO memory_proposals "
+        "(proposal_id,proposal_version,status,operation,household_id,subject_id,session_id,"
+        "turn_id,actor_subject_id,idempotency_key,target_memory_id,expected_memory_version,"
+        "kind,audience,sensitivity,content_json,confidence_micros,reason,"
+        "claim_commitment_json,source_receipt_ids_json,expires_at,created_at,decided_at,"
+        "decided_by_subject_id,decision_grant_id) "
+        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+        (
+            str(captured_proposal),
+            proposal_version,
+            "pending",
+            "create",
+            str(ids.household),
+            str(ids.child),
+            str(uuid4()),
+            str(uuid4()),
+            str(ids.child),
+            str(uuid4()),
+            None,
+            None,
+            "preference",
+            "guardian_child",
+            "personal",
+            '{"kind":"preference","category":"food","key":"breakfast",'
+            '"value":"idli","strength_micros":900000}',
+            900_000,
+            "asked",
+            _commitment("claim-key-v1"),
+            f'["{uuid4()}"]',
+            utc_storage(_NOW + timedelta(minutes=15)),
+            utc_storage(_NOW),
+            None,
+            None,
+            None,
+        ),
+    )
+    connection.exec_driver_sql(
+        "INSERT INTO memory_proposal_child_authorities "
+        "(proposal_id,proposal_version,household_id,subject_id,child_profile_class,"
+        "subject_authority_generation,guardian_id,guardian_generation,"
+        "child_consent_receipt_id,operation,audience,target_memory_id,target_memory_version,"
+        "captured_at,commitment_json) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+        (
+            str(captured_proposal),
+            proposal_version,
+            str(ids.household),
+            str(ids.child),
+            "k2",
+            1,
+            str(ids.guardian),
+            1,
+            str(ids.consent),
+            "create",
+            "guardian_child",
+            None,
+            None,
+            utc_storage(_NOW),
+            _commitment("authority-key-v1"),
+        ),
+    )
+    return captured_proposal
+
+
+def _seed_dependencies(engine: Engine) -> _Ids:
+    ids = _Ids(uuid4(), uuid4(), uuid4(), uuid4(), uuid4())
+    now = utc_storage(_NOW)
+    with engine.begin() as connection:
+        connection.exec_driver_sql(
+            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
+            "VALUES(?,?,?,?)",
+            (str(ids.household), b"household", "Asia/Singapore", now),
+        )
+        for subject_id, profile_class, guardian_id, guardian_generation in (
+            (ids.guardian, "adult", None, 0),
+            (ids.child, "k2", ids.guardian, 1),
+        ):
+            connection.exec_driver_sql(
+                "INSERT INTO subjects "
+                "(id,household_id,guardian_id,guardian_generation,profile_class,"
+                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
+                "active,authority_generation,version,next_reenrollment_reminder_at,"
+                "created_at,updated_at,revoked_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+                (
+                    str(subject_id),
+                    str(ids.household),
+                    None if guardian_id is None else str(guardian_id),
+                    guardian_generation,
+                    profile_class,
+                    b"profile",
+                    None,
+                    b"[]",
+                    1,
+                    1,
+                    1,
+                    None,
+                    now,
+                    now,
+                    None,
+                ),
+            )
+        connection.exec_driver_sql(
+            "INSERT INTO consent_receipts "
+            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
+            "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
+            "created_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(ids.consent),
+                str(ids.household),
+                str(ids.child),
+                str(ids.guardian),
+                str(ids.guardian),
+                1,
+                "child_durable_memory_v1",
+                1,
+                "phase1-v1",
+                "phase1-disclosure-v1",
+                "receipt-key-v1",
+                b"r" * 32,
+                now,
+                utc_storage(_NOW + timedelta(days=1)),
+            ),
+        )
+        _insert_proposal_authority(connection, ids)
+    return ids
+
+
+def _hmac(seed: int) -> str:
+    return base64.b64encode(bytes([seed]) * 32).decode("ascii")
+
+
+def _locator_values(ids: _Ids) -> dict[str, object]:
+    return {
+        "digest": _hmac(1),
+        "key_id": "locator-key:v1",
+        "household_id": str(ids.household),
+        "guardian_id": str(ids.guardian),
+        "proposal_id": str(ids.proposal),
+        "proposal_version": 1,
+        "created_at": utc_storage(_NOW),
+        "expires_at": utc_storage(_NOW + timedelta(minutes=5)),
+        "scope_hmac": _hmac(2),
+    }
+
+
+def _insert_locator(connection: Connection, values: dict[str, object]) -> None:
+    connection.exec_driver_sql(
+        "INSERT INTO child_memory_approval_locators "
+        f"({','.join(_LOCATOR_COLUMNS)}) VALUES({','.join('?' for _ in _LOCATOR_COLUMNS)})",
+        tuple(values[column] for column in _LOCATOR_COLUMNS),
+    )
+
+
+def test_0021_upgrade_preserves_parent_data_and_accepts_only_explicit_locator_rows(
+    tmp_path: Path,
+) -> None:
+    path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    with engine.connect() as connection:
+        preserved = {
+            table: connection.exec_driver_sql(f"SELECT * FROM {table} ORDER BY 1").fetchall()
+            for table in (
+                "households",
+                "subjects",
+                "memory_proposals",
+                "memory_proposal_child_authorities",
+            )
+        }
+    engine.dispose()
+
+    command.upgrade(_config(path), "0021_child_memory_locators")
+
+    migrated = create_sqlcipher_engine(path, _KEY)
+    try:
+        with migrated.begin() as connection:
+            for table, rows in preserved.items():
+                assert (
+                    connection.exec_driver_sql(f"SELECT * FROM {table} ORDER BY 1").fetchall()
+                    == rows
+                )
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM child_memory_approval_locators"
+                ).scalar_one()
+                == 0
+            )
+            assert (
+                connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
+                == "0021_child_memory_locators"
+            )
+            columns = tuple(
+                row[1]
+                for row in connection.exec_driver_sql(
+                    "PRAGMA table_info(child_memory_approval_locators)"
+                )
+            )
+            assert len(columns) == len(_LOCATOR_COLUMNS)
+            assert set(columns) == set(_LOCATOR_COLUMNS)
+            assert {
+                (row[2], row[3], row[4], row[6])
+                for row in connection.exec_driver_sql(
+                    "PRAGMA foreign_key_list(child_memory_approval_locators)"
+                )
+            } == {
+                ("households", "household_id", "id", "CASCADE"),
+                ("subjects", "guardian_id", "id", "CASCADE"),
+                (
+                    "memory_proposal_child_authorities",
+                    "proposal_id",
+                    "proposal_id",
+                    "CASCADE",
+                ),
+                (
+                    "memory_proposal_child_authorities",
+                    "proposal_version",
+                    "proposal_version",
+                    "CASCADE",
+                ),
+            }
+            _insert_locator(connection, _locator_values(ids))
+            assert connection.exec_driver_sql(
+                "SELECT digest,key_id,scope_hmac FROM child_memory_approval_locators"
+            ).one() == (_hmac(1), "locator-key:v1", _hmac(2))
+    finally:
+        migrated.dispose()
+
+
+@pytest.mark.parametrize(
+    ("field", "invalid"),
+    (
+        pytest.param("digest", "!" + _hmac(1)[1:], id="digest-alphabet"),
+        pytest.param("digest", _hmac(1)[:-2] + "B=", id="digest-pad-bits"),
+        pytest.param("digest", _hmac(1)[:-1] + "A", id="digest-padding"),
+        pytest.param("scope_hmac", "!" + _hmac(2)[1:], id="scope-alphabet"),
+        pytest.param("scope_hmac", _hmac(2)[:-2] + "B=", id="scope-pad-bits"),
+        pytest.param("scope_hmac", _hmac(2)[:-1] + "A", id="scope-padding"),
+        pytest.param("key_id", "short", id="key-id-short"),
+        pytest.param("key_id", "-ocator-key:v1", id="key-id-prefix"),
+        pytest.param("key_id", "locator-key@v1", id="key-id-alphabet"),
+        pytest.param(
+            "household_id",
+            "AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAAA",
+            id="household-uppercase",
+        ),
+        pytest.param(
+            "guardian_id",
+            "00000000-0000-0000-0000-00000000000g",
+            id="guardian-alphabet",
+        ),
+        pytest.param(
+            "proposal_id",
+            "AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAAA",
+            id="proposal-uppercase",
+        ),
+        pytest.param("proposal_version", 0, id="proposal-version-zero"),
+        pytest.param("proposal_version", 1.5, id="proposal-version-real"),
+        pytest.param("created_at", "2026-09-20T09:00:00Z", id="created-microseconds"),
+        pytest.param(
+            "created_at",
+            "2026-02-29T09:00:00.000000Z",
+            id="created-calendar",
+        ),
+        pytest.param(
+            "created_at",
+            "2026-00-20T09:00:00.000000Z",
+            id="created-month-zero",
+        ),
+        pytest.param(
+            "created_at",
+            "2026-09-20T24:00:00.000000Z",
+            id="created-hour",
+        ),
+        pytest.param(
+            "expires_at",
+            "2026-13-20T09:05:00.000000Z",
+            id="expiry-month-thirteen",
+        ),
+        pytest.param(
+            "expires_at",
+            "2026-09-20T99:05:00.000000Z",
+            id="expiry-hour-ninety-nine",
+        ),
+        pytest.param(
+            "expires_at",
+            "2026-09-20T09:00:00.000000Z",
+            id="expiry-not-after-created",
+        ),
+    ),
+)
+def test_0021_rejects_noncanonical_or_out_of_contract_locator_fields(
+    tmp_path: Path,
+    field: str,
+    invalid: object,
+) -> None:
+    _path, engine = _private_database(tmp_path, "0021_child_memory_locators")
+    ids = _seed_dependencies(engine)
+    values = _locator_values(ids)
+    values[field] = invalid
+
+    try:
+        with pytest.raises(IntegrityError), engine.begin() as connection:
+            _insert_locator(connection, values)
+    finally:
+        engine.dispose()
+
+
+def test_0021_rejects_proposal_version_above_canonical_contract_bound(
+    tmp_path: Path,
+) -> None:
+    _path, engine = _private_database(tmp_path, "0021_child_memory_locators")
+    ids = _seed_dependencies(engine)
+    oversized_version = JCS_MAX_SAFE_INTEGER + 1
+    values = _locator_values(ids)
+    values["proposal_version"] = oversized_version
+
+    try:
+        with engine.connect() as connection:
+            # Isolate the locator's own bound: the v1 proposal schema intentionally
+            # admits only version 1, so no oversized parent can be seeded.
+            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
+            with pytest.raises(IntegrityError):
+                _insert_locator(connection, values)
+    finally:
+        engine.dispose()
+
+
+@pytest.mark.parametrize("scope", ("household", "guardian", "proposal", "version"))
+def test_0021_enforces_locator_scope_foreign_keys(tmp_path: Path, scope: str) -> None:
+    _path, engine = _private_database(tmp_path, "0021_child_memory_locators")
+    ids = _seed_dependencies(engine)
+    values = _locator_values(ids)
+    if scope == "version":
+        values["proposal_version"] = 2
+    else:
+        values[f"{scope}_id"] = str(uuid4())
+
+    try:
+        with pytest.raises(IntegrityError), engine.begin() as connection:
+            _insert_locator(connection, values)
+    finally:
+        engine.dispose()
+
+
+def test_0021_expiry_index_supports_pruning_ephemeral_locators(tmp_path: Path) -> None:
+    _path, engine = _private_database(tmp_path, "0021_child_memory_locators")
+    ids = _seed_dependencies(engine)
+    expired = _locator_values(ids)
+    expired["created_at"] = utc_storage(_NOW - timedelta(minutes=10))
+    expired["expires_at"] = utc_storage(_NOW - timedelta(minutes=5))
+    current = _locator_values(ids)
+    current["digest"] = _hmac(3)
+    current["scope_hmac"] = _hmac(4)
+
+    try:
+        with engine.begin() as connection:
+            _insert_locator(connection, expired)
+            _insert_locator(connection, current)
+            plan = connection.exec_driver_sql(
+                "EXPLAIN QUERY PLAN DELETE FROM child_memory_approval_locators WHERE expires_at<=?",
+                (utc_storage(_NOW),),
+            ).fetchall()
+            assert "ix_child_memory_locator_expiry" in " ".join(str(row) for row in plan)
+            connection.exec_driver_sql(
+                "DELETE FROM child_memory_approval_locators WHERE expires_at<=?",
+                (utc_storage(_NOW),),
+            )
+            assert connection.exec_driver_sql(
+                "SELECT digest FROM child_memory_approval_locators"
+            ).fetchall() == [(_hmac(3),)]
+    finally:
+        engine.dispose()
+
+
+def test_0021_cascades_only_ephemeral_locator_mappings(tmp_path: Path) -> None:
+    _path, engine = _private_database(tmp_path, "0021_child_memory_locators")
+    ids = _seed_dependencies(engine)
+
+    try:
+        with engine.begin() as connection:
+            _insert_locator(connection, _locator_values(ids))
+            connection.exec_driver_sql(
+                "DELETE FROM memory_proposal_child_authorities "
+                "WHERE proposal_id=? AND proposal_version=?",
+                (str(ids.proposal), 1),
+            )
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM child_memory_approval_locators"
+                ).scalar_one()
+                == 0
+            )
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM memory_proposals WHERE proposal_id=?",
+                    (str(ids.proposal),),
+                ).scalar_one()
+                == 1
+            )
+    finally:
+        engine.dispose()
+
+
+def test_0021_populated_downgrade_discards_only_ephemeral_locator_table(
+    tmp_path: Path,
+) -> None:
+    path, engine = _private_database(tmp_path, "0021_child_memory_locators")
+    ids = _seed_dependencies(engine)
+    with engine.begin() as connection:
+        _insert_locator(connection, _locator_values(ids))
+    engine.dispose()
+
+    command.downgrade(_config(path), "0020_child_memory_record_auth")
+
+    downgraded = create_sqlcipher_engine(path, _KEY)
+    try:
+        with downgraded.connect() as connection:
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM sqlite_master "
+                    "WHERE type='table' AND name='child_memory_approval_locators'"
+                ).scalar_one()
+                == 0
+            )
+            assert (
+                connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
+                == "0020_child_memory_record_auth"
+            )
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM memory_proposal_child_authorities "
+                    "WHERE proposal_id=? AND proposal_version=?",
+                    (str(ids.proposal), 1),
+                ).scalar_one()
+                == 1
+            )
+    finally:
+        downgraded.dispose()

## apps/core/pyproject.toml

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/pyproject.toml b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/pyproject.toml
index 4bbf6dc..6dff930 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/pyproject.toml
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/pyproject.toml
@@ -68,13 +68,14 @@ path = "hatch_build.py"
 "migrations/versions/0011_local_presence_recovery.py" = "tuntun_core/_migration_assets/migrations/versions/0011_local_presence_recovery.py"
 "migrations/versions/0012_managed_backups.py" = "tuntun_core/_migration_assets/migrations/versions/0012_managed_backups.py"
 "migrations/versions/0013_restore_webauthn_challenge_compat.py" = "tuntun_core/_migration_assets/migrations/versions/0013_restore_webauthn_challenge_compat.py"
 "migrations/versions/0014_argon2id_human_credentials.py" = "tuntun_core/_migration_assets/migrations/versions/0014_argon2id_human_credentials.py"
 "migrations/versions/0015_owner_action_sessions.py" = "tuntun_core/_migration_assets/migrations/versions/0015_owner_action_sessions.py"
 "migrations/versions/0016_private_beta_child_trial_consent.py" = "tuntun_core/_migration_assets/migrations/versions/0016_private_beta_child_trial_consent.py"
 "migrations/versions/0017_failed_backup_creation.py" = "tuntun_core/_migration_assets/migrations/versions/0017_failed_backup_creation.py"
 "migrations/versions/0018_owner_backup_page_index.py" = "tuntun_core/_migration_assets/migrations/versions/0018_owner_backup_page_index.py"
 "migrations/versions/0019_child_memory_proposal_auth.py" = "tuntun_core/_migration_assets/migrations/versions/0019_child_memory_proposal_auth.py"
 "migrations/versions/0020_child_memory_record_auth.py" = "tuntun_core/_migration_assets/migrations/versions/0020_child_memory_record_auth.py"
+"migrations/versions/0021_child_memory_locators.py" = "tuntun_core/_migration_assets/migrations/versions/0021_child_memory_locators.py"
 "src/tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c" = "tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c"
 "src/tuntun_core/_preflight_artifacts/native/preflight-spawn/preflight_spawn.c" = "tuntun_core/_preflight_artifacts/native/preflight-spawn/preflight_spawn.c"
 "src/tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json" = "tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json"

## Makefile

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/Makefile b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/Makefile
index 0c8af41..87c015e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/Makefile
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/Makefile
@@ -90,14 +90,14 @@ core-wheel-smoke:
 	export UV_CACHE_DIR="$$smoke/uv-cache"; \
 	uv build --package tuntun-contracts --wheel --out-dir "$$smoke/dist"; \
 	uv build --package tuntun-privacy-atomic --wheel --out-dir "$$smoke/dist"; \
 	uv build --package tuntun-core --out-dir "$$smoke/dist"; \
 	set -- "$$smoke"/dist/tuntun_core-*.whl; \
 	[ "$$#" -eq 1 ] && [ -f "$$1" ]; \
 	core_wheel="$$1"; \
 	uv venv --python 3.12 "$$smoke/venv"; \
 	uv pip install --resolution highest --find-links "$$smoke/dist" --python "$$smoke/venv/bin/python" "$$core_wheel"; \
 	mkdir -m 700 "$$smoke/private-db"; \
-	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import importlib.util as u, json, os; from importlib.metadata import requires, version; from pathlib import Path; from uuid import UUID; assert u.find_spec("tuntun_testing") is None; from typer.testing import CliRunner; from tuntun_core.cli.main import app; import tuntun_core.cli.commands.simulate; from tuntun_core.adapters.sqlcipher import migrations as migration_module; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; from tuntun_core.adapters.sqlcipher.crypto import RecordCipher, RecordContext; assert "tuntun-contracts==0.1.0-beta.1" in (requires("tuntun-core") or []); assert version("tuntun-contracts") == "0.1.0b1"; config_path = migration_module._migration_config_path(); assert "_migration_assets" in config_path.parts; assert (config_path.parent / "migrations" / "versions" / "0003_biometric_template_enrollment_binding.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0004_authentication.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0005_memory.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0006_timers.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0007_privacy_post_response_jobs.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0008_prepared_mutations.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0009_lifecycle_action_results.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0010_production_webauthn.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0011_local_presence_recovery.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0012_managed_backups.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0013_restore_webauthn_challenge_compat.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0014_argon2id_human_credentials.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0015_owner_action_sessions.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0016_private_beta_child_trial_consent.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0017_failed_backup_creation.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0018_owner_backup_page_index.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0019_child_memory_proposal_auth.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0020_child_memory_record_auth.py").is_file(); key = bytes(range(32)); db_path = Path(os.environ["TUNTUN_CORE_WHEEL_DB"]); migration_module.upgrade_encrypted(db_path, key, None); db = open_sqlcipher(db_path, key); assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("0020_child_memory_record_auth",)]; consent_schema = db.execute("SELECT sql FROM sqlite_master WHERE type=? AND name=?", ("table", "consent_receipts")).fetchone()[0]; assert "private_beta_child_trial" in consent_schema; assert "guardian_generation IS NOT NULL" in consent_schema; enrollment_columns = {row[1] for row in db.execute("PRAGMA table_info(enrollment_sessions)")}; template_columns = {row[1] for row in db.execute("PRAGMA table_info(biometric_templates)")}; memory_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_records)")}; proposal_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_proposals)")}; timer_columns = {row[1] for row in db.execute("PRAGMA table_info(timers)")}; privacy_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "privacy_post_response_%"))}; prepared_columns = {row[1] for row in db.execute("PRAGMA table_info(prepared_mutations)")}; lan_session_fk = {(row[2], row[3], row[4]) for row in db.execute("PRAGMA foreign_key_list(lan_admin_sessions)")}; lifecycle_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=?", ("table",))}; managed_backup_columns = {row[1] for row in db.execute("PRAGMA table_info(managed_backups)")}; assert "synthetic_template_id" in enrollment_columns; assert "enrollment_session_id" in template_columns; assert "content_json" in memory_columns; assert "confidence_micros" in proposal_columns; assert {"state", "claim_id", "announcement_receipt_id"} <= timer_columns; assert {"privacy_post_response_jobs", "privacy_post_response_component_jobs"} <= privacy_tables; assert {"admin_session_id", "owner_generation", "intent_commitment_hmac"} <= prepared_columns; assert ("admin_sessions", "admin_session_id", "id") in lan_session_fk; assert "lifecycle_action_results" in lifecycle_tables; assert "webauthn_credentials" in lifecycle_tables; assert "local_presence_receipts" in lifecycle_tables; assert "managed_backups" in lifecycle_tables; assert "managed_backup_profile_index" in lifecycle_tables; assert "backup_recovery_recipients" in lifecycle_tables; assert "memory_record_child_authorities" in lifecycle_tables; assert "content_indexed_at" in managed_backup_columns; db.close(); context = RecordContext(household_id=UUID(int=1), table="biometric_templates", row_id=UUID(int=2), purpose="voice-template", schema_version="1.0"); cipher = RecordCipher(bytes(range(32))); encrypted = cipher.encrypt(b"isolated-wheel-record-sentinel", context); assert cipher.decrypt(encrypted, context) == b"isolated-wheel-record-sentinel"; result = CliRunner().invoke(app, ["version"]); assert result.exit_code == 0 and result.stdout == "0.1.0-beta.1\n"; missing = CliRunner().invoke(app, ["simulate", "--scenario", "missing.yaml"]); assert missing.exit_code == 2 and missing.stdout == "" and missing.stderr == "simulation-extra-required\n"; models = CliRunner().invoke(app, ["models", "list"]); assert models.exit_code == 0; model_payload = json.loads(models.stdout); assert [entry["id"] for entry in model_payload] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
+	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import importlib.util as u, json, os; from importlib.metadata import requires, version; from pathlib import Path; from uuid import UUID; assert u.find_spec("tuntun_testing") is None; from typer.testing import CliRunner; from tuntun_core.cli.main import app; import tuntun_core.cli.commands.simulate; from tuntun_core.adapters.sqlcipher import migrations as migration_module; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; from tuntun_core.adapters.sqlcipher.crypto import RecordCipher, RecordContext; assert "tuntun-contracts==0.1.0-beta.1" in (requires("tuntun-core") or []); assert version("tuntun-contracts") == "0.1.0b1"; config_path = migration_module._migration_config_path(); assert "_migration_assets" in config_path.parts; assert (config_path.parent / "migrations" / "versions" / "0003_biometric_template_enrollment_binding.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0004_authentication.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0005_memory.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0006_timers.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0007_privacy_post_response_jobs.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0008_prepared_mutations.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0009_lifecycle_action_results.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0010_production_webauthn.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0011_local_presence_recovery.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0012_managed_backups.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0013_restore_webauthn_challenge_compat.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0014_argon2id_human_credentials.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0015_owner_action_sessions.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0016_private_beta_child_trial_consent.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0017_failed_backup_creation.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0018_owner_backup_page_index.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0019_child_memory_proposal_auth.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0020_child_memory_record_auth.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0021_child_memory_locators.py").is_file(); key = bytes(range(32)); db_path = Path(os.environ["TUNTUN_CORE_WHEEL_DB"]); migration_module.upgrade_encrypted(db_path, key, None); db = open_sqlcipher(db_path, key); assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("0021_child_memory_locators",)]; consent_schema = db.execute("SELECT sql FROM sqlite_master WHERE type=? AND name=?", ("table", "consent_receipts")).fetchone()[0]; assert "private_beta_child_trial" in consent_schema; assert "guardian_generation IS NOT NULL" in consent_schema; enrollment_columns = {row[1] for row in db.execute("PRAGMA table_info(enrollment_sessions)")}; template_columns = {row[1] for row in db.execute("PRAGMA table_info(biometric_templates)")}; memory_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_records)")}; proposal_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_proposals)")}; timer_columns = {row[1] for row in db.execute("PRAGMA table_info(timers)")}; privacy_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "privacy_post_response_%"))}; prepared_columns = {row[1] for row in db.execute("PRAGMA table_info(prepared_mutations)")}; lan_session_fk = {(row[2], row[3], row[4]) for row in db.execute("PRAGMA foreign_key_list(lan_admin_sessions)")}; lifecycle_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=?", ("table",))}; managed_backup_columns = {row[1] for row in db.execute("PRAGMA table_info(managed_backups)")}; assert "synthetic_template_id" in enrollment_columns; assert "enrollment_session_id" in template_columns; assert "content_json" in memory_columns; assert "confidence_micros" in proposal_columns; assert {"state", "claim_id", "announcement_receipt_id"} <= timer_columns; assert {"privacy_post_response_jobs", "privacy_post_response_component_jobs"} <= privacy_tables; assert {"admin_session_id", "owner_generation", "intent_commitment_hmac"} <= prepared_columns; assert ("admin_sessions", "admin_session_id", "id") in lan_session_fk; assert "lifecycle_action_results" in lifecycle_tables; assert "webauthn_credentials" in lifecycle_tables; assert "local_presence_receipts" in lifecycle_tables; assert "managed_backups" in lifecycle_tables; assert "managed_backup_profile_index" in lifecycle_tables; assert "backup_recovery_recipients" in lifecycle_tables; assert "memory_record_child_authorities" in lifecycle_tables; assert "child_memory_approval_locators" in lifecycle_tables; assert "content_indexed_at" in managed_backup_columns; db.close(); context = RecordContext(household_id=UUID(int=1), table="biometric_templates", row_id=UUID(int=2), purpose="voice-template", schema_version="1.0"); cipher = RecordCipher(bytes(range(32))); encrypted = cipher.encrypt(b"isolated-wheel-record-sentinel", context); assert cipher.decrypt(encrypted, context) == b"isolated-wheel-record-sentinel"; result = CliRunner().invoke(app, ["version"]); assert result.exit_code == 0 and result.stdout == "0.1.0-beta.1\n"; missing = CliRunner().invoke(app, ["simulate", "--scenario", "missing.yaml"]); assert missing.exit_code == 2 and missing.stdout == "" and missing.stderr == "simulation-extra-required\n"; models = CliRunner().invoke(app, ["models", "list"]); assert models.exit_code == 0; model_payload = json.loads(models.stdout); assert [entry["id"] for entry in model_payload] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
 	env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'from datetime import UTC, datetime; from importlib.resources import files as resource_files; from tuntun_core.resources.live_cloud_bundle import load_packaged_live_cloud_poc_resource_bundle; from tuntun_core.services.policy.action_registry import ActionRegistry; policy = resource_files("tuntun_core").joinpath("_policy_assets/default.yaml"); assert policy.is_file(); assert ActionRegistry.default().version == "phase1-v1"; bundle = load_packaged_live_cloud_poc_resource_bundle(); bundle.require_current(datetime(2026, 9, 9, tzinfo=UTC)); assert bundle.resource_sha256("provider-defaults") != "0" * 64; assert bundle.provider_defaults_path.is_file(); assert bundle.resource_sha256("offline-prompt-timer-due") != "0" * 64; assert bundle.offline_prompt_manifest.ids == ("confirm", "unavailable", "timer_due"); assert bundle.offline_prompt_manifest_path.is_file(); assert [row.model for row in bundle.price_catalog.prices] == ["gpt-5.6-sol", "gpt-transcribe", "tts-1"]; assert [entry.model_id for entry in bundle.model_registry.models] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
 	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import os; from pathlib import Path; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; key = bytes(range(32)); db = open_sqlcipher(Path(os.environ["TUNTUN_CORE_WHEEL_DB"]), key); tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "action_%"))}; assert {"action_proposals", "action_execution_claims", "action_receipts"} <= tables; db.close()'
 check: lint typecheck test test-security test-contract web-test web-build verify-private-data scenario-typecheck scenario-check privacy-atomic-wheel-smoke core-wheel-smoke

## tests/unit/test_package_smoke.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/unit/test_package_smoke.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/test_package_smoke.py
index fe4c11e..4549b3b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/unit/test_package_smoke.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/test_package_smoke.py
@@ -77,27 +77,37 @@ def test_core_wheel_smoke_assertions_track_packaged_migration_head() -> None:
     ) in makefile
     assert (
         force_include["migrations/versions/0020_child_memory_record_auth.py"]
         == "tuntun_core/_migration_assets/migrations/versions/"
         "0020_child_memory_record_auth.py"
     )
     assert (
         'assert (config_path.parent / "migrations" / "versions" / '
         '"0020_child_memory_record_auth.py").is_file()'
     ) in makefile
+    assert (
+        force_include["migrations/versions/0021_child_memory_locators.py"]
+        == "tuntun_core/_migration_assets/migrations/versions/"
+        "0021_child_memory_locators.py"
+    )
+    assert (
+        'assert (config_path.parent / "migrations" / "versions" / '
+        '"0021_child_memory_locators.py").is_file()'
+    ) in makefile
     assert (
         'assert db.execute("SELECT version_num FROM alembic_version").fetchall() '
-        '== [("0020_child_memory_record_auth",)]'
+        '== [("0021_child_memory_locators",)]'
     ) in makefile
     assert "private_beta_child_trial" in makefile
     assert "guardian_generation IS NOT NULL" in makefile
     assert '"webauthn_credentials" in lifecycle_tables' in makefile
+    assert '"child_memory_approval_locators" in lifecycle_tables' in makefile
 
 
 def test_core_wheel_smoke_assertions_track_live_cloud_resource_bundle() -> None:
     makefile = (_ROOT / "Makefile").read_text()
 
     assert "load_packaged_live_cloud_poc_resource_bundle" in makefile
     assert "bundle.require_current(datetime(2026, 9, 9, tzinfo=UTC))" in makefile
     assert 'bundle.resource_sha256("provider-defaults")' in makefile
     assert "bundle.provider_defaults_path.is_file()" in makefile
     assert 'bundle.resource_sha256("offline-prompt-timer-due")' in makefile

## tests/integration/storage/test_migrations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/storage/test_migrations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_migrations.py
index 70e3f9b..b50f461 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/storage/test_migrations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_migrations.py
@@ -71,20 +71,21 @@ TASK1_TABLES = {
     "action_proposals",
     "action_execution_claims",
     "action_receipts",
     "timers",
 }
 MEMORY_TABLES = {
     "memory_records",
     "memory_proposals",
     "memory_proposal_child_authorities",
     "memory_record_child_authorities",
+    "child_memory_approval_locators",
 }
 PRIVACY_TABLES = {
     "privacy_post_response_jobs",
     "privacy_post_response_component_jobs",
 }
 OWNER_AUTH_TABLES = {
     "prepared_mutations",
     "lan_origin_commissioning",
     "lan_admin_sessions",
     "lan_origin_cleanup_jobs",
@@ -115,21 +116,21 @@ EXPECTED_HEAD_TABLES = (
     | PRIVACY_TABLES
     | OWNER_AUTH_TABLES
     | LIFECYCLE_TABLES
     | WEBAUTHN_TABLES
     | LOCAL_PRESENCE_TABLES
     | BACKUP_TABLES
 )
 MAX_QUOTE_MICROS_SGD = 1_000_000_000_000
 
 assert len(EXPECTED_TABLES) == 17
-assert len(EXPECTED_HEAD_TABLES) == 55
+assert len(EXPECTED_HEAD_TABLES) == 56
 
 PRIVACY_ACK_NAMES = {
     "reachy",
     "stt",
     "llm",
     "tts",
     "outputs",
     "graph",
     "ephemeral",
     "identity_buffers",
@@ -266,27 +267,30 @@ def _private_path(tmp_path: Path, name: str) -> Path:
     return root / name
 
 
 def _config(path: Path, key: bytes = KEY) -> Config:
     config = Config("apps/core/alembic.ini")
     config.attributes["sqlcipher_path"] = path
     config.attributes["sqlcipher_key"] = key
     return config
 
 
-def test_release_migration_graph_has_single_child_memory_record_authority_head(
+def test_release_migration_graph_has_single_child_memory_approval_locator_head(
     tmp_path: Path,
 ) -> None:
     config = _config(_private_path(tmp_path, "single-head.db"))
     script = ScriptDirectory.from_config(config)
 
-    assert script.get_heads() == ["0020_child_memory_record_auth"]
+    assert script.get_heads() == ["0021_child_memory_locators"]
+    assert script.get_revision("0021_child_memory_locators").down_revision == (
+        "0020_child_memory_record_auth"
+    )
     assert script.get_revision("0020_child_memory_record_auth").down_revision == (
         "0019_child_memory_proposal_auth"
     )
     assert script.get_revision("0019_child_memory_proposal_auth").down_revision == (
         "0018_owner_backup_page_index"
     )
     assert script.get_revision("0018_owner_backup_page_index").down_revision == (
         "0017_failed_backup_creation"
     )
     assert script.get_revision("0017_failed_backup_creation").down_revision == (
@@ -374,21 +378,21 @@ def test_upgrade_from_old_0010_rebuilds_webauthn_challenge_restore_checks(
             _insert_restore_webauthn_challenge(
                 db,
                 challenge_id=_owner_auth_uuid(9703),
                 purpose="restore_admin",
             )
         assert db.execute(
             "SELECT purpose FROM webauthn_challenges WHERE id=?",
             (_owner_auth_uuid(9702),),
         ).fetchone() == ("restore",)
         assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-            ("0020_child_memory_record_auth",)
+            ("0021_child_memory_locators",)
         ]
     finally:
         db.close()
 
 
 def test_0014_argon2id_migration_preserves_legacy_verifier_rows(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "argon2-legacy-preserve.db")
     config = _config(path)
@@ -406,21 +410,21 @@ def test_0014_argon2id_migration_preserves_legacy_verifier_rows(
             digest=b"d" * 32,
         )
     finally:
         db.close()
 
     command.upgrade(config, "head")
 
     db = open_sqlcipher(path, KEY)
     try:
         assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-            ("0020_child_memory_record_auth",)
+            ("0021_child_memory_locators",)
         ]
         assert db.execute(
             "SELECT verifier_scheme,verifier_salt,verifier_hmac FROM auth_credentials WHERE id=?",
             (credential_id,),
         ).fetchone() == ("scrypt-sha256-v1", b"s" * 16, b"d" * 32)
     finally:
         db.close()
 
     command.downgrade(config, "0013_restore_webauthn_challenge_compat")
 
@@ -457,21 +461,21 @@ def test_0014_argon2id_downgrade_refuses_new_verifiers_fail_closed(
         )
     finally:
         db.close()
 
     with pytest.raises(RuntimeError, match="argon2id verifier downgrade refused"):
         command.downgrade(config, "0013_restore_webauthn_challenge_compat")
 
     db = open_sqlcipher(path, KEY)
     try:
         assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-            ("0020_child_memory_record_auth",)
+            ("0021_child_memory_locators",)
         ]
         assert db.execute(
             "SELECT verifier_scheme FROM auth_credentials WHERE id=?",
             (credential_id,),
         ).fetchone() == ("argon2id-v1$m=65536,t=3,p=1",)
     finally:
         db.close()
 
 
 def test_0014_argon2id_migration_rejects_legacy_factor_scheme_mismatch_before_rewrite(
@@ -1752,43 +1756,43 @@ def test_foundation_upgrade_downgrade_upgrade(tmp_path: Path) -> None:
 
 def test_lifecycle_migration_state_verifier_accepts_exact_main_head_and_absent_search(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-state.db")
     command.upgrade(_config(path), "head")
 
     assert storage_commands._verify_installed_migration_state(
         path,
         KEY,
-        "0020_child_memory_record_auth",
+        "0021_child_memory_locators",
     ) == {
-        "database_head": "0020_child_memory_record_auth",
+        "database_head": "0021_child_memory_locators",
         "search_feature": "absent",
     }
 
 
 def test_lifecycle_migration_state_verifier_rejects_arbitrary_main_head(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-main-drift.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute("DELETE FROM alembic_version")
     db.execute("INSERT INTO alembic_version (version_num) VALUES (?)", ("9999_backdoor",))
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0020_child_memory_record_auth",
+            "0021_child_memory_locators",
         )
 
 
 def test_lifecycle_migration_state_verifier_rejects_arbitrary_search_namespace(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-drift.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute(
@@ -1798,39 +1802,39 @@ def test_lifecycle_migration_state_verifier_rejects_arbitrary_search_namespace(
         "INSERT INTO alembic_version_experimental_search (version_num) VALUES (?)",
         ("search_9999_backdoor",),
     )
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0020_child_memory_record_auth",
+            "0021_child_memory_locators",
         )
 
 
 def test_lifecycle_migration_state_verifier_rejects_search_tables_without_namespace(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-table-without-namespace.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0020_child_memory_record_auth",
+            "0021_child_memory_locators",
         )
 
 
 def test_lifecycle_migration_state_verifier_accepts_exact_search_namespace(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-exact.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute(
@@ -1841,23 +1845,23 @@ def test_lifecycle_migration_state_verifier_accepts_exact_search_namespace(
         ("search_0001_experimental_search",),
     )
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.execute("CREATE TABLE experimental_search_attempts (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     assert storage_commands._verify_installed_migration_state(
         path,
         KEY,
-        "0020_child_memory_record_auth",
+        "0021_child_memory_locators",
     ) == {
-        "database_head": "0020_child_memory_record_auth",
+        "database_head": "0021_child_memory_locators",
         "search_feature": "present",
     }
 
 
 def test_lifecycle_migration_state_verifier_rejects_search_namespace_missing_table(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-missing-table.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
@@ -1869,21 +1873,21 @@ def test_lifecycle_migration_state_verifier_rejects_search_namespace_missing_tab
         ("search_0001_experimental_search",),
     )
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0020_child_memory_record_auth",
+            "0021_child_memory_locators",
         )
 
 
 @pytest.mark.parametrize(
     "extra_table",
     (
         "alembic_version_experimental_search_shadow",
         "experimental_search_shadow",
         "search_capabilities_shadow",
     ),
@@ -1905,21 +1909,21 @@ def test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_ta
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.execute("CREATE TABLE experimental_search_attempts (id TEXT PRIMARY KEY)")
     db.execute(f"CREATE TABLE {extra_table} (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0020_child_memory_record_auth",
+            "0021_child_memory_locators",
         )
 
 
 def test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_view(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-extra-view.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute(
@@ -1932,21 +1936,21 @@ def test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_vi
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.execute("CREATE TABLE experimental_search_attempts (id TEXT PRIMARY KEY)")
     db.execute("CREATE VIEW experimental_search_shadow AS SELECT id FROM search_capabilities")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0020_child_memory_record_auth",
+            "0021_child_memory_locators",
         )
 
 
 def test_revision_0001_ignores_tables_added_to_future_application_metadata(
     tmp_path: Path,
 ) -> None:
     future = Table("future_phase_table", metadata, Column("id", Integer, primary_key=True))
     try:
         path = _private_path(tmp_path, "frozen-0001.db")
         command.upgrade(_config(path), "0001_foundation")
@@ -2012,21 +2016,21 @@ def test_downgrade_ddl_is_atomic_when_revision_fails(
         raise RuntimeError("injected downgrade failure")
 
     monkeypatch.setattr(MetaData, "drop_all", drop_then_fail)
     with pytest.raises(RuntimeError, match="injected downgrade failure"):
         command.downgrade(config, "base")
 
     db = open_sqlcipher(path, KEY)
     assert _non_sqlite_tables(db) == EXPECTED_HEAD_TABLES
     assert _triggers(db) == EXPECTED_HEAD_TRIGGERS
     assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-        ("0020_child_memory_record_auth",)
+        ("0021_child_memory_locators",)
     ]
     db.close()
 
 
 def test_enrollment_template_binding_columns_are_migrated(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "biometric-template-binding.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
@@ -2089,21 +2093,21 @@ def test_enrollment_template_binding_columns_are_migrated(
     db = open_sqlcipher(path, KEY)
     reupgraded_template_columns = {
         str(row[1]): tuple(row) for row in db.execute("PRAGMA table_info('biometric_templates')")
     }
     reupgraded_enrollment_columns = {
         str(row[1]): tuple(row) for row in db.execute("PRAGMA table_info('enrollment_sessions')")
     }
     assert "enrollment_session_id" in reupgraded_template_columns
     assert "synthetic_template_id" in reupgraded_enrollment_columns
     assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-        ("0020_child_memory_record_auth",)
+        ("0021_child_memory_locators",)
     ]
     db.close()
 
 
 def test_0007_adds_content_minimized_privacy_post_response_jobs(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "privacy-post-response.db")
     config = _config(path)
     command.upgrade(config, "0007_privacy_post_response_jobs")

## tests/integration/storage/test_owner_action_sessions.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/storage/test_owner_action_sessions.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_action_sessions.py
index 29c6bfd..23a44a9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/storage/test_owner_action_sessions.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_action_sessions.py
@@ -259,13 +259,13 @@ def test_downgrade_refuses_admin_backed_proposals(migrated_database):
     with migrated_database.engine.begin() as connection:
         _insert_raw(connection, values)
     with pytest.raises(RuntimeError, match="admin-backed action proposal downgrade refused"):
         command.downgrade(_config(migrated_database.path), "0014_argon2id_human_credentials")
     with migrated_database.engine.connect() as connection:
         assert connection.exec_driver_sql(
             "SELECT admin_session_id FROM action_proposals"
         ).scalar_one() == _owner_auth_uuid(9103)
         assert (
             connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
-            == "0020_child_memory_record_auth"
+            == "0021_child_memory_locators"
         )
         assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []

## tests/integration/storage/test_durable_face_liveness.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/storage/test_durable_face_liveness.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_durable_face_liveness.py
index 9f13e9e..80f8e45 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/storage/test_durable_face_liveness.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_durable_face_liveness.py
@@ -629,14 +629,14 @@ async def test_storage_and_public_audit_retain_no_observations_or_raw_binding(
             supplied.proposal_id,
             supplied.turn_id,
             supplied.idempotency_key,
             supplied.session_id,
             supplied.subject_id,
         ):
             assert raw_id is not None
             assert str(raw_id) not in retained
         assert '"steps"' not in retained
         assert "blink" not in retained
-        assert revision == "0020_child_memory_record_auth"
+        assert revision == "0021_child_memory_locators"
         assert "identity_challenges" not in tables
     finally:
         await factory.aclose()

## tests/integration/storage/test_enrolled_face_templates.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/storage/test_enrolled_face_templates.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_enrolled_face_templates.py
index 2e42bfe..92cd0e8 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/storage/test_enrolled_face_templates.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_enrolled_face_templates.py
@@ -372,21 +372,21 @@ async def test_reader_scope_filters_and_operations_do_not_write(
             )
             assert result.templates == ()
         assert await enrolled.reader.revalidate(enrolled.snapshot) == enrolled.snapshot
         assert _counts(migrated_database) == before
         assert not any(
             hasattr(enrolled.reader, name) for name in ("insert", "update", "delete", "decrypt")
         )
         with migrated_database.engine.connect() as connection:
             assert (
                 connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
-                == "0020_child_memory_record_auth"
+                == "0021_child_memory_locators"
             )
 
 
 @pytest.mark.asyncio
 @pytest.mark.parametrize("state", ("calibrating", "revoked", "expired"))
 async def test_unapproved_revoked_or_expired_template_is_not_eligible(
     migrated_database: MigratedDatabase,
     clock,
     state: str,
 ) -> None:

## tests/integration/deploy/test_core_macos_lifecycle.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/deploy/test_core_macos_lifecycle.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/deploy/test_core_macos_lifecycle.py
index ea05e67..c3e3535 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/deploy/test_core_macos_lifecycle.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/deploy/test_core_macos_lifecycle.py
@@ -667,21 +667,21 @@ def test_storage_migration_graph_rejects_non_linear_edge(tmp_path: Path) -> None
 
     with pytest.raises(InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_linear_migration_graph(versions)
 
 
 def test_storage_migration_graph_accepts_packaged_current_authoritative_head() -> None:
     root = Path(__file__).resolve().parents[3]
 
     assert (
         storage_commands._verify_linear_migration_graph(root / "apps/core/migrations/versions")
-        == "0020_child_memory_record_auth"
+        == "0021_child_memory_locators"
     )
 
 
 def test_storage_migration_graph_derives_newer_linear_authoritative_heads(tmp_path: Path) -> None:
     versions = tmp_path / "versions"
     versions.mkdir()
     previous: str | None = None
     for number in range(1, 13):
         revision = f"{number:04d}_migration"
         (versions / f"{revision}.py").write_text(

## tests/security/test_identity_negative_reachability.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/security/test_identity_negative_reachability.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_identity_negative_reachability.py
index c2ed0cf..269dd91 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/security/test_identity_negative_reachability.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_identity_negative_reachability.py
@@ -190,15 +190,15 @@ async def test_head_migrated_sqlcipher_schema_excludes_unknown_candidates(tmp_pa
                 "SELECT version_num FROM alembic_version"
             ).scalar_one()
             schema = [
                 dict(row)
                 for row in connection.exec_driver_sql(
                     "SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"
                 ).mappings()
             ]
 
         assert isinstance(cipher_version, str) and cipher_version
-        assert revision == "0020_child_memory_record_auth"
+        assert revision == "0021_child_memory_locators"
         tables = {row["name"] for row in schema if row["type"] == "table"}
         assert {"subjects", "biometric_templates", "enrollment_sessions"} <= tables
         assert "unknown_identity_candidates" not in tables
         _assert_no_passive_identity(schema)

## tests/security/test_scenario_guard.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/security/test_scenario_guard.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_scenario_guard.py
index 49eaea7..f7418eb 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/security/test_scenario_guard.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_scenario_guard.py
@@ -1389,26 +1389,28 @@ with Path(os.environ["TUNTUN_UV_LOG"]).open("a", encoding="utf-8") as handle:
     assert "0011_local_presence_recovery" in makefile
     assert "0012_managed_backups" in makefile
     assert "0013_restore_webauthn_challenge_compat" in makefile
     assert "0014_argon2id_human_credentials" in makefile
     assert "0015_owner_action_sessions" in makefile
     assert "0016_private_beta_child_trial_consent" in makefile
     assert "0017_failed_backup_creation" in makefile
     assert "0018_owner_backup_page_index" in makefile
     assert "0019_child_memory_proposal_auth" in makefile
     assert "0020_child_memory_record_auth" in makefile
-    assert '[("0020_child_memory_record_auth",)]' in makefile
+    assert "0021_child_memory_locators" in makefile
+    assert '[("0021_child_memory_locators",)]' in makefile
     assert "private_beta_child_trial" in makefile
     assert "guardian_generation IS NOT NULL" in makefile
     assert '"lifecycle_action_results" in lifecycle_tables' in makefile
     assert '"local_presence_receipts" in lifecycle_tables' in makefile
     assert '"managed_backups" in lifecycle_tables' in makefile
+    assert '"child_memory_approval_locators" in lifecycle_tables' in makefile
     assert '"synthetic_template_id" in enrollment_columns' in makefile
     assert '"enrollment_session_id" in template_columns' in makefile
     assert '"content_json" in memory_columns' in makefile
     assert '"confidence_micros" in proposal_columns' in makefile
     assert '{"state", "claim_id", "announcement_receipt_id"} <= timer_columns' in makefile
     assert (
         '{"admin_session_id", "owner_generation", "intent_commitment_hmac"} <= prepared_columns'
         in makefile
     )
     assert '("admin_sessions", "admin_session_id", "id") in lan_session_fk' in makefile
@@ -1474,20 +1476,23 @@ with Path(os.environ["TUNTUN_UV_LOG"]).open("a", encoding="utf-8") as handle:
     )
     assert force_include["migrations/versions/0018_owner_backup_page_index.py"] == (
         "tuntun_core/_migration_assets/migrations/versions/0018_owner_backup_page_index.py"
     )
     assert force_include["migrations/versions/0019_child_memory_proposal_auth.py"] == (
         "tuntun_core/_migration_assets/migrations/versions/0019_child_memory_proposal_auth.py"
     )
     assert force_include["migrations/versions/0020_child_memory_record_auth.py"] == (
         "tuntun_core/_migration_assets/migrations/versions/0020_child_memory_record_auth.py"
     )
+    assert force_include["migrations/versions/0021_child_memory_locators.py"] == (
+        "tuntun_core/_migration_assets/migrations/versions/0021_child_memory_locators.py"
+    )
     assert all("policies/default.yaml" not in source for source in force_include)
 
 
 def test_guard_is_active_before_a_failing_yaml_import_and_error_is_content_free(
     tmp_path: Path,
 ) -> None:
     shadow = tmp_path / "shadow"
     shadow.mkdir()
     marker = tmp_path / "guard-state.txt"
     (shadow / "yaml.py").write_text(
