from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID

import pytest
from tuntun_core.adapters.sqlcipher.repository_facade import _reject_worker_result
from tuntun_core.services.auth import owner_passkeys

from tests.unit.auth.test_owner_recovery_epoch import _EpochTx


@pytest.mark.parametrize(
    ("field", "value"),
    [
        (None, None),
        ("household_id", UUID(int=3)),
        ("subject_id", UUID(int=4)),
        ("owner_generation", 2),
        ("profile_version", 2),
        ("recovery_generation", 2),
    ],
)
def test_login_options_authority_compares_actual_worker_snapshot_fields(monkeypatch, field, value):
    source = owner_passkeys._CurrentOwner(UUID(int=1), UUID(int=2), 1, 1)
    envelope = _reject_worker_result(source)
    captured = envelope.snapshot
    assert type(captured) is not type(source)
    assert captured.household_id == source.household_id
    assert captured.subject_id == source.subject_id
    assert captured.owner_generation == source.owner_generation
    assert captured.profile_version == source.profile_version
    current = (
        replace(source, **{field: value}) if field not in (None, "recovery_generation") else source
    )
    now = datetime(2026, 9, 24, tzinfo=UTC)
    tx = _EpochTx((2 if field == "recovery_generation" else 1,))

    def load(actual_tx, actual_now):
        assert actual_tx is tx and actual_now == now
        return current

    monkeypatch.setattr(owner_passkeys, "_single_current_owner", load)
    if field is None:
        owner_passkeys._require_login_options_authority(
            tx, owner=captured, recovery_generation=1, now=now
        )
        assert len(tx.calls) == 1
    else:
        error = (
            "owner_lockout_recovery_generation_changed"
            if field == "recovery_generation"
            else "current_owner_authority_required"
        )
        with pytest.raises(PermissionError, match=f"^{error}$"):
            owner_passkeys._require_login_options_authority(
                tx, owner=captured, recovery_generation=1, now=now
            )
        assert len(tx.calls) == (1 if field == "recovery_generation" else 0)
