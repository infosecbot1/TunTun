from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0023_search_status_lifecycle"
down_revision = "0022_owner_approval_evidence"
branch_labels = None
depends_on = None


def _uuid_check(column: str, *, nullable: bool = False) -> sa.CheckConstraint:
    shape = (
        f"typeof({column})='blob' AND length({column})=16 "
        f"AND {column}<>X'00000000000000000000000000000000'"
    )
    return sa.CheckConstraint(f"{column} IS NULL OR ({shape})" if nullable else shape)


def _time_check(column: str) -> sa.CheckConstraint:
    # Canonical UTC/calendar validation belongs to the repository's round trip.
    return sa.CheckConstraint(
        f"typeof({column})='text' AND length({column})=27 "
        f"AND length(CAST({column} AS BLOB))=27"
    )


def upgrade() -> None:
    op.create_table(
        "search_status_coverage",
        sa.Column("singleton", sa.Integer, nullable=False, primary_key=True),
        sa.Column("projection_version", sa.Integer, nullable=False),
        sa.Column("writer_protocol_version", sa.Integer, nullable=False),
        sa.Column("state", sa.Text, nullable=False),
        sa.Column("admission_baseline", sa.Integer, nullable=False),
        sa.Column("installed_route_count", sa.Integer),
        sa.Column("installed_receipt_count", sa.Integer),
        sa.CheckConstraint("singleton=1"),
        sa.CheckConstraint("projection_version=1"),
        sa.CheckConstraint("writer_protocol_version=1"),
        sa.CheckConstraint("state IN ('incomplete','complete')"),
        sa.CheckConstraint("admission_baseline=0"),
        sa.CheckConstraint("typeof(singleton)='integer'"),
        sa.CheckConstraint("typeof(projection_version)='integer'"),
        sa.CheckConstraint("typeof(writer_protocol_version)='integer'"),
        sa.CheckConstraint("typeof(admission_baseline)='integer'"),
        sa.CheckConstraint(
            "(state='incomplete' AND installed_route_count IS NULL "
            "AND installed_receipt_count IS NULL) "
            "OR (state='complete' AND typeof(installed_route_count)='integer' "
            "AND installed_route_count>=0 "
            "AND typeof(installed_receipt_count)='integer' AND installed_receipt_count>=0)"
        ),
    )
    # Schema creation never authenticates, copies, or annotates existing sources.
    op.execute(
        "INSERT INTO search_status_coverage "
        "(singleton,projection_version,writer_protocol_version,state,admission_baseline,"
        "installed_route_count,installed_receipt_count) "
        "VALUES(1,1,1,'incomplete',0,NULL,NULL)"
    )
    op.create_table(
        "search_status_household",
        sa.Column("household_id", sa.LargeBinary, nullable=False, primary_key=True),
        sa.Column("last_sequence", sa.Integer, nullable=False),
        sa.Column("current_operation_id", sa.LargeBinary),
        sa.Column("current_sequence", sa.Integer),
        _uuid_check("household_id"),
        _uuid_check("current_operation_id", nullable=True),
        sa.CheckConstraint("typeof(last_sequence)='integer' AND last_sequence>=0"),
        sa.CheckConstraint(
            "(current_operation_id IS NULL AND current_sequence IS NULL) "
            "OR (current_operation_id IS NOT NULL "
            "AND typeof(current_sequence)='integer' AND current_sequence>=1 "
            "AND current_sequence<=last_sequence)"
        ),
    )
    op.create_table(
        "search_status_current",
        sa.Column("household_id", sa.LargeBinary, nullable=False, primary_key=True),
        sa.Column("operation_id", sa.LargeBinary, nullable=False, unique=True),
        sa.Column("admission_sequence", sa.Integer, nullable=False),
        sa.Column("turn_id", sa.LargeBinary, nullable=False),
        sa.Column("context_session_id", sa.LargeBinary),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.Column("phase", sa.Text, nullable=False),
        sa.Column("validation_entered", sa.Integer, nullable=False),
        sa.Column("cleanup_complete", sa.Integer, nullable=False),
        sa.Column("admitted_at", sa.Text, nullable=False),
        sa.Column("transitioned_at", sa.Text, nullable=False),
        sa.Column("reservation_id", sa.LargeBinary, unique=True),
        sa.Column("route_authorization_id", sa.LargeBinary, unique=True),
        sa.Column("receipt_id", sa.LargeBinary, unique=True),
        sa.Column("decision_audit_receipt_id", sa.LargeBinary, unique=True),
        _uuid_check("household_id"),
        _uuid_check("operation_id"),
        _uuid_check("turn_id"),
        _uuid_check("context_session_id", nullable=True),
        _uuid_check("reservation_id", nullable=True),
        _uuid_check("route_authorization_id", nullable=True),
        _uuid_check("receipt_id", nullable=True),
        _uuid_check("decision_audit_receipt_id", nullable=True),
        _time_check("admitted_at"),
        _time_check("transitioned_at"),
        sa.CheckConstraint("typeof(admission_sequence)='integer' AND admission_sequence>=1"),
        sa.CheckConstraint("typeof(revision)='integer' AND revision>=0"),
        sa.CheckConstraint(
            "phase IN ('starting','deciding','reserved','first_pass','validating',"
            "'answered','rejected','no_web','closing','interrupted','failed')"
        ),
        sa.CheckConstraint(
            "typeof(validation_entered)='integer' AND validation_entered IN (0,1)"
        ),
        sa.CheckConstraint("typeof(cleanup_complete)='integer' AND cleanup_complete IN (0,1)"),
        sa.CheckConstraint("phase<>'validating' OR validation_entered=1"),
        sa.CheckConstraint(
            "phase NOT IN ('answered','rejected') "
            "OR (receipt_id IS NOT NULL AND validation_entered=1)"
        ),
        sa.CheckConstraint("receipt_id IS NULL OR route_authorization_id IS NOT NULL"),
        sa.CheckConstraint("route_authorization_id IS NULL OR reservation_id IS NOT NULL"),
        sa.CheckConstraint(
            "cleanup_complete=0 "
            "OR phase IN ('answered','rejected','no_web','interrupted','failed')"
        ),
        sa.CheckConstraint(
            "phase IN ('answered','rejected','no_web','interrupted','failed') "
            "OR context_session_id IS NOT NULL"
        ),
        sa.CheckConstraint(
            "phase NOT IN ('answered','rejected','no_web','interrupted','failed') "
            "OR context_session_id IS NULL"
        ),
        # Gate B must explicitly replace this constraint before binding audits.
        sa.CheckConstraint("decision_audit_receipt_id IS NULL"),
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["search_status_household.household_id"],
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("household_id", "operation_id", "admission_sequence"),
    )
    op.create_table(
        "search_status_route_index",
        sa.Column("route_authorization_id", sa.LargeBinary, nullable=False, primary_key=True),
        sa.Column("household_id", sa.LargeBinary, nullable=False),
        sa.Column("turn_id", sa.LargeBinary, nullable=False),
        sa.Column("reservation_id", sa.LargeBinary, nullable=False, unique=True),
        sa.Column("issued_at", sa.Text, nullable=False),
        sa.Column("receipt_id", sa.LargeBinary, unique=True),
        sa.Column("ordering_kind", sa.Text, nullable=False),
        sa.Column("operation_id", sa.LargeBinary, unique=True),
        sa.Column("admission_sequence", sa.Integer),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.Column("phase", sa.Text),
        sa.Column("validation_entered", sa.Integer),
        _uuid_check("route_authorization_id"),
        _uuid_check("household_id"),
        _uuid_check("turn_id"),
        _uuid_check("reservation_id"),
        _uuid_check("receipt_id", nullable=True),
        _uuid_check("operation_id", nullable=True),
        _time_check("issued_at"),
        sa.CheckConstraint("typeof(revision)='integer' AND revision>=0"),
        sa.CheckConstraint("typeof(ordering_kind)='text'"),
        sa.CheckConstraint(
            "(ordering_kind='legacy_issue_time' "
            "AND operation_id IS NULL AND admission_sequence IS NULL "
            "AND phase IS NULL AND validation_entered IS NULL) "
            "OR (ordering_kind='admission_sequence' AND operation_id IS NOT NULL "
            "AND typeof(admission_sequence)='integer' AND admission_sequence>=1 "
            "AND phase IS NOT NULL "
            "AND phase IN ('starting','deciding','reserved','first_pass','validating',"
            "'answered','rejected','no_web','closing','interrupted','failed') "
            "AND typeof(validation_entered)='integer' AND validation_entered IN (0,1))"
        ),
        sa.CheckConstraint("phase IS NULL OR phase<>'validating' OR validation_entered=1"),
        sa.CheckConstraint(
            "phase IS NULL OR phase NOT IN ('answered','rejected') "
            "OR (receipt_id IS NOT NULL AND validation_entered=1)"
        ),
        sa.UniqueConstraint("household_id", "admission_sequence"),
    )
    op.create_index(
        "search_status_legacy_order",
        "search_status_route_index",
        ["household_id", sa.text("issued_at DESC"), sa.text("route_authorization_id DESC")],
        sqlite_where=sa.text("ordering_kind='legacy_issue_time'"),
    )
    op.create_index(
        "search_status_new_order",
        "search_status_route_index",
        ["household_id", sa.text("admission_sequence DESC")],
        sqlite_where=sa.text("ordering_kind='admission_sequence'"),
    )


def downgrade() -> None:
    op.drop_index("search_status_new_order", table_name="search_status_route_index")
    op.drop_index("search_status_legacy_order", table_name="search_status_route_index")
    op.drop_table("search_status_route_index")
    op.drop_table("search_status_current")
    op.drop_table("search_status_household")
    op.drop_table("search_status_coverage")
