from __future__ import annotations

import pytest
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_custody_for, owner_original
from tests.fixtures.owner_lockout_family import (
    fresh_passkey_grant,
    observe_family_writer,
    profile_command,
    profile_draft,
    qualified_family,
    read_grant,
    require_writer_released,
)
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


async def test_genuine_phase5_fresh_passkey_creates_profile_in_one_owned_writer(
    lockout_case, monkeypatch
):
    case = lockout_case
    ready = await qualified_family(case, monkeypatch)
    fields, draft = profile_draft(ready)
    prepared = await fresh_passkey_grant(ready, monkeypatch, draft, sign_count=2)
    command = profile_command(fields, prepared)
    custody = owner_custody_for(case.factory)
    start = len(custody["originals"])
    with monkeypatch.context() as patch:
        observed = observe_family_writer(ready, prepared, patch, kind="profile")
        profile = await _canonical_await(
            case.factory,
            case.services.mutations.create_profile(command, prepared.grant.step_up_grant_id),
        )
        require_writer_released(case, observed, start)
        assert observed.inserts[0][1] is profile
    assert profile.id == command.subject_id and profile.household_id == command.household_id
    assert profile.profile_class is command.profile_class
    assert profile.active and profile.version == profile.authority_generation == 1
    after_grant = await read_grant(case, prepared.grant.step_up_grant_id)
    assert after_grant == {**prepared.row, "consumed_at": utc_storage(case.clock.now())}

    async def read():
        async with owner_original(case.factory) as original:
            stored = await original.profiles.get_scoped(command.household_id, command.subject_id)
            qualified = await original.owner_lockout.require_current_qualification_in_uow(
                ready.qualified.run.scope, now=case.clock.now()
            )
            await original.rollback()
        assert original.terminal_release_complete and original.transaction_outcome.exit_complete
        return stored, qualified

    stored, qualification = await _canonical_await(case.factory, read())
    assert stored == profile and qualification == ready.qualified.receipt
    assert ready.qualified.run.scope.execution_provenance == "offline_fixture"
