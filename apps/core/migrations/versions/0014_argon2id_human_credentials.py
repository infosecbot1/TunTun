from __future__ import annotations

from alembic import op
from sqlalchemy.engine import Connection

revision = "0014_argon2id_human_credentials"
down_revision = "0013_restore_webauthn_challenge_compat"
branch_labels = None
depends_on = None

_ARGON2ID_ALLOWED_SCHEMES = (
    "argon2id-v1$m=32768,t=2,p=1",
    "argon2id-v1$m=32768,t=3,p=1",
    "argon2id-v1$m=65536,t=2,p=1",
    "argon2id-v1$m=65536,t=3,p=1",
)
_ARGON2ID_ALLOWED_SCHEME_SQL = ",".join(f"'{scheme}'" for scheme in _ARGON2ID_ALLOWED_SCHEMES)
_ARGON2ID_SCHEME_CHECK = (
    "((factor='passkey' AND verifier_scheme='hmac-sha256') OR "
    "(factor IN ('pin','recovery') AND "
    f"verifier_scheme IN ('scrypt-sha256-v1',{_ARGON2ID_ALLOWED_SCHEME_SQL})))"
)
_ARGON2ID_SALT_CHECK = (
    "typeof(verifier_salt)='blob' AND "
    "((factor='passkey' AND verifier_scheme='hmac-sha256' "
    "AND length(verifier_salt)=0) OR "
    "(factor IN ('pin','recovery') AND verifier_scheme='scrypt-sha256-v1' "
    "AND length(verifier_salt)=16) OR "
    "(factor IN ('pin','recovery') AND "
    f"verifier_scheme IN ({_ARGON2ID_ALLOWED_SCHEME_SQL}) "
    "AND length(verifier_salt)=16))"
)
_LEGACY_SCHEMA_SCHEME_CHECK = "CHECK (verifier_scheme IN ('hmac-sha256','scrypt-sha256-v1'))"
_ARGON2ID_SCHEMA_SCHEME_CHECK = f"CHECK ({_ARGON2ID_SCHEME_CHECK})"
_LEGACY_SCHEMA_SALT_CHECK = (
    "CHECK (typeof(verifier_salt)='blob' AND "
    "((verifier_scheme='hmac-sha256' AND length(verifier_salt)=0) OR "
    "(verifier_scheme='scrypt-sha256-v1' AND length(verifier_salt)=16)))"
)
_ARGON2ID_SCHEMA_SALT_CHECK = f"CHECK ({_ARGON2ID_SALT_CHECK})"


def upgrade() -> None:
    _reject_incompatible_existing_auth_credentials()
    _rewrite_auth_credentials_schema(
        expected_scheme_check=_LEGACY_SCHEMA_SCHEME_CHECK,
        replacement_scheme_check=_ARGON2ID_SCHEMA_SCHEME_CHECK,
        expected_salt_check=_LEGACY_SCHEMA_SALT_CHECK,
        replacement_salt_check=_ARGON2ID_SCHEMA_SALT_CHECK,
    )


def downgrade() -> None:
    connection = op.get_bind()
    argon2id_rows = connection.exec_driver_sql(
        "SELECT COUNT(*) FROM auth_credentials WHERE verifier_scheme LIKE 'argon2id-v1$%'"
    ).scalar_one()
    if int(argon2id_rows) != 0:
        raise RuntimeError("argon2id verifier downgrade refused")
    _rewrite_auth_credentials_schema(
        expected_scheme_check=_ARGON2ID_SCHEMA_SCHEME_CHECK,
        replacement_scheme_check=_LEGACY_SCHEMA_SCHEME_CHECK,
        expected_salt_check=_ARGON2ID_SCHEMA_SALT_CHECK,
        replacement_salt_check=_LEGACY_SCHEMA_SALT_CHECK,
    )


def _rewrite_auth_credentials_schema(
    *,
    expected_scheme_check: str,
    replacement_scheme_check: str,
    expected_salt_check: str,
    replacement_salt_check: str,
) -> None:
    connection = op.get_bind()
    current_sql = connection.exec_driver_sql(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='auth_credentials'"
    ).scalar_one()
    if not isinstance(current_sql, str):
        raise RuntimeError("auth_credentials schema unavailable")
    if expected_scheme_check not in current_sql or expected_salt_check not in current_sql:
        raise RuntimeError("auth_credentials schema shape unexpected")
    updated_sql = current_sql.replace(expected_scheme_check, replacement_scheme_check).replace(
        expected_salt_check,
        replacement_salt_check,
    )
    if updated_sql == current_sql:
        raise RuntimeError("auth_credentials schema rewrite did not change")
    schema_version = int(connection.exec_driver_sql("PRAGMA schema_version").scalar_one())
    connection.exec_driver_sql("PRAGMA writable_schema=ON")
    try:
        connection.exec_driver_sql(
            "UPDATE sqlite_master SET sql=? WHERE type='table' AND name='auth_credentials'",
            (updated_sql,),
        )
        connection.exec_driver_sql(f"PRAGMA schema_version={schema_version + 1}")
    finally:
        connection.exec_driver_sql("PRAGMA writable_schema=OFF")
    _require_sqlite_integrity(connection)


def _reject_incompatible_existing_auth_credentials() -> None:
    connection = op.get_bind()
    incompatible_rows = connection.exec_driver_sql(
        "SELECT COUNT(*) FROM auth_credentials "
        f"WHERE NOT ({_ARGON2ID_SCHEME_CHECK} AND {_ARGON2ID_SALT_CHECK})"
    ).scalar_one()
    if int(incompatible_rows) != 0:
        raise RuntimeError("auth credential verifier scheme incompatible")


def _require_sqlite_integrity(connection: Connection) -> None:
    integrity_rows = tuple(
        tuple(row) for row in connection.exec_driver_sql("PRAGMA integrity_check").fetchall()
    )
    if integrity_rows != (("ok",),):
        raise RuntimeError("sqlite integrity check failed after auth credential schema rewrite")
    foreign_key_rows = tuple(
        tuple(row) for row in connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
    )
    if foreign_key_rows != ():
        raise RuntimeError("sqlite foreign key check failed after auth credential schema rewrite")
