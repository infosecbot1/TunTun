"""Installation ownership provenance; no automatic positive genesis."""

from alembic import op

revision = "0024_installation_ownership"
down_revision = "0023_search_status_lifecycle"
branch_labels = None
depends_on = None

_CREATE_TABLE = """
CREATE TABLE installation_ownership (
 singleton INTEGER PRIMARY KEY CHECK(singleton=1),
 revision INTEGER NOT NULL CHECK(typeof(revision)='integer' AND revision>=0),
 state VARCHAR(32) NOT NULL CHECK(state IN
   ('unavailable','eligible','closed_enrolled','closed_restore','closed_failed')),
 scope_json VARCHAR(8192),
 scope_sha256 VARCHAR(64),
 closure_id VARCHAR(36),
 household_id VARCHAR(36),
 subject_id VARCHAR(36),
 CHECK((scope_json IS NULL AND scope_sha256 IS NULL) OR
       (typeof(scope_json)='text' AND length(CAST(scope_json AS BLOB)) BETWEEN 2 AND 8192
        AND typeof(scope_sha256)='text' AND length(scope_sha256)=64
        AND scope_sha256 NOT GLOB '*[^0-9a-f]*')),
 CHECK(closure_id IS NULL OR (typeof(closure_id)='text' AND length(closure_id)=36
       AND substr(closure_id,9,1)='-' AND substr(closure_id,14,1)='-'
       AND substr(closure_id,19,1)='-' AND substr(closure_id,24,1)='-'
       AND length(replace(closure_id,'-',''))=32
       AND replace(closure_id,'-','') NOT GLOB '*[^0-9a-f]*'
       AND replace(closure_id,'-','')<>'00000000000000000000000000000000')),
 CHECK(household_id IS NULL OR (typeof(household_id)='text' AND length(household_id)=36
       AND substr(household_id,9,1)='-' AND substr(household_id,14,1)='-'
       AND substr(household_id,19,1)='-' AND substr(household_id,24,1)='-'
       AND length(replace(household_id,'-',''))=32
       AND replace(household_id,'-','') NOT GLOB '*[^0-9a-f]*'
       AND replace(household_id,'-','')<>'00000000000000000000000000000000')),
 CHECK(subject_id IS NULL OR (typeof(subject_id)='text' AND length(subject_id)=36
       AND substr(subject_id,9,1)='-' AND substr(subject_id,14,1)='-'
       AND substr(subject_id,19,1)='-' AND substr(subject_id,24,1)='-'
       AND length(replace(subject_id,'-',''))=32
       AND replace(subject_id,'-','') NOT GLOB '*[^0-9a-f]*'
       AND replace(subject_id,'-','')<>'00000000000000000000000000000000')),
 CHECK((state='unavailable' AND revision=0 AND scope_json IS NULL AND closure_id IS NULL
        AND household_id IS NULL AND subject_id IS NULL)
    OR (state='eligible' AND revision=1 AND scope_json IS NOT NULL AND closure_id IS NULL
        AND household_id IS NULL AND subject_id IS NULL)
    OR (state='closed_enrolled' AND revision>=1 AND closure_id IS NOT NULL
        AND household_id IS NOT NULL AND subject_id IS NOT NULL)
    OR (state IN ('closed_restore','closed_failed') AND revision>=1 AND closure_id IS NOT NULL
        AND household_id IS NULL AND subject_id IS NULL))
)
"""
_NO_DELETE = """
CREATE TRIGGER installation_ownership_no_delete BEFORE DELETE ON installation_ownership
BEGIN SELECT RAISE(ABORT,'installation ownership cannot be removed'); END
"""
_NO_REINSERT = """
CREATE TRIGGER installation_ownership_no_reinsert BEFORE INSERT ON installation_ownership
WHEN EXISTS (SELECT 1 FROM installation_ownership)
BEGIN SELECT RAISE(ABORT,'installation ownership cannot be replaced'); END
"""
_TRANSITION = """
CREATE TRIGGER installation_ownership_transition BEFORE UPDATE ON installation_ownership
WHEN NEW.singleton<>OLD.singleton OR NEW.revision<>OLD.revision+1
 OR (OLD.scope_json IS NOT NULL AND
     (NEW.scope_json IS NOT OLD.scope_json OR NEW.scope_sha256 IS NOT OLD.scope_sha256))
 OR NOT ((OLD.state='unavailable' AND NEW.state IN
             ('eligible','closed_enrolled','closed_restore','closed_failed'))
         OR (OLD.state='eligible' AND NEW.state IN
             ('closed_enrolled','closed_restore','closed_failed')))
 OR (NEW.state<>'eligible' AND NEW.scope_json IS NOT OLD.scope_json)
BEGIN SELECT RAISE(ABORT,'installation ownership transition invalid'); END
"""


def upgrade() -> None:
    op.execute(_CREATE_TABLE)
    op.execute(
        "INSERT INTO installation_ownership(singleton,revision,state) VALUES(1,0,'unavailable')"
    )
    op.execute(_NO_DELETE)
    op.execute(_NO_REINSERT)
    op.execute(_TRANSITION)


def downgrade() -> None:
    raise RuntimeError("installation ownership downgrade forbidden")
