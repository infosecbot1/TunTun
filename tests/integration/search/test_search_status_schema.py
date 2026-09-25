from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from alembic.operations import Operations
from sqlcipher3 import dbapi2 as sqlcipher3  # type: ignore[import-untyped]
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.adapters.sqlcipher.migrations import upgrade_encrypted

_KEY = bytes(range(32))
_PREVIOUS = "0022_owner_approval_evidence"
_HEAD = "0023_search_status_lifecycle"
_CURRENT_HEAD = "0026_owner_lockout_transaction"
_NOW = "2026-09-23T09:00:00.000000Z"
_TABLES = (
    "search_status_coverage",
    "search_status_household",
    "search_status_current",
    "search_status_route_index",
)
_TERMINAL = ("answered", "rejected", "no_web", "interrupted", "failed")
_ACTIVE = ("starting", "deciding", "reserved", "first_pass", "validating", "closing")
_UUID_FIELDS = {
    "search_status_household": ("household_id", "current_operation_id"),
    "search_status_current": (
        "household_id",
        "operation_id",
        "turn_id",
        "context_session_id",
        "reservation_id",
        "route_authorization_id",
        "receipt_id",
        "decision_audit_receipt_id",
    ),
    "search_status_route_index": (
        "route_authorization_id",
        "household_id",
        "turn_id",
        "reservation_id",
        "receipt_id",
        "operation_id",
    ),
}
_NULLABLE_UUID_FIELDS = {
    ("search_status_household", "current_operation_id"),
    *(
        ("search_status_current", name)
        for name in (
            "context_session_id",
            "reservation_id",
            "route_authorization_id",
            "receipt_id",
            "decision_audit_receipt_id",
        )
    ),
    ("search_status_route_index", "receipt_id"),
    ("search_status_route_index", "operation_id"),
}
_TIME_FIELDS = (
    ("search_status_current", "admitted_at"),
    ("search_status_current", "transitioned_at"),
    ("search_status_route_index", "issued_at"),
)
_INTEGER_FIELDS = (
    ("search_status_coverage", "singleton"),
    ("search_status_coverage", "projection_version"),
    ("search_status_coverage", "writer_protocol_version"),
    ("search_status_coverage", "admission_baseline"),
    ("search_status_coverage", "installed_route_count"),
    ("search_status_coverage", "installed_receipt_count"),
    ("search_status_household", "last_sequence"),
    ("search_status_household", "current_sequence"),
    ("search_status_current", "admission_sequence"),
    ("search_status_current", "revision"),
    ("search_status_current", "validation_entered"),
    ("search_status_current", "cleanup_complete"),
    ("search_status_route_index", "admission_sequence"),
    ("search_status_route_index", "revision"),
    ("search_status_route_index", "validation_entered"),
)


def _uuid(value: int) -> bytes:
    return UUID(int=value).bytes


def _config(path: Path) -> Config:
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = path
    config.attributes["sqlcipher_key"] = _KEY
    return config


def _insert(db: sqlcipher3.Connection, table: str, values: dict[str, object]) -> None:
    # These identifiers are fixed test data, never application input.
    db.execute(
        f"INSERT INTO {table} ({','.join(values)}) VALUES ({','.join('?' for _ in values)})",
        tuple(values.values()),
    )


def _household(offset: int = 0, **changes: object) -> dict[str, object]:
    values: dict[str, object] = dict(
        household_id=_uuid(offset + 1),
        last_sequence=1,
        current_operation_id=None,
        current_sequence=None,
    )
    values.update(changes)
    return values


def _current(offset: int = 0, **changes: object) -> dict[str, object]:
    values: dict[str, object] = dict(
        household_id=_uuid(offset + 1),
        operation_id=_uuid(offset + 2),
        admission_sequence=1,
        turn_id=_uuid(offset + 3),
        context_session_id=_uuid(offset + 4),
        revision=0,
        phase="starting",
        validation_entered=0,
        cleanup_complete=0,
        admitted_at=_NOW,
        transitioned_at=_NOW,
        reservation_id=None,
        route_authorization_id=None,
        receipt_id=None,
        decision_audit_receipt_id=None,
    )
    values.update(changes)
    return values


def _route(offset: int = 0, *, legacy: bool = False, **changes: object) -> dict[str, object]:
    values: dict[str, object] = dict(
        route_authorization_id=_uuid(offset + 6),
        household_id=_uuid(offset + 1),
        turn_id=_uuid(offset + 3),
        reservation_id=_uuid(offset + 5),
        issued_at=_NOW,
        receipt_id=None,
        ordering_kind="legacy_issue_time" if legacy else "admission_sequence",
        operation_id=None if legacy else _uuid(offset + 2),
        admission_sequence=None if legacy else 1,
        revision=0,
        phase=None if legacy else "reserved",
        validation_entered=None if legacy else 0,
    )
    values.update(changes)
    return values


def _candidate(db: sqlcipher3.Connection, table: str) -> dict[str, object]:
    if table == "search_status_coverage":
        db.execute("DELETE FROM search_status_coverage")
        return dict(
            singleton=1,
            projection_version=1,
            writer_protocol_version=1,
            state="complete",
            admission_baseline=0,
            installed_route_count=0,
            installed_receipt_count=0,
        )
    if table == "search_status_household":
        return _household(current_operation_id=_uuid(2), current_sequence=1)
    if table == "search_status_current":
        _insert(db, "search_status_household", _household())
        return _current(
            phase="validating",
            validation_entered=1,
            reservation_id=_uuid(5),
            route_authorization_id=_uuid(6),
        )
    assert table == "search_status_route_index"
    return _route()


def _schema(db: sqlcipher3.Connection) -> list[tuple[object, ...]]:
    return db.execute(
        "SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"
    ).fetchall()


def _source_rows(db: sqlcipher3.Connection) -> list[tuple[object, ...]]:
    return db.execute("SELECT * FROM runtime_settings ORDER BY key").fetchall()


def _previous_database(tmp_path: Path) -> Path:
    private = tmp_path / "private"
    private.mkdir(mode=0o700)
    path = private / "search-status.db"
    command.upgrade(_config(path), _PREVIOUS)
    db = open_sqlcipher(path, _KEY)
    try:
        # Deliberately not authentic search contracts: migration must neither
        # parse nor bless legacy data. Owned repository installation does that.
        for prefix in (
            "search.route.authorization.",
            "search.receipt.",
            "search.route.revocation.",
            "budget.turn.",
            "unrelated.fixture.",
        ):
            _insert(
                db,
                "runtime_settings",
                dict(
                    key=prefix + str(UUID(int=91)),
                    value_json='{"synthetic":"unchanged pre-migration bytes"}',
                    version=7,
                    updated_at=_NOW,
                ),
            )
        db.execute("CREATE INDEX fixture_search_source_version ON runtime_settings(version)")
        for action in ("UPDATE", "DELETE"):
            db.execute(
                f"CREATE TRIGGER fixture_search_source_no_{action.lower()} "
                f"BEFORE {action} ON runtime_settings "
                "BEGIN SELECT RAISE(ABORT,'fixture source must remain unchanged'); END"
            )
    finally:
        db.close()
    return path


@pytest.fixture(scope="module")
def schema_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = _previous_database(tmp_path_factory.mktemp("search-status-schema"))
    command.upgrade(_config(path), _HEAD)
    return path


@pytest.fixture
def db(schema_path: Path) -> Iterator[sqlcipher3.Connection]:
    connection = open_sqlcipher(schema_path, _KEY)
    try:
        connection.execute("BEGIN")
        yield connection
    finally:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        connection.close()


def test_upgrade_creates_only_incomplete_schema_and_preserves_sources(tmp_path: Path) -> None:
    sidecar_table = "search_operation_subject_bindings"
    lockout_tables = {
        "owner_admin_recovery_epochs",
        "owner_lockout_runs",
        "owner_lockout_retirement_snapshots",
        "owner_lockout_retirement_receipts",
        "owner_lockout_login_evidence",
        "owner_lockout_qualifications",
    }
    markers = {
        "authentication_grants": "revoked_at",
        "prepared_mutations": "authority_retired_at",
        "action_proposals": "authority_retired_at",
    }
    changed_tables = set(markers) | {"webauthn_challenges"}
    changed_objects = {("table", name) for name in changed_tables} | {
        ("index", "ix_webauthn_challenges_expiry"),
        ("index", "ix_webauthn_challenges_subject"),
    }

    def structure(
        db: sqlcipher3.Connection, table: str
    ) -> tuple[
        list[tuple[object, ...]],
        list[tuple[object, ...]],
        list[tuple[bool, tuple[object, ...], bool]],
    ]:
        return (
            db.execute(f"PRAGMA table_xinfo({table})").fetchall(),
            sorted(tuple(row[2:]) for row in db.execute(f"PRAGMA foreign_key_list({table})")),
            sorted(
                (
                    bool(row[2]),
                    tuple(part[2] for part in db.execute(f"PRAGMA index_info('{row[1]}')")),
                    bool(row[4]),
                )
                for row in db.execute(f"PRAGMA index_list({table})")
            ),
        )

    path = _previous_database(tmp_path)
    connection = open_sqlcipher(path, _KEY)
    try:
        before_rows = _source_rows(connection)
        before_schema = _schema(connection)
        before_structure = {table: structure(connection, table) for table in changed_tables}
        before_legacy_rows = {
            table: connection.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()
            for table in changed_tables
        }
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone() == (
            _PREVIOUS,
        )
    finally:
        connection.close()
    backup = path.with_name("before-search-status.db")
    upgrade_encrypted(path, _KEY, backup)
    connection = open_sqlcipher(path, _KEY)
    try:
        after_schema = _schema(connection)
        names = {row[1] for row in after_schema if row[0] == "table"}
        assert set(_TABLES) <= names
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone() == (
            _CURRENT_HEAD,
        )
        assert _source_rows(connection) == before_rows
        added_tables = set(_TABLES) | {"installation_ownership", sidecar_table} | lockout_tables
        assert names == {row[1] for row in before_schema if row[0] == "table"} | added_tables
        assert [
            row
            for row in after_schema
            if row[2] not in added_tables and (row[0], row[1]) not in changed_objects
        ] == [row for row in before_schema if (row[0], row[1]) not in changed_objects]
        for table in changed_tables:
            columns, foreign_keys, indexes = structure(connection, table)
            old_columns, old_foreign_keys, old_indexes = before_structure[table]
            assert foreign_keys == old_foreign_keys
            assert indexes == old_indexes
            if table in markers:
                assert columns[:-1] == old_columns
                assert columns[-1] == (len(old_columns), markers[table], "TEXT", 0, None, 0, 0)
                assert connection.execute(
                    f"SELECT COUNT(*) FROM {table} WHERE {markers[table]} IS NOT NULL"
                ).fetchone() == (0,)
            else:
                assert columns == old_columns
            selected = ",".join('"' + str(row[1]) + '"' for row in old_columns)
            assert (
                connection.execute(f"SELECT {selected} FROM {table} ORDER BY id").fetchall()
                == before_legacy_rows[table]
            )
        assert {(row[0], row[1], row[2]) for row in after_schema if row[2] == sidecar_table} == {
            ("table", sidecar_table, sidecar_table),
            ("index", "sqlite_autoindex_search_operation_subject_bindings_1", sidecar_table),
            ("index", "sqlite_autoindex_search_operation_subject_bindings_2", sidecar_table),
            ("index", "search_operation_subject_target", sidecar_table),
            ("trigger", "search_operation_subject_no_update", sidecar_table),
            ("trigger", "search_operation_subject_owned_no_delete", sidecar_table),
        }
        for table in lockout_tables:
            assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,)
        assert connection.execute("SELECT * FROM search_status_coverage").fetchall() == [
            (1, 1, 1, "incomplete", 0, None, None)
        ]
        for table in _TABLES[1:]:
            assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,)
        assert connection.execute(
            "SELECT COUNT(*) FROM search_operation_subject_bindings"
        ).fetchone() == (0,)
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        connection.close()
    copied = open_sqlcipher(backup, _KEY)
    try:
        assert _source_rows(copied) == before_rows
        assert _schema(copied) == before_schema
        assert copied.execute("SELECT version_num FROM alembic_version").fetchone() == (_PREVIOUS,)
    finally:
        copied.close()


def test_downgrade_removes_only_own_schema_and_reupgrade_stays_incomplete(tmp_path: Path) -> None:
    path = _previous_database(tmp_path)
    connection = open_sqlcipher(path, _KEY)
    try:
        before_rows, before_schema = _source_rows(connection), _schema(connection)
    finally:
        connection.close()
    command.upgrade(_config(path), _HEAD)
    connection = open_sqlcipher(path, _KEY)
    try:
        _insert(connection, "search_status_household", _household())
        _insert(connection, "search_status_current", _current())
        _insert(connection, "search_status_route_index", _route(legacy=True))
    finally:
        connection.close()
    command.downgrade(_config(path), _PREVIOUS)
    connection = open_sqlcipher(path, _KEY)
    try:
        assert _source_rows(connection) == before_rows
        assert _schema(connection) == before_schema
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone() == (
            _PREVIOUS,
        )
    finally:
        connection.close()
    command.upgrade(_config(path), _HEAD)
    connection = open_sqlcipher(path, _KEY)
    try:
        assert connection.execute("SELECT * FROM search_status_coverage").fetchall() == [
            (1, 1, 1, "incomplete", 0, None, None)
        ]
        for table in _TABLES[1:]:
            assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,)
        assert _source_rows(connection) == before_rows
    finally:
        connection.close()


def test_exact_columns_nullability_unique_keys_indexes_and_foreign_keys(
    db: sqlcipher3.Connection,
) -> None:
    columns = {
        "search_status_coverage": (
            ("singleton", "INTEGER", 1),
            ("projection_version", "INTEGER", 1),
            ("writer_protocol_version", "INTEGER", 1),
            ("state", "TEXT", 1),
            ("admission_baseline", "INTEGER", 1),
            ("installed_route_count", "INTEGER", 0),
            ("installed_receipt_count", "INTEGER", 0),
        ),
        "search_status_household": (
            ("household_id", "BLOB", 1),
            ("last_sequence", "INTEGER", 1),
            ("current_operation_id", "BLOB", 0),
            ("current_sequence", "INTEGER", 0),
        ),
        "search_status_current": (
            ("household_id", "BLOB", 1),
            ("operation_id", "BLOB", 1),
            ("admission_sequence", "INTEGER", 1),
            ("turn_id", "BLOB", 1),
            ("context_session_id", "BLOB", 0),
            ("revision", "INTEGER", 1),
            ("phase", "TEXT", 1),
            ("validation_entered", "INTEGER", 1),
            ("cleanup_complete", "INTEGER", 1),
            ("admitted_at", "TEXT", 1),
            ("transitioned_at", "TEXT", 1),
            ("reservation_id", "BLOB", 0),
            ("route_authorization_id", "BLOB", 0),
            ("receipt_id", "BLOB", 0),
            ("decision_audit_receipt_id", "BLOB", 0),
        ),
        "search_status_route_index": (
            ("route_authorization_id", "BLOB", 1),
            ("household_id", "BLOB", 1),
            ("turn_id", "BLOB", 1),
            ("reservation_id", "BLOB", 1),
            ("issued_at", "TEXT", 1),
            ("receipt_id", "BLOB", 0),
            ("ordering_kind", "TEXT", 1),
            ("operation_id", "BLOB", 0),
            ("admission_sequence", "INTEGER", 0),
            ("revision", "INTEGER", 1),
            ("phase", "TEXT", 0),
            ("validation_entered", "INTEGER", 0),
        ),
    }
    primary = {
        "search_status_coverage": ("singleton",),
        "search_status_household": ("household_id",),
        "search_status_current": ("household_id",),
        "search_status_route_index": ("route_authorization_id",),
    }
    unique = {
        "search_status_household": {("household_id",)},
        "search_status_current": {
            ("household_id",),
            ("operation_id",),
            ("reservation_id",),
            ("route_authorization_id",),
            ("receipt_id",),
            ("decision_audit_receipt_id",),
            ("household_id", "operation_id", "admission_sequence"),
        },
        "search_status_route_index": {
            ("route_authorization_id",),
            ("reservation_id",),
            ("receipt_id",),
            ("operation_id",),
            ("household_id", "admission_sequence"),
        },
    }
    for table in _TABLES:
        info = db.execute(f"PRAGMA table_info({table})").fetchall()
        assert tuple((row[1], row[2], row[3]) for row in info) == columns[table]
        assert tuple(row[1] for row in info if row[5]) == primary[table]
        if table in unique:
            indexes = db.execute(f"PRAGMA index_list({table})").fetchall()
            assert {
                tuple(row[2] for row in db.execute(f"PRAGMA index_info('{item[1]}')"))
                for item in indexes
                if item[2]
            } == unique[table]
        foreign_keys = db.execute(f"PRAGMA foreign_key_list({table})").fetchall()
        expected_fk = (
            {("search_status_household", "household_id", "household_id", "RESTRICT")}
            if table == "search_status_current"
            else set()
        )
        assert {(row[2], row[3], row[4], row[6]) for row in foreign_keys} == expected_fk
    indexes = db.execute("PRAGMA index_list(search_status_route_index)").fetchall()
    assert {row[1] for row in indexes if row[4]} == {
        "search_status_legacy_order",
        "search_status_new_order",
    }
    for name, kind, order in (
        (
            "search_status_legacy_order",
            "legacy_issue_time",
            (("household_id", 0), ("issued_at", 1), ("route_authorization_id", 1)),
        ),
        (
            "search_status_new_order",
            "admission_sequence",
            (("household_id", 0), ("admission_sequence", 1)),
        ),
    ):
        assert (
            tuple((row[2], row[3]) for row in db.execute(f"PRAGMA index_xinfo({name})") if row[5])
            == order
        )
        ddl = db.execute("SELECT sql FROM sqlite_master WHERE name=?", (name,)).fetchone()[0]
        assert "".join(ddl.split()).endswith(f"WHEREordering_kind='{kind}'")


@pytest.mark.parametrize(
    ("table", "field"),
    [(table, field) for table, fields in _UUID_FIELDS.items() for field in fields],
)
def test_every_uuid_has_exact_blob_nonzero_shape_check(
    db: sqlcipher3.Connection, table: str, field: str
) -> None:
    ddl = db.execute("SELECT sql FROM sqlite_master WHERE name=?", (table,)).fetchone()[0]
    compact = "".join(ddl.split())
    shape = (
        f"typeof({field})='blob'ANDlength({field})=16"
        f"AND{field}<>X'00000000000000000000000000000000'"
    )
    expected = (
        f"CHECK({field}ISNULLOR({shape}))"
        if (table, field) in _NULLABLE_UUID_FIELDS
        else f"CHECK({shape})"
    )
    assert expected in compact


@pytest.mark.parametrize(
    ("table", "field"),
    [(table, field) for table, fields in _UUID_FIELDS.items() for field in fields],
)
@pytest.mark.parametrize(
    "value",
    (
        str(UUID(int=2)),
        b"",
        b"x" * 15,
        b"x" * 17,
        bytes(16),
        1,
    ),
)
def test_every_uuid_rejects_wrong_stored_type_length_or_nil(
    db: sqlcipher3.Connection, table: str, field: str, value: object
) -> None:
    values = _candidate(db, table)
    values[field] = value
    with pytest.raises(sqlcipher3.IntegrityError, match="CHECK|NOT NULL"):
        _insert(db, table, values)


@pytest.mark.parametrize(
    ("table", "field"),
    [
        (table, field)
        for table, fields in _UUID_FIELDS.items()
        for field in fields
        if (table, field) not in _NULLABLE_UUID_FIELDS
    ],
)
def test_required_uuid_rejects_null(db: sqlcipher3.Connection, table: str, field: str) -> None:
    values = _candidate(db, table)
    values[field] = None
    with pytest.raises(sqlcipher3.IntegrityError, match="NOT NULL"):
        _insert(db, table, values)


@pytest.mark.parametrize(("table", "field"), _TIME_FIELDS)
@pytest.mark.parametrize(
    "value",
    (
        None,
        _NOW.encode(),
        _NOW[:-1],
        _NOW + "x",
        _NOW + "\x00hidden",
        "é" + _NOW[1:],
        1,
    ),
)
def test_timestamp_storage_requires_27_text_bytes(
    db: sqlcipher3.Connection, table: str, field: str, value: object
) -> None:
    values = _candidate(db, table)
    values[field] = value
    with pytest.raises(sqlcipher3.IntegrityError, match="CHECK|NOT NULL"):
        _insert(db, table, values)


@pytest.mark.parametrize(("table", "field"), _TIME_FIELDS)
def test_timestamp_shape_does_not_claim_calendar_authenticity(
    db: sqlcipher3.Connection, table: str, field: str
) -> None:
    values = _candidate(db, table)
    values[field] = "2026-99-99T99:99:99.999999Z"
    _insert(db, table, values)
    assert db.execute(f"SELECT {field} FROM {table}").fetchone() == (values[field],)


@pytest.mark.parametrize(
    ("table", "field", "value"),
    [
        (table, field, value)
        for table, field in _INTEGER_FIELDS
        for value in (-1, 1.5, "not-an-integer", b"1", None)
        if not (table == "search_status_coverage" and field == "singleton" and value is None)
    ],
)
def test_integer_storage_and_lower_bounds(
    db: sqlcipher3.Connection, table: str, field: str, value: object
) -> None:
    values = _candidate(db, table)
    values[field] = value
    with pytest.raises(sqlcipher3.IntegrityError):
        _insert(db, table, values)


@pytest.mark.parametrize(
    "changes",
    (
        {"singleton": 2},
        {"projection_version": 2},
        {"writer_protocol_version": 2},
        {"admission_baseline": 1},
        {"state": "unknown"},
        {"state": None},
        {"state": b"complete"},
        {"state": "incomplete", "installed_route_count": 0, "installed_receipt_count": None},
        {"state": "incomplete", "installed_route_count": None, "installed_receipt_count": 0},
        {"state": "incomplete", "installed_route_count": 0, "installed_receipt_count": 0},
        {"state": "complete", "installed_route_count": None, "installed_receipt_count": None},
        {"state": "complete", "installed_route_count": None},
        {"state": "complete", "installed_receipt_count": None},
    ),
)
def test_coverage_versions_state_and_null_discrimination(
    db: sqlcipher3.Connection, changes: dict[str, object]
) -> None:
    values = _candidate(db, "search_status_coverage")
    values.update(changes)
    with pytest.raises(sqlcipher3.IntegrityError):
        _insert(db, "search_status_coverage", values)


def test_coverage_valid_incomplete_complete_and_singleton(db: sqlcipher3.Connection) -> None:
    assert db.execute("SELECT * FROM search_status_coverage").fetchone() == (
        1,
        1,
        1,
        "incomplete",
        0,
        None,
        None,
    )
    db.execute(
        "UPDATE search_status_coverage SET state='complete',"
        "installed_route_count=3,installed_receipt_count=2"
    )
    assert db.execute("SELECT * FROM search_status_coverage").fetchone() == (
        1,
        1,
        1,
        "complete",
        0,
        3,
        2,
    )
    with pytest.raises(sqlcipher3.IntegrityError):
        db.execute("INSERT INTO search_status_coverage VALUES(1,1,1,'incomplete',0,NULL,NULL)")


@pytest.mark.parametrize(
    "changes",
    (
        {"current_operation_id": _uuid(2), "current_sequence": None},
        {"current_operation_id": None, "current_sequence": 1},
        {"current_operation_id": _uuid(2), "current_sequence": 0},
        {"current_operation_id": _uuid(2), "current_sequence": 2},
    ),
)
def test_household_pointer_requires_paired_bounded_sequence(
    db: sqlcipher3.Connection, changes: dict[str, object]
) -> None:
    with pytest.raises(sqlcipher3.IntegrityError):
        _insert(db, "search_status_household", _household(**changes))


def test_valid_watermarks_and_sql_integer_affinity(db: sqlcipher3.Connection) -> None:
    _insert(db, "search_status_household", _household(last_sequence=0))
    _insert(
        db,
        "search_status_household",
        _household(10, last_sequence="1", current_operation_id=_uuid(12), current_sequence=True),
    )
    assert db.execute(
        "SELECT typeof(last_sequence),typeof(current_sequence),last_sequence,current_sequence "
        "FROM search_status_household WHERE household_id=?",
        (_uuid(11),),
    ).fetchone() == ("integer", "integer", 1, 1)
    # Exact Python bool/int admission belongs to repository validation, not affinity.
    values = _candidate(db, "search_status_coverage")
    values["singleton"] = None
    _insert(db, "search_status_coverage", values)
    assert db.execute(
        "SELECT typeof(singleton),singleton FROM search_status_coverage"
    ).fetchone() == ("integer", 1)
    # INTEGER PRIMARY KEY allocates a rowid for a bound NULL; stored NULL is absent.


@pytest.mark.parametrize(
    "changes",
    (
        {"admission_sequence": 0},
        {"phase": "unknown"},
        {"phase": None},
        {"phase": b"starting"},
        {"validation_entered": 2},
        {"cleanup_complete": 2},
        {"phase": "validating", "validation_entered": 0},
        {"cleanup_complete": 1},
        {"phase": "closing", "cleanup_complete": 1},
        {"receipt_id": _uuid(7)},
        {"route_authorization_id": _uuid(6)},
        {"phase": "answered", "validation_entered": 1, "context_session_id": None},
        {"phase": "rejected", "validation_entered": 1, "context_session_id": None},
        {
            "phase": "answered",
            "validation_entered": 0,
            "context_session_id": None,
            "reservation_id": _uuid(5),
            "route_authorization_id": _uuid(6),
            "receipt_id": _uuid(7),
        },
        {"decision_audit_receipt_id": _uuid(8)},
    ),
)
def test_current_phase_flags_dependencies_and_reserved_audit_slot(
    db: sqlcipher3.Connection, changes: dict[str, object]
) -> None:
    _insert(db, "search_status_household", _household())
    with pytest.raises(sqlcipher3.IntegrityError):
        _insert(db, "search_status_current", _current(**changes))


@pytest.mark.parametrize("phase", _ACTIVE + _TERMINAL)
def test_each_phase_accepts_its_context_shape_and_rejects_the_opposite(
    db: sqlcipher3.Connection, phase: str
) -> None:
    _insert(db, "search_status_household", _household())
    terminal = phase in _TERMINAL
    validation = phase in ("validating", "answered", "rejected")
    sources = phase in ("reserved", "first_pass", "validating", "answered", "rejected")
    values = _current(
        phase=phase,
        context_session_id=None if terminal else _uuid(4),
        validation_entered=int(validation),
        cleanup_complete=int(terminal),
        reservation_id=_uuid(5) if sources else None,
        route_authorization_id=_uuid(6) if sources else None,
        receipt_id=_uuid(7) if phase in ("answered", "rejected") else None,
    )
    _insert(db, "search_status_current", values)
    with pytest.raises(sqlcipher3.IntegrityError):
        db.execute(
            "UPDATE search_status_current SET context_session_id=?",
            (_uuid(4) if terminal else None,),
        )
    assert db.execute("SELECT phase,context_session_id FROM search_status_current").fetchone() == (
        phase,
        values["context_session_id"],
    )


@pytest.mark.parametrize(
    "changes",
    (
        {"ordering_kind": "unknown"},
        {"ordering_kind": None},
        {"ordering_kind": b"admission_sequence"},
        {"operation_id": None},
        {"admission_sequence": None},
        {"admission_sequence": 0},
        {"phase": None},
        {"phase": "unknown"},
        {"phase": b"reserved"},
        {"validation_entered": None},
        {"validation_entered": 2},
        {"phase": "validating", "validation_entered": 0},
        {"phase": "answered", "validation_entered": 1, "receipt_id": None},
        {"phase": "rejected", "validation_entered": 1, "receipt_id": None},
        {"phase": "answered", "validation_entered": 0, "receipt_id": _uuid(7)},
        {"phase": "rejected", "validation_entered": 0, "receipt_id": _uuid(7)},
    ),
)
def test_new_route_index_requires_every_nonnull_discriminator(
    db: sqlcipher3.Connection, changes: dict[str, object]
) -> None:
    # In particular phase=None must fail, not pass CHECK via SQL's NULL truth value.
    with pytest.raises(sqlcipher3.IntegrityError):
        _insert(db, "search_status_route_index", _route(**changes))


@pytest.mark.parametrize(
    "changes",
    (
        {"operation_id": _uuid(2)},
        {"admission_sequence": 1},
        {"phase": "reserved"},
        {"validation_entered": 0},
    ),
)
def test_legacy_route_index_requires_every_annotation_to_be_null(
    db: sqlcipher3.Connection, changes: dict[str, object]
) -> None:
    with pytest.raises(sqlcipher3.IntegrityError):
        _insert(db, "search_status_route_index", _route(legacy=True, **changes))


def test_valid_legacy_new_and_terminal_route_index_rows(db: sqlcipher3.Connection) -> None:
    _insert(db, "search_status_route_index", _route(legacy=True))
    # Multiple legacy rows in one household deliberately have NULL sequence.
    _insert(db, "search_status_route_index", _route(10, legacy=True, household_id=_uuid(1)))
    _insert(db, "search_status_route_index", _route(20, household_id=_uuid(1)))
    _insert(
        db,
        "search_status_route_index",
        _route(
            30,
            household_id=_uuid(1),
            admission_sequence=2,
            phase="answered",
            validation_entered=1,
            receipt_id=_uuid(37),
        ),
    )
    _insert(
        db,
        "search_status_route_index",
        _route(
            40,
            household_id=_uuid(1),
            admission_sequence=3,
            phase="rejected",
            validation_entered=1,
            receipt_id=_uuid(47),
        ),
    )
    assert db.execute(
        "SELECT ordering_kind,operation_id,admission_sequence,phase,validation_entered "
        "FROM search_status_route_index ORDER BY route_authorization_id"
    ).fetchall() == [
        ("legacy_issue_time", None, None, None, None),
        ("legacy_issue_time", None, None, None, None),
        ("admission_sequence", _uuid(22), 1, "reserved", 0),
        ("admission_sequence", _uuid(32), 2, "answered", 1),
        ("admission_sequence", _uuid(42), 3, "rejected", 1),
    ]


@pytest.mark.parametrize(
    "field",
    (
        "household_id",
        "operation_id",
        "reservation_id",
        "route_authorization_id",
        "receipt_id",
    ),
)
def test_current_unique_bindings(db: sqlcipher3.Connection, field: str) -> None:
    for offset in (0, 10):
        _insert(db, "search_status_household", _household(offset))
    first = _current(
        phase="answered",
        validation_entered=1,
        context_session_id=None,
        reservation_id=_uuid(5),
        route_authorization_id=_uuid(6),
        receipt_id=_uuid(7),
    )
    second = _current(
        10,
        phase="answered",
        validation_entered=1,
        context_session_id=None,
        reservation_id=_uuid(15),
        route_authorization_id=_uuid(16),
        receipt_id=_uuid(17),
    )
    _insert(db, "search_status_current", first)
    second[field] = first[field]
    with pytest.raises(sqlcipher3.IntegrityError, match="UNIQUE"):
        _insert(db, "search_status_current", second)


@pytest.mark.parametrize(
    "fields",
    (
        ("route_authorization_id",),
        ("reservation_id",),
        ("receipt_id",),
        ("operation_id",),
        ("household_id", "admission_sequence"),
    ),
)
def test_route_index_unique_bindings(db: sqlcipher3.Connection, fields: tuple[str, ...]) -> None:
    first, second = _route(receipt_id=_uuid(7)), _route(10, receipt_id=_uuid(17))
    _insert(db, "search_status_route_index", first)
    for field in fields:
        second[field] = first[field]
    with pytest.raises(sqlcipher3.IntegrityError, match="UNIQUE"):
        _insert(db, "search_status_route_index", second)


def test_current_household_fk_restricts_delete_but_retained_index_is_independent(
    db: sqlcipher3.Connection,
) -> None:
    assert db.execute("PRAGMA foreign_keys").fetchone() == (1,)
    with pytest.raises(sqlcipher3.IntegrityError, match="FOREIGN KEY"):
        _insert(db, "search_status_current", _current())
    _insert(db, "search_status_household", _household())
    _insert(db, "search_status_current", _current())
    _insert(db, "search_status_route_index", _route())
    with pytest.raises(sqlcipher3.IntegrityError, match="FOREIGN KEY"):
        db.execute("DELETE FROM search_status_household")
    db.execute("DELETE FROM search_status_current")
    db.execute("DELETE FROM search_status_household")
    assert db.execute("SELECT COUNT(*) FROM search_status_route_index").fetchone() == (1,)
    # No fabricated runtime_settings FK or cascade from the bounded current row.


@pytest.mark.parametrize("direction", ("upgrade", "downgrade"))
def test_revision_failure_rolls_back_schema_sources_and_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, direction: str
) -> None:
    path = _previous_database(tmp_path)
    if direction == "downgrade":
        command.upgrade(_config(path), _HEAD)
    connection = open_sqlcipher(path, _KEY)
    try:
        before_rows, before_schema = _source_rows(connection), _schema(connection)
        before_version = connection.execute("SELECT version_num FROM alembic_version").fetchone()
    finally:
        connection.close()
    method = "create_table" if direction == "upgrade" else "drop_table"
    original = getattr(Operations, method)

    def change_then_fail(
        self: Operations, table_name: str, *args: object, **kwargs: object
    ) -> object:
        result = original(self, table_name, *args, **kwargs)
        if table_name == "search_status_route_index":
            raise RuntimeError("injected search status revision failure")
        return result

    with monkeypatch.context() as patch:
        patch.setattr(Operations, method, change_then_fail)
        with pytest.raises(RuntimeError, match="injected search status revision failure"):
            if direction == "upgrade":
                command.upgrade(_config(path), _HEAD)
            else:
                command.downgrade(_config(path), _PREVIOUS)
    connection = open_sqlcipher(path, _KEY)
    try:
        assert _schema(connection) == before_schema
        assert _source_rows(connection) == before_rows
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone() == (
            before_version
        )
    finally:
        connection.close()
