from __future__ import annotations

from datetime import timedelta

import pytest
from tuntun_core.api.auth_dtos import PasskeyOptionsRequest
from tuntun_core.services.storage_time import parse_utc_storage

from tests.fixtures.owner_lockout_custody import owner_original
from tests.integration.storage.test_owner_lockout_candidate_connected import _actual_replacement
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


async def _challenge_ids(case):
    return set(
        await _canonical_await(
            case.factory,
            _canonical_sql(
                case.factory,
                lambda tx: tuple(
                    row[0] for row in tx.exec_driver_sql("SELECT id FROM webauthn_challenges")
                ),
            ),
        )
    )


async def test_ordinary_options_cleanup_preserves_recovery_history_but_prunes_unreferenced(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, _ = await _actual_replacement(case, monkeypatch)
    existing = await _challenge_ids(case)

    async def frozen_ids():
        async with owner_original(case.factory) as original:
            snapshot = await original.owner_lockout._snapshot(finished)
            frozen = {
                member.locator
                for member in snapshot.members
                if member.kind == "webauthn_challenges"
            }
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        return frozen

    frozen = await _canonical_await(case.factory, frozen_ids())
    assert frozen
    referenced = frozen | {finished.reservation.registration_challenge_id}
    assert referenced <= existing
    service = case.make_owner_login()
    first = await _canonical_await(
        case.factory, service.create_passkey_options(PasskeyOptionsRequest())
    )
    unreferenced = (await _challenge_ids(case)) - existing
    assert len(unreferenced) == 1
    expires = max(first.expires_at, parse_utc_storage(finished.reservation.expires_at))
    case.clock.advance(expires - case.clock.now() + timedelta(seconds=1))
    await _canonical_await(case.factory, service.create_passkey_options(PasskeyOptionsRequest()))
    remaining = await _challenge_ids(case)
    assert referenced <= remaining, f"recovery history deleted: {sorted(referenced - remaining)}"
    assert not unreferenced & remaining
