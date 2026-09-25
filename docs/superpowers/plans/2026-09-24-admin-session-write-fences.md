# Admin session insertion fences — implementation plan

Execution status: COMPLETE for this bounded component; repository report
.superpowers/sdd/admin-session-write-root-verification.md records actual evidence,
compatibility amendments and exclusions. Overall Task4/project remain incomplete.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. ROOT alone edits Python and runs runtime; source reviewers work independently.

**Goal:** Implement the already-adopted Task4 current-session checks at both real admin insertion boundaries.
**Architecture:** One synchronous store-authority helper inside the exact insertion writer; freshly sampled service time is mandatory. Existing history and duplicate resolution remain outside new-write checks. This is internal SQL session authority, not new WebAuthn or installed policy.
**Tech Stack:** Existing Python3.12, SQLAlchemy/SQLCipher, pytest, strict mypy, Ruff.

## Global constraints
- Existing linked feat/live-cloud-production-composition worktree, no Git writes/install/network/installed credentials/native authentication/VPN/robot.
- ROOT-only Python/import/runtime; existing .venv; process groups180s, scratch512MiB minimum, max2, no bytecode/cache, unique private tmp. Preserve exact custody and held resources.
- Existing adopted design: owner-lockout-retirement-task-seams.md Task4; no new major design choice. User preapproved minor changes. No extra approval/worktree required.
- This component does not complete Task4 or authorize public exposure. Existing completed history/reconciliation stays readable.
- Shared lower helper is chosen over only route checks (which miss direct writes) or new SQL triggers (which lack trusted writer-time/context and duplicate policy).

## Task1: Genuine lower-write regression and timestamp contract
Files: create tests/integration/storage/test_admin_session_write_fences.py; modify proposal insert port/adapter/caller; api/mutations.py final insert timestamp. Existing test-only proposal insert callers must pass their fixture's deliberate observation time; update the two scripted insert collaborators for keyword now. No default to created_at in production.

- [ ] Add this complete regression module. Capture uses the actual mapper/validator/crypto, faults before its insertion and proves full rollback. Prepared slot deletion is isolated rollback-only test staging, never cleanup or durable repair.
```python
from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from tuntun_core.adapters.sqlcipher.action_repositories import SqlActionProposalRepository
from tuntun_core.adapters.sqlcipher import owner_auth_repositories as owner_sql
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


async def _write_probe(case, surface, proposal, record, *, reason=None):
    before = await case.snapshot()

    async def invoke():
        async with owner_original(case.factory) as original:
            if surface == "prepared":
                # Isolated rollback-only staging opens the existing slot to
                # exercise a fresh lower INSERT with its genuinely produced row.
                assert await original.run_sync(
                    lambda tx: tx.exec_driver_sql(
                        "DELETE FROM prepared_mutations WHERE id=?", (str(record.id),)
                    ).rowcount
                ) == 1
            staged = await original.run_sync(_snapshot_in_uow)

            async def insert():
                if surface == "proposal":
                    await original.action_proposals.insert(proposal, now=case.clock.now())
                    assert await original.action_proposals.lock(proposal.proposal_id) == proposal
                else:
                    assert await original.prepared_mutations.insert_once_in_uow(
                        record, now=case.clock.now()
                    ) == record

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
                lambda tx: tx.exec_driver_sql(
                    "UPDATE admin_sessions SET idle_expires_at=? WHERE id=?",
                    (utc_storage(expires), str(old.context.principal.admin_session_id)),
                ).rowcount,
                commit=True,
            ),
        )
        case.clock.advance(2)
        assert old.record.expires_at > case.clock.now()
    await _write_probe(
        case, surface, proposal, old.record, reason="current_owner_authority_required"
    )


@pytest.mark.parametrize("lockout_case", ["prepared_open"], indirect=True)
@pytest.mark.parametrize("field", ["owner_generation", "profile_version", "session_version",
                                   "lan_origin_generation"])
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
            assert tx.exec_driver_sql(
                "UPDATE lan_admin_sessions SET revoked_at=?,revocation_reason='test' "
                "WHERE admin_session_id=?",
                (utc_storage(case.clock.now()), str(principal.admin_session_id)),
            ).rowcount == 1
        elif damage == "disabled":
            assert tx.exec_driver_sql(
                "UPDATE lan_origin_commissioning SET state='disabled' WHERE singleton_id=1"
            ).rowcount == 1
        elif damage == "generation":
            assert tx.exec_driver_sql(
                "UPDATE lan_origin_commissioning SET generation=generation+1 WHERE singleton_id=1"
            ).rowcount == 1
        else:
            stale = case.clock.now() - timedelta(seconds=60)
            assert tx.exec_driver_sql(
                "UPDATE lan_origin_commissioning SET committed_at=?,last_verified_at=? "
                "WHERE singleton_id=1",
                (utc_storage(stale), utc_storage(stale)),
            ).rowcount == 1
        staged = _snapshot_in_uow(tx)
        with pytest.raises(PermissionError, match="^lan_session_authority_required$"):
            owner_sql.require_current_admin_session_writer_in_tx(
                tx, admin_session_id=principal.admin_session_id, now=case.clock.now()
            )
        assert _snapshot_in_uow(tx) == staged

    await _canonical_await(case.factory, _canonical_sql(case.factory, exercise))
    assert await case.snapshot() == before
```
- [ ] Run first retirement pair under the bounded launcher using pytest -q --tb=short -p no:cacheprovider tests/integration/storage/test_admin_session_write_fences.py -k retirement with fresh --basetemp. Missing now signature is prerequisite failure, not the intended authority RED.
- [ ] Propagate required keyword now: datetime through _ActionProposalRepository.insert, SqlActionProposalRepository.insert and _insert_proposal. Forward it through run_sync. ActionProposalService calls insert(candidate, now=self._clock.now()). MutationCoordinator calls prepared insert with now=_require_now(self._clock.now()) while record.created_at stays unchanged. Update scripted test collaborator signatures and explicit fixture call times; rerun to obtain actual missing-denial RED before adding guards.

## Task2: Current session and linked preparation checks
Modify adapters/sqlcipher/owner_auth_repositories.py and action_repositories.py only for the following behavior:
- [ ] Add this helper in owner_auth_repositories.py; reuse existing strict row parser/time helpers:
```python
def require_current_admin_session_writer_in_tx(
    tx: UnitOfWorkProtocol,
    *,
    admin_session_id: UUID,
    now: datetime,
) -> tuple[AdminSessionPrincipal, int | None]:
    _require_uuid(admin_session_id, "admin session id")
    now_text = utc_storage(_require_datetime(now, "admin session writer observation"))
    row = _row_dict(
        tx.exec_driver_sql(
            "SELECT s.* FROM admin_sessions AS s "
            "JOIN current_owner_authority AS owner ON owner.household_id=s.household_id "
            "AND owner.subject_id=s.subject_id AND owner.owner_generation=s.owner_generation "
            "JOIN subjects AS subject ON subject.id=s.subject_id "
            "AND subject.household_id=s.household_id AND subject.profile_class='owner' "
            "AND subject.active=1 AND subject.revoked_at IS NULL "
            "AND subject.version=s.profile_version "
            "WHERE s.id=? AND s.revoked_at IS NULL AND owner.changed_at<=? "
            "AND s.authenticated_at<=? AND s.idle_expires_at>? AND s.absolute_expires_at>?",
            (str(admin_session_id), now_text, now_text, now_text, now_text),
        ).fetchone()
    )
    if row is None:
        raise PermissionError("current_owner_authority_required")
    principal = _admin_principal_from_row(row)
    if principal.access_mode == "loopback":
        return principal, None
    origin = tx.exec_driver_sql(
        "SELECT l.origin_generation FROM lan_admin_sessions AS l "
        "JOIN lan_origin_commissioning AS origin "
        "ON origin.singleton_id=1 AND origin.generation=l.origin_generation "
        "AND origin.state='enabled' AND origin.last_verified_at IS NOT NULL "
        "AND origin.committed_at<=? AND origin.last_verified_at>? "
        "AND origin.last_verified_at<=? "
        "WHERE l.admin_session_id=? AND l.revoked_at IS NULL",
        (now_text, _fresh_after(now), now_text, str(admin_session_id)),
    ).scalar_one_or_none()
    if type(origin) is not int or origin < 1:
        raise PermissionError("lan_session_authority_required")
    return principal, origin
```
- [ ] At _insert_proposal entry, before the INSERT:
```python
    if proposal.origin == "admin":
        principal, _ = require_current_admin_session_writer_in_tx(
            tx, admin_session_id=proposal.session_id, now=now
        )
        if (principal.household_id, principal.subject_id) != (
            proposal.household_id, proposal.subject_id
        ):
            raise PermissionError("admin_session_proposal_mismatch")
```
- [ ] _insert_prepared gains required now keyword; caller forwards validated now. Before display/INSERT use:
```python
    conflict = tx.exec_driver_sql(
        "SELECT 1 FROM prepared_mutations WHERE id=? OR proposal_id=? "
        "OR (admin_session_id=? AND idempotency_key=?) LIMIT 1",
        (str(record.id), str(record.proposal_id), str(record.admin_session_id),
         str(record.idempotency_key)),
    ).first()
    if conflict is not None:
        return 0  # Preserve the existing exact duplicate/conflict resolution.
    principal, lan_generation = require_current_admin_session_writer_in_tx(
        tx, admin_session_id=record.admin_session_id, now=now
    )
    if (
        principal.owner_generation,
        principal.profile_version,
        principal.session_version,
        principal.access_mode,
        lan_generation,
    ) != (
        record.owner_generation,
        record.profile_version,
        record.session_version,
        record.access_mode,
        record.lan_origin_generation,
    ):
        raise PermissionError("prepared_mutation_authority_mismatch")
    linked = tx.exec_driver_sql(
        "SELECT 1 FROM action_proposals WHERE id=? AND admin_session_id=? "
        "AND session_id=? AND household_id=? AND subject_id=? AND idempotency_key=? "
        "AND origin='admin' AND status='pending' AND authority_retired_at IS NULL",
        (str(record.proposal_id), str(record.admin_session_id), str(record.admin_session_id),
         str(principal.household_id), str(principal.subject_id), str(record.idempotency_key)),
    ).scalar_one_or_none()
    if linked != 1:
        raise PermissionError("prepared_mutation_proposal_authority_required")
```
The original INSERT OR IGNORE payload and async exact scope/proposal conflict reader remain. Duplicate preflight runs in the same serialized writer. Never impose these new-write checks on historical lock/read or receipt reconciliation.

## Task3: Current clock, compatibility and verification
- [ ] In security/test_action_proposal_boundary.py add a test whose real service uses _MutableClock; wrap find_scope_locked to advance one second after lookup; its insert collaborator asserts now equals the new clock while row.created_at remains _NOW. The existing scripted repository still forwards inserts.
- [ ] In unit/api/test_owner_mutation_coordinator.py wrap the existing proposal-stage collaborator to advance a mutable clock after stage; a prepared-store capture asserts insert now equals the new time, record.created_at equals entry time. Preserve both existing authority checks and final commit behavior.
- [ ] Run the 12 native cases in bounded groups of at most4. Run affected action-security/unit-coordinator modules and existing prepared history/native controls only with qualified fixture custody. Fix historical fixture identity/time assumptions rather than relaxing production checks. Preserve unresolved broad-native custody exclusions.
- [ ] Run strict mypy on touched production files, Ruff/format on touched files, read-only diff check, then independent source review. Record exact current source pins, RED/GREEN and remaining scope in progress ledger. No commit/staging step (standing constraint).

Self-review: same UoW/clock/current-owner/profile/session/LAN rules are explicit; no default epoch or principal manufactured. Twelve focused native cases complement existing historical controls. The plan is bounded to the adopted insertion fences, not a replacement for the remaining producer/qualification integrations.

## Source-review amendment and exact clock regressions

Verification follow-on: broad pure compatibility run exposed the pre-existing
retirement-marker schema mismatch in the test-only frozen evidence decoder
(4 failures,132 passes). Preserve frozen JSON/digest/encoder/source capture gate;
normalize only the exact older shapes of PersistedActionProposal and
PreparedMutationRecord, adding absent authority_retired_at=None. All other
missing/extra keys and explicit timestamps retain existing behavior. Four
parameterized staged/executed proposal/prepared tests reproduce the failure and
cover no input mutation, unrelated-record strictness and explicit timestamp retention.
An additional native exact retry test covers duplicate/conflict precedence after
session-only revocation; total new native scope17 plus3 existing history controls.

The independent review found the disabled LAN fixture must use disabled_drift with last_verified_at=NULL. Added four native probes (two proposal-state/link denials and two live-owner/profile drifts); native scope is now16, still groups<=4. These remain rollback-only probes with genuine positive insertion first.

Exact tests for Task3 (the proposal spy forwards required now after API plumbing):
```python

@pytest.mark.asyncio
async def test_stage_samples_fresh_time_at_proposal_insert(monkeypatch) -> None:
    context = _context()
    clock = _MutableClock()
    service, provenance, _, _, uow = _service(context, clock)
    draft = _draft()
    provenance.attach_local(draft, context, source_receipt_id=uuid4(), origin="local")
    repository = uow.action_proposals
    original_lookup = repository.find_scope_locked
    original_insert = repository.insert
    observed = []

    async def lookup(scope):
        result = await original_lookup(scope)
        clock.advance(timedelta(seconds=1))
        return result

    async def insert(row, *, now=None):
        observed.append((row.created_at, now))
        await original_insert(row)

    monkeypatch.setattr(repository, "find_scope_locked", lookup)
    monkeypatch.setattr(repository, "insert", insert)
    await service.stage(draft, context)

    assert observed == [(_NOW, _NOW + timedelta(seconds=1))]
    assert repository.insert_count == 1
    assert uow.commits == 1



@pytest.mark.asyncio
async def test_prepare_samples_fresh_time_at_prepared_insert(monkeypatch) -> None:
    context = _context()
    idempotency_key = _uuid(14)
    staged = _staged(context, idempotency_key)
    proposals = _Proposals(staged)
    prepared_store = _PreparedStore()
    uow = _Uow(prepared_store)
    authority = _Authority()
    clock = _FixedClock(_NOW)
    original_stage = proposals.stage_in_uow
    observed = []

    async def stage(*args):
        result = await original_stage(*args)
        clock._now += timedelta(seconds=1)
        return result

    async def insert(record, *, now):
        observed.append((record.created_at, now))
        prepared_store.inserted.append(record)
        return record

    monkeypatch.setattr(proposals, "stage_in_uow", stage)
    monkeypatch.setattr(prepared_store, "insert_once_in_uow", insert)
    coordinator = MutationCoordinator(
        proposals=proposals,
        prepared_display=_DisplayCipher(),
        mapper=_Mapper(_mapped(context, staged)),
        authority=authority,
        clock=clock,
        ids=_Ids(),
        uow_factory=_UowFactory(uow),
        actions=cast(object, _Actions()),
    )
    await coordinator.prepare(context, object(), idempotency_key)

    assert observed == [(_NOW, _NOW + timedelta(seconds=1))]
    assert authority.calls == [(uow, context, _NOW), (uow, context, clock.now())]
    assert uow.commit_count == 1


```
Additional native test:
```python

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

```
