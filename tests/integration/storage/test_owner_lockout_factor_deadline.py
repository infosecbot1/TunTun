from __future__ import annotations

import pytest
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import SqlOwnerLockoutRepository

from tests.integration.storage.test_owner_lockout_factor_recorder import _consume

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["factor_inputs_late"], indirect=True),
]


async def test_original_run_deadline_still_fences_fresh_factors_after_recorder(
    lockout_case, monkeypatch
):
    case = lockout_case
    before = await case.snapshot()
    real_record = SqlOwnerLockoutRepository.record_factors_in_uow
    recorded = []

    async def record(repository, run, **kwargs):
        result = await real_record(repository, run, **kwargs)
        recorded.append(result.revision)
        case.clock.advance(31)
        assert case.clock.now() < case.pin_grant.expires_at
        assert case.clock.now() < case.presence.expires_at
        return result

    with monkeypatch.context() as patch:
        patch.setattr(SqlOwnerLockoutRepository, "record_factors_in_uow", record)
        with pytest.raises(PermissionError, match="^owner_lockout_original_deadline_elapsed$"):
            await _consume(case)
    assert recorded == [3]
    assert await case.snapshot() == before
