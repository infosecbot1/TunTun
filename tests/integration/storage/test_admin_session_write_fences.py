from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from tuntun_core.adapters.sqlcipher import owner_auth_repositories as owner_sql
from tuntun_core.adapters.sqlcipher.action_repositories import SqlActionProposalRepository
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_original
from tests.integration.search.test_search_status_budget_writes import _snapshot_in_uow
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = pytest.mark.asyncio


async def _capture_proposal(case, monkeypatch):
    old = case.old_prepared
    assert old is not None
    captured = []
    primary = RuntimeError("capture_real_proposal_before_insert")
    before = await case.snapshot()

    async def capture(repository, proposal, **kwargs):
        captured.append(proposal)
        raise primary

    with monkeypatch.context() as patch:
        patch.setattr(SqlActionProposalRepository, "insert", capture)
        with pytest.raises(RuntimeError) as caught:
            await _canonical_await(
                case.factory,
                old.coordinator.prepare(old.context, old.intent, uuid4()),
            )
        assert caught.value is primary
    assert len(captured) == 1 and await case.snapshot() == before
    proposal = captured[0]
    assert proposal.origin == "admin"
    assert proposal.session_id == old.context.principal.admin_session_id
    return proposal


async def _write_probe(case, surface, proposal, record, *, reason=None, damage=None):
    before = await case.snapshot()

    async def invoke():
        async with owner_original(case.factory) as original:
            if surface == "prepared":
                # Isolated rollback-only staging opens the existing slot to
                # exercise a fresh lower INSERT with its genuinely produced row.
                assert (
                    await original.run_sync(
                        lambda tx: (
                            tx.exec_driver_sql(
                                "DELETE FROM prepared_mutations WHERE id=?", (str(record.id),)
                            ).rowcount
                        )
                    )
                    == 1
                )
            if damage is not None:
                assert await original.run_sync(damage) == 1
            staged = await original.run_sync(_snapshot_in_uow)

            async def insert():
                if surface == "proposal":
                    await original.action_proposals.insert(proposal, now=case.clock.now())
                    assert await original.action_proposals.lock(proposal.proposal_id) == proposal
                else:
                    assert (
                        await original.prepared_mutations.insert_once_in_uow(
                            record, now=case.clock.now()
                        )
                        == record
                    )

            if reason is None:
                await insert()
            else:
                with pytest.raises(PermissionError, match=f"^{reason}$"):
                    await insert()
                assert await original.run_sync(_snapshot_in_uow) == staged
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete

    await _canonical_await(case.factory, invoke())
    assert await case.snapshot() == before


@pytest.mark.parametrize("lockout_case", ["prepared_open"], indirect=True)
@pytest.mark.parametrize("surface", ["proposal", "prepared"])
@pytest.mark.parametrize("transition", ["retirement", "expiry"])
async def test_admin_insert_rechecks_live_session_in_actual_writer(
    lockout_case, monkeypatch, surface, transition
):
    case = lockout_case
    old = case.old_prepared
    assert old is not None
    proposal = await _capture_proposal(case, monkeypatch) if surface == "proposal" else None
    await _write_probe(case, surface, proposal, old.record)
    if transition == "retirement":
        result = await _canonical_await(
            case.factory, case.committer.finish(case.run_id, case.proof)
        )
        assert result.state == "replacement_committed"
    else:
        expires = case.clock.now() + timedelta(seconds=1)
        await _canonical_await(
            case.factory,
            _canonical_sql(
                case.factory,
                lambda tx: (
                    tx.exec_driver_sql(
                        "UPDATE admin_sessions SET idle_expires_at=? WHERE id=?",
                        (utc_storage(expires), str(old.context.principal.admin_session_id)),
                    ).rowcount
                ),
                commit=True,
            ),
        )
        case.clock.advance(2)
        assert old.record.expires_at > case.clock.now()
    await _write_probe(
        case, surface, proposal, old.record, reason="current_owner_authority_required"
    )


@pytest.mark.parametrize("lockout_case", ["prepared_open"], indirect=True)
@pytest.mark.parametrize(
    "field", ["owner_generation", "profile_version", "session_version", "lan_origin_generation"]
)
async def test_prepared_insert_requires_exact_captured_session_authority(lockout_case, field):
    case = lockout_case
    old = case.old_prepared
    assert old is not None
    await _write_probe(case, "prepared", None, old.record)
    value = getattr(old.record, field)
    candidate = replace(old.record, **{field: 1 if value is None else value + 1})
    await _write_probe(
        case, "prepared", None, candidate, reason="prepared_mutation_authority_mismatch"
    )


@pytest.mark.parametrize("lockout_case", ["prepared_open"], indirect=True)
@pytest.mark.parametrize("damage", ["proposal_retired", "proposal_expired", "owner", "profile"])
async def test_prepared_insert_rechecks_linked_proposal_and_owner(lockout_case, damage):
    case = lockout_case
    old = case.old_prepared
    assert old is not None
    await _write_probe(case, "prepared", None, old.record)

    def mutate(tx):
        if damage == "proposal_retired":
            return tx.exec_driver_sql(
                "UPDATE action_proposals SET authority_retired_at=? WHERE id=?",
                (utc_storage(case.clock.now()), str(old.record.proposal_id)),
            ).rowcount
        if damage == "proposal_expired":
            return tx.exec_driver_sql(
                "UPDATE action_proposals SET status='expired' WHERE id=?",
                (str(old.record.proposal_id),),
            ).rowcount
        if damage == "owner":
            return tx.exec_driver_sql(
                "UPDATE current_owner_authority SET owner_generation=owner_generation+1 "
                "WHERE household_id=?",
                (str(old.context.principal.household_id),),
            ).rowcount
        return tx.exec_driver_sql(
            "UPDATE subjects SET version=version+1 WHERE id=?",
            (str(old.context.principal.subject_id),),
        ).rowcount

    reason = (
        "prepared_mutation_proposal_authority_required"
        if damage.startswith("proposal_")
        else "current_owner_authority_required"
    )
    await _write_probe(case, "prepared", None, old.record, reason=reason, damage=mutate)


@pytest.mark.parametrize("lockout_case", ["prepared_open"], indirect=True)
async def test_prepared_exact_retry_preserves_existing_conflict_rules(lockout_case):
    case = lockout_case
    old = case.old_prepared
    assert old is not None
    before = await case.snapshot()

    async def invoke():
        async with owner_original(case.factory) as original:
            assert (
                await original.run_sync(
                    lambda tx: (
                        tx.exec_driver_sql(
                            "UPDATE admin_sessions SET revoked_at=? WHERE id=?",
                            (utc_storage(case.clock.now()), str(old.record.admin_session_id)),
                        ).rowcount
                    )
                )
                == 1
            )
            staged = await original.run_sync(_snapshot_in_uow)
            assert (
                await original.prepared_mutations.insert_once_in_uow(
                    old.record, now=case.clock.now()
                )
                == old.record
            )
            with pytest.raises(PermissionError, match="^prepared_mutation_scope_conflict$"):
                await original.prepared_mutations.insert_once_in_uow(
                    replace(old.record, id=uuid4()), now=case.clock.now()
                )
            assert await original.run_sync(_snapshot_in_uow) == staged
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete

    await _canonical_await(case.factory, invoke())
    assert await case.snapshot() == before


@pytest.mark.parametrize("damage", ["overlay", "disabled", "generation", "stale"])
async def test_admin_writer_requires_live_lan_overlay_and_origin(lockout_case, damage):
    case = lockout_case
    principal = case.legacy_principals[2]
    before = await case.snapshot()

    def exercise(tx):
        actual = owner_sql.require_current_admin_session_writer_in_tx(
            tx, admin_session_id=principal.admin_session_id, now=case.clock.now()
        )
        assert actual == (principal, 1)
        if damage == "overlay":
            assert (
                tx.exec_driver_sql(
                    "UPDATE lan_admin_sessions SET revoked_at=?,revocation_reason='test' "
                    "WHERE admin_session_id=?",
                    (utc_storage(case.clock.now()), str(principal.admin_session_id)),
                ).rowcount
                == 1
            )
        elif damage == "disabled":
            assert (
                tx.exec_driver_sql(
                    "UPDATE lan_origin_commissioning SET state='disabled_drift',"
                    "last_verified_at=NULL WHERE singleton_id=1"
                ).rowcount
                == 1
            )
        elif damage == "generation":
            assert (
                tx.exec_driver_sql(
                    "UPDATE lan_origin_commissioning SET generation=generation+1 "
                    "WHERE singleton_id=1"
                ).rowcount
                == 1
            )
        else:
            stale = case.clock.now() - timedelta(seconds=60)
            assert (
                tx.exec_driver_sql(
                    "UPDATE lan_origin_commissioning SET committed_at=?,last_verified_at=? "
                    "WHERE singleton_id=1",
                    (utc_storage(stale), utc_storage(stale)),
                ).rowcount
                == 1
            )
        staged = _snapshot_in_uow(tx)
        with pytest.raises(PermissionError, match="^lan_session_authority_required$"):
            owner_sql.require_current_admin_session_writer_in_tx(
                tx, admin_session_id=principal.admin_session_id, now=case.clock.now()
            )
        assert _snapshot_in_uow(tx) == staged

    await _canonical_await(case.factory, _canonical_sql(case.factory, exercise))
    assert await case.snapshot() == before
