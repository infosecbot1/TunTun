from __future__ import annotations

from uuid import UUID

import pytest
from tuntun_core.services.auth.owner_recovery_epoch import read_current_owner_recovery_epoch_in_tx


class _EpochTx:
    def __init__(self, row):
        self.row = row
        self.calls = []

    def exec_driver_sql(self, statement, parameters):
        assert statement.startswith("SELECT ")
        self.calls.append((statement, parameters))
        return self

    def fetchone(self):
        return self.row


@pytest.mark.parametrize("epoch", [1, 9223372036854775807])
def test_epoch_reader_preserves_exact_sql_integer_and_composite_scope(epoch):
    tx = _EpochTx((epoch,))
    household, owner = UUID(int=1), UUID(int=2)
    assert (
        read_current_owner_recovery_epoch_in_tx(tx, household_id=household, subject_id=owner)
        == epoch
    )
    assert len(tx.calls) == 1
    statement, parameters = tx.calls[0]
    assert parameters == (str(household), str(owner))
    assert "owner.subject_id=epoch.owner_subject_id" in statement
    assert "epoch.household_id=? AND epoch.owner_subject_id=?" in statement


@pytest.mark.parametrize(
    "row",
    [None, (), (1, 2), (True,), (False,), (0,), (-1,), (1.0,), ("1",), (9223372036854775808,)],
)
def test_epoch_reader_rejects_missing_or_nonexact_metadata(row):
    with pytest.raises(PermissionError, match="^owner_lockout_epoch_invalid$"):
        read_current_owner_recovery_epoch_in_tx(
            _EpochTx(row), household_id=UUID(int=1), subject_id=UUID(int=2)
        )


@pytest.mark.parametrize("field", ["household_id", "subject_id"])
def test_epoch_reader_rejects_nonexact_identity_without_query(field):
    tx = _EpochTx((1,))
    identity = {"household_id": UUID(int=1), "subject_id": UUID(int=2)}
    identity[field] = str(identity[field])
    with pytest.raises(TypeError, match="^owner_lockout_exact_identity_required$"):
        read_current_owner_recovery_epoch_in_tx(tx, **identity)
    assert tx.calls == []
