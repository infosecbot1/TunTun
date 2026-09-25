from uuid import UUID

from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol


def require_current_search_subject(
    transaction: UnitOfWorkProtocol, *, household_id: UUID, subject_id: UUID
) -> tuple[str, int]:
    if any(type(value) is not UUID or value.int == 0 for value in (household_id, subject_id)):
        raise PermissionError("search_subject_authority_unavailable")
    row = transaction.exec_driver_sql(
        "SELECT s.profile_class,s.active,s.revoked_at,s.authority_generation,"
        "EXISTS(SELECT 1 FROM idempotency_receipts AS jobs "
        "WHERE jobs.operation='profile.delete' AND jobs.scope=?) "
        "FROM subjects AS s WHERE s.id=? AND s.household_id=?",
        (f"profile:{subject_id}", str(subject_id), str(household_id)),
    ).fetchone()
    if row is None:
        raise PermissionError("search_subject_authority_unavailable")
    profile_value, active, revoked_at, generation, deletion_exists = row
    if (
        type(profile_value) is not str
        or profile_value not in {"owner", "adult", "k2", "n1"}
        or type(active) is not int
        or active != 1
        or revoked_at is not None
        or type(generation) is not int
        or not 1 <= generation <= 9_223_372_036_854_775_807
        or type(deletion_exists) is not int
        or deletion_exists not in (0, 1)
    ):
        raise PermissionError("search_subject_authority_unavailable")
    if deletion_exists == 1:
        raise PermissionError("search_subject_deletion_pending")
    return profile_value, generation
