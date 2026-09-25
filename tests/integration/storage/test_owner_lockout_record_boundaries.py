from __future__ import annotations

import hashlib
from time import monotonic_ns
from uuid import UUID

import pytest
from tuntun_core.adapters.sqlcipher.owner_auth_repositories import SqlWebAuthnChallengeRepository
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import (
    SqlOwnerLockoutRepository,
    _member_from_row,
    _select_prior_in_tx,
)
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.auth.owner_lockout_records import RetirementSnapshot

from tests.fixtures.owner_lockout_custody import (
    owner_cleanup_note,
    owner_custody_for,
    owner_original,
)
from tests.integration.search.test_search_status_budget_writes import _snapshot_in_uow
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = pytest.mark.asyncio


async def _snapshot(case):
    return await _canonical_await(case.factory, _canonical_sql(case.factory, _snapshot_in_uow))


async def _finish(case):
    return await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))


@pytest.mark.parametrize("damage", ["mac", "key", "projection"])
async def test_real_run_loader_rejects_tamper_before_finish_effects(lockout_case, damage):
    case = lockout_case

    async def confirm():
        async with owner_original(case.factory) as original:
            assert await original.owner_lockout.load_in_uow(case.run_id) == case.run
            await original.rollback()

    await _canonical_await(case.factory, confirm())

    def damage_row(tx):
        row = dict(
            tx.exec_driver_sql(
                "SELECT * FROM owner_lockout_runs WHERE id=?",
                (str(case.run_id),),
            )
            .mappings()
            .one()
        )
        if damage == "mac":
            column, value = (
                "integrity_hmac",
                bytes([row["integrity_hmac"][0] ^ 1]) + row["integrity_hmac"][1:],
            )
        elif damage == "key":
            column, value = "integrity_key_id", "wrong-record-key"
        else:
            row["owner_generation"] += 1
            values = {
                key: value
                for key, value in row.items()
                if key not in {"integrity_key_id", "integrity_hmac"}
            }
            key, digest = case.authenticator.seal("auth.owner-lockout.run.v1", values)
            assert (
                tx.exec_driver_sql(
                    (
                        "UPDATE owner_lockout_runs SET "
                        "owner_generation=?,integrity_key_id=?,integrity_hmac=? WHERE id=?"
                    ),
                    (row["owner_generation"], key, digest, str(case.run_id)),
                ).rowcount
                == 1
            )
            return
        assert column in {"integrity_hmac", "integrity_key_id"}
        assert (
            tx.exec_driver_sql(
                f"UPDATE owner_lockout_runs SET {column}=? WHERE id=?",
                (value, str(case.run_id)),
            ).rowcount
            == 1
        )

    await _canonical_await(case.factory, _canonical_sql(case.factory, damage_row, commit=True))
    before = await _snapshot(case)
    expected = (
        "owner_lockout_run_projection_mismatch"
        if damage == "projection"
        else "owner_lockout_record_authentication_failed"
    )
    with pytest.raises(PermissionError, match=f"^{expected}$"):
        await _finish(case)
    assert await _snapshot(case) == before
    assert await _canonical_await(case.factory, case.canonical_counts()) == (0, 0, 1)
    assert case.factor_validation_calls == 0 and case.replacement_insert_calls == 0


def _seed_total_members(tx, case, total):
    packed = _select_prior_in_tx(tx, case.scope)
    assert 0 < len(packed) < total
    template = dict(
        tx.exec_driver_sql(
            "SELECT * FROM webauthn_credentials WHERE id=?",
            (str(case.old_id),),
        )
        .mappings()
        .one()
    )
    columns = tuple(sorted(template))
    statement = (
        "INSERT INTO webauthn_credentials ("
        + ",".join(columns)
        + ") VALUES ("
        + ",".join("?" for _ in columns)
        + ")"
    )
    for index in range(total - len(packed)):
        credential = b"capacity-only-public-id-" + str(index).encode()
        row = {
            **template,
            "id": str(UUID(int=200000 + index)),
            "credential_id_bytes": credential,
            "credential_id_sha256": hashlib.sha256(credential).digest(),
        }
        assert tx.exec_driver_sql(statement, tuple(row[name] for name in columns)).rowcount == 1
    return len(packed)


async def _snapshot_probe(case, *, expected, prepare, recovery_generation=1, inspect=None):
    durable_before = await _snapshot(case)
    assert dict(durable_before)["owner_lockout_runs"] == ()
    assert dict(durable_before)["owner_lockout_retirement_snapshots"] == ()
    probe_id = UUID(int=190000)
    started = monotonic_ns()
    stages = []

    def checkpoint(stage):
        stages.append((stage, (monotonic_ns() - started) / 1_000_000_000))

    async def invoke():
        async with owner_original(case.factory) as original:
            checkpoint("entered")
            positive = await original.owner_lockout.snapshot_prior_owner_authority_in_uow(
                case.scope,
                run_id=probe_id,
                recovery_generation=1,
            )
            assert positive.members
            checkpoint("positive_snapshot")
            await original.run_sync(prepare)
            checkpoint("prepared")
            if inspect is not None:
                await original.run_sync(inspect)
            checkpoint("inspected")
            staged = await original.run_sync(_snapshot_in_uow)
            checkpoint("before_snapshot")
            with pytest.raises(PermissionError, match=f"^{expected}$"):
                await original.owner_lockout.snapshot_prior_owner_authority_in_uow(
                    case.scope,
                    run_id=probe_id,
                    recovery_generation=recovery_generation,
                )
            checkpoint("expected_denial")
            assert await original.run_sync(_snapshot_in_uow) == staged
            checkpoint("after_snapshot")
            await original.rollback()
            checkpoint("rollback")
        checkpoint("exited")
        outcome = original.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and original.terminal_release_complete

    try:
        await _canonical_await(case.factory, invoke())
    except BaseException as error:
        owner_cleanup_note(error, f"owner_lockout_snapshot_probe_stages: {stages!r}")
        raise
    assert await _snapshot(case) == durable_before


@pytest.mark.parametrize("lockout_case", ["snapshot_probe"], indirect=True)
@pytest.mark.parametrize(
    "total,expected",
    [
        (4097, "owner_lockout_member_limit_exceeded"),
        (4091, "owner_lockout_retirement_capacity_exceeded"),
        (2048, "owner_lockout_retirement_capacity_exceeded"),
    ],
    ids=["sql-member-limit", "six-artifact-slots", "receipt-byte-capacity"],
)
async def test_sql_snapshot_capacity_rejects_without_run_or_factor_effects(
    lockout_case, total, expected
):
    case = lockout_case

    def inspect(tx):
        if total == 4097:
            # The actual selector itself is the truncation oracle below.
            return
        packed = _select_prior_in_tx(tx, case.scope)
        assert len(packed) == total
        if total == 2048:
            members = tuple(
                sorted(
                    (_member_from_row(kind, dict(row), case.authenticator) for kind, row in packed),
                    key=lambda member: (member.kind, member.locator),
                )
            )
            probe = RetirementSnapshot(
                schema_version="tuntun.owner-lockout.retirement-snapshot.v1",
                run_id=str(UUID(int=190000)),
                scope=case.scope,
                recovery_generation=1,
                members=members,
                preserved_owner_state_commitment="a" * 64,
            )
            assert total + 6 <= 4096 and len(probe.canonical()) <= 1048576

    await _snapshot_probe(
        case,
        expected=expected,
        prepare=lambda tx: _seed_total_members(tx, case, total),
        inspect=inspect,
    )


@pytest.mark.parametrize("lockout_case", ["snapshot_probe"], indirect=True)
@pytest.mark.parametrize(
    "generation", [9007199254740991, 9223372036854775807], ids=["canonical-max", "sql-int64-max"]
)
async def test_sql_epoch_boundary_rejects_before_snapshot_or_effects(lockout_case, generation):
    case = lockout_case

    def prepare(tx):
        assert (
            tx.exec_driver_sql(
                (
                    "UPDATE owner_admin_recovery_epochs SET owner_admin_recovery_generation=? "
                    "WHERE household_id=? AND owner_subject_id=?"
                ),
                (generation, case.scope.household_id, case.scope.owner_subject_id),
            ).rowcount
            == 1
        )

    await _snapshot_probe(
        case,
        expected="owner_lockout_recovery_generation_overflow",
        prepare=prepare,
        recovery_generation=generation,
    )


@pytest.mark.parametrize("lockout_case", ["snapshot_probe"], indirect=True)
async def test_sql_selected_credential_cannot_cross_household_scope(lockout_case):
    case = lockout_case

    def prepare(tx):
        household = dict(
            tx.exec_driver_sql(
                "SELECT * FROM households WHERE id=?",
                (case.scope.household_id,),
            )
            .mappings()
            .one()
        )
        household["id"] = str(UUID(int=190001))
        columns = tuple(sorted(household))
        assert (
            tx.exec_driver_sql(
                "INSERT INTO households ("
                + ",".join(columns)
                + ") VALUES ("
                + ",".join("?" for _ in columns)
                + ")",
                tuple(household[name] for name in columns),
            ).rowcount
            == 1
        )
        assert (
            tx.exec_driver_sql(
                "UPDATE webauthn_credentials SET household_id=? WHERE id=?",
                (household["id"], str(case.old_id)),
            ).rowcount
            == 1
        )
        assert tx.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []

    await _snapshot_probe(case, expected="owner_lockout_authority_cross_scope", prepare=prepare)


@pytest.mark.parametrize("lockout_case", ["overflow_canonical", "overflow_session"], indirect=True)
async def test_sql_version_overflow_denies_before_any_final_replacement_effect(
    lockout_case, monkeypatch
):
    case = lockout_case
    calls = []
    consume = LocalAuthenticationService.consume_in_uow
    challenge = SqlWebAuthnChallengeRepository.consume_by_challenge_hash_in_uow
    retire = SqlOwnerLockoutRepository.retire_prior_owner_authority_in_uow

    async def observe_consume(service, original, *args, **kwargs):
        if service is case.services.authentication:
            calls.append("grant")
        return await consume(service, original, *args, **kwargs)

    async def observe_challenge(repository, *args, **kwargs):
        if any(
            original is repository._uow
            for original, _ in owner_custody_for(case.factory)["originals"]
        ):
            calls.append("challenge")
        return await challenge(repository, *args, **kwargs)

    async def observe_retire(repository, *args, **kwargs):
        if any(
            original is repository._uow
            for original, _ in owner_custody_for(case.factory)["originals"]
        ):
            calls.append("retire")
        return await retire(repository, *args, **kwargs)

    monkeypatch.setattr(LocalAuthenticationService, "consume_in_uow", observe_consume)
    monkeypatch.setattr(
        SqlWebAuthnChallengeRepository, "consume_by_challenge_hash_in_uow", observe_challenge
    )
    monkeypatch.setattr(
        SqlOwnerLockoutRepository, "retire_prior_owner_authority_in_uow", observe_retire
    )
    before = await _snapshot(case)
    with pytest.raises(PermissionError, match="^owner_lockout_authority_version_overflow$"):
        await _finish(case)
    assert await _snapshot(case) == before
    assert await _canonical_await(case.factory, case.canonical_counts()) == (0, 0, 1)
    assert calls == []
    assert case.replacement_insert_calls == 0
