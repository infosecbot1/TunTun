from __future__ import annotations

from uuid import UUID

from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol


def read_current_owner_recovery_epoch_in_tx(
    tx: UnitOfWorkProtocol, *, household_id: UUID, subject_id: UUID
) -> int:
    """Read existing owner metadata; never initialize a missing recovery epoch."""
    if type(household_id) is not UUID or type(subject_id) is not UUID:
        raise TypeError("owner_lockout_exact_identity_required")
    row = tx.exec_driver_sql(
        "SELECT epoch.owner_admin_recovery_generation "
        "FROM owner_admin_recovery_epochs AS epoch "
        "JOIN current_owner_authority AS owner "
        "ON owner.household_id=epoch.household_id AND owner.subject_id=epoch.owner_subject_id "
        "WHERE epoch.household_id=? AND epoch.owner_subject_id=?",
        (str(household_id), str(subject_id)),
    ).fetchone()
    if (
        row is None
        or len(row) != 1
        or type(row[0]) is not int
        or not 1 <= row[0] <= 9223372036854775807
    ):
        raise PermissionError("owner_lockout_epoch_invalid")
    return row[0]
