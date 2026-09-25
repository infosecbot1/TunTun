# Reservation time and lost-reply tests: executable delta

Source-only, 2026-09-24. Proposed complete contents of `tests/integration/storage/test_owner_lockout_reservation_time.py`, covering only the four requested cases. No Python source was edited, imported or run for this artifact. These tests use the actual methods read from `OwnerLockoutReservationService` and `SqlOwnerLockoutRepository`, plus the accepted fixture and existing reservation-test helpers.

The test code delegates every lookup, options generation, bundle read, insertion and native commit to its genuine implementation before injecting a clock offset or lost reply. It neither fabricates an insert return nor compares a detached worker insert return to a canonical challenge class. Actual canonical SQL readback remains inside the repository and the existing `_read_reserved_bundle` helper.

```python
from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import SqlOwnerLockoutRepository
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.deploy.owner_lockout_scope import _ClosedEnrollmentLease
from tuntun_core.services.auth.webauthn import WebAuthnCeremonyVerifier
from tuntun_core.services.storage_time import parse_utc_storage

from tests.fixtures.owner_lockout_custody import owner_custody_for
from tests.integration.storage.test_owner_lockout_reservation import (
    _read_reserved_bundle,
    _reserve,
)

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


def _one_closed_original(custody, start, expected):
    allocated = custody["originals"][start:]
    assert len(allocated) == 1
    original = allocated[0][0]
    assert original.transaction_outcome is not None
    assert original.transaction_outcome.state == expected
    assert original.transaction_outcome.exit_complete
    assert original.terminal_release_complete
    return original


def _no_new_options(*args, **kwargs):
    raise AssertionError("reservation replay must not generate new options")


async def test_expired_replay_start_cannot_become_live_after_lookup_regression(
    lockout_case, monkeypatch
):
    case = lockout_case
    request_id = uuid4()
    first = await _reserve(case, request_id)
    assert first.challenge is not None
    expires = first.challenge.expires_at
    case.clock.advance(expires - case.clock.now())
    assert case.clock.now() == expires
    before = await case.snapshot()
    custody = owner_custody_for(case.factory)
    real_lookup = SqlOwnerLockoutRepository.find_reservation_request_in_uow
    real_now = case.clock.now
    offset, reached = timedelta(), []

    async def lookup(repository, **kwargs):
        nonlocal offset
        stored = await real_lookup(repository, **kwargs)
        assert stored is not None
        assert stored.run_id == first.run.run_id
        assert kwargs["idempotency_key"] == request_id
        assert real_now() == expires
        offset = -timedelta(seconds=1)
        assert parse_utc_storage(stored.reservation.created_at) < real_now() + offset < expires
        reached.append(repository._uow)
        return stored

    with monkeypatch.context() as patch:
        patch.setattr(case.clock, "now", lambda: real_now() + offset)
        patch.setattr(SqlOwnerLockoutRepository, "find_reservation_request_in_uow", lookup)
        patch.setattr(WebAuthnCeremonyVerifier, "registration_options", _no_new_options)
        allocation_start = len(custody["originals"])
        with pytest.raises(PermissionError, match="^owner_lockout_reservation_clock_regressed$"):
            await _reserve(case, request_id)
    original = _one_closed_original(custody, allocation_start, "rolled_back")
    assert reached == [original]
    assert await case.snapshot() == before


async def test_final_replay_clock_cannot_predate_actual_bundle_observation(
    lockout_case, monkeypatch
):
    case = lockout_case
    request_id = uuid4()
    first = await _reserve(case, request_id)
    assert first.challenge is not None
    case.clock.advance(1)
    started = case.clock.now()
    created = parse_utc_storage(first.run.reservation.created_at)
    before = await case.snapshot()
    custody = owner_custody_for(case.factory)
    real_lookup = SqlOwnerLockoutRepository.find_reservation_request_in_uow
    real_bundle = SqlOwnerLockoutRepository.require_reservation_bundle_in_uow
    real_now = case.clock.now
    offset, lookups, observed = timedelta(), [], []

    async def lookup(repository, **kwargs):
        stored = await real_lookup(repository, **kwargs)
        assert stored is not None and stored.run_id == first.run.run_id
        assert real_now() == started
        case.clock.advance(1)
        lookups.append(repository._uow)
        return stored

    async def bundle(repository, run, *, now):
        nonlocal offset
        challenge = await real_bundle(repository, run, now=now)
        assert now == started + timedelta(seconds=1)
        assert challenge.id == first.challenge.id
        assert challenge.public_key_options_json == first.challenge.public_key_options_json
        offset = -timedelta(microseconds=500_000)
        final = real_now() + offset
        assert created < started < final < now
        observed.append((repository._uow, now))
        return challenge

    with monkeypatch.context() as patch:
        patch.setattr(case.clock, "now", lambda: real_now() + offset)
        patch.setattr(SqlOwnerLockoutRepository, "find_reservation_request_in_uow", lookup)
        patch.setattr(SqlOwnerLockoutRepository, "require_reservation_bundle_in_uow", bundle)
        patch.setattr(WebAuthnCeremonyVerifier, "registration_options", _no_new_options)
        allocation_start = len(custody["originals"])
        with pytest.raises(PermissionError, match="^owner_lockout_reservation_clock_regressed$"):
            await _reserve(case, request_id)
    original = _one_closed_original(custody, allocation_start, "rolled_back")
    assert lookups == [original]
    assert observed == [(original, started + timedelta(seconds=1))]
    assert await case.snapshot() == before


async def test_final_new_reservation_clock_cannot_predate_actual_insert_observation(
    lockout_case, monkeypatch
):
    case = lockout_case
    before = await case.snapshot()
    custody = owner_custody_for(case.factory)
    started = case.clock.now()
    real_options = WebAuthnCeremonyVerifier.registration_options
    real_insert = SqlOwnerLockoutRepository.insert_reserved_in_uow
    real_now = case.clock.now
    offset, options_calls, inserted = timedelta(), [], []

    def options(verifier, **kwargs):
        result = real_options(verifier, **kwargs)
        assert real_now() == started
        case.clock.advance(1)
        options_calls.append(result.challenge)
        return result

    async def insert(repository, run, snapshot, challenge, *, now):
        nonlocal offset
        result = await real_insert(repository, run, snapshot, challenge, now=now)
        assert result.state == "reserved" and result.revision == 1
        assert result.run_id == run.run_id
        created = parse_utc_storage(run.reservation.created_at)
        assert created == started
        assert now == started + timedelta(seconds=1)
        assert options_calls == [challenge.challenge_bytes]
        offset = -timedelta(microseconds=500_000)
        final = real_now() + offset
        assert started == created < final < now
        inserted.append((repository._uow, now, run.run_id))
        return result

    with monkeypatch.context() as patch:
        patch.setattr(case.clock, "now", lambda: real_now() + offset)
        patch.setattr(WebAuthnCeremonyVerifier, "registration_options", options)
        patch.setattr(SqlOwnerLockoutRepository, "insert_reserved_in_uow", insert)
        allocation_start = len(custody["originals"])
        with pytest.raises(PermissionError, match="^owner_lockout_reservation_clock_regressed$"):
            await _reserve(case, uuid4())
    original = _one_closed_original(custody, allocation_start, "rolled_back")
    assert len(inserted) == 1
    assert inserted[0][0] is original
    assert inserted[0][1] == started + timedelta(seconds=1)
    assert len(options_calls) == 1
    assert await case.snapshot() == before


async def test_lost_reservation_commit_reply_preserves_original_and_explicit_retry(
    lockout_case, monkeypatch
):
    case = lockout_case
    request_id = uuid4()
    custody = owner_custody_for(case.factory)
    real_insert = SqlOwnerLockoutRepository.insert_reserved_in_uow
    real_commit = UnitOfWork.commit
    real_bind = _ClosedEnrollmentLease.bind_original
    real_bundle = SqlOwnerLockoutRepository.require_reservation_bundle_in_uow
    bound, inserted, committed = [], [], []
    primary = RuntimeError("synthetic_reservation_commit_reply_lost")

    def bind(lease, original):
        real_bind(lease, original)
        bound.append((lease, original))

    async def insert(repository, run, snapshot, challenge, *, now):
        result = await real_insert(repository, run, snapshot, challenge, now=now)
        assert result.state == "reserved" and result.revision == 1
        inserted.append(
            (
                repository._uow,
                run.run_id,
                run.reservation.canonical(),
                challenge.id,
                challenge.challenge_bytes,
                challenge.public_key_options_json,
                challenge.expires_at,
            )
        )
        return result

    def commit(tx):
        real_commit(tx)
        if inserted and tx is inserted[0][0]._sync:
            committed.append(tx.transaction_outcome.state)
            raise primary

    with monkeypatch.context() as patch:
        patch.setattr(_ClosedEnrollmentLease, "bind_original", bind)
        patch.setattr(SqlOwnerLockoutRepository, "insert_reserved_in_uow", insert)
        patch.setattr(UnitOfWork, "commit", commit)
        allocation_start = len(custody["originals"])
        with pytest.raises(RuntimeError) as caught:
            await _reserve(case, request_id)
    assert caught.value is primary
    original = _one_closed_original(custody, allocation_start, "committed")
    assert len(inserted) == 1 and inserted[0][0] is original
    assert len(bound) == 1 and bound[0][1] is original
    assert committed == ["committed"]

    # All preceding allocation assertions run before any independent observer.
    # The durable reply loss is not permission for the service to retry itself.
    durable_before_retry = await case.snapshot()
    authenticated = []

    async def bundle(repository, run, *, now):
        challenge = await real_bundle(repository, run, now=now)
        authenticated.append((repository._uow, run.run_id, challenge.id))
        return challenge

    with monkeypatch.context() as patch:
        patch.setattr(SqlOwnerLockoutRepository, "require_reservation_bundle_in_uow", bundle)
        patch.setattr(WebAuthnCeremonyVerifier, "registration_options", _no_new_options)
        retry_start = len(custody["originals"])
        replay = await _reserve(case, request_id)
    retry_original = _one_closed_original(custody, retry_start, "rolled_back")
    assert replay.challenge is not None
    assert authenticated == [(retry_original, inserted[0][1], inserted[0][3])]
    assert replay.run.run_id == inserted[0][1]
    assert replay.run.reservation.canonical() == inserted[0][2]
    assert replay.challenge.id == inserted[0][3]
    assert replay.challenge.challenge_bytes == inserted[0][4]
    assert replay.challenge.public_key_options_json == inserted[0][5]
    assert replay.challenge.expires_at == inserted[0][6]
    run, challenge, snapshot = await _read_reserved_bundle(case, replay)
    assert run.run_id == inserted[0][1]
    assert run.state == "reserved" and run.revision == 1
    assert challenge.id == inserted[0][3]
    assert snapshot.run_id == str(run.run_id)
    assert await case.snapshot() == durable_before_retry
```

The first regression deliberately expects `owner_lockout_reservation_clock_regressed`: after lookup the apparent time is live, but it is earlier than the retained expired start. The next two make final time later than the original creation/start while earlier than the reader/inserter observation, so a creation-only guard cannot accidentally satisfy the tests. The third advances during the real synchronous options formatter, between the service's `now` and `inserted_at` samples.

The lost-reply hook calls `UnitOfWork.commit` first, then checks exact identity against the actual original captured only after real bundle insertion. It cannot select a preflight/observer/other native commit. The patched scope ends before the independent full-table observation and explicit retry. Accepted-custody allocation deltas are exactly one for the failed reply operation and exactly one rolled-back reader for the explicit retry; an automatic unbound readback would fail the first delta. The authenticated bundle spy proves the retry used the real stored-bundle consumer, and the existing helper independently verifies durable SQL rows.

These are proposed tests, not execution evidence. ROOT owns copying, formatting, running and interpreting them.
