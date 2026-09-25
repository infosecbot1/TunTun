from __future__ import annotations

from uuid import uuid4

import pytest
from tuntun_core.api.auth_dtos import PasskeyOptionsRequest
from tuntun_core.services.storage_time import parse_utc_storage

from tests.integration.storage.test_owner_lockout_reservation import (
    _read_reserved_bundle,
    _reserve,
)
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


async def _challenges(case):
    return await _canonical_await(
        case.factory,
        _canonical_sql(
            case.factory,
            lambda tx: tuple(
                tuple(row)
                for row in tx.exec_driver_sql(
                    "SELECT id,consumed_at,expires_at FROM webauthn_challenges ORDER BY id"
                ).fetchall()
            ),
        ),
    )


async def test_reservation_preserves_expired_prior_challenges(lockout_case):
    case = lockout_case
    case.clock.advance(121)
    prior = await _challenges(case)
    expired = {
        identifier
        for identifier, consumed, expires in prior
        if consumed is None and parse_utc_storage(expires) <= case.clock.now()
    }
    assert expired
    result = await _reserve(case, uuid4())
    _, challenge, snapshot = await _read_reserved_bundle(case, result)
    after = await _challenges(case)
    assert set(prior).issubset(set(after)) and len(after) == len(prior) + 1
    frozen = {member.locator for member in snapshot.members if member.kind == "webauthn_challenges"}
    assert expired <= frozen and str(challenge.id) not in frozen


async def test_full_live_challenge_quota_denies_without_cleanup_or_bundle(lockout_case):
    case = lockout_case
    for index in range(16):
        if index == 7:
            # Respect the genuine 10-request/60-second rate limit while the
            # original 120-second challenges remain live for quota accounting.
            case.clock.advance(60)
        current = await _challenges(case)
        count = sum(
            consumed is None and parse_utc_storage(expires) > case.clock.now()
            for _, consumed, expires in current
        )
        if count == 16:
            break
        await _canonical_await(
            case.factory,
            case.old_canonical.service.create_passkey_options(PasskeyOptionsRequest()),
        )
    current = await _challenges(case)
    assert (
        sum(
            consumed is None and parse_utc_storage(expires) > case.clock.now()
            for _, consumed, expires in current
        )
        == 16
    )
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^webauthn_challenge_quota_exceeded$"):
        await _reserve(case, uuid4())
    assert await case.snapshot() == before
