from __future__ import annotations

from alembic import op

revision = "0025_search_operation_subject_binding"
down_revision = "0024_installation_ownership"
branch_labels = None
depends_on = None


def _blob_uuid(name: str) -> str:
    return (
        f"typeof({name})='blob' AND length({name})=16 "
        f"AND {name}<>X'00000000000000000000000000000000'"
    )


def upgrade() -> None:
    op.execute(
        "CREATE TABLE search_operation_subject_bindings ("
        "operation_id BLOB PRIMARY KEY NOT NULL,"
        "household_id BLOB NOT NULL REFERENCES search_status_household(household_id) "
        "ON DELETE RESTRICT,admission_sequence INTEGER NOT NULL,turn_id BLOB NOT NULL,"
        "binding_kind TEXT NOT NULL,subject_id TEXT REFERENCES subjects(id) ON DELETE RESTRICT,"
        "subject_authority_generation INTEGER,profile_class TEXT NOT NULL,"
        "process_epoch BLOB NOT NULL,admitted_at TEXT NOT NULL,"
        "integrity_key_id TEXT NOT NULL,integrity_hmac BLOB NOT NULL,"
        "UNIQUE(household_id,admission_sequence),"
        f"CHECK({_blob_uuid('operation_id')}),CHECK({_blob_uuid('household_id')}),"
        f"CHECK({_blob_uuid('turn_id')}),CHECK({_blob_uuid('process_epoch')}),"
        "CHECK(typeof(admission_sequence)='integer' AND admission_sequence>=1),"
        "CHECK(typeof(binding_kind)='text' AND binding_kind IN ('verified','guest')),"
        "CHECK(typeof(profile_class)='text' "
        "AND profile_class IN ('owner','adult','k2','n1','guest')),"
        "CHECK((binding_kind='guest' AND subject_id IS NULL "
        "AND subject_authority_generation IS NULL AND profile_class='guest') OR "
        "(binding_kind='verified' AND subject_id IS NOT NULL "
        "AND typeof(subject_id)='text' AND length(subject_id)=36 "
        "AND length(CAST(subject_id AS BLOB))=36 "
        "AND substr(subject_id,9,1)='-' AND substr(subject_id,14,1)='-' "
        "AND substr(subject_id,19,1)='-' AND substr(subject_id,24,1)='-' "
        "AND length(replace(subject_id,'-',''))=32 "
        "AND replace(subject_id,'-','') NOT GLOB '*[^0-9a-f]*' "
        "AND replace(subject_id,'-','')<>'00000000000000000000000000000000' "
        "AND subject_authority_generation IS NOT NULL "
        "AND typeof(subject_authority_generation)='integer' "
        "AND subject_authority_generation>=1 AND profile_class<>'guest')),"
        "CHECK(typeof(admitted_at)='text' AND length(admitted_at)=27 "
        "AND length(CAST(admitted_at AS BLOB))=27),"
        "CHECK(typeof(integrity_key_id)='text' AND length(integrity_key_id) BETWEEN 8 AND 128 "
        "AND integrity_key_id NOT GLOB '*[^A-Za-z0-9_.:-]*'),"
        "CHECK(typeof(integrity_hmac)='blob' AND length(integrity_hmac)=32))"
    )
    op.execute(
        "CREATE INDEX search_operation_subject_target ON search_operation_subject_bindings"
        "(household_id,subject_id,operation_id)"
    )
    op.execute(
        "CREATE TRIGGER search_operation_subject_no_update "
        "BEFORE UPDATE ON search_operation_subject_bindings "
        "BEGIN SELECT RAISE(ABORT,'search operation subject is immutable'); END"
    )
    op.execute(
        "CREATE TRIGGER search_operation_subject_owned_no_delete "
        "BEFORE DELETE ON search_operation_subject_bindings "
        "WHEN EXISTS(SELECT 1 FROM search_status_current WHERE operation_id=OLD.operation_id) "
        "OR EXISTS(SELECT 1 FROM search_status_route_index WHERE operation_id=OLD.operation_id) "
        "BEGIN SELECT RAISE(ABORT,'search operation subject still owned'); END"
    )


def downgrade() -> None:
    if (
        op.get_bind()
        .exec_driver_sql("SELECT 1 FROM search_operation_subject_bindings LIMIT 1")
        .first()
        is not None
    ):
        raise RuntimeError("search_operation_subject_downgrade_has_evidence")
    op.execute("DROP TRIGGER search_operation_subject_owned_no_delete")
    op.execute("DROP TRIGGER search_operation_subject_no_update")
    op.execute("DROP INDEX search_operation_subject_target")
    op.execute("DROP TABLE search_operation_subject_bindings")
