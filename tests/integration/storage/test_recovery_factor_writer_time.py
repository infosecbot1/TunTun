from __future__ import annotations

from datetime import timedelta

import pytest
from tuntun_contracts.policy import AssuranceLevel, AuthenticationRequest, AuthenticationResponse
from tuntun_core.services.auth.local_presence import LocalConsoleObservation
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_original
from tests.integration.storage.test_owner_recovery_runtime import PIN, RECOVERY_CODE
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["factor_inputs"], indirect=True),
]


async def _consume(case):
    return await _canonical_await(
        case.factory,
        case.services.recovery.consume(
            case.pin_grant.grant_id,
            RECOVERY_CODE,
            case.presence,
            case.run.binding,
            owner_lockout_run_id=case.run.run_id,
        ),
    )


async def test_real_recovery_factors_share_one_writer_time_with_advancing_clock(
    lockout_case, monkeypatch
):
    case = lockout_case
    real_now = case.clock.now

    def ticking_now():
        case.clock.advance(timedelta(microseconds=1))
        return real_now()

    with monkeypatch.context() as patch:
        patch.setattr(case.clock, "now", ticking_now)
        grant = await _consume(case)

    async def read():
        async with owner_original(case.factory) as original:
            times = await original.run_sync(
                lambda tx: tuple(
                    tx.exec_driver_sql(
                        "SELECT pin.consumed_at,presence.consumed_at,code.revoked_at,"
                        "recovery.issued_at,challenge.issued_at,challenge.verified_at "
                        "FROM authentication_grants pin "
                        "JOIN local_presence_receipts presence ON presence.id=? "
                        "JOIN auth_credentials code ON code.id=? "
                        "JOIN authentication_grants recovery ON recovery.id=? "
                        "JOIN authentication_challenges challenge "
                        "ON challenge.id=recovery.challenge_id "
                        "WHERE pin.id=?",
                        (
                            str(case.presence.receipt_id),
                            str(case.code_id),
                            str(grant.grant_id),
                            str(case.pin_grant.grant_id),
                        ),
                    ).one()
                )
            )
            audit_times = await original.run_sync(
                lambda tx: tuple(
                    tx.exec_driver_sql(
                        "SELECT occurred_at FROM audit_receipts WHERE "
                        "(json_extract(canonical_body_json,'$.action_code')=? AND "
                        "json_extract(canonical_body_json,'$.correlation_id')=?) OR "
                        "(json_extract(canonical_body_json,'$.action_code')=? AND "
                        "json_extract(canonical_body_json,'$.correlation_id')=?) ORDER BY ordinal",
                        (
                            "auth.recovery.code_consumed",
                            str(case.code_id),
                            "auth.recovery.grant_issued",
                            str(grant.grant_id),
                        ),
                    )
                    .scalars()
                    .all()
                )
            )
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        return times, audit_times

    times, audit_times = await _canonical_await(case.factory, read())
    assert times == (utc_storage(grant.issued_at),) * 6
    assert audit_times == (utc_storage(grant.issued_at),) * 2
    assert grant.issued_at < case.clock.now()


@pytest.mark.parametrize(
    ("seconds", "denial"),
    [
        (61, "local_presence_receipt_expired"),
        (121, "auth_grant_expired"),
        (-1, "recovery_transaction_clock_regressed"),
    ],
)
async def test_recovery_rechecks_fresh_time_after_real_audits_before_commit(
    lockout_case, monkeypatch, seconds, denial
):
    case = lockout_case
    before = await case.snapshot()
    real_now, real_append = case.clock.now, case.services.recovery._audit.append
    offset, events = timedelta(), []

    def observed_now():
        return real_now() + offset

    async def append(uow, draft, **kwargs):
        nonlocal offset
        result = await real_append(uow, draft, **kwargs)
        if draft.action_code == "auth.recovery.grant_issued":
            events.append(draft.event_id)
            offset = timedelta(seconds=seconds)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(case.clock, "now", observed_now)
        patch.setattr(case.services.recovery._audit, "append", append)
        with pytest.raises(PermissionError, match=f"^{denial}$"):
            await _consume(case)
    assert len(events) == 1
    assert await case.snapshot() == before


async def test_ordinary_recovery_retains_post_presence_issuance_time(lockout_case, monkeypatch):
    case = lockout_case
    binding = case.run.binding.model_copy(update={"action_name": "access.change"})
    authentication, presence = case.services.authentication, case.services.local_presence

    async def prepare():
        challenge = await authentication.start(
            AuthenticationRequest(
                subject_id=binding.subject_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PIN_VERIFIED,
            )
        )
        pin = await authentication.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id, response=PIN, occurred_at=case.clock.now()
            )
        )
        receipt = await presence.issue(
            LocalConsoleObservation(True, False, False, True, "synthetic-ordinary-recovery"),
            binding,
        )
        return pin, receipt

    pin, receipt = await _canonical_await(case.factory, prepare())
    start, calls = case.clock.now(), []
    real_consume = presence.consume_verified_in_uow

    async def delayed_presence(uow, verified):
        await real_consume(uow, verified)
        calls.append(verified.receipt_id)
        case.clock.advance(9)

    with monkeypatch.context() as patch:
        patch.setattr(presence, "consume_verified_in_uow", delayed_presence)
        grant = await _canonical_await(
            case.factory,
            case.services.recovery.consume(pin.grant_id, RECOVERY_CODE, receipt, binding),
        )
    assert calls == [receipt.receipt_id]
    assert grant.issued_at == start + timedelta(seconds=9) == case.clock.now()
    assert grant.expires_at == grant.issued_at + timedelta(seconds=120)


async def test_public_presence_consume_rejects_time_before_signed_issuance(
    lockout_case, monkeypatch
):
    case = lockout_case
    before = await case.snapshot()

    async def consume():
        verified = await case.services.local_presence.verify(case.presence, case.run.binding)
        async with owner_original(case.factory) as original:
            try:
                with monkeypatch.context() as patch:
                    patch.setattr(
                        case.clock, "now", lambda: verified.issued_at - timedelta(microseconds=1)
                    )
                    with pytest.raises(
                        PermissionError, match="^local_presence_receipt_not_yet_valid$"
                    ):
                        await case.services.local_presence.consume_verified_in_uow(
                            original, verified
                        )
            finally:
                await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete

    await _canonical_await(case.factory, consume())
    assert await case.snapshot() == before
