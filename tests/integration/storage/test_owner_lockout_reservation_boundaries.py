from __future__ import annotations

import asyncio
from uuid import UUID, uuid4

import pytest
from tuntun_core.adapters.sqlcipher import owner_lockout_repositories as repositories
from tuntun_core.adapters.sqlcipher.owner_auth_repositories import SqlWebAuthnChallengeRepository
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import SqlOwnerLockoutRepository
from tuntun_core.services.auth.owner_lockout_records import MAX_GENERATION, OwnerLockoutScope

from tests.fixtures.owner_lockout_custody import owner_custody_for
from tests.integration.storage.test_owner_lockout_reservation import _reserve
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


def _require_originals(custody, start, *, state="rolled_back"):
    actual = custody["originals"][start:]
    assert len(actual) == 1
    original = actual[0][0]
    assert original.terminal_release_complete
    assert original.transaction_outcome.exit_complete
    assert original.transaction_outcome.state == state
    return original


async def test_second_unfinished_request_cannot_replace_first_reservation(lockout_case):
    case = lockout_case
    first = await _reserve(case, uuid4())
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_reservation_conflict$"):
        await _reserve(case, uuid4())
    assert first.run.state == "reserved"
    assert await case.snapshot() == before


@pytest.mark.parametrize("invalid", ["zero", "string", "empty_key", "noncanonical_key"])
async def test_invalid_request_denies_before_original_allocation(lockout_case, invalid):
    case = lockout_case
    request_id, key = uuid4(), case.recovery_public_jwk
    if invalid == "zero":
        request_id = UUID(int=0)
    elif invalid == "string":
        request_id = str(request_id)
    elif invalid == "empty_key":
        key = b"{}"
    else:
        key = b" " + key
    before = await case.snapshot()
    custody = owner_custody_for(case.factory)
    start = len(custody["originals"])
    with pytest.raises((TypeError, ValueError)):
        await _reserve(case, request_id, public_jwk=key)
    assert len(custody["originals"]) == start
    assert await case.snapshot() == before


async def test_reservation_scope_is_reauthenticated_not_trusted_input(lockout_case):
    case = lockout_case
    different = OwnerLockoutScope.model_validate(
        {**case.scope.model_dump(mode="python"), "installation_epoch_id": str(uuid4())},
        strict=True,
    )
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_complete_scope_mismatch$"):
        await _reserve(case, uuid4(), expected_scope=different)
    assert await case.snapshot() == before


@pytest.mark.parametrize("damage", ["missing", "overflow"])
async def test_reservation_never_initializes_or_overflows_epoch(lockout_case, damage):
    case = lockout_case

    def change(tx):
        if damage == "missing":
            changed = tx.exec_driver_sql(
                "DELETE FROM owner_admin_recovery_epochs "
                "WHERE household_id=? AND owner_subject_id=?",
                (case.scope.household_id, case.scope.owner_subject_id),
            ).rowcount
        else:
            changed = tx.exec_driver_sql(
                "UPDATE owner_admin_recovery_epochs SET owner_admin_recovery_generation=? "
                "WHERE household_id=? AND owner_subject_id=?",
                (MAX_GENERATION, case.scope.household_id, case.scope.owner_subject_id),
            ).rowcount
        assert changed == 1

    await _canonical_await(case.factory, _canonical_sql(case.factory, change, commit=True))
    before = await case.snapshot()
    denial = (
        "owner_lockout_epoch_invalid"
        if damage == "missing"
        else "owner_lockout_recovery_generation_overflow"
    )
    with pytest.raises(PermissionError, match=f"^{denial}$"):
        await _reserve(case, uuid4())
    assert await case.snapshot() == before


@pytest.mark.parametrize(
    "boundary", ["challenge", "owner_lockout_runs", "owner_lockout_retirement_snapshots"]
)
async def test_failure_after_actual_insert_rolls_back_entire_bundle(
    lockout_case, monkeypatch, boundary
):
    case = lockout_case
    before = await case.snapshot()
    custody = owner_custody_for(case.factory)
    start = len(custody["originals"])
    primary = RuntimeError("synthetic_reservation_insert_failure")
    reached = []
    real_challenge = SqlWebAuthnChallengeRepository.insert_in_uow
    real_evidence = repositories._insert_evidence_in_tx

    async def challenge(repository, record):
        result = await real_challenge(repository, record)
        if boundary == "challenge" and record.purpose == "owner_recovery":
            reached.append(boundary)
            raise primary
        return result

    def evidence(tx, table, values):
        real_evidence(tx, table, values)
        if table == boundary:
            reached.append(boundary)
            raise primary

    with monkeypatch.context() as patch:
        patch.setattr(SqlWebAuthnChallengeRepository, "insert_in_uow", challenge)
        patch.setattr(repositories, "_insert_evidence_in_tx", evidence)
        with pytest.raises(RuntimeError) as caught:
            await _reserve(case, uuid4())
    assert caught.value is primary and reached == [boundary]
    _require_originals(custody, start)
    assert await case.snapshot() == before


async def test_actual_challenge_readback_is_authenticated_before_commit(lockout_case, monkeypatch):
    case = lockout_case
    before = await case.snapshot()
    real_insert = SqlWebAuthnChallengeRepository.insert_in_uow
    reached = []

    async def corrupt(repository, record):
        result = await real_insert(repository, record)
        if record.purpose == "owner_recovery":
            changed = await repository._uow.run_sync(
                lambda tx: (
                    tx.exec_driver_sql(
                        "UPDATE webauthn_challenges SET public_key_options_json=? WHERE id=?",
                        (b"{}", str(record.id)),
                    ).rowcount
                )
            )
            assert changed == 1
            reached.append(record.id)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(SqlWebAuthnChallengeRepository, "insert_in_uow", corrupt)
        with pytest.raises(PermissionError, match="^owner_lockout_challenge_snapshot_invalid$"):
            await _reserve(case, uuid4())
    assert len(reached) == 1
    assert await case.snapshot() == before


@pytest.mark.parametrize("boundary", ["expiry", "cancel"])
async def test_final_insert_boundary_retains_rollback_custody(lockout_case, monkeypatch, boundary):
    case = lockout_case
    before = await case.snapshot()
    real_insert = SqlOwnerLockoutRepository.insert_reserved_in_uow
    originals = []
    custody = owner_custody_for(case.factory)
    start = len(custody["originals"])

    async def insert(repository, run, snapshot, challenge, **kwargs):
        result = await real_insert(repository, run, snapshot, challenge, **kwargs)
        originals.append(repository._uow)
        assert result.revision == 1
        if boundary == "cancel":
            asyncio.current_task().cancel()
            await asyncio.Event().wait()
        case.clock.advance(120)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(SqlOwnerLockoutRepository, "insert_reserved_in_uow", insert)
        if boundary == "cancel":
            with pytest.raises(asyncio.CancelledError):
                await _reserve(case, uuid4())
        else:
            with pytest.raises(PermissionError, match="^owner_lockout_reservation_expired$"):
                await _reserve(case, uuid4())
    assert len(originals) == 1
    assert _require_originals(custody, start) is originals[0]
    assert await case.snapshot() == before


async def test_expired_replay_cannot_mint_new_options(lockout_case, monkeypatch):
    case = lockout_case
    request_id = uuid4()
    await _reserve(case, request_id)
    before = await case.snapshot()
    case.clock.advance(120)
    from tuntun_core.services.auth.webauthn import WebAuthnCeremonyVerifier

    def deny(*args, **kwargs):
        raise AssertionError("expired replay must not generate options")

    with monkeypatch.context() as patch:
        patch.setattr(WebAuthnCeremonyVerifier, "registration_options", deny)
        with pytest.raises(PermissionError, match="^owner_lockout_reservation_expired$"):
            await _reserve(case, request_id)
    assert await case.snapshot() == before
