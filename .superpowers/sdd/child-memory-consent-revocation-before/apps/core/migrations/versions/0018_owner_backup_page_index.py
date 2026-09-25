from __future__ import annotations

from alembic import op

revision = "0018_owner_backup_page_index"
down_revision = "0017_failed_backup_creation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE INDEX managed_backups_household_created_id "
        "ON managed_backups (household_id, created_at DESC, backup_id DESC)"
    )


def downgrade() -> None:
    op.drop_index(
        "managed_backups_household_created_id",
        table_name="managed_backups",
    )
